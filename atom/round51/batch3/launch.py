"""Batch 3. cd round51, /usr/bin/python3 -B batch3/launch.py. Never rerun inside a sealed archive."""
import sys
from pathlib import Path
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent))
from run51 import *
from blocks import indices
C=P/'cache'
def now():return datetime.datetime.now().astimezone().isoformat()
def lock(f,v):
 path=P/f
 with path.open('xb') as stream:
  stream.write(enc(v));stream.flush();os.fsync(stream.fileno())
 path.chmod(0o444)
def seed(b,r):return 5130000000000+10000*b+10*r
levels=[1.5,2,2.5,3,5]
shapes=['center','square','west','border']
profiles=[(h,w) for w in ['permanent','window'] for h in (shapes if w=='permanent' else shapes[1::2])]
design=[('uniform','permanent',1)]+[(h,w,s) for h,w in profiles for s in levels]+[('H1','permanent',None)]
def verify_old():
 check()
 for j,v in enumerate(['136fe8a49fd9528938d74a7d04f58918e19fdd1ea612d4322a03c1170c1a7999','82fa036801464277af9d03d6c35a037e68b0b2c33242f7dbe00e64dd721a7806'],1):
  file=Path(f'BATCH{j}_SHA256SUMS.txt')
  assert digest(file)==v
  for line in file.read_text().splitlines():
   h,p=line.split('  ',1);assert digest(p)==h,p
 assert digest('NEXT_FOR_GEMINI_b2.md')=='873e89947652b4e6517d6ea607ad5f1c7c695b198708ea606692c37f20c3e8ce'
def build():
 verify_old();data=source();assert sha(data[:3797])==KERNEL
 s=data.decode().split('int main(void)')[0]
 def rep(old,new):
  nonlocal s
  assert s.count(old)==1,old
  s=s.replace(old,new)
 rep('int a[324],f[324]','int first[324],a[324],f[324]')
 rep('static void environment(U seed){','''static int pattern,finiteWindow,walks;
static double factor;
static double slow_weight(int i){
 int h=B/2,u=i/B,y=i%B;
 int slow=pattern==1?(u==h&&y==h):pattern==2?((u==h||u==h-1)&&(y==h||y==h-1)):pattern==3?u==0:(u==0||y==0||y==B-1);
 return slow?1./factor:1.;
}
static void environment(U seed){''')
 rep('(i<B||i%B==0||i%B==B-1?.2:1.)','slow_weight(i)')
 rep('if((model==2||model==3)&&(!windowed||(!uniformOnly&&phase==1))&&q-i>=cuts[i])i=alias[i];',
 '''if(model&&(!finiteWindow||phase==1)){if(testmode==1)walks++;if(q-i>=cuts[i])i=alias[i];}''')
 rep('int gap=J.A-(c->last[p]?c->last[p]:phase*300*D);',
 '''if(!c->last[p])c->first[p]=J.A;
    int gap=J.A-(c->last[p]?c->last[p]:phase*300*D)-1;''')
 s+= (P/'driver.c').read_text()
 assert s.encode()[:3797]==data[:3797]
 (P/'engine_b3.c').write_text(s)
 assert sha((P/'engine_b3.c').read_bytes()[:3797])==KERNEL
 subprocess.run(['cc',*FLAGS,P/'engine_b3.c','-o',P/'worker'],check=True,env=dict(os.environ,TMPDIR=str(C),CLANG_MODULE_CACHE_PATH=str(C/'clang')))
 assert read('batch1/verification.json')['reserved']==44598
 streams={seed(b,r)+k for b in SS for r in range(48) for k in range(6)}
 assert len(streams)==1152 and len(design)==32
 return dict(kernel=KERNEL,contract=CONTRACT,flags=FLAGS,cc=subprocess.check_output(['cc','--version']).decode(),python=sys.version,
  cpu=subprocess.check_output(['sysctl','-n','hw.model']).decode().strip(),system=platform.platform(),workers=8,
  files={p:digest(P/p) for p in ['driver.c','launch.py','engine_b3.c','worker']},frozen=[(Path(p).name,h) for p,h in FILES.items()],
  helpers={p:digest(p) for p in ('build51.py','blocks.py','engine.c','run51.py')},streams=len(streams),
  design=design,seed_function='5130000000000+10000*B+10*r',seeds=[[b,r,seed(b,r)] for b in SS for r in range(48)],
  bootstrap={str(b):dict(stream=f'R51|boot|2|0|{b}',index_sha=sha(indices('2',0,b,48))) for b in SS})
