"""Frozen RMST analysis and 8 independent-size contrasts."""
from guard42 import ROOT,check
from engine42 import SIZES,SCHED,PP,H,pop,frame,plans,seedof
from random import Random
from math import log,sqrt,hypot
from statistics import mean,stdev
from collections import defaultdict
import json
BOOT=42065032
B=50000
def verify(rows,ct):
    assert len(rows)==(10240 if ct else 122880)
    jobs=set(plans(ct))
    for a,b in zip(rows[::2],rows[1::2]):
        assert a[5] in (0,2) and b[5]==a[5]+1 and a[:5]==b[:5]
        assert a[6:11]==b[6:11] and a[12:]==b[12:]
        full,left,states=frame(a[0])
        assert int(a[11],16)^int(b[11],16)==full
        for x in (a,b):
            L,r,s,p,j,f,seed,t,pos,err,side,raw,calls,life=x
            task=(L,r,s,p,j,f,ct)
            jobs.remove(task)
            assert seedof(*task)==seed
            z=int(raw,16)^states[f]
            assert pop(z)==err and 0<=t<=H and 0<=life<=H
            if f>=2:assert pop(z&left)==side
            assert bool(t)==(max(side,err-side)>=L*L//4 if f>=2 else err>=L*L//2)
            if not ct:
                assert pos<=L*L and life==(t or H)
                assert calls==((t-1)*L*L+pos if t else H*L*L)
            elif t:assert t-1<=life<=t
            if not t:assert not pos and life==H
    assert not jobs

def grouped(rows):
    g=defaultdict(list)
    for a in rows[::2]:
        L,r,s,p,j,f=a[:6]
        g[r,s,f,p,L].append(a)
    out={};slopes=[]
    for key,v in sorted(g.items()):
        r,s,f,p,L=key
        assert [x[4] for x in v]==list(range(256))
        vals=[x[-1] for x in v]
        out[key]=dict(rule=r,schedule=s,form=f,ppm=p,L=L,N=len(v),mean=mean(vals),
            se=stdev(vals)/16,censored=sum(x[7]==0 for x in v),at_noise=sum(x[7]>0 and x[8]==0 for x in v),
            calls=sum(x[12] for x in v))
    for (r,s,f,p,L),x in out.items():
        if p==PP[-1]:continue
        p2=PP[PP.index(p)+1]
        if (r,s,f,p2,L) not in out:continue
        y=out[r,s,f,p2,L];den=log(p2/p)
        slopes.append(dict(rule=r,schedule=s,form=f,L=L,low=p,high=p2,
            slope=log(x['mean']/y['mean'])/den,
            se=hypot(x['se']/x['mean'],y['se']/y['mean'])/den,
            censored=x['censored']+y['censored']))
    return g,dict(cells=list(out.values()),slopes=slopes)

def bootstrap(a,b):
    # One set of indices per size per draw. Reused in the two adjacent contrasts
    # and as common random numbers in the entirely separate clock control.
    rnd=Random(BOOT).random
    result=[[],[]]
    for s in SCHED:
        arms=[[[row[-1] for row in data['hold',s,0,65000,L]] for L in SIZES] for data in (a,b)]
        dist=[[[] for i in range(4)] for _ in arms]
        for _ in range(B):
            prev=None
            for i in range(5):
                idx=[int(rnd()*256) for j in range(256)]
                now=[sum(arm[i][j] for j in idx)/256 for arm in arms]
                if prev:
                    for k,x in enumerate(now):dist[k][i-1].append(x-prev[k])
                prev=now
        for k,arm in enumerate(arms):
            for i in range(4):
                d=sorted(dist[k][i])
                result[k].append(dict(schedule=s,L0=SIZES[i],L1=SIZES[i+1],
                    delta=mean(arm[i+1])-mean(arm[i]),ci=[d[156],d[49843]],
                    positive=d[156]>0))
    return result
def main():
    check()
    tables=[];groups=[]
    for i,name in enumerate(('tracks.json','exponential.json')):
        rows=json.loads((ROOT/name).read_bytes())
        verify(rows,bool(i))
        g,r=grouped(rows)
        tables.append(r);groups.append(g)
    tests=bootstrap(*groups)
    for u,t in zip(tables,tests):
        u.update(contrasts=t,pass_all=all(x['positive'] for x in t),
                 max_censored_main=max(x['censored'] for x in u['cells'] if x['ppm']==65000))
    result=dict(bootstrap_seed=BOOT,resamples=B,primary=tables[0],exponential=tables[1],
                matched_mirrors=[61440,5120],fields='L rule schedule ppm rep form seed first_window action errors left_errors last_hex calls lifetime'.split())
    check()
    (ROOT/'summary.json').write_text(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
    print(tests)
if __name__=='__main__':main()
