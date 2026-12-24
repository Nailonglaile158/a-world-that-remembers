"""Weighted union sampler. No fitted failure model. Calibration gates the low batch."""
from freeze38 import check,ROOT,sha256
import engine38 as e
from direct38 import write
from random import Random
from math import comb,log1p,log,sqrt,fsum
from statistics import mean,stdev
from itertools import product
from functools import lru_cache
from collections import defaultdict
from multiprocessing import get_context
import csv,os,json,sys,time

GRID=(25000,2000,1000,500)
NS=(190,196)
PH=bytes(bin(i).count('1') for i in range(1<<18))
HIT=bytes(int(i>=7) for i in range(256))
def tail(b,h,p):
    return [comb(b,j)*p**j*(1-p)**(b-j) for j in range(h,b+1)]
@lru_cache(None)
def layout(n):
    G=e.patch('NN',0)
    masks=[]
    groups=defaultdict(list)
    # Every location whose W intersects the finite patch, including outside.
    for t,s in enumerate(e.reference('NN',n,0)[0][:-1],1):
        v=bytearray(G.grid.n)
        for j in s:v[j]=1
        masks.append(v)
        for i in G.voters:
            b=sum(j in G.inside for j in G.rings[i])*6
            h=7-v[i]
            if b>=h:groups[b,h].append((t,i))
    return G,masks,groups
@lru_cache(None)
def proposal(n,ppm):
    G,masks,groups=layout(n)
    p=ppm/1000000
    tables=[]
    for (b,h),sites in [( (18,6),None)]+sorted(groups.items()):
        k=55*G.n if sites is None else len(sites)
        v=tail(b,h,p)
        tables.append((k*fsum(v),b,h,v,sites))
    return fsum(x[0] for x in tables),tables

def pick(r,weights):
    x=r.random()*fsum(weights)
    for j,w in enumerate(weights):
        x-=w
        if x<0:return j
    return len(weights)-1
