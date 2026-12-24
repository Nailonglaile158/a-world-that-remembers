#!/usr/bin/env python3
"""R49B folded NAND scout. Run with python3 -B scout_stage9b7.py."""
import base64
import collections
import hashlib
import itertools
import json
import math
import multiprocessing as mp
import os
import random
import sys
import time
import zlib

if not __debug__ or sys.flags.optimize or sys.version_info<(3,9):
    raise RuntimeError("Run without -O/-OO")
SIZES = (6, 10, 14)
INPUTS = ("00", "01", "10", "11")
N = 64
REPS = 20000
ROOT = 4907100000000
BOOT = 4907990000
POOL = min(4, os.cpu_count() or 1)

def target(s):
    a, b = map(int, s)
    return str(1-a*b)+str(a)

def pack(raw):
    return base64.b64encode(zlib.compress(raw, 9)).decode("ascii")

def unpack(s):
    return zlib.decompress(base64.b64decode(s, validate=True))

def interval(x):
    assert len(x)==REPS
    x.sort()
    return [x[499],x[19499]]

def stream(s, n):
    out = [s]
    for _ in range(n):
        out.append(target(out[-1]))
    return out

def environment_seed(size, ppm, i):
    assert 0 <= i < N
    return ROOT + 1000000000*size + 10000*ppm + 2*i

def fingerprint(x):
    return hashlib.sha256(x).hexdigest()

import struct
from functools import lru_cache
from pathlib import Path
HERE=Path(__file__).resolve().parent
OUT=HERE/'scout_results.json'
WAIT,EMPTY=64,65
def joint(a,b,c):
    x={v&7 for v in (a,b,c) if not v&4}
    y={v>>3 for v in (a,b,c) if not v&32}
    if not x or not y:return EMPTY
    if len(x)!=1 or len(y)!=1:return WAIT
    u=x.pop();v=y.pop()
    if (u^v)&1:return WAIT
    return u+8*v

def nand(v):
    q=(v&1)^1
    a=(v>>1)&1;b=(v>>4)&1
    return q+2*(1-a*b)+8*(q+2*a)

@lru_cache(None)
def gates():
    return bytes(joint(*t) for t in itertools.product(range(64),repeat=3))
JOIN=bytes(map(nand,range(64)))
def word(s,h):
    return 9*(h&1)+2*int(s[0])+16*int(s[1])

