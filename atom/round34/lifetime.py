"""P18 low-noise first exit and a two-sided bracket, separate from raw trials."""
import sys
sys.dont_write_bytecode=True
from decimal import Decimal as Q,localcontext
from math import comb,log
from statistics import mean,stdev
from random import Random
from bisect import bisect_right
from engine import ROOT,check
import csv
M=288
N=2000
def matrix(p,upper):
    # Uniform independent flips: number of reversals i and new hits j.
    rows=[]
    for a in range(6):
        row=[Q(0)]*7
        for i in range(a+1):
            for j in range(19-a):
                w=a-i+j
                pr=comb(a,i)*comb(18-a,j)*p**(i+j)*(1-p)**(18-i-j)
                if w<6: row[w]+=pr
                elif upper and w>6: row[6]+=pr
        rows.append(row)
    rows.append([Q(0)]*6+[Q(1)])
    return rows

def law(p,plan,upper):
    mat=matrix(p,upper)
    v=[Q(1)]+[Q(0)]*6
    def step(v):
        return [sum(x*y for x,y in zip(v,col)) for col in zip(*mat)]
    if plan[0]!='R':
        d=int(plan[1:]) if plan[0]=='D' else 1
        surv=[Q(1)]
        for _ in range(d):
            v=step(v)
            surv.append(sum(v)**M)
        mu=sum(surv[:-1])/(1-surv[-1])
        def sample(rng):
            import math
            x=math.log1p(-rng.random())
            block=float(surv[-1].ln())
            t=int(x/block)
            y=x-t*block
            return t*d+next(j for j in range(1,d+1) if y>=float(surv[j].ln()) or j==d)
        return mu,sample
    r=Q(plan[1:])/100
    alpha=(1-r)/min(map(sum,mat))
    assert alpha<1
    # Normalized substochastic iteration followed by common reset.
    # Bound the geometric tail by the a posteriori TV contraction error.
    S=Q(1)
    accum=Q(0)
    logs=[0.]
    for t in range(1,1001):
        u=step(v)
        h=sum(u)
        u=[x*(1-r)/h for x in u]
        u[0]+=r
        eps=sum(abs(x-y) for x,y in zip(u,v))/(2*(1-alpha))+Q('1e-46')
        if eps<Q('1e-38'):break
        accum+=S
        S*=h**M
        logs.append(float(-S.ln()))
        v=u
    assert eps<Q('1e-38') and h+eps<1
    # S is survival at the start of window t.
    mu=accum+S/(1-(h+eps if upper else h-eps)**M)
    rate=float(-M*h.ln())
    def sample(rng):
        import math
        y=-math.log1p(-rng.random())
        if y<logs[-1]:return bisect_right(logs,y)
        return len(logs)+int((y-logs[-1])/rate)
    return mu,sample

def leading(plan):
    if plan[0]!='R':return (int(plan[1:]) if plan[0]=='D' else 1)**5
    r=float(plan[1:])/100
    q=1-r
    # E[G^6]/E[G], geometric on 1,2,...
    return (1+57*q+302*q**2+302*q**3+57*q**4+q**5)/r**5

def main():
    check()
    with (ROOT/'bounds.csv').open('w') as fp,(ROOT/'exit_samples.csv').open('w') as fq,localcontext() as ctx:
        ctx.prec=60
        a=csv.writer(fp,lineterminator='\n')
        b=csv.writer(fq,lineterminator='\n')
        a.writerow('plan p n factor leading lower upper exit_mean exit_SE'.split())
        b.writerow(['plan','p','exit_windows_in_rep_order'])
        for j,plan in enumerate(('D1','D2','D3','R50','R25','X1')):
            for i,p in enumerate(('.012','.008','.005','.003','.002')):
                rng=Random(3407100+9000000+j*1000+i)
                mu,sample=law(Q(p),plan,False)
                high,_=law(Q(p),plan,True)
                assert mu<=high
                row=[sample(rng) for _ in range(N)]
                factor=leading(plan)
                a.writerow([plan,p,N,factor,1/(M*18564*factor*float(p)**6),
                            float(mu),float(high),mean(row),stdev(row)/N**.5])
                b.writerow([plan,p,' '.join(map(str,row))])
if __name__=='__main__':main()
