from base import *
import threading,queue,signal
from concurrent.futures import ThreadPoolExecutor
from s1_run import request
def host(data,k,t):
    case,u=cases39[k];i,e,h=struct.unpack('<iQ32s',t)
    q=parse(data).boards[u]
    assert i==case and e==q.final[0]
    runs=[]
    for p,s in enumerate(q.scores):
        raw=s.raw
        events=[list(a[:10])+[a[-1][:k[1]*2].hex()] for a in s.events]
        runs.append(dict(port=PORT[p],n=s.n,A=s.a,F=s.f,K=s.K,why=s.why,edges=events,raw=raw.hex(),sha256=sha(raw)))
    store(H/('%03d.json'%i),dict(id='%03d'%i,events=e,trajectory=h.hex(),ports=runs))
def run():
    assert not (P/'manifest.json').exists() and not list(P.glob('runs-*'))
    os.umask(0o077)
    check(P/'prelock.sha256')
    assert load('custody/s2.commit')['programs']==digest(P/'prelock.sha256')
    store(P/'dispatch.json',dict(start=time.time(),at=elapsed()))
    seal(P/'build.sha256',[*bin2.iterdir(),*src.glob('*.*'),H/'index.csv',P/'timer.json',P/'dispatch.json',P/'prelock.sha256',P/'build.json',P/'ledger.json',ROOT/'custody/s2.commit',ROOT/'gate1/seal.sha256'])
    check(P/'build.sha256')
    todo=queue.Queue()
    for pair in jread('queue.json'):
        todo.put((tuple(pair[0]),list(map(tuple,pair[1]))))
    done=queue.Queue(maxsize=16);cancel=threading.Event()
    pool=[subprocess.Popen([bin2/'pool'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) for _ in range(8)]
    def hard(*_):
        for p in pool:
            if p.poll() is None:p.kill()
        os._exit(124)
    signal.signal(signal.SIGALRM,hard);signal.setitimer(signal.ITIMER_REAL,7198-elapsed())
    start=time.monotonic()
    def process(i):
        p=pool[i]
        try:
            while not cancel.is_set():
                try:(g,b,r),keys=todo.get_nowait()
                except queue.Empty:break
                command=('U %d %d %d\n'%(b,g,r)).encode()+b''.join(struct.pack('<4i',k[2],k[3],*cases39.get(k,(0,0))) for k in keys)
                if elapsed()>=6900:cancel.set();break
                t=time.monotonic();out=request(p,command,len(keys))
                h={k:p.stdout.read(44) for k in keys if k in cases39}
                assert all(len(x)==44 for x in h.values())
                done.put((i,[g,b,r],time.monotonic()-t,keys,out,h))
        except BaseException as exc:
            cancel.set();done.put(exc)
        finally:done.put(None)
    with ThreadPoolExecutor(8) as team:
        for i in range(8):team.submit(process,i)
        jobs=finished=0;blocks=[];parts=[];f=None;fault=None
        def close():
            sh.update(bytes=f.tell(),jobs=len(sh['index']),endpoints=24*len(sh['index']))
            f.flush();os.fsync(f.fileno());f.close();sh['sha256']=digest(P/sh['file'])
            assert sh['bytes']+len(json.dumps(sh).encode())<=64*2**20
            store(P/(sh['file']+'.json'),sh)
        while finished<8:
            row=done.get()
            if row is None:finished+=1;continue
            if isinstance(row,BaseException):fault=row;continue
            i,key,wall,keys,bufs,h=row
            blocks.append(dict(worker=i,key=key,wall=wall))
            for k,buf in zip(keys,bufs):
                assert struct.unpack_from('<Qiii',buf)==k
                if not f or len(sh['index'])==80 or f.tell()+len(buf)>56*2**20:
                    if f:close()
                    name='runs-%03d.bin'%len(parts);f=(P/name).open('xb')
                    sh=dict(file=name,index=[]);parts.append(sh)
                sh['index'].append(dict(key=k,offset=f.tell(),bytes=len(buf),sha256=sha(buf)))
                f.write(buf);jobs+=1
                if k in h:host(buf,k,h[k])
            if len(blocks)%25==0:
                print('blocks',len(blocks),'jobs',jobs,'seconds',round(time.monotonic()-start,2),flush=True)
        if f:close()
    for p in pool:p.stdin.close()
    for p in pool:assert p.wait()==0
    assert not fault and jobs==3520 and len(blocks)==1556 and len(list(H.glob('???.json')))==68,(fault,jobs)
    store(P/'manifest.json',dict(stage=2,workers=[p.pid for p in pool],blocks=blocks,shards=parts,seconds=time.monotonic()-start,jobs=jobs,at=elapsed()))
    seal(H/'host.sha256',list(H.iterdir()))
    seal(P/'raw.sha256',[*P.glob('runs-*'),P/'manifest.json',H/'host.sha256',P/'build.sha256'])
    print('Stage 2 sealed',jobs,elapsed(),flush=True)
if __name__=='__main__':run()
