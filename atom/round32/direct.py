"""R32 direct first passage. One physical noise draw and one order per window."""
from field import *
import statistics as st
from math import sqrt,log
import csv
from collections import Counter

CURVES=[
    ('keep8',3,0,8,(.02,.01,.005,.0025,.00125),512,10000),
    ('v9heal8',2,1,8,(.025,.016,.01,.006,.004),512,18000),
    ('heal5',3,1,5,(.025,.016,.01,.006,.004),512,18000),
    ('heal8',3,1,8,(.026,.019,.014,.01,.0075),384,24000)]
OB=tuple(map(bit,ORD))
LB=tuple(map(bit,LEFT))
RB=tuple(map(bit,RIGHT))

def hit(w,cur,prev,bright,full):
    if (probe(w,cur)[0]^ref(w,bright)[0])&KM or (probe(w,cur)[1]^ref(w,bright)[1])&KM:
        return True
    if full:
        a,b=probe(w,prev)
        x,y,_=ref(w,not bright)
        return bool(((a^x)|(b^y))&KM)
    return False

def move(w,full,heal,cur,prev,bright,keys):
    # Only evaluate up to the first bad logical drive or residual.
    # Keys give the random order; coordinates with no local change commute
    # until the next change to a selected sample. Lazy keys outside V are iid.
    pre=prev if full else swap(cur)
    A,B,g=evaluate(w,pre,0 if full else OM)
    if (g | ((A|B) if heal else 0)) & LM:
        return None,'left'
    if not heal:
        a,b=probe(w,cur)
        if gradient(a)&OM or gradient(b)&RM:
            return None,'drive'
        return (swap(cur),cur if full else EMPTY),''
    refa,refb,_=ref(w,bright)
    cut=-1.
    while True:
        a,b,c=cur
        A=vote(a,b^c if w==3 else -1)
        g=gradient(A)
        fix=0
        if g and not full:
            fix=g&RM
            for t in indices(g&OM):
                if keys[t]<=cut:
                    fix|=t
        B=vote(b^fix,a^c^fix if w==3 else -1)
        wrong=((A^refa)|(B^refb)|g)&OM
        old=to_word(w,A,B)
        change=damage(cur,old)&OM
        if not wrong and not change:
            # Every remaining publication reads these same raw values.
            new=to_word(w,B^g,A)
            final=tuple(x&OM for x in new)
            hist=tuple(x&OM for x in old) if full else EMPTY
            if damage(final,ref(w,not bright)) or (full and damage(hist,ref(w,bright))):
                return None,'residue'
            # R sees the already published next slice; no later readers of R.
            ar,br,gr=evaluate(w,final,0)
            if (ar|br|gr)&RM:
                return None,'right'
            return (final,hist),''
        first=2.
        item=0
        for t in indices(change|wrong):
            priority=keys[t]
            if cut<priority<first:
                first=priority
                item=t
        if not item:
            # Only earlier readers are different if queried retrospectively.
            # Every committed physical word has been checked at its own turn.
            # Re-evaluate the surviving prefix explicitly in the caller.
            return None,'literal'
        if item&wrong:
            return None,'drive'
        cur=blend(cur,old,item)
        cut=first

class Priorities(dict):
    def __init__(self,rng,address):
        self.draw=rng.random
        super().__init__((i,self.draw()) for i in address)
    def __missing__(self,i):
        self[i]=x=self.draw()
        return x
    def order(self):
        return tuple([GRID.pos(i.bit_length()-1) for i in sorted(g,key=self.__getitem__)]
                     for g in (LB,OB,RB))

