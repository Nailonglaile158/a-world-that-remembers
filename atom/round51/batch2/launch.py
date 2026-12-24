"""Batch 2 only. Invoke with /usr/bin/python3 -B batch2/launch.py from round51."""
import sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
import build51 as build,run51 as base,export51 as prior
import datetime,time,subprocess,os,queue,gzip,json,threading,collections,hashlib,shutil
from concurrent.futures import ThreadPoolExecutor
sha=build.sha;digest=build.digest;enc=base.enc
B=(6,10,14,18);PORTS=base.READ;C=list(range(30000,210001,20000))
CONTRACT='4e0bc29ae665514c11ad1ddad56e3dc5d52c71b662b42366793b2e2fc982da64'
KERNEL='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
CHECK='136fe8a49fd9528938d74a7d04f58918e19fdd1ea612d4322a03c1170c1a7999'
FLAGS='-O3 -std=c99 -fno-math-errno -ffp-contract=off'.split()
def now():return datetime.datetime.now().astimezone().isoformat()
def save(file,obj,lock=False):
 f=D/file
 f.parent.mkdir(parents=True,exist_ok=True)
 if lock:assert not f.exists()
 tmp=f.with_suffix('.tmp')
 with tmp.open('wb') as stream:
  stream.write(enc(obj));stream.flush();os.fsync(stream.fileno())
 tmp.replace(f)
 if lock:f.chmod(0o444)
def load(file):return base.read(D/file)
def verify():
 assert __debug__ and sys.version_info[:3]==(3,9,6)
 assert Path.cwd()==D.parent and digest('PREREGISTRATION_v1.1.md')==CONTRACT
 assert digest('BATCH1_SHA256SUMS.txt')==CHECK
 for line in Path('BATCH1_SHA256SUMS.txt').read_text().splitlines():
  h,p=line.split('  ',1);assert h==digest(p),p
def create_engine():
 verify()
 orig=build.source()
 assert sha(orig[:3797])==KERNEL
 data=orig.decode()
 def sub(a,b):
  nonlocal data
  assert data.count(a)==1,a
  data=data.replace(a,b)
 sub('static void run(int bound){','static int p_ppm;\nstatic void run(int bound){')
 sub('double total=model==1?1.825:2.32,cut=(model==1?.66:1.32)/total,lim=(model==1?.825:1.32)/total;',
 '''const double single=p_ppm==110000?1.32:(12LL*p_ppm)/1000000.0;
 const double total=p_ppm==110000?2.32:1.0+single;
 const double cut=single/total,lim=cut;''')
 sub('"%d%d%d%llu%d%d%d",&testmode,&b,&g,&seed,&cap,&arm,&record)==7){',
     '"%d%d%d%llu%d%d%d%d",&testmode,&b,&g,&seed,&cap,&arm,&record,&p_ppm)==8){\n  assert(g==0&&cap==25&&arm==0&&record==0&&(testmode==0||testmode==1)&&p_ppm>=0);')
 data=data.encode()
 assert data[:3797]==orig[:3797] and sha(data[:3797])==KERNEL
 (D/'engine_b2.c').write_bytes(data)
 subprocess.run(['cc',*FLAGS,'-x','c','-','-o',str(D/'worker')],input=data,check=True,env=dict(os.environ,TMPDIR=str(D),CLANG_MODULE_CACHE_PATH=str(D/'cache')))
 return {'source':sha(data),'binary':digest(D/'worker'),'prefix':KERNEL,'contract':CONTRACT,'flags':FLAGS,
  'cc':subprocess.check_output(['cc','--version']).decode(),'os':base.platform.platform(),'cpu':subprocess.check_output(['sysctl','-n','hw.model']).decode().strip(),'python':sys.version,'workers':8,'launch':digest(__file__)}
