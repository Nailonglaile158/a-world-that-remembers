"""Finite local checks. Python 3.9+, standard library only. No stochastic inputs."""
import hashlib
import itertools as it
import math
from pathlib import Path

L = (0, 0x3D2, 0xC33, 0xFE1, 0xCDC, 0xF0E, 0x0EF, 0x33D)
E, M, NONE = 0xAAA, 0xABA, 4096
T = (6, 6, 7, 5, 2, 2, 3, 1)


def dist(a, b):
    return bin(a ^ b).count("1")


def codebook():
    assert len(set(L + (E, M))) == 10
    minimum = min(dist(a, b) for a, b in it.combinations(L, 2))
    assert minimum >= 5
    counts = [0] * 8
    shells = [0] * 4
    for x in range(4096):
        hits = [(i, dist(x, w)) for i, w in enumerate(L) if dist(x, w) <= 2]
        assert len(hits) <= 1
        if hits:
            assert x not in (E, M)
            i, d = hits[0]
            counts[i] += 1
            shells[d] += 1
        else:
            shells[3] += 1
    assert counts == [79] * 8 and shells == [8, 96, 528, 3464]
    assert T == tuple(4*(1-q)+2*(1-a*c)+a for q, a, c in it.product(range(2), repeat=3))
    print("4096 words, d_min =", minimum, "shells =", shells, "accepted =", sum(counts))


def edge(p, u, h):
    return any(p[3+2*d] == p[3+3*d] == u[3+2*d] == u[3+3*d] == E
               and h[int(d > 0)] != E and
               all(p[3+k*d] in L for k in range(-3, 2)) for d in (-1, 1))


def slots():
    # All exact/E/other classes. Missing P and M are 'other' for EDGE.
    n = 0
    for p in it.product((0, E, NONE), repeat=7):
        for a, b, c, d, left, right in it.product((E, 0), repeat=6):
            u, h = (a, b, 0, 0, 0, c, d), (left, right)
            assert edge(p, u, h) == edge(p[::-1], u[::-1], h[::-1])
            n += 1
    # CROSS only needs two bits per row. Count/any are invariant under reversal.
    for mp, mu, xp, xu in it.product((False, True), repeat=4):
        assert ((mp and xu) or (mu and xp)) == ((xp and mu) or (xu and mp))
    # Per-center count and adjacent dissent are the only order-sensitive inputs left.
    for x in range(128):
        r = int(format(x, '07b')[::-1], 2)
        assert bin(x).count('1') == bin(r).count('1')
        assert bool(x & (x >> 1)) == bool(r & (r >> 1))
    print(n, "EDGE projections, 16 veto combinations, 128 masks")


def rows(left, groups=()):
    # Omit centers with zero support. Preserve ascending ID order (hard tie).
    yield groups
    for size in range(1, left+1):
        for h in range(size+1):
            for near in range(h, size+1):
                yield from rows(left-size, groups+((h, near, size),))


def select(groups, n, t, adjacent):
    nh = sum(h for h, _, _ in groups)
    if not nh and t <= 1:
        return "mark"
    for i, (h, _, _) in enumerate(groups):
        if h and h >= t-1 and (nh == h or n == t):
            return i
    if nh == t and t != n:
        return None
    if nh == n:
        for i, (h, _, _) in enumerate(groups):
            if 2*h > n and not adjacent:
                return i
        return None
    best, win, tie = 0, None, False
    for i, (h, a, c) in enumerate(groups):
        v = h+a+2*c
        if v > best:
            best, win, tie = v, i, False
        elif v == best:
            tie = True
    if tie or win is None:
        return None
    _, a, c = groups[win]
    return win if c >= 2 and (t == n or a) else None


def declarative(g, n, t, adj):
    hard = sum(x[0] for x in g)
    if hard == 0 and t < 2:
        return "mark"
    special = [i for i, (h, _, _) in enumerate(g)
               if h > 0 and t-h <= 1 and (hard == h or t == n)]
    if special:
        return min(special)
    if t == hard and n > t:
        return None
    if hard == n:
        choices = [i for i, x in enumerate(g) if x[0]*2 > n and not adj]
    else:
        scores = [4*h+3*(a-h)+2*(c-a) for h, a, c in g]
        choices = [i for i, (_, a, c) in enumerate(g)
                   if c > 1 and (n == t or a > 0)
                   and all(i == j or scores[i] > v for j, v in enumerate(scores))]
    assert len(choices) <= 1
    return choices[0] if choices else None


def check():
    codebook()
    slots()
    shape = mass = 0
    for group in rows(7):
        hits = sum(x[2] for x in group)
        for t in range(hits, 8):       # excess = live words outside the balls
            for n in range(t, 8):     # n-t = E or M, 7-n = NONE
                for adj in (False, True):
                    k = select(group, n, t, adj)
                    assert k == declarative(group, n, t, adj)
                    assert k in (None, "mark") or 0 <= k < len(group)
                    shape += 1
                mass += math.comb(8, len(group))
    # 24 distance/center classes plus missing, hole-or-marker and other.
    assert mass == math.comb(27+7-1, 7)
    print(shape, "ordered projections with adjacency; named histograms =", mass)
    for j, gate, mask in it.product(range(8), range(2), range(64)):
        n = 1 + bin(mask).count('1')
        assert select(((n, n, n),), n, n, False) == 0
        assert L[T[j] if gate else j] != E
    for old, proposal in it.product(range(4096), (None, M)+L):
        act = lambda word: word if proposal is None else proposal
        new = act(old)
        assert 0 <= new < 4096 and act(new) == new
        assert (new == E) == (old == E and proposal is None)
    p, u = (M,)+(0,)*6, (L[1],)+(0,)*6
    assert not edge(p, u, (0, 0)) and M in p and len(set(u) & set(L)) == 2
    print("1024 uniform shortcut cases; 40960 action/word pairs; KEEP(E) witness OK")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Python assertions must be enabled")
    src = Path(__file__).resolve().parents[2]/'round53_2b_smoke/src/atom.c'
    if src.exists():
        assert hashlib.sha256(src.read_bytes()).hexdigest() == '0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d'
    check()
