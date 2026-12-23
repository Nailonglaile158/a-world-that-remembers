"""Second transition implementation. Invert shifted bit sets, construct set intersections per channel."""
from functools import lru_cache

class Ref:
    def __init__(self,d,s,bare=False):
        self.bare=bare
        self.dim=d
        self.s=s
        self.channels=range(2*d)
        self.n=2*d
        self.witness={}
        for m in range(2**self.n):
            a=[(m>>i)&1 for i in self.channels]
            a=a*((d+1)//2)+[sum(a)%2]*(d//2)
            self.witness[m]=int(''.join(map(str,a[::-1])),2)
        self.inverse={v:k for k,v in self.witness.items()}

    @lru_cache(maxsize=60000)
    def cross(self,x):
        n=[]
        for i in self.channels:
            p=list(x)
            p[i//2]+=(-1)**i
            if self.s:
                p[i//2]%=self.s
            n.append(tuple(p))
        return tuple(n)+(x,)

    def encode(self, particles):
        plane={}
        labels={}
        for x,c in particles:
            labels.setdefault(x,set()).add(c)
            for y in self.cross(x):
                plane[y]=plane.get(y,0) | (2**c)
        if self.bare:
            return plane
        for x,a in labels.items():
            plane[x]+=self.witness[sum(2**i for i in a)]*2**self.n
        return plane

    def step(self, data):
        layers=[set() for _ in self.channels]
        for x,v in data.items():
            for c in self.channels:
                if (v>>c)&1:
                    layers[c].add(x)
        candidates={}
        count=0
        for i,L in enumerate(layers):
            region=set()
            for p in L:
                region.update(self.cross(p))
            for x in region:
                if len(L.intersection(self.cross(x)))>self.dim+1:
                    candidates.setdefault(x,[]).append(i)
                    count+=1
        emitted=[]
        hits=active=0
        for x,ls in candidates.items():
            sig=data.get(x,0)//(2**self.n)
            val=sum(2**i for i in ls)
            if self.bare:
                pass
            elif sig in self.inverse:
                ls=[i for i in ls if (self.inverse[sig]>>i)&1]
            elif bin(self.witness[val]^sig).count('1')>self.dim-1:
                continue
            send=ls
            if len(ls)>1:
                hits+=1
                send=[i+1 if i%2==0 else i-1 for i in ls]
                if sorted(send)!=ls:
                    active+=1
            for i in send:
                dest=list(x)
                dest[i//2]+=1 if i%2==0 else -1
                if self.s:
                    dest[i//2]%=self.s
                emitted.append((tuple(dest),i))
        return self.encode(emitted),sorted(emitted),hits,active,count