def get(x,mode,b,i,rs):
 dispatch(x,[mode,b,i,rs])
 if mode in [1,2]:
  a=x.stdout.readline().decode().split();assert a and a[0]==('SNAP' if mode==2 else 'FAST') and list(map(int,a[1:4]))==[i,b,rs]
  if mode==2:
   assert len(a)==9
   return dict(id=i,B=b,seed=rs,snap_A=int(a[4]),inherited=int(a[5]),events=int(a[6]),memcmp_bytes=int(a[7]),clock=a[8],mismatch=0)
  assert len(a)==8 and int(a[4])==4000000 and int(a[7])==1000000
  return dict(id=i,B=b,seed=rs,plans=int(a[4]),hits=int(a[5]),events=int(a[6]),walker_services=int(a[7]),mismatch=0)
 lines=[]
 while True:
  a=x.stdout.readline()
  if not a:raise RuntimeError((mode,b,i,rs,x.poll()))
  if a==b'DONE\n':break
  lines.append(a)
 a=x.stdout.readline().split()
 assert a[0]==b'BIN'
 j,skipped,early,A,F,E,length=map(int,a[1:])
 assert j==i and E==A+F and length==14*b*b*12+432+48*b*b*28
 binary=x.stdout.read(length);assert len(binary)==length
 return b''.join(lines),binary,[skipped,early,A,F,E]
def gates(pool,procs,buildinfo):
 tic=time.monotonic()
 g=dict(start=now(),build=buildinfo,passed=False)
 def tests(cases):
  return list(pool.map(lambda t:get(procs[t[0]%8],*t[1]),enumerate(cases))) if len(cases)<=8 else tests(cases[:8])+tests(cases[8:])
 try:
  ref=reference(False)[0];validator2=validator(ref);counts=collections.Counter()
  tt=list(tasks('2H'));old=[]
  for t,(raw,binary,meta) in zip(tt,tests([(0,t[2],31 if t[5]==2 else 20,t[4]) for t in tt])):
   job=parse(t,raw);validator2(t,job,counts)
   v=ref[t[1],t[2],0];err=max(abs(a-b) for a,b in zip(v['weights'],job['weights']))
   assert err<=1e-12 and len(job['weights'])==t[2]**2
   endpoints=[]
   for row in job['rows']:
    for h,y in zip(READ,row['runs']):
     endpoints.append([row['input'],h,y['A'],y['F'],y['K'],y['why'],sha(bytes.fromhex(y['board'])),sha(b''.join(enc(e[:10]) for e in y['edges']))])
   old.append(dict(B=t[2],model=t[1],seed=t[4],weight_error=err,weights=job['weights'],ports=endpoints))
  assert counts['ports']==128
  g.update(history=old,counts=counts,history_end=now());del ref,validator2
  print('2H passed',counts,flush=True)
  snap=tests([(2,b,i,760000000000+b*1000+r*10) for i in (25,30) for b in SS for r in (0,1)])
  assert len(snap)==16 and all(v['inherited']==(v['B']==6) for v in snap)
  g.update(snapshot=snap,snapshot_end=now())
  print('snap passed',len(snap),flush=True)
  fast=tests([(1,b,20,873000000000+b*1000) for b in SS])
  g.update(fast=fast,end=now(),seconds=time.monotonic()-tic,passed=True)
  lock('gate_b3.json',g)
  print('fast passed',len(fast),flush=True)
 except BaseException as exc:
  g.update(error=repr(exc),passed=False);lock('gate_b3.json',g);raise

def formal(pool,procs):
 assert read(P/'gate_b3.json')['passed']
 start=now();tic=time.monotonic();stop=threading.Event()
 q=queue.Queue()
 for b in reversed(SS):
  for r in range(48):q.put((b,r))
 def worker(x):
  while not stop.is_set():
   try:b,r=q.get_nowait()
   except queue.Empty:return
   try:
    assert time.monotonic()-tic<86400
    if r%8==0:assert sum(p.stat().st_size for p in P.rglob('*') if p.is_file())<20*1024**3
    rs=seed(b,r);rows=[]
    for i in range(32):
     if stop.is_set():return
     t=time.monotonic()
     raw,binbuf,meta=get(x,0,b,i,rs)
     secs=time.monotonic()-t
     buf=struct.pack('<I',len(raw))+raw+binbuf
     path=C/f'{b}_{r}_{i}.gz'
     with path.open('xb') as f:f.write(gzip.compress(buf,1,mtime=0))
     rows.append([i,*meta,secs,sha(buf)])
    put(C/f'{b}_{r}.json',rows)
    print('B',b,'r',r,'jobs',32*(192-q.qsize()),'elapsed',round(time.monotonic()-tic,1),flush=True)
   except BaseException:
    stop.set();raise
 list(pool.map(worker,procs))
 jobs=[[b,r,seed(b,r),*row] for b in SS for r in range(48) for row in read(C/f'{b}_{r}.json')]
 jobs.sort(key=lambda x:(x[3],x[0],x[1]))
 assert len(jobs)==6144
 actual=sum(v[8]-v[4] for v in jobs)
 lock('execution.json',dict(start=start,end=now(),seconds=time.monotonic()-tic,executed=actual,logical=sum(v[8] for v in jobs),
  columns=['B','r','seed','id','saved_events','inherited','A','F','E','worker_seconds','capture_sha256'],jobs=jobs))
def main():
 assert not (P/'gate_b3.json').exists()
 C.mkdir()
 buildinfo=build();lock('contract.json',buildinfo)
 procs=[subprocess.Popen([P/'worker'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) for _ in range(8)]
 try:
  with ThreadPoolExecutor(8) as pool:
   gates(pool,procs,buildinfo);formal(pool,procs)
 finally:
  for p in procs:
   if p.poll() is None:p.terminate()
  for p in procs:p.wait()
if __name__=='__main__':main()