def seed(stage,p,b,r):
 if stage=='0H':return 760000000000+1000*b+10*r
 m={'1A':1,'1B':2,'test':9}[stage]
 return 5100000000000+10**10*m+10**6*(p//1000)+10000*b+10*r
class Pool:
 def __init__(self):
  self.q=queue.Queue();self.workers=[]
  self.stop=threading.Event()
  for _ in range(8):
   x=subprocess.Popen([D/'worker'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
   self.q.put(x);self.workers.append(x)
  self.executor=ThreadPoolExecutor(8)
 def get(self,t):
  if self.stop.is_set():return
  stage,p,b,r=t;assert type(p)==int and 0<=p<=2147483647
  rs=seed(*t);test=stage=='test'
  x=self.q.get()
  try:
   start=time.monotonic()
   base.dispatch(x,[int(test),b,0,rs,25,0,0,p])
   if test:
    info=x.stdout.readline().decode().split()
    assert len(info)==6 and info[0]=='FAST'
    w,s,n,h,e=map(int,info[1:]);assert w==b and s==rs and n==4000000 and h>0
    return dict(ppm=p,B=b,seed=rs,services=1000000,plans=n,skipped=h,events=e,mismatch=0)
   lines=[]
   while True:
    line=x.stdout.readline()
    if not line:raise RuntimeError(t)
    if line==b'DONE\n':break
    lines.append(line)
   obj=base.parse((stage,'S',b,r,rs,0,25,0,0),b''.join(lines))
   obj.update(j=p//1000,p_ppm=p,seconds=time.monotonic()-start)
   return obj
  finally:self.q.put(x)
 def close(self):
  self.stop.set()
  for p in self.workers:
   if p.poll() is None:p.terminate()
  self.executor.shutdown()
  for p in self.workers:p.wait()
def records(x):
 b=x['B'];D0=14*b*b
 for ui,row in enumerate(x['rows']):
  for j,v in enumerate(row['runs']):
   prior.rejudge(v,b,j,ui)
   assert v['why']!='H_safe' and v['E']==v['A']+v['F'] and v['bursts']==0 and v['eff']==v['F']
   assert (v['why']=='KCAP')==(v['K']==25)
   ed=[];h=hashlib.sha256()
   for n,e in enumerate(v['edges']):
    line=[e[10],*e[:10]]
    h.update(enc(line))
    ed.append(dict(index=n,event=line,expect=e[11],kind=e[12],target=e[13],changes=e[14]))
   why=v['why'];delta=int(why!='KCAP')
   board=bytes.fromhex(v['board'])
   summary=dict(input=row['input'],reader=PORTS[j],A=v['A'],F=v['F'],E=v['E'],effective_flips=v['eff'],K=v['K'],cap=25,T=v['A']/D0,
    clock_hex=v['clock'],clock=float.fromhex(v['clock']),last_correct=v['last'],bursts=0,delta=delta,L=v['K']+delta,
    edge_count=len(ed),edges_sha=h.hexdigest(),board_sha=sha(board),why=why,stop_stage='timeout' if why=='timeout' else 'observe',at_inject=None)
   yield summary,board,ed
def gates(pool,buildinfo):
 tic=time.monotonic()
 gate={'build':buildinfo,'start':now(),'historical':[],'pass':False}
 try:
  ref={}
  with gzip.open('batch1/runs/0H-000.jsonl.gz','rb') as f:
   for line in f:
    z=json.loads(line)
    if z['condition']=='S' and z['r']<2:ref[z['B'],z['r'],z['input'],z['reader']]=z
  assert len(ref)==128
  boards=gzip.decompress(Path('batch1/boards/0H-000.bin.gz').read_bytes())
  for x in pool.executor.map(pool.get,[('0H',110000,b,r) for b in B for r in (0,1)]):
   dig=[]
   for run,raw,ed in records(x):
    old=ref.pop((x['B'],x['r'],run['input'],run['reader']))
    for k,v in run.items():assert v==old[k],(k,v,old[k])
    assert old['seed']==x['seed']
    path,a,n=old['board_ref'];assert path=='batch1/boards/0H-000.bin.gz' and raw==boards[a:a+n]
    dig.append(run)
   gate['historical'].append(dict(B=x['B'],r=x['r'],seed=x['seed'],ports=dig,events=x['events'],mismatch=0))
  assert not ref
  gate['history_completed']=now()
  print('history: 8 jobs, 128 ports byte-exact',flush=True)
  gate['fast']=list(pool.executor.map(pool.get,[('test',p,b,0) for p in (30000,210000) for b in B]))
  gate.update({'pass':True,'end':now(),'seconds':time.monotonic()-tic})
  save('gate_b2.json',gate,True)
  print('FAST: 32M plans exact',flush=True)
 except BaseException as exc:
  gate['error']=repr(exc);save('gate_b2.json',gate,True);raise
def stage(pool,name,grid):
 assert load('gate_b2.json')['pass']
 if name=='1B':
  sel=load('selection.json')
  assert grid==sel['selected'] and digest(D/'selection.json')==(D/'selection.sha256').read_text().split()[0]
 n={'1A':24,'1B':32}[name];tic=time.monotonic();start=now()
 path=D/name;path.mkdir()
 files=[];jobs=[];summary=[];total=0
 for p in grid:
  pt=time.monotonic()
  tasks=[(name,p,b,r) for b in B for r in range(n)]
  bufs={k:bytearray() for k in ['env','runs','edges','boards']}
  counters=collections.Counter();ct=collections.defaultdict(collections.Counter)
  paths={k:f"{name}/{k}/{p:06d}."+('bin' if k=='boards' else 'jsonl')+'.gz' for k in bufs}
  for t,x in zip(tasks,pool.executor.map(pool.get,tasks)):
   _,_,b,r=t;rs=seed(*t)
   assert (x['B'],x['r'],x['seed'])==(b,r,rs)
   total+=x['events'];jobs.append([p,b,r,rs,x['events'],x['seconds']])
   ident=dict(batch=name,condition='S',p_ppm=p,j=p//1000,B=b,r=r,seed=rs,block_id=str(rs))
   env=dict(x);env.pop('rows');env.update(ident)
   env.update(layout='S',window=None,s=None,alias_hash=None,injK=[],lock_by_input=[],prefix_key=sha(enc([rs,p,b,x['events']])))
   bufs['env']+=enc(env);counters['env']+=1
   for v,raw,ed in records(x):
    key=dict(ident,input=v['input'],reader=v['reader'])
    v.update(ident);v['board_ref']=[paths['boards'],len(bufs['boards']),len(raw)]
    bufs['boards']+=raw;bufs['runs']+=enc(v);counters['runs']+=1;counters['boards']+=1
    for item in ed:bufs['edges']+=enc(dict(key,**item));counters['edges']+=1
    for u in ('all',v['input']):
     ct[b,v['reader'],u].update(dict(N=1,K=v['K'],A=v['A'],positive=int(v['K']>0),**{v['why']:1}))
  assert counters['env']==4*n and counters['runs']==64*n
  for key,buf in bufs.items():
   dst=D/paths[key];dst.parent.mkdir(exist_ok=True)
   body=gzip.compress(buf,compresslevel=3,mtime=0);assert len(body)<=64*1024**2
   dst.write_bytes(body)
   assert digest(dst)==sha(body)
   files.append(dict(path=paths[key],bytes=len(body),raw_bytes=len(buf),sha256=sha(body),raw_sha256=sha(buf),rows=counters[key]))
  for (b,h,u),s in ct.items():
   assert s['N']==(4*n if u=='all' else n)
   summary.append(dict(p=p,B=b,reader=h,input=u,**{k:s[k] for k in ['N','K','A','positive',*base.WHY[1:]]}))
  print(name,p,'jobs',len(jobs),'events',total,'seconds',round(time.monotonic()-pt,2),flush=True)
 assert len(jobs)==len(grid)*4*n and len({v[3] for v in jobs})==len(jobs)
 save(f'{name}/table.json',summary,True)
 info=dict(stage=name,grid=grid,start=start,end=now(),events=total,seconds=time.monotonic()-tic,n=n,files=files,jobs=jobs,job_columns=['p_ppm','B','r','seed','events','worker_seconds'],table_sha=digest(path/'table.json'))
 save(f'{name}/stage.json',info,True)
def main():
 buildinfo=create_engine()
 pool=Pool()
 try:
  gates(pool,buildinfo)
  stage(pool,'1A',C)
  from select_grid import seal
  grid=seal()
  stage(pool,'1B',grid)
 finally:pool.close()
if __name__=='__main__':main()
