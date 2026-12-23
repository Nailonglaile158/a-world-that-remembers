"""S4 complete replay and censored observation. No probability-based time skips."""
import pickle
import zlib
from collections import defaultdict
from math import sqrt
from replay import *
from lifetime import survival

def load_phase(plan,key,flips,rare):
    full,b,_,_=key
    if not rare:
        obj=Phases(plan,full,b,flips)
        assert not obj.bad
        return obj
    obj=Phases(plan,full,b,{})
    obj.flips=flips
    with phase_file(key).open('rb') as f:
        obj.denied,obj.first=pickle.load(f)
        obj.snaps={t:(zlib.decompress(x),zlib.decompress(y)) for t,(x,y) in pickle.load(f).items()}
        for s in range(obj.first,plan.T):
            t,x,y=pickle.load(f)
            assert s==t
            obj.bad[t]=(zlib.decompress(x),zlib.decompress(y))
    return obj

def setup():
    global ar,groups,plan,devices,memo,frames,rare
    ar=Archive()
    groups=fault_groups(ar)
    plan=Plan(ar,next(iter(groups.values()))[0])
    devices={}
    memo={}
    frames={}
    from tapes import exceptions
    rare=set(exceptions(ar))

def trajectory(c,ph,flips,key):
    name=c['id']
    _,bit,chan,p,seed=ar.meta[name]
    full,b=key[:2]
    w=c['w']
    dtype=(w,full,c['mode'],b)
    grid=plan.grid
    if dtype not in devices:
        devices[dtype]=Device(grid,*dtype)
    dev=devices[dtype]
    words=dev.init(c['initial'])
    es=ar.edits(c)
    assert flips==phase_faults(ar,plan,c)
    l,x,y,u,r=grid.special
    hashes={}
    first=0
    tie=False
    cause='censored'
    cnt=0
    def save(t):
        j=0 if not t else plan.stops[t-1]
        idx=(full,b,t,key if t>=ph.first else tuple(flips.get(t,())),tuple(sorted(words.items())))
        if idx not in frames:
            raw,k=ph.snapshot(t)
            frames[idx]=frame(full,raw,k,words)
        hashes[j]=frames[idx]
    save(0)
    for t in range(129):
        if t:
            for j,i,m in es[2*t-2:2*t]:
                dev.flip(words,i,m)
                cnt+=pop(m)
            if not first:
                mem=False
                for i in (x,y):
                    for age in range(1+int(full)):
                        mem |= measure(words,i,grid.D,w,3*age)[0] != bit<<((t-age)%2)
                stall=t==ph.first
                if mem or stall:
                    first=t
                    tie=bool(mem and stall)
                    cause='stall' if stall else 'memory'
            if t==32 or t==128:
                save(t)
        slow=ph.bad.get(t)
        # Cache exact data transforms, only when the entire potential reader
        # support fitted in the previous and current prefix. Healthy phase
        # offsets are translation invariant under adding one mod 3.
        ix=(dtype,t==0,tuple(sorted(words.items()))) if not slow and len(words)<80 else None
        prev=memo.get(ix)
        if prev and prev[0]<plan.ends[t]:
            words=dict(prev[1])
        else:
            high=sweep(dev,plan,words,t,slow)
            if ix is not None and high<plan.ends[t] and len(memo)<20000:
                memo[ix]=(high,tuple(words.items()))
    save(129)
    return dict(id=name,hashes=hashes,denied=ph.denied,attempts=plan.stops[-1],flips=cnt,
                first=first or None,tie=tie,cause=cause,final_support=len(words))

def work(arg):
    key,ids=arg
    cs=groups[key]
    flips=phase_faults(ar,plan,cs[0])
    ph=load_phase(plan,key,flips,key in rare)
    return [trajectory(cs[i],ph,flips,key) for i in ids]

def interval(k,n):
    z=1.959963984540054
    mid=(k+z*z/2)/(n+z*z)
    half=z*sqrt(k*(n-k)/n+z*z/4)/(n+z*z)
    return (max(0.,mid-half),min(1.,mid+half))

