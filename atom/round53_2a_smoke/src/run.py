"""Round 53 2A exploratory smoke. One resident C pool, static trial matrix."""
from build import *
import time,json,struct,platform,queue
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
cases=[(0,),(1,),(2,3),(10,11),(4,5),(8,9)]
def ledger():
    for g,names in enumerate(cases):
        for b in ((10,14,18) if g==0 else (6,10,14,18) if g==5 else (18,)):
            for r in range(4):
                seed=5310000000000+10000000*g+10000*b+10*r
                yield g,b,r,[(seed,b,c,a) for c in names for a in range(3)]
def run(out):
    os.chdir(root);out=Path(out)
    assert out in (Path('data'),Path('replay'))
    out.mkdir(exist_ok=True);assert not any(out.iterdir())
    start=time.monotonic()
    unit=compile_worker()
    gate=subprocess.check_output(['build/pool','gate'])
    assert len(gate.splitlines())==648 and all(x.endswith(b',1,8,7,7,7,7') for x in gate.splitlines())
    (out/'zero.csv').write_bytes(b'arm,B,test,reverse_y,input,ok,active,P2m,P3m,P2d,P3d\n'+gate)
    todo=list(ledger());seeds=[k[0][0] for g,b,r,k in todo]
    assert len(set(i+h for i in seeds for h in range(6)))==264 and all(str(i).startswith('5310') for i in seeds)
    pinned={f:sha(f) for f in ['src/build.py','src/patch.inc','src/worker.c','src/run.py','DESIGN_2A_SMOKE.md']}
    lock=dict(started=time.time(),platform=platform.platform(),python=sys.version,compiler=subprocess.check_output(['cc','--version']).decode(),
        flags=flags,unit=unit,hardware=subprocess.check_output(['sysctl','machdep.cpu.brand_string','hw.ncpu','hw.memsize']).decode(),
        files=pinned,keys=todo,gate=sha(out/'zero.csv'),build_gate_seconds=time.monotonic()-start)
    (out/'lock.json').write_text(json.dumps(lock,indent=1)+'\n')
    print('gate OK',flush=True)
    tasks=queue.Queue()
    for item in sorted(todo,key=lambda t:-(t[1]**2)*[4,4,7,6,3,1][t[0]]):tasks.put(item)
    start=time.monotonic()
    def worker(i):
        result=[]
        with subprocess.Popen(['build/pool'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
            while True:
                try:g,b,r,keys=tasks.get_nowait()
                except queue.Empty:break
                t=time.monotonic()
                p.stdin.write(('%d %d %d\n'%(g,b,r)).encode());p.stdin.flush()
                name='g%d-B%02d-r%d.bin'%(g,b,r)
                with (out/name).open('xb') as f:
                    for key in keys:
                        h=p.stdout.read(4);n,=struct.unpack('<I',h);assert n<=640*1024
                        buf=p.stdout.read(n)
                        assert len(buf)==n and struct.unpack_from('<Qiii',buf)==key
                        f.write(h+buf)
                    f.flush();os.fsync(f.fileno())
                result.append(dict(file=name,worker=i,seconds=time.monotonic()-t,sha=sha(out/name),size=(out/name).stat().st_size))
            p.stdin.close()
            assert p.wait()==0
        return result
    with ThreadPoolExecutor(8) as pool:files=sum(pool.map(worker,range(8)),[])
    elapsed=time.monotonic()-start
    assert len(files)==44 and all(sha(k)==v for k,v in pinned.items())
    (out/'manifest.json').write_text(json.dumps(dict(lock=sha(out/'lock.json'),seconds=elapsed,blocks=files),indent=1)+'\n')
    print('pool done',round(elapsed,3),flush=True)
if __name__=='__main__':run(sys.argv[1] if len(sys.argv)>1 else 'data')
