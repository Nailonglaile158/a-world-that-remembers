"""C1 deterministic, compressed stream exports, independent of the working cache."""
from stats51 import *
def gz(b):return gzip.compress(b,compresslevel=3,mtime=0)
class Writer:
 def __init__(self,stage,name,binary=False):
  self.folder=BATCH/name;self.folder.mkdir(exist_ok=True)
  self.pfx=stage;self.ext='bin' if binary else 'jsonl'
  self.buf=bytearray();self.rows=0;self.chunk=0;self.out=[]
 def path(self):return self.folder/f'{self.pfx}-{self.chunk:03d}.{self.ext}.gz'
 def add(self,x):
  raw=x if isinstance(x,bytes) else enc(x)
  if len(self.buf)+len(raw)>60*1024**2:self.close()
  info=[str(self.path()),len(self.buf),len(raw)]
  self.buf.extend(raw);self.rows+=1
  return info
 def close(self):
  if not self.buf:return
  blob=gz(self.buf);assert len(blob)<=64*1024**2
  self.path().write_bytes(blob)
  self.out.append(dict(path=str(self.path()),rows=self.rows,bytes=len(blob),raw_size=len(self.buf),sha256=sha(blob),raw_sha256=sha(self.buf)))
  self.chunk+=1;self.buf.clear();self.rows=0
