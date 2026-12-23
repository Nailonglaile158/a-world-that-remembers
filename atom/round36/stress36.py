"""Direct full-patch stress trials. No first-passage lookup."""
from core36 import *
from statistics import mean,median,stdev
from math import sqrt
from itertools import product,groupby
from multiprocessing import Pool
import os
def grid():
    for L,p in [(10,35),(12,35),(10,45),(10,60),(10,25)]:
        for plan in PLANS:
            if p==25 and plan not in ('D3','R25'):continue
            for m,f in product((4,3,2),(0,1)):
                yield L,p,plan,m,f,256 if p==35 else 128

def sample(job,rep):
    L,p,plan,m,f,n=list_grid[job]
    seed=SEED+((L*100+p)*4+PLANS.index(plan))*1000+rep
    phase=Random(seed).random
    order=Random(seed+10000000)
    data=Random(SEED+30000000+job*1000+rep).random
    z=Board(L,f,m)
    G=z.G
    rejected=[0]*G.grid.n
    F=P=M=W=0
    safe=probe_windows=eligible_points=0
    cause='-'
    changed=False
    for t in range(1,H+1):
        active=not(P and M)
        if z.noise(p/1000,phase,data if active else None):
            changed=True
            reason=s.lock(G,z.lv)
            if reason:F,cause=t,reason
        if not P:
            nread,bad=z.probe()
            probe_windows+=int(nread>0)
            eligible_points+=nread
            if bad:P=t
        z.run(eng.calls(z.ids,t,plan,order),active,rejected,changed)
        if not changed:
            safe=max(rejected)
            if plan!='R25':assert safe<=max(G.initial[i] for i in z.ids)-min(G.initial[i] for i in z.ids)
        if not M and z.memory:M=t
        if not W and z.alarm:W=t
        if F:break
    return dict(job=job,rep=rep,F=F,P=P,M=M,alarm=W,cause=cause,
                readable_windows=probe_windows,readable_points=eligible_points,
                C=z.attempts,success=z.success,R=z.maintenance,writes=z.repairs,
                max_block=max(rejected),max_clean_phase_block=safe)
list_grid=list(grid())
def block(arg):
    j,start=arg
    return [sample(j,i) for i in range(start,start+16)]
def ci(row,key,n,k):
    a=k/n;z=1.96;b=1+z*z/n
    c=(a+z*z/(2*n))/b
    h=z*sqrt(a*(1-a)/n+z*z/(4*n*n))/b
    row.update({key:k,key+'_rate':a,key+'_lo':max(0,c-h),key+'_hi':min(1,c+h)})
def stats(row,key,y):
    mu=mean(y)
    h=1.96*stdev(y)/sqrt(len(y))
    row.update({key:mu,key+'_lo':mu-h,key+'_hi':mu+h,key+'_median':median(y)})
def summarize(rows):
    result=[]
    for j,group in groupby(rows,lambda a:a['job']):
        L,p,plan,m,f,n=list_grid[j]
        g=list(group)
        assert len(g)==n and all(x['rep']==i for i,x in enumerate(g))
        out=dict(job=j,L=L,p=p/1000,plan=plan,m=m,wire=f,n=n)
        for e in 'FPM':
            a=[x[e] for x in g if x[e]]
            out[e+'_conditional']=mean(a) if a else ''
            ci(out,e,n,len(a))
        stats(out,'restricted_F',[x['F'] or H for x in g])
        for e in 'PM':
            stats(out,'restricted_F'+e,[x[e] or x['F'] or H for x in g])
            ci(out,e+'_first',n,sum(bool(x[e]) and x[e]!=x['F'] for x in g))
            ci(out,'F_before_'+e,n,sum(bool(x['F']) and not x[e] for x in g))
            ci(out,'F_with_'+e,n,sum(0<x['F']==x[e] for x in g))
            ci(out,'censor_F'+e,n,sum(not x[e] and not x['F'] for x in g))
            assert out[e+'_first']+out['F_before_'+e]+out['F_with_'+e]+out['censor_F'+e]==n
        ci(out,'triple',n,sum(0<x['P']==x['M']==x['F'] for x in g))
        ci(out,'P_earlier',n,sum(0<x['P']<(x['M'] or H+1) for x in g))
        ci(out,'M_earlier',n,sum(0<x['M']<(x['P'] or H+1) for x in g))
        ci(out,'PM_equal',n,sum(0<x['M']==x['P'] for x in g))
        ci(out,'alarm',n,sum(bool(x['alarm']) for x in g))
        ci(out,'censor_F',n,n-out['F'])
        ci(out,'no_probe',n,sum(x['readable_windows']==0 for x in g))
        out['cycles']=sum(x['cause']=='cycle' for x in g)
        for k in ('C','success','R','writes','readable_windows','readable_points'):out[k]=sum(x[k] for x in g)
        for k in ('max_block','max_clean_phase_block'):out[k]=max(x[k] for x in g)
        result.append(out)
    save('direct.csv',result)
def main():
    check()
    order=[(i,t) for i,v in enumerate(list_grid) for t in range(0,v[-1],16)]
    def work(item):
        L,p,plan,m,f,n=list_grid[item[0]]
        return (100 if plan=='D1' else 30 if plan=='X25' else 2)*(35/p)**5*(m/4)*(.6 if f else 1)
    results=[]
    with Pool(int(os.getenv('R36_WORKERS','8'))) as pool:
        for j,y in enumerate(pool.imap_unordered(block,sorted(order,key=work,reverse=True)),1):
            results.extend(y)
            if not j%128:print('stress blocks',j,len(order),flush=True)
    results.sort(key=lambda x:(x['job'],x['rep']))
    save('raw_samples.csv',results)
    summarize(results)
    print('stress',len(list_grid),len(results),flush=True)
if __name__=='__main__':main()
