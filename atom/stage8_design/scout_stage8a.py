"""R33: read-only scout. CPython 3.9+, standard library. No output files."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
from functools import lru_cache
from collections import Counter, deque
from itertools import combinations, permutations
from random import Random
from math import log, log1p, comb, expm1, fsum
from statistics import mean, median
import heapq
import multiprocessing as mp
import hashlib

ATOM = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ATOM/'round32'), str(ATOM/'stage7_design')]
import raw
import scout_stage7a as old
from raw import K,U,Grid,Device,pack,pop,adj

P8=raw.CODE[8]
P18=tuple(a+(b<<8) for a,b in zip(P8,(0,0b1111111000,0b1111000111)))
CODES={'P8':P8,'W8':P8,'P18':P18}
SEED=3300700
P_GRID=(.03,.02,.012,.008,.005)
N_PHASE=600
N_MIX=96
HORIZON=256

@lru_cache(None)
def ext_decode(v):
    # Nonoverlapping radius-five balls.
    return next((i for i,a in enumerate(P18) if pop(a^v)<=5),3)

def decode(v,alg):
    return ext_decode(v) if alg=='P18' else raw.DECODE[8][v]

def say(*args):
    print(*args,flush=True)

class Patch:
    """Open graph. Absent data terms are omitted; no halo node participates."""
    def __init__(self,L,full):
        self.L,self.full=L,full
        lo=-L//2
        self.grid=g=Grid([lo-5,lo+L+4,lo-4,lo+L+3])
        self.ids=tuple(g.id((x,y,z)) for x in range(lo,lo+L)
                       for y in range(lo,lo+L) for z in (0,1))
        S=set(self.ids)
        self.S=S
        self.n=len(S)
        self.box={g.id(i) for i in K}
        self.near={i:tuple(i+d for d in adj(g.D,full,i&1) if i+d in S) for i in S}
        self.sets={i:set(self.near[i]) for i in S}
        self.tris={i:[(j,h) for j in v for h in self.sets[j]&v if h>j] for i,v in self.sets.items()}
        self.initial=[0]*g.n
        for i in self.ids:
            self.initial[i]=4+(g.pos(i)[0]+1)//3
        for i in S:
            assert all(abs(self.initial[i]-self.initial[j])<=1 for j in self.near[i])
        self.dev=Device(g,3,full,1,8)
    def order(self,rng):
        seq=list(self.ids)
        rng.shuffle(seq)
        seq.sort(key=self.initial.__getitem__)
        return seq
    def clean(self,i,k):
        if i not in self.box:
            return 0
        return pack(3,1-k%2,k%2)
    def word(self,i,k):
        return self.clean(i,k) | ((self.clean(i,max(0,k-1))<<3) if self.full else 0)
    def start(self,alg,k=None):
        k=(self.initial if k is None else k).copy()
        level=bytearray([3])*len(k)
        ph=[None]*len(k)
        for i in self.ids:
            level[i]=k[i]%3
            ph[i]=CODES[alg][level[i]]
        words={i:self.word(i,k[i]) for i in self.box}
        return ph,level,k,words

def triangle(G,i,lv):
    a=lv[i]
    return a!=3 and any(lv[j]!=3 and lv[h]!=3 and len({a,lv[j],lv[h]})==3
                        for j,h in G.tris[i])

def witness(G,i,ph,lv):
    # Every path is wholly inside N(i). No k, trial number or reference state.
    if ph[i] in P8 or any(lv[j]==3 for j in G.near[i]):
        return None
    candidates=set()
    paths=[[],[],[]]
    for v in G.near[i]:
        a=lv[v]
        nb=G.sets[i]&G.sets[v]
        lo=[u for u in nb if lv[u]==(a+2)%3]
        hi=[u for u in nb if lv[u]==(a+1)%3]
        if lo and hi:
            candidates.add(a)
            paths[a].extend((u,v,w) for u in lo for w in hi)
    if len(candidates)!=1:
        return None
    a=candidates.pop()
    if lv[i]==a:
        return None
    # Veto a replacement that would leave a triangle at i.
    if any(len({a,lv[j],lv[h]})==3 for j,h in G.tris[i]):
        return None
    pool=paths[a]
    for p in pool:
        used=set(p)
        for q in pool:
            if used.isdisjoint(q):
                return a
    return None

def repair(G,i,alg,ph,lv):
    # A maintenance transaction changes only this phase word.
    if alg=='P18' and lv[i]<3 and ph[i]!=P18[lv[i]]:
        ph[i]=P18[lv[i]]
        return True
    if alg=='W8':
        a=witness(G,i,ph,lv)
        if a is not None:
            ph[i]=P8[a]
            lv[i]=a
            return True
    return False

def quarantine(G,i,lv):
    # W8 only: check the closed one-hop ball for a vertex of a triangle
    # or an erasure. At most two hops of read wiring.
    return any(lv[j]==3 or triangle(G,j,lv) for j in (i,)+G.near[i])

def normalize(G,seq,alg,ph,lv):
    # Analysis order of enabled local maintenance actions. No global
    # consistency test is used by repair() or by a data transaction.
    n=0
    if alg=='P18':
        for i in seq:
            n+=repair(G,i,alg,ph,lv)
    elif alg=='W8':
        while True:
            changed=False
            for i in seq:
                if ph[i] not in P8 and (lv[i]==3 or triangle(G,i,lv)):
                    if repair(G,i,alg,ph,lv):
                        n+=1
                        changed=True
            if not changed:
                break
    return n

def lock(G,lv):
    # Observer: peel sinks. The rule never reads this result.
    if any(lv[i]==3 for i in G.ids):
        return 'invalid'
    indep={i:sum(lv[j]==(lv[i]-1)%3 for j in ns) for i,ns in G.near.items()}
    stack=[i for i,v in indep.items() if not v]
    cnt=0
    while stack:
        i=stack.pop()
        cnt+=1
        hi=(lv[i]+1)%3
        for j in G.near[i]:
            if lv[j]==hi:
                indep[j]-=1
                if not indep[j]:
                    stack.append(j)
    return 'cycle' if cnt<G.n else None

def allowed(G,i,lv):
    c=lv[i]
    return c<3 and all(lv[j]!=3 and lv[j]!=(c+2)%3 for j in G.near[i])

def cone(full,kind):
    G=Patch(16,full)
    s=G.grid.id(U)
    k0=[3]*G.grid.n
    if kind=='ring':
        k0[G.grid.id((1,0,0))]=4
    ph,lv,k,words=G.start('P8',k0)
    ph[s]^=7 if kind=='ring' else 25
    lv[s]=decode(ph[s],'P8')
    assert lock(G,lv)==('cycle' if kind=='ring' else 'invalid')
    ds={s:0}
    q=deque([s])
    while q:
        i=q.popleft()
        for j in G.near[i]:
            if j not in ds:
                ds[j]=ds[i]+1
                q.append(j)
    cap={j:k0[j]+(0 if lv[s]==3 else (1+lv[s]-lv[j])%3) for j in G.near[s]}
    u={i:10**6 for i in G.ids}
    heap=list((v,j) for j,v in cap.items())
    heapq.heapify(heap)
    while heap:
        val,i=heapq.heappop(heap)
        if i==s or u[i]<=val:
            continue
        u[i]=val
        for j in G.near[i]:
            if j!=s and val+1<u[j]:
                heapq.heappush(heap,(val+1,j))
    u[s]=k0[s]
    hist=[sum(k[i]==u[i] for i in G.ids)]
    rng=Random(SEED)
    seq=list(G.ids)
    work=[]
    while True:
        rng.shuffle(seq)
        c=0
        for i in seq:
            if allowed(G,i,lv):
                lv[i]=(lv[i]+1)%3
                ph[i]=P8[lv[i]]
                k[i]+=1
                c+=1
                assert k[i]<=u[i]
        work.append(c)
        if not c:
            break
        hist.append(sum(k[i]==u[i] for i in seq))
    assert all(k[i]==u[i] for i in seq)
    shell=[sum(d==r for d in ds.values()) for r in range(max(ds.values())+1)]
    if kind=='invalid':
        assert all(k[i]-k0[i]==max(0,ds[i]-1) for i in seq)
    say('cone',full,kind,'shells',shell,'frozen',hist,'commits',work)

@lru_cache(None)
def masks(b):
    groups=[[] for _ in range(b+1)]
    for v in range(1<<b):
        groups[pop(v)].append(v)
    return groups

def noise(G,seq,ph,b,p,rng):
    # One Bernoulli draw per physical bit via sparse geometric bit indices.
    # This never skips a service window of the paired data experiment.
    den=log1p(-p)
    j=int(log1p(-rng.random())/den)
    while j<G.n*b:
        a,r=divmod(j,b)
        ph[seq[a]]^=1<<r
        j+=1+int(log1p(-rng.random())/den)

def advance_phase(G,seq,ph,lv,alg,words=None,k=None):
    c=0
    observed=first=0
    wrong=False
    for i in seq:
        if not allowed(G,i,lv):
            continue
        if words is not None:
            # Compare every successful selected level with physical history.
            a=lv[i]
            if k[i]%3!=a or any(k[j]-k[i]!=(lv[j]-a)%3 for j in G.near[i]):
                wrong=True
            v,g,old=G.dev.local[i&1](i,words,lv,a)
            if i in G.box:
                observed+=1
                if old!=G.clean(i,k[i]) or g!=0 or v!=G.word(i,k[i]+1):
                    first+=1
            if v:
                words[i]=v
            else:
                words.pop(i,None)
            k[i]+=1
        lv[i]=(lv[i]+1)%3
        ph[i]=CODES[alg][lv[i]]
        c+=1
    return c,first,observed,wrong

def quantile(v,f):
    s=sorted(v)
    return s[max(0,int(len(s)*f+.999999)-1)]

def stats(times):
    return [round(mean(times),4),median(times),quantile(times,.9)]

def phase_cell(task):
    L,full,alg,p,N,seed=task
    G=Patch(L,full)
    rng=Random(seed)
    b=18 if alg=='P18' else 8
    r=5 if b==18 else 2
    code=CODES[alg]
    groups=masks(b)
    mass=[comb(b,i)*p**i*(1-p)**(b-i) for i in range(b+1)]
    tail=fsum(mass[r+1:])
    log0=log1p(-tail)
    h=-expm1(G.n*log0)
    logh=G.n*log0
    def select(lo,hi,total):
        u=rng.random()*total
        i=lo
        while i<hi and u>=mass[i]:
            u-=mass[i]
            i+=1
        return rng.choice(groups[i])
    samples=[]
    causes=Counter()
    transient=0
    for _ in range(N):
        seq=G.order(rng)
        ph,lv,_,_=G.start(alg)
        t=0
        steady=True
        while True:
            if steady:
                # All phases canonical. The same service permutation commits at
                # every site until a word crosses its correction radius.
                quiet=int(log1p(-rng.random())/logh)
                t+=quiet+1
                # first over-radius address conditional on at least one
                idx=min(G.n-1,int(log1p(-rng.random()*h)/log0))
                for j,i in enumerate(seq):
                    lv[i]=(lv[i]+quiet)%3
                    if j==idx or (j>idx and rng.random()<tail):
                        m=select(r+1,b,tail)
                    else:
                        m=select(0,r,1-tail)
                    ph[i]=code[lv[i]]^m
            else:
                t+=1
                transient+=1
                noise(G,seq,ph,b,p,rng)
            for i in seq:
                lv[i]=decode(ph[i],alg)
            normalize(G,seq,alg,ph,lv)
            cause=lock(G,lv)
            if cause:
                samples.append(t)
                causes[cause]+=1
                break
            c,_,_,_=advance_phase(G,seq,ph,lv,alg)
            steady=c==G.n
            assert t<10**13
    return [L,full,alg,p,N,*stats(samples),causes['invalid'],causes['cycle'],
            round(1/h,4),transient]

def mixed_cell(task):
    L,full,alg,p,N,seed=task
    G=Patch(L,full)
    b=18 if alg=='P18' else 8
    w=6 if full else 3
    counters=Counter()
    mem=[]
    wrong=[]
    times=[]
    for run in range(N):
        rng=Random(seed+run)
        data_rng=Random(seed+run+10**7)
        seq=G.order(Random(seed+run+2*10**7))
        ph,lv,k,words=G.start(alg)
        fault=[0]*G.grid.n
        missed=False
        end=HORIZON
        outcome='censored'
        for t in range(1,HORIZON+1):
            noise(G,seq,ph,b,p,rng)
            noise(G,seq,fault,w,p,data_rng)
            severe=False
            for i in seq:
                if fault[i]:
                    words[i]=words.get(i,0)^fault[i]
                    fault[i]=0
                new=decode(ph[i],alg)
                if new!=lv[i]:
                    severe=True
                lv[i]=new
            if severe:
                normalize(G,seq,alg,ph,lv)
                cause=lock(G,lv)
                if cause:
                    end=t
                    outcome=cause
                    break
            elif alg=='P18':
                # All joint decodings unchanged. The phase-only operation
                # before admission leaves every slot and level unchanged.
                for i in seq:
                    ph[i]=P18[lv[i]]
            c,first,obs,mis=advance_phase(G,seq,ph,lv,alg,words,k)
            if mis and not missed:
                wrong.append(t)
                missed=True
            if first:
                end=t
                mem.append(t)
                outcome='memory'
                break
        counters[outcome]+=1
        times.append(end)
    return [L,full,alg,p,N,*stats(times),counters['memory'],counters['invalid'],
            counters['cycle'],counters['censored'],len(wrong),
            round(mean(mem),3) if mem else None]

def slope(rows):
    x=[log(r[3]) for r in rows]
    mu=mean(x)
    return sum((a-mu)*log(r[5]) for a,r in zip(x,rows))/sum((a-mu)**2 for a in x)

def experiments():
    args=[]
    for L in (12,):
        for full in (1,0):
            for alg in CODES:
                for ip,p in enumerate(P_GRID):
                    args.append((L,full,alg,p,N_PHASE,SEED+L*10000+full*100+ip))
    for L in (8,16):
        for full in (1,0):
            args.append((L,full,'P8',.008,N_PHASE,SEED+L*10000+full*100+3))
    trials=[(10,f,a,p,N_MIX,SEED+700000+10000*f+1000*ip)
            for f in (1,0) for a in CODES for ip,p in enumerate((.04,.025,.016))]
    with mp.Pool(7) as pool:
        phase=pool.map(phase_cell,args,chunksize=1)
        for r in phase:
            say('phase',*r)
        for i in range(0,30,5):
            say('slope',phase[i][1:3],round(slope(phase[i:i+5]),5))
        for r in pool.imap(mixed_cell,trials,chunksize=1):
            say('mixed',*r)

def exact_tests(full):
    G=Patch(12,full)
    i=G.grid.id((-1,0,0))
    lo=[G.grid.id((-3,y,0)) for y in (0,1)]
    hi=[G.grid.id((1,y,0)) for y in (0,1)]
    totals=Counter()
    for mode in ('wide','one','flat'):
        for s in (3,4,5):
            base=[s]*G.grid.n
            if mode=='wide':
                for j in lo: base[j]-=1
                for j in hi: base[j]+=1
            if mode=='one':
                base[hi[0]]+=1
            assert all(abs(base[j]-base[t])<=1 for j in G.ids for t in G.near[j])
            for b in (3,4):
                for m in masks(8)[b]:
                    for alg in CODES:
                        ph,lv,k,words=G.start(alg,base)
                        ph[i]^=m
                        words[i]^=3
                        lv[i]=decode(ph[i],alg)
                        prior=words.copy()
                        if alg=='W8' and (lv[i]==3 or triangle(G,i,lv)):
                            assert all(quarantine(G,j,lv) for j in G.near[i]+(i,))
                        ok=repair(G,i,alg,ph,lv)
                        assert k==base and words==prior
                        if ok:
                            assert lv[i]==s%3 and ph[i]==CODES[alg][s%3]
                            # Low neighbours first, then the original request.
                            for j in (lo if mode=='wide' else [])+[i]:
                                assert allowed(G,j,lv)
                                v,g,oldword=G.dev.local[j&1](j,words,lv,lv[j])
                                assert v==G.word(j,k[j]+1) and g==0
                                words[j]=v
                                k[j]+=1
                                lv[j]=(lv[j]+1)%3
                                ph[j]=CODES[alg][lv[j]]
                            assert all(words.get(v,0)==G.word(v,k[v]) for v in G.ids)
                            tag='fixed'
                        elif lv[i]==3:
                            tag='invalid'
                        elif triangle(G,i,lv):
                            tag='cycle'
                        else:
                            tag='untrapped'
                        totals[mode,b,alg,tag]+=1
    for mode in ('wide','one','flat'):
        for b in (3,4):
            for alg in CODES:
                say('det',full,mode,b,alg,*(totals[mode,b,alg,x]
                    for x in ('fixed','invalid','cycle','untrapped')))
    # Exactly identical physical states from two distinct histories.
    for m in (201,192):
        pictures=[]
        for height in (1,2):
            levels=[1]*G.grid.n
            levels[i]=height
            levels[hi[0]]=2
            assert all(abs(levels[j]-levels[t])<=1 for j in G.ids for t in G.near[j])
            picture=[P8[levels[j]] if j!=i else m for j in G.ids]
            # All curr and prev are zero on both vacuum histories.
            pictures.append(hashlib.sha256(bytes(picture)).digest())
        assert pictures[0]==pictures[1]
    # Two adjacent invalid and two adjacent silent errors.
    for m in (201,192):
        k=[4]*G.grid.n
        k[hi[0]]=5
        pair=[i,G.grid.id((-1,1,0))]
        ph,lv,k,words=G.start('W8',k)
        for j in pair:
            ph[j]=m
            lv[j]=decode(m,'W8')
        assert not normalize(G,G.ids,'W8',ph,lv)
        assert lock(G,lv)==('invalid' if m==201 else 'cycle')
        say('pair',full,m,lock(G,lv))
    # Two erroneous high witnesses can fool the disjoint-path guard.
    k=[4]*G.grid.n
    for j in lo+hi+[i]:
        k[j]=3
    ph,lv,k,words=G.start('W8',k)
    for j in [i]+hi:
        ph[j]^=1 if i==j else 7
        lv[j]=decode(ph[j],'W8')
    assert lock(G,lv)=='cycle'
    # Only these three words are noncanonical. Check all service orders.
    for seq in permutations([i]+hi):
        p0,a0=ph.copy(),lv.copy()
        assert normalize(G,seq,'W8',p0,a0)==1
        assert [a0[j] for j in [i]+hi]==[1,2,2] and k[i]==3
        assert lock(G,a0) is None
    assert repair(G,i,'W8',ph,lv) and lv[i]==1 and k[i]==3
    assert lock(G,lv) is None
    say('false_repair',full,1,7,7,ph[i],k[i])
    # Minimal total joint phase + data failure on the K probe.
    y=G.grid.id((0,0,1))
    for alg in CODES:
        k=[4]*G.grid.n
        ph,lv,k,words=G.start(alg,k)
        words[i]^=3
        words[y]^=1
        ph[i]^=1
        lv[i]=decode(ph[i],alg)
        repair(G,i,alg,ph,lv)
        v,g,o=G.dev.local[0](i,words,lv,lv[i])
        assert o!=G.clean(i,4) and v!=G.word(i,5)
        say('joint',full,alg,'old,g,new,clean',o,g,v,G.word(i,5))
    # Legal flat 0 wave, wrong decode 2: no cycle, but the point may
    # consume the wrong slice. Even one site outside the box suffices.
    for alg in CODES:
        k=[3]*G.grid.n
        ph,lv,k,words=G.start(alg,k)
        m=7 if alg!='P18' else sum(1<<j for j in
            [j for j in range(18) if P18[2]>>j&1][:7])
        ph[i]^=m
        lv[i]=decode(ph[i],alg)
        normalize(G,G.ids,alg,ph,lv)
        assert lv[i]==2 and allowed(G,i,lv) and not lock(G,lv)
        assert (lv[y]-lv[i])%3==1 and k[i]==k[y]
        v,g,o=G.dev.local[0](i,words,lv,lv[i])
        assert (o,g,v)==(5,0,46 if full else 6)
        assert G.clean(i,3)==6 and G.word(i,4)==(53 if full else 5)
        say('slip',full,alg,m,'selected_lead',1,'true_lead',0,'old,g,new,clean',o,g,v,G.word(i,4))
    # Strong skew versus an ambiguous legal cut.
    cuts=Counter()
    ph,lv,k,words=G.start('W8')
    for j in G.ids:
        oldph,oldlv=ph[j],lv[j]
        ph[j]=next(x for x in range(256) if raw.DECODE[8][x]==3)
        lv[j]=3
        cuts[witness(G,j,ph,lv) is not None]+=1
        ph[j],lv[j]=oldph,oldlv
    say('ramp_witness',full,cuts[True],G.n)

def coding():
    for alg,code in [('P8',P8),('P18',P18)]:
        b=8 if alg=='P8' else 18
        say('distances',alg,[pop(x^y) for x,y in combinations(code,2)])
        for r in range(1,5 if b==8 else 8):
            row=[]
            for j,x in enumerate(code):
                counts=Counter(decode(x^m,alg) for m in masks(b)[r])
                row.append([counts[j],counts[3],len(masks(b)[r])-counts[j]-counts[3]])
            say('codes',alg,r,row)
    for m in (201,192):
        assert pop(m^P8[1])==pop(m^P8[2])==3
        say('ambiguity',m,decode(m,'P8'))
    bad=[v for v in range(256) if decode(v,'P8')==3]
    say('max_distance_to_invalid',max(min(pop(x^v) for v in bad) for x in range(256)))
    # P18 first six flips can be chosen from the low byte.
    assert decode(63,'P18')==3
    mid=248+2048
    assert pop(mid)==pop(mid^P18[1])==6 and decode(mid,'P18')==3

def clean_ramp(full):
    G=Patch(10,full)
    seq=G.order(Random(5))
    for alg in CODES:
        ph,lv,k,words=G.start(alg)
        for _ in range(10):
            assert not normalize(G,seq,alg,ph,lv)
            c,errors,seen,wrong=advance_phase(G,seq,ph,lv,alg,words,k)
            assert c==200 and errors==0 and seen==6 and not wrong
            assert all(words.get(j,0)==G.word(j,k[j]) for j in G.ids)
    say('clean ramp',full,3*200*10,'diff',0)

def clean_cuts(full):
    rng=Random(SEED+full)
    G=Patch(12,full)
    calls=accepted=skew=0
    for trial in range(128):
        # Independent subset of a two-level cut, or a graph-distance cone.
        origin=rng.choice(G.ids)
        dist={origin:0}
        q=deque([origin])
        while q:
            i=q.popleft()
            for j in G.near[i]:
                if j not in dist:
                    dist[j]=dist[i]+1
                    q.append(j)
        k=[0]*G.grid.n
        for j in G.ids:
            k[j]=4+(dist[j] if trial<64 else rng.randrange(2))
        ph,lv,k,words=G.start('P8',k)
        assert not lock(G,lv)
        wide=[j for j in G.ids if {k[x]-k[j] for x in G.near[j]} >= {-1,1}]
        skew+=len(wide)
        order=list(G.ids)
        rng.shuffle(order)
        # Compare the shared physical frame and the entire extended frame
        # against the canonical embedding at the same accepted events.
        digests=[]
        for alg in CODES:
            ph,lv,steps,words=G.start(alg,k)
            cnt=0
            for i in order:
                calls+=1
                assert not repair(G,i,alg,ph,lv)
                if not allowed(G,i,lv):
                    continue
                cnt+=1
                assert all(steps[j]-steps[i] in (0,1) for j in G.near[i])
                v,g,o=G.dev.local[i&1](i,words,lv,lv[i])
                assert g==0 and v==G.word(i,steps[i]+1)
                words[i]=v
                steps[i]+=1
                lv[i]=(lv[i]+1)%3
                ph[i]=CODES[alg][lv[i]]
            stream=bytearray()
            expanded=bytearray()
            for i in G.ids:
                assert ph[i]==CODES[alg][steps[i]%3]
                stream.extend((ph[i]&255,steps[i],words.get(i,0)))
                expanded.extend((P18[lv[i]] if alg!='P18' else ph[i]).to_bytes(3,'little'))
                expanded.extend((steps[i],words.get(i,0)))
            digests.append((cnt,hashlib.sha256(stream).digest(),hashlib.sha256(expanded).digest()))
        assert len(set(digests))==1
        accepted+=digests[0][0]
    say('clean_cuts',full,128,calls,accepted,skew,'diff',0)

def fixture_probes():
    # On each archived frame also exercise a transaction with arbitrary
    # leading inputs on a non-trivial clean neighbourhood. Only the position
    # of the chosen edge is translated. No cuts to the recorded reference.
    rng=Random(SEED+111)
    patches={f:Patch(12,f) for f in (0,1)}
    devs={(w,f):Device(patches[f].grid,w,f,1,8) for w in (2,3) for f in (0,1)}
    for n in (24,28):
        frames=0
        for name,last,w in old.fixtures(n):
            prev=w
            for age in range(last+1):
                nxt=old.advance(w,False)
                supp=sorted(set().union(*w,*nxt))
                x,y,z=rng.choice(supp) if supp else (0,0,'h')
                for full,G in patches.items():
                    dev=devs[len(w),full]
                    i=G.grid.id((0,0,int(z=='n')))
                    live={}
                    lvl=bytearray([age%3])*G.grid.n
                    phase=[P8[age%3]]*G.grid.n
                    for j in G.near[i]+(i,):
                        dx,dy,t=G.grid.pos(j)
                        edge=(x+dx,y+dy,'hn'[t])
                        leading=j!=i and rng.randrange(2)
                        if leading:
                            lvl[j]=(age+1)%3
                            phase[j]=P8[lvl[j]]
                        v=old.word(nxt if leading else w,edge)
                        if full:
                            v|=old.word(w if leading else prev,edge)<<3
                        live[j]=v
                    assert witness(G,i,phase,lvl) is None
                    assert not triangle(G,i,lvl) and allowed(G,i,lvl)
                    assert all(ext_decode(P18[lvl[j]])==lvl[j] for j in G.near[i]+(i,))
                    actual=dev.local[i&1](i,live,lvl,lvl[i])[0]
                    want=old.word(nxt,(x,y,z)) | (old.word(w,(x,y,z))<<3 if full else 0)
                    assert actual==want
                frames+=1
                prev,w=w,nxt
        say('fixture transactions',n,2*frames,'diff',0)

def main():
    if not __debug__:
        raise RuntimeError('Run without -O.')
    coding()
    for f in (1,0):
        for kind in ('invalid','ring'):
            cone(f,kind)
        exact_tests(f)
        clean_cuts(f)
        clean_ramp(f)
    old.audit_clean()
    fixture_probes()
    experiments()

if __name__=='__main__':
    main()