@lru_cache(None)
def board(B):
    pr=[];xy=[];zone=[];n=B*B;L=14*B
    for x in range(L):
        layer,c=divmod(x,B)
        col=c if layer%2==0 else B-1-c
        for y in range(B):
            j=((x-1)%L)*B
            pr.append((j+y,j+max(0,y-1),j+min(B-1,y+1)))
            xy.append(col*B+y)
            zone.append(1 if layer in (0,7) else (2 if c==0 and layer in (3,5,10,12) else 0))
    for i,r in enumerate(pr):
        for j in r:
            assert abs(xy[i]//B-xy[j]//B)<=1 and abs(xy[i]%B-xy[j]%B)<=1
    return pr,xy,bytes(zone)

def faults(rand,den,m):
    f=int(math.log1p(-rand())/den)
    while f<m:
        yield f
        f+=1+int(math.log1p(-rand())/den)

def route(w,pr,B):
    # Serialized pair refresh, two distinct actions with identical parents.
    for start in (0,len(w)//2):
        z=w[:]
        for k in range(2*len(w)//B):
            j=(start+k*B)%len(w)
            for i in range(j,j+B):
                v=joint(*(z[a] for a in pr[i]))
                if v==WAIT:continue
                if v==EMPTY:z[i]|=36
                else:z[i]=nand(v) if i<B else v
            if not z[j]&36 and (z[j]^z[j]>>3)&1==0 and z.count(z[j],j,j+B)==B:
                return [start,k+1]
    raise AssertionError('no restart witness')

def trial(B,ppm,r,s,H,holes=(),tape=None,limit=0,trace=False,sparse=None):
    n=B*B;M=14*n;D=2*M;half=B//2
    seed=environment_seed(B,ppm,r)
    noise=random.Random(seed).random;act=random.Random(seed+1).random
    den=math.log1p(-ppm/1e6)
    pr,xy,area=board(B);lut=gates();join=JOIN
    words=[word(s,0)];state=s
    def extend():
        nonlocal state
        state=target(state)
        words.append(word(state,len(words)))
    extend()
    w=bytearray([words[0]])*M
    ta=[0]*M;tb=[0]*M;la=bytearray([7])*M;lb=la[:]
    blocked=bytearray(M)
    if holes:
        for i,c in enumerate(xy):
            if c in holes:
                blocked[i]=1;w[i]|=36;ta[i]=tb[i]=-1;la[i]=lb[i]=0
    banks=(0,7*n);marks=(3*n,10*n);guards=(5*n,12*n)
    side=0;h=1;k=ke=kq=0
    loss=qloss=why=None
    events=[];proof=[];routes=[];anchor=0;checks=0
    t=pos=changes=attempts=flips=joins=0
    def miss(kind,*data):
        nonlocal loss,qloss
        event=[t,pos,kind,*data]
        if not loss:loss=event
        if kind!='parent' and not qloss:qloss=event
    def support(i,m,g):
        return 2*sum(a==g and b==g for a,b in zip(ta[i:i+m],tb[i:i+m]))>m
    def audit(markers):
        nonlocal why,k,ke,kq,h,side
        j=banks[1-side];i=banks[side];m=marks[side];g=guards[side]
        src=h-1+side;old=words[src];new=words[h]
        if w.count(old,j,j+B)<=half:why='static_edge';return
        if 2*w.count(old,j,j+n)<=n:why='static_plane';return
        if not markers:return
        if w.count(new,g,g+B)>half:why='premature';return
        guard=w[g:g+B]
        for shift in (0,3):
            if sum((v>>shift)&7==(new>>shift)&3 for v in guard)>half:why='premature';return
        for z in (0,1):
            top=h-int(z==1 and side==0 and h>1)
            v0,v1=words[top-1],words[top]
            for f in (marks[z],guards[z]):
                buf=w[f:f+B]
                if buf.count(v0)+buf.count(v1)>half:continue
                for shift in (0,3):
                    u0=(v0>>shift)&3;u1=(v1>>shift)&3
                    part=[(v>>shift)&7 for v in buf]
                    if f==g and part.count((new>>shift)&3)>half:why='premature';return
                    if part.count(u0^2)>half or part.count(u1^2)>half:why='alien_marker';return
                for u in sorted(set(buf)):
                    if u not in (v0,v1) and not u&36 and not (u^(u>>3))&1 and buf.count(u)>half:
                        why='alien_marker';return
        if w.count(new,m,m+B)<=half:return
        if not qloss and (not support(j,B,src) or not support(j,n,src)):miss('source')
        if w.count(new,i,i+B)<=half:why='delivery_edge';return
        if 2*w.count(new,i,i+n)<=n:why='delivery_plane';return
        if not qloss:
            if not any(ta[a]==tb[a]==h for a in range(m,m+B)):miss('marker')
            elif not support(i,B,h):miss('edge')
            elif not support(i,n,h):miss('plane')
        events.append([t,pos,side,h,new])
        if side:
            side=0;h+=1;extend()
        else:
            if h>1:
                k+=1;ke+=int(not loss);kq+=int(not qloss)
            side=1
    def certify():
        nonlocal anchor,checks
        checks+=1
        if anchor>=0:
            u=w[anchor]
            if not u&36 and not (u^(u>>3))&1 and w.count(u,anchor,anchor+B)==B:return
        for j in range(0,M,B):
            u=w[j]
            if not u&36 and not (u^(u>>3))&1 and w.count(u,j,j+B)==B:
                anchor=j;return
        routes.append([t,pos,route(w,pr,B)]);anchor=-M
    if holes:audit(True)
    if not why:
      for t in range(1,H+1):
        pos=0
        if ppm or tape is not None:
            for f in (faults(noise,den,6*M) if tape is None else tape[t-1][0]):
                i,u=divmod(f,6);assert not blocked[i]
                w[i]^=1<<u;flips+=1
                if u<3:ta[i]=-1;la[i]&=7^(1<<u)
                else:tb[i]=-1;lb[i]&=7^(1<<(u-3))
            audit(True)
            if why:break
            if not holes:certify()
        actions=range(D) if tape is None else tape[t-1][1]
        for pos,z in (enumerate(actions,1) if sparse is None else sparse[t-1]):
            f=int(act()*D) if tape is None and sparse is None else z
            i=f>>1;ch=f&1
            if holes and blocked[i]:continue
            a,b,c=pr[i]
            v=lut[(w[a]<<12)+(w[b]<<6)+w[c]]
            if v==64:continue
            old=w[i]
            if v==65:
                if ch:new=old|32;tb[i]=-1;lb[i]=0
                else:new=old|4;ta[i]=-1;la[i]=0
            else:
                if i<B:
                    ha=ta[a]
                    if ha<0:ha=ta[b]
                    if ha<0:ha=ta[c]
                    hb=tb[a]
                    if hb<0:hb=tb[b]
                    if hb<0:hb=tb[c]
                    if ha!=hb and ha>=0 and hb>=0:
                        overlap=sorted({ta[a],ta[b],ta[c]} & {tb[a],tb[b],tb[c]} - {-1})
                        if overlap:ha=hb=overlap[0]
                    if not ch:
                        joins+=1
                        if trace:proof.append([t,pos,i,v,ha,hb,join[v]])
                        if ha<0 or hb!=ha or not (h-2+side<=ha<=h-1+side):
                            if not loss:miss('parent',i,ha,hb,v)
                            gen=-1
                        else:gen=ha+1
                    else:gen=ha+1 if ha>=0 else -1
                    v=join[v]
                else:
                    tags=tb if ch else ta
                    gen=tags[a]
                    if gen<0:gen=tags[b]
                    if gen<0:gen=tags[c]
                if ch:
                    new=(old&7)|(v&56);tb[i]=gen;lb[i]=7 if gen>=0 else 0
                else:
                    new=(old&56)|(v&7);ta[i]=gen;la[i]=7 if gen>=0 else 0
            if new==old:continue
            w[i]=new;changes+=1
            if area[i]:
                audit(area[i]==2)
                if why or (limit and k>=limit):break
            if not holes and (anchor<0 or anchor<=i<anchor+B):certify()
        if sparse is not None:pos=D
        attempts+=pos
        if why or (limit and k>=limit):break
    raw=bytes(w);tags=bytes(la+lb);stamps=struct.pack('<%di'%D,*(ta+tb))
    result=dict(B=B,ppm=ppm,r=r,s=s,H=H,seed=seed,T=t,K=k,Te=loss[0] if loss else t,Ke=ke,
        Tq=qloss[0] if qloss else t,Kq=kq,loss=loss,qloss=qloss,reason=why,pos=pos,
        attempts=attempts,changes=changes,flips=flips,joins=joins,events=events,proof=proof,
        anchor=anchor,checks=checks,routes=routes,state=pack(raw),tags=pack(tags),stamps=pack(stamps),
        digest=fingerprint(raw+tags+stamps))
    return result

LEVELS=(0,11000,13500,17000)
def horizon(p):
    return 3072 if p else 1500

def job(t):
    B,p,r=t
    if not p:return clean(B,r,horizon(p))
    return [trial(B,p,r,s,horizon(p)) for s in INPUTS]

def tasks():
    return [(B,p,r) for p in LEVELS for B in SIZES for r in range(N)]

def clean(B,r,H):
    # Exact thinning on a shared noiseless tape. Keep every join and every
    # attempted frontier change, including mismatched partial pairs.
    D=28*B*B;step=2*B
    act=random.Random(environment_seed(B,0,r)+1).random
    mask=bytearray(D);mask[:step]=bytes([1])*step
    fronts=[0]*step
    streams=[]
    for t in range(H):
        seq=[]
        for j in range(1,D+1):
            f=int(act()*D)
            if not mask[f]:continue
            seq.append((j,f))
            x,u=divmod(f,step)
            g=fronts[u]
            if x!=g%(14*B):continue
            lo=max(0,(u&~1)-2);hi=min(step,(u&~1)+4)
            if min(fronts[lo:hi])<g:continue
            fronts[u]+=1
            if f>=step:mask[f]=0
            mask[(f+step)%D]=1
        streams.append(seq)
    group=[trial(B,0,r,s,H,sparse=streams) for s in INPUTS]
    for v in group:
        assert v['changes']==sum(fronts) and v['loss'] is None and not v['reason']
        assert v['Ke']==v['K'] and (H<1500 or v['K']>=1)
    return group

def ordered(B,s,passes,holes=(),trace=False):
    return trial(B,0,0,s,passes,holes,[([],range(28*B*B))]*passes,trace=trace)

def truth():
    rows=[]
    for B in SIZES:
        for s in INPUTS:
            v=ordered(B,s,9,trace=True)
            path=stream(s,9)
            assert v['K']==v['Ke']==8 and not v['reason']
            assert len(v['proof'])==9*B
            for t,pos,i,u,a,b,o in v['proof']:
                assert a==b==t-1 and u==word(path[t-1],t-1) and o==word(path[t],t)
            assert {x[6]>>1&1 for x in v['proof']}=={0,1}
            rows.append([B,s,path,v])
    return rows

def local(w,i,ch,pr,B):
    v=joint(*(w[j] for j in pr[i]))
    if v==WAIT:return w[i]
    if v==EMPTY:return w[i]|(32 if ch else 4)
    if i<B:v=nand(v)
    return ((w[i]&7)|(v&56)) if ch else ((w[i]&56)|(v&7))

def small(B=2):
    pr,_xy,_=board(B);M=len(pr)
    todo=[bytes([word(s,0)])*M for s in INPUTS]
    seen=set(todo);edges=0;degree=collections.Counter()
    for w in todo:
        ct=0
        for i in range(M):
            for ch in (0,1):
                x=local(w,i,ch,pr,B)
                if x==w[i]:continue
                z=w[:i]+bytes([x])+w[i+1:]
                ct+=1
                if z not in seen:seen.add(z);todo.append(z)
        assert ct
        edges+=ct;degree[ct]+=1
    return dict(B=B,states=len(seen),edges=edges,absorbing=0,
                degree={str(i):degree[i] for i in sorted(degree)})

def bands(B):
    pr,_,_=board(B);M=len(pr);rows=[]
    for width in range(1,B):
        for lo in range(B-width+1):
            d=1 if lo in (0,B-width) else 2
            sizes=[max(0,width-d*x) for x in range(B+1)]
            for s in INPUTS:
                old=word(s,0);new=nand(old)
                for mode in ((0,),(1,),(0,1)):
                    w=bytearray([old])*M
                    for i in range(M):
                        if lo<=i%B<lo+width:
                            for c in mode:w[i]=local(w,i,c,pr,B)
                    for i in range(M):
                        if lo<=i%B<lo+width:
                            for c in mode:assert local(w,i,c,pr,B)==w[i]
                    u=bytearray([old])*M;u[:B]=w[:B]
                    for i in range(B,M):
                        for c in (0,1):u[i]=local(u,i,c,pr,B)
                    assert u==w and u[B*B:]==bytes([old])*(M-B*B)
                    if len(mode)==2:
                        assert [u.count(new,x*B,x*B+B) for x in range(B+1)]==sizes
                    else:assert u[B:]==bytes([old])*(M-B)
            rows.append([lo,width,sizes])
    return rows

def brief(v):
    return [v[k] for k in ('T','K','Te','Ke','Kq','reason','loss','digest','state','tags','stamps')]

def attacks(B):
    M=14*B*B;n=B*B;d=(B+1)//2
    order=range(2*M)
    edge=[6*(7*n+y)+1 for y in range(d)]
    cells=[(B-1)*B+y for y in range(d)]
    tip=6*(M-B)+1
    catalog={'east_A':(edge,[]),'east_B':([v+3 for v in edge],[]),
             'erase':([],cells),'join_A':([tip,tip+6],[]),
             'join_B':([tip+3,tip+9],[]),'mixed':([tip],[1])}
    ledger=[]
    for name,(bits,holes) in catalog.items():
        for cut in range(-1,len(bits)+len(holes)):
            f=[a for i,a in enumerate(bits) if i!=cut]
            gone=[a for i,a in enumerate(holes,len(bits)) if i!=cut]
            tape=[(f,[0])]+[([],order)]*5
            for s in INPUTS:
                v=trial(B,0,0,s,len(tape),gone,tape)
                if cut<0:
                    if name in ('erase','east_A','east_B'):
                        assert v['reason']=='static_edge' and not v['K']
                    else:
                        assert v['loss'][:4]==[1,1,'parent',0] and not v['Ke'] and v['Kq']>=3
                else:
                    assert v['Ke']==v['K']>=3 and not v['loss'] and not v['reason']
                ledger.append([name,cut,s,f,gone,brief(v)])
    probes=[]
    for s in INPUTS:
        for ch in (-1,0,1):
            f=[] if ch==-1 else [tip+3*ch,tip+6+3*ch]
            tape=[(f,[]),(f,[0,1]),([],range(2,2*M)),([],order)]
            v=trial(B,0,0,s,len(tape),(),tape,trace=True)
            first=trial(B,0,0,s,2,(),tape[:2],trace=True)
            if ch==-1:
                ref=v;ref0=first
                assert v['Ke']==v['K']==1
            else:
                assert first['state']==ref0['state'] and v['state']==ref['state']
                assert v['events']==ref['events'] and v['K']==v['Kq']==1 and not v['Ke']
                assert v['loss'][:6]==[2,1,'parent',0,-1 if ch==0 else 0,-1 if ch==1 else 0]
                assert unpack(first['tags'])[0]==0
                assert unpack(first['tags'])[M]==(0 if ch==0 else 7)
            probes.append([s,ch,f,first,v])
    return dict(B=B,flips=edge,cells=cells,ledger=ledger,probes=probes)

def direct(B):
    n=B*B;d=B//2+1
    # Fabricate each class on a physically reachable tape (including noise).
    results=[]
    for s in INPUTS:
        old=word(s,0);new=nand(old)
        for why in ('premature','delivery_edge','alien_marker','static_plane','delivery_plane'):
            if why=='static_plane':bits=[6*i+1 for i in range(7*n+B,7*n+B+n//2)]
            elif why=='alien_marker':bits=[6*(3*n+y)+1 for y in range(d)]
            else:
                site=5*n if why=='premature' else 3*n
                idx=list(range(site,site+d))
                if why=='delivery_plane':idx.extend(range(B))
                bits=[6*i+j for i in sorted(idx) for j in range(6) if (old^new)&(1<<j)]
            v=trial(B,0,0,s,1,tape=[(bits,[])])
            assert v['reason']==why,(v['reason'],why)
            results.append([s,why,bits,brief(v)])
    return results

def hole_task(task):
    B,h,x,y,check=task
    hole={i*B+j for i in range(x,x+h) for j in range(y,y+h)}
    out=[];rr=x*B+y
    for s in INPUTS:
        v=ordered(B,s,4,hole)
        assert v['Ke']==v['K']==3 and not v['reason'] and not v['loss']
        out.append(brief(v))
    extra=[]
    if check:
        # separate non-matrix seeds via a fixed replay tape
        seed=4907300000000+10000*B+rr
        D=28*B*B
        for s in INPUTS:
            rand=random.Random(seed).random
            def one_window():
                for _ in range(D):yield int(rand()*D)
            tape=[([],one_window()) for _ in range(3000)]
            v=trial(B,0,0,s,len(tape),hole,tape,limit=2)
            assert v['Ke']==v['K']==2 and not v['reason'] and not v['loss']
            extra.append([seed,s,brief(v)])
    return [B,h,x,y,out,extra]

def hole_tasks():
    return [(B,h,x,y,(x,y) in {(0,0),(B-h,B-h),((B-h)//2,(B-h)//2),(0,(B-h)//2)})
            for B,h in [(6,1),(10,2),(14,2)] for x in range(B-h+1) for y in range(B-h+1)]

def mixed(B):
    pr,xy,_=board(B);D=len(pr)*2;result=[]
    for rep in range(48):
        seed=4907400000000+10000*B+rep
        rng=random.Random(seed)
        num=rep%(B//2)
        holes=sorted(rng.sample(range(B*B),num))
        usable=[i for i,v in enumerate(xy) if v not in holes]
        tape=[([],range(rng.randrange(D)))]
        for _ in range(B//2-1-num):
            tape.append(([6*rng.choice(usable)+rng.randrange(6)],
                         [rng.randrange(D) for _ in range(rng.randrange(1,D))]))
        tape.extend([([],range(D))]*7)
        runs=[]
        for s in INPUTS:
            v=trial(B,0,0,s,len(tape),holes,tape)
            assert not v['reason'] and not v['qloss'] and v['Kq']==v['K']>=3
            runs.append(brief(v))
        result.append([seed,holes,[a for a,_ in tape if a],runs])
    return result

def erase_bound(B):
    # Only a 2B period is needed. A dirty row touches a clean row unless
    # it is the outermost of two dirty rows at a physical boundary.
    data=[];worst=0;orphan=0
    for holes in itertools.chain(itertools.combinations(range(B*B),1),
                                  itertools.combinations(range(B*B),2)):
        dirty={j%B for j in holes}
        for y in sorted(dirty):
            if any(a not in dirty for a in range(max(0,y-1),min(B,y+2))):continue
            for t in range(2*B):
                def col(x):
                    c=x%(2*B)
                    return min(c,2*B-1-c)
                if col(t)*B+y in holes:continue
                for sign in (-1,1):
                    reach={y}
                    for k in range(1,5):
                        x=col(t+sign*k)
                        reach={j for a in sorted(reach) for j in (a-1,a,a+1)
                               if 0<=j<B and x*B+j not in holes}
                        if not reach:
                            assert k==1
                            orphan+=1
                            break
                        if reach-dirty:
                            worst=max(worst,k)
                            break
                    else:raise AssertionError((holes,y,t,sign))
    D=28*B*B
    ids=[i for i in range(2,D) if i not in (D-2*B,D-2*B+1)]
    tape=[([],ids)]*3+[([],[0,1])]+[([],range(D))]*4
    cells=[1,B,B+1]
    for s in INPUTS:
        for drop in range(-1,3):
            f=[u for j,u in enumerate(cells) if j!=drop]
            v=trial(B,0,0,s,len(tape),f,tape,trace=True)
            if drop<0:
                assert v['loss'][:6]==[4,1,'parent',0,0,0] and v['K']>v['Ke']==2
            else:
                assert not v['loss'] and not v['reason'] and v['Ke']==v['K']>=3
            data.append([s,drop,f,v])
    return dict(B=B,cases=B*B*(B*B+1)//2,max_path=worst,empty_directions=orphan,witness=data)

METRICS=('T','K','Te','Ke','Tq','Kq')
def cause(v,mode):
    lost=v.get(mode)
    return ('tag_'+lost[2]) if lost else v['reason'] or 'H'

def stats(rows):
    m=len(rows);B=rows[0]['B'];n=B*B
    def count(k):
        return dict(sorted(collections.Counter(cause(v,k) for v in rows).items()))
    sums={k:sum(v[k] for v in rows) for k in METRICS}
    ef=sum(((v['Te']-1)*28*n+v['loss'][1]) if v['loss'] else v['attempts'] for v in rows)
    out=dict(n=m,means={k:x/m for k,x in sums.items()},sums=sums,
             reasons=count('raw'),strict=count('loss'),quorum=count('qloss'),
             zero=sum(v['K']==0 for v in rows)/m,zero_e=sum(v['Ke']==0 for v in rows)/m,
             censored=count('raw').get('H',0)/m,censored_e=count('loss').get('H',0)/m,
             actual_actions=ef,bits=84*n,actions=28*n)
    out['per1000']=1000*sums['Ke']/sums['Te']
    out['per1000_q']=1000*sums['Kq']/sums['Tq']
    out['cost']=[x/sums['Ke'] if sums['Ke'] else None for x in (84*n*sums['Te'],28*n*sums['Te'],ef)]
    return out

def bootstrap(left,right,seed):
    # 24-bit fields sum without carries. Resample whole environments.
    names=('Te','Ke','Tq','Kq')
    def encode(group):
        z=0
        for v in group:
            for key in names:
                assert v[key]*N<1<<24
                z=(z<<24)+v[key]
        return z
    a=list(map(encode,left));b=list(map(encode,right))
    gen=random.Random(seed).random
    ds=[[] for _ in range(20)]
    for _ in range(REPS):
        x=sum(a[int(gen()*N)] for _ in range(N))
        y=sum(b[int(gen()*N)] for _ in range(N))
        for j in range(15,-1,-1):
            ds[j].append((y&16777215)-(x&16777215));x>>=24;y>>=24
        for j in range(4):
            ds[16+j].append(ds[j][-1]+ds[j+4][-1]+ds[j+8][-1]+ds[j+12][-1])
    out={'seed':seed}
    for i,s in enumerate(INPUTS+('all',)):
        out[s]={}
        for j,key in enumerate(names):
            total=sum(v[key] for rows in right for v in rows if s in (v['s'],'all'))
            total-=sum(v[key] for rows in left for v in rows if s in (v['s'],'all'))
            scale=N*(4 if i==4 else 1)
            out[s][key]=[q/scale for q in [total]+interval(ds[i*4+j])]
    return out

def summary(groups):
    stats_grid={};ci={}
    for p in LEVELS:
        for B in SIZES:
            sub=[groups[B,p,r] for r in range(N)]
            stats_grid['%d/%d'%(p,B)]={s:stats([v for g in sub for v in g if s in (v['s'],'all')])
                                       for s in INPUTS+('all',)}
        for a,b in zip(SIZES,SIZES[1:]):
            seed=BOOT+10000*p+a*100+b
            ci['%d/%d-%d'%(p,a,b)]=bootstrap([groups[a,p,r] for r in range(N)],
                                              [groups[b,p,r] for r in range(N)],seed)
    return stats_grid,ci

def check_group(group):
    u=group[0];B=u['B'];M=14*B*B
    assert [v['s'] for v in group]==list(INPUTS)
    for v in group:
        p=v['ppm'];s=v['s'];r=v['r']
        assert (B,p,r)==(v['B'],u['ppm'],u['r'])
        assert v['H']==horizon(p) and v['seed']==environment_seed(B,p,r)
        assert 1<=v['Te']<=v['Tq']<=v['T']<=v['H']
        assert 0<=v['Ke']<=v['Kq']<=v['K']
        assert v['attempts']==(v['T']-1)*2*M+v['pos']
        assert v['reason'] or (v['T']==v['H'] and v['pos']==2*M)
        w,t,st=(unpack(v[a]) for a in ('state','tags','stamps'))
        assert len(w)==M and len(t)==2*M and len(st)==8*M and max(w)<64 and max(t)<8
        assert fingerprint(w+t+st)==v['digest']
        tags=struct.unpack('<%di'%(2*M),st)
        path=stream(s,max(len(v['events'])+3,max(tags)))
        expected=[word(state,j) for j,state in enumerate(path)]
        for i,g in enumerate(tags):
            shift=3*(i>=M)
            assert (t[i]==7)==(g>=0) and g>=-1
            if g>=0:assert ((w[i%M]^expected[g])>>shift)&7==0
        kk=[0,0,0]
        for j,(win,pos,side,h,val) in enumerate(v['events']):
            assert side==j%2 and h==j//2+1 and val==expected[h]
            if side==0 and h>1:
                kk[0]+=1
                for l,k in enumerate(('loss','qloss'),1):
                    kk[l]+=int(not v[k] or [win,pos]<v[k][:2])
        assert kk==[v['K'],v['Ke'],v['Kq']]
        if not p:
            for key in u:
                if key not in ('s','state','digest','events'):assert v[key]==u[key],key
            assert [a[:4] for a in v['events']]==[a[:4] for a in u['events']]
        if not v['joins'] and not u['joins'] and not v['changes'] and not u['changes'] and v['T']==u['T']:
            assert w==bytes(x^word(s,0) for x in unpack(u['state']))
    return True

def deterministic(pool):
    audit=dict(small=small(),truth=truth(),holes=pool.map(hole_task,hole_tasks(),chunksize=1))
    for func in (bands,attacks,direct,mixed,erase_bound):
        audit[func.__name__]=pool.map(func,SIZES)
    return audit

def alignment():
    # Hold B back by a full service sweep on A. On the next lap serve
    # only A on the last section, try both join outputs, then release B.
    rows=[]
    for B in SIZES:
        D=28*B*B
        for s in INPUTS:
            parts=[range(0,D,2),range(D-2*B),range(D-2*B,D,2),
                   range(2*B),range(D-2*B+1,D,2),range(D)]
            results=[trial(B,0,0,s,j,tape=[([],x) for x in parts[:j]],trace=True)
                     for j in (1,3,4,6)]
            a,b,c,d=results
            assert not a['events'] and b['state']==c['state'] and b['proof']==c['proof']
            assert b['tags']==c['tags'] and b['stamps']==c['stamps']
            assert d['K']==d['Ke']==1
            rows.append([B,s,[brief(x) for x in results],b['proof'][-1],d['proof'][-1]])
    return rows

def key(v):
    return v['B'],v['ppm'],v['r']

def build(groups,audit):
    assert len(groups)==len(tasks())
    assert set(groups)==set(tasks())
    for k in tasks():check_group(groups[k])
    grid,ci=summary(groups)
    return dict(format='R49B.1',levels=LEVELS,sizes=SIZES,inputs=INPUTS,environments=N,
                seeds=[ROOT,BOOT],reps=REPS,indices=[499,19499],audit=audit,grid=grid,
                ci=ci,groups=[groups[k] for k in tasks()])

def write(groups,audit):
    doc=build(groups,audit)
    tmp=OUT.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(doc,ensure_ascii=False,allow_nan=False,sort_keys=True,
                              separators=(',',':'))+'\n',encoding='utf8')
    tmp.replace(OUT)


def integrity(doc):
    # Exhaustive channel exchange and common phase shift at the physical
    # filter. The asymmetric NAND/feedback transform is checked separately.
    def swap(v):
        return ((v&7)<<3)|(v>>3) if v<64 else v
    lut=gates()
    for k,v in enumerate(lut):
        a,b,c=k>>12,(k>>6)&63,k&63
        assert swap(v)==lut[(swap(a)<<12)+(swap(b)<<6)+swap(c)]
        assert lut[k^(9*4161)]==(v^9 if v<64 else v)
    for s in INPUTS:
        for phase in (0,1):
            assert JOIN[word(s,phase)]==word(target(s),phase^1)
    def inspect(x):
        if isinstance(x,dict) and 'digest' in x:
            sig,w,t,st=(x[a] for a in ('digest','state','tags','stamps'))
        elif isinstance(x,list) and len(x)==11 and isinstance(x[7],str) and len(x[7])==64:
            sig,w,t,st=x[7:]
        elif isinstance(x,(list,dict)):
            return sum(inspect(z) for z in (x.values() if isinstance(x,dict) else x))
        else:return 0
        raw,valid,heights=unpack(w),unpack(t),unpack(st)
        assert len(valid)==2*len(raw) and len(heights)==8*len(raw)
        assert fingerprint(raw+valid+heights)==sig
        return 1
    return inspect(doc['audit'])

def independent_ci(doc):
    # Recheck pooled differences using plain lists and random.choices.
    groups={key(g[0]):g for g in doc['groups']}
    for p in LEVELS:
        for a,b in zip(SIZES,SIZES[1:]):
            record=doc['ci']['%d/%d-%d'%(p,a,b)]
            rng=random.Random(record['seed'])
            data=[[tuple(sum(v[k] for v in groups[B,p,r]) for k in ('Te','Ke'))
                   for r in range(N)] for B in (a,b)]
            diffs=[[],[]]
            for _ in range(REPS):
                x,y=(rng.choices(rows,k=N) for rows in data)
                for j in (0,1):
                    diffs[j].append((sum(v[j] for v in y)-sum(v[j] for v in x))/(4*N))
            for j,k in enumerate(('Te','Ke')):
                assert interval(diffs[j])==record['all'][k][1:]

def verify(replay=False):
    doc=json.loads(OUT.read_text(encoding='utf8'))
    groups={key(g[0]):g for g in doc['groups']}
    assert len(groups)==len(doc['groups'])==len(tasks())
    for k in tasks():check_group(groups[k])
    grid,ci=summary(groups)
    assert grid==doc['grid'] and ci==doc['ci']
    print('audit arrays',integrity(doc),flush=True)
    if replay:
        independent_ci(doc)
        for B in SIZES:
            for p in LEVELS:
                for s,v in zip(INPUTS,groups[B,p,0]):
                    assert trial(B,p,0,s,horizon(p))==v
        assert doc['audit']['attacks']==[attacks(B) for B in SIZES]
        assert doc['audit']['truth']==truth()
    print('verified',len(groups),'environments',4*len(groups),'trajectories')

def run():
    with mp.get_context('spawn').Pool(POOL) as pool:
        groups={key(g[0]):g for g in pool.imap_unordered(job,tasks(),chunksize=1)}
        audit=deterministic(pool)
        audit['alignment']=alignment()
    write(groups,audit)
    verify()

if __name__=='__main__':
    if len(sys.argv)==1:run()
    elif sys.argv[1] in ('verify','replay'):verify(sys.argv[1]=='replay')
    elif sys.argv[1]=='one':
        B,p,r=map(int,sys.argv[2:5])
        print(json.dumps(trial(B,p,r,sys.argv[5],horizon(p)),sort_keys=True))
    else:raise SystemExit('usage: python3 -B scout_stage9b7.py [verify|replay|one B ppm r 00]')
