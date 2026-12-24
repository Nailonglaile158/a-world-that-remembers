import sys
sys.dont_write_bytecode=True
if not __debug__ or sys.version_info < (3,9):raise RuntimeError('Python 3.9+ without -O required')
import json, math, os, base64, zlib, hashlib, struct
from pathlib import Path
from functools import lru_cache
from random import Random
from collections import Counter,defaultdict
from statistics import mean,stdev
from multiprocessing import get_context
ROOT=Path(__file__).resolve().parent
SIZES=(6,10,14)
def vote(a,b,c):
    if a==b or a==c:return a
    if b==c:return b
    return 5
# e=1 reads as a common absence token. A three-way split (5) blocks.
VOTE=bytes(vote(min(k>>6,4),min((k>>3)&7,4),min(k&7,4)) for k in range(512))
def gate(a,b,c):
    if 5 in (a,b,c):return 8
    s={x for x in (a,b,c) if x!=4}
    return 4 if not s else (next(iter(s)) if len(s)==1 else 8)
GATE=bytes(gate(k>>6,(k>>3)&7,k&7) for k in range(512))
def column(x,B):
    l,c=divmod(x,B)
    return c if l%2==0 else B-1-c

@lru_cache(None)
def layout(B,C):
    assert C in (1,3) and (B>=3 or C==1)
    M=14*B;pred=[];cells=[[] for _ in range(B*B)]
    for x in range(M):
        for y in range(B):
            j=(x-1)%M*B
            pred.append((j+y,j+max(0,y-1),j+min(B-1,y+1)))
            site=[B*column((x+dx)%M,B)+y for dx in ((0,-2,2) if C==3 else (0,))]
            assert len(set(site))==C
            for r,t in enumerate(site):cells[t].append(C*(x*B+y)+r)
    assert all(len(s)==14*C for s in cells)
    return pred,cells

def flips(gen,den,N):
    j=int(math.log1p(-gen())/den)
    while j<N:
        yield j
        j+=1+int(math.log1p(-gen())/den)

def evidence(w,t,j,v):
    # For a quorum report the newest real path on an agreeing pin and, separately,
    # the newest age with two physically renewed pins. Unknown is -1.
    if v>=4:return -1,-1
    a=t[j] if w[j]==v else -1
    b=t[j+1] if w[j+1]==v else -1
    c=t[j+2] if w[j+2]==v else -1
    return max(a,b,c),a if a==b or a==c else b if b==c else -1

