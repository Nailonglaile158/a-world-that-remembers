from build51 import *
import time,json,random,gzip,struct,base64,zlib,itertools,collections,threading,queue,platform,traceback,datetime
from concurrent.futures import ThreadPoolExecutor
BATCH=Path('batch1')
SS=(6,10,14,18)
READ=('P2s','P3s','P2m','P3m')
IN=('00','01','10','11')
ARMS=('Ctrl','I','E','IE')
WHY=('','order','tie','data','KCAP','timeout','H_safe')
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()+b'\n'
def put(p,x):
 p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
 p.with_suffix('.tmp').write_bytes(enc(x));p.with_suffix('.tmp').replace(p)
def read(p):return json.loads(Path(p).read_bytes())
def tasks(group):
 for label in {'0H':['S','X'],'0N':['S','X'],'2H':['H1','H2'],'3micro':ARMS,'3':ARMS,'4':['S','M2']}[group]:
  for b in ((18,) if group=='3micro' else SS):
   for r in range(1 if group in ('3micro','2H') else 64):
    g={'S':0,'X':1,'H1':2,'H2':3,'M2':5}.get(label,4)
    arm=ARMS.index(label) if g==4 else 0
    seed={'0H':760000000000+g*10**9,'4':870000000000,'3micro':874000000000,'2H':870000000000+g*10**9}.get(group,0)+1000*b+10*r
    if group in ('0N','3'):seed=5100000000000+(4*10**10 if group=='3' else g*10**6)+10000*b+10*r
    rec=arm+1 if group=='3micro' else (5+(g==5) if group=='4' and b==18 and r==9 else 0)
    yield (group,label,b,r,seed,g,100 if group=='4' and g==0 and b>=14 else 25,arm,rec)
def key(t):return '_'.join(map(str,t[:4]))
def engine_id():
 data=source()
 return dict(contract=CONTRACT,kernel=KERNEL,compiled_source=sha(data),binary=digest('work/engine'),flags=FLAGS,cc=subprocess.check_output(['cc','--version']).decode(),python=sys.version,system=platform.platform(),model=subprocess.check_output(['sysctl','-n','hw.model']).decode().strip())
def dispatch(p,cmd):
 p.stdin.write((' '.join(map(str,cmd))+'\n').encode());p.stdin.flush()
