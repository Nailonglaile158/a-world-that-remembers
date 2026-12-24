"""One-time locked Stage 1 producer. All eight workers must qualify before any T command."""
from s1_format import *
import ast,subprocess,time,platform,queue,tempfile
from concurrent.futures import ThreadPoolExecutor,as_completed
os.chdir(ROOT)
flags='-O3 -std=c99 -fno-math-errno -ffp-contract=off'.split()
frozen=ROOT.parent/'round50/r50_v3.py'
def put(name,obj):
    with (P/name).open('x') as f:
        json.dump(obj,f,indent=1);f.write('\n');f.flush();os.fsync(f.fileno())
def compile_pool(d):
    assert __debug__ and sys.version_info[:3]==(3,9,6) and sys.byteorder=='little'
    assert digest('GATE1_SHA256SUMS.txt')=='012120311c3001ff86a457e197e22249edaf34bf156d679138e1f6dbae4c9db5'
    assert digest('DESIGN_AND_PREREG_FINAL.md')=='a96b9dc98dc9463d966af3645e262b43ab702418ce203a87dcbbdd34e73b6ac2'
    for line in Path('GATE1_SHA256SUMS.txt').read_text().splitlines():
        h,path=line.split('  ',1);assert digest(path)==h
    assert digest(frozen)=='7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af'
    tree=ast.parse(frozen.read_bytes())
    kernel=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
            and getattr(n.targets[0],'id','')=='V2_C').split('typedef struct {int a,f')[0].encode()
    assert len(kernel)==3797 and sha(kernel)=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
    (d/'r.c').write_bytes(kernel+b'\n'+Path('src/s1_r.inc').read_bytes())
    ball=[next((8*bin(i^v).count('1')+k for k,v in enumerate(L) if bin(i^v).count('1')<=2),24) for i in range(4096)]
    (d/'balls.inc').write_text(','.join(map(str,ball))+',\n')
    env=dict(os.environ,TMPDIR=str(d),CLANG_MODULE_CACHE_PATH=str(d/'modules'))
    subprocess.run(['cc',*flags,'-I',str(d),'src/atom.c','src/s1_worker.c',str(d/'r.c'),'-o',str(d/'pool')],env=env,check=True)
    ctx=dict(MASK=2**64-1)
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and
         n.name in ('scheduled','mix','stream','cell')],type_ignores=[]),'R50','exec'),ctx)
    return ctx['scheduled'],dict(kernel=sha(kernel),flags=flags,compiler=subprocess.check_output(['cc','--version']).decode(),
        platform=platform.platform(),python=sys.version,hardware=subprocess.check_output(['sysctl','machdep.cpu.brand_string','hw.ncpu','hw.memsize']).decode(),
        build={str(x.name):digest(x) for x in [d/'r.c',d/'balls.inc',d/'pool',Path('src/atom.c'),Path('src/atom.h'),
                   Path('src/s1_worker.c'),Path('src/s1_r.inc'),Path('src/s1_run.py'),Path('src/s1_format.py')]})
def request(p,cmd,n=1):
    p.stdin.write(cmd);p.stdin.flush()
    out=[]
    for _ in range(n):
        length,=struct.unpack('<I',p.stdout.read(4))
        assert 0<length<=640*1024
        data=p.stdout.read(length);assert len(data)==length
        out.append(data)
    return out
def check_r(p,x):
    m,b,r=x['meta']['case']
    buf,=request(p,('R %d %d %d\n'%(b,dict(S=0,X=1,B=8,N=9)[m],r)).encode())
    j=parse(buf);assert j.seed==x['seed'] and j.sig[0]==x['meta']['events']
    a=history(j)
    for u,row in enumerate(x['rows']):
        assert row['input']==a[u]['input']
        for t,s in enumerate(row['runs']):
            y=a[u]['runs'][t]
            for k,v in s.items():assert v==y[k],(m,b,r,u,t,k,str(v)[:80],str(y[k])[:80])
            assert s==y
    return dict(case=[m,b,r],events=j.sig[0],seed=j.seed,packet=sha(buf),rows=sha(json.dumps(a,sort_keys=True).encode()),diff=0)
