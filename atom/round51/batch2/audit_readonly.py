"""Read-only Python 3.9 audit. No project imports, no compiler, no trajectory generation."""
from pathlib import Path
import json,hashlib,math,random,collections,sys,gzip,itertools,struct
P=Path(__file__).resolve().parent
H=('P2s','P3s','P2m','P3m')
W=(6,10,14,18)
X=('00','01','10','11')
R=20000
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(x):return (P/x).read_bytes()
def load(x):return json.loads(raw(x))
def code(x):return (json.dumps(x,separators=(',',':'))+'\n').encode()
def recs(f):
 with gzip.open(P/f,'rb') as stream:
  for line in stream:yield json.loads(line)
def close(a,b):
 if a is None or b is None:assert a==b,(a,b)
 else:assert math.isclose(a,b,rel_tol=2e-11,abs_tol=2e-12),(a,b)
def ci(values,expected,d=40):
 v=sorted(x for x in values if x is not None);n=len(v)
 assert n==expected[3],(n,expected)
 assert (n>0 and v[0]==v[-1])==expected[4] or (n and abs(v[-1]-v[0])<1e-12)
 if n<19000:assert expected[1:3]==[None,None]
 else:
  close(v[math.ceil(n/d)-1],expected[1]);close(v[math.ceil((d-1)*n/d)-1],expected[2])
def gate():
 g=load('gate_b2.json');assert g['pass']
 assert sha(raw('engine_b2.c')[:3797])==g['build']['prefix']=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
 assert sha(raw('../PREREGISTRATION_v1.1.md'))==g['build']['contract']=='4e0bc29ae665514c11ad1ddad56e3dc5d52c71b662b42366793b2e2fc982da64'
 assert sha(raw('engine_b2.c'))==g['build']['source']
 assert sha(raw('worker'))==g['build']['binary'] and sha(raw('launch.py'))==g['build']['launch']
 assert sha(raw('select_grid.py'))==load('selection.json')['script_sha256']
 assert g['build']['flags']=='-O3 -std=c99 -fno-math-errno -ffp-contract=off'.split()
 old={(v['B'],v['r'],v['reader'],v['input']):v for v in recs('../batch1/runs/0H-000.jsonl.gz') if v['r']<2 and v['condition']=='S'}
 boards=gzip.decompress(raw('../batch1/boards/0H-000.bin.gz'))
 assert len(old)==128
 for j in g['historical']:
  for v in j['ports']:
   z=old.pop((j['B'],j['r'],v['reader'],v['input']))
   assert z['seed']==j['seed'] and all(z[k]==x for k,x in v.items())
   _,a,n=z['board_ref'];assert sha(boards[a:a+n])==v['board_sha']
 assert not old and len(g['historical'])==8 and len(g['fast'])==8
 for t in g['fast']:assert t['mismatch']==0 and t['services']>=1000000 and t['plans']==4*t['services']
 assert {(t['ppm'],t['B']) for t in g['fast']}==set(itertools.product((30000,210000),W))
