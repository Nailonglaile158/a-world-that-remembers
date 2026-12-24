import sys
sys.dont_write_bytecode=True
import math, json, hashlib, os, time, zlib, base64
from pathlib import Path
from functools import lru_cache
from random import Random
from itertools import product, combinations
from collections import Counter, defaultdict, deque
from statistics import mean, stdev
from multiprocessing import get_context

ROOT=Path(__file__).resolve().parent
SIZES=(6,8,10)
PPM=(2500,3200,4100,5300)
def pop(x):return bin(x).count("1")
def indices(x):return [j for j in range(x.bit_length()) if x>>j&1]
def mask(ids):return sum(1<<j for j in ids)
# Slot addresses, not physical wires: columns are indexed in each layer's
# direction of travel. All cross-layer connections are at the same x,y.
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

# Symbol q+2*v; no true input/epoch or provenance is used in the gates.
@lru_cache(None)
def tables(mode):
    m=1 if mode=='raw' else 3
    r=(1<<m)-1
    center=tuple((d&1)*r+(d>>1)*(r+1)*r for d in range(4))
    pilot=[];plain=[];joint=[[],[]];cert=[];vote_cert=[]
    for x in range(1<<(2*m)):
        u=pop(x&r);v=pop(x>>m);q=int(2*u>m);b=int(2*v>m)
        pilot.append(q^b);plain.append(q+2*b)
        for parity in (0,1):
            total=u+(m-v if parity else v)
            a=int(total>m)
            joint[parity].append(4 if total==m else a+2*(a^parity))
        vote_cert.append(bool(q and b))
        cert.append(u+v>m if mode=='joint' else bool(q and b))
    return 2*m,center,pilot,plain,joint,cert,vote_cert

