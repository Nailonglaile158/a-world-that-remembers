"""Offline reconstruction from recorded single-input deltas, no resimulation."""
from export51 import *
import mmap,struct,sys
D=14*18*18
report=(Path(AUD).parent/'TORTURE_REPORT.md').read_text()
def tape(b,seed,length,id_=0,stop=0):
 out=subprocess.check_output(['work/tape',str(b),str(seed),str(length),str(id_),str(stop)]).decode().split()
 return dict(A=int(out[0]),F=int(out[1]),prefix=out[2],canonical=out[3] if id_ else None)
def traces(group):
 return [loadjob(t) for t in tasks(group) if t[-1]]
def prepare_digest(id_):
 t=next(t for t in tasks('4') if t[-1]==id_)
 obj=loadjob(t)
 e=max(v['E'] for v in obj['rows'][0]['runs'])
 value=tape(18,obj['seed'],e,id_)
 put('work/digest_%d.json'%id_,dict(key=[id_,obj['seed'],e,digest('work/trace_%d.bin'%id_),digest('tape.c')],value=value))
def anchors(objs,ids):
 result=[]
 for obj,id_ in zip(objs,ids):
  v=max(obj['rows'][0]['runs'],key=lambda v:v['E'])
  cache=Path('work')/f'digest_{id_}.json'
  if cache.exists():
   cached=read(cache)
   assert cached['key']==[id_,obj['seed'],v['E'],digest(f'work/trace_{id_}.bin'),digest('tape.c')]
   x=cached['value']
  else:x=tape(18,obj['seed'],v['E'],id_)
  assert x['A']==v['A'] and x['F']==v['F']
  result.append(dict(condition=obj['condition'],seed=obj['seed'],E=v['E'],**x))
 return result
def addr(cell,l):
 x,y=divmod(cell,18)
 return l*324+(17-x if l%2 else x)*18+y
def initial(obj):
 w=[0]*D
 if obj['condition'] in ('IE','I'):
  for l in range(14):w[addr(obj['cell'],l)]=obj['word']
 if obj['condition'] in ('IE','E'):
  for h in obj['holes']:
   for l in range(14):w[addr(h,l)]=36
 return w
def board(w):
 return struct.pack('<4536H',*w)
def openmap(id_):
 with open(f'work/trace_{id_}.bin','rb') as f:return mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
unpack=[struct.Struct('<'+'HHH'*j).unpack_from for j in range(5)]
def apply(data,off,w):
 t,n=struct.unpack_from('<HH',data,off)
 ch=unpack[n](data,off+4)
 for k in range(0,len(ch),3):
  i,old,new=ch[k:k+3]
  assert w[i]==old
  w[i]=new
 return off+4+6*n,t,ch
def first_diff(v,w):
 for k,(a,b) in enumerate(itertools.zip_longest(v,w)):
  if a!=b:return dict(index=k,first=a,second=b)
