"""R43. Python 3.9+ stdlib. All results are produced locally; no archive is imported."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import json,math,hashlib,os,time
from random import Random
from collections import Counter,defaultdict,deque
from itertools import combinations,product
from functools import lru_cache
from statistics import mean,stdev
from multiprocessing import get_context
ROOT=Path(__file__).resolve().parent
def pop(x):return bin(x).count('1')
def word(indices):return sum(1<<i for i in set(indices))

# Forward pair has SW at offset 0; return pair is rotated 180 degrees.
# Each of the four origin contacts is a physical noisy launch register.
@lru_cache(None)
def grid(B):
    n=B*B
    entries=[]
    for i in range(n):
        y,x=divmod(i,B)
        nbr=[a+b*B for a,b in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)) if 0<=a<B and 0<=b<B]
        north=1<<(i+B) if y<B-1 else 0
        east=1<<(i+1) if x<B-1 else 0
        b=1<<i;m=word(nbr)
        opts=[word(q) for k in range(2,len(nbr)+1) for q in combinations(nbr,k)]
        change=set(opts+[b|(m^v) for v in opts])
        pred=(b>>1 if x else b>>B) if (x==0 or y==0) and i else 0
        entries.append((i,m|b,b,change,pred))
    table=[(j,*it) for j in range(4) for it in entries]
    full=(1<<n)-1;row=(1<<B)-1;col=word(range(0,n,B))
    return table,full,row,col

def touch(B,k):
    n=B*B
    return word([n-1] if k==1 else [n-1,n-2,n-1-B])

def can_force(B,s,target):
    # Offline reachability for one plate: all bits selected by target can simultaneously
    # be made opposite to its fixed origin. No influence on transitions.
    _,allbits,row,col=grid(B)
    v=s^allbits if s&1 else s
    while target&v!=target:
        a=(v<<B)&allbits;b=v>>B;c=(v&~(col<<(B-1)))<<1;d=(v&~col)>>1
        u=v|(((a&b)|(c&d)|((a|b)&(c|d))|(a&col)|(c&row))&~1)
        if u==v:return False
        v=u
    return True

def locked(B,S,tap):
    # Exactly no future grant reachable without additional faults.
    x=(S[0]^S[2])&1;y=(S[1]^S[3])&1
    if x==y:return False
    return not (can_force(B,S[2 if x else 3],tap) or can_force(B,S[1 if x else 0],tap))

def predicate(S,role,tap):
    # role=0: launch on equality. role=2: receive on difference.
    a=role^2
    return all((S[a+j]&tap)==(tap if ((S[role+j]&1)^int(role==2)) else 0) for j in (0,1))

def transfer(S,role,tip):
    # Does not call an observer. Local, two-bit atomic change.
    a=role^2
    val=int(bool(S[a]&tip));phase=int(bool(S[a+1]&tip))
    out=val^int(role==0);new=phase^int(role==0)
    S[role]=(S[role]&~1)|out
    S[role+1]=(S[role+1]&~1)|new
    return out,new

def terminal_check(S,role,tap,b,pending,tag):
    # Returned source code from previous transaction, then expected direction.
    if role!=(2 if pending else 0):return 'order'
    old,phase=b
    if role==2:
        expected=(old^1,phase^1,old,phase)
    else:expected=(old,phase,old,phase)
    if any((S[i]&1)!=x for i,x in enumerate(expected)):return 'source'
    if any((s&tap)!=(tap if expected[j] else 0) for j,s in enumerate(S)
           if j//2!=role//2):return 'sample'
    return None

def majority_ok(s,b,n):
    a=pop(s)
    return 2*a>n if b else 2*a<n

def tiles(task):
    B,k,ppm,rep,initial,H=task
    n=B*B;p=ppm/1e6
    seed=430000000000+B*10**7+ppm*100+rep
    rn=Random(seed).random;ra=Random(seed+1000000).random;branch=Random(seed+2000000).random
    tab,full,row,col=grid(B);tip=1<<(n-1);tap=touch(B,k)
    S=[full*initial,0,full*initial,0]
    # tag tracks ancestry of a changing rail for a stricter separate score.
    tag=[full]*4
    pending=False;old=initial;phase=0
    requests=receives=returns=opps=acts=changes=rail=0
    outputs=[0,0]; first_transfer=None; trace_point=None; attempted=0
    first_untraced=pretrace=first_source=0
    first_ack=0;reason=None;where=None
    den=math.log1p(-p)
    N=4*n
    for t in range(1,H+1):
        pos=0
        if p:
            j=int(math.log1p(-rn())/den)
            while j<N:
                a,i=divmod(j,n);bit=1<<i
                S[a]^=bit;tag[a]&=~bit
                if not i:first_source=first_source or t
                j+=1+int(math.log1p(-rn())/den)
        # Only the pair currently changing is exempt from strict majority while in flight.
        fixed=2 if pending else 0
        if not requests and (not majority_ok(S[2],old,n) or not majority_ok(S[3],phase,n)):
            reason="rest_loss";break
        if not majority_ok(S[fixed],old,n) or not majority_ok(S[fixed+1],phase,n):
            reason='rest_loss';break
        skew=bool((S[0]^S[1]^S[2]^S[3])&1)
        if skew and locked(B,S,tap):reason='lock';break
        for pos in range(1,N+1):
            acts+=1
            a,i,m,bit,ch,pred=tab[int(ra()*N)]
            if i:
                s=S[a]
                copy=bool(pred) and branch()<.5
                if copy:
                    rail+=1
                    alter=bool(s&pred)!=bool(s&bit)
                else:alter=(s&m) in ch
                if alter:
                    changes+=1
                    S[a]=s^bit
                    target=(old if a%2==0 else phase)^int(pending and a<2)
                    # Audit only. Passive correct writes can inherit a causal path.
                    if bool(S[a]&bit)==target and tag[a]&(pred if copy else (m^bit)):
                        tag[a]|=bit
                    else:tag[a]&=~bit
                    if ((a&2)==fixed or not requests) and not majority_ok(S[a],target,n):
                        reason='rest_loss';break
                    if skew and locked(B,S,tap):reason='lock';break
                continue
            opps+=1
            role=a&2
            if not predicate(S,role,tap):continue
            # Capture the read set before applying the real physical transition.
            cause=terminal_check(S,role,tap,(old,phase),pending,tag)
            other=role^2
            val=old^int(role==2);q=phase^int(role==2)
            if not cause and not (majority_ok(S[other],val,n) and majority_ok(S[other+1],q,n)):
                cause='early_majority'
            untraced=any(tag[j]&tap!=tap for j in (other,other+1))
            attempted+=1
            before=[hex(z) for z in S]
            result=transfer(S,role,tip)
            if result!=(old^1,phase^1):cause=cause or 'wrong_write'
            if cause:
                reason=cause;where=[role,list(result),[old^1,phase^1],before];break
            if untraced and not first_untraced:first_untraced=t;trace_point=[t,pos,role]
            if role==0:
                if receives:
                    returns+=1
                    if not first_untraced:pretrace+=1
                    first_ack=first_ack or t
                requests+=1;pending=True
            else:
                if not receives:first_transfer=[t,pos,list(result)]
                outputs[result[0]]+=1
                receives+=1;pending=False
                old^=1;phase^=1
            tag[role]=tag[role+1]=1
            fixed=2 if pending else 0
            skew=False
        if reason:break
    if not p:
        assert not reason and not first_untraced and returns>0
    return dict(B=B,k=k,ppm=ppm,rep=rep,input=initial,seed=seed,H=H,life=t,
        fail=reason,position=pos,attempts=acts,contacts=opps,launch=requests,receive=receives,
        complete=returns,first_ack=first_ack,changes=changes,rail_actions=rail,
        first_source=first_source,first_untraced=first_untraced,trace_complete=pretrace,
        strict_life=first_untraced or t,trace_point=trace_point,outputs=outputs,
        first_transfer=first_transfer,attempted=attempted,failed_commit=where,footer=[hex(x) for x in S])

BS=(6,10,14)
TPS=(250,500,1000,2000)
def run_jobs(fn,work):
    Random(430070).shuffle(work);start=time.perf_counter()
    with get_context('spawn').Pool(int(os.getenv('R43_WORKERS','8'))) as pool:
        rows=[]
        for i,x in enumerate(pool.imap_unordered(fn,work,chunksize=2),1):
            rows.append(x)
            if i%512==0 or i==len(work):print(fn.__name__,i,len(work),round(time.perf_counter()-start,2),flush=True)
    return rows
def tile_jobs():
    work=[(B,k,p,j,b,4096) for B,k,p,b in product(BS,(1,3),(0,)+TPS,(0,1))
            for j in range(10,10+(6 if not p else 96))]
    rows=run_jobs(tiles,work)
    rows.sort(key=lambda x:tuple(x[k] for k in ('B','k','ppm','rep','input')))
    for a,b in zip(rows[::2],rows[1::2]):
        for key in a:
            if key not in ('input','footer','first_transfer','outputs','failed_commit'):assert a[key]==b[key],key
        assert a['outputs']==b['outputs'][::-1]
        assert (a['input'],b['input'])==(0,1)
        for h,(u,v) in enumerate(zip(a['footer'],b['footer'])):
            assert int(u,16)^int(v,16)==(0 if h%2 else (1<<(a['B']**2))-1)
    return rows

# R41 scalar reference and R38 independent vote circuit, inlined for standalone replay.
def xy(i,L):return i%L,i//L
CODES=(0,0x3f8f8,0x3c7c7)
def distances(x):return [pop(x^c) for c in CODES]
@lru_cache(None)
def decoder():
    a=bytearray([3])*(1<<18)
    for j,c in enumerate(CODES):
        for k in range(6):
            for b in combinations(range(18),k):
                h=c^word(b)
                assert a[h]==3
                a[h]=j
    return bytes(a)
def paths(e):
    x,y,z=e
    def face(a,b):return [(a,b,0),(a,b,1),(a+1,b,1),(a,b+1,0)]
    return [[e]]+[[j for j in f if j!=e] for f in [face(x,y),face(x-z,y-1+z)]]
def ports_of(e):
    x,y,z=e
    choices=[(-2,2,-1,1,z),(-2,1,-1,2,0) if z else (-2,3,-1,0,1)]
    return {(x+i,y+j,v) for a,b,c,d,v in choices for i in range(a,b+1) for j in range(c,d+1)}
@lru_cache(None)
def phase_graph(L):
    direct=[set().union(*(ports_of(e) for route in paths((0,0,z)) for e in route)) for z in (0,1)]
    offsets=[(direct[z]|{(-x,-y,u) for u in (0,1) for x,y,t in direct[u] if t==z})-{(0,0,z)} for z in (0,1)]
    assert list(map(len,offsets))==[48,44]
    return [sorted(2*((y+b)*L+x+a)+u for a,b,u in offsets[z] if 0<=x+a<L and 0<=y+b<L)
            for y in range(L) for x in range(L) for z in range(2)]
def permit(V,d,i):
    return d[i]!=3 and all(d[j]!=3 and d[j]!=(d[i]+2)%3 for j in V[i])
def loop(V,d):
    if 3 in d:return 'invalid'
    color=[0]*len(d)
    def dfs(i):
        if color[i]:return color[i]==1
        color[i]=1
        if any(dfs(j) for j in V[i] if (d[i]-d[j])%3==1):return True
        color[i]=2
        return False
    return 'cycle' if any(dfs(i) for i in range(len(d))) else None
def distance(V,src):
    a=[-1]*len(V);todo=deque(src)
    for i in src:a[i]=0
    while todo:
        i=todo.popleft()
        for j in V[i]:
            if a[j]<0:a[j]=a[i]+1;todo.append(j)
    assert min(a)>=0
    return a
def pack(a,b):return 9*(a+2*b+4*(a^b))
def gate(i,L,d,w):
    # v9m4 zero raw (published, g, verified old), all virtual W targets retained.
    x,y=xy(i//2,L);root=(x,y,i%2)
    @lru_cache(None)
    def read(e):
        x,y,v=e
        if 0<=x<L and 0<=y<L:
            h=2*(x+y*L)+v
            raw=w[h];lead=(d[h]-d[i])%3==1
        else:raw=0;lead=False
        a,b,c,t,u,z=[raw>>k&1 for k in range(6)]
        A=a+2*(b^c)+4*t+8*(u^z);B=b+2*(a^c)+4*u+8*(t^z)
        return (B,A,True) if lead else (A,B,False)
    @lru_cache(None)
    def vote(e,layer=0):
        ones=0
        for route in paths(e):
            v=0
            for j in route:
                pair=read(j)
                v^=pair[layer]
                if layer and pair[2] and gradient(j):v^=15
            ones+=pop(v)
        return int(ones>=7)
    @lru_cache(None)
    def psi(x,y):
        l2,l,r,r2=[vote((x+a,y,0)) for a in (-2,-1,0,1)]
        down,up,d0,u0=[vote((x+a,y+b,1)) for a in (0,-1) for b in (-1,0)]
        return (l2*l*(1-down))^(r*r2)^(down*up*(1-l)*(1-r))^(d0*u0*(1-l2)*(1-l))
    @lru_cache(None)
    def gradient(e):
        a,b,z=e
        return psi(a,b)^psi(a+1-z,b+z)
    A=vote(root);g=gradient(root);B=vote(root,1)
    return pack(B^g,A),g,pack(A,B)

def setup(L=10):
    idx=lambda a,b,s:2*((a+L//2)+(b+L//2)*L)+s
    K={idx(*v) for v in [(-1,0,0),(1,0,0),(0,-1,1),(0,0,1),(1,-1,1),(1,0,1)]}
    n=2*L*L
    return [0]*n,[54 if i in K else 0 for i in range(n)],idx(-1,0,0),idx(0,0,1)
POP=[bin(i).count('1') for i in range(256)]
def flatpaths(e):
    x,y,z=e
    def face(a,b):
        return [(a,b,0),(a,b,1),(a+1,b,1),(a,b+1,0)]
    return [e]+[j for f in (face(x,y),face(x-z,y-1+z)) for j in f if j!=e]
def data(j):
    x,y,z=j
    boxes=[(-2,2,-1,1,z),(-2,1,-1,2,0) if z else (-2,3,-1,0,1)]
    return {(x+a,y+b,c) for l,h,d,u,c in boxes for a in range(l,h+1) for b in range(d,u+1)}
def ends(edge):
    x,y,z=edge
    return ((x,y),(x+1-z,y+z))
def input_ports(x,y):
    return [(x+t,y,0) for t in (-2,-1,0,1)]+[(x+i,y+j,1) for i in (0,-1) for j in (-1,0)]
def coding(a,b,f):
    return (a+2*b+4*(a^b))*(1 if f else 9)

@lru_cache(None)
def operator(z,f):
    origin=(0,0,z)
    targets=flatpaths(origin)
    required=targets[:1] if f else targets
    points=sorted({v for j in required for v in ends(j)})
    votes=sorted({j for v in points for j in input_ports(*v)}|{origin})
    src=sorted({q for j in votes for q in flatpaths(j)}|set(targets))
    windows=[[src.index(q) for q in flatpaths(j)] for j in votes]
    assert set(src)<=set.union(*(data(x) for x in required))
    psi=[[votes.index(q) for q in input_ports(*v)] for v in points]
    ab=[(points.index(s),points.index(t)) for s,t in map(ends,required)]
    ix=[src.index(j) for j in targets]
    own=votes.index(origin)
    cap=3 if f else 6
    def estimates(x):
        bits=[(x>>b)&1 for b in range(6)]
        a,b,c,d,e,g=bits
        return (a+2*(b^c)+4*d+8*(e^g),b+2*(a^c)+4*e+8*(d^g))
    def decode(x):
        if f:return estimates((x>>3)&7 if x>=64 else x&7)
        pair=estimates(x)
        return pair[::-1] if x>=64 else pair
    sa=bytes(decode(j)[0] for j in range(128)).ljust(256,b'\x00')
    sb=bytes(decode(j)[1] for j in range(128)).ljust(256,b'\x00')
    @lru_cache(2048)
    def calc(key):
        A=key.translate(sa)
        q=[int(POP[A[j]]+POP[A[u]^A[v]^A[w]]+POP[A[x]^A[y]^A[h]]>cap)
           for j,u,v,w,x,y,h in windows]
        p=[]
        for i,j,k,l,s,t,u,v in psi:
            left=q[i]&q[j]&(1-q[s])
            c=q[s]&q[t]&(1-q[j])&(1-q[k])
            west=q[u]&q[v]&(1-q[i])&(1-q[j])
            p.append(left^(q[k]&q[l])^c^west)
        gradients=[p[u]^p[v] for u,v in ab]
        B=key.translate(sb)
        y=[B[j] for j in ix]
        if not f:
            for h,j in enumerate(ix):
                if key[j]>=64 and gradients[h]:y[h]^=15
        a=q[own]
        b=int(POP[y[0]]+POP[y[1]^y[2]^y[3]]+POP[y[4]^y[5]^y[6]]>cap)
        return coding(a,b,f),gradients[0],coding(b^gradients[0],a,f)
    return src,calc

@lru_cache(None)
def graph(nx,ny,f):
    reads=[];adj=[]
    for z in range(2):
        p=(0,0,z)
        adj.append(set.union(*(data(j) for j in ([p] if f else flatpaths(p)))))
    for z in range(2):
        reads.append(adj[z]|{(-x,-y,w) for w in (0,1) for x,y,b in adj[w] if b==z})
    near=[];sources=[]
    N=2*nx*ny
    for i in range(N):
        y,x=divmod(i//2,nx)
        def lookup(delta):
            a,b,c=delta
            if not(0<=a+x<nx and 0<=b+y<ny):return N
            return 2*((y+b)*nx+x+a)+c
        near.append(tuple(sorted(set(map(lookup,reads[i%2]))-{i,N})))
        sources.append(tuple(map(lookup,operator(i%2,f)[0])))
    return near,sources

# Port experiment. No persistent repair or fencing bit.
MASK=(1<<18)-1
MINI=(0,15,51)
HIST=tuple(CODES[r]|CODES[r-1]<<18|MINI[r-2]<<36 for r in range(3))
def hd(x):return [pop(c^x) for c in HIST]
def inspect_phase(x,history):
    q=decoder()[x&MASK]
    if not history:return q,q
    ds=hd(x);m=min(ds)
    if m>14 or ds.count(m)!=1:return 3,3
    r=ds.index(m)
    return (r if q==r else 3),r

def five(x):
    a=[(x>>(6*j))&63 for j in range(5)]
    return sum(1<<j for j in range(6) if sum((v>>j)&1 for v in a)>=3)

def expected(on,k):
    if not on:return (0,0,0)
    return (45,0,54) if k%2 else (54,0,45)
def fastgate(i,d,w,src):
    lead=(d[i]+1)%3
    key=bytes(w[j]+64*(d[j]==lead) for j in src[i])
    return operator(i%2,0)[1](key)[::-1]

def gaps(r,n,den):
    j=int(math.log1p(-r())/den)
    while j<n:
        yield j
        j+=1+int(math.log1p(-r())/den)

LS=(6,10,14)
MODES=('P','J','J5')
PS=(4000,12000,24000)
def port_run(job):
    L,mode,ppm,rep,H=job
    seed=4300000000000+L*10**9+ppm*1000+rep*10
    streams=[Random(seed+a).random for a in range(5)]
    history=mode!='P';wide=mode=='J5'
    code=HIST if history else CODES
    scale=sum(1<<(6*i) for i in range(5)) if wide else 1
    V,src=graph(L,L,0);d,on,X,Y=setup(L)
    n=len(d);k=[3]*n;raw=[code[0]]*n;d.append(3)
    data=[u*scale for u in on];w=on[:]+[0]
    den=math.log1p(-ppm/1e6)
    sets=[(raw,18,0),(data,6,0)]
    if history:sets.append((raw,24,18))
    if wide:sets.append((data,24,6))
    fail=detail=None
    acts=accepted=isolates=fix=refused=core=quarantine=0
    bad_word=primary_alarm=0
    for t in range(1,H+1):
        pos=0
        if ppm:
            damaged=set();hurt=set()
            for ix,(arr,width,offset) in enumerate(sets,1):
                for z in gaps(streams[ix],width*n,den):
                    j,b=divmod(z,width)
                    arr[j]^=1<<(b+offset)
                    (damaged if arr is raw else hurt).add(j)
            for j in sorted(hurt):
                w[j]=five(data[j]) if wide else data[j]
                if w[j]!=expected(on[j],k[j])[2]:bad_word=bad_word or t
            # classify on the whole noise batch, including unserviced ports
            for j in sorted(damaged):
                d[j],r=inspect_phase(raw[j],history)
                if decoder()[raw[j]&MASK]!=k[j]%3:primary_alarm=primary_alarm or t
                if r!=k[j]%3 and not fail:
                    fail='fence' if r==3 else 'alias'
                    detail=[j,k[j],raw[j],r,d[j]]
                if r!=3 and d[j]==3:quarantine+=1
            if fail:break
        for pos in range(1,n+1):
            i=int(streams[0]()*n);acts+=1
            if d[i]==3:
                r=inspect_phase(raw[i],history)[1]
                assert r!=3 and r==k[i]%3
                d[i]=r;raw[i]=code[r];fix+=1
                continue
            lag=(d[i]+2)%3
            if any(d[j]==lag or d[j]==3 for j in V[i]):
                if any(d[j]==3 for j in V[i]):isolates+=1
                else:refused+=1
                raw[i]=code[d[i]]
                continue
            trip=fastgate(i,d,w,src)
            truth=expected(on[i],k[i])
            causal=all(k[j]-k[i] in (0,1) for j in V[i])
            if not causal or trip!=truth:
                fail='causal' if not causal else 'triple'
                detail=[i,k[i],trip,truth,[[j,data[j],k[j]] for j in sorted(set(src[i])) if j<n]]
                assert trip==gate(i,L,d,w)
                break
            accepted+=1;core+=int(bool(on[i]))
            w[i]=trip[0];data[i]=trip[0]*scale
            k[i]+=1;d[i]=(d[i]+1)%3;raw[i]=code[d[i]]
        if fail:break
    assert accepted+refused+isolates+fix+int(fail in ('triple','causal'))==acts
    assert ppm or not fail
    return dict(L=L,mode=mode,ppm=ppm,rep=rep,seed=seed,H=H,life=t,position=pos,
        fail=fail,detail=detail,attempts=acts,K_pre=accepted,core_pre=core,
        slow=refused,isolation=isolates,repairs=fix,quarantine_observed=quarantine,
        first_bad_data_word=bad_word,first_primary_alarm=primary_alarm,
        progress=[min(k)-3,max(k)-3],K_depth=min(k[j] for j in range(n) if on[j])-3)

def port_jobs():
    rows=run_jobs(port_run,[(L,m,p,j,96) for L,m,p in product(LS,MODES,(0,)+PS)
                            for j in range(32 if p else 2)])
    rows.sort(key=lambda r:tuple(r[k] for k in ('L','ppm','rep','mode')))
    for a,b,c in zip(rows[::3],rows[1::3],rows[2::3]):
        if not a['ppm']:
            for k in ('K_pre','core_pre','progress','K_depth'):
                assert a[k]==b[k]==c[k]
    return rows

def toward(a,b,n):
    return HIST[a]^word([j for j in range(42) if (HIST[a]^HIST[b])>>j&1][:n])

def evidence():
    d,w,i,j=setup()
    V=phase_graph(10);D=decoder()
    assert hd(HIST[1])==[28,0,28] and hd(HIST[0])==[0,28,28]
    cases=[]
    # In each row the history above bit 17 comes from the actually committed cut.
    for name,r,low in [('mid',1,2296),('alias',0,967),('scrub',0,CODES[2]),
                       ('miscorrect',0,975),('stale',2,260344)]:
        d,w,i,j=setup()
        if r==1:
            w[i]=gate(i,10,d,w)[0];d[i]=1
        if r==2:
            d=[1]*200;w=[45 if a else 0 for a in w]
            snapshot=(HIST[1]^1,w[i])
            tx=gate(i,10,d,w);assert tx==(54,0,45)
            w[i]=tx[0];d[i]=2
            current=(HIST[2],w[i])
            assert snapshot!=current and inspect_phase(snapshot[0],True)==(1,1)
        if r==0:
            w[j]=gate(j,10,d,w)[0];d[j]=1
        z=(HIST[r]&~MASK)|low
        state,repair=inspect_phase(z,True)
        assert state==3 and repair==r
        legacy=d[:];legacy[i]=0 if low==2296 else 2 if low==975 else D[low]
        old=gate(i,10,legacy,w) if permit(V,legacy,i) else None
        if r==0:assert loop(V,legacy)=='cycle'
        if r:assert old!=expected(True,3+r)
        d[i]=state
        assert not permit(V,d,i) and all(not permit(V,d,h) for h in V[i])
        d[i]=repair
        allowed=permit(V,d,i)
        if r:
            assert not allowed
            # Advance lagging ports through legal raw transactions to this cut.
            for h in range(200):
                if h==i:continue
                assert permit(V,d,h)
                v=gate(h,10,d,w)
                assert v==expected(bool(w[h]),2+r)
                w[h]=v[0];d[h]=r
        assert permit(V,d,i)
        v=gate(i,10,d,w)
        assert v==expected(True,3+r)
        cases.append(dict(name=name,low=low,physical=z,low_dist=distances(low),joint_dist=hd(z),
            legacy_loop=loop(V,legacy),legacy_gate=old,legacy_decoded=D[low],restored=repair,
            immediately_ready=allowed,after_catchup=v,k_before=3+r))
    bounds=[]
    for r in range(3):
        for u in range(3):
            if r==u:continue
            z=toward(r,u,14);a=toward(r,u,15)
            removed=[inspect_phase(z^(1<<h),True)[1] for h in range(42) if (z^HIST[r])>>h&1]
            assert removed==[r]*14 and inspect_phase(z,True)==(3,3) and inspect_phase(a,True)==(u,u)
            bounds.append(dict(r=r,u=u,mid=z,mask=z^HIST[r],dist=hd(z),delete=removed,
                alias=a,alias_mask=a^HIST[r],alias_dist=hd(a)))
    d,w,i,j=setup();w[i]=45;d[i]=inspect_phase(toward(1,0,15),True)[0]
    assert permit(V,d,i) and gate(i,10,d,w)==(45,0,54)
    bypass=gate(i,10,d,w)
    attacks=[]
    for copies in [1,5]:
        d,w,i,j=setup()
        d=[1]*200
        scale=sum(1<<(6*q) for q in range(copies))
        clean=[45*scale if a else 0 for a in w]
        hits=[(h,6*q+b) for h,m in [(i,27),(i-19,3)] for b in range(6) if m>>b&1
              for q in range(1+copies//2)]
        def attack(skip):
            raw=clean[:]
            for h,(addr,b) in enumerate(hits):
                if h!=skip:raw[addr]^=1<<b
            a=list(map(five,raw)) if copies==5 else raw
            z=gate(i,10,d,a)
            assert z==fastgate(i,d+[3],a+[0],graph(10,10,0)[1])
            return z
        a=attack(-1);minus=[attack(j) for j in range(len(hits))]
        assert a==(45,1,0) and all(x==(54,0,45) for x in minus)
        attacks.append(dict(copies=copies,hits=hits,actual=a,deleted=minus))
    # Audit lost primary evidence for every replacement word, including normalized aliases.
    for r in range(3):
        assert all(inspect_phase((HIST[r]&~MASK)|x,True)[1]==r for x in range(1<<18)
                   if pop(x^CODES[r])<=13)
    # Revalidate the two vote implementations on perturbed mixed cuts.
    R=Random(430109);src=graph(10,10,0)[1];count=0
    for h in range(512):
        d,w,i,j=setup()
        d=[R.randrange(2) for a in w]
        i=R.randrange(200);d[i]=0
        w=[(45 if d[k] else 54) if a else 0 for k,a in enumerate(w)]
        for _ in range(h%24):w[R.randrange(200)]^=1<<R.randrange(6)
        assert gate(i,10,d,w)==fastgate(i,d+[3],w+[0],src)
        count+=1
    return dict(codes=HIST,X=108,Y=111,triangle=[108,111,next(t for t in V[108] if t in V[111])],
        stale=[snapshot[0]&MASK,current[0]&MASK,260344],snapshot=snapshot,live=current,
        cas=snapshot==current,witnesses=cases,boundaries=bounds,alias15_gate=bypass,
        ambiguity_count=2*math.comb(28,14)-1,data=attacks,mixed_crosscheck=count,
        primary_per_center=sum(math.comb(18,h) for h in range(14)))

def cone(L):
    V=phase_graph(L);near,src=graph(L,L,0)
    assert [list(row) for row in near]==V
    d,on,i,j=setup(L);w=on[:]+[0];n=len(d);d.append(3)
    # Flat phase 0, soft midpoint vs permanent tie have identical visible state.
    z=(HIST[0]&~MASK)|2296
    assert inspect_phase(z,True)==(3,0) and inspect_phase(toward(0,1,14),True)==(3,3)
    d[i]=3;dist=distance(V,[i]);k=[3]*n
    def advance(h):
        assert permit(V,d,h)
        assert all(k[q]-k[h] in (0,1) for q in V[h])
        v=fastgate(h,d,w,src)
        assert v==expected(on[h],k[h])
        k[h]+=1;w[h]=v[0];d[h]=(d[h]+1)%3
    R=Random(430300+L)
    order=[h for h in range(n) if h!=i]
    trace=[];reject=0
    while True:
        R.shuffle(order);pre=len(trace)
        for h in order:
            if permit(V,d,h):advance(h);trace.append(h)
            else:reject+=1
        if pre==len(trace):break
    assert all(k[q]-3==max(0,dist[q]-1) for q in range(n))
    hist=Counter(dist);goal=max(k)+2;returned=[]
    d[i]=inspect_phase(z,True)[1]
    while min(k)<goal:
        a=min(k);idx=[h for h in range(n) if k[h]==a];R.shuffle(idx)
        for h in idx:advance(h);returned.append(h)
    return dict(L=L,X=i,soft=z,hard=toward(0,1,14),shells=sorted(hist.items()),
        progress=len(trace),refusals=reject,cone_trace=trace,return_trace=returned,final_k=min(k))

def unsafe_skip():
    L=10;d,on,i,j=setup();w=on[:];k=[3]*200
    V=phase_graph(L);first=None;wrong=None
    for u in range(3):
        for h in range(200):
            if h==i:continue
            assert all(d[q]!=(d[h]+2)%3 for q in V[h] if q!=i)
            if not permit(V,d,h) and first is None:first=[h,k[h],k[i]]
            a=gate(h,L,d,w)
            if a!=expected(on[h],k[h]) and not wrong:wrong=[h,k[h],a,expected(on[h],k[h])]
            w[h]=a[0];k[h]+=1;d[h]=(d[h]+1)%3
    assert permit(V,d,i) and gate(i,L,d,w)==(54,0,45) and first
    return dict(skipped=i,first_violation=first,other_bad=wrong,actual=gate(i,L,d,w),
        required=expected(True,3),true=[k[i],k[j]],decoded=[d[i],d[j]])

def passive(B,s,i,copy):
    _,_,m,b,ch,pred=grid(B)[0][i]
    assert i and (not copy or pred)
    switch=bool(s&pred)!=bool(s&b) if copy else (s&m) in ch
    return s^b if switch else s

def tile_checks():
    exhaustive=[]
    for B in (2,3):
        tab,full,_,_=grid(B)
        rev=[[] for _ in range(full+1)]
        for s in range(full+1):
            for i in range(1,B*B):
                for c in range(1+int(bool(tab[i][-1]))):
                    v=passive(B,s,i,c)
                    if v!=s:rev[v].append(s)
        for k in (1,3):
            tap=touch(B,k)
            good={s for s in range(full+1) if s&tap==(0 if s&1 else tap)}
            todo=list(good)
            while todo:
                for u in rev[todo.pop()]:
                    if u not in good:todo.append(u);good.add(u)
            assert all(can_force(B,s,tap)==(s in good) for s in range(full+1))
            exhaustive.append([B,k,full+1,len(good)])
    rows=[]
    for B,k,b in product(BS,(1,3),(0,1)):
        n=B*B;tab,full,_,_=grid(B);tap=touch(B,k);tip=1<<(n-1)
        S=[b*full,0,b*full,0]
        assert predicate(S,0,tap) and not predicate(S,2,tap)
        bad=[]
        for j in range(4*n):
            v=S[:];v[j//n]^=1<<(j%n)
            if locked(B,v,tap):bad.append(j)
        assert n in bad
        wrong=S[:];wrong[0]^=1;wrong[2]^=tap
        assert predicate(wrong,0,tap) and not locked(B,wrong,tap)
        result=transfer(wrong,0,tip)
        assert result==(b,1)
        assert transfer(S,0,tip)==(1-b,1)
        # Construct one supported prefix (all other sites may be delayed).
        tape=[]
        for i in range(1,n):
            copy=int(bool(tab[i][-1]))
            S[1]=passive(B,S[1],i,copy)
            tape.append([1,i,copy])
        assert S[1]==full and not predicate(S,2,tap)
        S[0]^=tap
        assert predicate(S,2,tap) and not majority_ok(S[0],1-b,n)
        early=transfer(S,2,tip)
        assert early==(1-b,1)
        rows.append(dict(B=B,k=k,input=b,one_hit_locks=bad,Q_tape=tape,
            early_mask=tap,early_output=early,wrong_flips=[1,0,tap,0],wrong_launch=result))
    return dict(passive_graph=exhaustive,attacks=rows)

def summarize(rows,keys,cols):
    buckets=defaultdict(list)
    for r in rows:buckets[tuple(r[k] for k in keys)].append(r)
    table=[]
    for cut,cell in sorted(buckets.items()):
        rec=dict(zip(keys,cut));rec['n']=len(cell)
        rec['failures']=dict(Counter(r['fail'] or 'censored' for r in cell))
        for f in cols:
            a=[r[f] for r in cell]
            rec[f]=mean(a);rec[f+'_se']=stdev(a)/math.sqrt(len(a))
        if 'complete' in cols:
            rec['untraced']=sum(bool(r['first_untraced']) for r in cell)
            rec['source_exposure']=sum(bool(r['first_source']) for r in cell)
            rec['zero_returns']=sum(not r['complete'] for r in cell)
            rec['reject_fraction']=1-rec['attempted']/rec['contacts']
            rec['launch_mismatch']=sum(bool(r['failed_commit']) and r['failed_commit'][1]!=r['failed_commit'][2]
                                      for r in cell)
        else:
            rec['efficiency']=rec['K_pre']/rec['attempts']
            rec['word_alarm']=sum(bool(r['first_bad_data_word']) for r in cell)
            rec['phase_alarm']=sum(bool(r['first_primary_alarm']) for r in cell)
        # Stabilize last-place stdev differences between stdlib releases.
        table.append({k:round(v,10) if isinstance(v,float) else v for k,v in rec.items()})
    return table

def assemble(tt,pp):
    return dict(format='R43.1',port_evidence=evidence(),isolation=[cone(L) for L in LS+(18,22)],
        unsafe=unsafe_skip(),tile_evidence=tile_checks(),tiles=tt,ports=pp,
        tiles_by_environment=summarize(tt[::2],('k','ppm','B'),
            ('life','complete','strict_life','trace_complete','receive','contacts','attempted','attempts')),
        ports_summary=summarize(pp,('mode','ppm','L'),
            ('life','K_pre','K_depth','core_pre','attempts','isolation','repairs','slow')))
def main():
    if not __debug__:raise RuntimeError('Assertions required')
    results=assemble(tile_jobs(),port_jobs())
    payload=(json.dumps(results,separators=(',',':'),sort_keys=True)+'\n').encode()
    (ROOT/'scout_results.json').write_bytes(payload)
    print('scout_results.json',len(payload),hashlib.sha256(payload).hexdigest())

if __name__=='__main__':main()
