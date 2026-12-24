"""R37 local scout. Python 3.12 standard library. Run in the original checkout.
Only the adjacent JSON is written. No archive or sandbox operations.
"""
import sys
sys.dont_write_bytecode=True
import csv, json, importlib.util, os, time, hashlib, math
from collections import Counter, deque
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from random import Random
from multiprocessing import get_context

ROOT=Path(__file__).resolve().parent
ATOM=ROOT.parent
sys.path.insert(0,str(ATOM/'round36'))
import core36 as core
raw=core.r.raw
spec=importlib.util.spec_from_file_location('frozen29',ATOM/'round29/experiment.py')
r29=importlib.util.module_from_spec(spec)
spec.loader.exec_module(r29)
PLANS=('D1','X25')
CASES={'AB':(110,113),'FO':(139,140),'NN':tuple(range(189,197))}
TARGET={'AB':24,'FO':24,'NN':55}
PORTS={'AB':[(7,0,0,0),(7,0,0,1)],'FO':[(18,0,0,0),(-8,0,0,0)],
       'NN':[(25,2,0,0),(24,2,0,1)]}
TRUTH={'AB':['10','00'],'FO':['00','11'],'NN':[x*2 for x in '10101011']}
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(x):return sha(json.dumps(x,sort_keys=True,separators=(',',':')).encode())
def box(edges):
    x,y,z=zip(*edges)
    return min(x),max(x),min(y),max(y)
def size(b):
    x,X,y,Y=b
    return X-x+1,Y-y+1,2*(X-x+1)*(Y-y+1)
def neighbors(e,f=0):
    x,y,z=e
    return {(x+a,y+b,c) for a,b,c in STENCIL[f,z]}
STENCIL={(f,z):raw.ports(z,f)|{(-x,-y,w) for w in (0,1) for x,y,t in raw.ports(w,f) if t==z}
         for f in (0,1) for z in (0,1)}
