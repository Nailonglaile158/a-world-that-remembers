from guard40 import ROOT,check
from engine40 import ABS,AP,HA,M
from math import comb,fsum,sqrt
from random import Random
import math,json
def transition(p):
    rows=[]
    for w in range(6):
        a=[0.]*19
        for loss in range(w+1):
            for gain in range(19-w):
                k=loss+gain
                a[w-loss+gain]+=math.comb(w,loss)*math.comb(18-w,gain)*p**k*(1-p)**(18-k)
        rows.append(a[:7]+[sum(a[6:])])
    return list(zip(*rows))
def move(trans,v):
    a,b,c0,d,e0,f=v
    return [a*x+b*y+c0*z+d*u+e0*h+f*k for x,y,z,u,h,k in trans]
def tail(plan,t):
    if plan=='D1':return int(t==1)
    if plan=='D3':return int(t<=3)
    if plan=='R25':return .75**(t-1)
    return t**(-float(plan[1:]))
def asymptotic(p):
    mat=transition(p);v=[1.,0.,0.,0.,0.,0.]
    plans=ABS[:-1]
    acc={name:[0.,0.,0.] for name in plans}
    powers=[float(x[1:]) for x in plans[3:]]
    t=0;dbl=0.;block=1;clock=0;prefix=1.
    while True:
        t+=1
        survival=sum(v)
        if survival<1e-40:break
        nxt=move(mat,v)
        six,exit0=nxt[6:]
        tails=[int(t==1),int(t<=3),.75**(t-1)]+[t**(-a) for a in powers]
        for key,prob in zip(plans,tails):
            r=acc[key];r[0]+=prob*survival;r[1]+=prob*exit0;r[2]+=prob*six
        dbl+=prefix*survival**M
        clock+=1
        if clock==block:
            prefix*=sum(nxt[:6])**M
            clock=0;block*=2
        v=nxt[:6]
    out={}
    for plan,(r,q,q6) in acc.items():
        out[plan]=dict(single_mean_out=r/q,cycle_out=q,cycle_six=q6,
                       inverse_mean_out=(q/r),residual_bound=survival)
    out['DOUBLE']=dict(patch_mean_out=dbl)
    return dict(p=p,steps=t,curves=out)
def theory():
    data=[asymptotic(.001/2**k) for k in range(7)]
    for x,y in zip(data,data[1:]):
        for name in ABS:
            a=x['curves'][name];b=y['curves'][name]
            field='patch_mean_out' if name=='DOUBLE' else 'single_mean_out'
            b['local_order']=math.log2(b[field]/a[field])
    return data

def stationary(p,plan):
    # Age-weighted probability of a raw pre-service word outside radius five.
    # No absorbing stop, a regenerative comparison relative to last codeword.
    if plan=='DOUBLE':return None
    if plan.startswith('P'):
        alpha=float(plan[1:]);last=math.ceil(10/p)
    else:last={'D1':1,'D3':3,'R25':700}[plan]
    den=math.log1p(-2*p)
    def error(a):
        x=-.5*math.expm1(den*a)
        return sum(b*x**j*(1-x)**(18-j) for j,b in bins)
    bins=[(j,math.comb(18,j)) for j in range(6,19)]
    num=0.;mu=0.
    for a in range(1,last+1):
        s=tail(plan,a)
        num+=s*error(a);mu+=s
    if plan.startswith('P'):
        raw_num,raw_den=num,mu
        u=last+.5
        rem=u**(1-alpha)/(alpha-1)
        num+=rem*sum(b for _,b in bins)/2**18
        mu+=rem
    # bound monotone sum on omitted ages by integral and binomial tail bounds
    if plan.startswith('P'):
        lo=(last+1)**(1-alpha)/(alpha-1)
        hi=last**(1-alpha)/(alpha-1)
        low=(raw_num+lo*error(last+1))/(raw_den+hi)
        high=(raw_num+hi*sum(b for _,b in bins)/2**18)/(raw_den+lo)
    else:low=high=num/mu
    return dict(B=num/mu,low=low,high=high,mu=mu)
