"""Additional independent graph and growth certificates. No simulation sampling."""
from guard42 import ROOT,check
from itertools import combinations
from heapq import heappush,heappop
from collections import deque,Counter
from functools import lru_cache
import json

@lru_cache(None)
def graph(L,r):
    sides=[];need=[]
    for i in range(L**2):
        y,x=divmod(i,L)
        a=[]
        if x+1<L:a.append(i+1)
        if y+1<L:a.append(i+L)
        if r!='copy':
            if x:a.append(i-1)
            if y:a.append(i-L)
        sides.append(a)
        need.append((len(a) or 1) if r=='copy' else (1 if r=='turn' and len(a)==2 else 2))
    depend=[[] for a in sides]
    for i,a in enumerate(sides):
        for j in a:depend[j].append(i)
    return sides,need,depend

def closure(L,r,points):
    V,K,arcs=graph(L,r)
    counts=K.copy()
    seen=set(points);queue=deque(seen)
    while queue:
        i=queue.pop()
        for j in arcs[i]:
            if j in seen:continue
            counts[j]-=1
            if counts[j]<=0:
                seen.add(j);queue.append(j)
    return seen

def replay(L,r,points,steps):
    V,K,arcs=graph(L,r)
    state=set(points)
    for i in steps:
        assert i not in state and len(state.intersection(V[i]))>=K[i]
        state.add(i)
    return state
def stable(L,r,state):
    V,K,_=graph(L,r)
    return all(sum((j in state)!=(i in state) for j in a)<K[i] for i,a in enumerate(V))

def small(r):
    # Independent Dijkstra on bit masks, mixed external and local single-site edges.
    V,K,_=graph(4,r)
    mask=[sum(1<<i for i in lst) for lst in V]
    weight=[bin(i).count('1') for i in range(65536)]
    dist=[17]*65536
    dist[0]=0;pq=[(0,0)]
    best=static=17
    while pq:
        w,x=heappop(pq)
        if w>dist[x]:continue
        if weight[x]>=8:best=min(best,w)
        frozen=True
        for i,hood in enumerate(mask):
            y=x^(1<<i)
            d=weight[hood&x]
            if y<x:d=len(V[i])-d
            if d>=K[i]:frozen=False
            a=w+int(d<K[i])
            if dist[y]>a:
                dist[y]=a;heappush(pq,(a,y))
        if x and frozen:static=min(static,w)
    assert 17 not in dist
    return [best,static]
def main():
    check()
    a=json.loads((ROOT/'boundary.json').read_bytes())
    out={'shortest':{},'six':{},'count':Counter()}
    for x in a['small']:
        r=x['rule'];ab=small(r)
        assert ab==[x['loss'],x['stable']]
        out['shortest'][r]=ab
    for x in a['six']:
        r=x['rule'];hist=Counter()
        for i in range(x['max_weight']+1):
            for seed in combinations(range(36),i):hist[len(closure(6,r,seed))]+=1
        assert sum(hist.values())==x['checked'] and max(hist)==x['max_area']
        out['six'][r]=hist
    cnt=out['count']
    for x in a['witnesses']:
        L=x['L'];r=x['rule'];n=L*L
        right={j for j in range(n) if j%L>=L//2}
        for field,trail,init in [('seeds','activation',set()),('split_seeds','split_path',right)]:
            p=init.union(x[field])
            y=replay(L,r,p,x[trail])
            assert y==closure(L,r,p) and len(y-init)>=(n//4 if init else n//2)
            cnt['closures']+=1
        for field,rows in x['deleted'].items():
            init=right if field=='split_seeds' else set()
            for z in rows:
                p=init.union(j for i,j in enumerate(x[field]) if i!=z['omit'])
                y=closure(L,r,p)
                assert y==replay(L,r,p,z['path'])
                assert len(y-init)==z['area']<(n//4 if init else n//2)
                cnt['deletions']+=1
        if r=='copy':continue
        for band in (0,1):
            state=right if band else replay(L,r,x['span_seeds'],x['span_build'])
            assert stable(L,r,state)
            cnt['fixed']+=1
            for i,path in x[('split' if band else 'span')+'_extensions']:
                assert i not in state
                state=replay(L,r,state|{i},path)
                cnt['extensions']+=1
                if not stable(L,r,state):assert band and len(state-right)>=n//4
                else:cnt['fixed']+=1
            assert len(state-(right if band else set()))>=(n//4 if band else n//2)
    print(out)
    (ROOT/'certificates.json').write_text(json.dumps(out,sort_keys=True)+'\n')
if __name__=='__main__':main()