def selection():
 sel=load('selection.json');a=load('1A/stage.json')
 assert sha(raw('selection.json'))==raw('selection.sha256').decode().split()[0]
 assert sel['table_sha256']==sha(raw('1A/table.json')) and sel['coarse_manifest_sha256']==sha(raw('1A/stage.json'))
 grid=list(range(30000,210001,20000));assert sel['coarse']==grid and len(a['jobs'])==960
 counts=collections.Counter();sums=collections.Counter();cap=collections.Counter()
 for p in grid:
  for x in recs('1A/runs/%06d.jsonl.gz'%p):
   key=p,x['reader'],x['B']
   counts[key]+=1;sums[key]+=x['K'];cap[key]+=x['why']=='KCAP'
 assert len(counts)==160 and set(counts.values())=={96}
 for v in sel['coarse_totals']:
  k=v['p'],v['reader'],v['B']
  assert v['K']==sums[k] and v['KCAP']==cap[k]
 expected=set([110000]);events=[]
 for h in H:
  for w in W[:-1]:
   y=[sums[p,h,w+4]-sums[p,h,w] for p in grid]
   sign=lambda x:(x>0)-(x<0)
   last=None
   for i,v in enumerate(y):
    if i and sign(v)!=sign(y[i-1]):
     events.append((h,w,grid[i-1],grid[i],'one_zero' if not (v and y[i-1]) else 'opposite'))
    if v:
     if last is not None and i>last+1 and sign(v)!=sign(y[last]):
      events.append((h,w,grid[last],grid[i],'zero_platform'))
     last=i
  if h.endswith('m'):
   for l,r in zip(grid,grid[1:]):
    if (sums[l,h,18]<=96)!=(sums[r,h,18]<=96):events.append((h,18,l,r,'mean_K_at_one'))
   v=sel['coverage'][h];assert v['low_ok']==(cap[grid[0],h,18]/96>=.9) and v['high_ok']==(sums[grid[-1],h,18]<=96)
 for _,_,a,b,_ in events:expected.update(range(a,b+1,5000))
 assert sorted(events)==sorted((e['reader'],e['width'][0],*e['p'],e['kind']) for e in sel['reasons'])
 assert sorted(expected)==sel['selected'] and sha(code(sorted(expected)))==sel['selected_sha256']
 return sorted(expected)
def endpoints(stage,p,files,seen):
 n,m=(24,1) if stage=='1A' else (32,2)
 def name(t):return f"{stage}/{t}/{p:06d}."+('bin.gz' if t=='boards' else 'jsonl.gz')
 for name1 in ('boards','env','runs','edges'):
  f=name(name1);blob=raw(f);z=files[f]
  assert sha(blob)==z['sha256'] and len(blob)==z['bytes']<=64*2**20
  body=gzip.decompress(blob);assert sha(body)==z['raw_sha256'] and len(body)==z['raw_bytes']
  if name1=='boards':boards=body
  else:assert body.count(b'\n')==z['rows']
 data=collections.defaultdict(list)
 env=iter(recs(name('env')));runs=iter(recs(name('runs')));edges=iter(recs(name('edges')))
 ne=0;offset=0;tab=collections.defaultdict(collections.Counter);jobs=[]
 for b,r in itertools.product(W,range(n)):
  seed=5100000000000+10000000000*m+p//1000*1000000+b*10000+10*r
  assert seed not in seen;seen.add(seed)
  st=next(env)
  assert (st['seed'],st['B'],st['r'],st['p_ppm'])==(seed,b,r,p)
  assert st['events']==st['A']+st['F'];last=0
  assert st['block_id']==str(seed) and st['condition']=='S' and st['cap']==25 and st['batch']==stage and st['j']==p//1000
  assert st['prefix_key']==sha(code([seed,p,b,st['events']]))
  jobs.append([p,b,r,seed,st['events'],st['seconds']])
  for u,h in itertools.product(X,H):
   v=next(runs)
   key=(stage,p,b,r,seed,h,u)
   cols=['batch','p_ppm','B','r','seed','reader','input']
   assert tuple(v[k] for k in cols)==key
   assert v['why'] in ('KCAP','timeout','data','order','tie')
   assert v['E']==v['A']+v['F'] and v['K']<=25 and v['L']==v['K']+(v['why']!='KCAP')
   assert v['delta']==int(v['K']<25) and v['T']==v['A']/(14*b*b) and v['clock']==float.fromhex(v['clock_hex'])
   assert v['block_id']==str(seed) and v['condition']=='S' and v['j']==p//1000 and v['cap']==25
   assert v['effective_flips']==v['F'] and v['bursts']==0
   for inp in ('all',u):
    tab[b,h,inp].update({'K':v['K'],'N':1,'A':v['A'],'positive':int(v['K']>0),v['why']:1})
   last=max(last,v['E']);assert (v['K']==25)==(v['why']=='KCAP')
   f,i,l=v['board_ref'];assert f==name('boards') and i==offset and l==28*b*b
   assert sha(boards[i:i+l])==v['board_sha'];offset+=l
   data[h,b].append(v['K'])
   digest=hashlib.sha256();k=0;fault=None;src=int(u,2);correct=0;ph=[0,0];prev_e=prev_a=prev_f=0
   for j in range(v['edge_count']):
    row=next(edges);ne+=1;assert row['index']==j and tuple(row[t] for t in cols)==key
    seq=row['event'];digest.update(code(seq))
    E,A,F,z,q,cl,cr,x,y,val,s=seq
    assert not fault and E==A+F<=v['E'] and q!=ph[z];ph[z]=q
    assert prev_e<=E and prev_a<=A<=v['A'] and prev_f<=F<=v['F']
    prev_e,prev_a,prev_f=E,A,F
    words=struct.unpack('<%dH'%b,bytes.fromhex(s))
    if h.endswith('m'):
     bit0,bit1=divmod(val,2)
     assert (x,y)==(bit0*cl,bit1*cr) and 0<=val<=3 and words.count(q*9+bit0*194+bit1*784+3072*(bit0^bit1))==cl==cr>b//2
    else:
     cols2=[[w>>j for w in words if ((w>>j)&5)==q] for j in (0,3)]
     assert [len(g) for g in cols2]==[cl,cr] and min(cl,cr)*4>=3*b
     assert [sum((w>>1)&1 for w in g) for g in cols2]==[x,y]
     assert val==(-1 if x*2==cl or y*2==cr else 2*int(2*x>cl)+int(2*y>cr))
    if not j%2:target=[2,2,3,1][src]
    assert row['expect']==target
    if z!=j%2:fault='order'
    elif val<0:fault='tie'
    elif val!=target:fault='data'
    else:
     correct=A
     if z:src=target
     elif j:k+=1
   assert k==v['K'] and correct==v['last_correct'] and digest.hexdigest()==v['edges_sha']
   if not fault and k!=25:assert v['why']=='timeout' and v['A']==correct+1024*14*b*b
   else:assert v['why']==(fault or 'KCAP') and v['E']==E
  assert last==st['events']
 assert offset==len(boards) and all(next(it,None) is None for it in (env,runs,edges))
 for row in load(stage+'/table.json'):
  if row['p']!=p:continue
  c=tab.pop((row['B'],row['reader'],row['input']))
  for field in ('N','K','A','positive','KCAP','tie','data','order','timeout','H_safe'):assert c[field]==row[field]
 assert not tab
 return data,ne,jobs

