"""One-time locked Stage 1 producer. All eight workers must qualify before any T command."""
from s1_format import *
import ast,subprocess,time,platform,queue,tempfile
from concurrent.futures import ThreadPoolExecutor,as_completed
os.chdir(ROOT)
def put(name,obj):
    with (P/name).open('x') as f:
        json.dump(obj,f,indent=1);f.write('\n');f.flush();os.fsync(f.fileno())
def request(p,cmd,n=1):
    p.stdin.write(cmd);p.stdin.flush()
    out=[]
    for _ in range(n):
        length,=struct.unpack('<I',p.stdout.read(4))
        assert 0<length<=1216*1024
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
    import common,shutil
    common.pin()
    assert shutil.disk_usage(ROOT).free>16*2**30
    for line in Path('gate1/seal.sha256').read_text().splitlines():
        h,f=line.split('  ',1);assert digest(f)==h
    assert json.loads(Path('gate1/verdict.json').read_text())['pass']
    assert Path('custody/s1.commit').exists() and not list(Path('custody').glob('s2*'))
    ticket=json.loads(Path("custody/s1.commit").read_text())
    assert ticket["sealed"]==digest("gate1/seal.sha256") and ticket["tasks"]==digest("gate1/tasks.json")
    assert time.time()-int(Path("gate1/start").read_text())<6000
    assert json.loads(Path('custody/s1.commit').read_text())['queue']==digest('gate1/queue.json')
    assert json.loads(Path('gate1/queue.json').read_text())==json.loads(json.dumps(sorted(ledger(),key=lambda z:-z[0][1]**2*len(z[1]))))
    meta=dict(gate=digest('gate1/seal.sha256'),commit=digest('custody/s1.commit'))
    pool=[subprocess.Popen([str(d/'pool')],stdin=subprocess.PIPE,stdout=subprocess.PIPE) for _ in range(8)]
    try:
        with ThreadPoolExecutor(8) as ex:
            meta['workers']=[p.pid for p in pool]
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
                        assert time.time()-int(Path("gate1/start").read_text())<6900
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
            assert count==272 and len(blocks)==84
            put('manifest.json',dict(stage=1,blocks=blocks,shards=shards,preflight=digest(P/'preflight.json'),
                        jobs=count,seconds=time.monotonic()-start,start_unix=time.time()-(time.monotonic()-start)))
    finally:
        for p in pool:p.stdin.close()
        for p in pool:assert p.wait()==0
if __name__=='__main__':
    assert not (P/'preflight.json').exists() and not list(P.glob('runs-*'))
    run(ROOT/'build')
    put('host_signatures.json',[[j.key,j.sig,j.group,[[q.final,q.shared,[sha(s.raw) for s in q.scores]] for q in j.boards]] for j in packets()])
    with (P/'raw.sha256').open('x') as f:
        for p in sorted(P.iterdir()):
            if p.name!='raw.sha256':print(digest(p),str(p.relative_to(ROOT)),sep='  ',file=f)
