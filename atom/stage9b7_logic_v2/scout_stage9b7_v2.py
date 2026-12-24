#!/usr/bin/env python3
"""R49B-2 guarded quorum folded NAND scout. Run with python3 -B scout_stage9b7_v2.py."""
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
ROOT = 4927000000000
BOOT = 4927990000
POOL = max(1, (os.cpu_count() or 2) // 2)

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

# A local stencil spans the previous folded section up to six rows
# on each side. Missing boundary pins may be replaced by pins out
# to distance 12; permanent erasures retain their declared pin.
OFFSETS=(0,)+tuple(d for j in range(1,13) for d in (-j,j))
@lru_cache(None)
def fan(B):
    return tuple(tuple(14*B*B-B+y+d for d in OFFSETS if 0<=y+d<B)[:13]
                 for y in range(B))

@lru_cache(None)
def windows(B):
    return tuple((min(c),max(c)+1,len(c)//2) for c in fan(B))

def guarded(w,i,pr,B):
    v=joint(*(w[j] for j in pr[i]))
    if i<B and v<WAIT:
        lo,hi,need=windows(B)[i]
        if w.count(v,lo,hi)<=need:return WAIT
    return v

def faults(rand,den,m):
    f=int(math.log1p(-rand())/den)
    while f<m:
        yield f
        f+=1+int(math.log1p(-rand())/den)

def unanimous(w,pins):
    left={w[i]&7 for i in pins if not w[i]&4}
    right={w[i]>>3 for i in pins if not w[i]&32}
    if not left or not right:return EMPTY
    if len(left)>1 or len(right)>1:return WAIT
    a=left.pop();b=right.pop()
    return WAIT if (a^b)&1 else a+8*b

def route(w,pr,B,seven=False):
    # Serialized pair refresh, two distinct actions with identical parents.
    for start in (0,len(w)//2):
        z=w[:]
        for k in range(2*len(w)//B):
            j=(start+k*B)%len(w)
            for i in range(j,j+B):
                v=unanimous(z,fan(B)[i][:7]) if seven and i<B else guarded(z,i,pr,B)
                if v==WAIT:continue
                if v==EMPTY:z[i]|=36
                else:z[i]=nand(v) if i<B else v
            if not z[j]&36 and (z[j]^z[j]>>3)&1==0 and z.count(z[j],j,j+B)==B:
                return [start,k+1]
    raise AssertionError('no restart witness')

def trial(B,ppm,r,s,H,holes=(),tape=None,limit=0,trace=False,sparse=None,pilot=False):
    n=B*B;M=14*n;D=2*M;half=B//2
    seven=pilot==2
    seed=environment_seed(B,ppm,r)+(50000000000 if seven else 60000000000 if pilot else 0)
    noise=random.Random(seed).random;act=random.Random(seed+1).random
    den=math.log1p(-ppm/1e6)
    pr,xy,area=board(B);lut=gates();join=JOIN;contacts=fan(B);win=windows(B)
    if seven:contacts=tuple(row[:7] for row in contacts)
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
        routes.append([t,pos,route(w,pr,B,seven)]);anchor=-M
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
            if i<B and seven:v=unanimous(w,contacts[i])
            elif i<B and v<64:
                lo,hi,threshold=win[i]
                if w.count(v,lo,hi)<=threshold:continue
            if v==64:continue
            old=w[i]
            if v==65:
                if ch:new=old|32;tb[i]=-1;lb[i]=0
                else:new=old|4;ta[i]=-1;la[i]=0
            else:
                if i<B:
                    # Evidence never enters the gate. Prioritize a complete
                    # parent of the phase-compatible, admissible generation.
                    low=h-2+side
                    need=low+((v^low)&1)
                    ha=hb=-1
                    for ix in contacts[i]:
                        if not seven and w[ix]!=v:continue
                        if ha<0 or ta[ix]==need:ha=ta[ix]
                        if hb<0 or tb[ix]==need:hb=tb[ix]
                        if ha==hb==need:break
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

LEVELS=(0,10500,17000)
def horizon(p):
    return 6144 if p else 1500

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
            if not x:
                f0,f1,thr=windows(B)[u>>1]
                if sum(min(fronts[a:a+2])>=g for a in range(2*(f0%B),2*((f1-1)%B+1),2))<=thr:continue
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
    v=guarded(w,i,pr,B)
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
    M=14*B*B;D=2*M;n=B*B;d=(B+1)//2;order=range(D)
    edge=[6*(7*n+y)+1 for y in range(d)]
    cells=[(B-1)*B+y for y in range(d)]
    tip=6*(M-B)+1
    catalog={'east_A':(edge,[]),'east_B':([v+3 for v in edge],[]),
             'erase':([],cells),'two_A':([tip,tip+6],[]),
             'two_B':([tip+3,tip+9],[]),'mixed_pair':([tip],[1])}
    ledger=[]
    for name,(bits,holes) in catalog.items():
        for cut in range(-1,len(bits)+len(holes)):
            f=[a for i,a in enumerate(bits) if i!=cut]
            gone=[a for i,a in enumerate(holes,len(bits)) if i!=cut]
            tape=[(f,[0,1])]+[([],order)]*6
            for s in INPUTS:
                v=trial(B,0,0,s,len(tape),gone,tape,trace=True)
                if cut<0 and name in ('erase','east_A','east_B'):
                    assert v['reason']=='static_edge' and not v['K']
                else:
                    assert v['Ke']==v['K']==v['Kq']>=3 and not v['loss'] and not v['reason']
                    if cut<0:assert all(z[0]>1 for z in v['proof'])
                ledger.append([name,cut,s,f,gone,brief(v)])
    probes=[]
    for s in INPUTS:
        for ch in (-1,0,1,2,3):
            # ch=2,3 covers the old two-parent double-flip probe.
            pins=fan(B)[0] if ch<2 else fan(B)[0][:2]
            f=[] if ch<0 else [6*j+1+3*(ch%2) for j in pins]
            tape=[(f,[]),(f,[0,1]),([],range(D-2*B,D)),([],order),([],order)]
            v=trial(B,0,0,s,len(tape),(),tape,trace=True)
            first=trial(B,0,0,s,2,(),tape[:2],trace=True)
            if ch==-1:ref=v;ref0=first
            assert first['state']==ref0['state'] and v['state']==ref['state']
            assert v['events']==ref['events'] and v['K']==v['Kq']==1
            if ch in (0,1):
                assert v['loss'][:6]==[2,1,'parent',0,-1 if ch==0 else 0,-1 if ch==1 else 0]
                assert not v['Ke'] and unpack(first['tags'])[0]==0
                assert unpack(first['tags'])[M]==(0 if ch==0 else 7)
            else:assert v['Ke']==1 and not v['loss']
            probes.append([s,ch,f,first,v])
    return dict(B=B,flips=edge,cells=cells,ledger=ledger,probes=probes)

def islands(B):
    D=28*B*B
    results=[]
    # Sweep while holding the tip at the two sides of the western seam.
    # Include holes with survivors adjacent to the tip (which can stall
    # the sweep) and always release them in the fair suffix.
    for y in (0,B-1):
        sign=1 if y==0 else -1
        cells=[x*B+y+sign*j for x in range(3) for j in range(2) if x or j]
        idx=[i for i in range(D) if i//2 not in (y,D//2-B+y)]
        original=sorted([cells[0],cells[1],cells[2]])
        configs=[sorted(c) for k in (3,4) for c in itertools.combinations(cells,k)]
        configs.extend([original[:j]+original[j+1:] for j in range(3)])
        for holes in configs:
            for runs in ((3,6) if holes==original else (3,)):
                for s in INPUTS:
                    tape=[([],idx)]*runs+[([],[2*y,2*y+1])]+[([],range(D))]*7
                    v=trial(B,0,0,s,len(tape),holes,tape,trace=True)
                    assert not v['reason'] and not v['loss'] and v['Ke']==v['K']>=3
                    test=[z for z in v['proof'] if z[0]==runs+1]
                    if holes==original:
                        assert sum(ev[0]<=runs for ev in v['events'])==2*runs
                        if runs==3 or s=='00':assert not test
                        else:assert len(test)==1 and test[0][4:6]==[runs,runs]
                    results.append([y,holes,runs,s,test,brief(v)])
    return dict(B=B,cases=results)

def ceiling():
    # B=16 lies beyond the protection of the fixed quorum. A lost
    # quorum at the corner can prevent even physical progress.
    B=16;M=14*B*B;D=2*M
    pins=[6*(M-B+y)+1 for y in range(7)]
    cuts=list(range(1,8));pr,xy,_=board(B)
    rows=[]
    for s in INPUTS:
        for kind in ('flip','erase'):
            for drop in range(-1,7):
                f=[a for j,a in enumerate(pins) if j!=drop and kind=='flip']
                holes=[a for j,a in enumerate(cuts) if j!=drop and kind=='erase']
                tape=[(f,[0])]+[([],range(D))]*6
                v=trial(B,0,0,s,len(tape),holes,tape,trace=True)
                if drop>=0:assert not v['loss'] and not v['reason'] and v['Ke']>=3
                elif kind=='flip':
                    assert v['loss'][:6]==[1,1,'parent',0,-1,0] and v['Ke']==0
                else:
                    w=unpack(v['state'])
                    assert not v['K'] and not v['reason']
                    assert all(w[i]==local(w,i,c,pr,B) for i in range(M) if xy[i] not in holes for c in (0,1))
                rows.append([s,kind,drop,brief(v)])
    return dict(B=B,bits=pins,cells=cuts,rows=rows)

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
        seed=4957300000000+10000*B+rr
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
        seed=4957400000000+10000*B+rep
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
            assert not v['reason'] and not v['loss'] and v['Ke']==v['K']>=3
            runs.append(brief(v))
        result.append([seed,holes,[a for a,_ in tape if a],runs])
    return result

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
    for func in (bands,attacks,direct,mixed,islands,join_only):
        audit[func.__name__]=pool.map(func,SIZES)
    audit["ceiling"]=ceiling()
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
    return dict(format='R49B.2',levels=LEVELS,sizes=SIZES,inputs=INPUTS,environments=N,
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
            data=[[tuple(sum(v[k] for v in groups[B,p,r]) for k in ('Te','Ke','Tq','Kq'))
                   for r in range(N)] for B in (a,b)]
            diffs=[[],[],[],[]]
            for _ in range(REPS):
                x,y=(rng.choices(rows,k=N) for rows in data)
                for j in range(4):
                    diffs[j].append((sum(v[j] for v in y)-sum(v[j] for v in x))/(4*N))
            for j,k in enumerate(('Te','Ke','Tq','Kq')):
                assert interval(diffs[j])==record['all'][k][1:]

def join_only(B):
    M=14*B*B;D=2*M
    q=len(fan(B)[0])//2+1
    rows=[]
    for ch in (0,1):
        pins=[6*(M-B+y)+1+3*ch for y in range(q)]
        for drop in range(-1,q):
            f=[u for j,u in enumerate(pins) if j!=drop]
            for s in INPUTS:
                tape=[(f,[0,1])]+[([],range(D))]*6
                v=trial(B,0,0,s,len(tape),tape=tape,trace=True)
                if drop<0:
                    assert v['loss'][:6]==[1,1,'parent',0,-1 if ch==0 else 0,-1 if ch==1 else 0]
                    assert not v['Ke']
                else:
                    assert v['loss'] is None and not v['reason'] and v['Ke']>=3
                rows.append([ch,drop,s,f,brief(v)])
    return dict(B=B,quorum=q,rows=rows)

def raw_reference(v):
    # Separate scalar implementation, using only archived stopping time.
    # No parent table, gate LUT, monitor logic, or labels from the engine.
    B=v['B'];N0=14*B*B;seed=v['seed']
    a,b=map(int,v['s'])
    data=[2*a+16*b]*N0
    rng=random.Random(seed);actions=random.Random(seed+1)
    steps=range(2*N0)
    ln=math.log1p(-v['ppm']/1000000)
    parents=[];wide=[]
    for i in range(N0):
        col,y=divmod(i,B)
        j=(col-1)%(14*B)*B
        parents.append([j+u for u in range(max(0,y-1),min(B,y+2))])
        if not col:
            wide.append([j+u for u in sorted(range(B),key=lambda t:(abs(t-y),t))[:13]])
    flips=changes=joins=0
    for t in range(1,v['T']+1):
        loc=-1
        while ln:
            loc+=1+math.floor(math.log1p(-rng.random())/ln)
            if loc>=6*N0:break
            data[loc//6]^=1<<(loc%6);flips+=1
        for f in actions.choices(steps,k=v['pos'] if t==v['T'] else 2*N0):
            i,c=divmod(f,2)
            x={data[j]%8 for j in parents[i] if data[j]%8<4}
            y={data[j]//8 for j in parents[i] if data[j]//8<4}
            if not x or not y:new=data[i]|(4<<(3*c))
            else:
                if len(x)!=1 or len(y)!=1:continue
                left=x.pop();right=y.pop()
                if left%2!=right%2:continue
                if i<B:
                    if 2*sum(data[j]==left+8*right for j in wide[i])<=len(wide[i]):continue
                    q=1-left%2
                    left,right=q+2*int(not (left>=2 and right>=2)),q+2*(left//2)
                    joins+=1-c
                new=data[i]%8+8*right if c else data[i]//8*8+left
            if new!=data[i]:
                changes+=1;data[i]=new
    assert bytes(data)==unpack(v['state'])
    assert [flips,changes,joins]==[v['flips'],v['changes'],v['joins']]
    return [key(v),v['s'],fingerprint(bytes(data))]

def reference_set(doc):
    return [v for g in doc['groups'] for v in g if v['ppm']==10500 and
            ((v['B'] in (6,10) and v['r']==0) or (v['B']==14 and v['r']==1))]

def replay_one(v):
    assert trial(v['B'],v['ppm'],v['r'],v['s'],v['H'])==v
    return True

def verify(replay=False):
    doc=json.loads(OUT.read_text(encoding='utf8'))
    groups={key(g[0]):g for g in doc['groups']}
    assert len(groups)==len(doc['groups'])==len(tasks())
    assert [key(g[0]) for g in doc['groups']]==tasks()
    assert doc['seeds']==[ROOT,BOOT] and doc['indices']==[499,19499] and doc['reps']==REPS
    assert len(doc['audit']['pilots'])==len(pilot_tasks())
    seeds=[g[0]['seed'] for g in doc['groups']]+[v['seed'] for v in doc['audit']['pilots']]
    assert len(set(seeds+[a+1 for a in seeds]))==2*len(seeds)
    for B in range(2,41):
        for y,pins in enumerate(fan(B)):
            a,z,thr=windows(B)[y]
            assert list(range(a,z))==sorted(pins) and len(pins)==min(13,B)
            assert all(abs(j%B-y)<=12 for j in pins)
            assert set(board(B)[0][y]).issubset(pins)
            assert min(thr+1,len(pins)-thr)==min(7,(B+1)//2)
    for g in doc['groups']:
        for v in g:
            if v['loss'] and v['loss'][2]=='parent':
                assert len(v['loss'])==7
    for k in tasks():check_group(groups[k])
    grid,ci=summary(groups)
    assert grid==doc['grid'] and ci==doc['ci']
    print('audit arrays',integrity(doc),flush=True)
    if replay:
        independent_ci(doc)
        replay_rows=[v for g in doc['groups'] for v in g if v['r']==0]
        with mp.get_context('spawn').Pool(POOL) as pool:
            assert pool.map(pilot_job,pilot_tasks())==doc['audit']['pilots']
            assert all(pool.map(replay_one,replay_rows))
            print("raw reference",pool.map(raw_reference,reference_set(doc)))
        assert doc['audit']['attacks']==[attacks(B) for B in SIZES]
        assert doc['audit']['truth']==truth()
    print('verified',len(groups),'environments',4*len(groups),'trajectories')

def pilot_job(t):
    variant,B,p,r=t
    return trial(B,p,r,INPUTS[r%4],1800,pilot=variant)

def pilot_tasks():
    return [(variant,B,p,r) for variant,levels in ((2,(10000,11000,12000)),(1,(10000,10500,11000)))
            for p in levels for B in SIZES for r in range(6)]

def run():
    with mp.get_context('spawn').Pool(POOL) as pool:
        pilots=pool.map(pilot_job,pilot_tasks())
        groups={key(g[0]):g for g in pool.imap_unordered(job,tasks(),chunksize=1)}
        audit=deterministic(pool)
        audit['alignment']=alignment()
        audit['pilots']=pilots
    write(groups,audit)
    verify()

if __name__=='__main__':
    if len(sys.argv)==1:run()
    elif sys.argv[1] in ('verify','replay'):verify(sys.argv[1]=='replay')
    elif sys.argv[1]=='reference':
        with mp.get_context('spawn').Pool(POOL) as pool:
            print(pool.map(raw_reference,reference_set(json.loads(OUT.read_text()))))
    elif sys.argv[1]=='one':
        B,p,r=map(int,sys.argv[2:5])
        print(json.dumps(trial(B,p,r,sys.argv[5],horizon(p)),sort_keys=True))
    else:raise SystemExit('usage: python3 -B scout_stage9b7_v2.py [verify|replay|reference|one B ppm r 00]')