def exposure():
    out=[]
    for alpha in ('P2.5','P4.5','P6','P6.5','P7','P8','R25','D1','D3'):
        ps=[.001/2**i for i in range(7)]
        details=[stationary(p,alpha) for p in ps]
        vals=[v['B'] for v in details]
        out.append(dict(plan=alpha,p=ps,prob=vals,details=details,orders=[math.log2(a/b) for a,b in zip(vals,vals[1:])],last_order=math.log2(vals[-2]/vals[-1])))
    return out

def distribution(plan,p,six):
    # Assemble first-hit masses from positive flux only. No 1-survival subtraction.
    mat=transition(p)
    alive=[1.,0.,0.,0.,0.,0.]
    over=[fsum(comb(w,i)*comb(18-w,j)*p**(i+j)*(1-p)**(18-i-j)
               for i in range(w+1) for j in range(19-w) if w-i+j>6) for w in range(6)]
    skips=0.
    s=[1.]
    hit=[0.]
    for t in range(1,HA+1):
        previous=alive
        r=move(mat,alive)
        alive=r[:6]
        if six:
            # Sum the >6 terms directly.
            for w,v in enumerate(previous):
                skips+=v*over[w]
        s.append(fsum(alive)+skips)
        hit.append(r[6] if six else r[7])
    S=[1.];H=[0.]
    if plan=='DOUBLE':
        span=1
        while len(S)<=HA:
            prefix=S[-1]
            for t in range(1,min(span,HA+1-len(S))+1):
                S.append(prefix*s[t]);H.append(prefix*hit[t])
            span*=2
    else:
        def mass(t):
            if plan.startswith('P'):return tail(plan,t)*(-math.expm1(-float(plan[1:])*math.log1p(1/t)))
            if plan=='R25':return .25*tail(plan,t)
            return float(t==(1 if plan=='D1' else 3))
        weights=[0.]+[mass(t)*s[t] for t in range(1,HA+1)]
        for t in range(1,HA+1):
            for arr,src in ((S,s),(H,hit)):
                arr.append(tail(plan,t)*src[t]+fsum(weights[g]*arr[t-g] for g in range(1,t)))
    events=[H[t]*fsum(S[t-1]**(M-1-j)*S[t]**j for j in range(M)) for t in range(1,HA+1)]
    restricted=events.copy()
    restricted[-1]+=S[-1]**M
    assert abs(fsum(restricted)-1)<2e-10
    avg=fsum(S[t]**M for t in range(HA))
    assert abs(fsum((i+1)*q for i,q in enumerate(restricted))-avg)<1e-7
    se=sqrt(fsum(q*(i+1-avg)**2 for i,q in enumerate(restricted))/256)
    return dict(mean=avg,se=se,rate=fsum(events),mass=restricted)

def evaluate(summary):
    out=[]
    for j,x in enumerate(r for r in summary['groups'] if r['scene']=='absence'):
        p=x['ppm']/1e6
        o,upper=[distribution(x['model'],p,h) for h in (False,True)]
        rng=Random(40310000+j)
        cdf=[];w=o['mass']
        for i in range(1,HA+1):cdf.append(fsum(w[:i]))
        actual=x['out_mean']
        err=abs(actual-o['mean'])
        ge=sum(abs(sum(rng.choices(range(1,HA+1),cum_weights=cdf,k=256))/256-o['mean'])>=err for _ in range(20000))
        out.append(dict(model=x['model'],ppm=x['ppm'],out=o,hit6=upper,z=(actual-o['mean'])/o['se'],
                        mc_p=(ge+1)/20001,observed=actual))
    return out
if __name__=='__main__':
    check()
    q=theory()
    b=exposure()
    for row,age in zip(q,next(x for x in b if x['plan']=='P7')['details']):
        p=row['p']
        u=18564*p**6*math.log(1/p)
        row['log6']=row['curves']['P6']['cycle_out']/(6*u)
        row['log7']=age['mu']*age['B']/u
    result=dict(order=q,exposure=b)
    (ROOT/'limits.json').write_text(json.dumps(result,sort_keys=True,allow_nan=False)+'\n')
    if (ROOT/'summary.json').exists():
        rows=evaluate(json.loads((ROOT/'summary.json').read_bytes()))
        (ROOT/'finite.json').write_text(json.dumps(rows,sort_keys=True,allow_nan=False)+'\n')
        print(max(abs(z['z']) for z in rows),min(z['mc_p'] for z in rows))