def certify(s,B,pr):
    for i in range(0,len(s),B):
        if s[i]<4 and s.count(s[i],i,i+B)==B:return i
    # A full redrive of healthy copies realizes each assignment. At most one
    # bad pin per group in stochastic trials. No repair is sent to the experiment.
    for i in (0,len(s)//2):
        a=s[:]
        for k in range(28*B):
            lo=(i+k*B)%len(a)
            for r in range(lo,lo+B):
                u,v,z=pr[r];x=GATE[a[u]*64+a[v]*8+a[z]]
                if x!=8:a[r]=x^3 if x<4 and r<B else x
            if a[lo]<4 and a.count(a[lo],lo,lo+B)==B:return -1
    raise AssertionError('No constructive restart certificate')

def run(B,b,C=3,ppm=0,seed=0,H=4,pins=None,holes=(),tape=None,until=0,full=False):
    pr,cells=layout(B,C);n=B*B;N=14*n;P=C*N
    flip=Random(seed).random;act=Random(seed+1).random;den=math.log1p(-ppm/1e6)
    # raw read pins and inaccessible backing bytes at a stuck read port
    fixed=dict(pins or {});absent={z for j in holes for z in cells[j]}
    assert not absent.intersection(fixed)
    frozen=set(fixed)|absent;shadow={z:2*b for z in fixed}
    w=bytearray([2*b])*P;tag=[0]*P;mask=bytearray([7])*P
    s=bytearray([2*b])*N;h=[0]*N;double=[0]*N
    def refresh(i):
        j=C*i
        if C==3:
            v=VOTE[w[j]*64+w[j+1]*8+w[j+2]]
            h[i],double[i]=evidence(w,tag,j,v)
        else:
            v=min(4,w[j]);h[i]=double[i]=tag[j]
        s[i]=v
    for z in frozen:
        w[z]=fixed[z] if z in fixed else 2*b+4
        tag[z]=-1;mask[z]=0;refresh(z//C)
    side=K=Ke=K2=0;ep=1;old=b*2;want=old^3;out=[0,0]
    why=loss=loss2=None;first=[0,0,0];at=changed=recover=0
    A=(0,7*n);D=(3*n,10*n);U=(5*n,12*n)
    check=bytearray(N)
    for i in A:check[i:i+n]=bytes([1])*n
    for i in D+U:check[i:i+B]=bytes([1])*B
    half=B//2;bad1=b*2^1;bad2=b*2^2
    def audit():
        nonlocal why,loss,loss2,side,K,Ke,K2,ep,old,want
        j=A[1-side];i=A[side];m=D[side];g=U[side]
        if s.count(old,j,j+B)<=half:why='static_edge';return
        if s.count(old,j,j+n)*2<=n:why='static_plane';return
        if s.count(want,g,g+B)>half:why='premature';return
        for x in D+U:
            if s.count(bad1,x,x+B)>half or s.count(bad2,x,x+B)>half:
                why='alien_marker';return
        if s.count(want,m,m+B)<=half:return
        def source(tt):
            a=ep-1+side
            if tt[j:j+B].count(a)<=half or tt[j:j+n].count(a)*2<=n:return [t,pos,'source']
        def goal(tt):
            if ep not in tt[m:m+B]:return [t,pos,'marker']
            if tt[i:i+B].count(ep)<=half:return [t,pos,'edge']
            if tt[i:i+n].count(ep)*2<=n:return [t,pos,'plane']
        loss=loss or source(h);loss2=loss2 or source(double)
        if s.count(want,i,i+B)<=half:why='delivery_edge';return
        if s.count(want,i,i+n)*2<=n:why='delivery_plane';return
        loss=loss or goal(h);loss2=loss2 or goal(double)
        old=want
        if side:
            first[1]=first[1] or t;out[want>>1]+=1;side=0;ep+=1;want^=3
        else:
            first[0]=first[0] or t;side=1
            if ep>1:
                first[2]=first[2] or t;K+=1
                if not loss:Ke+=1
                if not loss2 and not loss:K2+=1
    pos=t=0;audit()
    anchor=0;track=bool(ppm and tape is None)
    if track:assert all(sum(j in frozen for j in range(i,i+C))<=C//2 for i in range(0,P,C))
    for t in range(1,H+1):
        if why:break
        pos=0
        if ppm or tape is not None:
            dirty=set()
            for f in (flips(flip,den,3*P) if tape is None else tape[t-1][0]):
                z,r=divmod(f,3)
                if z in fixed:shadow[z]^=1<<r;continue
                assert z not in absent
                w[z]^=1<<r;mask[z]&=7^(1<<r);tag[z]=-1;dirty.add(z//C)
            for i in dirty:refresh(i)
            audit()
            if why:break
            if track and (anchor<0 or s[anchor]>=4 or s.count(s[anchor],anchor,anchor+B)!=B):
                anchor=certify(s,B,pr);recover+=anchor<0
        for pos,z in enumerate(range(P) if tape is None else tape[t-1][1],1):
            if tape is None:z=int(act()*P)
            if z in frozen:continue
            i=z//C;a,d,c=pr[i]
            v=GATE[(s[a]<<6)+(s[d]<<3)+s[c]]
            if v==8:continue
            if v==4:v=w[z]|4;l=-1
            else:
                l=h[a]
                if l<0:l=h[d]
                if l<0:l=h[c]
                if i<B:
                    v^=3
                    if l>=0:l+=1
            newmask=7 if l>=0 else 0
            if w[z]==v and tag[z]==l and mask[z]==newmask:continue
            before=s[i];w[z]=v;tag[z]=l;mask[z]=newmask
            refresh(i)
            if before==s[i]:continue
            changed+=1
            if check[i]:
                audit()
                if why or (until and K>=until):break
            if track and (anchor<0 or anchor<=i<anchor+B):
                anchor=certify(s,B,pr);recover+=anchor<0
        at+=pos
        if why or (until and K>=until):break
    for z,l in enumerate(tag):
        if l>=0:assert mask[z]==7 and w[z]==(2*b ^ (3*(l&1)))
    strict2=min([a for a in (loss,loss2) if a],default=None)
    ans=dict(B=B,b=b,C=C,ppm=ppm,seed=seed,H=H,T=t,K=K,Te=loss[0] if loss else t,Ke=Ke,
             T2=strict2[0] if strict2 else t,K2=K2,proof=loss,proof2=strict2,reason=why,
             attempts=at,position=pos,changes=changed,side=side,epoch=ep,outputs=out,first=first,fallback=recover)
    if full:
        backing=w[:]
        for z in shadow:backing[z]=shadow[z]
        ans.update(word=bytes(w),backing=bytes(backing),valid=bytes(mask),labels=struct.pack('<%di'%P,*tag),logical=bytes(s))
    return ans
def both(**kwargs):
    args=dict(kwargs)
    f=args.pop('pins',{})
    u,v=[run(b=b,pins={z:w^(2*b) for z,w in f.items()},full=True,**args) for b in (0,1)]
    for k in u:
        if k in ('word','backing','logical'):
            assert u[k].translate(bytes((i^2 if i<4 or k!='logical' else i) for i in range(256)))==v[k],k
        elif k=='outputs':assert u[k]==v[k][::-1]
        elif k!='b':assert u[k]==v[k],(k,u[k],v[k],args.get('seed'))
    return u,v

def scan(job):
    B,mode,z=job;P=42*B*B
    cells=layout(B,3)[1]
    if mode<4:pins={z:(0,3,1,2)[mode]}
    else:pins={v:0 for v in cells[z]} if mode==4 else {}
    holes=[z] if mode==5 else []
    # All addresses for both inputs; fully serial schedules.
    u,v=both(B=B,pins=pins,holes=holes,tape=[([],range(P))]*4)
    assert u['K']==u['Ke']==u['K2']==3 and not u['reason']
    return [B,mode,z,u['K'],u['Ke'],u['changes'],hashlib.sha256(u['word']+u['valid']+u['labels']).hexdigest()]

def scan_jobs():
    return [(B,k,z) for B in SIZES for k in range(6) for z in range((42 if k<4 else 1)*B*B)]
def parallel(fn,jobs,chunks=1):
    with get_context('spawn').Pool(min(os.cpu_count() or 1,10)) as pool:
        return list(pool.imap(fn,jobs,chunksize=chunks))

def small():
    B=3;N=14*B*B;pr,_=layout(B,3);q=[bytes(N)];seen=set(q)
    edges=aligned=0
    for s in q:
        enabled=0
        for i,(a,b,c) in enumerate(pr):
            if s[a]!=s[b] or s[a]!=s[c]:continue
            if s[i]==s[a]^(3 if i<B else 0):
                aligned+=1;continue
            enabled+=1
            u=s[:i]+bytes([s[i]^3])+s[i+1:]
            if u not in seen:seen.add(u);q.append(u)
        assert enabled
        edges+=enabled
    return dict(B=B,states=len(q),edges=edges,align=aligned,absorbing=0,
                microstates=len(q)*4**N,microedges=(edges*9+aligned*3)*4**(N-1))

def strips(B):
    pr,_=layout(B,3);N=14*B*B
    result=[]
    for width in range(1,B):
        for lo in range(B-width+1):
            ids=[x*B+y for x in range(14*B) for y in range(lo,lo+width)]
            for excitation in (0,1):
                for assist in (-1,0,1,2,3):
                    s=bytearray(N);w=bytearray(3*N)
                    bad=3*lo if assist>=0 else -1
                    if bad>=0:w[bad]=assist
                    if excitation:
                        for i in ids[:width]:
                            for j in range(3*i,3*i+3):
                                if j!=bad:w[j]=3
                            s[i]=3
                    for i in (range(B,N) if excitation else ids):
                        a,d,c=pr[i];v=GATE[s[a]*64+s[d]*8+s[c]]
                        if v==8:continue
                        v^=3 if i<B else 0
                        for j in range(3*i,3*i+3):
                            if j!=bad:w[j]=v
                        s[i]=VOTE[w[3*i]*64+w[3*i+1]*8+w[3*i+2]]
                    sizes=[s.count(3,k*B,k*B+B) for k in range(B+1)]
                    assert sizes==[max(0,width-k*(1 if lo==0 or lo+width==B else 2)) for k in range(B+1)]
                    assert not any(s[B*B:])
                    for i in (range(B,N) if excitation else ids):
                        a,d,c=pr[i];v=GATE[s[a]*64+s[d]*8+s[c]]
                        if v!=8:assert s[i]==(v^(3 if i<B else 0))
            result.append([width,lo,sizes,sum(z>0 for z in sizes)])
    return result

def attack(B):
    n=B*B;N=14*n;P=3*N;cells=layout(B,3)[1]
    data=[]
    for case in ('old','cells','split','baseline','all'):
        if case=='old':f={0:0,1:0}
        if case=='cells':f={z:0 for j in [0,B] for z in cells[j]}
        if case=='split':f={0:0,1:1}
        if case=='baseline':f={0:0}
        if case=='all':f={0:0,1:0,2:0}
        C=1 if case=='baseline' else 3
        pr=layout(B,C)[0]
        # cells also freeze replicas elsewhere. From an initial old word, the
        # unfrozen replica(s) still change only as directed by their own parents.
        u,v=both(B=B,C=C,pins=f,tape=[([],range(C*N))]*4)
        assert u['Ke']==u['K']==0 and not u['reason']
        s=u['logical'];w=u['word']
        for i,(a,d,c) in enumerate(pr):
            k=GATE[(s[a]<<6)+(s[d]<<3)+s[c]]
            if k==8:continue
            assert k<4
            for z in range(C*i,C*i+C):
                if z not in f:assert w[z]==k^(3 if i<B else 0)
        data.append([case,sorted(f.items()),u['changes'],s.count(3),True])
    recovered=[]
    for f in ({0:0},{1:0},{1:1},{z:0 for z in cells[0]},{z:0 for z in cells[B]}):
        u,v=both(B=B,pins=f,tape=[([],range(P))]*4)
        assert u['Ke']==3
        recovered.append([sorted(f),u['Ke']])
    # History probe at the tie before the first western detector activation.
    end=3*(3*n+B//2)+1
    probes=[]
    for bad in (0,1):
        flips2=[3*z+1 for z in range(3*(B//2))] if bad else []
        tape=[([],range(end)),(flips2,[]),(flips2,[end]),([],range(end+1,P)),([],range(P))]
        u,v=both(B=B,tape=tape,H=5)
        assert u['K']==1 and u['Ke']==1-bad
        if bad:assert u['proof']==[3,1,'edge'] and u['word']==word
        else:word=u['word']
        probes.append([bad,u['K'],u['Ke'],u['proof'],hashlib.sha256(u['word']).hexdigest()])
    # First lap two fresh pins. Second lap just one: majority uses a stale pin.
    tape=[([],[3*i+r for i in range(N) for r in (0,1)]),([],range(0,P,3))]
    u,v=both(B=B,H=2,tape=tape)
    assert u['K']==u['Ke']==1 and u['K2']==0
    stale=[u[k] for k in ('K','Ke','K2','proof2')]
    # First static tie, fresh initial state, each affected group needs two hits.
    bits=[3*(3*(7*n+y)+r)+1 for y in range(B//2) for r in (0,1)]
    for j in range(-1,len(bits)):
        u,v=both(B=B,H=1,tape=[([x for k,x in enumerate(bits) if j!=k],[])])
        assert (u['reason']=='static_edge')==(j==-1)
    return dict(B=B,stops=data,deleted=recovered,probe=probes,stale=stale,static=bits)

def shuffled(job):
    B,typ,z=job;seed=4910000000+B*1000000+typ*100000+z*2
    _,cells=layout(B,3);N=14*B*B
    if typ<=3:pins={z:(0,3,1,2)[typ]}
    else:pins={j:0 for j in cells[z]} if typ==4 else {}
    u,v=both(B=B,H=2600,seed=seed,until=3,pins=pins,holes=([z] if typ==5 else []))
    assert u['Ke']==3 and not u['reason']
    return [B,typ,z,seed,u['T'],u['Ke'],u['K2'],u['proof2']]

def shuffled_jobs():
    for B in SIZES:
        for typ in range(6):
            if typ<4:ids=(0,3*(B-1)+1,3*(7*B*B)+2,3*(14*B*B-1),3*(3*B*B+B//2)+1)
            else:ids=(0,B-1,B*(B-1),B*B-1,(B*B+B)//2)
            for j in ids:yield B,typ,j

def mixed(B,rep):
    # All three defects. Plus a concentrated erasure/lock collision.
    P=42*B*B;seed=4920000000+B*10000+rep*2
    rng=Random(seed);cells=layout(B,3)[1]
    y=rep%B
    if rep<4:
        hole=B if rep<2 else 2*B;lock=0
    else:
        hole=rng.randrange(B*B);lock=rng.randrange(P)
        while lock in cells[hole]:lock=rng.randrange(P)
    blocked=set(cells[hole])|{lock}
    eligible=[i for i in range(P) if i not in blocked]
    plan=[]
    for k in range(3):
        plan.append(([rng.choice(eligible)*3+rng.randrange(3)],[rng.randrange(P) for _ in range(P)]))
    for k in range(6):
        seq=[]
        for x in range(14*B):
            z=list(range(x*B*3,(x+1)*B*3));rng.shuffle(z);seq.extend(z)
        plan.append(([],seq))
    u,v=both(B=B,H=len(plan),pins={lock:0},holes=[hole],tape=plan)
    s=u['logical'];w=u['word']
    enabled=0
    for i,(a,d,c) in enumerate(layout(B,3)[0]):
        word=GATE[s[a]*64+s[d]*8+s[c]]
        if word==8:continue
        for j in range(3*i,3*i+3):
            if j in blocked:continue
            expected=w[j]|4 if word==4 else word^(3 if i<B else 0)
            enabled+=expected!=w[j]
    return dict(B=B,rep=rep,enabled=enabled,seed=seed,pin=lock,hole=hole,bits=[t[0][0] for t in plan[:3]],K=u['K'],Ke=u['Ke'],K2=u['K2'],reason=u['reason'],loss=u['proof'])

def red():
    return dict(small=small(),strips={b:strips(b) for b in SIZES},attacks=[attack(b) for b in SIZES],
                shuffled=parallel(shuffled,list(shuffled_jobs())),mixed=parallel(mixed_job,[(b,r) for b in SIZES for r in range(48)]))
def mixed_job(j):return mixed(*j)

def pack(w):return base64.b64encode(zlib.compress(w,6)).decode('ascii')
def un(w):return zlib.decompress(base64.b64decode(w))
def sample(job):
    mode,B,p,r,H=job
    seed=4900000000000+B*10**9+p*10000+r*2
    C=1 if mode=='spatial' else 3
    # Both three-pin conditions use common streams. Baseline has a different seed.
    if C==1:seed+=10**12
    a,b=both(B=B,C=C,ppm=p,seed=seed,H=H,pins={0:0} if mode=='pin0' else {})
    if not p:assert a['Ke'] and not a['reason'] and not a['proof']
    for row in (a,b):
        for k in ('word','backing','valid','labels','logical'):row[k]=pack(row[k])
    a.update(mode=mode,rep=r,mirror=b)
    return a

def pilot_job(job):
    mode,B,p,r,H=job
    try:
        a=sample(job)
        return [mode,B,p,r,a['Te'],a['Ke'],a['K2'],a['reason'],a['fallback']]
    except AssertionError as exc:
        return [mode,B,p,r,str(exc)]
def pilot():
    return parallel(pilot_job,[(mode,B,p,r,900) for p in (36000,42000,48000,54000) for B in SIZES for mode in ('triple','pin0') for r in (900,901)])

def diagonal_cut(B):
    N=14*B*B;pr,cells=layout(B,3)
    tests=[]
    for pin,hole in ((True,True),(False,True),(True,False)):
        u,_=both(B=B,pins={0:0} if pin else {},holes=[B] if hole else [],tape=[([],range(3*N))]*4)
        assert u['Ke']==(0 if pin and hole else 3)
        if pin and hole:
            s=u['logical'];w=u['word'];assert s[0]==5
            for i,(a,b,c) in enumerate(pr):
                v=GATE[s[a]*64+s[b]*8+s[c]]
                if v==8:continue
                for z in range(3*i,3*i+3):
                    if z and z not in cells[B]:assert w[z]==v^(3 if i<B else 0)
        tests.append([pin,hole,u['Ke'],u['changes']])
    return tests

def distribution(rows):
    gs=defaultdict(list)
    for row in rows:
        m=row['mirror']
        for key in ('word','backing','valid','labels','logical'):
            a,b=un(row[key]),un(m[key])
            if key in ('word','backing'):assert a==bytes(x^2 for x in b)
            elif key=='logical':assert a==bytes(x^2 if x<4 else x for x in b)
            else:assert a==b
        assert all(row[k]==m[k] for k in ('T','K','Te','Ke','T2','K2','reason','proof','proof2','position','attempts'))
        gs[row['mode'],row['ppm'],row['B']].append(row)
    out=[];interval=[]
    for (mode,p,B),g in sorted(gs.items()):
        g.sort(key=lambda x:x['rep'])
        n=len(g)
        assert n==64 and [x['rep'] for x in g]==list(range(64))
        rec=dict(mode=mode,ppm=p,B=B,n=n,H=g[0]['H'],fallback=sum(a['fallback'] for a in g))
        for k in ('T','K','Te','Ke','T2','K2'):
            a=[r[k] for r in g];rec[k]=[mean(a),stdev(a)/n**.5]
        for k,f in (('K',None),('Ke','proof'),('K2','proof2')):
            reasons=Counter('tag_'+r[f][2] if f and r[f] else r['reason'] or 'H' for r in g)
            rec[k+'_ledger']=dict(zero=sum(not r[k] for r in g),censored=reasons['H'],causes=reasons)
        out.append(rec)
        if B==14:continue
        right=sorted(gs[mode,p,B+4],key=lambda x:x['rep'])
        seed=490000000+10000000*('spatial','triple','pin0').index(mode)+100*p+B
        rnd=Random(seed).random
        rr=dict(mode=mode,ppm=p,L=B,R=B+4,seed=seed)
        keys=('Te','Ke','T2','K2')
        L,R=[[(r['Te'],r['Ke'],r['T2'],r['K2']) for r in arr] for arr in (g,right)]
        ds=[[] for key in keys]
        for j in range(20000):
            a=b=c=d=0
            for k in range(n):
                x=L[int(n*rnd())];y=R[int(n*rnd())]
                a+=y[0]-x[0];b+=y[1]-x[1];c+=y[2]-x[2];d+=y[3]-x[3]
            for z,v in zip(ds,(a,b,c,d)):z.append(v/n)
        for k,z in zip(keys,ds):
            z.sort()
            rr[k]=[mean(a[k] for a in right)-mean(a[k] for a in g),z[499],z[19499]]
        interval.append(rr)
    return out,interval
RATES=(0,40000,42000,46000)
def jobs():
    return [(mode,B,p,r,800 if p==0 else 3072) for r in range(64) for B in (14,10,6)
            for p in RATES for mode in ('triple','pin0','spatial')]

def collect():
    todo=jobs()
    cache=ROOT/'tracks.part'
    seen={}
    if cache.exists():
        for line in cache.read_text().splitlines():
            a=json.loads(line)
            k=tuple(a[t] for t in ('mode','B','ppm','rep','H'))
            assert k in todo and k not in seen
            seen[k]=a
    if len(seen)==len(todo):return [seen[j] for j in todo]
    with get_context('spawn').Pool(min(10,os.cpu_count() or 1)) as pool,cache.open('a') as f:
        for a in pool.imap_unordered(sample,[j for j in todo if j not in seen]):
            k=tuple(a[t] for t in ('mode','B','ppm','rep','H'));seen[k]=a
            f.write(json.dumps(a,separators=(',',':'))+'\n');f.flush()
            if len(seen)%96==0:print('paired',len(seen),flush=True)
    return [seen[j] for j in todo]

def threshold_test(B,r,q,rule,wide=False):
    # Binary logical orientation, two valid words. No age or oracle in the gate.
    assert B>=4*r+1 and r+1<=q<=2*r+1
    N=14*B*B
    w=bytearray(N);f=set()
    if q==r+1:
        width=B//2+1 if wide else 2*r
        domain=[i for i in range(N) if i%B<width]
    else:
        width=B
        f=set(range(2*r))|set(range(B-2*r,B))
        domain=[i for i in range(N) if i not in f]
    def fire(i):
        y=i%B;start=(i-y-B)%N
        left=start+max(0,y-r);right=start+min(B,y+r+1)
        d=right-left
        need=q if d==2*r+1 else (d//2+1 if rule=='weak' else d)
        votes=w.count(1,left,right)
        v=1 if votes>=need else (0 if d-votes>=need else None)
        return w[i] if v is None else v^(i<B)
    history=[]
    for k in range(4):
        for i in domain:w[i]=fire(i)
        history.append([w.count(1),w.count(1,0,B),w.count(1,7*B*B,7*B*B+B)])
        if q==r+1:assert w.count(1)==len(domain)*((k+1)%2)
    if q>r+1:
        assert all(fire(i)==w[i] for i in domain) and not any(w[B*B:])
    return [B,r,q,rule,width,sorted(f),history]

def threshold_suite():
    return [threshold_test(B,r,q,rule,wide)
            for B in (6,10,14,18) for r in range(1,5) if 4*r<B
            for q in range(r+1,2*r+2) for rule in ('weak','all')
            for wide in ((False,True) if q==r+1 else (False,))]

def finish(positions,red_data,pilot_data,rows):
    assert [tuple(a[:3]) for a in positions]==scan_jobs() and len(positions)==56440
    assert all(a[3]==a[4]==3 for a in positions)
    assert len(red_data['shuffled'])==90 and all(a[5]==3 for a in red_data['shuffled'])
    assert all((x['Ke']==0)==(x['enabled']==0) for x in red_data['mixed'])
    red_data['strips']={str(k):v for k,v in red_data['strips'].items()}
    red_data['cross']={B:diagonal_cut(B) for B in SIZES}
    red_data['threshold']=threshold_suite()
    red_data['positions']=positions
    table,ci=distribution(rows)
    assert len(rows)==2304
    data=dict(config=dict(B=SIZES,ppm=RATES,bootstrap=20000,quantiles=[499,19499],pairs=len(rows),
                rep=[0,63],codec='base64(zlib(bytes)); labels int32 LE',mode_order=['spatial','triple','pin0']),
              audit=red_data,calibration=pilot_data,table=table,intervals=ci,rows=rows)
    (ROOT/'scout_results.json').write_text(json.dumps(data,sort_keys=True,separators=(',',':'))+'\n',encoding='utf8')
    if (ROOT/'tracks.part').exists():(ROOT/'tracks.part').unlink()
    print('OK',len(positions),len(rows))

if __name__=='__main__':
    assert not (ROOT/'tracks.part').exists(), 'Run in a directory without partial data'
    positions=parallel(scan,scan_jobs(),32)
    red_data=red()
    for B in SIZES:diagonal_cut(B)
    calibration=pilot()
    finish(positions,red_data,calibration,collect())
