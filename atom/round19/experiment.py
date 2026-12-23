"""Physical bits -> sparse push votes -> simultaneous streaming -> physical bits."""
from collections import Counter, defaultdict
from functools import lru_cache

def wt(x):
    return bin(x).count('1')

class Model:
    def __init__(self, d, side, bare=False):
        self.bare = bare
        self.d, self.n, self.side = d, 2*d, side
        self.h = (d+1)//2
        self.mask = (1 << self.n)-1
        self.width = self.n*(1+self.h)+d//2
        if bare:
            self.width = self.n
        self.guard = [self.word(i) for i in range(self.mask+1)]
        self.wt = [wt(i) for i in range(self.mask+1)]
        self.exact = {v:i for i,v in enumerate(self.guard)}
        self.theta = d+2

    def word(self, x):
        v = 0
        for j in range(self.h):
            v |= x << (j*self.n)
        if wt(x)%2:
            v |= ((1 << (self.d//2))-1) << (self.n*self.h)
        return v

    @lru_cache(maxsize=48000)
    def near(self,p):
        out = [p]
        for i in range(self.n):
            j = i//2
            x = p[j]+1-2*(i%2)
            out.append(p[:j]+((x%self.side if self.side else x),)+p[j+1:])
        return out

    def encode(self, particles):
        cells = defaultdict(int)
        for p,i in particles:
            cells[p] |= 1 << i
        data = defaultdict(int)
        for p,m in cells.items():
            if not self.bare:
                data[p] |= self.guard[m] << self.n
            for q in self.near(p):
                data[q] |= m
        return dict(data)

    def decode(self, data):
        votes = Counter()
        for p,v in data.items():
            x = v & self.mask
            while x:
                b = x & -x
                x -= b
                for q in self.near(p):
                    votes[q,b] += 1
        raw = defaultdict(int)
        for (p,b),v in votes.items():
            if v >= self.theta:
                raw[p] |= b
        selected = {}
        for p,m in raw.items():
            g = data.get(p,0) >> self.n
            if self.bare:
                pass
            elif g in self.exact:
                m &= self.exact[g]
            elif wt(g ^ self.guard[m]) >= self.d:
                m = 0
            if m:
                selected[p] = m
        return selected, sum(self.wt[m] for m in raw.values())

    def step(self, data):
        groups, raw = self.decode(data)
        out = []
        hits = turned = 0
        for p,m in groups.items():
            k = self.wt[m]
            hits += k>1
            t = ((m & 0x5555)<<1) | ((m & 0xaaaa)>>1)
            turned += k>1 and m != t
            while t:
                b = t & -t
                t -= b
                i = b.bit_length()-1
                out.append((self.near(p)[1+(i if k>1 else i^1)], i if k>1 else i^1))
        return self.encode(out), sorted(out), hits, turned, raw
