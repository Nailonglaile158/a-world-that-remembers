"""Unbounded original rule, checked against the existing AGY implementation."""
from collections import defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'agy'))
from sim import step as independent

RULE = {1: 8, 8: 1, 2: 4, 4: 2, 6: 9, 9: 6}
S = {(0, -3), (1, -3), (0, 0), (1, 0)}
A = {(1, -4), (1, -3), (4, -4), (4, -3)}
B = {(-3, 0), (0, 0), (-3, 1), (0, 1)}


def step(s, phase):
    blocks = defaultdict(int)
    for x, y in s:
        bx = (x-phase)//2*2+phase
        by = (y-phase)//2*2+phase
        blocks[bx, by] |= 1 << (x-bx+2*(y-by))
    out = set()
    for (x, y), m in blocks.items():
        m = RULE.get(m, m)
        out.update((x+i%2, y+i//2) for i in range(4) if m & (1 << i))
    return out


def advance(s, t):
    n = step(s, t & 1)
    assert len(n) == len(s)
    assert step(n, t & 1) == s
    assert n == independent(s, t & 1)
    return n


def trace(s, end=120):
    path = [s]
    for t in range(end):
        s = advance(s, t)
        path.append(s)
    return path


def initial_pulse(entrance, delta):
    s = set(entrance)
    for t in reversed(range(32+delta)):
        # Every local rule is its own inverse at a fixed phase.
        s = advance(s, t)
    return s


def local(s):
    return {(x,y) for x,y in s if max(abs(x),abs(y)) <= 10}


def encode(s):
    return ' '.join('%d,%d' % p for p in sorted(s))


def decode(s):
    return {tuple(map(int, p.split(','))) for p in s.split()}


def mask_tests():
    for p in (0,1):
        for bx,by in ((p,p),(p-6,p-4)):
            for m in range(16):
                s={(bx+i%2,by+i//2) for i in range(4) if m & (1<<i)}
                advance(s,p)
