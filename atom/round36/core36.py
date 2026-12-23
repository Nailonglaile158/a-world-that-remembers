"""Shared local rules. All writes and outputs are confined to the caller's instance."""
import sys
sys.dont_write_bytecode=True
import hashlib,struct,csv
from pathlib import Path
from functools import lru_cache
from random import Random
from math import log1p
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage8c_design'))
import scout_stage8c as r
sys.path.insert(0,str(ROOT))
eng=r.eng
s=r.s
K,X,Y,Q,U=r.K,r.X,r.Y,(0,-1,1),r.raw.U
CODE=r.P18
DEC=eng.D[2]
SEED=3608100
PLANS=('D1','D3','R25','X25')
H=512
def sha(data):return hashlib.sha256(data).hexdigest()
def check():
    if not __debug__:raise RuntimeError('Run without -O')
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        h,n=line.split()
        assert sha((ROOT/n).read_bytes())==h
    eng.check()
def save(name,rows):
    with (ROOT/name).open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def load(name):
    with (ROOT/name).open() as fp:return list(csv.DictReader(fp))

class Board:
    def __init__(self,L,f,m,heights=None):
        self.G=G=eng.graph(L,f)
        self.ids=G.order34
        self.f,self.m,self.w=f,m,r.WIDTH[m]
        self.b=self.w*(1+f)
        self.ph,self.lv,self.k,_=G.start('P18',heights)
        self.words=[0]*G.grid.n
        for i in G.box:self.words[i]=r.pair(m,f,self.k[i])
        self.local=r.gates(G.grid.D,m,f)
        self.attempts=self.success=self.maintenance=self.repairs=0
        self.alarm=self.memory=False

    def noise(self,p,phase,data):
        # Generate sparse bit indices. Every service window is simulated.
        den=log1p(-p)
        ids=self.ids
        changed=False
        j=int(log1p(-phase())/den)
        while j<len(ids)*18:
            i=ids[j//18]
            end=(j//18+1)*18
            while j<end:
                self.ph[i]^=1<<(j%18)
                j+=1+int(log1p(-phase())/den)
            a=DEC[self.ph[i]]
            if self.lv[i]!=a:changed=True
            self.lv[i]=a
        if data:
            b=self.b
            j=int(log1p(-data())/den)
            while j<len(ids)*b:
                self.words[ids[j//b]]^=1<<(j%b)
                j+=1+int(log1p(-data())/den)
        return changed

    def flip(self,i,mask):
        self.words[i]^=mask&((1<<self.b)-1)
        self.ph[i]^=mask>>self.b
        self.lv[i]=DEC[self.ph[i]]

    def probe(self):
        eligible=0
        bad=False
        for i in self.G.box:
            if s.allowed(self.G,i,self.lv):
                eligible+=1
                old=self.local[i&1](i,self.words,self.lv,self.lv[i])[2]
                bad|=old!=r.clean(self.m,self.k[i])
        return eligible,bad

    def run(self,ops,data=True,track=None,skew=True):
        G=self.G
        near=G.near
        k,w,lv,ph=self.k,self.words,self.lv,self.ph
        local,m,f=self.local,self.m,self.f
        for i in ops:
            if i<0:
                i=~i
                self.maintenance+=1
                if lv[i]<3 and ph[i]!=CODE[lv[i]]:
                    self.repairs+=1
                    ph[i]=CODE[lv[i]]
                continue
            self.attempts+=1
            a=lv[i]
            if a<3:
                low=(a+2)%3
                for j in near[i]:
                    if lv[j]==3 or lv[j]==low:break
                else:
                    if skew and (k[i]%3!=a or any(k[j]-k[i]!=(lv[j]-a)%3 for j in near[i])):
                        self.alarm=True
                    if data:
                        v,g,o=local[i&1](i,w,lv,a)
                        if i in G.box and (o!=r.clean(m,k[i]) or g or v!=r.pair(m,f,k[i]+1)):
                            self.memory=True
                        w[i]=v
                    k[i]+=1
                    lv[i]=(a+1)%3
                    ph[i]=CODE[lv[i]]
                    self.success+=1
                    continue
            if track is not None:track[i]+=1

    def blob(self):
        result=bytearray()
        for i in self.ids:
            result.extend(self.ph[i].to_bytes(3,'little'))
            result.extend(struct.pack('<IB',self.k[i],self.words[i]&((1<<self.w)-1)))
            if self.f:result.append(self.words[i]>>self.w)
        return bytes(result)
    def restore(self,buf):
        assert len(buf)==(8+self.f)*len(self.ids)
        for j,i in enumerate(self.ids):
            x=int.from_bytes(buf[j*(8+self.f):(j+1)*(8+self.f)],'little')
            self.ph[i]=x&0xffffff
            self.lv[i]=DEC[self.ph[i]]
            self.k[i]=(x>>24)&0xffffffff
            self.words[i]=((x>>56)&255)|((x>>64)<<self.w)
        assert self.blob()==buf

def cut(f,m,age=4,L=12):
    G=eng.graph(L,f)
    h=[age]*G.grid.n
    for e in r.fld.LEFT:h[G.grid.id(e)]-=1
    for e in r.fld.RIGHT:h[G.grid.id(e)]+=1
    return Board(L,f,m,h)

def layer_order(z,prefix,rng):
    a,b,c=[],[],[]
    for i in z.ids:
        e=z.G.grid.pos(i)
        if e in r.fld.LEFT:a.append(i)
        elif e in r.fld.RIGHT:c.append(i)
        elif e not in prefix:b.append(i)
    for q in (a,b,c):rng.shuffle(q)
    return a+[z.G.grid.id(e) for e in prefix]+b+c

def delta(z):
    return {i:x^ (r.pair(z.m,z.f,z.k[i]) if i in z.G.box else 0)
            for i in z.ids for x in [z.words[i]] if x!=(r.pair(z.m,z.f,z.k[i]) if i in z.G.box else 0)}
