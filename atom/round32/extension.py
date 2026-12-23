"""Declared lower-p diagnostic, stored separately from the primary slopes."""
import itertools
from direct import *

def run(pool):
    tasks=[(v,f,3,p,i) for p in (1,0) for v in (0,1) for f in (0,1) for i in range(32)]
    trials={}
    for r,s in pool.imap_unordered(run_cell,tasks):
        trials[r['seed']]=(r,s)
    data={}
    with (ROOT/'extension_samples.csv').open('w',newline='') as out:
        wr=csv.writer(out,lineterminator='\n')
        wr.writerow(['seed','sample','window','cause','tie','strict_end'])
        for seed,(r,ss) in sorted(trials.items()):
            wr.writerows((seed,i,*q) for i,q in enumerate(ss))
            data.setdefault((r['V'],r['wire'],r['p']),[]).extend(ss)
    extra=[]
    with (ROOT/'direct.csv').open() as f:
        primary=list(csv.DictReader(f))
    for n,wire in itertools.product((6,15),('full','zero')):
        rows=[{k:float(r[k]) for k in ('p','mean','median','sd','N')}
              for r in primary if int(r['V'])==n and r['curve']=='heal8' and r['wire']==wire and float(r['p'])<=.01]
        for p in (.005,.003):
            ss=data[n,wire,p]
            assert len(ss)==320
            t=[q[0] for q in ss]
            cnt=Counter(q[1] for q in ss)
            rows.append(dict(p=p,N=len(t),mean=st.mean(t),median=st.median(t),sd=st.stdev(t),
                             windows=sum(t),censored=cnt['censor'],phase=cnt['phase'],tie=sum(q[2] for q in ss),
                             memory=len(t)-cnt['phase']-cnt['censor'],causes=dict(cnt)))
        extra.append(dict(V=n,wire=wire,rows=rows,slope=fit(rows,'mean')))
        print('extension',n,wire,extra[-1]['slope'],flush=True)
    dump('extension.json',extra)
if __name__=='__main__':
    import multiprocessing as mp
    with mp.Pool(7) as pool:
        run(pool)
