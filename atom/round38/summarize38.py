"""Frozen R38 analysis and consistency checks. Does not generate new trials."""
from freeze38 import ROOT,check,sha256
from random import Random
from math import sqrt,log,fsum
from statistics import mean,stdev
from collections import Counter,defaultdict
from itertools import product
import json,csv
P=(15000,25000,30000,35000)
PLANS=('D1','X25')
IDS=(110,113,139,140)+tuple(range(189,197))
STATUS=('correct','wrong_bits','wrong_transaction','lock_path','phase_delay','schedule_only')
def load(name):return json.loads((ROOT/name).read_text())
def table(name):
    with (ROOT/name).open() as f:return list(csv.DictReader(f))
def decode(x):
    return {k:(v if k in ('family','plan','status','bits','truth') else json.loads(v)) for k,v in x.items()}
def ci(k,n):
    p=k/n;z=1.959963984540054
    c=(p+z*z/(2*n))/(1+z*z/n)
    d=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [max(0,c-d),min(1,c+d)]
def quantile(xs,p):
    x=p*(len(xs)-1)
    i=int(x)
    return xs[i]+(x-i)*(xs[i+1]-xs[i])
def stats(rs):
    n=len(rs)
    assert n
    c={s:sum(x['status']==s for x in rs) for s in STATUS}
    assert sum(c.values())==n
    for key in ('strict','output','joint','joint_strict','remote','F','skew','first_bad','blocked'):
        c[key]=sum(bool(x[key]) for x in rs)
    c['reached']=c['output']+c['wrong_bits']+c['wrong_transaction']
    c['bit_correct']=c['output']+c['wrong_transaction']
    c['F_output']=c['output']-c['strict']
    c['F_first']=sum(bool(x['F']) and (not x['first_bad'] or x['F'][0]<=x['first_bad'][0]) for x in rs)
    c['F_terminal']=sum(bool(x['F']) and x['F'][0]==(55 if x['family']=='NN' else 24) for x in rs)
    c['F_cycle']=sum(bool(x['F']) and x['F'][1]=='cycle' for x in rs)
    c['unreached']=n-c['reached']
    keys=['strict','output','bit_correct','reached','F','remote']
    if rs[0]['family']=='NN':
        c['mid_reached']=sum(bool(x['mid']) for x in rs)
        c['mid_bit']=sum(bool(x['mid']) and x['mid'][1]==x['mid'][2] for x in rs)
        c['mid']=sum(bool(x['mid']) and x['mid'][3]==x['mid'][4] for x in rs)
        keys+=['joint','joint_strict','mid']
    else:
        del c['joint'],c['joint_strict']
    return dict(N=n,**c,rates={k:dict(p=c[k]/n,ci95=ci(c[k],n)) for k in keys})
def check_sample(x,pair=False):
    n,plan,ppm,rep=x['n'],x['plan'],x['ppm'],x['rep']
    assert n in ((195,196) if pair else IDS)
    assert x['seed']==(680000000 if pair else 380000000)+100000*(195 if pair else n)+10000*PLANS.index(plan)+1000*P.index(ppm)+rep
    assert 0<=rep<(64 if pair else 128) and x['wire'] in (0,1)
    assert x['success']<=x['C']==dict(AB=686*24,FO=594*24,NN=1998*55)[x['family']]
    if plan=='D1':assert x['C']==x['R']
    reached='?' not in x['bits']
    assert x['output']==(reached and all(port[1]==port[2] for port in x['ports']))
    assert x['strict']==(x['output'] and not x['F'])
    assert x['output']==(x['status']=='correct')
    assert (x['status']=='wrong_bits')==(reached and x['bits']!=x['truth'])
    assert (x['status']=='wrong_transaction')==(reached and not x['output'] and x['bits']==x['truth'])
    assert (x['status']=='lock_path')==bool(x['blocked'])
    if x['remote']:
        t,d=x['isolated']
        assert x['output'] and t==x['F'][0] and d>(55 if n>=189 else 24)-t+1
    if x['family']=='NN':
        m=x['mid']
        assert x['joint']==bool(x['output'] and m and m[3]==m[4])
        assert x['joint_strict']==bool(x['joint'] and not x['F'])
    if not x['phase_change']:assert x['C']==x['success']
    assert x['status']!='schedule_only'
def bootstrap(index,plan):
    groups=[]
    for n in range(189,197):
        diffs=[]
        for rep in range(128):
            a,b=(index[n,plan,25000,rep,f] for f in (0,1))
            diffs.append(int(a['strict'])-int(b['strict']))
        groups.append(diffs)
    seed=3819700+PLANS.index(plan)
    rng=Random(seed)
    samples=sorted(sum(sum(rng.choices(group,k=128)) for group in groups)/1024 for _ in range(20000))
    ci975=[quantile(samples,q) for q in (.0125,.9875)]
    return dict(plan=plan,seed=seed,B=20000,mean=mean(map(mean,groups)),
                ci975=ci975,lower_positive=ci975[0]>0,
                branch_mean=list(map(mean,groups)),counts=[dict(Counter(g)) for g in groups],
                sample_digest=sha256(json.dumps(samples,separators=(',',':')).encode()).hexdigest())

