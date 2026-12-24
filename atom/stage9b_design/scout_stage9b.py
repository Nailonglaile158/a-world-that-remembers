"""R41. Python >=3.9, standard library only. No imports from the archive."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import math,json,os,time,hashlib
from random import Random
from functools import lru_cache
from itertools import combinations,product
from collections import defaultdict,Counter,deque
from statistics import mean,stdev
from multiprocessing import get_context

ROOT=Path(__file__).resolve().parent
SIZES=(6,10,14,18)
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
    if rule in ('copy','zero'):
        ne=[j for j in a if j>i]
        vals=[(s>>j)&1 for j in ne]
        if rule=='copy' and len(vals)<2:return bool(vals and vals[0]!=v)
        return ((sum(vals)+v)>=2)!=bool(v)
    diff=sum(((s>>j)&1)!=v for j in a)
    if rule=='strict':return 2*diff>len(a)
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

def simulate(task):
    L,rule,sched,ppm,rep,form,H=task
    p=ppm/1e6;n=L*L
    seed=410000000000+L*10**9+SCHED.index(sched)*10**8+ppm*100+rep
    rn=Random(seed).random;ra=Random(seed+50000000).random
    entries=ports(L,rule,sched);length=len(entries)
    full=(1<<n)-1
    left=sum(1<<i for i in range(n) if i%L<L//2)
    split=form>=2
    target=(left if split else 0)^(full if form%2 else 0)
    s=target
    err=side=0
    half=n//2;quarter=n//4
    den=math.log1p(-p) if p else 0
    pos=0
    for t in range(1,H+1):
        if p:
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
    return [L,rule,sched,ppm,rep,form,seed,H,t,pos,err,side,hex(s)]

# Calibration seeds (rep 0..5) are not scored.
PP=(55000,65000,75000,90000)
REPS=128
def samples():
    jobs=[]
    for L,r,s,p in product(SIZES,RULES,SCHED,PP+(25000,)):
        for rep,form in product(range(10,10+(REPS if p!=25000 else 16)),range(4)):
            jobs.append((L,r,s,p,rep,form,16384 if p!=25000 else 1024))
    Random(41041).shuffle(jobs)
    start=time.perf_counter()
    rows=[]
    with get_context('spawn').Pool(int(os.getenv('R41_WORKERS','8'))) as pool:
        for i,r in enumerate(pool.imap_unordered(simulate,jobs,chunksize=4),1):
            rows.append(r)
            if i%4096==0 or i==len(jobs):print('trials',i,len(jobs),round(time.perf_counter()-start,2),flush=True)
    rows.sort()
    for a,b in zip(rows[::2],rows[1::2]):
        assert a[:5]==b[:5] and b[5]==a[5]+1 and a[6:-1]==b[6:-1] and int(a[-1],16)^int(b[-1],16)==(1<<(a[0]**2))-1
    return rows

def word(indices):return sum(1<<i for i in set(indices))
def pin(L,rule,s):
    return all(not flip(rule,L,i,s) for i in range(L*L))
def grow(L,rule,seeds,initial=0,region=None):
    # A finite hostile order only: choose one eligible new wrong bit at a time.
    rng=Random(41019)
    s=initial|word(seeds)
    cells=range(L*L) if region is None else region
    order=[]
    while True:
        live=[i for i in cells if not (s>>i)&1 and flip(rule,L,i,s)]
        if not live:break
        i=rng.choice(live)
        s|=1<<i;order.append(i)
    return s,order

def toom(L,seed):
    # Uniform independent rate-one Poisson clocks, thinning null events exactly.
    rng=Random(seed)
    s=(1<<(L*L))-1
    live=[L*L-1]
    tau=0.;events=[];depth=[0]*(L*L)
    while live:
        tau+=rng.expovariate(len(live))
        i=live.pop(rng.randrange(len(live)))
        assert flip('zero',L,i,s)
        depth[i]=1+max([depth[j] for j in around(L,i) if j>i]+[0])
        events.append(i);s^=1<<i
        for j in around(L,i):
            if j<i and s>>j&1 and flip('zero',L,j,s):live.append(j)
    assert s==0 and depth[0]==2*L-1
    return tau,events

def walls(L):
    assert pin(L,'zero',0)
    times=[];example=None
    for j in range(256):
        t,ops=toom(L,41800+1000*L+j)
        times.append(t)
        if j==0:example=ops
    rects=[]
    for w,h in [(2,2),(L//2,L//2),(2,L-2)]:
        s=word(x+y*L for x in range(1,w+1) for y in range(1,h+1))
        assert pin(L,'strict',s)
        rects.append(dict(w=w,h=h,mask=hex(s),enabled=0))
    return dict(L=L,causal_depth=2*L-1,NEC_zero_fixed=True,all_one_deaths=times,
                mean=mean(times),se=stdev(times)/16,first_order=example,fixed_rectangles=rects)

def burst_bound(L,r,b):
    # Upper envelope from rectangle semiperimeter charges, including disjoint clusters.
    f=[0]
    for s in range(1,b+1):
        caps=[s*s]
        if r=='turn':
            caps.append(s*(s+1))
            if 2*s+2>=L+1:caps.append(L*(2*s+2-L))
            if 2*s+4>=2*L:caps.append(L*L)
        caps.extend(f[t]+f[s-t] for t in range(1,s))
        f.append(max(caps))
    return f

def attack(L,r):
    n=L*L;full=(1<<n)-1;half=n//2
    initial=word(y*L+x for y in range(L) for x in range(L//2,L))
    assert pin(L,r,0) and pin(L,r,full)
    if r=='copy':
        seeds=[n-1]
        z,a=grow(L,r,seeds)
        assert z==full
        v,b=grow(L,r,[],initial)
        assert v==full
        return dict(L=L,rule=r,d=1,burst=1,mask=hex(word(seeds)),seeds=seeds,
                    activation=a,split_burst=0,split_clean_fixed=False,split_path=b,split_d=0)
    assert pin(L,r,initial)
    cap=burst_bound(L,r,L)
    b=next(i for i in range(L+1) if cap[i]>=half)
    seeds=[j*L+j+int(r=='turn') for j in range(b)]
    z,a=grow(L,r,seeds)
    assert pop(z)>=half and cap[b-1]<half
    # First stable spanning band. Then expand by a single fresh fault at a time.
    h=1 if r=='hold' else 2
    start=(list(range(0,L,2))+[L-1] if h==1 else list(range(1,L-2,2))+[2*L-2])
    v,build=grow(L,r,start,region=list(range(h*L)))
    assert v==(1<<(h*L))-1 and pin(L,r,v)
    runs=[]
    while pop(v)<half:
        v,path=grow(L,r,[h*L],v,range(h*L,(h+1)*L))
        assert pop(v)==(h+1)*L and pin(L,r,v)
        runs.append([h*L,path]);h+=1
    # Initial right half occupied. Grow into the left by two columns per seed.
    q=(L+7)//8
    split_seeds=[L//2-2-2*j for j in range(q)]
    u,g=grow(L,r,split_seeds,initial)
    assert pop(u^initial)>=n//4 and 2*(q-1)*L<n//4
    u=initial;slide=[]
    for x in range(L//2-1,-1,-1):
        u,seq=grow(L,r,[x],u,[y*L+x for y in range(L)])
        slide.append([x,seq])
        if pop(u^initial)>=n//4:break
        assert pin(L,r,u)
    assert pop(u^initial)>=n//4
    # Remove any one fault from the exact minimum witnesses.
    for i in range(b):
        v,_=grow(L,r,seeds[:i]+seeds[i+1:])
        assert pop(v)<half
    for i in range(len(start)):
        v,_=grow(L,r,start[:i]+start[i+1:])
        assert pop(v)<L or not all(v>>j&1 for j in range(L))
    return dict(L=L,rule=r,d=len(start),span_seeds=start,span_mask=hex(word(start)),
        span_build=build,span_extensions=runs,burst=b,cap=cap,mask=hex(word(seeds)),
        seeds=seeds,activation=a,area=pop(z),split_burst=q,split_seeds=split_seeds,
        split_path=g,split_clean_fixed=True,split_d=1,split_extensions=slide)

def small_check():
    # Independent exhaustive reachability at 4x4. Transitions cost zero, bit errors cost one.
    L=4;n=L*L
    outputs=[]
    for rule in RULES:
        cost=[n+1]*(1<<n);cost[0]=0
        todo=deque([0])
        while todo:
            v=todo.popleft()
            for i in range(n):
                b=v^(1<<i)
                x=int(not flip(rule,L,i,v))
                if cost[b]>cost[v]+x:
                    cost[b]=cost[v]+x
                    if x:todo.append(b)
                    else:todo.appendleft(b)
        target=min(c for v,c in enumerate(cost) if pop(v)>=n//2)
        stuck=min(c for v,c in enumerate(cost) if v and pin(L,rule,v))
        assert (target,stuck)=={'copy':(1,1),'hold':(3,3),'turn':(2,2)}[rule]
        outputs.append(dict(rule=rule,L=4,loss=target,stable=stuck))
    return outputs

# Independent open P18/zero graph and phase projection; data never feeds permission.
CODES=(0,0x3f8f8,0x3c7c7)
def distances(x):return [pop(x^c) for c in CODES]
@lru_cache(None)
def decoder():
    a=bytearray([3])*(1<<18)
    for j,c in enumerate(CODES):
        for k in range(6):
            for b in combinations(range(18),k):
                h=c^word(b)
                assert a[h]==3
                a[h]=j
    return bytes(a)
def paths(e):
    x,y,z=e
    def face(a,b):return [(a,b,0),(a,b,1),(a+1,b,1),(a,b+1,0)]
    return [[e]]+[[j for j in f if j!=e] for f in [face(x,y),face(x-z,y-1+z)]]
def ports_of(e):
    x,y,z=e
    choices=[(-2,2,-1,1,z),(-2,1,-1,2,0) if z else (-2,3,-1,0,1)]
    return {(x+i,y+j,v) for a,b,c,d,v in choices for i in range(a,b+1) for j in range(c,d+1)}
@lru_cache(None)
def phase_graph(L):
    direct=[set().union(*(ports_of(e) for route in paths((0,0,z)) for e in route)) for z in (0,1)]
    offsets=[(direct[z]|{(-x,-y,u) for u in (0,1) for x,y,t in direct[u] if t==z})-{(0,0,z)} for z in (0,1)]
    assert list(map(len,offsets))==[48,44]
    return [sorted(2*((y+b)*L+x+a)+u for a,b,u in offsets[z] if 0<=x+a<L and 0<=y+b<L)
            for y in range(L) for x in range(L) for z in range(2)]
def permit(V,d,i):
    return d[i]!=3 and all(d[j]!=3 and d[j]!=(d[i]+2)%3 for j in V[i])
def loop(V,d):
    if 3 in d:return 'invalid'
    color=[0]*len(d)
    def dfs(i):
        if color[i]:return color[i]==1
        color[i]=1
        if any(dfs(j) for j in V[i] if (d[i]-d[j])%3==1):return True
        color[i]=2
        return False
    return 'cycle' if any(dfs(i) for i in range(len(d))) else None
def distance(V,src):
    a=[-1]*len(V);todo=deque(src)
    for i in src:a[i]=0
    while todo:
        i=todo.popleft()
        for j in V[i]:
            if a[j]<0:a[j]=a[i]+1;todo.append(j)
    assert min(a)>=0
    return a
def freeze(L,cycle):
    V=phase_graph(L);n=len(V);D=decoder()
    d=[0]*n
    roots=[0]
    d[0]=D[967 if cycle else 63]
    if cycle:
        d[1]=1
        roots=[0,1,2]
        assert all(j in V[i] for i,j in combinations(roots,2))
    assert loop(V,d)==('cycle' if cycle else 'invalid')
    rng=Random(41000+L+int(cycle))
    q=distance(V,roots)
    added=[0]*n
    tickets=[rng.randrange(2) for _ in range(n//2)]
    # Finite order of pair visits; a missed grant cannot fire a denied C.
    choices=[i for i in range(n) if permit(V,d,i)]
    order=[]
    while choices:
        cell=rng.choice(choices)//2
        i=2*cell+tickets[cell];tickets[cell]^=1
        order.append(i)
        if permit(V,d,i):
            d[i]=(d[i]+1)%3;added[i]+=1
            choices=[j for j in choices if j!=i and j not in V[i]]
            choices.extend(j for j in [i]+V[i] if permit(V,d,j))
        assert len(order)<=4*n*(max(q)+1)
    assert not any(permit(V,d,i) for i in range(n))
    bound=q if cycle else [max(0,x-1) for x in q]
    assert all(a<=b for a,b in zip(added,bound))
    if not cycle:assert added==bound
    return dict(L=L,cycle=cycle,roots=roots,max_dist=max(q),max_success=max(added),
          total=sum(added),added=added,order=order,enabled=0)
def gaps(rng,width,p):
    den=math.log1p(-p);x=0
    while True:
        x+=int(math.log1p(-rng.random())/den)
        if x>=width:return
        yield x
        x+=1
def live_phase(L,ppm,rep):
    # Marginalize all 12 data bits/cell, statistically independent of this event.
    N=L*L;M=2*N;p=ppm/1e6
    seed=41700000000+L*10**7+ppm*100+rep
    rng=Random(seed);rnoise=Random(seed+1000);rt=Random(seed+2000)
    tickets=[rng.randrange(2)*2047 for i in range(N)]
    V=phase_graph(L);D=decoder()
    raw=[0]*M;d=[0]*M
    for t in range(1,4097):
        affected=set()
        for hit in gaps(rnoise,18*M,p):
            i,b=divmod(hit,18);raw[i]^=1<<b;affected.add(i)
        for hit in gaps(rt,11*N,p):
            j,b=divmod(hit,11);tickets[j]^=1<<b
        changed=False
        for i in affected:
            new=D[raw[i]]
            if new!=d[i]:changed=True;d[i]=new
        if changed:
            why=loop(V,d)
            if why:return [seed,t,why]
        for _ in range(N):
            j=rng.randrange(N)
            side=int(pop(tickets[j])>=6)
            tickets[j]=(1-side)*2047
            i=2*j+side
            raw[i^1]=CODES[d[i^1]]
            if permit(V,d,i):d[i]=(d[i]+1)%3
            raw[i]=CODES[d[i]]
    return [seed,0,'censored']
def locks():
    D=decoder()
    invalid=[]
    for c in CODES:
        counts=Counter(pop(m) for m in range(1<<18) if D[m^c]==3)
        invalid.append([counts[w] for w in range(19)])
    assert invalid[0]==invalid[1]==invalid[2] and invalid[0][6]==18564
    results=[]
    for ppm in (15000,25000,35000):
        p=ppm/1e6
        def prob(hist):return math.fsum(v*p**w*(1-p)**(18-w) for w,v in enumerate(hist))
        inv=prob(invalid[0])
        out=prob([math.comb(18,k) if k>=6 else 0 for k in range(19)])
        previous=math.inf
        for L in SIZES:
            M=2*L**2
            def life(q):return -1/math.expm1(M*math.log1p(-q))
            lo,hi=life(out),life(inv)
            assert hi<previous
            previous=lo
            records=[live_phase(L,ppm,j) for j in range(128)]
            vals=[x[1] or 4096 for x in records]
            results.append(dict(L=L,ppm=ppm,M=M,full_coverage_bounds=[lo,hi],coefficient=M*18564,
                                asynchronous=records,mean=mean(vals),se=stdev(vals)/math.sqrt(len(vals)),
                                censored=Counter(x[2] for x in records)['censored']))
    return dict(invalid_weights=invalid[0],growth=results,
                freeze=[freeze(L,c) for L,c in product(SIZES,(False,True))])

def pack(a,b):return 9*(a+2*b+4*(a^b))
def gate(i,L,d,w):
    # v9m4 zero raw (published, g, verified old), all virtual W targets retained.
    x,y=xy(i//2,L);root=(x,y,i%2)
    @lru_cache(None)
    def read(e):
        x,y,v=e
        if 0<=x<L and 0<=y<L:
            h=2*(x+y*L)+v
            raw=w[h];lead=(d[h]-d[i])%3==1
        else:raw=0;lead=False
        a,b,c,t,u,z=[raw>>k&1 for k in range(6)]
        A=a+2*(b^c)+4*t+8*(u^z);B=b+2*(a^c)+4*u+8*(t^z)
        return (B,A,True) if lead else (A,B,False)
    @lru_cache(None)
    def vote(e,layer=0):
        ones=0
        for route in paths(e):
            v=0
            for j in route:
                pair=read(j)
                v^=pair[layer]
                if layer and pair[2] and gradient(j):v^=15
            ones+=pop(v)
        return int(ones>=7)
    @lru_cache(None)
    def psi(x,y):
        l2,l,r,r2=[vote((x+a,y,0)) for a in (-2,-1,0,1)]
        down,up,d0,u0=[vote((x+a,y+b,1)) for a in (0,-1) for b in (-1,0)]
        return (l2*l*(1-down))^(r*r2)^(down*up*(1-l)*(1-r))^(d0*u0*(1-l2)*(1-l))
    @lru_cache(None)
    def gradient(e):
        a,b,z=e
        return psi(a,b)^psi(a+1-z,b+z)
    A=vote(root);g=gradient(root);B=vote(root,1)
    return pack(B^g,A),g,pack(A,B)

def setup(L=10):
    idx=lambda a,b,s:2*((a+L//2)+(b+L//2)*L)+s
    K={idx(*v) for v in [(-1,0,0),(1,0,0),(0,-1,1),(0,0,1),(1,-1,1),(1,0,1)]}
    n=2*L*L
    return [0]*n,[54 if i in K else 0 for i in range(n)],idx(-1,0,0),idx(0,0,1)
def list_fix(raw,triangle=False):
    # Initial cut only, before any repair or grant. Triangle is certified locally.
    a=distances(raw)
    if min(a)==6 and a.count(6)==1:return a.index(6)
    if triangle and min(a)==5 and a.count(7)==1:return a.index(7)
    return None
def local_heal(V,i,d,raw,majority):
    if majority:
        if d[i]!=3:return None
        votes=Counter(d[h] for h in V[i])
        return next((a for a in range(3) if 2*votes[a]>len(V[i])),None)
    triangle=d[i]!=3 and any({d[i],d[j],d[h]}=={0,1,2} and h in V[j]
                             for j,h in combinations(V[i],2))
    return list_fix(raw,triangle)
def heal():
    L=10;V=phase_graph(L);D=decoder()
    d,w,i,j=setup()
    assert permit(V,d,i) and j in V[i]
    t0=gate(i,L,d,w)
    assert t0==(45,0,54)
    d[i]=1;w[i]=t0[0]
    mid=word([b for b in range(18) if (CODES[1]>>b)&1][:6])
    assert distances(mid)[:2]==[6,6] and D[mid]==3
    assert not permit(V,d,i)
    # Majority repair of a just advanced edge: all neighbours still read 0.
    d[i]=D[mid]
    assert local_heal(V,i,d,mid,False) is None
    d[i]=local_heal(V,i,d,mid,True)
    assert d[i]==0
    slip=gate(i,L,d,w)
    assert permit(V,d,i) and slip!=(54,0,45)
    d,w,i,j=setup()
    assert gate(j,L,d,w)==(45,0,54)
    d[j]=1;w[j]=45
    d[i]=D[967]
    assert loop(V,d)=='cycle'
    k=next(t for t in V[i] if t in V[j] and d[t]==0)
    fixed=local_heal(V,i,d,967,False)
    assert fixed==0
    d[i]=fixed
    assert loop(V,d) is None and permit(V,d,i)
    restored=gate(i,L,d,w)
    assert restored==t0
    # Count every minimum-weight event for each sender code. Rings tested before recoding.
    hist=[];eight=None
    for r,c in enumerate(CODES):
        cnt=Counter()
        for bits in combinations(range(18),6):
            raw=c^word(bits)
            assert D[raw]==3
            z=list_fix(raw)
            assert z in (None,r)
            cnt['six_abstain' if z is None else 'six_restore']+=1
        for bits in combinations(range(18),7):
            raw=c^word(bits)
            if D[raw]==3:
                assert list_fix(raw) is None
                continue
            assert D[raw]!=r
            z=list_fix(raw,True)
            assert z in (None,r)
            cnt['alias_abstain' if z is None else 'alias_restore_if_triangle']+=1
        hist.append(dict(cnt))
    for bits in combinations(range(18),8):
        m=word(bits)
        if list_fix(m) not in (0,None):
            eight=dict(mask=m,dist=distances(m),output=list_fix(m));break
    assert eight
    return dict(X=i,Y=j,mid=mid,damage=CODES[1]^mid,dist=distances(mid),original=t0,
        majority=slip,required=[54,0,45],actual_k=5,adjacent_k=3,ambiguous=list_fix(mid) is None,
        triangle=[i,j,k],alias=967,alias_dist=distances(967),repaired=restored,
        erased_evidence=list_fix(CODES[2],True) is None,counts=hist,eight=eight)

def coupled_trial(L,ppm,rep):
    # One extra physical bit at a cell. Compare running its gate upon every visit vs only C.
    seed=42100000000+L*10000000+ppm*100+rep
    p=ppm/1e6;n=L*L
    acts=Random(seed);bits=Random(seed+1000);aux=Random(seed+2000)
    tok=[2047*acts.randrange(2) for j in range(n)]
    V=phase_graph(L);D=decoder()
    raw=[0]*(2*n);d=[0]*(2*n);data=[0]*(2*n)
    x=y=C=steps=0
    tab=ports(L,'hold','uniform')
    for t in range(1,2049):
        for j in gaps(bits,n,p):
            x^=1<<j;y^=1<<j
        diff=False
        for k in gaps(aux,59*n,p):
            a,b=divmod(k,59)
            if b>=48:tok[a]^=1<<(b-48)
            else:
                i=2*a+b//24;z=b%24
                if z<6:data[i]^=1<<z
                else:
                    raw[i]^=1<<(z-6)
                    v=D[raw[i]]
                    if v!=d[i]:diff=True;d[i]=v
        reason=loop(V,d) if diff else None
        lost=pop(x)>=n//2
        if reason or lost:
            return [seed,t,reason or 'memory',int(lost),pop(x),pop(y),steps,C]
        for _ in range(n):
            a=acts.randrange(n)
            side=int(pop(tok[a])>5);tok[a]=(1-side)*2047
            i=2*a+side
            raw[i^1]=CODES[d[i^1]]
            steps+=1
            m,b,ch=tab[a]
            if (y&m) in ch:y^=b
            if permit(V,d,i):
                C+=1
                if (x&m) in ch:x^=b
                d[i]=(d[i]+1)%3
            raw[i]=CODES[d[i]]
            # Original data outputs are marginalized: they have no path to a measured variable.
            if pop(x)>=n//2:return [seed,t,'memory',1,pop(x),pop(y),steps,C]
    return [seed,0,'censored',0,pop(x),pop(y),steps,C]

def coupling():
    result=[]
    for L,p in product(SIZES,(25000,65000)):
        rows=[coupled_trial(L,p,i) for i in range(96)]
        result.append(dict(L=L,ppm=p,raw=rows,reason=dict(Counter(r[2] for r in rows)),
            mean=mean(r[1] or 2048 for r in rows),memory_ties=sum(r[3] and r[2] in ('cycle','invalid') for r in rows),
            acceptance=sum(r[7] for r in rows)/sum(r[6] for r in rows),
            gated_errors=mean(r[4] for r in rows),free_errors=mean(r[5] for r in rows)))
    return result

def summarize(rows):
    group=defaultdict(list)
    for L,r,s,p,j,f,seed,H,t,*_ in rows:
        if f in (0,2):group[r,s,f,p,L].append(t)
    table=[];slopes=[];diff=[]
    for r,s,f,p in product(RULES,SCHED,[0,2],(25000,)+PP):
        previous=None
        for L in SIZES:
            h=1024 if p==25000 else 16384
            v=group[r,s,f,p,L]
            a=[t or h for t in v]
            n=len(a)
            assert n==(16 if p==25000 else REPS)
            x=dict(L=L,rule=r,schedule=s,form=f,ppm=p,n=n,cap=h,censored=v.count(0),
                   mean=mean(a),se=stdev(a)/math.sqrt(n))
            if previous:
                diff.append(dict(rule=r,schedule=s,form=f,ppm=p,L=L,delta=x['mean']-previous['mean'],
                    se=math.hypot(x['se'],previous['se'])))
            previous=x
            table.append(x)
    index={(x['rule'],x['schedule'],x['form'],x['ppm'],x['L']):x for x in table}
    for r,s,f,L in product(RULES,SCHED,[0,2],SIZES):
        a=[index[r,s,f,p,L] for p in PP]
        v=[]
        for x,y in zip(a,a[1:]):
            den=math.log(y['ppm']/x['ppm'])
            v.append(dict(alpha=math.log(x['mean']/y['mean'])/den,
                    se=math.hypot(x['se']/x['mean'],y['se']/y['mean'])/den,
                    limited=bool(x['censored']+y['censored'])))
        slopes.append(dict(rule=r,schedule=s,form=f,L=L,values=v))
    return dict(table=table,slopes=slopes,adjacent_sizes=diff)

def closure_check():
    # Independent bit-parallel proof search, observer only, not a time step of any rule.
    L=6;n=L*L;allbits=(1<<n)-1
    west=word(range(0,n,L));east=west<<(L-1)
    top=((1<<L)-1)<<(n-L);bottom=(1<<L)-1
    outputs=[]
    for rule,weight in [('hold',5),('turn',4)]:
        extra=(west|east)&(top|bottom) if rule=='turn' else 0
        mine=count=0
        for size in range(weight):
            for seeds in combinations(range(n),size):
                count+=1;v=word(seeds)
                while True:
                    a=(v<<L)&allbits;b=v>>L;c=(v&~east)<<1;d=(v&~west)>>1
                    w=v|(a&b)|(c&d)|((a|b)&(c|d))|(extra&(a|b|c|d))
                    if w==v:break
                    v=w
                mine=max(mine,pop(v))
        assert mine<n//2
        outputs.append(dict(L=L,rule=rule,checked=count,max_area=mine,max_weight=weight-1))
    return outputs

def finish(rows):
    assert len(rows)==50688
    meta=dict(trial_fields='L rule schedule ppm rep form seed cap time action errors left_errors last_hex'.split(),
            phase_fields='seed time reason'.split(),coupled_fields='seed time reason gate_memory_loss gate_errors free_errors opportunities successful'.split(),
            forms=['zero','one','left1','left0'],time_zero='right censored',position_zero='noise or censored',
            order='y increasing then x increasing, low bit first',PP=PP,REPS=REPS,
            phase_codes=CODES,complement_pairs=len(rows)//2)
    result=dict(meta=meta,trials=rows,memory=summarize(rows),walls=[walls(L) for L in SIZES],
        attacks=[attack(L,r) for L,r in product(SIZES,RULES)],small=small_check(),six_exhaustion=closure_check(),
        phase=locks(),repair=heal(),coupling=coupling())
    payload=(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    (ROOT/'scout_results.json').write_bytes(payload)
    print(hashlib.sha256(payload).hexdigest(),flush=True)
if __name__=='__main__':
    if not __debug__ or sys.version_info<(3,9):raise RuntimeError('Python 3.9+, assertions required')
    finish(samples())
