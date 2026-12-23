"""Low-weight data audit, exact leading coefficients and phase checks."""
from direct import *
from fractions import Fraction
import itertools

def coeff(V,w,full):
    n=w*len(V)
    out=[]
    for bright in (True,False):
        totals=Counter()
        for hist in range(1+full):
            for inds in combinations(range(n),w):
                m=sum(1<<i for i in inds)
                diff=mask_words(m,V,w)
                cur=ref(w,bright)
                prev=swap(cur) if full else EMPTY
                if hist:
                    prev=xor(prev,diff)
                else:
                    cur=xor(cur,diff)
                if hit(w,cur,prev,bright,full):
                    totals['probe']+=1
                    continue
                A,B,g=evaluate(w,prev if full else swap(cur),0 if full else OM)
                if LM&(A|B|g):
                    totals['left']+=1
                    continue
                if hist:
                    continue
                A,B,g=evaluate(w,cur,0 if full else RM)
                a,b,_=ref(w,bright)
                F=((A^a)|(B^b)|g)&OM
                if F:
                    D0=diff[0]|diff[1]|diff[2]
                    totals[(pop(F),pop(F|D0))]+=1
        q=Fraction(totals['probe']+totals['left'])
        q+=sum(Fraction(k[0],k[1])*v for k,v in totals.items() if isinstance(k,tuple))
        out.append(dict(a_bright=bright,counts={str(k):v for k,v in totals.items()},
                        c=str(q),value=float(q)))
    return out

