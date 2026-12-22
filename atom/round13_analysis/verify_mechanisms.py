"""Synthetic checks only. No experiment inputs, probes, interventions, scoring or external data."""
from pathlib import Path
from itertools import product
from functools import lru_cache
from collections import Counter
from random import Random
import json
HERE=Path(__file__).resolve().parent
MODES=('O','M1','M2','M3')
def bit(m,p,c,d,s):
    if m=='O':return p^c^1,(p&c)^d^s
    if m=='M1':return p^c^1,c^d^s
    if m=='M2':return p^c^1,p^d
    if m=='M3':return c,p^c^d
    raise ValueError(m)
def isK(x):return bool(x) and not(x[1] or x[2])
def single(x):return bool(x[1])!=bool(x[2])
def count(x):
    if not x:return 0,0
    n,k=count(x[1]);b,t=count(x[2])
    return 1+n+b,int(isK(x))+k+t
def serial(x):return '.' if not x else '('+str(x[0])+serial(x[1])+serial(x[2])+')'
def K(b):return (b,None,None)
def pivot(m,p,c,s,x,y,z):
    t,i=bit(m,p,c,int(bool(z)),s)
    if s:
        if not y and bool(x)!=bool(z):
            return (t,(i,z,x),y) if not z else (t,(i,x,y),z)
        return t,(i,z,y),x
    if not x and bool(y)!=bool(z):return t,z,(i,x,y)
    return t,y,(i,x,z)
def phase1(m,x,off=False,root=False):
    if not x or isK(x):return x
    p,l,r=x;s=int(bool(r) and (not p or not l))
    a,b=(l,r) if root else (phase1(m,l,s==0),phase1(m,r,s==1))
    if off:return p,a,b
    child,other=(b,a) if s else (a,b)
    return pivot(m,p,child[0],s,child[1],child[2],other)
def phase2(x,depth,death,twin,root=False):
    # All targets are read before any writes. Paths are external addresses only.
    nodes={}
    def walk(z,a):
        if z:
            nodes[a]=z
            walk(z[1],a+'0');walk(z[2],a+'1')
    walk(x,'')
    subs={};flips={};ed=Counter();tests=[];op=[]
    def write(a,y,kind):
        if root and a:return False
        assert a not in subs
        subs[a]=y;ed[kind]+=1
        return True
    for a,z in nodes.items():
        if not isK(z):continue
        b=z[0];u=a[:-1];p=nodes[u]
        if a and p[1] and p[2]:
            if a[-1]=='1' and not isK(p[1]):
                op.append(str(b)+str(p[0]))
                if (death=='all' or b==0) and write(a,None,'D'):
                    assert u not in flips
                    flips[u]=p[0]^b^1
            elif a[-1]=='0' and isK(p[2]) and (twin=='open' or b==0):
                write(a,(b,None,K(1-b)),'E')
            continue
        if len(a)>=3 and all(single(nodes[a[:-i]]) for i in (1,2,3)):
            sig=str(b)+str(p[0])+str(nodes[a[:-2]][0]);tests.append(sig)
            if sig=='111':
                w=a[:-depth]
                write(w,(nodes[w][0],K(b),K(1-b)),'B')
            else:write(u,K(b^p[0]),'H')
        else:write(a,(b,None,K(1-b)),'E')
    # A subtree write may not cover another target, including the extra scalar writes.
    for a in list(subs)+list(flips):
        assert all(a[:j] not in subs for j in range(len(a)))
    assert not (subs.keys() & flips.keys())
    def build(z,a):
        if a in subs:return subs[a]
        if not z:return None
        return flips.get(a,z[0]),build(z[1],a+'0'),build(z[2],a+'1')
    out=build(x,'')
    n,k=len(nodes),sum(isK(z) for z in nodes.values())
    u,v=count(out)
    assert min(n,k,u,v)>=1 and u==n+ed['E']-ed['H']+(2-depth)*ed['B']-ed['D']
    assert v==k+ed['B']-ed['D']
    assert (u-2*v+1)-(n-2*k+1)==ed['E']-ed['H']-depth*ed['B']+ed['D']
    return out,tests,op,ed
