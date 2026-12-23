"""R35 conditional-window sampling, independent seeds per 256-replicate batch."""
from core36 import *
from scout_stage8c import VOLS,WIDTH,ORDER,sampler,tickets,sweep
from itertools import product
from math import comb,fsum,expm1,sqrt,log
from statistics import mean,stdev
from multiprocessing import Pool
import os
BASE=SEED+40000000
def independent(arg):
    size,m,f,block=arg
    V=VOLS[size]
    n=len(V)*WIDTH[m]
    d=ORDER[m]
    hit=sampler(V,m)
    rng=Random(BASE+10000*size+1000*m+100*f+block)
    order_rng=Random(BASE+20000+10000*size+1000*m+100*f+block)
    bridge=[tickets(V,m,U,a) for a in (0,1)]
    result=[]
    for p in (.002,.0005,.000125):
        def mass(n,j):return comb(n,j)*p**j*(1-p)**(n-j)
        phase=fsum(mass(18,j) for j in range(6,19))
        qP=-expm1(len(V)*log1p(-phase))
        tails=[mass(n,j) for j in range(d,n+1)]
        q=fsum(tails)
        qD=q*(2-q) if f else q
        def draw():
            a=rng.random()*q
            j=d
            while j<n and a>=tails[j-d]:
                a-=tails[j-d]
                j+=1
            return rng.sample(range(n),j)
        def fail(age):
            # Condition on at least one slot at or above threshold.
            if not f:usecur,useprev=True,False
            else:
                u=rng.random()*(2-q)
                usecur,useprev=(u<1),(u>=1-q)
            if useprev and hit(draw(),1-age):return True
            if not usecur:return False
            edits=draw()
            if hit(edits,age):return True
            # Outside K the bridge alone has two populated paths.
            # Removing correct wounds cannot worsen a K vote: at most
            # one populated edge per path. Only possible hidden cases
            # need the complete explicit transaction order.
            if size and sum(k>=2*WIDTH[m] for k in edits)>3*m//2:
                mask=sum(1<<k for k in edits)
                if any(sum(bool(y&mask) for y in group)>3*m//2 for group in bridge):
                    errors,diff=sweep(m,f,V,4+age,mask,0,order_rng)
                    return bool(errors or diff)
            return False
        for mixed in (0,1):
            chance=qP*mixed+(1-qP*mixed)*qD
            log0=log1p(-chance)
            ns=256
            times=[]
            flags=[]
            for _ in range(ns):
                t=0
                while True:
                    # Separate odd/even position so float rounding for very
                    # large jumps cannot lock the bright channel to one parity.
                    t+=2*int(log1p(-rng.random())/(2*log0))+1+(rng.random()>=1/(2-chance))
                    if mixed and rng.random()*chance<qP:
                        flags.append(1)
                        break
                    if fail((t-1)%2):
                        flags.append(0)
                        break
                times.append(t)
            result.append((p,mixed,times,flags))
    return arg,result

def main():
    check()
    coeff={}
    for size,m in product((0,1),(2,3,4)):
        a,b=r.coefficient(VOLS[size],m)
        for f in (0,1):coeff[size,m,f]=float(a*(1+f)+sum(b)/2)
    tasks=list(product((1,0),(4,3,2),(0,1),range(16)))
    data={}
    with Pool(int(os.getenv('R36_WORKERS','8'))) as pool:
        for (size,m,f,block),rows in pool.imap(independent,tasks):
            for p,mix,times,flags in rows:
                assert len(times)==len(flags)==256
                data.setdefault((size,m,f,mix,p),[]).extend(zip(times,flags))
    samples=[]
    summary=[]
    for size,m,f,mix in product((0,1),(2,3,4),(0,1),(0,1)):
        for p in (.002,.0005,.000125):
            ix=len(summary)
            g=data[size,m,f,mix,p]
            N=len(g)
            assert N==4096
            samples.extend(dict(cell=ix,rep=i,T=t,phase=h) for i,(t,h) in enumerate(g))
            v=len(VOLS[size])
            ce=coeff[size,m,f]
            cp=18564*v*mix
            d=ORDER[m]
            reference=1/(ce*p**d+cp*p**6)
            strict=1/((ce+(cp if d==6 else 0))*p**d)
            times,flags=zip(*g)
            mu=mean(times)
            err=mu/reference-1
            summary.append(dict(cell=ix,v=v,m=m,wire=f,mix=mix,p=p,n=N,cE=ce,cP=cp,
                                mean=mu,se=stdev(times)/sqrt(N),strict=strict,strict_error=mu/strict-1,
                                benchmark=reference,error=err,review=int(abs(err)>.05),
                                phase=sum(flags),slope=''))
        slope=log(summary[-3]['mean']/mu)/log(16)
        for row in summary[-3:]:row['slope']=slope
    save('low_samples.csv',samples)
    save('low.csv',summary)
    print('low',len(summary),N,'flagged',sum(x['review'] for x in summary),flush=True)
if __name__=='__main__':main()
