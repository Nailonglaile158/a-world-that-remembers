"""Rebuild all R36 generated files. Never publishes or edits the review sandbox."""
import sys
sys.dont_write_bytecode=True
from core36 import *
from pathlib import Path
import subprocess,os,json,statistics as st
from itertools import groupby
def supplement():
    # Post-run cross-checks. These never change any frozen input or score.
    for f in (0,1):
        for m in (2,3,4):
            z=Board(10,f,m,[3]*eng.graph(10,f).grid.n)
            x=z.G.grid.id(X)
            z.flip(x,(967<<z.b)+1)
            z.run([~x,x])
            assert z.alarm and z.memory
        for L in (10,12):
            for e in (Q,U):
                z=cut(f,3,4,L)
                for j,v in enumerate(K):
                    z.flip(z.G.grid.id(v),(1165312>>(5*j))&31)
                z.run(layer_order(z,(e,),Random(53)))
                expected=() if e==Q else ((U,Y) if L==12 else (Q,X,U,Y))
                assert delta(z)=={z.G.grid.id(v):717 if f else 13 for v in expected}

def validate():
    supplement()
    d=load('direct.csv')
    samples=load('raw_samples.csv')
    assert len(d)==108 and len(samples)==19968
    for j,grp in groupby(samples,lambda x:int(x['job'])):
        a=list(grp)
        v=d[j]
        assert len(a)==int(v['n'])
        for k in ('P','M'):
            t=[int(x[k]) or int(x['F']) or H for x in a]
            assert abs(st.mean(t)-float(v['restricted_F'+k]))<1e-9
            assert all(not int(x['F']) or int(x[k])<=int(x['F']) for x in a)
        assert sum(bool(int(x['alarm'])) for x in a)==int(v['alarm'])
    # Same schedule, wiring and phase masks must give the same marginal lock.
    versions={}
    for x in samples:
        v=d[int(x['job'])]
        key=(v['L'],v['p'],v['wire'],v['plan'],x['rep'])
        mark=tuple(x[k] for k in ('F','cause','C','success','max_block','alarm'))
        assert versions.setdefault(key,mark)==mark
    low=load('low.csv')
    assert len(low)==72
    with (ROOT/'low_samples.csv').open() as fp:
        seen=0
        from csv import DictReader
        for h,group in groupby(DictReader(fp),lambda a:int(a['cell'])):
            data=list(group)
            assert len(data)==4096
            seen+=len(data)
            assert st.mean(int(x['T']) for x in data)==float(low[h]['mean'])
            assert sum(int(x['phase']) for x in data)==int(low[h]['phase'])
            assert (abs(float(low[h]['error']))>.05)==bool(int(low[h]['review']))
    assert seen==294912 and len(load('bursts.csv'))==3522
    mapping=json.loads((ROOT/'mapping.json').read_text())
    assert len(mapping)==198 and sum(len(x['checkpoints']) for x in mapping)==len((ROOT/'frames.sha256').read_text().splitlines())==960
    check()
    print('all cross-checks passed',flush=True)

def main():
    check()
    procs=[]
    try:
        for script,workers in [('stress36',8),('low36',3),('burst36',1),('blind36',1)]:
            env=dict(os.environ)
            env['R36_WORKERS']=env.get('R36_WORKERS',str(workers))
            procs.append(subprocess.Popen([sys.executable,'-B',str(ROOT/(script+'.py'))],env=env))
        assert all(x.wait()==0 for x in procs)
    finally:
        for x in procs:
            if x.poll() is None:x.terminate()
            x.wait()
    validate()
    sums=ROOT/'SHA256SUMS.txt'
    if sums.exists():
        for row in sums.read_text().splitlines():
            h,n=row.split()
            assert sha((ROOT/n).read_bytes())==h,n
        print('manifest OK')
if __name__=='__main__':main()