def routes():
    # All non-leaf, nonterminal variables act alike at this interface.
    # 216 pivot contexts for each carried terminal bit. Filter impossible sides.
    result=Counter()
    for h in (0,1):
        leaf,tip,branch=None,K(h),(0,None,K(h))
        for s,p,c in product((0,1),repeat=3):
            for x,y,z in product((leaf,tip,branch),repeat=3):
                result['contexts']+=1
                if z and s!=1-p:continue
                out=pivot('O',p,c,s,x,y,z)
                inner=out[1] if s else out[2]
                def event(v):
                    if v[1] and not isK(v[1]) and isK(v[2]):return (v[2][0],v[0])
                top=inside=None
                if s:
                    if isK(x) and (y or z):top=(h,p^c^1)
                    if z==branch and isK(y):inside=(h,0)
                else:
                    if not x and not y and z==branch:top=(1-c,c)
                    if x==branch and isK(z):inside=(h,1-c)
                assert event(out)==top and event(inner)==inside
                result['feasible']+=1
    return result

def local():
    data={}
    for m in MODES:
        checks=0;tables={}
        for d,s in product((0,1),repeat=2):
            cells=['%d%d'%bit(m,p,c,d,s) for p,c in product((0,1),repeat=2)]
            if m!='O':assert len(set(cells))==4
            tables[str(d)+str(s)]=cells
        for s,p,c in product((0,1),repeat=3):
            for x,y,z in product((None,K(0),K(1)),repeat=3):
                old=(p,z,(c,x,y)) if s else (p,(c,x,y),z)
                assert count(old)==count(pivot(m,p,c,s,x,y,z))
                checks+=1
        tables['double_selected']=['%d%d'%bit(m,p,c,1,1-p) for p,c in product((0,1),repeat=2)]
        if m in ('M2','M3'):assert len(set(tables['double_selected']))==4
        data[m]=dict(checks=checks,tables=tables)
    return data
@lru_cache(None)
def all_trees(n):
    if n==0:return [None]
    return [(p,l,r) for s in range(n) for p in (0,1) for l in all_trees(s) for r in all_trees(n-1-s)]
def invariants():
    ct=Counter()
    # Root-only: a depth-three bud can consume the root and keeps its zero bit.
    root_chain=(0,None,(1,None,(1,None,K(1))))
    for depth in (1,2,3):
        y=phase2(root_chain,depth,'all','open',True)[0]
        assert y==(root_chain if depth<3 else (0,K(1),K(0)))
    for n in range(1,7):
        for x in all_trees(n):
            ct['trees']+=1
            for m,root in product(MODES,(True,False)):
                mid=phase1(m,x,root=root)
                assert count(mid)==count(x);ct['fold_or_no_growth']+=1
            for depth,death,twin,root in product((1,2,3),('all','zero'),('open','gate'),(True,False)):
                y,_,_,ed=phase2(x,depth,death,twin,root)
                ct['phase2']+=1
                if ed['B'] and root:assert depth==3
                if ed['D'] and ed['B']:ct['simultaneous_death_bud']+=1
    return ct
def atom():
    data={}
    for m in MODES:
        x=K(0);rows=[]
        for t in range(1,17):
            y=phase1(m,x);assert count(y)==count(x)
            x,tests,_,ed=phase2(y,1,'all','open')
            rows.append(dict(t=t,mid=serial(y),out=serial(x),checks=tests,actions=ed))
        data[m]=rows
    return data
def synthetic(seed,n):
    rng=Random(seed)
    def make(j):
        if not j:return None
        i=rng.randrange(j)
        return 0,make(i),make(j-i-1)
    return make(n)
def toys():
    # One fixed 3 x 2 x 2 factorial using ONLY the old Phase 1, four unrelated roots.
    data={}
    for seed,n in [(913701,19),(913727,23),(913751,27),(913783,31)]:
        original=synthetic(seed,n)
        for depth,death,twin in product((1,2,3),('all','zero'),('open','gate')):
            x=original;windows=[];pairs=Counter()
            for step in range(1,4097):
                mid=phase1('O',x);assert count(mid)==count(x)
                x,_,obs,_=phase2(mid,depth,death,twin)
                pairs.update(obs)
                size,tips=count(x)
                if step%512==1:windows.append([0,0,0,0,0])
                w=windows[-1];w[0]+=1;w[1]+=size;w[2]+=tips
                w[3]=max(w[3],size);w[4]=max(w[4],tips)
                if size>=128:break
            data[f'{depth}/{death}/{twin}/{seed}']=dict(start=serial(original),windows=windows,
                hit=step if size>=128 else None,end=[size,tips],pairs=pairs)
    return data
if __name__=='__main__':
    data=dict(routes=routes(),local=local(),atom=atom(),checks=invariants(),toys=toys())
    (HERE/'mechanisms.json').write_text(json.dumps(data,indent=2)+'\n')