def force(n,ppm,r):
    G=layout(n)[0]
    Q,tab=proposal(n,ppm)
    mass,b,h,probs,sites=tab[pick(r,[x[0] for x in tab])]
    m=h+pick(r,probs)
    if sites is None:
        t=r.randrange(1,56);i=r.choice(G.ids)
        selected=[i];width=18
    else:
        t,i=r.choice(sites);selected=[j for j in G.rings[i] if j in G.inside];width=6
    ed=dict.fromkeys(selected,0)
    for u in r.sample(range(b),m):ed[selected[u//width]]|=1<<(u%width)
    assert len(ed)*width==b
    return t,i,width,b,h,m,ed

def flips(r,ids,w,den):
    edits={}
    stop=len(ids)*w
    j=int(log1p(-r())/den)
    while j<stop:
        i=ids[j//w]
        edits[i]=edits.get(i,0)|(1<<(j%w))
        j+=1+int(log1p(-r())/den)
    return edits

def j_count(G,base,ph,dat):
    a=sum(PH[m]>=6 for m in ph.values())
    counts=base.copy()
    for i,m in dat.items():
        w=e.POP[m]
        for j in G.rings[i]:counts[j]+=w
    return a,counts.translate(HIT).count(1)

def slow_count(G,base,ph,dat):
    return (sum(bin(m).count('1')>=6 for m in ph.values()),
            sum(sum(bin(dat.get(j,0)).count('1') for j in G.rings[i])>=7-base[i] for i in G.voters))

def advance(z,t,plan,order,ph,dat,irregular):
    """Exact R36 after first phase deviation, incremental sweep otherwise."""
    G=z.G
    lv,k,w,raw=z.lv,z.k,z.words,z.ph
    changed=False
    for i,m in ph.items():
        raw[i]^=m
        v=e.core.DEC[raw[i]]
        if v!=lv[i]:changed=True
        lv[i]=v
    for i,m in dat.items():w[i]^=m
    locked=bool(changed and e.core.s.lock(G,lv))
    irregular|=changed
    sw=None if irregular else e.Sweep(z)
    ports={i for i,_ in G.ports}
    same=True
    ok=0
    for i in e.core.eng.calls(G.ids,t,plan,order):
        if i<0:
            i=~i
            if lv[i]<3:raw[i]=e.core.CODE[lv[i]]
            continue
        a=lv[i]
        if sw:
            trip=sw.evaluate(i)
            sw.advance(i,trip[2])
        else:
            if a==3:continue
            low=(a+2)%3
            for j in G.near[i]:
                if lv[j]==3 or lv[j]==low:break
            else:
                trip=G.local[i&1](i,w,lv,a)
                low=None
            if low is not None:continue
        good=trip==z.ref[k[i]].get(i,e.ZERO)
        same &= good
        w[i]=trip[0]
        k[i]+=1
        lv[i]=(a+1)%3
        raw[i]=e.core.CODE[lv[i]]
        if good and i in ports and k[i]==55:ok+=1
    return irregular,locked,same,ok==len(ports)

def order_offset(t):
    # t=10 would otherwise share the event selector's 300,000,000 offset.
    return 1000000000 if t==10 else 200000000+10000000*t

def disjoint():
    # All possible seed blocks, not just actually materialized action streams.
    starts=sorted(980000000+1000000*n+100000*i+10000*j+offset
                  for n,i,j,offset in product(NS,range(2),range(4),
                    [0,100000000,300000000]+[order_offset(t) for t in range(1,56)]))
    assert all(a+4096<=b for a,b in zip(starts,starts[1:]))
    return len(starts)

def sample(args,plain=False,all_actions=False):
    n,plan,ppm,rep=args
    seed=980000000+1000000*n+100000*e.PLANS.index(plan)+10000*GRID.index(ppm)+rep
    G,base,groups=layout(n)
    Q=proposal(n,ppm)[0]
    if plain:
        seed=380000000+100000*n+10000*e.PLANS.index(plan)+1000+rep
        injected=0
    else:
        injected,i,width,b,h,m,ed=force(n,ppm,Random(seed+300000000))
    pr=Random(seed).random;dr=Random(seed+100000000).random
    den=log1p(-ppm/1000000)
    Jp=Jd=0
    carried=irregular=locked=False
    reached=True
    z=None
    for t in range(1,56):
        ph=flips(pr,G.ids,18,den);dat=flips(dr,G.ids,6,den)
        if t==injected:
            channel=ph if width==18 else dat
            channel.update(ed)
            assert sum(PH[channel[j]] for j in ed)==m>=h
        a,d=j_count(G,base[t-1],ph,dat)
        Jp+=a;Jd+=d
        if rep==0 and ppm==25000:assert (a,d)==slow_count(G,base[t-1],ph,dat)
        if t==injected:assert (a if width==18 else d)>0
        if plain:continue
        # If the prefix ends clean and this window has no proposal event,
        # every C succeeds and publishes the clean next word, for ANY shuffle.
        # Represent this entire transition by its clean surface index.
        if not (carried or a or d or all_actions):
            z=None
            continue
        if z is None:z=e.surface('NN',n,t)
        order=Random(seed+order_offset(t))
        irregular,F,same,ports=advance(z,t,plan,order,ph,dat,irregular)
        locked|=F
        carried|=irregular or not same
        if t==55:reached=ports
    if plain:return seed,Jp,Jd
    J=Jp+Jd
    assert J>0
    return dict(n=n,plan=plan,ppm=ppm,rep=rep,seed=seed,t=injected,site=G.grid.pos(i),
                kind='phase' if width==18 else 'data',b=b,h=h,m=m,Q=Q,Jp=Jp,Jd=Jd,J=J,
                F=locked,strict_fail=locked or not reached,output_fail=not reached,
                strict=Q/J if locked or not reached else 0.,output=Q/J if not reached else 0.)

def describe(nums):
    n=len(nums);mu=mean(nums);se=stdev(nums)/sqrt(n)
    nz=sum(x>0 for x in nums)
    return dict(N=n,mean=mu,se=se,nz=nz,ess=fsum(nums)**2/fsum(x*x for x in nums) if nz else 0,
                rse=se/mu if mu else None,weak=nz<100 or not mu or se/mu>.15)

def geometry():
    # Construct all face perimeters independently, with a full one-cell halo.
    G=layout(190)[0]
    def face(x,y):return {(x,y,0),(x+1,y,1),(x,y+1,0),(x,y,1)}
    seen=set()
    for x,y,z in product(range(-56,57),range(-4,7),range(2)):
        ids={G.grid.id(s) for s in face(x,y)|face(x-z,y-1+z)}
        if not ids&G.inside:continue
        j=G.grid.id((x,y,z))
        assert set(G.rings[j])==ids
        seen.add(j)
    assert seen==set(G.voters)
    assert all(j in G.rings[i] for j in seen for i in G.rings[j] if i in G.inside)
    return dict(voters=len(seen),outside=len(seen-G.inside))
def naive(args):
    n,plan,ppm,rep=args
    return args,sample(args,plain=True)
def batch(pool,values):
    tasks=[(n,plan,p,r) for r in range(256 if values==GRID[:1] else 4096)
           for p in values for n in NS for plan in e.PLANS]
    now=time.perf_counter()
    rows=[]
    for k,row in enumerate(pool.imap_unordered(sample,tasks,chunksize=2),1):
        rows.append(row)
        if k%1024==0:print('weighted',k,len(tasks),round(time.perf_counter()-now,2),flush=True)
    return sorted(rows,key=lambda r:tuple(r[k] for k in ('n','plan','ppm','rep')))
def calibrate(pool):
    info=geometry()
    info["disjoint_seed_blocks"]=disjoint()
    assert info['outside']>0
    with (ROOT/'calibration_naive.csv').open() as fp:
        baseline=list(csv.DictReader(fp))
    assert len(baseline)==512
    tags={(int(r['n']),r['plan'],25000,int(r['rep'])):r for r in baseline}
    assert len(tags)==512
    hits=[]
    for key,(seed,a,d) in pool.map(naive,tags):
        ref=tags[key]
        assert int(ref['seed'])==seed
        assert a+d or ref['strict']=='true'
        hits.append(dict(seed=seed,Jp=a,Jd=d,strict=ref['strict'],output=ref['output']))
    write('calibration_hits.csv',hits)
    print('plain coverage',info,flush=True)
    rows=batch(pool,GRID[:1])
    write('calibration_is.csv',rows)
    comps=[]
    for n,plan in product(NS,e.PLANS):
        for rep in (0,1):
            task=n,plan,25000,rep
            assert sample(task)==sample(task,all_actions=True)
        for label in ('strict','output'):
            p=describe([int(v[label]=='false') for k,v in tags.items() if k[:2]==(n,plan)])
            q=describe([v[label] for v in rows if (v['n'],v['plan'])==(n,plan)])
            delta=q['mean']-p['mean']
            se=sqrt(p['se']**2+q['se']**2)
            comps.append(dict(n=n,plan=plan,label=label,plain=p,weighted=q,z=delta/se,
                              delta=delta,interval=[delta-1.96*se,delta+1.96*se]))
    passed=all(abs(r['z'])<=4 for r in comps)
    report=dict(geometry=info,plain_misses=0,plain_checks=len(hits),full_actions=8,
                passed=passed,comparison=comps,hashes=gate_hashes())
    (ROOT/'calibration.json').write_text(json.dumps(report,indent=2)+'\n')
    print('calibration',passed,[round(r['z'],3) for r in comps],flush=True)
    assert passed

def gate_hashes():
    return {n:sha256((ROOT/n).read_bytes()).hexdigest() for n in
            ('FREEZE.sha256','importance38.py','engine38.py','calibration_naive.csv',
             'calibration_hits.csv','calibration_is.csv')}

def low(pool):
    gate=json.loads((ROOT/'calibration.json').read_text())
    assert gate['passed'] and gate['hashes']==gate_hashes()
    rows=batch(pool,GRID[1:])
    write('low_is.csv',rows)
    out=[]
    for n,plan,label in product(NS,e.PLANS,('strict','output')):
        stats=[]
        for p in GRID[1:]:
            a=describe([v[label] for v in rows if (v['n'],v['plan'],v['ppm'])==(n,plan,p)])
            assert a['N']==4096
            a.update(ppm=p,ratio=a['mean']/(p/1000000)**6)
            stats.append(a)
        bounds=slope=None
        if all(v['mean'] for v in stats):
            slope=log(stats[0]['mean']/stats[2]['mean'])/log(4)
            err=1.96*sqrt(stats[0]['rse']**2+stats[2]['rse']**2)/log(4)
            bounds=[slope-err,slope+err]
        out.append(dict(n=n,plan=plan,label=label,stats=stats,slope=slope,ci95=bounds))
    (ROOT/'low_summary.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':
    check()
    with get_context('spawn').Pool(int(os.getenv('R38_WORKERS','4'))) as pool:
        if sys.argv[1]=='calibrate':calibrate(pool)
        elif sys.argv[1]=='low':low(pool)
        else:raise SystemExit('calibrate | low')
