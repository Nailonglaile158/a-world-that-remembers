"""High-precision independent renewal recursion and paired bootstrap cross-check."""
from guard40 import check,ROOT
from decimal import Decimal as D,getcontext
from random import Random
from math import fsum,log,log2
import json,sys
getcontext().prec=55
def read(n):return json.loads((ROOT/n).read_bytes())
def matrix(p):
    rows=[]
    for w in range(6):
        dist=[D(1)]
        for bit in range(18):
            pr=(1-p if bit<w else p)
            y=[D(0)]*(len(dist)+1)
            for j,m in enumerate(dist):
                y[j]+=m*(1-pr);y[j+1]+=m*pr
            dist=y
        rows.append(dist)
    return rows
def bounds(ppm):
    P=matrix(D(ppm)/1000000)
    v=[D(1)]+[D(0)]*5
    S=[D(1)];upper=S[:];skips=D(0)
    for j in range(192):
        y=[sum(v[i]*col[i] for i in range(6)) for col in zip(*P)]
        v=y[:6];skips+=sum(y[7:])
        S.append(sum(v));upper.append(sum(v)+skips)
    return [S,upper]

def mean_rate(plan,S):
    if plan=='DOUBLE':
        survival=D(1);tot=D(0);t=0
        while t<192:
            m=min(t+1,192-t)
            tot+=sum((survival*a)**200 for a in S[:m])
            survival*=S[m];t+=m
        return float(tot),float(1-survival**200)
    def tail(i):
        if plan.startswith('D'):return D(int(i<=int(plan[1:])))
        if plan=='R25':return D('0.75')**(i-1)
        return D(i)**(-D(plan[1:]))
    # Renewal epochs surviving through their reset; sum over the most recent reset.
    T=[0]+[tail(i) for i in range(1,194)]
    end=[0]+[S[i]*(T[i]-T[i+1]) for i in range(1,193)]
    live=[D(1)]+[S[i]*T[i+1] for i in range(1,193)]
    R=[D(1)];tot=D(0)
    for t in range(193):
        if t:R.append(sum(R[t-i]*end[i] for i in range(1,t+1)))
        u=sum(R[i]*live[t-i] for i in range(t+1))
        if t!=192:tot+=u**200
    return float(tot),float(1-u**200)
def verify():
    results=read('finite.json');ref=read('summary.json')
    matrices={p:bounds(p) for p in (24000,32000,40000)}
    errors=[];rates=[]
    for r in results:
        for k,S in zip(('out','hit6'),matrices[r['ppm']]):
            m,v=mean_rate(r['model'],S)
            errors.append(abs(r[k]['mean']-m));rates.append(abs(r[k]['rate']-v))
    assert max(errors)<1e-7 and max(rates)<1e-8
    x,y=read('tracks.json')
    assert len(x)==7680 and len(y)==11520
    clean=read('audit.json')['clean']
    assert len(clean)==55 and all(u['L_full']==u['final'] and u['K_pre']==u['Ksuccess'] for u in clean)
    for r in x+y:
        f=[r.get(j,0) for j in ('F','wrong_refresh','any_bad')]
        assert r['L_full']==min([j for j in f if j]+[r['final']])
        if r['D']:assert 0<r['any_bad']<=r['D']
    mat={}
    for line in y:
        if line['scenario']=='pair' and line['ppm']==26000:
            mat.setdefault(line['model'],{})[line['seed']]=line
    seeds=sorted(mat['T11+NAR'])
    assert len(seeds)==256
    fields=sorted(ref['bootstrap'])
    values=[]
    for seed in seeds:
        values.append([mat['T11+NAR'][seed][k]-mat[g][seed][k] for g,k in (x.split('/') for x in fields)])
    rng=Random(40260031);totals=[]
    for _ in range(20000):
        rows=[]
        while len(rows)<256:
            i=rng.getrandbits(9)
            if i<256:rows.append(values[i])
        totals.append(tuple(map(sum,zip(*rows))))
    for k,v,w in zip(fields,zip(*totals),zip(*values)):
        s=sorted(v);r=ref['bootstrap'][k]
        assert r['CI']==[s[249]/256,s[-251]/256] and r['delta']==sum(w)/256
    return dict(python=sys.version.split()[0],mean_max_error=max(errors),rate_max_error=max(rates),
                decimal_precision=getcontext().prec,comparisons=len(errors),paired_intervals=len(fields),
                tracks=len(x+y),clean=len(clean))
if __name__=='__main__':
    check()
    d=verify()
    print(d)
    (ROOT/'crosscheck.json').write_text(json.dumps(d,sort_keys=True)+'\n')
