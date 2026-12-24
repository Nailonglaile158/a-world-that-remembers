from build import *
import queue,time,platform
from concurrent.futures import ThreadPoolExecutor
def main():
    out=root/('replay' if '--replay' in sys.argv else 'data')
    out.mkdir(exist_ok=True)
    assert not any(out.iterdir())
    prepare();compile_c('pool',[src/'pool.c',tmp/'r.c'])
    fixed={f.name:digest(f) for f in [orig/'atom.c',orig/'atom.h',src/'pool.c',src/'r.inc',src/'common.py',src/'build.py',src/'launch.py',src/'b.c',tmp/'r.c',tmp/'balls.inc',r50]}
    keys=ledger(range(11));assert len(set(seedof(*z)+k for z in keys for k in range(6)))==624
    (out/'lock.json').write_text(json.dumps(dict(flags=flags,files=fixed,keys=keys,extension='200k iff at least one B3.d K>0 at 180k width 18',
        high_pressure_rule='both d means strictly ascending, max mean below cap, prefer greatest minimum adjacent gain across both d ports',
        platform=platform.platform(),hardware=subprocess.check_output(['sysctl','machdep.cpu.brand_string','hw.ncpu','hw.memsize']).decode(),
        python=sys.version,cc=subprocess.check_output(['clang','--version']).decode(),started=time.time()),indent=1)+'\n')
    t=time.monotonic()
    pool=[subprocess.Popen([str(tmp/'pool')],stdin=subprocess.PIPE,stdout=subprocess.PIPE) for i in range(8)]
    def batch(gs):
        pending=queue.Queue()
        for z in sorted(ledger(gs),key=lambda z:-z[1]**2*(4 if z[0]<4 else 1)):pending.put(z)
        def work(i):
            p=pool[i];rows=[]
            while True:
                try:g,b,r=pending.get_nowait()
                except queue.Empty:break
                f=out/('%02d-%02d-%d.bin'%(g,b,r))
                a=time.monotonic()
                p.stdin.write(('%d %d %d\n'%(g,b,r)).encode());p.stdin.flush()
                with f.open('xb') as dest:
                    for k in (0,1):
                        h=p.stdout.read(4);n,=struct.unpack('<I',h)
                        assert 0<n<=1024**2
                        data=p.stdout.read(n)
                        assert len(data)==n and struct.unpack_from('<Qiii',data)==(seedof(g,b,r),b,g,k)
                        dest.write(h+data)
                    dest.flush();os.fsync(dest.fileno())
                rows.append(dict(g=g,b=b,r=r,worker=i,file=f.name,sha=digest(f),bytes=f.stat().st_size,seconds=time.monotonic()-a))
            return rows
        with ThreadPoolExecutor(8) as ex:return sum(ex.map(work,range(8)),[])
    try:
        rows=batch(range(10))
        more=extend(out)
        if more:rows+=batch([10])
    finally:
        for p in pool:p.stdin.close()
        for p in pool:assert not p.wait()
    pin()
    dt=time.monotonic()-t
    (out/'manifest.json').write_text(json.dumps(dict(seconds=dt,lock=digest(out/'lock.json'),extra=more,files=rows),indent=1)+'\n')
    print('pool finished',len(rows),round(dt,3))
if __name__=='__main__':main()