def audit_case(arg):
    size,w,full=arg
    V=K if size==6 else VPLUS
    n=w*size
    N=n*(1+full)
    rng=Random(3202200+1000*size+100*w+full)
    # A fresh independent permutation pair per mask, in addition to K forward/back.
    seed0=3202300+1000*size+100*w+full
    buckets=[]
    examples={}
    serial=0
    for h in range(1,w+2):
        if h<=2 or comb(N,h)<=3000:
            masks=[sum(1<<i for i in t) for t in combinations(range(N),h)]
            kind='all'
        else:
            want=min(4000,comb(N,h))
            take=set()
            while len(take)<want:
                take.add(sum(1<<i for i in rng.sample(range(N),h)))
            masks=sorted(take)
            kind='sample'
        def trial(m,force=False):
            nonlocal serial
            serial+=1
            seed=seed0+1000000*serial
            rp=Random(seed)
            cur=xor(ref(w,True),mask_words(m% (1<<n),V,w))
            prev=xor(ref(w,False),mask_words(m>>n,V,w)) if full else EMPTY
            chk=hit(w,cur,prev,True,full)
            states=[]
            outside=[]
            record=[]
            for prior in (1,2,0,0):
                seq=order(rp,V,prior)
                result=audit_pass(w,full,cur,prev,True,seq)
                a,b,err=signature(w,full,cur,prev,True,result)
                states.append((a,b))
                outside.append(any(t&~bits(V) for t in a+b))
                record.append((a,b,err,seq))
            ds=[weight(a)+weight(b) for a,b in states]
            vals={'K_read':chk,'retained':any(ds),'outside':any(outside),
                  'order':len(set(states))>1,'random_pair':states[2]!=states[3],
                  'hidden':not chk and len(set(states))>1,
                  'drive':any(e for a,b,e,sq in record)}
            if h<w:
                assert not any(vals.values()),(arg,m,vals)
            tags=[k for k in ('retained','random_pair','hidden','outside') if vals[k] and k not in examples]
            if force:
                tags+=['R31']
            if tags:
                for a,b,e,sq in record:
                    assert signature(w,full,cur,prev,True,literal(w,full,cur,prev,True,sq))==(a,b,e)
                obj=dict(mask=m,weight=h,seed=seed,initial_bad=chk,distances=ds,edits=[
                    ['prev' if t>=n else 'curr',V[(t%n)//w],'abc'[t%w]] for t in range(N) if m>>t&1],
                    traces=[dict(d_curr=sparse(a),d_prev=sparse(b),bad_driver=sparse((e,))[0],
                                 disturbed_order=[i for i in sq[1] if i in V]) for a,b,e,sq in record])
                examples.update({k:obj for k in tags})
            return vals
        totals=Counter()
        for m in masks:
            totals.update(trial(m))
        buckets.append(dict(weight=h,kind=kind,n=len(masks),counts=dict(totals)))
        if (w==2 and h==2) or (w==3 and h==4):
            trial(1040 if w==2 else 98496,True)
    assert examples['retained']['weight']==examples['random_pair']['weight']==w
    co=coeff(V,w,full)
    c=sum(Fraction(x['c']) for x in co)/2
    out=dict(size=size,w=w,full=full,buckets=buckets,examples=examples,coefficient=co,
             cE=str(c),mean_cE=float(c))
    print('boundary',arg,c,[x['counts']['random_pair'] for x in buckets],flush=True)
    return out

def phase_checks():
    rows=[]
    for V in (K,VPLUS):
        for full in (0,1):
            locks=guards(V,full)
            dev=Device(GRID,3,full,True,8)
            for s in (2,3,4):
                center=s%3
                code=CODE[8][center]
                counts=Counter()
                def make():
                    k=bytearray([s])*GRID.n
                    for e in LEFT:
                        k[GRID.id(e)]-=1
                    for e in RIGHT:
                        k[GRID.id(e)]+=1
                    lvl=bytearray(x%3 for x in k)
                    ph=bytearray(CODE[8][i] for i in lvl)
                    bright=s in (2,4)
                    words={GRID.id(e):pack(3,int(bright),int(not bright))+
                           ((pack(3,int(not bright),int(bright))<<3) if full else 0) for e in K}
                    return k,lvl,ph,words
                k0,l0,p0,words0=make()
                def apply(edits,deep=False):
                    k,lvl,ph,words=k0.copy(),l0.copy(),p0.copy(),words0.copy()
                    for e,m in edits:
                        i=GRID.id(e)
                        ph[i]^=m
                        lvl[i]=DECODE[8][ph[i]]
                    bad=next((e for e,m in edits if lvl[GRID.id(e)]!=center),None)
                    if bad is not None:
                        d=lvl[GRID.id(bad)]
                        if d==3:
                            ring=(bad,)
                            counts['invalid']+=1
                        else:
                            plus=d==(center+1)%3
                            end,mid=locks[bad][0 if plus else 1]
                            ring=(bad,mid,end) if plus else (bad,end,mid)
                            assert all((lvl[GRID.id(j)]-lvl[GRID.id(i)])%3==2
                                for i,j in zip(ring,ring[1:]+ring[:1]))
                            counts['cycle']+=1
                        for _ in range(3):
                            for e in ring:
                                ok=dev.step(GRID.id(e),words,ph,lvl,k)
                                assert not ok
                    else:
                        for e in list(LEFT)+[i for i,m in edits]:
                            i=GRID.id(e)
                            ok=dev.step(i,words,ph,lvl,k)
                            assert ok and ph[i]==CODE[8][k[i]%3]
                        counts['clean']+=1
                for e in V:
                    for m in range(1,256):
                        if pop(m)<=3:
                            apply([(e,m)])
                for i,j in combinations(V,2):
                    for a in range(8):
                        for b in range(8):
                            apply([(i,1<<a),(j,1<<b)])
                two=[m for m in range(256) if pop(m)==2]
                for t in range(28):
                    apply([(e,two[(t+j)%28]) for j,e in enumerate(V)])
                rows.append(dict(size=len(V),full=full,s=s,counts=dict(counts)))
    dump('phase.json',rows)
    return rows

def run(pool):
    out=pool.map(audit_case,list(itertools.product((6,15),(2,3),(0,1))))
    dump('audit.json',out)
    phase_checks()

if __name__=='__main__':
    import multiprocessing as mp
    with mp.Pool(7) as pool:
        run(pool)