def check_g(p,x,schedule):
    spec=x['spec'];b=spec['B'];seq=[i for _,i in schedule(spec)]
    pack=lambda a:struct.pack('<%di'%len(a),*a)
    assert sha(pack(seq))==x['prefix_sha']
    cmd=('G %d %d %d\n'%(b,int(spec['s'],2),len(spec['holes']))).encode()+pack([len(seq)]+spec['holes']+seq)
    out,=request(p,cmd);n=28*b*b
    assert sha(out[-n:])==x['end_sha'] and struct.unpack('<i',out[-n-4:-n])[0]==x['services']
    edges=[list(e[:-1])+[e[-1].hex()] for e in struct.iter_unpack('<10i%ds'%(2*b),out[:-n-4])]
    assert edges==x['edges'],(x['key'],next(((e,f) for e,f in zip(edges,x['edges']) if e!=f),None))
    return dict(key=x['key'],prefix=x['prefix_sha'],end=x['end_sha'],edges=len(edges),services=x['services'],diff=0)
def run(d):
    started=time.monotonic()
    schedule,meta=compile_pool(d)
    old=[json.loads(x) for x in gzip.open('gate1/R32.jsonl.gz')]
    gs=[json.loads(x) for i,x in enumerate(gzip.open('gate1/G3.jsonl.gz')) if i in (0,65,66,1101,2114,4162,6210,8257)]
    assert len(gs)==8 and len(old)==32
    pool=[subprocess.Popen([str(d/'pool')],stdin=subprocess.PIPE,stdout=subprocess.PIPE) for _ in range(8)]
    def test(i):
        p=pool[i]
        return dict(worker=i,pid=p.pid,G=check_g(p,gs[i],schedule),R=[check_r(p,x) for x in old[i::8]])
    try:
        with ThreadPoolExecutor(8) as ex:
            meta['workers']=list(ex.map(test,range(8)))
            meta['seconds']=time.monotonic()-started
            if '--precheck' in sys.argv:
                print('R32 + G3 OK',flush=True);return
            put('preflight.json',meta)
            print('preflight OK',flush=True)
            start=time.monotonic();pending=queue.Queue()
            # Prioritize large blocks; the order of random streams is job-local.
            for item in sorted(ledger(),key=lambda z:-z[0][1]**2*len(z[1])):pending.put(item)
            ready=queue.Queue(maxsize=16)
            def process(i):
                p=pool[i]
                try:
                    while not pending.empty():
                        try:(g,b,r),keys=pending.get_nowait()
                        except queue.Empty:break
                        assert time.monotonic()-start<5700
                        t=time.monotonic()
                        out=request(p,('T %d %d %d\n'%(b,g,r)).encode(),len(keys))
                        ready.put((i,[g,b,r],time.monotonic()-t,keys,out))
                except BaseException as err:ready.put(err)
                finally:ready.put(None)
            for i in range(8):ex.submit(process,i)
            count=0;finished=0;shards=[];blocks=[];f=None
            while finished<8:
                row=ready.get()
                if row is None:finished+=1;continue
                if isinstance(row,BaseException):raise row
                i,key,elapsed,keys,out=row
                blocks.append(dict(worker=i,key=key,wall=elapsed))
                for k,buf in zip(keys,out):
                    assert struct.unpack_from('<Qiii',buf)==k
                    if f is None or len(sh['index'])==80 or f.tell()+len(buf)>56*1024**2:
                        if f:close()
                        name='runs-%03d.bin'%len(shards)
                        f=(P/name).open('xb')
                        sh=dict(file=name,index=[]);shards.append(sh)
                        def close():
                            sh.update(bytes=f.tell(),jobs=len(sh['index']),endpoints=24*len(sh['index']))
                            f.flush();os.fsync(f.fileno());f.close();sh['sha256']=digest(P/sh['file'])
                    sh['index'].append(dict(key=k,offset=f.tell(),bytes=len(buf),sha256=sha(buf)))
                    f.write(buf);count+=1
                if count%16==0:print(count,round(time.monotonic()-start,2),flush=True)
            close()
            assert count==272 and len(blocks)==92
            put('manifest.json',dict(stage=1,blocks=blocks,shards=shards,preflight=digest(P/'preflight.json'),
                        jobs=count,seconds=time.monotonic()-start,start_unix=time.time()-(time.monotonic()-start)))
    finally:
        for p in pool:p.stdin.close()
        for p in pool:assert p.wait()==0
if __name__=='__main__':
    assert not (P/'preflight.json').exists() and not list(P.glob('runs-*'))
    with tempfile.TemporaryDirectory(dir=P/'work') as tmp:run(Path(tmp))
