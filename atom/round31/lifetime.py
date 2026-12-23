"""Independent first-passage experiment. No raw replay inputs used."""
from pathlib import Path
from math import comb, fsum, log, log1p
from random import Random
from statistics import median, mean
from bisect import bisect
from functools import lru_cache
import json

ROOT = Path(__file__).resolve().parent
PS = (.01, .003, .001, .0003, .0001)
N = 20000
SEED = 3117001


def good(w, bit, m):
    votes = [0, 0]
    for j in (0, 1):
        x = m >> (w*j)
        a, b, c = x & 1, x >> 1 & 1, x >> 2 & 1
        votes[0] += a + ((b ^ c) if w == 3 else 0)
        votes[1] += b + ((a ^ c) if w == 3 else 0)
    return (max(votes) < 2 if w == 2 else votes[0] < 4-bit and votes[1] < 4)


def weight(m):
    return bin(m).count('1')


def masses(n, p):
    return [p**i*(1-p)**(n-i) for i in range(n+1)]


def phase(p, b):
    f = masses(b, p)
    h = fsum(comb(b, i)*f[i] for i in range(2 if b == 5 else 3, b+1))
    return h*(2-h)


def solve(P, h):
    # t = 1 + (1-h)P t, competing independent hazard h.
    a = [[float(i == j) - (1-h)*x for j, x in enumerate(row)]+[1.]
         for i, row in enumerate(P)]
    for i, r in enumerate(a):
        pivot = r[i]
        assert pivot > 0
        r[:] = [x/pivot for x in r]
        for j in range(i+1, len(a)):
            u = a[j][i]
            a[j] = [x-u*y for x, y in zip(a[j], r)]
    t = [0.]*len(a)
    for i in reversed(range(len(a))):
        t[i] = a[i][-1]-fsum(x*y for x, y in zip(a[i], t))
    return t[0]


@lru_cache(None)
def model(w, bit, full, heal, p):
    n = 2*w
    f = masses(n, p)
    states = [m for m in range(1 << n) if good(w, bit, m)]
    hazard = fsum(f[weight(m)] for m in range(1 << n) if m not in states)
    if full:
        hazard *= 2-hazard
    if heal:
        return hazard, None
    P = []
    for x in states:
        row = [f[weight(x ^ y)] for y in states]
        factor = fsum(row) if full else 1.
        P.append([v*factor for v in row])
    return None, P


@lru_cache(None)
def survival(w, bit, full, heal, p, use_e, b):
    h = phase(p, b) if b else 0.
    e, P = model(w, bit, full, heal, p) if use_e else (0., None)
    if not P:
        return [((1-e)*(1-h))**k for k in (32, 128)]
    a = [1.]*len(P)
    out = []
    for k in range(1, 129):
        a = [sum(x*y for x, y in zip(row, a)) for row in P]
        if k in (32, 128):
            out.append(a[0]*(1-h)**k)
    return out


def sample(rng, n, p, ok, copies):
    # Skip only weights that cannot possibly trigger a transition.
    limit = min(weight(m) for m in range(1 << n) if not ok[m])
    f = masses(n, p)
    groups = [[] for _ in range(n+1)]
    for m in range(1 << n):
        groups[weight(m)].append(m)
    cut, q = [], 0.
    for r in range(limit, n+1):
        q += len(groups[r])*f[r]
        cut.append(q)
    den = log1p(-q)
    random = rng.random

    def slot():
        k = 0
        while True:
            k += 1+int(log1p(-random())/den)
            r = limit+bisect(cut, random()*q, 0, len(cut)-1)
            if not ok[rng.choice(groups[r])]:
                return k
    if copies == 1:
        return [slot() for _ in range(N)]
    return [min(slot(),slot()) for _ in range(N)]


def evolution(rng, w, bit, full, heal, p):
    ok = [good(w, bit, m) for m in range(1 << (2*w))]
    if heal:
        return sample(rng, 2*w, p, ok, 1+int(full))
    # Geometric inter-hit distances on the flattened Bernoulli bit stream.
    # Merge hits in the same window before consultation.
    n = 2*w
    stride = n*(1+int(full))
    low = (1 << n)-1
    den = log1p(-p)
    rnd = rng.random
    times = []
    for _ in range(N):
        x = 0
        j = int(log1p(-rnd())/den)
        while True:
            t = j//stride
            m = 0
            while j//stride == t:
                m |= 1 << (j % stride)
                j += 1+int(log1p(-rnd())/den)
            if not ok[x ^ (m >> n)] or not ok[x ^ (m & low)]:
                times.append(t+1)
                break
            x ^= m & low
    return times


def fit(series):
    x = list(map(log, PS))
    u = mean(x)
    return sum((a-u)*log(b) for a, b in zip(x, series))/sum((a-u)**2 for a in x)


def run():
    rng = Random(SEED)
    groups = {}
    clocks = {}
    def put(key, p, t, exact, data=None, clk=None):
        avg = mean(t)
        r = dict(p=p, avg=avg, median=median(t), exact=exact, rel=abs(avg/exact-1))
        if data is not None:
            mem = sum(x < y for x,y in zip(data,clk))
            tie = sum(x == y for x,y in zip(data,clk))
            r.update(memory=mem/N, stall=1-mem/N, simultaneous=tie/N,
                     counts=[mem,N-mem,tie])
        groups.setdefault(key, []).append(r)
    for b in (5,8):
        ok = [weight(m) <= (1 if b == 5 else 2) for m in range(1 << b)]
        for p in PS:
            t = sample(rng,b,p,ok,2)
            clocks[b,p] = t
            put('P'+str(b),p,t,1/phase(p,b))
    for w in (2,3):
        for bit in (0,1):
            for full in (0,1):
                for heal in (0,1):
                    key = '/'.join(('v9c' if w == 3 else 'v9','M'+str(bit),
                                    'full' if full else 'zero','heal' if heal else 'keep'))
                    for p in PS:
                        t = evolution(rng,w,bit,full,heal,p)
                        e,P = model(w,bit,full,heal,p)
                        for b in (0,5,8):
                            h = phase(p,b) if b else 0
                            exact = solve(P,h) if P else 1/(e+h-e*h)
                            if b:
                                c = clocks[b,p]
                                put(key+'/E+P'+str(b),p,list(map(min,t,c)),exact,t,c)
                            else:
                                put(key+'/E',p,t,exact)
    fits = {k:{a:fit([r[a] for r in v]) for a in ('avg','median','exact')} for k,v in groups.items()}
    checks = [(r['rel'],k,r['p']) for k,v in groups.items() for r in v]
    out = dict(seed=SEED,N=N,groups=groups,slopes=fits,max_error=max(checks),
               review=[q for q in checks if q[0] > .05])
    (ROOT/'long.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
    print('long',out['max_error'],out['review'],flush=True)


if __name__ == '__main__':
    run()
