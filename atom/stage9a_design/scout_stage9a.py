"""R39 exploratory study. Python 3.9+ stdlib. Only writes adjacent scout_results.json."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import math,json,os,hashlib,time
from collections import Counter,defaultdict
from itertools import combinations,product
from functools import lru_cache
from random import Random
from statistics import mean,stdev
from multiprocessing import get_context
ROOT=Path(__file__).resolve().parent
ATOM=ROOT.parent
sys.path.insert(0,str(ATOM/'round36'))
import core36 as c
raw=c.r.raw
M=200
ABS=('D1','D3','R25','P2.5','P4.5','P6','P6.5','P7','P8','DOUBLE')
AP=(24000,32000,40000)
CP=(18000,26000,36000)
MODELS=('base','H1','H2s','NAR','both')
TICKETS=('T11','T11+H1','T11+NAR','T11+both')
NABS,NC=96,64
HA,HC=192,96
POPC=bytes(bin(i).count('1') for i in range(2048))
MASK=2047
def fresh(age=4):
    g=c.eng.graph(10,0)
    return c.Board(10,0,4,[age]*g.grid.n)
def real(z,i):
    return (c.r.clean(4,z.k[i]) if i in z.G.box else 0)
def expected(z,i):
    if i not in z.G.box:return (0,0,0)
    return c.r.clean(4,z.k[i]+1),0,c.r.clean(4,z.k[i])
def repair(z,i):
    if z.lv[i]<3:
        new=c.CODE[z.lv[i]]
        diff=z.ph[i]!=new
        z.ph[i]=new
        return int(diff)
    return 0
def grant(z,i,trip):
    z.words[i]=trip[0];z.k[i]+=1
    z.lv[i]=(z.lv[i]+1)%3
    z.ph[i]=c.CODE[z.lv[i]]
def gap(name,rng,index):
    if name=='D1':return 1
    if name=='D3':return 3
    if name=='DOUBLE':return 1<<index
    if name=='R25':return 1+int(math.log1p(-rng.random())/math.log(.75))
    return int((1-rng.random())**(-1/float(name[1:])))
def offered(G,z,i):
    a=z.lv[i]
    if a==3:return False
    lag=(a+2)%3
    for j in G.near[i]:
        if z.lv[j] in (3,lag):return False
    return True
def absence(task):
    plan,ppm,rep=task
    z=fresh();G=z.G
    seed=390000000+1000*(AP+(0,)).index(ppm)+rep
    pr=Random(seed).random;dr=Random(seed+10000).random
    rr=Random(seed+20000+100000*ABS.index(plan));order=Random(seed+30000)
    p=ppm/1e6
    agenda=defaultdict(list)
    for i in z.ids:agenda[gap(plan,rr,0)].append(i)
    F=D=O=B=any_bad=success=attempts=0
    reason=None
    for t in range(1,HA+1):
        if p and z.noise(p,pr,dr):
            O=O or t
            reason=c.s.lock(G,z.lv)
            if reason:F=t
        batch=agenda.pop(t,[])
        if batch:
            order.shuffle(batch)
            for i in batch:
                repair(z,i)
                due=t+gap(plan,rr,B+1)
                if due<=HA:agenda[due].append(i)
            order.shuffle(batch)
            for i in batch:
                attempts+=1
                if not offered(G,z,i):continue
                success+=1
                trip=z.local[i&1](i,z.words,z.lv,z.lv[i])
                if trip!=expected(z,i):
                    any_bad=any_bad or t
                    if i in G.box:D=D or t
                grant(z,i,trip)
            B+=1
        if F:break
    if not ppm:
        assert not (O or F or D or any_bad)
        assert all(z.words[i]==real(z,i) and z.ph[i]==c.CODE[z.k[i]%3] for i in z.ids)
    return dict(plan=plan,ppm=ppm,rep=rep,seed=seed,out=O,F=F,D=D,any_bad=any_bad,
                final=t,cause=reason,C=attempts,success=success)

# All candidate detours use only the existing undirected phase neighbourhood.
def detours(G,i):
    def ends(j):
        x,y,z=G.grid.pos(j)
        return (x,y),(x+1-z,y+z)
    net=defaultdict(list)
    for j in G.near[i]:
        a,b=ends(j)
        net[a].append((j,b));net[b].append((j,a))
    a,b=ends(i)
    paths=[]
    def walk(u,seen,path):
        if u==b:
            if len(path) in (3,5):paths.append(tuple(path))
            return
        if len(path)==5:return
        for j,v in net[u]:
            if v not in seen:walk(v,seen|{v},path+[j])
    walk(a,{a},[])
    paths.sort(key=lambda h:(len(h),tuple(k-i for k in h)))
    return tuple((p,q) for p,q in combinations(paths,2) if set(p).isdisjoint(q))
@lru_cache(None)
def routes():
    G=c.eng.graph(10,0)
    return {i:detours(G,i) for i in G.order34}
S,T=map(tuple,zip(*(c.r.samples(4,w) for w in range(64))))
def read_pair(w,i,p,q):
    a=b=0
    for path in ((i,),p,q):
        x=0
        for j in path:x^=w[j]
        a+=POPC[S[x]];b+=POPC[T[x]]
    return c.r.pack(4,int(a>=7),int(b>=7))
def refresh(z,i):
    # H2s does not consume even a single vote from another decoded phase.
    a=z.lv[i]
    if a==3:return None
    for p,q in routes()[i]:
        for j in p+q:
            if z.lv[j]!=a:break
        else:return read_pair(z.words,i,p,q)
    return None

def token_flips(tokens,r,den):
    j=int(math.log1p(-r())/den)
    while j<11*len(tokens):
        tokens[j//11]^=1<<(j%11)
        j+=1+int(math.log1p(-r())/den)
def arb(x):
    win=int(POPC[x]>=6)
    return win,0 if win else MASK
def contest(task):
    scenario,mode,ppm,rep=task
    z=fresh();G=z.G
    hot=scenario=='hot'
    ticket=mode.startswith('T11')
    h1=mode not in ('base','T11')
    nar=mode in ('NAR','both','T11+NAR','T11+both')
    h2=mode in ('H2s','both','T11+both')
    p=ppm/1e6
    seed=391000000+int(hot)*100000+1000*(CP+(0,)).index(ppm)+rep
    pr=Random(seed).random;dr=Random(seed+10000).random
    coin=Random(seed+20000).random;order=Random(seed+30000)
    tr=Random(seed+40000).random;init=Random(seed+50000)
    X,Y=G.grid.id(c.X),G.grid.id(c.Y)
    pairs=z.ids[::2]
    tokens=[MASK*init.randrange(2) for i in pairs] if ticket else []
    chosen=[None]*len(pairs)
    ids=z.ids
    denied=[0]*G.grid.n;lost=denied.copy()
    maxdeny=maxlost=maxX=0
    F=D=A=O=H=mis=turn=HK=new_wrong=0
    trace=turn_trace=None
    good=Kgood=attempts=refreshed=repaired=side=0
    reason=None
    for t in range(1,HC+1):
        if p and z.noise(p,pr,dr):
            O=O or t
            if not F:
                reason=c.s.lock(G,z.lv)
                if reason:F=t
        if ticket and p:token_flips(tokens,tr,math.log1p(-p))
        if hot:
            ops=[i for i in ids if i!=Y or coin()<.125]+[X]*3
        else:
            ops=[]
            for idx,h in enumerate(pairs):
                if ticket:
                    before=tokens[idx]
                    a,tokens[idx]=arb(before)
                    if chosen[idx]==a and not turn:
                        turn=t
                        turn_trace=(G.grid.pos(h),before,a,tokens[idx])
                    chosen[idx]=a
                else:a=int(coin()<.125)
                ops.append(h+a)
                lost[h+a]=0;lost[h+1-a]+=1
                maxlost=max(maxlost,lost[h+1-a])
        order.shuffle(ops)
        for i in ops:
            attempts+=1
            if nar:
                # Intrinsic h/n pair, never another cell. Serializable side action.
                side+=repair(z,i^1)
            if not offered(G,z,i):
                denied[i]+=1
                maxdeny=max(maxdeny,denied[i])
                if i==X:maxX=max(maxX,denied[i])
                if h1:repaired+=repair(z,i)
                if h2:
                    v=refresh(z,i)
                    if v is not None:
                        refreshed+=1
                        if v!=real(z,i):
                            H=H or t
                            if i in G.box:HK=HK or t
                            if z.words[i]==real(z,i):new_wrong=new_wrong or t
                            if not trace:trace=(t,G.grid.pos(i),z.k[i],z.words[i],v,real(z,i))
                        z.words[i]=v
                continue
            denied[i]=0
            trip=z.local[i&1](i,z.words,z.lv,z.lv[i])
            if trip!=expected(z,i):
                A=A or t
                if i in G.box:D=D or t
            if O and not mis and (z.lv[i]!=z.k[i]%3 or any(
                z.k[j]-z.k[i]!=(z.lv[j]-z.lv[i])%3 for j in G.near[i])):mis=t
            grant(z,i,trip)
            good+=1
            if i in G.box:Kgood+=1
        # Complete the full horizon, even after both events.
    if not p:
        assert not (F or D or H or O or A or mis or turn)
        assert all(z.words[i]==real(z,i) and z.ph[i]==c.CODE[z.k[i]%3] for i in ids)
    return dict(scenario=scenario,model=mode,ppm=ppm,rep=rep,seed=seed,F=F,D=D,any_bad=A,
                out=O,wrong_refresh=H,K_refresh=HK,clean_damaged=new_wrong,first_refresh=trace,
                skew=mis,repeat_grant=turn,first_turn=turn_trace,final=t,cause=reason,
                C=attempts,success=good,Ksuccess=Kgood,max_logic_denied=maxdeny,
                max_resource_lost=maxlost,max_X_denied=maxX,H1_changes=repaired,
                NAR_changes=side,H2s_writes=refreshed,footer=hashlib.sha256(z.blob()).hexdigest() if not p else None)
def sim():
    work=[(0,(name,p,r)) for name,p,r in product(ABS,AP,range(NABS))]
    for s,models in [('hot',MODELS),('pair',MODELS+TICKETS)]:
        work.extend((1,(s,name,p,r)) for name,p,r in product(models,CP,range(NC)))
    Random(3970).shuffle(work)
    series=[[],[]];start=time.perf_counter()
    with get_context('spawn').Pool(int(os.getenv('R39_WORKERS','8'))) as pool:
        for j,(kind,row) in enumerate(pool.imap_unordered(worker,work,chunksize=4),1):
            series[kind].append(row)
            if j%512==0 or j==len(work):print('tracks',j,len(work),round(time.perf_counter()-start,2),flush=True)
    series[0].sort(key=lambda r:(r['plan'],r['ppm'],r['rep']))
    series[1].sort(key=lambda r:(r['scenario'],r['model'],r['ppm'],r['rep']))
    return series
def worker(task):
    kind,par=task
    return kind,(contest if kind else absence)(par)

# Prefix survival of an 18-bit Hamming-weight chain. Count only its first exit.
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
def finite(plan,p,H):
    mat=transition(p);v=[1.,0.,0.,0.,0.,0.]
    surv=[1.];surv6=[1.]
    for i in range(H):
        r=move(mat,v);v=r[:6]
        surv.append(max(0.,surv[-1]-r[7]))
        surv6.append(max(0.,surv6[-1]-r[6]))
    def evolve(s):
        U=[1.]
        if plan=='DOUBLE':
            g=1
            while len(U)<=H:
                u=U[-1]
                for j in range(1,min(g,H+1-len(U))+1):U.append(u*s[j])
                g*=2
        else:
            masses=[0.]+[(tail(plan,g)-tail(plan,g+1))*s[g] for g in range(1,H+1)]
            for t in range(1,H+1):
                v=tail(plan,t)*s[t]+math.fsum(masses[j]*U[t-j] for j in range(1,t))
                U.append(v)
        return (1.-U[-1]**M,sum(x**M for x in U[:-1]))
    return dict(out=evolve(surv),hit6=evolve(surv6))

def asymptotic(p):
    mat=transition(p);v=[1.,0.,0.,0.,0.,0.]
    plans=ABS[:-1]
    acc={name:[0.,0.,0.] for name in plans}
    powers=[float(x[1:]) for x in plans[3:]]
    t=0;dbl=0.;block=1;clock=0;prefix=1.
    while True:
        t+=1
        survival=sum(v)
        if survival<1e-22:break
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

def unsafe():
    z=fresh(3);G=z.G
    i,j,u,v=[G.grid.id(e) for e in (c.X,c.r.raw.U,c.Q,c.Y)]
    for h in z.ids:
        if h in (u,v):continue
        assert offered(G,z,h)
        trip=z.local[h&1](h,z.words,z.lv,z.lv[h])
        assert trip==expected(z,h)
        grant(z,h,trip)
    assert offered(G,z,u)
    result=[]
    for h in (i,j,u):
        ok=offered(G,z,h)
        t=z.local[h&1](h,z.words,z.lv,z.lv[h])
        s=refresh(z,h) if not ok else None
        result.append(dict(site=G.grid.pos(h),k=z.k[h],word=z.words[h],licensed=ok,
                           naive=t,reference=expected(z,h),guarded=s))
        if ok:grant(z,h,t)
        else:z.words[h]=t[2]
    assert [x['licensed'] for x in result]==[False,False,True]
    assert result[0]['naive'][2]==54 and result[1]['naive'][2]==27
    assert result[-1]['naive']==(54,1,27) and result[-1]['reference']==(45,0,54)
    return result

def safety():
    G=c.eng.graph(10,0);rng=Random(393333)
    x=G.grid.id(c.X);y=G.grid.id(c.Y)
    stats=Counter()
    # Enumerate all 3/5 simple disjoint detour pairs on the entire patch.
    for i,ps in routes().items():
        for a,b in ps:
            assert not set(a)&set(b) and i not in a+b
            assert set(a+b)<=G.sets[i]
            stats['paths_%s_%s'%(len(a),len(b))]+=1
    # All two-address masks of weight <=5 on one longer detour pair.
    lag=G.grid.id((-1,1,0))
    z=fresh();z.k[lag]=3;z.lv[lag]=0;z.ph[lag]=0
    assert not offered(G,z,x)
    a,b=next((p,q) for p,q in routes()[x] if lag not in p+q)
    assert 5 in (len(a),len(b))
    witness=[list(map(G.grid.pos,p)) for p in (a,b)]
    for j in a+b:
        for m in range(4096):
            if bin(m).count('1')>5:continue
            z.words[x]^=m&63;z.words[j]^=m>>6
            assert refresh(z,x)==45
            z.words[x]^=m&63;z.words[j]^=m>>6
            stats['masks']+=1
    # Reachable two-level surfaces. Include open edges, both channel phases.
    for age in (3,4):
        for rep in range(24):
            z=fresh(age)
            ids=z.ids.copy();rng.shuffle(ids)
            for i in ids[:30+rep*5]:
                assert offered(G,z,i)
                trip=z.local[i&1](i,z.words,z.lv,z.lv[i])
                assert trip==expected(z,i)
                grant(z,i,trip)
            for i in ids:
                if offered(G,z,i):continue
                zone=(i,)+G.near[i]
                for weight in range(1,6):
                    hits=rng.sample(range(24*len(zone)),weight)
                    for bit in hits:z.flip(zone[bit//24],1<<(bit%24))
                    assert not offered(G,z,i)
                    refreshed=refresh(z,i)
                    if refreshed is not None:
                        assert refreshed==real(z,i)
                        stats['mixed_refresh']+=1
                    else:stats['mixed_abstain']+=1
                    for bit in hits:z.flip(zone[bit//24],1<<(bit%24))
                    stats['mixed_cases']+=1
    # Long rejected runs. Same dirty word once per window with H1.
    z=fresh();z.k[y]=3;z.words[y]=54;z.lv[y]=0;z.ph[y]=0
    for t in range(1,101):
        z.flip(x,31<<6)
        assert not offered(G,z,x)
        before=(z.k[x],z.words[x],z.lv[x]);repair(z,x)
        assert before==(z.k[x],z.words[x],z.lv[x]) and z.ph[x]==c.CODE[1]
    stats['H1_denials']=100
    # Mask 63 outside radius; demonstrate six damage cannot be corrected.
    z.flip(x,63<<6)
    assert z.lv[x]==3 and repair(z,x)==0
    z=fresh()
    z.k[lag]=3;z.lv[lag]=0;z.ph[lag]=0
    z.flip(x,27);z.flip(a[0],3)
    assert refresh(z,x)==0
    return dict(stats=dict(stats),long_route=witness,six=[G.grid.pos(x),27,G.grid.pos(a[0]),3,0])

def arbitration():
    counts=[0]*12
    for m in range(2048):
        for a in (0,1):
            grant0,new=arb((a*MASK)^m)
            if a!=grant0:counts[POPC[m]]+=1
            assert new==(1-grant0)*MASK
    assert counts[6]==924 and sum(counts[:6])==0
    seq=[];v=0
    for m in (0,63,63,63,63,0):
        b=v^m;g,v=arb(b);seq.append([m,b,g,v])
    assert [a[2] for a in seq]==[0,0,0,0,0,1]
    return dict(wrong_both_centers=counts,forced=seq,wrong_per_center_6=counts[6]//2)

def race():
    G=c.eng.graph(10,0);i=G.grid.id(c.X)
    z=fresh();z.flip(i,1<<6)
    old=z.ph[i];cached=c.CODE[z.lv[i]]
    grant(z,i,z.local[i&1](i,z.words,z.lv,z.lv[i]))
    actual=z.ph[i]
    assert not offered(G,z,i) and old!=actual
    z.ph[i]=cached;z.lv[i]=c.DEC[cached]
    assert offered(G,z,i)
    grant(z,i,z.local[i&1](i,z.words,z.lv,z.lv[i]))
    assert z.k[i]==6
    silent=next(m for m in range(1<<18) if bin(m).count('1')==7 and c.DEC[m] in (1,2))
    total=0
    for phase in range(3):
        target=c.CODE[phase]
        for wt in range(7):
            for bits in combinations(range(18),wt):
                mask=sum(1<<q for q in bits)
                z.ph[i]=target^mask;z.lv[i]=c.DEC[z.ph[i]]
                repair(z,i)
                assert z.ph[i]==(target if wt<6 else target^mask)
                total+=1
    return dict(snapshot=old,stale=cached,after_commit=actual,stale_permits_extra=True,
                k_after_extra=6,CAS_accepts_stale=old==actual,alias7=silent,alias_dec=c.DEC[silent],
                alias_reencoded=c.CODE[c.DEC[silent]],nar_word_tests=total)

def controls():
    rows=[]
    for scene,models in [('hot',MODELS),('pair',MODELS+TICKETS)]:
        for rep in range(3):
            sets=defaultdict(set)
            for mode in models:
                r=contest((scene,mode,0,rep))
                sets[mode.startswith('T11')].add(r['footer'])
                rows.append(r)
            assert all(len(s)==1 for s in sets.values())
    rows.extend(absence((plan,0,0)) for plan in ABS)
    return rows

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
        u=last+.5
        rem=u**(1-alpha)/(alpha-1)
        num+=rem*sum(b for _,b in bins)/2**18
        mu+=rem
    return num/mu
def exposure():
    out=[]
    for alpha in ('P2.5','P4.5','P6','P6.5','P7','P8','R25','D1','D3'):
        ps=[.001/2**i for i in (0,2,4,5,6)]
        vals=[stationary(p,alpha) for p in ps]
        out.append(dict(plan=alpha,p=ps,prob=vals,last_order=math.log2(vals[-2]/vals[-1])))
    return out

def scenario_checks():
    z=fresh();G=z.G
    Y=G.grid.id(c.Y)
    # Three wounds followed by three different wounds on an absent point.
    examples=[]
    for side in (False,True):
        z=fresh()
        steps=[]
        for m in (7,56):
            z.flip(Y,m<<6)
            before=z.ph[Y]
            verdict=c.s.lock(G,z.lv)
            if side:repair(z,Y)
            partner=Y^1
            if offered(G,z,partner):
                grant(z,partner,z.local[partner&1](partner,z.words,z.lv,z.lv[partner]))
            else:repair(z,partner)
            steps.append([before,z.ph[Y],z.k[Y],verdict])
        examples.append(steps)
    assert examples[0][-1][-1]=='invalid' and examples[1][-1][-1] is None
    # Local H2s is useful on a legal cut even when an immediate detour is stale.
    i=G.grid.id(c.X);lag=G.grid.id((-1,1,0));z=fresh()
    z.k[lag]=3;z.lv[lag]=0;z.ph[lag]=0
    z.flip(i,31)
    assert not offered(G,z,i) and z.words[i]!=45
    old=z.words[i]
    z.words[i]=refresh(z,i)
    assert z.words[i]==45
    # Highly unequal pair opportunities; entry counts, not noise clocks, change token.
    a,b=0,MASK
    count=Counter();seq=[]
    for j in [0]*13+[1]+[0]*7+[1,1,0]:
        if j==0:w,a=arb(a)
        else:w,b=arb(b)
        count[j,w]+=1;seq.append([j,w])
    return dict(NAR=examples,refresh=[old,z.words[i]],irregular_pairs=seq)

def aggregate(tracks):
    absent,competition=tracks
    tab=[];other=[]
    for plan,p in product(ABS,AP):
        ys=[r for r in absent if r['ppm']==p and r['plan']==plan]
        assert len(ys)==NABS
        vals=[r['out'] or HA for r in ys]
        F=[r['F'] or HA for r in ys]
        pred=finite(plan,p/1e6,HA)
        se=stdev(vals)/math.sqrt(len(ys))
        tab.append(dict(plan=plan,ppm=p,N=len(ys),F=sum(bool(x['F']) for x in ys),
                        F_restricted=mean(F),out_restricted=mean(vals),out_se=se,
                        out_rate=sum(bool(x['out']) for x in ys)/len(ys),
                        theory=pred,z=(mean(vals)-pred['out'][1])/se if se else None,
                        D_before_F=sum(0<r['D']<(r['F'] or HA+1) for r in ys),
                        tie=sum(0<r['D']==r['F'] for r in ys),
                        combined=mean(min(r['D'] or HA,r['F'] or HA) for r in ys),
                        censored=sum(not r['F'] and not r['D'] for r in ys)))
    for scene,models in [('hot',MODELS),('pair',MODELS+TICKETS)]:
        for p,mode in product(CP,models):
            ys=[r for r in competition if r['scenario']==scene and r['model']==mode and r['ppm']==p]
            assert len(ys)==NC
            r=dict(scenario=scene,model=mode,ppm=p,N=len(ys))
            for key in ('F','D','wrong_refresh','K_refresh','clean_damaged','skew','repeat_grant','any_bad'):
                r[key]=sum(bool(t[key]) for t in ys)
            for key in ('F','D'):
                r[key+'_restricted']=mean(t[key] or HC for t in ys)
            for key in ('max_logic_denied','max_resource_lost','max_X_denied'):
                r[key]=max(t[key] for t in ys)
            for key in ('C','success','Ksuccess','H1_changes','H2s_writes','NAR_changes'):
                r[key]=sum(t[key] for t in ys)
            r.update(guarded_life=mean(min(x['F'] or HC,x['D'] or HC,x['K_refresh'] or HC) for x in ys),
                     all_life=mean(min(x['F'] or HC,x['any_bad'] or HC,x['wrong_refresh'] or HC) for x in ys),
                     F_first=sum(0<x['F']<(x['D'] or HC+1) for x in ys),
                     D_first=sum(0<x['D']<(x['F'] or HC+1) for x in ys),
                     tie=sum(0<x['F']==x['D'] for x in ys),
                     censored=sum(not x['F'] and not x['D'] for x in ys),
                     combined=mean(min(x['D'] or HC,x['F'] or HC) for x in ys))
            assert r['F_first']+r['D_first']+r['tie']+r['censored']==NC
            other.append(r)
    return tab,other
def digest(data):
    return hashlib.sha256(data).hexdigest()
def main():
    c.check()
    assert [gap('DOUBLE',None,i) for i in range(6)]==[1,2,4,8,16,32]
    cases=sim()
    a,b=aggregate(cases)
    result=dict(tracks=cases,absence=a,competition=b,
                unsafe=unsafe(),safety=safety(),nar=race(),ticket=arbitration(),checks=scenario_checks(),
                no_noise=controls(),order=theory(),exposure=exposure(),
                inputs={k:digest((ATOM/k).read_bytes()) for k in
                        ('round36/core36.py','round36/BLIND_SPEC.md','round34/engine.py',
                         'stage8c_design/scout_stage8c.py','stage8_design/scout_stage8a.py','round32/raw.py')})
    payload=(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    (ROOT/'scout_results.json').write_bytes(payload)
    print('SHA256',digest(payload),flush=True)
if __name__=='__main__':main()