def score(arc,rows):
    table=defaultdict(list)
    cases={c['id']:c for c in arc.cases}
    for r in rows:
        name=r['id']
        _,bit,chan,p,seed=arc.meta[name]
        c=cases[name]
        table[c['w'],bit,c['wire'],c['mode'],chan,p].append(r)
    stats=[]
    for key,rr in sorted(table.items()):
        w,bit,wire,mode,chan,p=key
        theoretical=survival(w,bit,wire=='full',mode,p,'E' in chan,
                             0 if 'P' not in chan else int(chan[-1]))
        assert len(rr)==32
        for n,exact in zip((32,128),theoretical):
            live=sum(r['first'] is None or r['first']>n for r in rr)
            lo,hi=interval(live,len(rr))
            stats.append(dict(w=w,bit=bit,wire=wire,mode=mode,channel=chan,p=p,n=n,
                              survivors=live,rate=live/len(rr),exact=exact,lo=lo,hi=hi,
                              covered=lo<=exact<=hi))
    import csv
    with (ROOT/'survival.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(stats[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(stats)
    return stats

def run():
    import multiprocessing as mp
    arc=Archive()
    jobs=[]
    for key,cs in fault_groups(arc).items():
        size=32 if key[2]==0 else len(cs)
        for i in range(0,len(cs),size):
            jobs.append((key,range(i,min(i+size,len(cs)))))
    rows=[]
    with mp.Pool(6,initializer=setup) as pool:
        for j,v in enumerate(pool.imap_unordered(work,jobs)):
            rows.extend(v)
            if j%30==0:
                print('S4',j,len(rows),flush=True)
    rows.sort(key=lambda r:r['id'])
    dump('continuous.json',rows)
    stats=score(arc,rows)
    print(len(rows),Counter(r['cause'] for r in rows),sum(r['covered'] for r in stats),len(stats),flush=True)
    return rows




def spot():
    """Compare core serial requests with complete recorded halo phase inputs.
    These selected tapes include denied requests, repeated flips and both codes."""
    setup()
    audited=[]
    for c in ar.cases:
        name=c['id']
        meta=ar.meta[name]
        if meta[0]!='S4':
            continue
        _,bit,chan,p,seed=meta
        if not (bit and p==.01 and ((chan=='E+P5' and seed==13) or
                                      (chan=='E+P8' and seed==21))):
            continue
        full=c['wire']=='full'
        b=c['bpc']
        grid=plan.grid
        dev=Device(grid,c['w'],full,c['mode'],b)
        key=full,b,p,seed
        ph=load_phase(plan,key,phase_faults(ar,plan,c),True)
        words=dev.init(c['initial'])
        slow_words=words.copy()
        seq=plan.order[:plan.ends[-1]]
        seq.append(plan.order[-1])
        core=set(seq)
        halo={i+d for i in core for d in dev.adj[i&1]}-core
        k,level,raw=[bytearray(grid.n) for _ in range(3)]
        edits=ar.edits(c)
        accepted=denied=0
        for t in range(plan.T):
            if t:
                for _,i,m in edits[2*t-2:2*t]:
                    dev.flip(words,i,m)
                    raw[i]^=dev.flip(slow_words,i,m)
                    level[i]=DECODE[b][raw[i]]
            slow=ph.bad.get(t)
            for i in halo:
                level[i]=slow[0][i] if slow else t%3
            if slow:
                assert all(level[i]==slow[0][i] for i in core)
            sweep(dev,plan,words,t,slow)
            for i in (seq[1:]+seq[-1:] if t==0 else seq):
                if dev.step(i,slow_words,raw,level,k):
                    accepted+=1
                else:
                    denied+=1
            assert words==slow_words,(name,t)
            if slow:
                assert all(level[i]==slow[1][i] for i in core)
        p0,k0=ph.snapshot(129)
        assert all((raw[i],k[i])==(p0[i],k0[i]) for i in core)
        audited.append([name,accepted,denied])
    assert len(audited)==10
    dump('spot.json',audited)
    return audited
