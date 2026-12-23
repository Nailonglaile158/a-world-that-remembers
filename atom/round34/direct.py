"""Raw per-window trajectories. No lifetime lookup, no window skipping."""
import sys
sys.dont_write_bytecode=True
from engine import *
from random import Random
from math import log1p,sqrt,log
from statistics import mean,stdev,median
from multiprocessing import Pool
from functools import lru_cache
import csv,os
PLANS=('D1','D2','D3','R50','R25','A3','X1','X25')
def params():
    for L in (12,8,16):
        for f in (1,0):
            for u in (0,1,2):
                for mode in (PLANS if L==12 else ('D1','R25')):
                    grid=(.07,.055,.045,.035) if u==2 else (.024,.018,.014,.010)
                    for p in (grid if L==12 else grid[2:3]):
                        yield 'phase',L,f,u,mode,p,600
    for L in (10,12):
        for f in (1,0):
            for u in range(3):
                for mode in ('D1','D3','R25','X25'):
                    for p in ((.055,.035,.022) if L==10 else (.035,)):
                        yield 'mixed',L,f,u,mode,p,128

def trial(task):
    ix,(kind,L,f,u,mode,p,N)=task
    G=graph(L,f)
    ids=G.order34
    B=18 if u==2 else 8
    w=6 if f else 3
    data=kind=='mixed'
    d=log1p(-p)
    seed=3407100+ix*10000
    rows=[]
    for rep in range(N):
        rng=Random(seed+rep)
        flip=rng.random
        z=State(G,u)
        ph,lv,dec=z.ph,z.lv,z.decode
        words=z.words
        t=0
        while True:
            t+=1
            # Independent geometric bit spacings inside a single noise window.
            j=int(log1p(-flip())/d)
            changed=False
            while j<B*G.n:
                a=j//B
                i=ids[a]
                x=ph[i]
                end=(a+1)*B
                while j<end:
                    ph[i]^=1<<(j%B)
                    j+=1+int(log1p(-flip())/d)
                b=dec[ph[i]]
                if b!=lv[i]:
                    changed=True
                    if lv[i]!=3:
                        z.count[5]+=1
                        if x!=z.code[lv[i]]:z.count[4]+=1
                    lv[i]=b
            if changed:z.update()
            if data:
                j=int(log1p(-flip())/d)
                while j<w*G.n:
                    i=ids[j//w]
                    words[i]=words.get(i,0)^(1<<(j%w))
                    j+=1+int(log1p(-flip())/d)
            z.run(calls(ids,t,mode,rng),data)
            cause=z.lock()
            if cause or z.mem or (data and t>=96):break
        rows.append((rep,t,cause or '-',int(z.mem),int(z.warn),*z.count))
    return ix,rows

def wilson(x,n):
    z=1.96
    a=x/n
    b=1+z*z/n
    c=(a+z*z/(2*n))/b
    h=z*sqrt(a*(1-a)/n+z*z/(4*n*n))/b
    return [a,max(0,c-h),min(1,c+h)]

def summary(rows):
    n=len(rows)
    times=[r[1] for r in rows]
    ft=[r[1] for r in rows if r[2]!='-']
    mt=[r[1] for r in rows if r[3]]
    joint=sum(r[3] for r in rows if r[2]!='-')
    inv=sum(r[2]=='invalid' for r in rows)
    se=stdev(times)/sqrt(n)
    m=mean(times)
    a=dict(mean=m,lo=m-1.96*se,hi=m+1.96*se,median=median(times),invalid=inv,
           cycle=len(ft)-inv,freeze_mean=mean(ft) if ft else '',mem_mean=mean(mt) if mt else '')
    for k,x in zip(('onlyF','onlyM','both','warn','censor','F','M'),
                   (len(ft)-joint,len(mt)-joint,joint,sum(r[4] for r in rows),
                    n-len(ft)-len(mt)+joint,len(ft),len(mt))):
        a[k]=x
        for lab,v in zip(('rate','lo','hi'),wilson(x,n)):a[k+'_'+lab]=v
    for j,k in enumerate(('R','rw','C','cw','residual_exit','exit'),5):
        a[k]=sum(r[j] for r in rows)
    return a

def main():
    check()
    jobs=list(enumerate(params()))
    # Expensive queues first, original indices determine seeds and output order.
    def cost(job):
        kind,L,f,u,m,p,n=job[1]
        return (100 if kind=='mixed' else 20)*(2 if u==1 else 1)*(.04/p if u==2 else .012/p)**(5 if u==2 else 3)
    out={}
    with Pool(int(os.getenv('R34_WORKERS','8'))) as pool:
        for i,rows in pool.imap_unordered(trial,sorted(jobs,key=cost,reverse=True)):
            out[i]=rows
            if len(out)%16==0:print('direct',len(out),len(jobs),flush=True)
    with (ROOT/'samples.csv').open('w') as fp,(ROOT/'direct.csv').open('w') as fq:
        samples=csv.writer(fp,lineterminator='\n')
        samples.writerow('job rep t lock memory alarm R rw C cw residual_exit exit'.split())
        for i,(kind,L,f,u,m,p,N) in jobs:
            rows=out[i]
            samples.writerows((i,*r) for r in rows)
            row=dict(job=i,kind=kind,L=L,wire=f,model=ALG[u],plan=m,p=p,n=N,**summary(rows))
            if not i:
                wr=csv.DictWriter(fq,row.keys(),lineterminator='\n')
                wr.writeheader()
            wr.writerow(row)
if __name__=='__main__':main()