def boot(stage,p,data,stats,qmax):
 n=(24 if stage=='1A' else 32)
 stage_stats=stats['points'][str(p)]['ports']
 # Pack four ports into one integer. 16-bit fields cannot overflow for n<=32.
 draws={};ixmap={}
 for b in W:
  name=f'R51|boot|{stage}|{p//1000}|{b}'
  rng=random.Random(int.from_bytes(hashlib.sha256(name.encode()).digest(),'big'))
  idx=bytes(rng.choices(range(n),k=R*n))
  ixmap[b]=idx
  assert sha(idx)==next(v for v in stats['bootstrap'] if v['text']==name)['sha256']
  values=[]
  for r in range(n):
   pack=0
   for h in H:
    z=data[h,b][r*4:r*4+4]
    for v in (sum(z),sum(k<25 for k in z),z.count(0)):pack=(pack<<16)+v
   values.append(pack)
  draws[b]=[sum(values[k] for k in idx[r:r+n]) for r in range(0,len(idx),n)]
 for reader_index,h in enumerate(H):
  ports=stage_stats[h];sums={};rates={};omits={}
  for b in W:
   vals=data[h,b];lev=ports['levels'][str(b)]
   d=collections.Counter(vals);F=4*n-d[25]
   L=sum(vals)+F
   close(sum(vals)/(4*n),lev['K'][0])
   close(F/L,lev['lambda'][0])
   close((F-d[0])/(L-4*n) if L>4*n else None,lev['lambda_no1'][0])
   for start,end,m in [(1,1,'h1'),(2,5,'h2_5'),(6,15,'h6_15'),(16,25,'h16_25')]:
    den=sum(max(0,min(k+(k<25),end)-start+1) for k in vals)
    num=sum(start<=k+1<=end and k<25 for k in vals)
    close(num/den if den else None,lev[m][0])
   for t,v in enumerate(lev['km'],1):
    alive=sum(k>=t-1 for k in vals)
    assert v['Y']==alive and v['d']==d[t-1]
    close(d[t-1]/alive if alive else None,v['h'][0]);close((alive-d[t-1])/(4*n),v['S'][0])
   shift=(3-reader_index)*48
   reps=[(q>>shift)&((1<<48)-1) for q in draws[b]]
   sums[b]=[z>>32 for z in reps];rr=[];oo=[]
   for z in reps:
    k=z>>32;f=(z>>16)&65535;l=k+f;zero=z&65535
    rr.append(f/l);oo.append((f-zero)/(l-4*n) if l>4*n else None)
   rates[b]=rr;omits[b]=oo
   ci(rr,lev['lambda']);ci(oo,lev['lambda_no1'])
   ci((z/(4*n) for z in sums[b]),lev['K'])
   ci((1-((z>>16)&65535)/(4*n) for z in reps),lev['cap'])
   ci((1-(z&65535)/(4*n) for z in reps),lev['positive'])
   if stage=='1B' and p==110000:
    # Independent per-cycle risk sets for the preselected test. One byte per t, at most 128 alive.
    hist=[sum(1<<(8*k) for k in vals[i:i+4]) for i in range(0,4*n,4)]
    index=ixmap[b]
    freq=[sum(hist[j] for j in index[i:i+n]) for i in range(0,len(index),n)]
    alive=[4*n]*R
    for lo,hi,metric in [(1,1,'h1'),(2,5,'h2_5'),(6,15,'h6_15'),(16,25,'h16_25')]:
     start=alive;ex=[0]*R
     for t in range(lo,hi+1):
      ex=[a+y for a,y in zip(ex,alive)]
      fail=[(z>>(8*(t-1)))&255 for z in freq]
      ci((f/y if y else None for f,y in zip(fail,alive)),lev['km'][t-1]['h'])
      alive=[y-f for y,f in zip(alive,fail)]
      ci((y/(4*n) for y in alive),lev['km'][t-1]['S'])
     ci(((a-z)/y if y else None for a,z,y in zip(start,alive,ex)),lev[metric])
  for i,(a,b) in enumerate(zip(W,W[1:])):
   z=ports['edges'][i];observed=(sum(data[h,b])-sum(data[h,a]))/(4*n)
   close(observed,z['K'][0]);delta=[(r-l)/(4*n) for r,l in zip(sums[b],sums[a])]
   ci(delta,z['K'])
   if stage=='1B' and h.endswith('m'):
    for j,x in enumerate(delta):qmax[j]=max(qmax[j],abs(x-observed))
  for tag,rates0 in [('fit',rates),('sensitivity',omits)]:
   reg=ports[tag];drop=int(tag=='sensitivity')
   elig=True;values=[]
   for b in W:
    v=data[h,b];x=ports['levels'][str(b)]['lambda_no1' if drop else 'lambda'][0]
    count=sum(any(drop<=k<25 for k in v[j:j+4]) for j in range(0,4*n,4))
    if count<5 or not x or x==1:elig=False
    values.append(x)
   if all(x and x<1 for x in values) and max(values)>min(values):
    y=list(map(math.log,values));beta=(3*y[0]+y[1]-y[2]-3*y[3])/40
    intercept=sum(y)/4+12*beta
    res=[q-intercept+beta*b for b,q in zip(W,y)]
    r2=1-sum(a*a for a in res)/sum((a-sum(y)/4)**2 for a in y)
    for k,x in zip(('alpha','beta','exp_m4beta','R2','max_abs'),(intercept,beta,math.exp(-4*beta),r2,max(map(abs,res)))):
     close(x,reg['coef'][k][0])
   else:elig=False
   slopes=[]
   for v in zip(*(rates0[b] for b in W)):
    if all(x and 0<x<1 for x in v) and max(v)>min(v):
     a,b,c,d=map(math.log,v)
     slopes.append((3*a+b-c-3*d)/40)
   den=80 if stage=='1B' and p==110000 and h.endswith('m') else 40
   close(reg['confidence'],1-2/den)
   ci(slopes,reg['coef']['beta'],den)
   if len(slopes)<19000:elig=False
   grade='INELIGIBLE' if not elig else 'COMPATIBLE' if reg['coef']['beta'][1]>0 and r2>=.95 and max(map(abs,res))<=math.log(1.5) else 'NOT_COMPATIBLE'
   assert reg['decision']==grade
