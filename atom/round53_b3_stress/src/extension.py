"""Post-grid calibration only. A disjoint explicit extension; never used to rescore primary observations."""
from build import *
import queue,time
from concurrent.futures import ThreadPoolExecutor
pressures=list(range(205,601,5))
if len(COND)==11:COND.extend('%dk'%p for p in pressures)
def idx(p):return 11+pressures.index(p)
def p_at(g):return 205+(g-11)*5
def refine(out,grid):
    end=grid[-1]
    for p in grid:
        if sum(s.K for r in range(4) for j in readpair(out,idx(p),18,r) if j.k for q in j.boards for s in q.scores[4:])<=18*32:
            end=p;break
    return sorted(set(range(max(205,end-25),min(grid[-1],end+25)+1,5))-set(grid))
if __name__=='__main__':
    out=root/('extension_replay' if '--replay' in sys.argv else 'extension')
    out.mkdir(exist_ok=True);assert not any(out.iterdir())
    prepare()
    shell=(src/'pool.c').read_text()
    a=shell.index('    int ppm=')
    shell=shell[:a]+'    int ppm=(205+5*(cond-11))*1000;\n'+shell[shell.index('    double noise=',a):]
    shell=shell.replace('g>=0&&g<=10','g>=11&&g<=90')
    (tmp/'extended.c').write_text(shell)
    compile_c('extended',[tmp/'extended.c',tmp/'r.c'])
    assert len(set(seedof(g,b,r)+k for g,b,r in ledger(range(91)) for k in range(6)))==len(ledger(range(91)))*6
    grid=list(range(225,401,25))
    (out/'lock.json').write_text(json.dumps(dict(grid=grid,rule='if either d at 400k width 18 has K>0, add 425:25:600; first pooled d mean <=18 at B18 (fallback last) +/-25 step 5, clipped to 205..coarse max; skip duplicates. Require strict ascending on both ports and all means <25. Rank by minimum of six gains, ties by lower p. Also test no individual KCAP.',
        launch=digest(src/'extension.py'),c=digest(tmp/'extended.c'),pool=digest(src/'pool.c'),atom=digest(orig/'atom.c'))))
    t=time.monotonic()
    def batch(ps):
        todo=queue.Queue()
        for z in sorted(ledger(map(idx,ps)),key=lambda t:-t[1]):todo.put(z)
        def worker(i):
            rows=[]
            with subprocess.Popen([str(tmp/'extended')],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
                while True:
                    try:g,b,r=todo.get_nowait()
                    except queue.Empty:break
                    name=out/('%02d-%02d-%d.bin'%(g,b,r));start=time.monotonic()
                    proc.stdin.write(('%d %d %d\n'%(g,b,r)).encode());proc.stdin.flush()
                    with name.open('xb') as f:
                        for k in (0,1):
                            h=proc.stdout.read(4);n,=struct.unpack('<I',h)
                            data=proc.stdout.read(n)
                            assert len(data)==n and parse(data).key==(seedof(g,b,r),b,g,k)
                            f.write(h+data)
                        f.flush();os.fsync(f.fileno())
                    rows.append(dict(g=g,b=b,r=r,worker=i,file=name.name,sha=digest(name),bytes=name.stat().st_size,seconds=time.monotonic()-start))
                proc.stdin.close();assert proc.wait()==0
            return rows
        with ThreadPoolExecutor(8) as ex:return sum(ex.map(worker,range(8)),[])
    rows=batch(grid)
    if any(s.K for r in range(4) for j in readpair(out,idx(400),18,r) if j.k for q in j.boards for s in q.scores[4:]):
        more=list(range(425,601,25));rows+=batch(more);grid+=more
    fine=refine(out,grid)
    rows+=batch(fine)
    (out/'manifest.json').write_text(json.dumps(dict(seconds=time.monotonic()-t,lock=digest(out/'lock.json'),grid=grid,fine=fine,files=rows),indent=1)+'\n')
    print('completed',grid,fine,round(time.monotonic()-t,3))
