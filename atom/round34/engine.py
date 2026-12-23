"""Local raw transactions. Imports frozen pure-Python geometry and gates."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
from functools import lru_cache
import hashlib,struct
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage8_design'))
import scout_stage8a as s
from raw import DECODE
# R33 prepends R32 to sys.path. Keep this round first for multiprocessing.
sys.path.insert(0,str(ROOT))
C=(s.P8,s.P8,s.P18)
assert C[2]==(0,0x3f8f8,0x3c7c7)
D=(DECODE[8],DECODE[8],bytes(s.ext_decode(x) for x in range(1<<18)))
ALG=('P8','W8','P18')
def check():
    if not __debug__: raise RuntimeError('need assertions')
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        h,f=line.split()
        assert hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==h
@lru_cache(4)
def graph(L,f):
    G=s.Patch(L,f)
    G.order34=sorted(G.ids)
    G.byid={v:j for j,v in enumerate(G.order34)}
    return G

def calls(ids,t,plan,rng):
    if plan in ('D2','D3') and t%int(plan[1]): return []
    if plan[0]=='R':
        r=int(plan[1:])/100
        a=[i for i in ids if rng.random()<r]
    else:
        a=list(ids)
    if plan=='X25':
        b=[~i for i in a if rng.random()<.25]
    elif plan=='A3' and t%3:
        b=[]
    else:
        b=[~i for i in a]
    if plan[0]=='X':
        a.extend(b)
        rng.shuffle(a)
        return a
    rng.shuffle(a)
    rng.shuffle(b)
    return b+a

def conflicts(G,lv):
    # Index of local quarantine predicates. No repair is executed here.
    src={i for i in G.ids if lv[i]==3}
    for i,ns in G.near.items():
        if lv[i]!=0: continue
        h={j for j in ns if lv[j]==1}
        if not h: continue
        for v in ns:
            if lv[v]==2 and not G.sets[v].isdisjoint(h):
                src.update((i,v))
                src.update(G.sets[v]&h)
    banned=src.copy()
    for i in src: banned.update(G.near[i])
    return src,banned

class State:
    def __init__(self,G,u,k=None,vac=False):
        self.G,self.u,self.code,self.decode=G,u,C[u],D[u]
        self.ph,self.lv,self.k,self.words=G.start(ALG[u],k)
        if vac:self.words={}
        self.src=set()
        self.ban=set()
        self.dirty=False
        self.count=[0]*6  # R, written, C, success, accumulated exit, all exits
        self.warn=self.mem=False

    def update(self):
        if self.u==1:
            self.src,self.ban=conflicts(self.G,self.lv)
        self.dirty=True

    def flip(self,masks):
        shift=6 if self.G.full else 3
        changed=False
        for i,m in masks:
            x=m&((1<<shift)-1)
            if x:self.words[i]=self.words.get(i,0)^x
            a=m>>shift
            if a:
                self.ph[i]^=a
                v=self.decode[self.ph[i]]
                if v!=self.lv[i]:
                    changed=True
                    self.lv[i]=v
        if changed:self.update()

    def lock(self):
        if not self.dirty:return None
        cause=s.lock(self.G,self.lv)
        if not cause:
            self.dirty=False
            return None
        if self.u==1 and any(s.witness(self.G,i,self.ph,self.lv)!=None for i in self.src):
            return None
        return cause

    def run(self,ops,data=True):
        G,u,ph,lv,k,w=self.G,self.u,self.ph,self.lv,self.k,self.words
        code=self.code
        near=G.near
        ban=self.ban
        local=G.dev.local
        rr=rw=cc=cw=0
        for i in ops:
            if i<0:
                rr+=1
                i=~i
                a=lv[i]
                if u==2:
                    if a!=3 and ph[i]!=code[a]:
                        ph[i]=code[a]
                        rw+=1
                elif u==1 and i in self.src and s.repair(G,i,'W8',ph,lv):
                    rw+=1
                    self.update()
                    ban=self.ban
                continue
            cc+=1
            a=lv[i]
            if a==3 or i in ban:continue
            z=(a+2)%3
            for j in near[i]:
                if lv[j]==z or lv[j]==3:break
            else:
                cw+=1
                if data:
                    if k[i]%3!=a or any(k[j]-k[i]!=(lv[j]-a)%3 for j in near[i]):
                        self.warn=True
                    v,g,o=local[i&1](i,w,lv,a)
                    if i in G.box and (o!=G.clean(i,k[i]) or g or v!=G.word(i,k[i]+1)):
                        self.mem=True
                    w[i]=v
                    k[i]+=1
                lv[i]=(a+1)%3
                ph[i]=code[lv[i]]
        self.count[0]+=rr
        self.count[1]+=rw
        self.count[2]+=cc
        self.count[3]+=cw

    def blob(self):
        size=3 if self.u==2 else 1
        out=bytearray()
        for i in self.G.order34:
            out.extend(self.ph[i].to_bytes(size,'little'))
            x=self.words.get(i,0)
            out.extend(struct.pack('<IB',self.k[i],x&7))
            if self.G.full:out.append(x>>3)
        return bytes(out)

    def load(self,buf):
        q=0
        for i in self.G.order34:
            n=3 if self.u==2 else 1
            self.ph[i]=int.from_bytes(buf[q:q+n],'little')
            self.lv[i]=self.decode[self.ph[i]]
            q+=n
            self.k[i],x=struct.unpack_from('<IB',buf,q)
            q+=5
            if self.G.full:
                x|=buf[q]<<3
                q+=1
            self.words[i]=x
        assert q==len(buf)
        self.update()
