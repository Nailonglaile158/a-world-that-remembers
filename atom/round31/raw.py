"""R31 local rule. Internal data byte = curr | prev<<3, separately from phase."""
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import struct

ROOT = Path(__file__).resolve().parent
X,Y,L,R,U = (-1,0,0),(0,0,1),(-2,0,0),(1,0,0),(0,0,0)
K = (X,R,(0,-1,1),Y,(1,-1,1),(1,0,1))
CODE = {5:(0,28,19),8:(0,248,199)}
def pop(x):
    return bin(x).count('1')
DECODE = {b:bytes(next((i for i,c in enumerate(v) if pop(m^c) <= (1 if b==5 else 2)),3)
                  for m in range(1 << b)) for b,v in CODE.items()}

def js(x):
    return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()

def sha(b):
    return hashlib.sha256(b).hexdigest()

def dump(name,x):
    (ROOT/name).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n')

def pack(w,a,b):
    return a | (b<<1) | ((a^b)<<2 if w==3 else 0)

def face(x,y):
    return ((x,y,0),(x+1,y,1),(x,y+1,0),(x,y,1))

def paths(e):
    x,y,z=e
    return ((e,),)+tuple(tuple(t for t in f if t!=e) for f in (face(x,y),face(x-z,y-1+z)))

def window(e):
    return set().union(*paths(e))

def data(e):
    x,y,z=e
    return {(i+x,j+y,t) for a,b,c,d,t in
            ((-2,2,-1,1,z),((-2,1,-1,2,0) if z else (-2,3,-1,0,1)))
            for i in range(a,b+1) for j in range(c,d+1)}

def delta(e,D):
    return e[0]*2+e[1]*D+e[2]

def ports(z,full):
    i=(0,0,z)
    return data(i) if full else set().union(*(data(j) for j in window(i)))

@lru_cache(None)
def adj(D,full,z):
    a = ports(z,full) | {(-x,-y,t) for t in (0,1) for x,y,u in ports(t,full) if u==z}
    assert len(a)==(35 if full else (45 if z else 49))
    return tuple(sorted(delta(i,D)-z for i in a if i!=(0,0,z)))

class Grid:
    def __init__(self,box):
        self.box=box
        x,X0,y,Y0=box
        self.D=2*(X0-x+1)
        self.n=self.D*(Y0-y+1)
        self.special=tuple(self.id(i) for i in (L,X,Y,U,R))
    def id(self,e):
        return delta(e,self.D)-self.box[0]*2-self.box[2]*self.D
    def pos(self,i):
        y,x=divmod(i,self.D)
        return x//2+self.box[0],y+self.box[2],x%2

def measure(words,i,D,w,slot=0):
    # Read the two logical channels of a specific physical slot.
    scores=[0,0]
    for path in paths((0,0,i&1)):
        v=0
        for e in path:
            v ^= (words.get(i+delta(e,D)-(i&1),0)>>slot)&7
        a,b,c=v&1,(v>>1)&1,v>>2
        scores[0]+=a+((b^c) if w==3 else 0)
        scores[1]+=b+((a^c) if w==3 else 0)
    t=4 if w==3 else 2
    return (scores[0]>=t)+2*(scores[1]>=t),tuple(scores)

