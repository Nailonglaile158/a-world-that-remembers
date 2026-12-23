"""Single-window six-address audit, independent of the two-site survival model."""
from itertools import combinations
from functools import lru_cache
from random import Random
from raw import Grid,Device,K,U,pack,pop,measure,dump

N=20000

def audit(w,full):
    grid=Grid([-10,10,-10,10])
    ids=tuple(map(grid.id,K))
    dev=Device(grid,w,full,1,5)
    init=dev.init([(i,pack(w,1,0)) for i in ids])
    ref=dev.init([])
    for i in ids:
        ref[i]=pack(w,0,1)+((pack(w,1,0)<<3) if full else 0)
    def pair(m,detail=False):
        words=init.copy()
        for j,i in enumerate(ids):
            dev.flip(words,i,(m>>(j*w))&dev.mask)
        original=[measure(words,i,grid.D,w) for i in ids]
        bad=any(x[0]!=1 for x in original)
        result=[]
        bridge=[]
        logs=[]
        for seq in (ids,ids[::-1]):
            tmp=words.copy()
            level=bytearray(grid.n)
            trace=[]
            seq_bridge=[]
            for i in seq:
                assert not level[i] and all(level[i+t]<2 for t in dev.adj[i&1])
                v,g,old=dev.local[i&1](i,tmp,level,0)
                if detail:
                    # U is a lagging observer. Use the precise A samples:
                    # full prev for leaders, zero b and a+c for leaders.
                    view={}
                    for p,word in tmp.items():
                        if not level[p]:
                            view[p]=word&7
                        elif full:
                            view[p]=word>>3
                        else:
                            view[p]=((word&1)<<1)|((word&2)>>1)|(word&4)
                    seq_bridge.append(measure(view,grid.id(U),grid.D,w)[1][0])
                    trace.append([ids.index(i),old,g,v&7,v>>3])
                tmp[i]=v
                level[i]=1
            result.append(tuple(tmp[i] for i in ids))
            logs.append(trace)
            bridge.append(seq_bridge)
        fail=any(x!=tuple(ref[i] for i in ids) for x in result)
        diff=result[0]!=result[1]
        if detail:
            return dict(mask=m,edits=[[j,k] for j in range(6) for k in range(w) if m&(1<<(j*w+k))],
                        original=original,bridge_A_votes=bridge,traces=logs,final=result,clean=[ref[i] for i in ids])
        return bad,fail,diff,diff and not bad
    test=lru_cache(None)(pair)
    buckets=[]
    examples={}
    names=('probe','physical','order','hidden')
    for r in range(0,w+2):
        counts=[0]*4
        total=0
        for edits in combinations(range(w*6),r):
            m=sum(1<<t for t in edits)
            total+=1
            for i,yes in enumerate(test(m)):
                if yes:
                    counts[i]+=1
                    if names[i] not in examples:
                        examples[names[i]]=pair(m,True)
        buckets.append([r,total]+counts)
    rng=Random(3106000)
    stats=[0]*4
    hist=[0]*(6*w+1)
    for _ in range(N):
        m=sum((rng.random()<.01)<<j for j in range(6*w))
        hist[pop(m)]+=1
        for i,yes in enumerate(test(m)):
            stats[i]+=int(yes)
    return dict(columns=['weight','n',*names],buckets=buckets,examples=examples,
                random=dict(N=N,p=.01,weights=hist,counts=stats))

def run():
    results={}
    for w in (2,3):
        for full in (0,1):
            r=audit(w,full)
            print('six',w,full,r['buckets'],r['random']['counts'],flush=True)
            results[str((w,full))]=r
    dump('six.json',results)

if __name__=='__main__':
    run()