def m1():
 objs=traces('3micro')
 assert len(objs)==4 and all((o['cell'],o['word'],o['holes'])==(91,1691,[135,111,247]) for o in objs)
 runs=[o['rows'][0]['runs'] for o in objs]
 assert runs[3][2]['A']==481837 and runs[3][3]['A']==426703
 maps=[openmap(i) for i in range(1,5)]
 boards=[initial(o) for o in objs]
 pairs=list(itertools.combinations(range(4),2))
 diffs={}
 for a,b in pairs:
  diffs[str(a)+str(b)]=dict(arms=[ARMS[a],ARMS[b]],initial_diff=[i for i in range(D) if boards[a][i]!=boards[b][i]],edge_first={r:first_diff(runs[a][j]['edges'],runs[b][j]['edges']) for j,r in enumerate(READ)})
 # Compare state at every reader stop while the compared arm is active.
 ends=defaultdict(list)
 for a,vv in enumerate(runs):
  for j,v in enumerate(vv):ends[v['E']].append([a,j])
 ends_by_arm=[max(v['E'] for v in vv) for vv in runs]
 # Compare common tapes two at a time to the earlier arm's endpoint.
 stamps=[];offs=[0]*4;A=F=0
 for E in range(1,sorted(ends_by_arm)[-2]+1):
  ids=[a for a in range(4) if E<=ends_by_arm[a]]
  changes={};target=None
  for a in ids:
   offs[a],t,ch=apply(maps[a],offs[a],boards[a])
   if target is None:target=t
   assert t==target
   changes[a]=ch
  if target>=D:F+=1
  else:A+=1
  if len(diffs)==6 and E<100000 or any('first_change' not in v for v in diffs.values()):
   for a,b in pairs:
    k=str(a)+str(b)
    if 'first_change' not in diffs[k] and b in changes and a in changes and changes[a]!=changes[b]:
     diffs[k]['first_change']=dict(A=A,F=F,E=E,token=target,changes=[changes[a],changes[b]])
  if E in ends:
   for a,j in ends[E]:
    assert board(boards[a])==bytes.fromhex(runs[a][j]['board'])
    stamps.append(dict(A=A,F=F,E=E,arm=ARMS[a],reader=READ[j],active={ARMS[k]:[boards[k][l*324:l*324+18] for l in (0,7,3,10)] for k in ids if runs[k][j]['E']>=E}))
 snapshots=[]
 for a,vv in enumerate(runs):
  for j,v in enumerate(vv):
   if v['E']>sorted(ends_by_arm)[-2]:
    snapshots.append(dict(arm=ARMS[a],reader=READ[j],E=v['E'],only_remaining=True,board_sha=sha(bytes.fromhex(v['board']))))
   for b in range(a):
    p=min(v['E'],runs[b][j]['E'])
    diffs[str(b)+str(a)].setdefault('prefix_ends',{})[READ[j]]=p
 result=dict(config=[91,1691,135,111,247],pairs=diffs,stops=stamps,remaining=snapshots,common_E=min(ends_by_arm),
  input='00',endpoint=[[{k:v[k] for k in ['A','F','E','K','why']} for v in vv] for vv in runs],
  canonical=anchors(objs,range(1,5)))
 put(BATCH/'factor/anchor.json',result)
def code(a,b,q):return 9*q+194*a+784*b+3072*(a^b)
def decode(x):
 if x&36:return 36
 a,b,q=(x>>1)&1,(x>>4)&1,x&1
 return x&63 if x==code(a,b,q) else 63