@lru_cache(None)
def calibration():
    with (ATOM/'round28/cases.csv').open() as fp:
        rows={x['id']:json.loads(x['initial'])['H'] for x in csv.DictReader(fp) if x['model']=='v9'}
    archived={n:h for h,n in (x.split() for x in (ATOM/'round28/frames.sha256').read_text().splitlines())}
    result={}; refs={}
    class Address:
        def at(self,x,y,z):return (x,y,int(z=='n'))
    for family,nums in CASES.items():
        T=TARGET[family]
        union={e[:3] for e in PORTS[family]}
        if family=='NN':union.add((6,1,0))
        info={}
        for j,n in enumerate(nums):
            key='R%d'%n
            start=rows[key]
            if key in r29.SEEDS:assert r29.SEEDS[key][1]==start
            # R29 sync accepts only its subset for T=24/55. Extend by one step,
            # compare each original frame directly to R28 instead.
            states,hashes=r29.sync(start,T+1,key,Address())
            states=states[:T+1]
            assert all(h==archived[f'{key}/{k}'] for k,h in enumerate(hashes[:T+1]))
            refs[n]=states
            active=set().union(*states)
            union.update(active)
            got=''.join(str(states[T].get(e[:3],0)>>e[3]&1) for e in PORTS[family])
            assert got==TRUTH[family][j]
            if family=='NN':assert states[20].get((6,1,0),0)&1==int(j<6)
            info[n]=dict(support=box(active),truth=got,frames=sha(''.join(hashes[:T+1]).encode()),
                         final_weight=sum(v.bit_count() for v in states[T].values()))
        ext=set().union(*(neighbors(e) for e in union))
        rect=box(ext)
        hits=[]
        for d,v in enumerate(rect):
            hits.append(next((e,b) for e in sorted(union) for b in sorted(neighbors(e)) if b[d//2]==v))
        result[family]=dict(core=box(union),bounds=rect,size=size(rect),active=len(union),
                            margins=[abs(x-y) for x,y in zip(rect,box(union))],extrema=hits,branches=info)
    return result,refs

def pack(f,v):
    return core.r.pack(2 if f else 4,v&1,v>>1&1)
class Patch:
    def __init__(self,family,f):
        self.full=f
        self.rect=x,X,y,Y=calibration()[0][family]['bounds']
        self.grid=g=raw.Grid((x-6,X+6,y-6,Y+6))
        self.ids=[g.id((a,b,z)) for b in range(y,Y+1) for a in range(x,X+1) for z in (0,1)]
        self.n=len(self.ids)
        self.inside=set(self.ids)
        self.near={i:tuple(i+d for d in raw.adj(g.D,f,i&1) if i+d in self.inside) for i in self.ids}
        self.ports=[(g.id(e[:3]),e[3]) for e in PORTS[family]]
        self.mid=g.id((6,1,0)) if family=='NN' else None
        self.rings=[None]*g.n
        self.ends=[None]*g.n
        self.affect=[None]*g.n
        self.star=[None]*g.n
        D=g.D
        self.voters=sorted({g.id(j) for i in self.ids for j in raw.window(g.pos(i))})
        for i in self.voters:
            self.rings[i]=tuple(g.id(e) for p in raw.paths(g.pos(i)) for e in p)
            self.ends[i]=(i&~1,(i&~1)+(D if i&1 else 2))
            self.affect[i]=(i-1,i-1+D,i+1,i+1+D) if i&1 else (i-2,i,i+2,i+4)
            for v in self.ends[i]:self.star[v]=(v-2,v,v+1-D,v+1)
        for i in self.voters:
            for v in self.affect[i]:
                if self.star[v] is None:self.star[v]=(v-2,v,v+1-D,v+1)
        self.local=core.r.gates(D,2 if f else 4,f)
@lru_cache(None)
def patch(family,f):return Patch(family,f)
@lru_cache(None)
def reference(family,n,f):
    G=patch(family,f)
    states=calibration()[1][n]
    R=[{G.grid.id(e):pack(f,v) for e,v in s.items()} for s in states]
    out=[]
    for a,b in zip(R,R[1:]):
        row={}
        for i in a.keys()|b.keys():
            x,y=a.get(i,0),b.get(i,0)
            row[i]=(y+(x<<3 if f else 0),(y^(x>>1))&1,x)
        out.append(row)
    return R,out

class Board(core.Board):
    def __init__(self,family,n,f):
        G=self.G=patch(family,f)
        self.ids=G.ids
        self.f=f
        self.b=6
        self.m=2 if f else 4
        self.w=3 if f else 6
        self.local=G.local
        self.ph,self.lv,self.k,self.words=([0]*G.grid.n for _ in range(4))
        self.lv[:]=[3]*G.grid.n
        for i in self.ids:self.lv[i]=0
        self.R,self.ref=reference(family,n,f)
        for i,v in self.R[0].items():self.words[i]=v+(v<<3 if f else 0)

ZERO=(0,0,0)
def potential(q,v,D):
    l,r=q[v-2],q[v]
    d,u=q[v+1-D],q[v+1]
    return ((q[v-4]&l&(1-d))^(r&q[v+2])^(d&u&(1-l)&(1-r))^
            (q[v-1-D]&q[v-1]&(1-q[v-4])&(1-l)))
def vote(v,ring,cut):
    i,a,b,c,d,e,f=ring
    return int(v[i].bit_count()+(v[a]^v[b]^v[c]).bit_count()+
               (v[d]^v[e]^v[f]).bit_count()>=cut)
# Fast exact evaluation for a sweep starting on a flat decoded surface.
# Maintain selected samples, A votes and potentials incrementally as C proceeds.
# All scratch work is simulator-side common subexpression elimination.
class Sweep:
    def __init__(self,z):
        self.z=z
        G=z.G
        D=G.grid.D
        self.mask=mask=(1<<z.m)-1
        self.cut=cut=3*z.m//2+1
        self.A=A=[0]*G.grid.n
        self.B=B=A.copy()
        self.q=q=A.copy()
        self.psi=psi=A.copy()
        self.lead=A.copy()
        for i in G.ids:
            w=z.words[i]
            A[i]=(w&1)|(((w>>1)^(w>>2))&1)<<1
            B[i]=((w>>1)&1)|((w^(w>>2))&1)<<1
            if not z.f:
                A[i]|=((w>>1)&4)|(((w>>1)^(w>>2))&8)
                B[i]|=((w>>2)&4)|((w^(w>>2))&8)
        # Outside raw samples are zero, but outside votes are still evaluated.
        for i in G.voters:q[i]=vote(A,G.rings[i],cut)
        for i in G.ids:
            a,b=G.ends[i]
            psi[a]=potential(q,a,D)
            psi[b]=potential(q,b,D)
    def evaluate(self,i):
        G=self.z.G
        a=self.q[i]
        b=vote(self.B,G.rings[i],self.cut)
        l,r=G.ends[i]
        g=self.psi[l]^self.psi[r]
        old=a+2*b+4*(a^b)
        v=(b^g)+2*a+4*(b^g^a)
        return (v+8*(old if self.z.f else v),g,old if self.z.f else old*9)
    def advance(self,i,old):
        G=self.z.G
        mask=self.mask
        self.B[i]=mask if old&2 else 0
        self.lead[i]=1
        a=mask if old&1 else 0
        if self.A[i]==a:return
        self.A[i]=a
        for j in G.rings[i]:
            ring=G.rings[j]
            if ring is None:continue
            v=vote(self.A,ring,self.cut)
            if self.q[j]==v:continue
            self.q[j]=v
            for u in G.affect[j]:
                p=potential(self.q,u,G.grid.D)
                if self.psi[u]==p:continue
                self.psi[u]=p
                if not self.z.f:
                    for h in G.star[u]:
                        if self.lead[h]:self.B[h]^=mask

def wait_path(G,lv,i):
    # Actual waiting dependencies at a rejected port, at that attempt.
    seen=set()
    def dfs(j):
        if lv[j]==3:return [j]
        if j in stack:return [j]
        if j in seen:return
        seen.add(j);stack.add(j)
        low=(lv[j]+2)%3
        for h in G.near[j]:
            if lv[h] in (3,low):
                p=dfs(h)
                if p:return [j]+p
        stack.remove(j)
    stack=set()
    return dfs(i)

def run(task,raw_only=False):
    family,n,plan,f,ppm,rep=task
    start=time.perf_counter()
    T=TARGET[family]
    z=Board(family,n,f)
    G=z.G
    # Common tapes across inputs of one layout and across the two engines.
    seed=370000000+10000000*list(CASES).index(family)+PLANS.index(plan)*1000000+ppm*10+rep
    phases=Random(seed).random
    data=Random(seed+100000000).random
    order=Random(seed+200000000)
    lv,ph,k,w=z.lv,z.ph,z.k,z.words
    code=core.CODE
    ports=dict.fromkeys(i for i,b in G.ports)
    first_lock=skew=phase_change=first_bad=mid=blocked=None
    success=repairs=maintenance=bad=bad_g=grad=0
    samples=0
    late_bad=None
    for t in range(1,T+1):
        if ppm and z.noise(ppm/1000000,phases,data):
            if not phase_change:phase_change=t
            if not first_lock:
                cause=core.s.lock(G,lv)
                if cause:
                    where=next((G.grid.pos(i) for i in G.ids if lv[i]==3),None)
                    first_lock=(t,cause,where)
        fast=None if phase_change or raw_only else Sweep(z)
        ops=core.eng.calls(G.ids,t,plan,order)
        maintenance+=len(ops)-G.n
        for i in ops:
            if i<0:
                i=~i
                if lv[i]<3 and ph[i]!=code[lv[i]]:
                    ph[i]=code[lv[i]]
                    repairs+=1
                continue
            a=lv[i]
            if not fast:
                if not core.s.allowed(G,i,lv):
                    if i in ports and not blocked:
                        path=wait_path(G,lv,i)
                        if path:blocked=(t,[G.grid.pos(j) for j in path], [lv[j] for j in path])
                    continue
                if not skew and (a!=k[i]%3 or any(k[j]-k[i]!=(lv[j]-a)%3 for j in G.near[i])):
                    skew=(t,G.grid.pos(i))
                trip=G.local[i&1](i,w,lv,a)
            else:
                trip=fast.evaluate(i)
                if rep==0 and (i in ports or i==G.mid or (i+7*t)%101==0):
                    assert core.s.allowed(G,i,lv) and trip==G.local[i&1](i,w,lv,a)
                    samples+=1
                fast.advance(i,trip[2])
            v,g,old=trip
            expected=z.ref[k[i]].get(i,ZERO)
            if trip!=expected:
                bad+=1
                bad_g+=int(g!=expected[1])
                if not first_bad:first_bad=(t,G.grid.pos(i),k[i],trip,expected)
                if family=='NN' and t>=30 and not late_bad:
                    x,y,_=G.grid.pos(i)
                    if -2<=x<=6 and 0<=y<=3:late_bad=(t,G.grid.pos(i),trip,expected)
            grad+=g
            w[i]=v
            k[i]+=1
            lv[i]=(a+1)%3
            ph[i]=code[lv[i]]
            success+=1
            if k[i]==T and i in ports:ports[i]=(t,trip,expected)
            if k[i]==20 and i==G.mid:mid=(t,v&1,expected[0]&1)
        if not ppm:
            assert not bad and all(k[i]==t and ph[i]==code[t%3] and
                w[i]==z.ref[t-1].get(i,ZERO)[0] for i in G.ids)
    bits=''.join(str(ports[i][1][0]>>b&1) if ports[i] else '?' for i,b in G.ports)
    wanted=TRUTH[family][CASES[family].index(n)]
    reached='?' not in bits
    ok=reached and all(v[1]==v[2] for v in ports.values())
    if not ppm:assert ok and bits==wanted
    status=('correct' if ok else 'wrong_bits' if reached and bits!=wanted else
            'wrong_transaction' if reached else 'lock_path' if blocked else
            'phase_delay' if phase_change else 'schedule_only')
    assert status!='schedule_only'
    return dict(family=family,n=n,plan=plan,wire=f,ppm=ppm,rep=rep,seed=seed,
                F=first_lock,phase_change=phase_change,skew=skew,first_bad=first_bad,
                success=success,C=T*G.n,R=maintenance,repairs=repairs,bad=bad,bad_g=bad_g,
                g=grad,mid=mid,late_zone=late_bad,port_k=[k[i] for i in ports],
                ports=list(ports.values()),blocked=blocked,bits=bits,truth=wanted,
                output=ok,strict=ok and not first_lock,status=status,checks=samples,
                seconds=round(time.perf_counter()-start,5))

def validate():
    """Cross-check all transactions of deliberately hostile small sweeps."""
    stats=Counter()
    for f in (0,1):
        z=Board('FO',140,f)
        G=z.G
        rng=Random(37182)
        for t in range(8):
            for i in G.ids:
                z.words[i]=rng.randrange(64)
                z.lv[i]=t%3
            fast=Sweep(z)
            order=list(G.ids)
            rng.shuffle(order)
            for i in order:
                v=fast.evaluate(i)
                assert core.s.allowed(G,i,z.lv)
                assert v==G.local[i&1](i,z.words,z.lv,z.lv[i]),(t,i,v)
                fast.advance(i,v[2])
                z.words[i]=v[0]
                z.lv[i]=(t+1)%3
                stats[f]+=1
    return dict(stats)

def direct():
    tasks=[(family,n,plan,f,p,rep) for family,ns in CASES.items() for n in ns
           for plan in PLANS for f in (0,1) for p in (0,15000,25000,35000)
           for rep in range(1 if not p else (24 if family=='NN' else 48))]
    jobs=int(os.getenv('R37_WORKERS','7'))
    tic=time.perf_counter()
    rows=[]
    with get_context('spawn').Pool(jobs) as pool:
        for i,r in enumerate(pool.imap_unordered(run,sorted(tasks,key=lambda u:
                (-TARGET[u[0]],-u[4],u[5],u[1]))),1):
            rows.append(r)
            if i%250==0:print('trials',i,len(tasks),round(time.perf_counter()-tic,2),flush=True)
    print('elapsed',len(tasks),jobs,round(time.perf_counter()-tic,2),flush=True)
    rows.sort(key=lambda x:tuple(x[k] for k in ('family','n','plan','ppm','rep','wire')))
    for family in CASES:
        for f in (0,1):
            r=[x['seconds'] for x in rows if x['family']==family and x['wire']==f and x['ppm']]
            print('mean worker seconds',family,f,round(sum(r)/len(r),5),flush=True)
    for x in rows:del x['seconds']
    return rows

def surface(family,n,t):
    z=Board(family,n,0)
    # Legal snapshot immediately before sweep t, obtained from archived frames.
    for i in z.ids:
        z.words[i]=z.R[t-1].get(i,0)
        z.k[i]=t-1
        z.ph[i]=core.CODE[(t-1)%3]
        z.lv[i]=(t-1)%3
    return z

def witness(family,n,t,x,y,keep=63):
    """No snapshots. D1 R sweep followed by C, y,x,h/n, two addresses last."""
    z=Board(family,n,0)
    G=z.G
    u,v=[G.grid.id((x,h,0)) for h in (y,y-1)]
    order=[i for i in G.ids if i not in (u,v)]+[u,v]
    masks=[sum(1<<b for j,b in enumerate((0,1,3,4)) if keep>>j&1),keep>>4]
    mid=None
    first=[];final=[];bad=0
    for k in range(1,TARGET[family]+1):
        if k==t:
            z.flip(u,masks[0]);z.flip(v,masks[1])
        for i in G.ids:
            z.ph[i]=core.CODE[z.lv[i]]
        for i in order:
            a=z.lv[i]
            assert core.s.allowed(G,i,z.lv)
            trip=G.local[i&1](i,z.words,z.lv,a)
            ref=z.ref[k-1].get(i,ZERO)
            if trip!=ref:
                bad+=1
                if k==t:first.append((G.grid.pos(i),trip,ref))
                assert k>=t
            z.words[i]=trip[0]
            z.lv[i]=(a+1)%3
            z.ph[i]=core.CODE[z.lv[i]]
            z.k[i]+=1
            if k==20 and i==G.mid:mid=(trip,ref)
            if k==TARGET[family] and i in (j for j,_ in G.ports):
                final.append((G.grid.pos(i),trip,ref))
    bits=''.join(str(z.words[i]>>b&1) for i,b in G.ports)
    wanted=TRUTH[family][CASES[family].index(n)]
    if keep!=63:assert not bad and bits==wanted
    else:assert bits!=wanted
    return dict(n=n,t=t,sites=[G.grid.pos(u),G.grid.pos(v)],masks=masks,
                mid=mid,first_sweep=first,final=final,bad=bad,bits=bits,truth=wanted)

WIT=[('NN',190,20,5,1),('NN',196,55,24,2),('AB',110,24,7,0),('FO',140,24,17,0)]
def witness_job(task):
    a,keep=task
    return witness(*a,keep=keep)
def witness_check():
    tasks=[(a,k) for a in WIT for k in [63]+[63^(1<<b) for b in range(6)]]
    with get_context('spawn').Pool(int(os.getenv('R37_WORKERS','7'))) as pool:
        data=pool.map(witness_job,tasks)
    return [dict(full=d,remove_one=[(x['masks'],x['bad'],x['bits']) for x in data[j+1:j+7]])
            for j,d in enumerate(data) if j%7==0]

def audit():
    # Complete sweeps with deliberately clustered damage, probing handover
    # where leading neighbours have actually executed nonzero gradients.
    out=[];rng=Random(37091)
    for family,ns in CASES.items():
        for n in ns:
            G=patch(family,0)
            ref=reference(family,n,0)[1]
            times={'AB':[4,12,13,24],'FO':[7,11,15,17],'NN':[4,18,20,31,38,41,44,55]}[family]
            for t in times:
                row=ref[t-1]
                g1={i for i,v in row.items() if v[1]}
                adjacent={i:len(set(G.rings[i])&g1)-1 for i in g1}
                anchor=max(sorted(g1),key=lambda i:adjacent[i],default=G.ports[0][0])
                if family=='NN' and t==20 and G.mid in g1:anchor=G.mid
                if n==110 and t==12:anchor=G.grid.id((7,0,0))
                eligible=[i for i in G.rings[anchor] if i!=anchor and i in g1]
                zone=[i for i in G.rings[anchor] if i in G.inside]
                log=Counter(leading_g1=0)
                for weight in range(1,6):
                    for d in sorted({weight,0,weight//2}):
                        z=surface(family,n,t)
                        edits=Counter()
                        for j in rng.sample(range(len(zone)*6),d):
                            edits[zone[j//6]]|=1<<(j%6)
                        for j in rng.sample(range(len(zone)*18),weight-d):
                            edits[zone[j//18]]|=1<<(6+j%18)
                        for i,m in edits.items():z.flip(i,m)
                        assert all(z.lv[i]==(t-1)%3 for i in edits)
                        ops=core.eng.calls(G.ids,t,PLANS[(weight+d)%2],rng)
                        fast=Sweep(z)
                        for i in ops:
                            if i<0:
                                z.ph[~i]=core.CODE[z.lv[~i]]
                                continue
                            a=z.lv[i]
                            assert a==(t-1)%3
                            trip=fast.evaluate(i)
                            assert trip==row.get(i,ZERO),(n,t,i,edits)
                            if i in zone:
                                assert core.s.allowed(G,i,z.lv)
                                assert all(z.k[j]-z.k[i]==(z.lv[j]-a)%3 for j in G.near[i])
                                assert trip==G.local[i&1](i,z.words,z.lv,a)
                                log['raw_checks']+=1
                                for j in G.rings[i]:
                                    if j in g1 and z.k[j]==t:
                                        l,r=G.ends[j]
                                        assert fast.psi[l]^fast.psi[r]==1
                                        assert fast.B[j]==(15 if z.R[t-1].get(j,0)&2 else 0)
                                        log['leading_g1']+=1
                            fast.advance(i,trip[2])
                            z.words[i]=trip[0]
                            z.k[i]+=1
                            z.lv[i]=(a+1)%3
                            z.ph[i]=core.CODE[z.lv[i]]
                        assert all(z.k[i]==t and z.ph[i]==core.CODE[t%3] and
                                   z.words[i]==row.get(i,ZERO)[0] for i in G.ids)
                        log['sweeps']+=1
                        log['transactions']+=G.n
                        log['mixed']+=int(0<d<weight)
                out.append(dict(n=n,t=t,anchor=G.grid.pos(anchor),g1=len(g1),
                                adjacent_g1=len(eligible),errors=0,**log))
    return out

def pair_audit():
    # All masks on two addresses. This is a separate conditioned read, never
    # an estimator obtained by turning off noise in an end-to-end run.
    result=[]
    for family,n,t,x,y in WIT:
        z=surface(family,n,t)
        G=z.G
        i=G.mid if t==20 else G.ports[0][0]
        u,v=(G.grid.id((x,h,0)) for h in (y,y-1))
        totals=[0]*13;bad=[0]*13;wrong=[0]*13
        for a in range(64):
            for b in range(64):
                z.words[u]^=a;z.words[v]^=b
                r=G.local[i&1](i,z.words,z.lv,z.lv[i])
                z.words[u]^=a;z.words[v]^=b
                h=a.bit_count()+b.bit_count()
                totals[h]+=1
                want=z.ref[t-1][i]
                bad[h]+=int(r!=want)
                wrong[h]+=(r[0]^want[0])&1
        assert not sum(bad[:6]) and wrong[6]
        result.append(dict(n=n,t=t,read=G.grid.pos(i),total=totals,bad=bad,wrong=wrong))
    return result

def coefficients():
    sizes=[1,2,1,2]+[3,6,3,6]*2
    e6=sum(math.prod(c) for c in combinations(sizes,6))
    phase6=math.comb(18,6)
    for code in core.CODE:
        assert all(core.DEC[code^sum(1<<j for j in c)]==3 for c in combinations(range(18),6))
    out={}
    for family,ns in CASES.items():
        T=TARGET[family]
        G=patch(family,0)
        dist={i:0 for i,b in G.ports}
        queue=deque(dist)
        while queue:
            i=queue.popleft()
            for j in G.near[i]:
                if j not in dist:
                    dist[j]=dist[i]+1
                    queue.append(j)
        assert len(dist)==G.n
        lum={n:sum(v.bit_count() for s in calibration()[1][n][:-1] for v in s.values()) for n in ns}
        out[family]=dict(distance_hist=dict(Counter(dist.values())),phase_strict=phase6*G.n*T,
                         phase_output=phase6*sum(max(0,T-max(0,d-1)) for d in dist.values()),
                         lit=lum,data_upper={n:L*e6 for n,L in lum.items()})
    return dict(e6=e6,phase6=phase6,layouts=out)

def summarize(rows):
    summary=[]
    for family,ns in CASES.items():
        for plan in PLANS:
            for p in sorted({x['ppm'] for x in rows}):
                for f in (0,1):
                    sub=[r for r in rows if (r['family'],r['plan'],r['ppm'],r['wire'])==(family,plan,p,f)]
                    if not sub:continue
                    def stats(group):
                        return dict(N=len(group),strict=sum(r['strict'] for r in group),
                            output=sum(r['output'] for r in group),
                            F=sum(bool(r['F']) for r in group),
                            F_early=sum(bool(r['F']) and r['F'][0]<TARGET[family] for r in group),
                            F_terminal=sum(bool(r['F']) and r['F'][0]==TARGET[family] for r in group),
                            F_before_first_bad=sum(bool(r['F']) and (not r['first_bad'] or
                                r['F'][0]<=r['first_bad'][0]) for r in group),
                            F_output=sum(r['output'] and bool(r['F']) for r in group),
                            bad=sum(bool(r['bad']) for r in group),skew=sum(bool(r['skew']) for r in group),
                            middle_wrong=sum(bool(r['mid']) and r['mid'][1]!=r['mid'][2] for r in group),
                            middle_missing=sum(family=='NN' and not r['mid'] for r in group),
                            **{k:sum(r['status']==k for r in group) for k in
                               ('wrong_bits','wrong_transaction','lock_path','phase_delay','schedule_only')})
                    summary.append(dict(family=family,plan=plan,ppm=p,wire=f,**stats(sub),
                                  branches={n:stats([r for r in sub if r['n']==n]) for n in ns}))
    return summary
def residue(rows):
    idx={(r['n'],r['ppm'],r['plan'],r['wire'],r['rep']):r for r in rows if r['family']=='NN'}
    pairs=[]
    for (n,p,plan,f,rep),b in idx.items():
        if n!=196 or not p:continue
        a=idx[195,p,plan,f,rep]
        assert a['seed']==b['seed'] and a['F']==b['F'] and a['port_k']==b['port_k']
        def age(x,field):return x[field][0] if x[field] else 56
        pairs.append(dict(ppm=p,plan=plan,wire=f,rep=rep,
                     first=[age(x,'first_bad') for x in (a,b)],
                     zone=[age(x,'late_zone') for x in (a,b)],
                     output=[a['output'],b['output']]))
    return pairs
def verify_direct(rows):
    checks=[]
    targets=[('FO',140,'X25',0,35000,0),('AB',110,'D1',1,25000,0),
             ('NN',196,'D1',0,35000,0),('NN',190,'X25',1,15000,0)]
    for task in targets:
        a=run(task,True)
        del a['seconds']
        b=next(x.copy() for x in rows if tuple(x[k] for k in
                       ('family','n','plan','wire','ppm','rep'))==task)
        del a['checks'],b['checks']
        assert digest(a)==digest(b),(a,b)
        checks.append(dict(task=task,hash=digest(a)))
    return checks

def low_runs():
    tasks=[(family,n,plan,f,p,rep) for family,n,_,_,_ in WIT for plan in PLANS
           for f in (0,1) for p in (2000,500,125) for rep in range(4)]
    with get_context('spawn').Pool(int(os.getenv('R37_WORKERS','7'))) as pool:
        rows=pool.map(run,tasks)
    for r in rows:del r['seconds']
    return rows

def matched_trace():
    # Replay the noisy 110/111 pair from time zero with the raw R36 gate.
    trace=[]
    for n in (195,196):
        z=Board('NN',n,0)
        G=z.G
        seed=390250023
        phase=Random(seed).random
        data=Random(seed+100000000).random
        order=Random(seed+200000000)
        i0=G.grid.id((-2,2,1))
        j0=G.grid.id((-1,3,0))
        for t in range(1,51):
            changed=z.noise(.025,phase,data)
            assert not changed
            for op,i in enumerate(core.eng.calls(G.ids,t,'D1',order),1):
                if i<0:
                    z.ph[~i]=core.CODE[z.lv[~i]]
                    continue
                assert core.s.allowed(G,i,z.lv)
                trip=G.local[i&1](i,z.words,z.lv,z.lv[i])
                ref=z.ref[t-1].get(i,ZERO)
                if t==50 and i==i0:
                    hits=[];votes=[];lead=[]
                    for path in raw.paths(G.grid.pos(j0)):
                        vec=0
                        for e in path:
                            j=G.grid.id(e)
                            ahead=z.k[j]==t
                            if ahead:lead.append(e)
                            mask=z.words[j]^z.R[z.k[j]].get(j,0)
                            if mask:hits.append((e,mask))
                            vec^=core.r.samples(4,z.words[j])[int(ahead)]
                        votes.append(vec)
                    assert sum(v.bit_count() for v in votes)==6
                    assert (trip!=ref)==(n==196)
                    trace.append(dict(n=n,seed=seed,t=t,op=op,edge=G.grid.pos(i),
                        target=G.grid.pos(j0),hits=hits,leaders=lead,votes=votes,
                        clean_A=z.R[t-1].get(j0,0)&1,trip=trip,expected=ref))
                    break
                assert trip==ref
                z.words[i]=trip[0]
                z.k[i]+=1
                z.lv[i]=t%3
                z.ph[i]=core.CODE[t%3]
    return trace

def finish(rows):
    low=low_runs()
    print('low noise completed',flush=True)
    sources=['round28/cases.csv','round28/frames.sha256','round29/experiment.py',
             'round36/core36.py','round36/SPEC.md','round36/BLIND_SPEC.md',
             'stage8c_design/scout_stage8c.py','round34/engine.py','stage8_design/scout_stage8a.py',
             'round32/raw.py']
    results=dict(sources={s:sha((ATOM/s).read_bytes()) for s in sources},
                 calibration=calibration()[0],coefficients=coefficients(),stress_checks=validate(),
                 raw_replay=verify_direct(rows),audit=audit(),pair_audit=pair_audit(),
                 witnesses=witness_check(),trials_digest=digest(rows),summary=summarize(rows),
                 residue=residue(rows),matched_trace=matched_trace(),low_summary=summarize(low),low=low,trials=rows)
    target=ROOT/'scout_results.json'
    target.write_text(json.dumps(results,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n')
    print('SHA256',sha(target.read_bytes()))
if __name__=='__main__':
    core.check()
    validate()
    finish(direct())
