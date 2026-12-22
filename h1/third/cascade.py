"""Uniform chain of identical one-shot NAND stages, H1 local rule, unbounded grid."""
from itertools import product
from pathlib import Path
import csv
import random

OUT = Path(__file__).resolve().parent / 'results'
OUT.mkdir(exist_ok=True)
A = frozenset(product((-3, -2), (0, 3)))
B = frozenset(product((0, 1), (-3, 0)))
SOURCE = frozenset(product((-52, -51), (-59, -56)))
TRIGGER = (-82, -25)
SECOND = (-44, -38)
FIRST = (-62, 63)
REFLECTED = (-19, -23)
TRANSMITTED = (20, 16)
PITCH = 80
LOOKUP = {1: 8, 2: 4, 4: 2, 8: 1, 6: 9, 9: 6}
CELLS = [[(k%2, k//2) for k in range(4) if m & (1 << k)] for m in range(16)]


def place(stage, point):
    """Odd stages are mirrored with x -> -57-x. y decreases by 62 per stage."""
    x, y = point
    return (x if stage%2 == 0 else -57-x, y-62*stage)


def flight(point, steps):
    """Only for constructing the free-flight parts of the initial conditions."""
    x, y = point
    return (x + steps*(-1 if x%2 else 1), y + steps*(-1 if y%2 else 1))


def initial(bits, omit_source=None):
    n = len(bits)-1
    assert n >= 1 and set(bits) <= {0, 1}
    particles = {FIRST} if bits[0] else set()
    for i in range(n):
        local = set(A | B | SOURCE)
        if i != omit_source:
            local.add(flight(TRIGGER, -PITCH*i))
        if bits[i+1]:
            local.add(flight(SECOND, -PITCH*i))
        particles.update(place(i, pt) for pt in local)
    assert len(particles) == n*13 + sum(bits) - int(omit_source is not None)
    return particles


def step(state, t):
    blocks = {}
    for x, y in state:
        a, b = (x-t)&1, (y-t)&1
        k = (x-a, y-b)
        blocks[k] = blocks.get(k, 0) | (1 << (a+2*b))
    return {(x+a, y+b) for (x, y), m in blocks.items()
            for a, b in CELLS[LOOKUP.get(m, m)]}


def frames(z, start, end):
    yield z
    for t in range(start, end):
        u = step(z, t)
        assert len(u) == len(z)
        z = u
        yield z


def due(i):
    return 104 + PITCH*i


def read(z, i):
    one = place(i, REFLECTED) in z
    zero = place(i, TRANSMITTED) in z
    return int(one) if one != zero else -1


def expect(bits):
    result = []
    w = bits[0]
    for b in bits[1:]:
        w = 1-w*b
        result.append(w)
    return result


def digits(values):
    return ''.join('?' if v == -1 else str(v) for v in values)


def save(file, rows):
    with (OUT / file).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def run(bits):
    z = initial(bits)
    readings = []
    n = len(bits)-1
    for t, frame in enumerate(frames(z, 0, due(n-1))):
        if t >= 104 and (t-104)%PITCH == 0:
            readings.append(read(frame, len(readings)))
    target = expect(bits)
    return dict(bits=digits(bits), points=len(z), steps=due(n-1),
                expected=digits(target), actual=digits(readings), correct=int(target==readings))


def batch(n, inputs):
    rows = [run(b) for b in inputs]
    save('depth%d.csv'%n, rows)
    print(n, sum(r['correct'] for r in rows), '/', len(rows), flush=True)


if __name__ == '__main__':
    for n in (2, 3, 4, 5, 8):
        batch(n, product((0, 1), repeat=n+1))
    sample = {(0,)*17: 0, (1,)*17: 0, (0,)+(1,)*16: 0}
    rng = random.Random(2896)
    while len(sample) < 35:
        sample[tuple(rng.randrange(2) for _ in range(17))] = 0
    batch(16, sample)