def cross(grid,stats,radius):
 close(radius,stats['half_width']);assert stats['family_size']==6*len(grid)
 parts=[list(v for _,v in g) for _,g in itertools.groupby(enumerate(grid),lambda kv:kv[1]-5000*kv[0])]
 assert parts==stats['cross']['parts']
 found=[]
 for i,g in enumerate(parts):
  for k,a in enumerate(W[:-1]):
   for h in H[2:]:
    confirmed=[]
    for p in g:
     row=stats['points'][str(p)]['ports'][h]['edges'][k]
     value=row['K'][0];lo,hi=row['sim'];close(lo,value-radius);close(hi,value+radius)
     if abs(value)>radius:confirmed.append((p,1 if value>0 else -1))
    for (l,u),(r,v) in zip(confirmed,confirmed[1:]):
     if u!=v:found.append((i,a,h,l,r,u,v))
 reported=[(c['part'],c['edge'][0],c['reader'],x['left'],x['right'],*x['direction']) for c in stats['cross']['curves'] for x in c['brackets']]
 assert sorted(reported)==sorted(found)
 return len(found)
def audit(stages):
 assert __debug__
 gate();grid=selection()
 summary={'gate_cases':8,'gate_plans':32000000,'selected':grid,'H_safe':0,'missing':0}
 seen=set()
 for stage in stages:
  info=load(stage+'/stage.json')
  files={v['path']:v for v in info['files']}
  st=load(stage+'/stats.json')
  qmax=[0.0]*R;ne=0;jobs=[]
  assert info['grid']==(list(range(30000,210001,20000)) if stage=='1A' else grid)
  for p in info['grid']:
   data,e,tasks=endpoints(stage,p,files,seen);ne+=e;jobs.extend(tasks)
   boot(stage,p,data,st,qmax)
  frame_file=P/stage/'frames.sha256'
  if frame_file.exists():
   with frame_file.open() as stream:
    for ppm in info['grid']:
     for v in recs('%s/runs/%06d.jsonl.gz'%(stage,ppm)):
      key=f"{stage}_S_{ppm//1000}_{v['B']}_{v['r']}_{v['input']}"
      assert stream.readline().split()==[key,v['reader'],str(v['edge_count']),str(v['A']),str(v['F']),str(v['K']),v['why'],v['board_sha'],v['edges_sha']]
    assert not stream.read()
  assert jobs==info['jobs'] and sum(x[4] for x in jobs)==info['events'] and len(files)==4*len(info['grid'])
  if stage=='1B':
   assert info['start']>=load('selection.json')['sealed_at']>=load('1A/stage.json')['end']
   summary['q95']=sorted(qmax)[18999]
   summary['brackets']=cross(grid,st,summary['q95'])
  summary[stage]={'points':len(info['grid']),'jobs':len(info['jobs']),'edges':ne,'ports':len(info['jobs'])*16}
 assert len(seen)==sum(summary[s]['jobs'] for s in stages)
 assert len({x+k for x in seen for k in range(6)})==6*len(seen)
 if (P/'manifest.json').exists():
  for path,h in load('manifest.json')['sha256'].items():assert sha(raw(path))==h,path
 print(json.dumps(summary,sort_keys=True))
if __name__=='__main__':audit(sys.argv[1:] or ['1A','1B'])
