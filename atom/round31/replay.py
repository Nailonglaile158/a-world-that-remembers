"""Independent replay from frozen streams. Small tapes use literal single attempts."""
import heapq
from collections import Counter
from raw import *
from tapes import Archive,Plan,Phases,phase_faults,fault_groups,phase_file
from inputs import sync

def metadata(ar,c):
    return [c['id'],*ar.meta[c['id']],c['w'],c['wire'],c['mode'],c['bpc']]

def short(ar):
    starts={}
    cases=[]
    histogram={}
    for c in ar.cases:
        name=c['id']
        meta=ar.meta[name]
        group=meta[0]
        if group not in ('S1','S2'):
            continue
        edits=ar.edits(c)
        j=edits[0][0]
        key=(c['tape'],c['w'],c['wire'],c['mode'],c['bpc'],tuple(map(tuple,c['initial'])))
        if key not in starts:
            grid,seq=ar.small(c)
            dev=Device(grid,c['w'],c['wire']=='full',c['mode'],c['bpc'])
            words=dev.init(c['initial'])
            ph,level,k=[bytearray(grid.n) for _ in range(3)]
            initial=frame(dev.full,ph,k,words)
            for i in seq[:j]:
                allowed=dev.step(i,words,ph,level,k)
                assert allowed
            starts[key]=(dev,seq,words,ph,level,k,initial)
        dev,seq,*stored,initial=starts[key]
        grid=dev.grid
        words,ph,level,k=[v.copy() for v in stored]
        hashes={0:initial}
        l,x,y,u,r=grid.special
        for pos,i,m in edits:
            assert pos==j
            ph[i]^=dev.flip(words,i,m)
            level[i]=DECODE[dev.b][ph[i]]
        hashes[j]=frame(dev.full,ph,k,words)
        extra={}
        if group=='S1':
            _,bit,prev,m=meta
            want=bit<<(1 if prev else 0)
            probes=[measure(words,i,dev.D,dev.w,3*prev)[0] for i in (x,y)]
            bad=any(v!=want for v in probes)
            label=f'{dev.w}/{bit}/{dev.full}/{dev.heal}/{prev}'
            h=histogram.setdefault(label,[0]*(2*dev.w+1))
            h[pop(m)]+=int(bad)
            extra.update(probes=probes,bad=bad)
        else:
            _,s,e,m,flat=meta
            i=grid.id(e)
            orig=ph[i]
            d=level[i]
            a=s%3
            ring=([i] if d==3 else [i,u,l] if d==(a+1)%3 else [i,r,u])
            if d==a or flat:
                ring=[]
            elif d!=3:
                assert all(b0-a0 in dev.adj[a0&1] and (level[b0]-level[a0])%3==2
                           for a0,b0 in zip(ring,ring[1:]+ring[:1]))
            reason='flat' if flat else 'recoded' if d==a else 'invalid' if d==3 else 'cycle'
            extra.update(standard=CODE[dev.b][a],phase_after_flip=orig,decoded=d,ring=ring,reason=reason)
        log=[]
        for pos,i0 in enumerate(seq[j:],j+1):
            ok=dev.step(i0,words,ph,level,k)
            if group=='S2':
                log.append([i0,int(ok),ph[i0],k[i0]])
            else:
                assert ok
            if pos in c['checkpoints']:
                hashes[pos]=frame(dev.full,ph,k,words)
            if group=='S1' and pos==j+3:
                # Compare the entire nonzero support at the actual local progress.
                def ideal(i):
                    if not bit or i not in kid:
                        return 0
                    z=k[i]
                    return pack(dev.w,1-z%2,z%2) | (pack(dev.w,z%2,1-z%2)<<3 if dev.full else 0)
                kid=set(map(grid.id,K))
                dh=sum(pop(words.get(i,0)^ideal(i)) for i in set(words)|kid)
                extra['dH']=dh
                if not bad and dev.heal:
                    assert dh==0
                if not dev.heal and not prev and pop(m)==1:
                    assert dh==1+int(dev.full)
        if group=='S2':
            if d==3:
                assert all(not yes for site,yes,_,_ in log[:-1] if site==i or site-i in dev.adj[i&1])
            if ring:
                assert all(sum(t==p and not yes for t,yes,_,_ in log)>=3 for p in ring)
                assert not any(t in ring and yes for t,yes,_,_ in log)
            else:
                z=next(row for row in log if row[0]==i and row[1])
                assert z[2]==CODE[dev.b][(d+1)%3]
            assert log[-1][1]==1
            extra['attempts']=log
        cases.append(dict(id=name,hashes=hashes,**extra))
    for key,h in histogram.items():
        w,bit=map(int,key.split('/')[:2])
        expected=[0,0,2,4,1] if w==2 else ([0,0,0,12,7,4,0] if bit else [0,0,0,0,7,0,0])
        assert h==expected,(key,h)
    dump('histograms.json',histogram)
    return cases

class View:
    """Actual old/updated level at a neighbour in a serial pass."""
    def __init__(self,plan,t,slow):
        self.rank=plan.rank
        self.slow=slow
        self.off=plan.offset and t>0
        self.warm=plan.offset and t==0
        self.l,self.r=plan.order[0],plan.order[-1]
        self.a=t%3
        self.b=(t+1)%3
        if slow:
            self.start,self.end=slow
    def __getitem__(self,i):
        lead=self.rank[i]<self.index
        if self.slow:
            return self.end[i] if lead else self.start[i]
        if self.warm and i==self.l:
            return 0
        if self.off:
            if i==self.l:
                return self.a if lead else (self.a+2)%3
            if i==self.r:
                return self.b
        return self.b if lead else self.a

