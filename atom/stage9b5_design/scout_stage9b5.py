import sys
sys.dont_write_bytecode=True
assert __debug__ and sys.version_info >= (3,9)
import math, json, hashlib, os, zlib, base64
from pathlib import Path
from functools import lru_cache
from random import Random
from collections import Counter, defaultdict
from statistics import mean, stdev
from multiprocessing import get_context
ROOT=Path(__file__).resolve().parent
LAY=14
@lru_cache(None)
def layout(B):
    # Unfolded memory addresses only. Both endpoint bends are on-site.
    M=LAY*B; pr=[]; xy=[]
    for x in range(M):
        layer,c=divmod(x,B)
        col=c if layer%2==0 else B-1-c
        for y in range(B):
            a=(x-1 if x else M-1)*B
            pr.append((a+y,a+max(0,y-1),a+min(B-1,y+1)))
            xy.append(col*B+y)
    for i,p in enumerate(pr):
        for j in p:
            assert abs(xy[i]//B-xy[j]//B)<=1 and abs(xy[i]%B-xy[j]%B)<=1
    return pr,xy

# Gate truth table over three local words. Duplicate own lane at clipped sides.
def gate(a,b,c):
    s={w for w in (a,b,c) if w<4}
    return 4 if not s else (next(iter(s)) if len(s)==1 else 8)
LUT=bytes(gate(k>>6,(k>>3)&7,k&7) for k in range(512))
def local(w,i,pr,B):
    a,b,c=pr[i];v=LUT[w[a]*64+w[b]*8+w[c]]
    if v==8:return w[i]
    if v==4:return w[i]|4
    return v^3 if i<B else v

def fault_positions(random,den,N):
    j=int(math.log1p(-random())/den)
    while j<N:
        yield j
        j+=1+int(math.log1p(-random())/den)

def seed_for(B,p,r):return 470000000000+B*10**9+p*10000+r*2

def trial(job,holes=(),script=None,limit=0):
    B,ppm,rep,b,H=job
    pr,xy=layout(B);n=B*B;N=LAY*n
    seed=seed_for(B,ppm,rep)
    flip=Random(seed).random;act=Random(seed+1).random
    den=math.log1p(-ppm/1e6)
    w=bytearray([2*b])*N
    tag=[0]*N;live=bytearray([7])*N
    blocked=set()
    if holes:
        blocked={i for i,j in enumerate(xy) if j in holes}
        for i in blocked:w[i]|=4;tag[i]=-1;live[i]=0
    half=B//2
    # Monitor banks and delayed cross sections; these lists never enter a gate.
    banks=(0,7*n);marks=(3*n,10*n)
    area=bytearray(N)
    for i in banks:area[i:i+n]=bytes([1])*n
    guards=(5*n,12*n)
    for i in marks+guards:area[i:i+B]=bytes([2])*B
    out=[0,0];k=ke=at=side=0;epoch=1;loss=why=None
    first=[None]*3;changes=0
    stop=2*b;target=stop^3
    def audit():
        nonlocal stop,target,epoch,side,why,loss,k,ke
        j=banks[1-side];m=marks[side];i=banks[side]
        if w.count(stop,j,j+B)<=half:why='static_edge';return
        if 2*w.count(stop,j,j+n)<=n:why='static_plane';return
        g=guards[side]
        if w.count(target,g,g+B)>half:why='premature';return
        for r in marks+guards:
            if w.count(2*b^1,r,r+B)>half or w.count(2*b^2,r,r+B)>half:
                why='alien_marker';return
        if w.count(target,m,m+B)<=half:return
        if not loss and (tag[j:j+B].count(epoch-1+side)<=half or
                         2*tag[j:j+n].count(epoch-1+side)<=n):
            loss=[t,pos,'source']
        if w.count(target,i,i+B)<=half:why='delivery_edge';return
        if 2*w.count(target,i,i+n)<=n:why='delivery_plane';return
        if not loss:
            if epoch not in tag[m:m+B]:loss=[t,pos,'marker']
            elif tag[i:i+B].count(epoch)<=half:loss=[t,pos,'edge']
            elif 2*tag[i:i+n].count(epoch)<=n:loss=[t,pos,'plane']
        if side:
            first[1]=first[1] or t;out[target>>1]+=1
            epoch+=1;side=0;stop=target;target^=3
        else:
            first[0]=first[0] or t
            if epoch>1:
                first[2]=first[2] or t;k+=1
                if not loss:ke+=1
            side=1;stop=target
    # Online sufficient reachability certificate for the stochastic run.
    # Track one uniform active column. Look for another only when lost.
    anchor=0;fallback=0
    def certify():
        nonlocal anchor,fallback
        if w[anchor]<4 and w.count(w[anchor],anchor,anchor+B)==B:return
        for j in range(0,N,B):
            if w[j]<4 and w.count(w[j],j,j+B)==B:
                anchor=j;return
        fallback+=1
        if not find_route(w,pr,B):raise AssertionError(('reach',job,t,pos,w.hex()))
    pos=t=0
    if holes:audit()
    for t in range(1,H+1):
        if why:break
        pos=0
        if ppm or script is not None:
            for f in (fault_positions(flip,den,3*N) if script is None else script[t-1][0]):
                i,u=divmod(f,3)
                w[i]^=1<<u;live[i]&=7^(1<<u);tag[i]=-1
            audit()
            if why:break
            if not holes:certify()
        actions=range(N) if script is None else script[t-1][1]
        for pos,z in enumerate(actions,1):
            i=int(act()*N) if script is None else z
            at+=1
            if blocked and i in blocked:continue
            a,d,c=pr[i]
            v=LUT[(w[a]<<6)+(w[d]<<3)+w[c]]
            if v==8:continue
            old=w[i]
            if v<4:
                if i<B:v^=3
                w[i]=v
                # Real transmission, including a re-drive of an identical word.
                h=tag[a]
                if h<0:h=tag[d]
                if h<0:h=tag[c]
                h=h+1 if h>=0 and i<B else h
                tag[i]=h;live[i]=7 if h>=0 else 0
            else:
                v=old|4;w[i]=v;tag[i]=-1;live[i]=0
            if old==v:continue
            changes+=1
            if area[i]:
                audit()
                if why or (limit and k>=limit):break
            if (ppm or script is not None) and not holes and anchor<=i<anchor+B:certify()
        if why or (limit and k>=limit):break
    for i,h in enumerate(tag):
        if h>=0:assert w[i]==(2*b ^ (3*(h&1))) and live[i]==7
    return dict(B=B,ppm=ppm,rep=rep,b=b,H=H,seed=seed,T=t,K=k,Te=loss[0] if loss else t,
        Ke=ke,reason=why,proof_loss=loss,position=pos,attempts=at,changes=changes,first=first,
        outputs=out,side=side,epoch=epoch,recovery_checks=fallback,
        state=w.hex(),tags=live.hex(),lineage=hashlib.sha256(str(tag).encode()).hexdigest())

def find_route(w,pr,B):
    # Offline only. Exhibit an actual finite serial path to a uniform driver.
    for j in (0,len(w)//2):
        s=w[:]
        for k in range(2*len(w)//B):
            a=(j+k*B)%len(w)
            for i in range(a,a+B):s[i]=local(s,i,pr,B)
            if s[a]<4 and s.count(s[a],a,a+B)==B:return True
    return False

def packed(r):
    return base64.b64encode(zlib.compress(bytes.fromhex(r),6)).decode()

def pair(job):
    B,p,r,H,mode=job
    def one(b):
        if mode=='spatial':return trial((B,p,r,b,H))
        return retry_trial((B,p,r,b,mode,H))
    u=one(0);v=one(1)
    for key in u:
        if key=='state':
            assert bytes.fromhex(u[key]).translate(bytes(i^2 for i in range(256)))==bytes.fromhex(v[key])
        elif key=='outputs':assert u[key]==v[key][::-1]
        elif key not in ('detail','b'):assert u[key]==v[key],(job,key,u[key],v[key])
    for a in (u,v):
        for key in ('state','tags'):a[key]=packed(a[key])
    u.update(mode=mode,mirror={key:v[key] for key in ('b','state','tags','lineage','outputs','T','K','Te','Ke','reason','proof_loss')})
    if not p:assert u['K'] and not u['reason'] and not u['proof_loss']
    return u

# Frozen comparison gate and its original observation contract; self-contained.
@lru_cache(None)
def board(B):
    assert B>=2
    n=B*B
    pred=[];voters=[];clients=[[] for _ in range(6*n)]
    for i in range(6*n):
        a,s=divmod(i,n);c,y=divmod(s,B)
        # layer 0 reads layer 5 at the very same west face
        base=(i-y-B) if a or c else 6*n-B
        pred.append(tuple(base+h for h in (y,y-1,y+1) if 0<=h<B))
        v=[a*n+k*B+h for k in (c-1,c,c+1) if 0<=k<B
           for h in (y-1,y,y+1) if 0<=h<B]
        if not len(v)%2:v.append((a^1)*n+(B-1-c)*B+y)
        assert len(v) in (5,7,9)
        voters.append(tuple(v))
        for j in v:clients[j].append(i)
    return pred,voters,clients

PAR=(0,1,1,0)
def strong(c):
    if c[0]>=21:return 0
    if c[1]>=21:return 1
    if c[2]>=21:return 2
    if c[3]>=21:return 3
    return 4
def proposal(i,B,pr,signal,c):
    p=pr[i];a=signal[p[0]]
    if a==4 or a!=signal[p[1]] or (len(p)>2 and a!=signal[p[2]]):return 4
    if c[a]+c[a^3]<21:return 4
    return a^3 if i<B else a

def port_counts(raw):
    return [[raw[i:i+25].count(x) for x in range(4)] for i in range(0,len(raw),25)]

def retry_trial(job,tape=None):
    B,ppm,rep,b,mode,H=job
    assert mode=='retry'
    rescue=mode=='retry'
    n=B*B;M=6*n;N=25*M
    seed=570000000000+B*10**9+ppm*10000+rep*2
    noise=Random(seed).random;act=Random(seed+1).random;den=math.log1p(-ppm/1e6)
    pr=board(B)[0]
    raw=bytearray([2*b])*N
    cnt=port_counts(raw)
    sig=[2*b]*M
    # Observers. stamp=-1 means no intact two-field causal token.
    height=[0]*M;stamp=[0]*N;valid=bytearray([3])*N
    certified=[25]*M;next_cert=[0]*M
    broken=set();peak=0
    out=[0,0];tx=rx=K=Ke=0
    pending=[0,0];first=[0,0,0];changes=repairs=updates=attempts=0
    revoked=0;miss=reason=detail=None
    # Aggregate observer tracks the actual complete-symbol support on a plane.
    def audit(i,why):
        nonlocal reason,detail,miss,tx,rx,K,Ke,updates
        s=sig[i]
        if s==4:return
        h=height[i];old=(b*2)^(3*(h&1))
        if s!=old:
            if s!=old^3 or any(height[j]+int(i<B)!=h+1 for j in pr[i]):
                reason='wrong_epoch';detail=[i,h,s,why];return
            height[i]=h+1;updates+=1
            certified[i]=next_cert[i];next_cert[i]=0
            if not miss and certified[i]<13:miss=[t,pos,i,'release',certified[i]]
            edge=0 if i<B else (1 if 3*n<=i<3*n+B else -1)
            if edge>=0:
                j=3*n if not edge else 0
                level=h if not edge else h+1
                v=2*b^(3*(level&1))
                if (rx if not edge else tx)!=level or h!=(tx if not edge else rx):
                    reason='order';detail=[i,h,tx,rx];return
                if any(height[r]!=level for r in range(j,j+n)) or sum(cnt[r][v] for r in range(j,j+n))*2<=25*n:
                    reason='delivery';detail=[i,h];return
                if not miss and sum(certified[j:j+n])*2<=25*n:miss=[t,pos,i,'plane']
                pending[edge]+=1
                if pending[edge]==B:
                    pending[edge]=0
                    base=3*n if edge else 0
                    if sum(cnt[r][s] for r in range(base,base+B))*2<=25*B:
                        reason='edge';detail=[i,h];return
                    if not miss and sum(certified[base:base+B])*2<=25*B:miss=[t,pos,i,'edge']
                    if edge:
                        first[1]=first[1] or t;rx+=1;out[s>>1]+=1
                    else:
                        first[0]=first[0] or t;tx+=1
                        if tx>1:
                            first[2]=first[2] or t;K+=1
                            if not miss:Ke+=1
    # Latest genuine local generation is attached only to a physical
    # re-transmission from intact upstream quorums, never to random flips.
    for t in range(1,H+1):
        pos=0
        if ppm or tape is not None:
            dirty=set()
            for loc in (fault_positions(noise,den,2*N) if tape is None else tape[t-1][0]):
                z=loc>>1;i=z//25;bit=1<<(loc&1)
                old=raw[z];now=old^bit;raw[z]=now;cnt[i][old]-=1;cnt[i][now]+=1
                dirty.add(i)
                valid[z]&=3^bit
                if stamp[z]==height[i]:certified[i]-=1
                elif stamp[z]==height[i]+1:next_cert[i]-=1
                stamp[z]=-1
            changed=[];wrong=[]
            for i in sorted(dirty):
                c=cnt[i];q=strong(c)
                if c[2*b]+c[(2*b)^3]<21:wrong.append(i)
                if sig[i]!=q:
                    if q==4:revoked+=1;broken.add(i)
                    else:broken.discard(i)
                    sig[i]=q;changed.append(i)
            if wrong:
                i=wrong[0];reason='split' if cnt[i][2*b]+cnt[i][2*b^3]>4 else 'alien'
                detail=[i,cnt[i][:],len(wrong)];break
            peak=max(peak,len(broken))
            assert peak<5*B-1
            for i in changed:
                audit(i,'batch')
                if reason:break
            if reason:break
            for a in (0,3*n):
                h=height[a]
                if all(height[j]==h for j in range(a+1,a+n)):
                    if sum(cnt[j][2*b^(3*(h&1))] for j in range(a,a+n))*2<=25*n:
                        reason='rest';detail=[a,h];break
            if reason:break
        for pos in range(1,N+1):
            z=int(act()*N) if tape is None else tape[t-1][1][pos-1]
            i=z//25;attempts+=1
            p=pr[i];u=sig[p[0]]
            local=u==4 or sig[p[1]]!=u or (len(p)==3 and sig[p[2]]!=u)
            c=cnt[i]
            if local:
                if not rescue or sig[i]!=4:continue
                v=weak(c)
                if v==4:continue
            else:
                if c[u]+c[u^3]<21:continue
                v=u^3 if i<B else u
            old=raw[z]
            # No-op if the very same value is already present. An intact
            # identical re-write may still have to renew the observer's stamp.
            if old!=v:
                assert v==(weak(c) if local else proposal(i,B,pr,sig,c))
                raw[z]=v;c[old]-=1;c[v]+=1
            # Only observer bookkeeping below; a physical rewrite already occurred.
            if local:
                generation=height[i]+int(v!=(2*b^(3*(height[i]&1))))
            else:generation=height[p[0]]+int(i<B)
            if old==v and stamp[z]==generation:continue
            if (not local and any(height[j]+int(i<B)!=generation for j in p)) or generation not in (height[i],height[i]+1):
                reason='read_order';detail=[i,generation,height[i]];break
            if v!=2*b^(3*(generation&1)):
                reason='write';detail=[i,generation,v];break
            if local:
                backed=(certified[i] if generation==height[i] else next_cert[i])>=9
            else:backed=all(certified[j]>=13 for j in p)
            if stamp[z]==height[i]:certified[i]-=1
            elif stamp[z]==height[i]+1:next_cert[i]-=1
            stamp[z]=generation if backed else -1;valid[z]=3 if backed else 0
            if backed:
                if generation==height[i]:certified[i]+=1
                else:next_cert[i]+=1
            if old!=v:
                changes+=1;repairs+=int(PAR[old]!=PAR[v])
                s=strong(c)
                if s!=sig[i]:
                    sig[i]=s
                    if s!=4:broken.discard(i)
                    audit(i,'action')
                    if reason:break
        if reason:break
    assert cnt==port_counts(raw) and sig==list(map(strong,cnt))
    for i in range(M):
        assert stamp[25*i:25*i+25].count(height[i])==certified[i]
        assert stamp[25*i:25*i+25].count(height[i]+1)==next_cert[i]
    if not ppm and tape is None:assert not reason and not miss and K
    return dict(B=B,ppm=ppm,rep=rep,b=b,mode=mode,H=H,seed=seed,T=t,K=K,Te=miss[0] if miss else t,
        Ke=Ke,reason=reason,position=pos,detail=detail,proof_loss=miss,outputs=out,
        first=first,attempts=attempts,updates=updates,heals=repairs,changes=changes,
        peak=peak,revocations=revoked,partial=pending,launch=tx,receive=rx,progress=[min(height),max(height)],
        state=raw.hex(),tags=valid.hex(),lineage=hashlib.sha256(str(stamp).encode()).hexdigest())

def weak(c):
    # Only ever called on absence of strong forward input and local strong word.
    for k,n in enumerate(c):
        if n>=17 and n+c[k^3]>=21:return k
    return 4

SIZES=(6,10,14)
RATES=(0,17000,19000,21000)
REPS=80
def sample():
    jobs=[(B,p,r,4608 if p else 1300,mode) for r in range(100,100+REPS)
          for B in reversed(SIZES) for p in RATES for mode in ('spatial','retry')
          if mode=='spatial' or p==19000]
    with get_context('spawn').Pool(min(9,os.cpu_count() or 1)) as pool:
        out=[]
        for a in pool.imap_unordered(pair,jobs):
            out.append(a)
            if len(out)%60==0:print('environments',len(out),flush=True)
    return sorted(out,key=lambda x:(x['mode'],x['B'],x['ppm'],x['rep']))

def bands(B):
    # Actual asynchronous firing until a fixed point. Only proof/test drivers use order.
    pr,_=layout(B);N=LAY*B*B
    result=[]
    for width in range(1,B):
        for lo in range(B+1-width):
            for b in (0,1):
                w=bytearray([2*b])*N
                ids=[x*B+y for x in range(14*B) for y in range(lo,lo+width)]
                for i in ids:w[i]=local(w,i,pr,B)
                assert all(w[i]==local(w,i,pr,B) for i in ids)
                sizes=[w.count(2*b^3,j*B,(j+1)*B) for j in range(B+1)]
                rate=1 if lo==0 or lo+width==B else 2
                assert sizes==[max(0,width-rate*j) for j in range(B+1)]
                # Single excited front, including with unrestricted downstream service.
                u=bytearray([2*b])*N
                for y in range(lo,lo+width):u[y]^=3
                for i in range(B,N):u[i]=local(u,i,pr,B)
                assert u==w
            result.append([width,lo,sizes])
    # Reachability of the next lap from a real full front.
    for b in (0,1):
        w=bytearray([2*b])*N
        for i in range(N):w[i]=local(w,i,pr,B)
        assert w==bytearray([2*b^3])*N
    return result

def check_small(B=2):
    # BFS on attainable binary orientations of the exact gate (no erasures).
    # Equivalent frontier vector; parent contacts computed from raw symbols.
    pr,_=layout(B);N=len(pr);q=[bytes(N)];seen=set(q);edges=0
    for s in q:
        enabled=0
        for i in range(N):
            v=local(s,i,pr,B)
            if v==s[i]:continue
            enabled+=1
            w=s[:i]+bytes([v])+s[i+1:]
            if w not in seen:seen.add(w);q.append(w)
        assert enabled;edges+=enabled
        for y in range(B):
            assert sum(s[i]!=(s[pr[i][0]]^(3 if i<B else 0)) for i in range(y,N,B))==1
    return dict(B=B,states=len(q),edges=edges,absorbing=0)

def mirror(u,v):
    assert bytes.fromhex(u['state']).translate(bytes(i^2 for i in range(256)))==bytes.fromhex(v['state'])
    for k in u:
        if k=='outputs':assert u[k]==v[k][::-1]
        elif k not in ('state','b'):assert u[k]==v[k],k
    return [u['K'],u['Ke'],u['T'],u['reason'],u['lineage']]

def witness(B):
    n=B*B;d=B//2;N=14*n;order=range(N)
    bits=[3*(7*n+y)+1 for y in range(d)]
    cells=[(B-1)*B+y for y in range(d)]
    data=[]
    for erasure in (False,True):
        for drop in range(-1,d):
            f=[v for j,v in enumerate(cells if erasure else bits) if j!=drop]
            tape=[([] if erasure else f,[])]+[([],order)]*4
            res=[trial((B,0,0,b,len(tape)),set(f) if erasure else (),tape) for b in (0,1)]
            m=mirror(*res)
            if drop==-1:assert m[3]=='static_edge' and m[0]==0
            else:assert m[:2]==[3,3] and not m[3]
            data.append([erasure,drop,m])
    # Split evidence without changing the physical final word: 2 flips per injured lane.
    end=3*n+B//2
    probe=[]
    for forge in (0,1):
        flips=[3*y+1 for y in range(d)] if forge else []
        tape=[([],range(end)),(flips,[]),(flips,[end]),([],range(end+1,N)),([],order)]
        res=[trial((B,0,0,b,len(tape)),(),tape) for b in (0,1)]
        m=mirror(*res);u=res[0]
        if forge:assert u['state']==prior and m[:2]==[1,0] and u['proof_loss']==[3,1,'edge']
        else:prior=u['state'];assert m[:2]==[1,1]
        probe.append([forge,m,u['proof_loss'],hashlib.sha256(bytes.fromhex(u['state'])).hexdigest()])
    # A complete missing physical column. Propagate actual vacancy to convergence.
    pr,xy=layout(B)
    cut=set(range(n//2,n//2+B))
    blocked={i for i,j in enumerate(xy) if j in cut}
    s=bytearray(4 if i in blocked else 0 for i in range(N))
    for _ in range(3):
        for i in order:
            if i not in blocked:s[i]=local(s,i,pr,B)
    assert all(v>=4 for v in s)
    # Unflagged, continuously stuck-active veto (different fault alphabet).
    s=bytearray(N)
    for i in range(1,N):s[i]=local(s,i,pr,B)
    assert all(s[i]==local(s,i,pr,B) for i in range(1,N)) and s[B*B:]==bytes(N-n)
    return dict(B=B,d=d,bits=bits,cells=cells,word_mask=2,drop=data,tag_probe=probe,
                physical_cut=sorted(cut),stuck_active=[0,0],stuck_extent=s.count(3))

def square_test(task):
    B,h,x,y,random_check=task;N=14*B*B
    hole={i*B+j for i in range(x,x+h) for j in range(y,y+h)}
    # A legal finite serial prefix with a fair extension. No broadcast.
    tape=[([],range(N))]*4
    r=[trial((B,0,x*B+y,b,4),hole,tape) for b in (0,1)]
    a=mirror(*r);assert a[:2]==[3,3] and not a[3]
    rec=[B,h,x,y,a]
    if random_check:
        r=[trial((B,0,800+x*B+y,b,2500),hole,None,2) for b in (0,1)]
        a=mirror(*r);assert a[:2]==[2,2] and not a[3]
        rec.append(a)
    return rec

def audit_all():
    squares=[(B,h,x,y,(x,y) in {(0,0),(B-h,B-h),((B-h)//2,(B-h)//2),(0,(B-h)//2)})
             for B,h in [(6,1),(10,2),(14,2),(14,3),(20,3)]
             for x in range(B-h+1) for y in range(B-h+1)]
    with get_context('spawn').Pool(min(8,os.cpu_count() or 1)) as pool:
        holes=pool.map(square_test,squares,chunksize=2)
    return dict(bands={B:bands(B) for B in SIZES},small=[check_small(k) for k in (2,3)],
                attacks=[witness(B) for B in SIZES],holes=holes)

def pressure(B):
    n=B*B;N=14*n;pr,_=layout(B);d=B//2
    # Minimum initial hits denying every possible future restart.
    jam=list(range(0,N,B))
    for b in (0,1):
        w=bytearray([2*b])*N
        for i in jam:w[i]^=2
        assert all(w[i]!=w[i+1] for i in jam)
        for _ in range(2):
            for i in range(N):w[i]=local(w,i,pr,B)
        assert all(local(w,i,pr,B)==w[i] for i in range(N))
        for hole in jam:
            w=bytearray([2*b])*N
            for i in jam:
                if i!=hole:w[i]^=2
            for _ in range(2):
                for k in range(1,14*B+1):
                    a=(hole+k*B)%N
                    for i in range(a,a+B):w[i]=local(w,i,pr,B)
                assert all(v==(2*b^(3 if _==0 else 0)) for v in w[hole:hole+B])
    # Fresh forged signal, swapped marker, and a retry rescue control.
    attacks={}
    for name,x in [('premature',5*B),('delivery_edge',3*B),('alien_marker',3*B)]:
        f=[3*(x*B+y)+k for y in range(d+1) for k in (range(1) if name=='alien_marker' else range(2))]
        r=[trial((B,0,0,b,1),(),[(f,[])]) for b in (0,1)]
        assert mirror(*r)[3]==name
        attacks[name]=f
    c=[25-5,5,0,0];assert strong(c)==weak(c)==4 and all(strong([25-i,i,0,0])==0 for i in range(5))
    return dict(B=B,jam_data_sites=jam,deleted=len(jam),direct_attacks=attacks,retry_mask=0x155)

def summary(rows):
    groups=defaultdict(list)
    for r in rows:groups[r['mode'],r['ppm'],r['B']].append(r)
    table=[];intervals=[]
    for (mode,p,B),g in sorted(groups.items()):
        assert len(g)==REPS and len({r['seed'] for r in g})==REPS
        tab=dict(mode=mode,ppm=p,B=B,H=g[0]['H'],count=len(g),zero=sum(a['K']==0 for a in g),
                 zero_e=sum(a['Ke']==0 for a in g),censored=sum(not a['reason'] for a in g),
                 censored_e=sum(not a['reason'] and not a['proof_loss'] for a in g),
                 causes=dict(Counter(a['reason'] or 'H' for a in g)),
                 strict=dict(Counter('tag_'+a['proof_loss'][2] if a['proof_loss'] else (a['reason'] or 'H') for a in g)),
                 fallback=sum(r.get('recovery_checks',0) for r in g))
        for k in ('T','K','Te','Ke'):
            v=[a[k] for a in g];tab[k]=[mean(v),stdev(v)/math.sqrt(len(v))]
        table.append(tab)
    for p in RATES:
        for L,R in zip(SIZES,SIZES[1:]):
            seed=4700000+p*100+L;rand=Random(seed).random
            left,right=[groups['spatial',p,B] for B in (L,R)]
            N=len(left);T=[];K=[]
            for _ in range(20000):
                x=y=0
                for j in range(N):
                    u=left[int(rand()*N)];v=right[int(rand()*N)]
                    x+=v['Te']-u['Te'];y+=v['Ke']-u['Ke']
                T.append(x/N);K.append(y/N)
            rec=dict(ppm=p,left=L,right=R,seed=seed)
            for k,w in [('Te',T),('Ke',K)]:
                w.sort()
                rec[k]=[mean(a[k] for a in right)-mean(a[k] for a in left),w[499],w[19499]]
            intervals.append(rec)
    return table,intervals


def mixed_attacks():
    # Adversarial partial schedules, moving fronts, and mixed damage classes.
    results=[]
    for B in SIZES:
        N=14*B*B
        for rep in range(48):
            rng=Random(4709100+B*100+rep)
            count=rep%(B//2)
            holes=set(rng.sample(range(B*B),count))
            usable=[i for i,v in enumerate(layout(B)[1]) if v not in holes]
            first=rng.randrange(N)
            plan=[([],range(first))]
            for j in range(B//2-1-count):
                f=3*rng.choice(usable)+rng.randrange(3)
                plan.append(([f],[rng.choice(usable) for _ in range(rng.randrange(1,N))]))
            plan.extend([([],range(N))]*7)
            r=[trial((B,0,rep,b,len(plan)),holes,plan) for b in (0,1)]
            m=mirror(*r)
            assert m[0]>=3 and m[1]==m[0] and m[3] is None
            results.append([B,rep,sorted(holes),first,[a[0] for a in plan if a[0]],m])
    return results

def finish(rows,audits):
    audits["mixed"]=mixed_attacks()
    audits['pressure']=[pressure(B) for B in SIZES]
    table,ci=summary(rows)
    data=dict(meta=dict(layout=LAY,reps=REPS,rep_start=100,boot=20000,indices=[499,19499],
              sizes=SIZES,ppm=RATES,mirror_pairs=len(rows),compression='base64(zlib(bytes))'),
              table=table,intervals=ci,audit=audits,rows=rows)
    (ROOT/'scout_results.json').write_text(json.dumps(data,sort_keys=True,separators=(',',':'))+'\n',encoding='utf-8')
    for rec in table:print(rec)
    for rec in ci:print(rec)
if __name__=='__main__':finish(sample(),audit_all())