def run_cell(task):
    vi,full,curve,ip=task[:4]
    V=(K,VPLUS)[vi]
    label,w,heal,b,ps,n,limit=CURVES[curve]
    p=ps[ip]
    seed=3207000+vi*1000+full*100+curve*10+ip
    if len(task)>4:
        p=(.005,.003)[ip]
        n,limit=10,600000
        seed=3300000+vi*10000+full*1000+ip*100+task[4]
    rng=Random(seed)
    order_rng=Random(seed+100000)
    draw=rng.random
    loc=tuple(map(bit,V))
    addrs=LB+RB+loc
    table=DECODE[b]
    code=CODE[b]
    samples=[]
    count=Counter()
    tested=0
    # Direct per-bit iid flips. No window is skipped, including quiet ones.
    for sample in range(n):
        bright=True
        cur=ref(w,True)
        prev=ref(w,False) if full else EMPTY
        phase=[code[2]]*len(loc)
        phase_idx=2
        strict=0
        cause='censor'
        tie=0
        for t in range(1,limit+1):
            keys=Priorities(order_rng,addrs)
            a,d,c=cur
            x,y,z=prev
            stalled=False
            for j,m in enumerate(loc):
                if draw()<p: a^=m
                if draw()<p: d^=m
                if w==3 and draw()<p: c^=m
                if full:
                    if draw()<p: x^=m
                    if draw()<p: y^=m
                    if w==3 and draw()<p: z^=m
                ph=phase[j]
                for h in range(b):
                    if draw()<p:
                        ph^=1<<h
                phase[j]=ph
                if table[ph]!=phase_idx:
                    stalled=True
            cur=(a,d,c)
            prev=(x,y,z)
            probe_bad=hit(w,cur,prev,bright,full)
            if stalled:
                tie=int(probe_bad)
                cause='phase'
                break
            if probe_bad:
                cause='probe'
                break
            result,reason=move(w,full,heal,cur,prev,bright,keys)
            if reason=='literal':
                f,h,err=audit_pass(w,full,cur,prev,bright,keys.order())
                if err or f!=ref(w,not bright) or (full and h!=ref(w,bright)):
                    result,reason=None,'drive'
                else:
                    result,reason=(f,h),''
            if not result:
                cause=reason
                break
            cur,prev=result
            if not heal and not strict and cur!=ref(w,not bright):
                strict=t
            phase_idx=(phase_idx+1)%3
            phase=[code[phase_idx]]*len(loc)
            bright=not bright
        tested+=t
        count[cause]+=1
        count['tie']+=tie
        samples.append((t,cause,tie,strict or t))
    row=dict(V=len(V),wire='full' if full else 'zero',curve=label,p=p,seed=seed,N=n,cap=limit,
             windows=tested,mean=st.mean(r[0] for r in samples),median=st.median(r[0] for r in samples),
             sd=st.stdev(r[0] for r in samples),strict=st.mean(r[3] for r in samples),
             censored=count['censor'],phase=count['phase'],tie=count['tie'],
             memory=n-count['phase']-count['censor'],probe=count['probe'],left=count['left'],
             drive=count['drive'],right=count['right'],residue=count['residue'])
    for name in ('memory','phase','tie','censored'):
        row[name+'_rate']=row[name]/n
    return row,samples

def fit(rows,field):
    x=[log(r['p']) for r in rows]
    mu=st.mean(x)
    weights=[(u-mu)/sum((v-mu)**2 for v in x) for u in x]
    return sum(k*log(r[field]) for k,r in zip(weights,rows))

def run(pool):
    import itertools
    tasks=list(itertools.product(range(2),range(2),range(4),range(5)))
    results={}
    for row,samples in pool.imap_unordered(run_cell,sorted(tasks,key=lambda t:(-t[2],-t[3]))):
        results[row['seed']]=(row,samples)
        if len(results)%8==0:
            print('MC cells',len(results),flush=True)
    rows=[]
    with (ROOT/'samples.csv').open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['seed','sample','window','cause','tie','strict_end'])
        for seed,(row,ss) in sorted(results.items()):
            rows.append(row)
            out.writerows((seed,i,*r) for i,r in enumerate(ss))
    fits=[]
    for k in range(0,len(rows),5):
        block=rows[k:k+5]
        x=[log(r['p']) for r in block]
        mu=st.mean(x)
        den=sum((u-mu)**2 for u in x)
        se=sqrt(sum(((v-mu)*r['sd']/r['mean'])**2/r['N'] for v,r in zip(x,block)))/den
        agg={a:sum(r[a] for r in block) for a in ('N','memory','phase','tie','censored','windows')}
        fits.append(dict(V=block[0]['V'],wire=block[0]['wire'],curve=block[0]['curve'],
                         slope=fit(block,'mean'),median=fit(block,'median'),
                         strict=fit(block,'strict'),se=se,**agg))
    dump('fits.json',fits)
    with (ROOT/'direct.csv').open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)

if __name__=='__main__':
    import multiprocessing
    with multiprocessing.Pool(7) as pool:
        run(pool)