def kernel(D,z,w,full,heal):
    # Compile relative wiring once. Cache only by selected words and leader flags.
    e=(0,0,z)
    p=sorted(ports(z,full))
    offsets=tuple(delta(j,D)-z for j in p)
    ID={j:k for k,j in enumerate(p)}
    own=ID[e]
    def route(j):
        return tuple(tuple(ID[t] for t in r) for r in paths(j))
    def vertex(x,y):
        return tuple(ID[j] for j in ((x-2,y,0),(x-1,y,0),(x,y,0),(x+1,y,0),
                                      (x,y-1,1),(x,y,1),(x-1,y-1,1),(x-1,y,1)))
    def ends(j):
        x,y,t=j
        return vertex(x,y),vertex(x+1-t,y+t)
    target = window(e) if heal and not full else {e}
    gmap={ID[j]:ends(j) for j in target}
    needed={k for pair in gmap.values() for row in pair for k in row}
    routes={k:route(p[k]) for k in needed}
    bpath=route(e)
    cutoff=2 if w==2 else 4
    # bit pair encodes the two independent samples of one logical channel
    def samples(x):
        a,b,c=x&1,(x>>1)&1,(x>>2)&1
        return (a+2*(b^c),b+2*(a^c)) if w==3 else (a,b)
    table=[samples(v) for v in range(8)]
    table+= [t[::-1] for t in table]
    count=(0,1,1,2)
    def vote(r,vals):
        (i,),(a,b,c),(d,f,g)=r
        return int(count[vals[i]]+count[vals[a]^vals[b]^vals[c]]+
                   count[vals[d]^vals[f]^vals[g]]>=cutoff)
    @lru_cache(16384)
    def evaluate(key):
        vals=[table[x][0] for x in key]
        q={k:vote(r,vals) for k,r in routes.items()}
        def phi(row):
            ll,l,r,rr,d,u,f,t=map(q.__getitem__,row)
            return ll*l*(1-d)^r*rr^d*u*(1-l)*(1-r)^f*t*(1-ll)*(1-l)
        def grad(j):
            a,b=gmap[j]
            return phi(a)^phi(b)
        g=grad(own)
        old=key[own]
        if heal:
            vb=[table[x][1] for x in key]
            if not full:
                for j in gmap:
                    if key[j]&8 and grad(j):
                        vb[j]^=3 if w==3 else 1
            a,b=q[own],vote(bpath,vb)
            new=pack(w,b^g,a)
            old=pack(w,a,b)
        else:
            new=((old>>1)&1)^g^((old&1)<<1)
            if w==3:
                new|=(old&4)^(g<<2)
        return new | (old<<3 if full else 0),g,old
    def call(i,words,level,center):
        d=words.get
        k=(center+1)%3
        if full:
            key=bytes((d(i+t,0)>>3) if level[i+t]==k else (d(i+t,0)&7) for t in offsets)
        else:
            key=bytes(d(i+t,0) | (8 if level[i+t]==k else 0) for t in offsets)
        return evaluate(key)
    return call

class Device:
    def __init__(self,grid,w,full,heal,b):
        self.grid=grid
        self.D=grid.D
        self.w,self.full,self.heal,self.b=w,full,heal,b
        self.adj=[adj(self.D,full,z) for z in range(2)]
        self.local=[kernel(self.D,z,w,full,heal) for z in range(2)]
        self.mask=(1<<w)-1
        self.shift=w*(1+int(full))
    def init(self,initial):
        return {i:v+(v<<3 if self.full else 0) for i,v in initial if v}
    def flip(self,words,i,m):
        x=m&self.mask
        if self.full:
            x|=((m>>self.w)&self.mask)<<3
        x^=words.get(i,0)
        if x:
            words[i]=x
        else:
            words.pop(i,None)
        return m>>self.shift
    def step(self,i,words,phase,level,k):
        c=level[i]
        if c==3:
            return False
        for t in self.adj[i&1]:
            if level[i+t]==3 or level[i+t]==(c-1)%3:
                return False
        v,g,old=self.local[i&1](i,words,level,c)
        if v:
            words[i]=v
        else:
            words.pop(i,None)
        level[i]=(c+1)%3
        phase[i]=CODE[self.b][level[i]]
        k[i]+=1
        return True

def frame(full,phase,k,words):
    n=len(k)
    stride=6+int(full)
    h=bytearray(stride*n)
    h[::stride]=phase
    # Every input in this archive has a maximum per-point count below 256.
    h[1::stride]=k
    for i,v in words.items():
        h[stride*i+5]=v&7
        if full:
            h[stride*i+6]=v>>3
    return sha(h)