def ah(b,weights):
 if not weights:return None
 n=14*b*b
 cuts=[];alias=list(range(n));lo=[];hi=[]
 for i in range(n):
  x=i//b%b
  cuts.append(weights[((b-1-x) if i//(b*b)%2 else x)*b+i%b])
  (lo if cuts[-1]<1 else hi).append(i)
 while lo and hi:
  a,c=lo.pop(),hi.pop();alias[a]=c;cuts[c]-=1-cuts[a]
  (lo if cuts[c]<1 else hi).append(c)
 for i in lo+hi:cuts[i]=1.
 return sha(struct.pack('<%dd%di'%(n,n),*cuts,*alias))
def view(v):
 if v['K']>=25:
  e=v['edges'][50]
  return dict(K=25,why='KCAP',A=e[0],F=e[1],E=e[10],edge_count=51)
 return dict(**{k:v[k] for k in ['A','F','E','K','why']},edge_count=len(v['edges']))
def classify(v,job,row,j):
 b=job['B'];den=14*b*b;crit=300*den
 a=view(v)
 reason=a['why']
 possible=a['A']>crit or (a['A']==crit and (a['F']>0 and (reason=='timeout' or (v['edges'] and v['edges'][-1][11+1]!=0))))
 eligible=(row['inject'][j]>=0 if row['inject'] else False) if job['condition']=='M2' else possible
 m=dict(**a,at_risk=eligible,category=reason,source=reason,exposure=False)
 if reason in ['timeout','KCAP','H_safe']:return m
 e=v['edges'][-1];d=v['diag']
 A,F,z,q,l,r,x,y,out,raw,E,expect,kind,slot,ch=e
 m.update(trigger=e[12:15],side=z,q=q,value=out,expected=expect,slice_hex=raw)
 if reason!='data':return m
 assert d['before']<=b//2<d['after'] and d['wrong']!=d['goal']
 post=list(struct.unpack('<%dH'%b,bytes.fromhex(raw)))
 layer=(0,7,3,10)[(j-2)*2+z]
 start=layer*b*b
 pre=post[:];undo=post[:];parents=[]
 for addr,old,new in ch:
  if start<=addr<start+b:
   assert post[addr-start]==new
   pre[addr-start]=old
   if kind==0 and addr!=slot:undo[addr-start]=old;parents.append(addr)
 w=d['wrong']
 assert [s.count(w) for s in (pre,post,undo)]==[d['before'],d['after'],d['undo']]
 parent=bool(parents) and d['undo']<=b//2
 source='parent' if parent else 'flip' if kind else 'child' if start<=slot<start+b else 'unexplained'
 def loss(tag):
  p=d[tag]
  if not p:return None
  assert 0<=p[0]-A<=den and p[2]>E
  return dict(A=p[0],F=p[1],E=p[2],kind=p[3],dA=p[0]-A,dF=p[1]-F,dE=p[2]-E,dt=float.fromhex(p[4])-float.fromhex(v['clock']))
 lost=loss('lost');recover=loss('recover')
 duration='censored' if not lost else 'transient' if lost['dA']<=16 else 'later'
 cat=('parent_short' if duration=='transient' else 'parent_other') if parent else 'residue' if d['residue'] else 'flip' if kind else 'child_mixed'
 cfg=job['condition']
 lock=[]
 if cfg in ('IE','I','M2') and (cfg!='M2' or eligible):lock.append(job['cell'])
 if cfg in ('IE','E'):lock+=job['holes']
 def phys(i):
  x=i//b%b;return (b-1-x if i//(b*b)%2 else x)*b+i%b
 reads=[]
 if not kind:
  p=((slot//b-1)%(14*b))*b
  reads=[p+i for i in range(max(0,slot%b-3),min(b,slot%b+4))]
 m.update(category=cat,source=source,duration=duration,lost=lost,recovered=recover,parent=parent,
  lock_contact=any(phys(i) in lock for i in reads+list(range(start,start+b))),parent_ids=parents,
  pre=pre,post=post,undo=undo,votes=[d['before'],d['after'],d['undo']],exposure=bool(d['residue']),
  illegal=d['illegal'],erased=d['erased'],w=w,goal=d['goal'],right_censored=not lost)
 return m
def rejudge(v,b,h,input_id):
 src=input_id;level=0;last=0;K=0;fault=None;prev=[0,0];pos=0
 for n,e in enumerate(v['edges']):
  A,F,z,q,l,r,x,y,out,raw,E,expected,kind,slot,ch=e
  assert fault is None and q==1-prev[z] and pos<=E and E<=v['E']
  prev[z]=q;pos=E
  w=struct.unpack('<%dH'%b,bytes.fromhex(raw))
  if h>=2:
   word=9*q+194*(out//2)+784*(out%2)+3072*((out//2)^(out%2))
   assert w.count(word)==l==r and 2*l>b
  else:
   p=[t for t in w if t&5==q];s=[t>>3 for t in w if (t>>3)&5==q]
   assert len(p)==l and len(s)==r and 4*min(l,r)>=3*b
   assert sum(t>>1&1 for t in p)==x and sum(t>>1&1 for t in s)==y
   assert out==(-1 if 2*x==l or 2*y==r else 2*(2*x>l)+(2*y>r))
  if n%2==0:level=(2,2,3,1)[src]
  assert expected==level
  if z!=n%2:fault='order'
  elif out<0:fault='tie'
  elif level!=out:fault='data'
  else:
   last=A
   if z:src=level
   elif n:K+=1
 assert K==v['K'] and last==v['last']
 if v['why']=='timeout':assert v['A']-last==1024*14*b*b and not fault
 else:assert (fault or 'KCAP')==v['why'] and v['E']==pos
def export(group):
 stage=read(BATCH/(group+'.json'));assert stage['passed']
 writers={name:Writer(group,name,name=='boards') for name in ['env','runs','edges','boards','mechanism']}
 summaries=defaultdict(Counter);frame=[];prefix=[]
 prefix=read(BATCH/f'prefix_{group}.json')['blocks'] if group in ('3','4','3micro') else {}
 jobs=list(tasks(group))
 tic=time.monotonic()
 for t in jobs:
  job=loadjob(t);_,label,b,r,seed,g,cap,arm,_=t
  common=dict(batch=group,j=int(label=='X'),condition=label,B=b,r=r,seed=seed,block_id=str(seed))
  env={k:v for k,v in job.items() if k!='rows'}
  env.update(common)
  env.update(p_ppm=110000,layout=label,s=None,window=None,alias_hash=ah(b,job['weights']),
    lock_by_input=[row['inject'][4:] for row in job['rows']],injK=[row['inject'][:4] for row in job['rows']],
    prefix_key=sha(enc([seed,b,'X' if label=='X' else 'S',job['events']])),stage_seconds=stage['seconds'])
  if prefix:
   env['common_tape']=prefix[str(seed)]
   assert min(v['E'] for x in job['rows'] for v in x['runs'])>=env['common_tape']['E']
  writers['env'].add(env)
  for u,row in enumerate(job['rows']):
   for j,v in enumerate(row['runs']):
    h=READ[j];ident=dict(**common,input=IN[u],reader=h)
    rejudge(v,b,j,u)
    bd=bytes.fromhex(v['board']);loc=writers['boards'].add(bd)
    edgesha=hashlib.sha256()
    for n,e in enumerate(v['edges']):
     x=[e[10],*e[:10]];edgesha.update(enc(x))
     writers['edges'].add(dict(**ident,index=n,event=x,expect=e[11],kind=e[12],target=e[13],changes=e[14]))
    why=v['why'];fail=int(why not in ('KCAP','H_safe'))
    run={k:v[k] for k in ('A','F','E','K','why','bursts')}
    run.update(ident)
    run.update(cap=cap,T=v['A']/(14*b*b),clock_hex=v['clock'],clock=float.fromhex(v['clock']),last_correct=v['last'],
      effective_flips=v['eff'],stop_stage='timeout' if why=='timeout' else 'observe',delta=fail,L=v['K']+fail,
      edge_count=len(v['edges']),board_sha=sha(bd),edges_sha=edgesha.hexdigest(),board_ref=loc,cap_view=view(v),
      at_inject=bool(row['inject'] and row['inject'][j]>=0) if label=='M2' else None)
    writers['runs'].add(run)
    frame.append(' '.join(map(str,[key(t)+'_'+IN[u],h,len(v['edges']),v['A'],v['F'],v['K'],why,sha(bd),edgesha.hexdigest()])))
    if group in ('3micro','3','4') and j>=2:
     writers['mechanism'].add(dict(**ident,**classify(v,job,row,j)))
    for cname,a in [('original',run)]+([('cap25',run['cap_view'])] if group=='4' else []):
     for who in ('all',IN[u]):
      s=summaries[label,b,who,h,cname]
      s.update({'n':1,'K':a['K'],'A':a['A'],'positive':int(a['K']>0),a['why']:1})
 for w in writers.values():w.close()
 rows=[]
 for (label,b,u,h,c),s in summaries.items():
  rows.append(dict(group=group,condition=label,B=b,input=u,reader=h,cap_view=c,**dict(s),
   mean_K=s['K']/s['n'],mean_T=s['A']/(14*b*b*s['n']),cap_rate=s['KCAP']/s['n'],positive_rate=s['positive']/s['n']))
 put(BATCH/f'summary_{group}.json',rows)
 (BATCH/f'frames_{group}.sha256').write_text('\n'.join(frame)+'\n')
 put(BATCH/f'files_{group}.json',dict(shards=[z for w in writers.values() for z in w.out],seconds=time.monotonic()-tic))
 print('exported',group,len(frame),time.monotonic()-tic,flush=True)
if __name__=='__main__':
 check()
 for group in sys.argv[1:]:export(group)