def sweep(dev,plan,words,t,slow=None,hook=None):
    # Every omitted data evaluation has identically zero input, including both
    # slots. Newly nonzero words activate later readers in the very same pass.
    order,rank=plan.order,plan.rank
    n=plan.ends[t]
    last=len(order)-1 if plan.offset else -1
    pool=set()
    for i in words:
        pool.add(rank[i])
        pool.update(rank[i+d] for d in dev.adj[i&1] if 0<=i+d<len(rank))
    if hook:
        pool.update((0,1))
    if plan.offset:
        pool.add(last)
        if t==0:
            pool.discard(0)
    q=[j for j in pool if j<n or j==last]
    heapq.heapify(q)
    level=View(plan,t,slow)
    high=max((j for j in pool if j!=last),default=0)
    while q:
        j=heapq.heappop(q)
        i=order[j]
        level.index=j
        if slow and level.start[i]==level.end[i]:
            continue
        before=level[i]
        old=words.get(i,0)
        v,g,prior=dev.local[i&1](i,words,level,before)
        if v:
            words[i]=v
        elif old:
            del words[i]
        if hook:
            hook(j,i,v,g,prior,level)
        if not old and words.get(i,0):
            for d in dev.adj[i&1]:
                k=rank[i+d]
                if k>j and k not in pool:
                    pool.add(k)
                    if k!=last:
                        high=max(high,k)
                    if k<n or k==last:
                        heapq.heappush(q,k)
    if plan.offset and t==0:
        # r has a second attempt after all ordinary first publications.
        i=order[-1]
        level.index=last+1
        v,_,_=dev.local[i&1](i,words,level,1)
        if v:
            words[i]=v
        else:
            words.pop(i,None)
    return high

def audit_circuit(ar,c,plan,dev,ref):
    name=c['id']
    _,tag,T,edge,reader,hurt=ar.meta[name]
    grid=plan.grid
    source,target=map(grid.id,(edge,reader))
    assert plan.order[0]==source and plan.order[1]==target
    (at,i,m),=ar.edits(c)
    assert at==1 and i==source
    words=dev.init(c['initial'])
    hashes={}
    initial=bytearray(grid.n)
    hashes[0]=frame(dev.full,initial,initial,words)
    events=[]
    def hook(j,i,v,g,old,level):
        if j>1:
            return
        if t==0 and j==0:
            residue=dev.flip(words,i,m)
            assert g==1 and not residue
            events.append([1,i,g,words.get(i,0)^v])
        if t==0 and j==1:
            assert level[source]==1 and level[target]==0
            assert v==expect(target,1)
            events.append([2,i,g,words.get(source,0)])
        if t==0:
            initial[i]=1
            hashes[j+1]=frame(dev.full,initial.translate(bytes(CODE[5]).ljust(256,b'\0')),initial,words)
        if t==1 and j==0:
            assert v==expect(i,2)
            events.append([plan.stops[0]+1,i,g,v^expect(i,2)])
    def expect(i,t):
        return ref[t].get(i,0) | ((ref[t-1].get(i,0)<<3) if dev.full else 0)
    checks=[]
    for t in range(T):
        sweep(dev,plan,words,t,hook=hook if t<2 else None)
        # The full reference support at every age lies in the core. Outside
        # that core the all-zero reference holds also in the sloping halo.
        want={i:expect(i,t+1) for i in ref[t].keys()|ref[t+1].keys()}
        diff={i:words.get(i,0)^want.get(i,0) for i in words.keys()|want.keys()
              if words.get(i,0)!=want.get(i,0)}
        assert diff==({source:m} if t==0 and m else {}),(tag,t,diff)
        checks.append(sum(map(pop,diff.values())))
        if plan.stops[t] in c['checkpoints']:
            k=plan.shape(t+1)
            hashes[plan.stops[t]]=frame(dev.full,k.translate(bytes(CODE[5][i%3] for i in range(256))),k,words)
    assert len(events)==3
    return dict(id=name,hashes=hashes,events=events,dH=checks,attempts=plan.stops[-1],
                core=plan.core,core_dH=checks[-1])

def circuits(ar):
    known={key:val for val,key in (line.split() for line in (ROOT.parent/'round28/frames.sha256').read_text().splitlines())}
    plans={}
    devices={}
    refs={}
    out=[]
    for c in ar.cases:
        meta=ar.meta[c['id']]
        if meta[0]!='S3':
            continue
        name,T=meta[1:3]
        if c['tape'] not in plans:
            plans[c['tape']]=Plan(ar,c)
        plan=plans[c['tape']]
        grid=plan.grid
        full=c['wire']=='full'
        key=(grid.D,c['w'],full)
        if key not in devices:
            devices[key]=Device(grid,c['w'],full,1,5)
        dev=devices[key]
        if name not in refs:
            traj=sync({grid.pos(i):v for i,v in c['initial']},c['w'],T)
            a,b,y,d=plan.core
            for t,w in enumerate(traj):
                assert all(a<=x<=b and y<=j<=d for x,j,z in w)
                payload=''.join(f'H,{s},{x},{j},{"hn"[z]}\n' for h,s in enumerate('abc')
                                for x,j,z in sorted(w) if w[x,j,z]&(1<<h))
                assert sha(payload.encode())==known[f'{name}/{t}']
            refs[name]=[{grid.id(i):v for i,v in w.items()} for w in traj]
        out.append(audit_circuit(ar,c,plan,dev,refs[name]))
    dump('circuits.json',out)
    print('circuits',len(out),flush=True)
    return out
