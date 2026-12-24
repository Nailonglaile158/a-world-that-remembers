"""Eight concurrent replay processes, fixed 32 historical jobs only.
Run after the alternating serial time trials. No overlap with other acceptance tasks."""
from historical import *
from concurrent.futures import ThreadPoolExecutor
def bench():
    baseline=json.loads((G/'R32.json').read_bytes())
    assert baseline['zero_diff']
    tests={tuple(r['case']):r['events'] for r in baseline['samples'] if not r['profile']}
    expected={}
    with gzip.open(G/'R32.jsonl.gz','rt') as archived:
        for line in archived:
            report=json.loads(line)
            expected[tuple(report['meta']['case'])]=report['rows']
    assert len(tests)==len(expected)==32
    order=sorted(tests,key=lambda k:-tests[k])
    sums=[];tic=time.monotonic()
    with tempfile.TemporaryDirectory(dir=G) as td:
        exe,digest=compile_r(td)
        assert baseline['source_sha256']==digest
        def worker(job):
            key,n=job
            m,b,r=key
            args=[b,dict(S=5,X=4,B=2,N=3)[m],r,n,tests[key],0,0]
            p=subprocess.run([str(exe),*map(str,args)],capture_output=True,check=True)
            count,wall,cpu,_,calls,d=p.stderr.split()
            assert int(count)==tests[key]
            lines=p.stdout.splitlines()
            for line,ref in zip(lines[:4],expected[key]):
                now=json.loads(line)
                assert now['input']==ref['input'] and now['runs'][:4]==ref['runs'][:4]
            return [int(count),float(wall),float(cpu),int(calls),int(d),sha(p.stdout)]
        for n in (4,6,6,4):
            start=time.monotonic()
            with ThreadPoolExecutor(max_workers=8) as threads:
                rows=list(threads.map(worker,[(key,n) for key in order]))
            elapsed=time.monotonic()-start
            cpu=sum(r[2] for r in rows)
            events=sum(r[0] for r in rows)
            assert events==668018995
            sums.append(dict(ports=n,sec=elapsed,rate10k=events/elapsed/1e4,events=events,
                 cores=cpu/elapsed,capacity_pct=cpu/elapsed*100/8,workers=rows))
    for a,b in [(0,3),(1,2)]:
        assert [r[5] for r in sums[a]['workers']]==[r[5] for r in sums[b]['workers']]
    (G/'R32_parallel.json').write_text(json.dumps(dict(seconds=time.monotonic()-tic,order=order,trials=sums))+'\n')
if __name__=='__main__':bench()