def compare_pair(index,plan,p,f):
    rows=[tuple(index[n,plan,p,rep,f] for n in (195,196)) for rep in range(64)]
    for a,b in rows:
        assert a['seed']==b['seed'] and a['F']==b['F'] and a['port_k']==b['port_k']
    out=dict(plan=plan,ppm=p,wire=f,N=64)
    for field in ('late_zone','first_bad'):
        pairs=[(a[field][0] if a[field] else 56,b[field][0] if b[field] else 56) for a,b in rows]
        out[field]=dict(earlier111=sum(a>b for a,b in pairs),earlier110=sum(a<b for a,b in pairs),
                        same_observed=sum(a==b<56 for a,b in pairs),both_censored=pairs.count((56,56)))
    for field in ('strict','output','joint'):
        out[field]=dict(Counter(str(int(a[field]))+str(int(b[field])) for a,b in rows))
    return out
def analyze():
    r=[decode(x) for x in table('direct.csv')]
    pairs=[decode(x) for x in table('pair_110_111.csv')]
    indices=[]
    for xs,size,pair in ((r,24576,False),(pairs,2048,True)):
        index={}
        for x in xs:
            check_sample(x,pair)
            key=tuple(x[k] for k in ('n','plan','ppm','rep','wire'))
            index[key]=x
        assert len(index)==len(xs)==size
        indices.append(index)
    index,paired=indices
    assert len({v['seed'] for v in r})==12288
    assert len({v['seed'] for v in pairs})==512
    for x in map(decode,table('calibration_naive.csv')):
        assert x==index[x['n'],x['plan'],x['ppm'],x['rep'],0]
    sub=defaultdict(list);groups=defaultdict(list)
    for v in r:
        sub[v['n'],v['plan'],v['ppm'],v['wire']].append(v)
        groups[v['family'],v['plan'],v['ppm'],v['wire']].append(v)
    output={}
    output['branches']=[dict(n=n,plan=s,ppm=p,wire=f,**stats(xs)) for (n,s,p,f),xs in sorted(sub.items())]
    output['groups']=[dict(family=n,plan=s,ppm=p,wire=f,**stats(xs)) for (n,s,p,f),xs in sorted(groups.items())]
    output['primary']=[bootstrap(index,plan) for plan in PLANS]
    output['advantage']=all(v['lower_positive'] for v in output['primary'])
    output['pairs']=[compare_pair(paired,plan,p,f) for plan,p,f in product(PLANS,P,(0,1))]
    output['counts']=[dict(N=len(xs),C=sum(v['C'] for v in xs),R=sum(v['R'] for v in xs),
                          committed=sum(v['success'] for v in xs)) for xs in (r,pairs)]
    print('primary',output['primary'],flush=True)
    return output
def independent_is():
    # Recompute Q with direct face sets and enumerate lit counts from R28.
    from engine38 import calibration
    refs=calibration()[1]
    present={(x,y,z) for x in range(-55,56) for y in range(-3,6) for z in (0,1)}
    def face(x,y):return {(x,y,0),(x,y,1),(x+1,y,1),(x,y+1,0)}
    sizes={}
    for x,y,z in product(range(-56,57),range(-4,7),range(2)):
        b=6*len((face(x,y)|face(x-z,y-1+z))&present)
        if b:sizes[x,y,z]=b
    assert len(sizes)==2360
    from math import comb,isclose
    def tail(b,h,p):return fsum(comb(b,j)*p**j*(1-p)**(b-j) for j in range(h,b+1))
    probs={}
    for n in (190,196):
        strata=Counter((b,6 if edge in s else 7) for s in refs[n][:55] for edge,b in sizes.items())
        strata[18,6]+=55*1998
        for ppm in (25000,2000,1000,500):
            probs[n,ppm]=fsum(nsite*tail(b,h,ppm/1e6) for (b,h),nsite in strata.items())
    rows=table('low_is.csv')+table('calibration_is.csv')
    assert len(rows)==len({r['seed'] for r in rows})==50176
    sums=defaultdict(list)
    for row in rows:
        n,p=int(row['n']),int(row['ppm'])
        q=probs[n,p]
        assert isclose(q,float(row['Q']),rel_tol=1e-12)
        j=int(row['Jp'])+int(row['Jd'])
        assert int(row['J'])==j>0 and int(row['m'])>=int(row['h'])
        assert (row['strict_fail']=='true')==(row['F']=='true' or row['output_fail']=='true')
        for label in ('strict','output'):
            v=q/j if row[label+'_fail']=='true' else 0.
            assert isclose(v,float(row[label]),rel_tol=1e-12)
            sums[n,row['plan'],p,label].append(v)
    low=load('low_summary.json')
    for c in low:
        for b in c['stats']:
            ys=sums[c['n'],c['plan'],b['ppm'],c['label']]
            assert len(ys)==4096 and sum(x>0 for x in ys)==b['nz']
            assert isclose(mean(ys),b['mean']) and isclose(stdev(ys)/64,b['se'])
    cal=load('calibration.json')
    assert cal['passed']
    for name,h in cal['hashes'].items():assert sha256((ROOT/name).read_bytes()).hexdigest()==h
    for c in cal['comparison']:
        ys=sums[c['n'],c['plan'],25000,c['label']]
        assert len(ys)==256 and isclose(mean(ys),c['weighted']['mean'])
        assert abs(c['z'])<=4
    return low
if __name__=='__main__':
    check()
    summary=analyze()
    summary['low']=independent_is()
    summary['calibration']=load('calibration.json')
    summary['blind']=load('verification.json')
    summary['delivery']=load('delivery.json')
    summary['audit']={k:sum(x[k] for x in load('audit.json')) for k in
                      ('sweeps','mixed','transactions','raw_checks','leading_g1','errors')}
    (ROOT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