def father(w,locks):
 i=29;lo=8;hi=15;raw=w[lo:hi]
 ps=[]
 for k,x in enumerate(raw):
  bit=int((x&5)==1 or ((x&4)!=0 and (x&8)!=0))
  cost=[bin((x^code(v//2,v%2,0))&4050).count('1') for v in range(4)]
  ps.append(dict(slot=lo+k,raw=x,locked=(lo+k in locks),decode=decode(x),phase=bit,cost=cost))
 phases=[p['phase'] for p in ps]
 tri=[int(sum(phases[k:k+3])>=2) for k in range(5)]
 q=tri[0];odd=[i for i,p in enumerate(phases) if p!=q]
 totals=[sum(p['cost'][v] for k,p in enumerate(ps) if k not in odd) for v in range(4)]
 best=totals.index(min(totals))
 bad=[i for i,p in enumerate(ps) if i not in odd and p['cost'][best]>2 and min(p['cost'])+2<p['cost'][best]]
 mask=lambda z:sum(1<<k for k in z)
 permitted=mask(range(2,5))
 empty=any(x&36==36 for x in raw)
 edge=(w[29]&1)!=q
 canonical=code(best//2,best%2,q)
 branch='erase' if empty else 'veto' if any(j-i<3 for z in (odd,bad) for i,j in zip(z,z[1:])) or totals[best]>=5*(7-len(odd))-8 else 'odd' if edge and mask(odd)&permitted else 'refresh'
 return dict(child=i,old=w[i],parents=ps,triplet=tri,odd=mask(odd),permission=permitted,bad=mask(bad),
  scores=totals,limit=5*(7-len(odd))-8,edge=edge,computed_word=canonical if branch in ('odd','refresh') else None,branch=branch,empty=empty)
def witness():
 objects=traces('4')
 assert [o['condition'] for o in objects]==['S','M2']
 expected={}
 for line in report.splitlines():
  for k in ['injury','M2_m','wrong_lost','S_m','correct_west','M2_s']:
   if line.startswith('|'+k+'|'):
    _,name,a,f,n,h,_=line.split('|')
    expected[int(a)+int(f)]=(name,int(a),int(f),int(n),h)
 assert len(expected)==6
 rows=[o['rows'][0] for o in objects]
 assert rows[1]['inject'][4:]==[3275,1225,3275,3531,3275,3275,1227,3275,3275,3275,0,0,315,0]
 assert objects[1]['cell']==238
 for rr in rows:assert [v[0] for v in rr['runs'][2]['edges'][:2]]==[3233,888663]
 locked=[addr(238,l) for l in range(14)]
 boards=[[0]*D,[0]*D];last=[[None]*18 for _ in boards]
 maps=[openmap(i) for i in (5,6)]
 offsets=[0,0];diff=set();checkpoints=[];peak=0;A=F=0;first=None;history=[];micro={}
 writer=Writer('witness','trace',True)
 for E in range(1,max(expected)+1):
  if E==1830683+2418310:
   micro['reads']=[father(w,locked if j else []) for j,w in enumerate(boards)]
   micro['last_changes']=[v[:] for v in last]
  if E in expected:before=[w[:18] for w in boards]
  t=None;delta=[];touched=[]
  for j,m in enumerate(maps):
   w=boards[j];offsets[j],v,ch=apply(m,offsets[j],w)
   if t is None:t=v
   assert t==v
   for k in range(0,len(ch),3):
    i=ch[k];touched.append(i)
    if i<18 and ch[k+1]!=ch[k+2]:last[j][i]=[E,A+int(v<D),F+int(v>=D),v,ch[k+1],ch[k+2]]
   delta.append(ch)
  if t>=D:F+=1
  else:A+=1
  for i in touched:
   if boards[0][i]==boards[1][i]:diff.discard(i)
   else:diff.add(i)
  if diff and first is None:first=[E,A,F,t,delta]
  peak=max(peak,len(diff))
  if 1830683+2418310<=E<=1830688+2418323:
   count=boards[1][:18].count(3266)
   history.append([E,A,F,t,count,delta[1]])
   assert (count>=10)==(E<1830688+2418323)
  if E in expected:
   name,a,f,n,h=expected[E]
   assert (A,F,len(diff),sha(board(boards[1])))==(a,f,n,h)
   item=dict(name=name,A=A,F=F,E=E,diff=n,token=t,before=before,after=[w[:18] for w in boards],hashes=[sha(board(w)) for w in boards],changes=delta)
   checkpoints.append(item)
   if name=='M2_m':
    assert t==29
    counter=boards[1][:18]
    tests=[]
    for k in range(0,len(delta[1]),3):
     site,old,new=delta[1][k:k+3]
     if site<18:
      one=boards[1][:18];one[site]=old
      tests.append([site,one.count(3266)])
      counter[site]=old
    assert counter==before[1] and counter.count(3266)<10
    micro.update(undo_one=tests,undo_all=counter.count(3266))
   if name=='wrong_lost':assert t==D+118 and before[1][9]==3266 and boards[1][9]==2242
 assert first[1]==1360819 and first[3]==4126 and peak==180
 for i,m in enumerate(maps):
  assert offsets[i]<64*1024**2
  writer.add(m[:offsets[i]]);writer.close()
 dig=anchors(objects,(5,6))
 for i in (0,1):
  dig[i]['probe']=tape(18,870000018090,max(expected),i+5,1864476)
 assert dig[0]['probe']['prefix']==dig[1]['probe']['prefix']
 put(BATCH/'trace/witness.json',dict(micro=micro,first=first,history=history,peak=peak,checkpoints=checkpoints,inj=rows[1]['inject'],digests=dig,files=writer.out,encoding='S then M2. Each little-endian uint16 record is token,n,(slot,before,after)*n. token<4536 service, else bit=token-4536. Includes no-op events. Reconstruct from 4536 zero words.'))
if __name__=='__main__':
 check()
 compile_c(Path('tape.c').read_bytes(),'tape')
 if '3' in sys.argv:m1()
 if '4' in sys.argv:witness()