def majority(row,bits):
    return int(sum(bits[j] for j in row)>len(row)//2)

def decision(i,s,pred,B):
    # Return None on refusal. Decoded upstream payload and request are both used.
    if s[i]==4:return None
    p=pred[i];a=s[p[0]]
    if a==4 or any(s[j]!=a for j in p[1:]):return None
    out=a^3 if i<B else a
    return out if out==(s[i]^3) else None

def decode_all(raw,B,mode,tie=None):
    _,_,pil,d,joint,*_=tables(mode)
    if mode!='joint':return [d[x] for x in raw]
    votes=[pil[x] for x in raw]
    result=[]
    for i,row in enumerate(board(B)[1]):
        b=majority(row,votes);v=joint[b][raw[i]]
        if v==4 and tie is not None:v=tie+2*(tie^b)
        result.append(v)
    return result

def fault_positions(random,den,N):
    j=int(math.log1p(-random())/den)
    while j<N:
        yield j
        j+=1+int(math.log1p(-random())/den)

def joint_trial(job):
    B,ppm,rep,b,mode,H=job
    seed=460000000000+B*10**9+ppm*1000+rep*2
    noise=Random(seed).random;act=Random(seed+1).random
    den=math.log1p(-ppm/1e6)
    pred,voters,clients=board(B)
    w,center,pil,dec,joint,cert,pc=tables(mode)
    paired=mode=='joint';full=(1<<w)-1
    n=B*B;N=6*n
    raw=[center[2*b]]*N;symbol=[2*b]*N;pilot=[b]*N
    # Only the following audit variables, not the physical rule, know ages.
    height=[0]*N;tag=[full]*N;trusted=[True]*N;vp=[True]*N
    pub=[2*b]*N
    tx=rx=done=0;fired=attempts=healed=0
    received=[0,0];cohort=[0,0];output=[0,0]
    first_launch=first_complete=first_receive=0
    miss=None;failure=None;detail=None;trace_count=0
    for t in range(1,H+1):
        pos=0
        if ppm:
            touched=set();dirty=set()
            for loc in fault_positions(noise,den,w*N):
                h,bit=divmod(loc,w);raw[h]^=1<<bit
                tag[h]&=~(1<<bit);touched.add(h)
            for h in touched:
                x=pil[raw[h]]
                if x!=pilot[h]:
                    pilot[h]=x
                    if paired:dirty.update(clients[h])
                vp[h]=pc[tag[h]]
            check=dirty|touched
            # Simultaneous batch decoding. Changes to provenance alone never
            # change a symbol. The local vote may depend on a damaged neighbor.
            for h in check:
                symbol[h]=joint[majority(voters[h],pilot)][raw[h]] if paired else dec[raw[h]]
            if paired:
                inspect=set()
                for h in touched:inspect.update(clients[h])
                for h in inspect:
                    trusted[h]=cert[tag[h]] and bool(majority(voters[h],vp))
            else:
                for h in touched:trusted[h]=cert[tag[h]]
            # A published slot is a physical two-field interstage register.
            # Observe invalid consensus and unscheduled changes before any use.
            bad=sorted(h for h in check if symbol[h]!=pub[h])
            if bad:
                ties=[i for i in bad if symbol[i]==4]
                inconsistent=[i for i in bad if symbol[i]!=4 and (symbol[i]&1)^(symbol[i]>>1)!=b]
                # Static/transfer majority audit with erasures counting against.
                lost=[]
                for a in (0,3):
                    ages=height[a*n:(a+1)*n]
                    if min(ages)!=max(ages):continue
                    layer=symbol[a*n:(a+1)*n];desired=pub[a*n]
                    if any(sum(x!=4 and (x^desired)&bit==0 for x in layer)<=n//2 for bit in (1,2)):
                        lost.append(a)
                if lost:failure='rest'
                elif mode!='joint' and inconsistent and len(inconsistent)<N:failure='cut'
                elif paired and ties and all(majority(voters[i],pilot)==b for i in range(N)):
                    failure='tie_lock'
                elif ties or inconsistent:failure='context'
                else:failure='unscheduled'
                detail=[lost,[[i,raw[i],pub[i],symbol[i],tag[i]] for i in bad]]
                break
        for pos in range(1,N+1):
            attempts+=1;i=int(act()*N)
            cur=symbol[i];p=pred[i];incoming=symbol[p[0]]
            # Hot equivalent of decision(). Only local published fields are read.
            ok=(incoming==(cur if i<B else cur^3) and incoming==symbol[p[1]]
                and (len(p)==2 or incoming==symbol[p[2]]))
            old=raw[i]
            if ok:
                out=incoming^3 if i<B else incoming
                assert out==decision(i,symbol,pred,B)
                inc=int(i<B)
                target=height[i]+1
                if any(height[j]+inc!=target for j in p):
                    failure='order';detail=[i,height[i],[height[j] for j in p]];break
                if out!=((2*b)^(3*(target%2))):
                    failure='write';detail=[i,out,target];break
                edge=0 if i<B else (1 if 3*n<=i<3*n+B else -1)
                if edge>=0:
                    # True full opposite register at *every* edge transfer.
                    other=3*n if not edge else 0
                    level=target-inc
                    ref=(2*b)^(3*(level%2))
                    if any(height[j]!=level or symbol[j]!=ref for j in range(other,other+n)):
                        failure='delivery';detail=[i,target];break
                    if target!=cohort[edge]+1 or (edge==0 and rx!=level) or (edge==1 and tx!=level):
                        failure='double';detail=[i,target];break
                if not miss and (not trusted[i] or not all(trusted[j] for j in p)):
                    miss=[t,pos,i,[j for j in (i,)+p if not trusted[j]]]
                if edge>=0:
                    received[edge]+=1
                    if received[edge]==B:
                        received[edge]=0;cohort[edge]+=1
                        if edge:
                            rx+=1;output[out>>1]+=1
                            first_receive=first_receive or t
                        else:
                            tx+=1;first_launch=first_launch or t
                            if tx>=2:
                                done+=1;first_complete=first_complete or t
                                if not miss:trace_count+=1
                fired+=1;height[i]=target;pub[i]=out;symbol[i]=out
            else:
                out=cur
                if old!=center[cur]:healed+=1
            # Re-encode on refusal or success. No observer controls this write.
            raw[i]=center[out]
            # Before stopping, every context has the true parity. Replacing a
            # pilot with this local decoded parity can only reinforce its vote.
            if pilot[i]!=pil[raw[i]]:
                pilot[i]=pil[raw[i]]
                if paired:assert all(majority(voters[h],pilot)==pil[raw[i]] for h in clients[i])
            if not miss and trusted[i] and tag[i]!=full:
                tag[i]=full
                if not vp[i]:
                    vp[i]=True
                    if paired:
                        for h in clients[i]:
                            trusted[h]=cert[tag[h]] and bool(majority(voters[h],vp))
        if failure:break
    if not ppm:assert not failure and not miss and done and all(x==full for x in tag)
    assert symbol==decode_all(raw,B,mode)
    assert done==max(tx-1,0) and sum(output)==rx
    return dict(B=B,ppm=ppm,rep=rep,b=b,mode=mode,H=H,seed=seed,T=t,K=done,
        Te=miss[0] if miss else t,Ke=trace_count,reason=failure,detail=detail,position=pos,
        proof_loss=miss,attempts=attempts,updates=fired,heals=healed,launch=tx,receive=rx,
        partial=received,outputs=output,first=[first_launch,first_receive,first_complete],
        progress=[min(height),max(height)],state=bytes(raw).hex(),tags=bytes(tag).hex())


# Spatial bundle. Each virtual stop owns a 5x5 patch of distinct physical
# sites. Local lane labels are relative offsets, not coordinates.
def footprint(B,i):
    a,r=divmod(i,B*B);c,y=divmod(r,B)
    x=c if a%2==0 else B-1-c
    # 25 sheets, each a translated B by B open patch. The common
    # bounding box uses labels 0..B+3; no out-of-domain replicas.
    return tuple((x+dx,y+dy) for dx in range(5) for dy in range(5))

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

def run(job,tape=None):
    B,ppm,rep,b,mode,H=job
    if mode=='joint':return joint_trial(job)
    rescue=mode=='retry'
    n=B*B;M=6*n;N=25*M
    seed=460000000000+B*10**9+ppm*1000+rep*2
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

def jobs(modes=('bundle','joint','retry')):
    work=[(B,p,r,b,m,640 if not p else 4096) for B,p,b,m in product(SIZES,(0,)+PPM,(0,1),modes)
          for r in range(6 if not p else 80)]
    Random(460046).shuffle(work);rows=[];start=time.time()
    with get_context('spawn').Pool(int(os.getenv('SCOUT_WORKERS','9'))) as pool:
        for j,r in enumerate(pool.imap_unordered(run,work,chunksize=1),1):
            rows.append(r)
            if j%256==0 or j==len(work):print(j,len(work),round(time.time()-start,2),flush=True)
    rows.sort(key=lambda r:tuple(r[k] for k in ('mode','B','ppm','rep','b')))
    for a,b in zip(rows[::2],rows[1::2]):
        assert a['b']==0 and b['b']==1
        for k in a.keys()-{'b','outputs','state','detail'}:assert a[k]==b[k],(k,a['seed'])
        assert a['outputs']==b['outputs'][::-1]
        m=56 if a['mode']=='joint' else 2
        assert len(a['state'])==len(b['state'])
        assert all(x^y==m for x,y in zip(bytes.fromhex(a['state']),bytes.fromhex(b['state'])))
        if a['detail']:
            if m==2 and a['reason'] in ('split','alien'):
                i,c,t=a['detail'];assert [i,c[2:]+c[:2],t]==b['detail']
            elif m==56:
                assert a['reason'] in ('rest','cut','tie_lock','context','unscheduled')
                assert a['detail'][0]==b['detail'][0]
                assert [[i,x^m,u^2,4 if v==4 else v^2,t] for i,x,u,v,t in a['detail'][1]]==b['detail'][1]
    return rows

# Open displaced sheets: the same logical sampling stream as the bundle
# experiment, additionally projecting all subslots onto physical fault domains.
@lru_cache(None)
def physical(B):
    cells=defaultdict(list)
    for i in range(6*B*B):
        for k,xy in enumerate(footprint(B,i)):cells[xy].append(i*25+k)
    assert sum(map(len,cells.values()))==150*B*B
    assert len(cells)==(B+4)**2
    for hits in cells.values():assert len({z//25 for z in hits})==len(hits)
    return cells

def embedded(B,b,seed,faults,kind,cycles=2):
    # Exact jump chain: every live physical replica has an independent
    # rate-one clock. Discard idempotent events, never a changing event.
    R=Random(seed);n=B*B;M=6*n;N=25*M
    pr=board(B)[0];users=[[] for _ in range(M)]
    for j,row in enumerate(pr):
        for i in row:users[i].append(j)
    mid=kind.startswith('mid_')
    if mid:kind=kind[4:]
    raw=bytearray([b*2])*N;fixed=bytearray(N)
    if mid:
        # Supported serial prefix: visit replicas 0..20 in causal order.
        for i in range(M):raw[25*i:25*i+21]=bytes([2*b^3])*21
    for x in faults:
        for z in physical(B)[x]:
            fixed[z]=1
            raw[z]=(4 if kind=='erased' else (2*b)^(1 if kind=='opposite' else R.randrange(4)))
    cnt=port_counts(raw);sig=list(map(strong,cnt))
    assert all(q in (4,2*b^3) for q in sig) if mid else all(q==2*b for q in sig)
    choice=[4]*M;active=[];loc=[-1]*N
    def discard(z):
        k=loc[z]
        if k<0:return
        a=active.pop();loc[z]=-1
        if a!=z:active[k]=a;loc[a]=k
    def rescan(j):
        v=proposal(j,B,pr,sig,cnt[j])
        if v==4 and sig[j]==4:v=weak(cnt[j])
        if v==choice[j]:return
        choice[j]=v
        for z in range(25*j,25*j+25):
            if v==4 or raw[z]==v or fixed[z]:discard(z)
            elif loc[z]<0:loc[z]=len(active);active.append(z)
    for j in range(M):rescan(j)
    age=[0]*M;stamp=[-1 if fixed[i] else 0 for i in range(N)]
    completed=[0,0];edges=[0,0];events=0;outputs=[0,0];low=25
    if mid:
        completed=[1,1];outputs[1-b]=1;age=[1]*M
        stamp=[-1 if fixed[z] else int(z%25<21) for z in range(N)]
    local=0
    while completed[0]<=cycles:
        assert active
        z=active[R.randrange(len(active))];discard(z);i=z//25
        v=choice[i];a=raw[z];assert a!=v and not fixed[z] and v<4
        g=age[i]+int(v!=(2*b^(3*(age[i]%2))))
        if proposal(i,B,pr,sig,cnt[i])==4:
            assert sig[i]==4 and weak(cnt[i])==v and stamp[i*25:i*25+25].count(g)>=9
            local+=1
        else:
            assert all(age[j]+int(i<B)==g for j in pr[i])
        raw[z]=v;cnt[i][a]-=1;cnt[i][v]+=1
        assert (g==age[i] or g==age[i]+1) and v==(2*b^(3*(g%2)))
        stamp[z]=g;events+=1
        new=strong(cnt[i])
        if new==sig[i]:continue
        sig[i]=new
        if new!=4 and new!=(2*b^(3*(age[i]%2))):
            assert all(age[j]+int(i<B)==age[i]+1 for j in pr[i])
            age[i]+=1
            cert=sum(h==age[i] for h in stamp[i*25:i*25+25])
            assert cert>=13
            low=min(low,cert)
            e=0 if i<B else (1 if 3*n<=i<3*n+B else -1)
            if e>=0:
                start=3*n if not e else 0
                expected=age[i]-int(not e)
                assert completed[1-e]==expected and completed[e]==age[i]-1
                assert min(age[start:start+n])==max(age[start:start+n])==expected
                assert stamp[25*start:25*(start+n)].count(expected)*2>25*n
                edges[e]+=1
                if edges[e]==B:
                    edges[e]=0;completed[e]+=1
                    if e:outputs[v>>1]+=1
        for j in users[i]:rescan(j)
        rescan(i)
    assert completed==[cycles+1,cycles]
    return (events,completed,outputs,low,raw,age,local)

def permanent_job(task):
    B,seed,faults,kind=task
    a=embedded(B,0,seed,faults,kind);b=embedded(B,1,seed,faults,kind)
    assert a[6]==b[6] and a[:2]==b[:2] and a[2]==b[2][::-1] and a[3]==b[3] and a[5]==b[5]
    assert all((x==y==4 or x^y==2) for x,y in zip(a[4],b[4]))
    return dict(B=B,seed=seed,faults=faults,kind=kind,events=a[0],completed=a[1],
                outputs=a[2],min_evidence=a[3],local=a[6],final=[hashlib.sha256(x[4]).hexdigest() for x in (a,b)])

def permanent():
    todo=[]
    for B in SIZES:
        for j,xy in enumerate(sorted(physical(B))):
            for k,kind in enumerate(('erased','arbitrary')):
                todo.append((B,461000000+B*10000+j*2+k,[xy],kind))
                todo.append((B,464000000+B*10000+j*2+k,[xy],'mid_'+kind))
        for j in range(32):
            seed=462000000+1000*B+j
            if j<5:faults=[(0,h) for h in range(5) if h!=j]
            else:faults=Random(seed).sample(sorted(physical(B)),4)
            todo.append((B,seed,faults,'opposite' if j<5 else 'arbitrary'))
            todo.append((B,seed+3000000,faults,'mid_erased' if j<5 else 'mid_arbitrary'))
        for j in range(32):
            todo.append((B,463000000+1000*B+j,[],'clean'))
    with get_context('spawn').Pool(int(os.getenv('SCOUT_WORKERS','9'))) as pool:
        return pool.map(permanent_job,todo,chunksize=4)

# Deterministic tapes with a separate, direct execution of each atomic gate.
class Patch:
    def __init__(self,B,b,retry=True):
        self.B=B;self.M=6*B*B;self.pr=board(B)[0]
        self.x=[[2*b]*25 for i in range(self.M)]
        self.frozen=set();self.b=b;self.retry=retry
        self.age=[0]*self.M;self.moves=0;self.local=0
    def count(self,i):
        return [self.x[i].count(k) for k in range(4)]
    def word(self,i):
        return strong(self.count(i))
    def gate(self,i,guard=True,loose=False):
        a=[self.word(j) for j in self.pr[i]]
        c=self.count(i)
        if loose:
            t=next((u for u in range(4) if a.count(u)>len(a)//2),4)
        else:t=a[0] if len(set(a))==1 else 4
        if t==4:
            if self.retry and strong(c)==4:return weak(c),True
            return 4,False
        if guard and c[t]+c[t^3]<21:return 4,False
        return (t^3 if i<self.B else t),False
    def send(self,i,k=25,guard=True,loose=False,track=True):
        # No input dependency on this group's individual order except local
        # normalization; re-read on every change in local permission.
        p=self.pr[i];src=[self.word(j) for j in p]
        before=self.word(i);new,repair=self.gate(i,guard,loose)
        if new==4:return 0
        c=self.count(i);flips=0
        for h in range(k):
            if 25*i+h in self.frozen:continue
            if repair:
                if strong(c)!=4 or weak(c)==4:break
                assert weak(c)==new
            elif guard:assert c[new]+c[new^3]>=21
            v=self.x[i][h]
            if v!=new:
                c[v]-=1;c[new]+=1;flips+=1
                self.x[i][h]=new
                self.local+=int(repair)
        self.moves+=flips
        assert self.word(i)==strong(c)
        if track and self.word(i)<4 and self.word(i)!=(self.b*2^((self.age[i]%2)*3)):
            assert self.word(i)==new
            assert all(self.age[j]+int(i<self.B)==self.age[i]+1 for j in p)
            self.age[i]+=1
        return flips
    def freeze(self,cells):
        for a in cells:
            for z in physical(self.B)[a]:
                self.frozen.add(z);self.x[z//25][z%25]=4
    def advance(self,k=25):
        for i in range(self.M):self.send(i,k)
    def settle(self):
        for _ in range(8):
            old=self.moves;self.advance()
            if old==self.moves:return True
        return False

def attacks(B,b):
    n=B*B;M=6*n;old=2*b;new=old^3
    # Adversarial clean prefix against a naive transverse majority bypass.
    a=Patch(B,b)
    for i in range(M):
        if i%B<2:a.send(i,loose=True,track=False)
    assert sum(a.word(i)==new for i in range(n))==2*B<n//2
    assert a.word(3*n)==new
    a.send(0,loose=True,track=False)
    assert a.word(0)==old and a.word(2)==old
    stripe=dict(width=2,first_plane_new=2*B,receiver_new=2*B,refire=0,unserved=2)
    # Two whole physical cuts, after a barely certified legal wave.
    points=[(4,0),(B-1,0)]
    mid=[]
    for fix in (False,True):
        a=Patch(B,b,fix);a.advance(21)
        assert min(a.age)==max(a.age)==1
        a.freeze(points)
        missing=[i for i in range(M) if a.word(i)==4]
        assert missing==list(range(0,M,B))
        if fix:
            for i in reversed(missing):a.send(i)
            for _ in range(4):a.advance()
            assert min(a.age)>=3
        else:
            assert a.settle() and min(a.age)==1
        mid.append(dict(retry=fix,sites=points,removed=missing,local_writes=a.local,
                        min_age=min(a.age),max_age=max(a.age)))
    # One column's leading edge injured either flat or at the first input corner.
    tests=[]
    for slot in (0,(B//2)*B+B//2,3*n):
        head=slot-slot%B
        for typ in ('bits','sites'):
            deletions=[]
            for skip in range(-1,5):
                a=Patch(B,b)
                for j in range(head):a.send(j)
                ids=[j for j in range(5) if j!=skip]
                sites=[footprint(B,slot)[j] for j in ids]
                if typ=='bits':
                    for h in ids:a.x[slot][h]^=1
                else:a.freeze(sites)
                if skip<0:
                    assert a.word(slot)==4
                    assert a.settle()
                    assert a.age[slot]==0 and a.word(slot)==4
                    stall=[min(a.age),max(a.age),a.moves]
                else:
                    for _ in range(4):a.advance()
                    assert min(a.age)>=3
                    assert all(x==4 or PAR[x]==b for row in a.x for x in row)
                    deletions.append([skip,min(a.age),max(a.age)])
            tests.append(dict(slot=slot,prefix=head,type=typ,flips=[50*slot+2*j for j in range(5)],
                site_coordinates=footprint(B,slot)[:5],stall=stall,removed=deletions))
    # A single damaged replica, whether before or after an attempt, is replayable.
    retry=[]
    for first in (False,True):
        a=Patch(B,b)
        if first:a.send(0,1)
        a.x[0][0]^=2 if first else 1
        assert a.x[0][0]==old^1
        a.advance();a.advance()
        assert min(a.age)==max(a.age)==2
        retry.append(hashlib.sha256(bytes(sum(a.x,[]))).hexdigest())
    assert len(set(retry))==1
    # Remove the authentication guard; this repairs the bit cut, not the
    # permanent cut. No scale theorem is inferred for this variant.
    relaxed=[]
    for permanent_cut in (False,True):
        a=Patch(B,b)
        if permanent_cut:a.freeze(footprint(B,0)[:5])
        else:
            for h in range(5):a.x[0][h]^=1
        for _ in range(3):
            for i in range(M):a.send(i,guard=False)
        assert min(a.age)==(0 if permanent_cut else 3)
        relaxed.append([permanent_cut,min(a.age),max(a.age)])
    # Search pulse widths on the receiving edge without feeding from its inputs.
    pulse=[]
    for length in range(1,B+1):
        a=Patch(B,b)
        for h in range(length):a.x[3*n+h][:21]=[new]*21
        extent=[length]
        for c in range(1,B):
            start=3*n+c*B
            for i in range(start,start+B):a.send(i,track=False)
            extent.append(sum(a.word(i)==new for i in range(start,start+B)))
        assert extent==([B]*B if length==B else [max(0,length-j) for j in range(B)])
        pulse.append(extent)
    return dict(B=B,b=b,naive=stripe,midwave=mid,minimum=tests,ambiguous=retry,
                guardless=relaxed,pulse=pulse)

def certificate_search():
    # All count vectors, including absent physical copies. A failed location
    # contributes either a different state or no vote at all.
    lower=[];classes=Counter()
    for e in range(26):
        for a in range(26-e):
            for b in range(26-e-a):
                for d in range(26-e-a-b):
                    c=[a,b,d,25-e-a-b-d]
                    classes[e]+=1
                    if a>=21:assert strong(c)==0
                    if b+d+e<=4:assert c[0]+c[3]>=21
                    if a>=17 and a<21 and b+d+e<=4:assert weak(c)==0
                    if strong(c)!=4:assert sum(h>=21 for h in c)==1
    for z in range(6):
        lower.append(dict(hits=z,minimum_auth=25-z,retained=21-z,
                          genuine_at_release=21-4-z,blocked=z>=5))
    return dict(count_vectors=sum(classes.values()),lower=lower,
        minimum_masks_per_group=math.comb(25,5)*32)

def simple_summary(rows):
    buckets=defaultdict(list)
    for r in rows:
        if r['b']==0:buckets[r['mode'],r['B'],r['ppm']].append(r)
    cells=[];slopes=[]
    for (m,B,p),vals in sorted(buckets.items()):
        assert [r['rep'] for r in vals]==list(range(80 if p else 6))
        cell=dict(mode=m,B=B,ppm=p,n=len(vals),H=vals[0]['H'])
        for key in ('T','K','Te','Ke','updates','attempts','heals','receive','launch'):
            a=[r[key] for r in vals]
            cell[key]=[mean(a),stdev(a)/math.sqrt(len(vals))]
        if m!='joint':
            cell['peak']=max(x['peak'] for x in vals)
            cell['revocations']=mean(x['revocations'] for x in vals)
        cell['failure']=dict(Counter(x['reason'] or 'censor' for x in vals))
        cell['failure_e']=dict(Counter('trace' if x['proof_loss'] else x['reason'] or 'censor' for x in vals))
        for key in ('K','Ke'):
            cell['zero_'+key]=sum(not x[key] for x in vals)
        cells.append(cell)
    for m,B in product(('joint','bundle','retry'),SIZES):
        z=[c for c in cells if c['mode']==m and c['B']==B and c['ppm']]
        for a,b in zip(z,z[1:]):
            result=dict(B=B,mode=m,lo=a['ppm'],hi=b['ppm'])
            for key in ('T','K','Te','Ke'):
                u,v=a[key][0],b[key][0]
                result[key]=math.log(u/v)/math.log(b['ppm']/a['ppm']) if u and v else None
            slopes.append(result)
    R=Random(460099);intervals=[]
    for p in PPM:
        groups=[buckets['retry',j,p] for j in SIZES]
        values=[[[],[]] for _ in SIZES[1:]]
        for _ in range(20000):
            for j,g in enumerate(groups):
                t=k=0
                for a in range(80):
                    e=g[int(R.random()*80)];t+=e['Te'];k+=e['Ke']
                if j:values[j-1][0].append(t-t0);values[j-1][1].append(k-k0)
                t0,k0=t,k
        for j,each in enumerate(values):
            for key,d in zip(('Te','Ke'),each):
                d.sort()
                point=mean(r[key] for r in groups[j+1])-mean(r[key] for r in groups[j])
                intervals.append(dict(ppm=p,metric=key,B=[SIZES[j],SIZES[j+1]],
                   delta=point,lower=d[124]/80,upper=d[19874]/80,
                   all16=[d[31]/80,d[19968]/80]))
    return dict(cells=cells,slopes=slopes,intervals=intervals,draws=20000,seed=460099)

def provenance_probe(B,b):
    # Same physical values at the hand-off, different causal history.
    N=150*B*B;tail=25*(6*B*B-B);idle=N//6
    cases=[]
    for reissue in (False,True):
        tape=[]
        for start in (0,4,8,12):
            loc=[2*(tail+k) for k in range(start,min(13,start+4))]
            for _ in range(2):tape.append((loc,[idle]*N))
        if reissue:tape[-1][1][:13]=range(tail,tail+13)
        for _ in range(3):tape.append(([],range(N)))
        v=run((B,0,0,b,'retry',len(tape)),tape)
        assert v['K']==2 and not v['reason']
        assert v['Ke']==(2 if reissue else 0)
        assert v['proof_loss']==(None if reissue else [9,21,0,'release',0])
        cases.append(dict(reissue=reissue,T=v['T'],Te=v['Te'],K=v['K'],Ke=v['Ke'],
            outputs=v['outputs'],first_missing=v['proof_loss'],
            hash=hashlib.sha256(bytes.fromhex(v['state'])).hexdigest()))
    assert cases[0]['hash']==cases[1]['hash']
    return dict(B=B,b=b,predecessor=tail//25,trials=cases)

def finish(rows,perm):
    rows.sort(key=lambda r:tuple(r[k] for k in ('mode','B','ppm','rep','b')))
    assert len(rows)==5868 and len(perm)==2048
    for a,b in zip(rows[::2],rows[1::2]):
        m=56 if a['mode']=='joint' else 2
        assert a['b']==0 and b['b']==1
        for key in a.keys()-{'b','detail','state','outputs'}:assert a[key]==b[key],key
        assert a['outputs']==b['outputs'][::-1]
        assert len(a['state'])==len(b['state'])==2*6*a['B']**2*(1 if m==56 else 25)
        assert all(x^y==m for x,y in zip(bytes.fromhex(a['state']),bytes.fromhex(b['state'])))
        assert a['K']==max(0,a['launch']-1) and a['Ke']<=a['K'] and a['Te']<=a['T']
        if m==2 and a['reason']:
            assert a['reason'] in ('split','alien'),a['reason']
            i,c,n=a['detail']
            assert b['detail']==[i,c[2:]+c[:2],n]
    for B in SIZES:
        for kind in ('erased','arbitrary','mid_erased','mid_arbitrary'):
            cells={tuple(x['faults'][0]) for x in perm if x['B']==B and x['kind']==kind and len(x['faults'])==1}
            assert cells==set(physical(B))
    # Lossless compression per terminal field, after full mirror comparison.
    for r in rows:
        for field in ('state','tags'):
            original=bytes.fromhex(r.pop(field))
            coded=base64.b64encode(zlib.compress(original,6)).decode('ascii')
            assert original==zlib.decompress(base64.b64decode(coded))
            r[field+'_z64']=coded
    obj=dict(version='R46',rows=rows,tag_probe=[provenance_probe(s,b) for s,b in product(SIZES,(0,1))],mirrors=len(rows)//2,permanent=perm,proof=certificate_search(),
             attacks=[attacks(B,b) for B,b in product(SIZES,(0,1))],statistics=simple_summary(rows))
    def stable(x):
        if isinstance(x,float):return round(x,9)
        if isinstance(x,list):return [stable(a) for a in x]
        if isinstance(x,dict):return {k:stable(v) for k,v in x.items()}
        return x
    raw=(json.dumps(stable(obj),separators=(',',':'),sort_keys=True)+'\n').encode()
    (ROOT/'scout_results.json').write_bytes(raw)
    print(len(raw),hashlib.sha256(raw).hexdigest())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    finish(jobs(),permanent())
