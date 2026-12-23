"""R35. Run from the same repository with python3 -B. Stdout only; no data files."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
from math import comb,log1p,log,fsum,sqrt,expm1
from random import Random
from itertools import combinations,product
from statistics import mean,median,stdev
from functools import lru_cache
from fractions import Fraction
from collections import Counter
import multiprocessing as mp
import os
ATOM=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ATOM/'round34'))
import engine as eng
from engine import s
import raw,field as fld
old=s.old
K=raw.K
X,Y=raw.X,raw.Y
VOLS=((X,Y),K,fld.VPLUS)
P18=eng.C[2]
SEED=3508000
WIDTH={2:3,3:5,4:6}
ORDER={2:3,3:5,4:6}
P=(.060,.045,.035)
N=128
H=768
def say(*x):print(*x,flush=True)
def wt(x):return bin(x).count('1')
def pack(m,a,b):
    v=a+2*b+4*(a^b)
    return (v+(v<<3))&((1<<WIDTH[m])-1)
def samples(m,x):
    a,b,c,d,e,f=[(x>>j)&1 for j in range(6)]
    mask=(1<<m)-1
    return ((a+2*(b^c)+4*d+8*(e^f))&mask,
            (b+2*(a^c)+4*e+8*(d^f))&mask)
def forms(m):
    return ((1,6,8,48)[:m],(2,5,16,40)[:m])
def clean(m,a):
    return pack(m,1-a%2,a%2)
def pair(m,f,t):
    return clean(m,t)+(clean(m,t-1)<<WIDTH[m] if f else 0)

def kernel(D,z,m,f):
    """Relative wiring compiled once. Cache combinational evaluations by raw inputs."""
    e=(0,0,z)
    ports=sorted(raw.ports(z,f))
    offs=tuple(raw.delta(x,D)-z for x in ports)
    ix={x:j for j,x in enumerate(ports)}
    own=ix[e]
    def paths(j):
        return tuple(tuple(ix[t] for t in path) for path in raw.paths(j))
    def vertex(x,y):
        return tuple(ix[j] for j in ((x-2,y,0),(x-1,y,0),(x,y,0),(x+1,y,0),
                                      (x,y-1,1),(x,y,1),(x-1,y-1,1),(x-1,y,1)))
    def ends(j):
        x,y,b=j
        return vertex(x,y),vertex(x+1-b,y+b)
    ends_map={ix[j]:ends(j) for j in ([e] if f else raw.window(e))}
    qa={i:paths(ports[i]) for pair0 in ends_map.values() for row in pair0 for i in row}
    B_path=paths(e)
    cutoff=3*m//2+1
    count=tuple(map(wt,range(1<<m)))
    w=WIDTH[m]
    tx=[samples(m,x) for x in range(1<<w)]
    tx.extend([t[::-1] for t in tx])
    aa=bytes(x for x,y in tx).ljust(256,b'\0')
    bb=bytes(y for x,y in tx).ljust(256,b'\0')
    def vote(v,path):
        (i,),(a,b,c),(d,g,h)=path
        return int(count[v[i]]+count[v[a]^v[b]^v[c]]+count[v[d]^v[g]^v[h]]>=cutoff)
    @lru_cache(8192)
    def evaluate(key):
        A=key.translate(aa)
        q={j:vote(A,r) for j,r in qa.items()}
        def phi(r):
            ll,l,h,hh,d,u,b,c=map(q.__getitem__,r)
            return (ll*l*(1-d))^(h*hh)^(d*u*(1-l)*(1-h))^(b*c*(1-ll)*(1-l))
        def g(j):
            v,t=ends_map[j]
            return phi(v)^phi(t)
        grad=g(own)
        B=bytearray(key.translate(bb))
        if not f:
            for j in ends_map:
                if key[j]>>w and g(j):B[j]^=(1<<m)-1
        a,b=q[own],vote(B,B_path)
        prev=pack(m,a,b)
        return pack(m,b^grad,a)+(prev<<w if f else 0),grad,prev
    def apply(i,words,lv,a):
        lead=(a+1)%3
        if f:
            k=bytes((words[i+t]>>w) if lv[i+t]==lead else (words[i+t]&((1<<w)-1)) for t in offs)
        else:
            k=bytes(words[i+t]+((lv[i+t]==lead)<<w) for t in offs)
        return evaluate(k)
    return apply

@lru_cache(32)
def gates(D,m,f):
    return [kernel(D,z,m,f) for z in (0,1)]

def direct(task):
    """P18 full patch, actual D1 R then C. Empty exterior ports are omitted."""
    ix,m,f,p=task
    G=eng.graph(10,f)
    ids=G.order34
    w=WIDTH[m]
    b=w*(1+f)
    local=gates(G.grid.D,m,f)
    decode=eng.D[2]
    den=log1p(-p)
    out=Counter()
    ts=[]; mem=[]; lock=[]
    nsuccess=0
    for rep in range(N):
        # Paired phase masks and service across designs. Independent data stream.
        a=SEED+int(p*1000)*10000+rep
        noise=Random(a).random
        rd=Random(SEED+4000000+1000*ix+rep).random
        rng=Random(a+3000000)
        ph,lv,k,_=G.start('P18')
        words=[0]*G.grid.n
        for i in G.box:words[i]=pair(m,f,k[i])
        alarm=0
        severe=False
        for t in range(1,H+1):
            changed=False
            j=int(log1p(-noise())/den)
            while j<G.n*18:
                i=ids[j//18]
                ph[i]^=1<<(j%18)
                j+=1+int(log1p(-noise())/den)
            j=int(log1p(-rd())/den)
            while j<G.n*b:
                i=ids[j//b]
                words[i]^=1<<(j%b)
                j+=1+int(log1p(-rd())/den)
            R=ids[:]; C=ids[:]
            rng.shuffle(R); rng.shuffle(C)
            for i in R:
                v=decode[ph[i]]
                if v!=lv[i]:changed=True
                lv[i]=v
                if v<3:ph[i]=P18[v]
            frozen=s.lock(G,lv) if changed else None
            if changed:severe=True
            wrong=False
            for i in C:
                a0=lv[i]
                if a0==3:continue
                low=(a0+2)%3
                for j in G.near[i]:
                    if lv[j]==3 or lv[j]==low:break
                else:
                    nsuccess+=1
                    if not severe:assert t-1-(k[i]-G.initial[i])<=3
                    if severe and (k[i]%3!=a0 or any(k[j]-k[i]!=(lv[j]-a0)%3 for j in G.near[i])):
                        alarm=1
                    v,g,o=local[i&1](i,words,lv,a0)
                    if i in G.box and (o!=clean(m,k[i]) or g or v!=pair(m,f,k[i]+1)):wrong=True
                    k[i]+=1
                    words[i]=v
                    lv[i]=(a0+1)%3
                    ph[i]=P18[lv[i]]
            if not severe:
                gap=max(t-(k[i]-G.initial[i]) for i in ids)
                assert gap<=3
                out['maxmiss']=max(out['maxmiss'],gap)
            if frozen or wrong or t==H:
                if frozen:lock.append(t)
                if wrong:mem.append(t)
                out['both' if frozen and wrong else 'F' if frozen else 'M' if wrong else 'right']+=1
                out['alarm']+=alarm
                out['cycle']+=int(frozen=='cycle')
                ts.append(t)
                break
    def avg(y):return round(mean(y),3) if y else '-'
    return ('direct',m,f,p,N,avg(ts),median(ts),round(stdev(ts)/sqrt(N),3),
            *(out[k] for k in ('F','M','both','right','alarm','cycle')),avg(lock),avg(mem),nsuccess,out["maxmiss"])

def jobs():
    return [(j,m,f,p) for j,(m,f,p) in enumerate(product((4,3,2),(0,1),P[::-1]))]

def fourth():
    # Left/right endpoint detour above h or rotated about the start of n.
    def path(e):
        x,y,z=e
        pts=[(0,0),(-1,0),(-1,1),(-1,2),(0,2),(1,2),(2,2),(2,1),(2,0),(1,0)]
        points=[(x-b,y+a) if z else (x+a,y+b) for a,b in pts]
        return {(min(a,c),min(b,d),int(b!=d)) for (a,b),(c,d) in zip(points,points[1:])}
    def W(j):
        assert path(j).isdisjoint(raw.window(j))
        return path(j)|raw.window(j)
    def data(e):
        P=set(W(e))
        x,y,z=e
        for a,b in ((x,y),(x+1-z,y+z)):
            for t in ((a-2,b,0),(a-1,b,0),(a,b,0),(a+1,b,0),(a,b-1,1),
                      (a,b,1),(a-1,b-1,1),(a-1,b,1)):P.update(W(t))
        return P
    for f in [1,0]:
        def Q(e):
            return data(e) if f else set().union(*(data(j) for j in W(e)))
        for z in (0,1):
            e=(0,0,z)
            gamma=Q(e)|{(-x,-y,t) for t in (0,1) for x,y,v in Q((0,0,t)) if v==z}
            say('fourth',f,z,len(Q(e)),len(gamma)-1,
                max(abs(x+(z-t)/2)+abs(y+(t-z)/2) for x,y,t in gamma))

def tickets(V,m,e,a):
    return tuple(sum(mask<<(WIDTH[m]*V.index(j)) for j in path if j in V)
                 for path in raw.paths(e) for mask in forms(m)[a])
def subbits(u):
    while u:
        v=u&-u
        yield v
        u-=v
def potential(tt,d):
    for group in combinations([list(subbits(v)) for v in tt if v],d):
        for vals in product(*group):yield sum(vals)
def bad(t,mask,d):
    # Only at the threshold weight. Each vote must use a distinct hit.
    return sum(bool(v&mask) for v in t)==d
def count_union(sets,d):
    # Inclusion-exclusion. Single event is an elementary symmetric sum.
    ans=0
    for n in range(1,len(sets)+1):
        for q in combinations(sets,n):
            common=sum(q[0])
            for u in q[1:]:common &= sum(u)
            if wt(common)<d:continue
            v=min(([i&common for i in u] for u in q),key=lambda t:sum(bool(x) for x in t))
            if sum(bool(i) for i in v)<d:continue
            if n==1:
                g=[1]+[0]*d
                for i in v:
                    for j in range(d,0,-1):g[j]+=g[j-1]*wt(i)
                cnt=g[d]
            else:
                cnt=sum(all(bad(t,b,d) for t in q) for b in potential(v,d))
            ans+=cnt if n%2 else -cnt
    return ans
def coefficient(V,m):
    d=ORDER[m]
    lit=[tickets(V,m,e,0) for e in K]
    if m==3:lit+= [tickets(V,m,e,1) for e in K]
    probes=count_union(lit,d)
    hidden=Counter()
    if len(V)<=6:
        assert {e for e in fld.ORD if sum(bool(set(path)&set(V)) for path in raw.paths(e))>=2}<=set(K)|{raw.U}
    if m==3 and V==K:
        T=[tickets(V,m,raw.U,a) for a in (0,1)]
        outside=set().union(*(set(potential(t,d)) for t in T))
        for mask in sorted(outside):
            if any(bad(t,mask,d) for t in lit):continue
            Z={e for i,e in enumerate(V) if (mask>>(i*5))&31}
            for a in (0,1):
                A=fld.KM if not a else 0
                if bad(T[0],mask,d):A^=fld.bit(raw.U)
                gg=fld.gradient(A)
                assert not gg&(fld.LM|fld.RM)
                F={e for e in fld.ORD if fld.bit(e)&gg}|{raw.U}
                hidden[a,len(F),len(F|Z)]+=1
    coef=[sum((Fraction(b*n,c) for (j,b,c),n in hidden.items() if j==a),Fraction()) for a in (0,1)]
    say('count',len(V),m,'Kprobe',probes,'order-extra',sorted(hidden.items()) if len(V)<15 else 'not evaluated',
        *(coef if len(V)<15 else ()))
    return probes,coef

def enc_layers(m,a,b):
    return (a,b,a^b,a,b,a^b)[:WIDTH[m]]
def read_layers(m,word):
    def channel(masks):
        routes=[]
        for mask in masks:
            p=set()
            for j,r in enumerate(word):
                if (1<<j)&mask:p^=r
            routes.append((p,old.odd(p)))
        todo=set()
        for p,sy in routes:
            todo.update(p)
            for face in sy:todo.update(old.face(*face))
        def score(e):
            x,y=old.sides(e)
            return sum(3-(x in sy)-(y in sy) if e in p else (x in sy)+(y in sy) for p,sy in routes)
        return {e for e in todo if score(e)>3*m//2}
    return tuple(channel(q) for q in forms(m))
def archive(n):
    hashes={r.split()[1]:r.split()[0] for r in (ATOM/f'round{n}'/'frames.sha256').read_text().splitlines()}
    total=cnt=0
    for name,last,w in old.fixtures(n):
        cnt+=1
        encoded={m:enc_layers(m,*w[:2]) for m in WIDTH}
        for age in range(last+1):
            total+=1
            assert old.digest(w,'H,' if n==28 else '')==hashes[f'{name}/{age}']
            for m in WIDTH:
                A,B=read_layers(m,encoded[m])
                assert (A,B)==w[:2] and encoded[m]==enc_layers(m,*w[:2])
                assert old.digest((A,B,A^B)[:len(w)],'H,' if n==28 else '')==hashes[f'{name}/{age}']
                encoded[m]=enc_layers(m,B^old.grad(A),A)
            w=old.advance(w,False)
    return ('archived',n,cnt,total,'all codes logical/physical dH=0')

def gtests(m,f):
    rng=Random(SEED+10*m+f)
    G=eng.graph(12,f)
    w=WIDTH[m]
    for name in ('R008','R028'):
        u=next(v for a,_,v in old.fixtures(24) if a==name)
        nxt=old.advance(u,False)
        j=min(old.grad(u[0]))
        e=min(old.window(j)-{j})
        dom=sorted(old.ports(e,not f))
        ahead={j}|set(sorted(set(dom)-{e,j})[::2])
        def point(t):
            return G.grid.id((t[0]-e[0],t[1]-e[1],int(t[2]=='n')))
        def val(r,t):return pack(m,int(t in r[0]),int(t in r[1]))
        i=point(e)
        lv=bytearray([0])*G.grid.n
        words=[0]*G.grid.n
        for t in dom:
            lv[point(t)]=int(t in ahead)
            words[point(t)]=val(nxt if t in ahead else u,t)+(val(u,t)<<w if f and t in ahead else 0)
        assert j in ahead and j in old.grad(u[0]) and s.allowed(G,i,lv)
        sources=[(point(t),1<<(a+(w if f and t in ahead else 0))) for t in dom for a in range(w)]
        k=gates(G.grid.D,m,f)[i&1]
        count=0
        for h in range(ORDER[m]):
            masks=(combinations(sources,h) if h<=1 else (rng.sample(sources,h) for _ in range(512)))
            for edits in masks:
                for l,b in edits:words[l]^=b
                result,grad,before=k(i,words,lv,0)
                assert result==val(nxt,e)+(val(u,e)<<w if f else 0) and before==val(u,e)
                assert grad==int(e in old.grad(u[0]))
                for l,b in edits:words[l]^=b
                count+=1
        say('gates',name,m,f,'reader',e,'leading',j,'ports',len(dom),'tests',count)

@lru_cache(None)
def testbed(m,f,age):
    G=eng.graph(12,f)
    words=[0]*G.grid.n
    lv=bytearray([3])*G.grid.n
    L=[G.grid.id(e) for e in fld.LEFT]
    R=[G.grid.id(e) for e in fld.RIGHT]
    O=[i for i in G.order34 if i not in L+R]
    for i in G.ids:lv[i]=(age+(i in R)-(i in L))%3
    for i in G.box:words[i]=pair(m,f,age)
    assert all(not (set(G.near[i])&set(R)) for i in L)
    return G,L,O,R,words,lv,gates(G.grid.D,m,f)

def sweep(m,f,V,age,cur,prev,rng,prefix=()):
    G,L,O,R,w0,l0,fn=testbed(m,f,age)
    w=WIDTH[m]
    v=w0.copy()
    lv=l0.copy()
    for j,e in enumerate(V):
        v[G.grid.id(e)]^=((cur>>(w*j))&((1<<w)-1))|(((prev>>(w*j))&((1<<w)-1))<<w)
    first=[G.grid.id(j) for j in prefix]
    rest=[j for j in O if j not in first]
    rng.shuffle(rest)
    left,right=L[:],R[:]
    rng.shuffle(left);rng.shuffle(right)
    bads=[]
    for i in left+first+rest+right:
        assert s.allowed(G,i,lv)
        value,g,a=fn[i&1](i,v,lv,lv[i])
        if g or a!=(clean(m,age) if i in G.box else 0):bads.append(G.grid.pos(i))
        v[i]=value
        lv[i]=(lv[i]+1)%3
    assert all(lv[i]==(l0[i]+1)%3 for i in G.ids)
    diffs={G.grid.pos(i):v[i]^(pair(m,f,age+1) if i in G.box else 0) for i in G.ids}
    diffs={j:x for j,x in diffs.items() if x}
    return bads,diffs

def boundary(arg):
    m,f=arg
    rng=Random(SEED+100*m+f)
    w=WIDTH[m]
    d=ORDER[m]
    logs=[]
    for V in VOLS:
        freq=0
        n=len(V)*w
        for h in range(1,d):
            for _ in range(20):
                mask=sum(1<<j for j in rng.sample(range(n*(1+f)),h))
                for age in (4,5):
                    for _ in range(2):
                        assert sweep(m,f,V,age,mask%2**n,mask>>n,rng)==([], {})
                        freq+=1
        # Same two wounded edges, exchange their service priority.
        a,b={2:(3,1),3:(11,3),4:(27,3)}[m]
        mask=(a<<(V.index(X)*w))+(b<<(V.index(Y)*w))
        assert wt(mask)==d
        tests=[sweep(m,f,V,4,mask,0,rng,perm) for perm in ((X,Y),(Y,X))]
        assert tests[0][1]==tests[1][1] and tests[0][1]
        if len(V)>2:
            Q=(0,-1,1)
            abc={2:(1,1,1),3:(3,3,1),4:(3,3,3)}[m]
            mask=sum(z<<(w*V.index(e)) for z,e in zip(abc,(X,Y,Q)))
            assert wt(mask)==d
            tests=[sweep(m,f,V,4,mask,0,Random(53),perm) for perm in ((X,Y,Q),(Q,Y,X))]
            assert tests[0][1]!=tests[1][1]
            abc={2:(2,2,2),3:(3,3,2),4:(3,3,3)}[m]
            bmask=sum(z<<(w*V.index(e)) for z,e in zip(abc,(X,Y,Q)))
            bt=[sweep(m,f,V,5,bmask,0,Random(53),perm) for perm in ((X,Y,Q),(Q,Y,X))]
            assert bt[0][1] and bt[1]==([],{})
            logs.append(('B-order',m,f,len(V),bmask,[sum(wt(x) for x in j.values()) for _,j in bt]))
        logs.append(('boundary',m,f,len(V),freq,mask,[sum(wt(x) for x in j.values()) for _,j in tests],
                     [len(set(j)-set(V)) for _,j in tests]))
    for j in range(len(K)):
        for val in range(1,1<<w):
            mask=val<<(w*j)
            assert sweep(m,f,K,4,mask,mask*f,rng)==([], {})
    def burst(changes):
        a=sum(val<<(K.index(e)*w) for e,val in changes)
        return sweep(m,f,K,4,a,0,rng,[e for e,_ in changes])
    allbits=(1<<w)-1
    Q=(0,-1,1)
    assert all(burst([(x,allbits),(y,allbits)])==([],{}) for x,y in combinations(K,2))
    er=burst([(X,clean(m,4)),(Y,clean(m,4))])
    tr=burst([(X,allbits),(Y,allbits),(Q,allbits)])
    assert er[1] and tr[1]
    logs.append(('burst',m,f,6*allbits,'erasure2/invert3',
                [sum(wt(v) for v in j.values()) for _,j in (er,tr)]))
    return logs

def strong_counts():
    # Cross-check nine-ticket dark and bright probe events by explicit mask sets.
    for V in VOLS:
        bright=set()
        extra=set()
        for e in set().union(*(raw.window(x) for x in V)):
            for a in (0,1):
                (bright if e in K else extra).update(potential(tickets(V,3,e,a),5))
        hidden=extra-bright
        say('m3 union',len(V),len(bright),len(hidden),len(bright|extra))
        if len(V)==6:
            # Count literal changes when the bridge or the first wounded point wins.
            y=1165312
            assert y in hidden
            for f in (1,0):
                traces=[sweep(3,f,V,4,y,0,Random(53),[j]) for j in (raw.U,(0,-1,1))]
                assert traces[0][1] and traces[1]==([],{})
                say('hidden split',y,f,traces)
            x=min(hidden)
            for f in (1,0):
                first=next(e for j,e in enumerate(K) if (x>>(5*j))&31)
                say('hidden',x,f,'bridge/wound first',
                    [sweep(3,f,V,4,x,0,Random(53),[j]) for j in (raw.U,first)])
def scalar(G,m,f,i,words,lv):
    # Separate path-by-path reference, no byte translation, parity cache
    # or input selection from the compiled kernel.
    w=WIDTH[m]
    origin=G.grid.pos(i)
    def take(e,c):
        t=G.grid.id(e)
        leads=lv[t]==1
        slot=words[t]>>(w if leads and f else 0)
        selector=c^int(leads and not f)
        fix=c and leads and not f and grad(e)
        return tuple((wt(slot&mask)%2)^int(fix) for mask in forms(m)[selector])
    @lru_cache(None)
    def read(e,c):
        n=0
        for path in raw.paths(e):
            picks=[take(t,c) for t in path]
            n+=sum(sum(column)%2 for column in zip(*picks))
        return int(2*n>3*m)
    def phi(x,y):
        ll,l,r,rr=[read((a,y,0),0) for a in range(x-2,x+2)]
        d=read((x,y-1,1),0)
        def extra(t):
            return read((t,y-1,1),0)*read((t,y,1),0)*(1-read((t-1,y,0),0))*(1-read((t,y,0),0))
        return (ll*l*(1-d)+r*rr+extra(x)+extra(x-1))%2
    def grad(e):
        x,y,z=e
        return phi(x,y)^phi(x+1-z,y+z)
    a,b,g=read(origin,0),read(origin,1),grad(origin)
    oldword=pack(m,a,b)
    return pack(m,b^g,a)+((oldword<<w) if f else 0),g,oldword

def target_coverage():
    for m,w in WIDTH.items():
        assert min(wt(pack(m,a,b)) for a,b in ((0,1),(1,0),(1,1)))==m
        for forms0 in forms(m):
            assert all(not x&y for x,y in combinations(forms0,2))
        for a,b,g in product((0,1),repeat=3):
            u=pack(m,a,b)
            assert samples(m,u)==((2**m-1)*a,(2**m-1)*b)
            B,A=samples(m,pack(m,b^g,a))
            assert (A,B^((2**m-1)*g))==samples(m,u)
        for v in range(1<<w):
            assert all(wt(q)<=wt(v) for q in samples(m,v))
        for f in (0,1):
            fld.guards(fld.VPLUS,f)
            fld.guards(K,f)
            fld.guards((X,Y),f)
        # All two-address slot masks for each clean parity. Compare both orders.
        failed=[]
        for a in (0,1):
            failures=Counter()
            for x,y in product(range(1<<w),repeat=2):
                def choose(x,y):
                    u,v=samples(m,x),samples(m,y)
                    return tuple(int(wt(u[c])+wt(v[c])+(m if a==c else 0)>3*m//2)
                                 for c in (0,1))
                x0,y0=x^clean(m,a),y^clean(m,a)
                z=choose(x0,y0)
                assert choose(pack(m,*z),y0)==choose(x0,pack(m,*z))==z
                if pack(m,*z)!=clean(m,a):failures[wt(x)+wt(y)]+=1
            assert min(failures)==ORDER[m]
            failed.append(failures)
        assert failed[0]==failed[1]
        say('double exhaustive',m,2*(1<<(2*w)),sorted(failed[0].items()))
    for b in (fld.KM,fld.bits((X,Y)),fld.KM^fld.bits((X,Y))):assert not fld.gradient(b)
    for f in (0,1):
        G=eng.graph(10,f)
        assert max(G.initial[i] for i in G.ids)-min(G.initial[i] for i in G.ids)==3
        rng=Random(SEED+f)
        for m in WIDTH:
            w=WIDTH[m]
            local=gates(G.grid.D,m,f)
            for j in range(256):
                i=G.grid.id((0,0,j%2))
                lv=bytearray([3])*G.grid.n
                words=[0]*G.grid.n
                for e in G.near[i]+(i,):
                    lv[e]=rng.randrange(2) if e!=i else 0
                    words[e]=rng.randrange(1<<(w*(1+f)))
                v,g,a=local[i&1](i,words,lv,0)
                assert scalar(G,m,f,i,words,lv)==(v,g,a)
                if m==2:assert (v,g,a)==G.dev.local[i&1](i,dict(enumerate(words)),lv,0)
    say('truth, phase witnesses and v9c R32 crosscheck OK')

def sampler(V,m):
    # K probes computed as parity on each of the spatial paths. Compute
    # actual perturbed ticket words; no minimum-weight catalogue is loaded.
    w=WIDTH[m]
    d=ORDER[m]
    count=tuple(wt(i) for i in range(1<<(3*m)))
    contributions=[[] for _ in range(len(V)*w)]
    for i,e in enumerate(K):
        for a in (0,1):
            for j,route in enumerate(raw.paths(e)):
                for edge in route:
                    if edge not in V:continue
                    for b in range(w):
                        val=samples(m,1<<b)[a]<<(j*m)
                        if val:contributions[V.index(edge)*w+b].append((2*i+a,val))
    def hit(indices,age):
        votes=[0]*12
        for k in indices:
            for addr,val in contributions[k]:votes[addr]^=val
        q=age%2
        for i in range(0,12,2):
            if count[votes[i+q]]>=d or count[votes[i+1-q]]>3*m//2:return True
        return False
    return hit

def independent(arg):
    size,m,f=arg
    V=VOLS[size]
    n=len(V)*WIDTH[m]
    d=ORDER[m]
    hit=sampler(V,m)
    rng=Random(SEED+100*size+10*m+f)
    order_rng=Random(SEED+20000+100*size+10*m+f)
    bridge=[tickets(V,m,raw.U,a) for a in (0,1)]
    result=[]
    for p in (.002,.0005,.000125):
        def mass(n,j):return comb(n,j)*p**j*(1-p)**(n-j)
        phase=fsum(mass(18,j) for j in range(6,19))
        qP=-expm1(len(V)*log1p(-phase))
        tails=[mass(n,j) for j in range(d,n+1)]
        q=fsum(tails)
        qD=q*(2-q) if f else q
        def draw():
            a=rng.random()*q
            j=d
            while j<n and a>=tails[j-d]:
                a-=tails[j-d]
                j+=1
            return rng.sample(range(n),j)
        def fail(age):
            # Condition on at least one slot at or above threshold.
            if not f:usecur,useprev=True,False
            else:
                u=rng.random()*(2-q)
                usecur,useprev=(u<1),(u>=1-q)
            if useprev and hit(draw(),1-age):return True
            if not usecur:return False
            edits=draw()
            if hit(edits,age):return True
            # Outside K the bridge alone has two populated paths.
            # Removing correct wounds cannot worsen a K vote: at most
            # one populated edge per path. Only possible hidden cases
            # need the complete explicit transaction order.
            if size and sum(k>=2*WIDTH[m] for k in edits)>3*m//2:
                mask=sum(1<<k for k in edits)
                if any(sum(bool(y&mask) for y in group)>3*m//2 for group in bridge):
                    errors,diff=sweep(m,f,V,4+age,mask,0,order_rng)
                    return bool(errors or diff)
            return False
        for mixed in (0,1):
            chance=qP*mixed+(1-qP*mixed)*qD
            log0=log1p(-chance)
            ns=1024
            times=[]
            phase_bad=0
            for _ in range(ns):
                t=0
                while True:
                    # Separate odd/even position so float rounding for very
                    # large jumps cannot lock the bright channel to one parity.
                    t+=2*int(log1p(-rng.random())/(2*log0))+1+(rng.random()>=1/(2-chance))
                    if mixed and rng.random()*chance<qP:
                        phase_bad+=1
                        break
                    if fail((t-1)%2):break
                times.append(t)
            result.append((p,mixed,mean(times),stdev(times)/sqrt(ns),phase_bad))
    return arg,result

def main():
    if not __debug__:raise RuntimeError('Do not disable assertions')
    eng.check()
    fourth()
    target_coverage()
    strong_counts()
    coeff={}
    for size,V in enumerate(VOLS):
        for m in WIDTH:
            a,b=coefficient(V,m)
            for f in (0,1):
                if size<2:coeff[size,m,f]=(1+f)*a+sum(b)/2
    with mp.Pool(int(os.getenv('R35_WORKERS','8'))) as pool:
        high=[pool.apply_async(direct,(job,)) for job in jobs()]
        clean_jobs=[pool.apply_async(archive,(n,)) for n in (24,28)]
        checks=[pool.apply_async(boundary,(j,)) for j in product(WIDTH,(0,1))]
        low=[pool.apply_async(independent,(j,)) for j in product((0,1),WIDTH,(0,1))]
        for m,f in product(WIDTH,(0,1)):gtests(m,f)
        for j in clean_jobs:say(*j.get())
        for j in checks:
            for row in j.get():say(*row)
        for j in high:say(*j.get())
        for j in low:
            key,results=j.get()
            size,m,f=key
            v=len(VOLS[size])
            ce=float(coeff[key])
            cp=18564*v
            E=[];M=[]
            for p,mixed,mu,se,fail in results:
                approx=1/(ce*p**ORDER[m]+mixed*cp*p**6)
                say('low',v,m,f,p,mixed,round(ce,5),cp,'%.6g'%approx,
                    '%.6g'%mu,round(mu/approx,4),round(se/mu,4),fail)
                (M if mixed else E).append(mu)
            say('slopes',v,m,f,*(round(log(z[0]/z[-1])/log(16),5) for z in (E,M)))
if __name__=='__main__':main()
