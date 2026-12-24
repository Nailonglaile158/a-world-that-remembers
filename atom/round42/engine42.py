"""Open-boundary primitive operations. Pure Python 3.9+. See SPEC.md."""
from functools import lru_cache
from itertools import combinations,product
from random import Random
import math
SIZES=(6,10,14,18,22)
PP=(55000,65000,75000,90000)
H=32768
REPS=256
RULES=('copy','turn','hold')
SCHED=('uniform','edge')
def pop(x):return bin(x).count('1')
def xy(i,L):return (i%L,i//L)
def around(L,i):
    x,y=xy(i,L)
    return [a+b*L for a,b in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)) if 0<=a<L and 0<=b<L]
def flip(rule,L,i,s):
    # Geometry only creates the local ports. Rules read the input bits and missing ports.
    a=around(L,i)
    v=(s>>i)&1
    if rule=='copy':
        ne=[j for j in a if j>i]
        vals=[(s>>j)&1 for j in ne]
        if len(vals)<2:return bool(vals and vals[0]!=v)
        return ((sum(vals)+v)>=2)!=bool(v)
    diff=sum(((s>>j)&1)!=v for j in a)
    assert rule in ('hold','turn')
    return diff>=(1 if len(a)==2 and rule=='turn' else 2)

@lru_cache(None)
def ports(L,rule,sched):
    table=[]
    for i in range(L*L):
        a=around(L,i)
        bits=[1<<j for j in [i]+a];mask=sum(bits)
        words={sum(sub) for h in range(len(bits)+1) for sub in combinations(bits,h)}
        change={w for w in words if flip(rule,L,i,w)}
        if rule in RULES:assert change=={mask^w for w in change}
        multiplicity=4 if sched=='edge' and len(a)<4 else 1
        table.extend([(mask,1<<i,change)]*multiplicity)
    return table


def word(indices):return sum(1<<i for i in set(indices))

@lru_cache(None)
def frame(L):
    n=L*L;full=(1<<n)-1
    left=word(i for i in range(n) if i%L<L//2)
    return full,left,(0,full,left,left^full)

def seedof(L,rule,sched,ppm,rep,form,continuous):
    # one environment = two independently executed mirror trajectories
    index=((((SIZES.index(L)*3+RULES.index(rule))*2+SCHED.index(sched))*4+PP.index(ppm))*2+form//2)
    return 42000000000000+int(continuous)*1000000000+1000*(index*256+rep)

def plans(continuous):
    return product(SIZES,('hold',) if continuous else RULES,SCHED,
                   (65000,) if continuous else PP,range(REPS),range(4),(continuous,))

def simulate(task):
    L,rule,sched,ppm,rep,form,ct=task
    p=ppm/1e6;n=L*L
    seed=seedof(*task)
    rn=Random(seed).random;ra=Random(seed+1).random
    exponential=Random(seed+2).expovariate
    entries=ports(L,rule,sched);length=len(entries)
    full,left,targets=frame(L)
    split=form>=2
    target=targets[form];s=target
    err=side=0
    half=n//2;quarter=n//4
    den=math.log1p(-p)
    pos=0;elapsed=0.;calls=0
    for t in range(1,H+1):
        elapsed=0.
        j=int(math.log1p(-rn())/den)
        while j<n:
            s^=1<<j
            j+=1+int(math.log1p(-rn())/den)
        z=s^target
        err=pop(z)
        if split:
            side=pop(z&left)
            if side>=quarter or err-side>=quarter:break
        elif err>=half:break
        if ct:
            # Independent clocks by exponential superposition. At a noise epoch
            # the unobserved residual is exponential again by memorylessness.
            while True:
                dt=exponential(n)
                if elapsed+dt>=1:
                    pos=0;break
                elapsed+=dt;pos+=1;calls+=1
                m,b,ch=entries[int(ra()*length)]
                if (s&m) in ch:
                    s^=b
                    change=1 if (s^target)&b else -1
                    err+=change
                    if split:
                        if b&left:side+=change
                        if side>=quarter or err-side>=quarter:break
                    elif err>=half:break
            if pos:break
            continue
        if split:
            for pos in range(1,n+1):
                m,b,ch=entries[int(ra()*length)]
                if (s&m) in ch:
                    s^=b
                    d=1 if (s^target)&b else -1
                    err+=d
                    if b&left:side+=d
                    if side>=quarter or err-side>=quarter:break
            else:
                pos=0;continue
            break
        else:
            for pos in range(1,n+1):
                m,b,ch=entries[int(ra()*length)]
                if (s&m) in ch:
                    s^=b
                    err+=1 if (s^target)&b else -1
                    if err>=half:break
            else:
                pos=0;continue
            break
    else:t=0;pos=0
    assert err==pop(s^target)
    if split:assert side==pop((s^target)&left)

    if not ct:calls=(t-1)*n+pos if t else H*n
    lifetime=(t-1+elapsed if ct else t) if t else H
    return [L,rule,sched,ppm,rep,form,seed,t,pos,err,side,hex(s),calls,lifetime]