def tests():
 info=engine_id()
 BATCH.mkdir(exist_ok=True)
 assert not (BATCH/'gate1.json').exists()
 put(BATCH/'build.json',info)
 for test in (1,2):
  tic=time.monotonic();results=[]
  with subprocess.Popen(['work/engine'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
   for b in SS:
    for r in range(test):
     cmd=[test,b,0 if test==1 else 3,760000000000+1000*b+10*r,25,0,0]
     dispatch(p,cmd)
     line=p.stdout.readline().decode().strip()
     print(line,flush=True)
     assert line.startswith('FAST ' if test==1 else 'SNAP '),cmd
     results.append(line)
   p.stdin.close();assert p.wait()==0
  fields='mode B seed paired_services skips events' if test==1 else 'mode B seed snapshot_A inherited_early_stop events compared_bytes clock_hex'
  put(BATCH/f'gate{test}.json',dict(fields=fields,results=results,seconds=time.monotonic()-tic,passed=True,**info))
def stream(stage,validate):
 assert read(BATCH/'build.json')==engine_id()
 for i in (1,2):assert read(BATCH/f'gate{i}.json')['passed']
 if stage not in ['0H','2H']:assert read(BATCH/'gate3.json')['passed']
 if stage=='3':assert read(BATCH/'3micro.json')['passed']
 folder=Path('work')/stage
 folder.mkdir(exist_ok=True)
 jobs=list(tasks(stage));tic=time.monotonic();events=0;skips=0;checks=collections.Counter()
 procs=[subprocess.Popen(['work/engine'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) for _ in range(min(8,len(jobs)))]
 avail=queue.Queue()
 for p in procs:avail.put(p)
 stop=threading.Event()
 def worker(t):
  if stop.is_set():return
  p=avail.get()
  try:
   group,label,b,r,seed,g,cap,arm,rec=t
   dispatch(p,(0,b,g,seed,cap,arm,rec))
   lines=[]
   while True:
    row=p.stdout.readline()
    if not row:raise RuntimeError(t)
    if row==b'DONE\n':break
    lines.append(row)
   return b''.join(lines)
  finally:avail.put(p)
 pool=ThreadPoolExecutor(len(procs))
 try:
  for n,(t,raw) in enumerate(zip(jobs,pool.map(worker,jobs)),1):
   obj=parse(t,raw)
   if validate:validate(t,obj,checks)
   (folder/key(t)).write_bytes(gzip.compress(raw,compresslevel=1,mtime=0))
   events+=obj['events'];skips+=obj['skips']
   if n%32==0 or n==len(jobs):
    print(stage,n,round(time.monotonic()-tic,2),events,flush=True)
 finally:
  stop.set()
  for p in procs:
   if p.poll() is None:p.terminate()
  pool.shutdown()
  for p in procs:p.wait()
 elapsed=time.monotonic()-tic
 put(BATCH/(stage+'.json'),dict(passed=True,jobs=len(jobs),events=events,skips=skips,seconds=elapsed,rate=events/elapsed,checks=checks,end=datetime.datetime.now().astimezone().isoformat()))
def parse(t,raw):
 group,label,b,r,seed,g,cap,arm,rec=t
 lines=iter(raw.decode().splitlines())
 rs,a,f,e,cell,word,nh,hits,*holes=map(int,next(lines).split())
 assert rs==seed and nh==len(holes)
 weights=list(map(float.fromhex,next(lines).split()))
 rows=[]
 for u in IN:
  inj=list(map(int,next(lines).split()));runs=[]
  for reader in READ:
   x=next(lines).split()
   A,F,eff,bursts,E,K,why,last=map(int,x[:8])
   n,wrong,goal,slice_,before,after,undo,residue,illegal,erased=map(int,x[9:19])
   def point(i):
    if int(x[i+2])==0:return None
    return [*map(int,x[i:i+4]),x[i+4]]
   edges=[]
   for k in range(n):
    z=next(lines).split();s=list(map(int,z[:14]))
    ch=[list(map(int,z[i:i+3])) for i in range(15,len(z),3)]
    assert len(ch)==s[-1]
    edges.append([*s[:9],z[14],*s[9:13],ch])
   assert why in range(1,7) and len(x[-1])==56*b*b
   runs.append(dict(K=K,why=WHY[why],A=A,F=F,E=E,eff=eff,bursts=bursts,last=last,clock=x[8],board=x[-1],edges=edges,
    diag=dict(wrong=wrong,goal=goal,slice=slice_,before=before,after=after,undo=undo,residue=residue,illegal=illegal,erased=erased,lost=point(19),recover=point(24))))
  rows.append(dict(input=u,inject=inj,runs=runs))
 assert not list(lines)
 return dict(batch=group,condition=label,B=b,r=r,seed=seed,cap=cap,cell=cell,word=word,holes=holes,weights=weights,rows=rows,events=e,skips=hits,A=a,F=f)
def loadjob(t):return parse(t,gzip.decompress((Path('work')/t[0]/key(t)).read_bytes()))
def reference(historical):
 file=R50 if historical else AUD
 d=read(file+'_results.json')
 return {(x['group'],x['B'],x['r']):x for x in d['groups']},d['stats']
def validator(ref):
 def checkone(t,x,count):
  group,label,b,r,seed,g,cap,arm,rec=t
  if group=='3micro' and label!='IE':return
  v=ref[('M1' if group=='3micro' else label,b,r)]
  assert seed==v['seed']==x['seed']
  hist=group=='0H'
  if not hist:
   for k in ('cell','holes','word','weights'):assert v[k]==x[k],(t,k)
  count['seed']+=1
  for a,c in zip(x['rows'],v['rows']):
   assert a['input']==c['input']
   if not hist:assert a['inject']==c['inject'],(t,'inject')
   for j,(y,z) in enumerate(zip(a['runs'],c['runs'][:4])):
    def verify(k,left,right):
     if left!=right:raise AssertionError((t,a['input'],READ[j],k,str(left)[:140],str(right)[:140]))
    for k in ['K','why','bursts']:verify(k,y[k],z[k])
    verify('A',y['A'],z['act']);verify('F',y['F'],z['flips' if hist else 'attempts'])
    verify('eff',y['eff'],z['flips'])
    verify('clock',float(format(float.fromhex(y['clock']),'.9f' if hist else '.12g')),z['clock'])
    verify('board',bytes.fromhex(y['board']),zlib.decompress(base64.b64decode(z['raw'])))
    verify('edges',[e[:9]+([0] if hist else [])+[e[9]] for e in y['edges']],z['events'])
    count['ports']+=1;count['edges']+=len(y['edges']);count['board_bytes']+=len(y['board'])//2
 return checkone

