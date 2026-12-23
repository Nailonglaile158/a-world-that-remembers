"""R30. Read only R24/R28 fixtures, print the audit and Monte Carlo to stdout."""
import csv
import hashlib
import itertools
import json
import math
import random
import statistics
import zipfile
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED, N = 307001, 12000
PS = (0.01, 0.003, 0.001, 0.0003, 0.0001)
V = ((-1, 0, 'h'), (0, 0, 'n'))
L, R, U = (-2, 0, 'h'), (1, 0, 'h'), (0, 0, 'h')
CODES = (0, 28, 19)


def face(x, y):
    return {(x, y, 'h'), (x+1, y, 'n'), (x, y+1, 'h'), (x, y, 'n')}


@lru_cache(None)
def sides(e):
    x, y, z = e
    return (x, y), (x-(z == 'n'), y-(z == 'h'))


@lru_cache(None)
def window(e):
    return frozenset().union(*(face(*f) for f in sides(e)))


def star(x, y):
    return {(x, y, 'h'), (x-1, y, 'h'), (x, y, 'n'), (x, y-1, 'n')}


K = star(0, 0) ^ star(1, 0)


def odd(s):
    out = set()
    for e in s:
        out.symmetric_difference_update(sides(e))
    return out


def vote(s, t=None):
    # Each detour is the direct bit XOR the parity of its face.
    def score(e, layer, synd):
        f, g = sides(e)
        wrong = (f in synd) + (g in synd)
        return 3-wrong if e in layer else wrong

    a = odd(s)
    b = set() if t is None else odd(t)
    cand = s | (t or set())
    for f in a | b:
        cand.update(face(*f))
    if t is None:
        return {e for e in cand if score(e, s, a) >= 2}
    return {e for e in cand if score(e, s, a)+score(e, t, b) >= 4}


def read(w):
    a, b = w[:2]
    if len(w) == 2:
        return vote(a), vote(b)
    return vote(a, b ^ w[2]), vote(b, a ^ w[2])


def psi(x, y, q):
    ll, l, r, rr = ((i, y, 'h') in q for i in range(x-2, x+2))
    d = (x, y-1, 'n') in q
    return ((ll and l and not d) ^ (r and rr)
            ^ (d and (x, y, 'n') in q and not (l or r))
            ^ ((x-1, y-1, 'n') in q and (x-1, y, 'n') in q and not (ll or l)))


def grad(q):
    cand = set()
    for x, y, z in q:
        cand.update(((x, y), (x+1, y)) if z == 'h' else ((x, y+1), (x+1, y+1)))
    out = set()
    for x, y in cand:
        if psi(x, y, q):
            out ^= star(x, y)
    return out


def advance(w, heal):
    a, b = w[:2]
    A, B = read(w)
    g = grad(A)
    if heal:
        return (B ^ g, A) + ((B ^ g ^ A,) if len(w) == 3 else ())
    return (b ^ g, a) + ((w[2] ^ g,) if len(w) == 3 else ())


def distance(u, v):
    assert len(u) == len(v)
    return sum(len(a ^ b) for a, b in zip(u, v))


def raw(d):
    return tuple(set(map(tuple, d[k])) for k in 'abc' if k in d)


def digest(w, prefix):
    h = hashlib.sha256()
    for k, s in zip('abc', w):
        for x, y, z in sorted(s):
            h.update(f'{prefix}{k},{x},{y},{z}\n'.encode())
    return h.hexdigest()


def fixtures(n):
    base = ROOT / f'round{n}'
    with (base / 'cases.csv').open(encoding='utf8', newline='') as f:
        rows = list(csv.DictReader(f))
    if n == 24:
        with zipfile.ZipFile(base / 'AGY-blind.zip') as arc:
            data = {r['id']: r for r in json.loads(arc.read('inputs.json'))}
    for row in rows:
        if row['model'] not in ('v9', 'v9c'):
            continue
        name = row['id']
        if n == 24:
            if int(name[1:]) > 30:
                continue
            assert not data[name]['events']
            w = raw(data[name]['initial'])
        else:
            w = raw(json.loads(row['initial'])['H'])
        yield name, int(row['t_max']), w


def audit_clean():
    for n in (24, 28):
        lines = (ROOT / f'round{n}' / 'frames.sha256').read_text().splitlines()
        hashes = {line.split()[1]: line.split()[0] for line in lines}
        tracks = frames = diff = 0
        for name, last, clean in fixtures(n):
            tracks += 1
            healed = clean
            for k in range(last+1):
                diff += distance(clean, healed)
                assert not diff and digest(healed, 'H,' if n == 28 else '') == hashes[f'{name}/{k}']
                frames += 1
                if k < last:
                    clean = advance(clean, False)
                    healed = advance(healed, True)
        print('clean', n, tracks, frames, 'dH', diff, flush=True)


def data(e):
    x, y, z = e
    box = ((-2, 2, -1, 1), (-2, 3, -1, 0)) if z == 'h' else (
        (-2, 1, -1, 2), (-2, 2, -1, 1))
    return {(x+i, y+j, u) for u, (a, b, c, d) in zip('hn', box)
            for i in range(a, b+1) for j in range(c, d+1)}


@lru_cache(None)
def ports(e, wide):
    return set().union(*(data(j) for j in window(e))) if wide else data(e)


@lru_cache(None)
def gamma(e, wide):
    x, y, z = e
    back = {(x-i, y-j, t) for t in 'hn'
            for i, j, u in ports((0, 0, t), wide) if u == z}
    return (ports(e, wide) | back) - {e}


def decode(x):
    return next((k for k, c in enumerate(CODES) if pop(x ^ c) <= 1), None)


def pop(x):
    return bin(x).count('1')


def audit_phase():
    # Exhaust the two physical phase words for each clean centre. Other
    # neighbours remain at the indicated cut. A blocker is a direct witness,
    # independent of the order in which the blocked points are retried.
    for wide in (False, True):
        closed = 0
        for s, code in enumerate(CODES):
            for mx, my in itertools.product(range(32), repeat=2):
                state = {L: (s-1) % 3, R: (s+1) % 3, U: s,
                         V[0]: decode(code ^ mx), V[1]: decode(code ^ my)}
                errors = [i for i in V if state[i] != s]
                if not errors:
                    continue
                closed += 1
                i = errors[0]
                if state[i] is None:
                    continue
                ring = (i, U, L) if state[i] == (s+1) % 3 else (i, R, U)
                for x, y in zip(ring, ring[1:]+ring[:1]):
                    assert y in gamma(x, wide) and (state[y]-state[x]) % 3 == 2
        assert closed == 3*(32**2-6**2)
        print('phase closed', wide, closed)
    for wide in (False, True):
        assert R not in gamma(L, wide)
        for e in V:
            assert {U, L, R} <= gamma(e, wide) and not ({L, R} & window(e))
        assert {L, R} <= gamma(U, wide)
        def mid(i):
            x, y, z = i
            return 2*x+(z == 'h'), 2*y+(z == 'n')
        radius = max(sum(abs(a-b) for a, b in zip(mid(i), mid(j)))
                     for i in V for j in gamma(i, wide)) / 2
        print('Gamma', wide, [len(gamma(e, wide)) for e in V], 'radius', radius)
    for k, c in enumerate(CODES):
        bad = [decode(c ^ m) for m in range(32) if pop(m) == 2]
        assert k not in bad
        print('phase', k, 'double invalid/misdecode', bad.count(None), 10-bad.count(None))
        for m in range(32):
            d = decode(c ^ m)
            assert (d == k) == (pop(m) < 2)
            if d is not None and d != k:
                tri = [d, k, (k-1) % 3] if d == (k+1) % 3 else [d, (k+1) % 3, k]
                assert all((j-i) % 3 == 2 for i, j in zip(tri, tri[1:]+tri[:1]))


def word(w, e):
    return sum((e in s) << i for i, s in enumerate(w))


def aligned(e, width, prev, curr, ahead, full):
    """One permitted local transaction, with the leader set supplied by phase."""
    def bit(i, j):
        return (i >> j) & 1

    def source(j):
        return prev[j] if full and j in ahead else curr[j]

    @lru_cache(None)
    def sample(j, layer):
        v = source(j)
        k = layer ^ int(not full and j in ahead)
        return bit(v, k), bit(v, 1-k) ^ bit(v, 2)

    def votes(j, get):
        n = 0
        for channel in range(width-1):
            n += get(j)[channel]
            for f in sides(j):
                a, b, c = face(*f)-{j}
                n += get(a)[channel] ^ get(b)[channel] ^ get(c)[channel]
        return int(n >= (2 if width == 2 else 4))

    @lru_cache(None)
    def qa(j):
        return votes(j, lambda i: sample(i, 0))

    @lru_cache(None)
    def local_g(j):
        def phi(x, y):
            l2, l, r, r2 = (qa((i, y, 'h')) for i in range(x-2, x+2))
            d = qa((x, y-1, 'n'))
            return (l2*l*(1-d) ^ r*r2 ^ d*qa((x, y, 'n'))*(1-l)*(1-r)
                    ^ qa((x-1, y-1, 'n'))*qa((x-1, y, 'n'))*(1-l2)*(1-l))
        x, y, z = j
        return phi(x, y) ^ phi(x+(z == 'h'), y+(z == 'n'))

    def old_b(j):
        x, y = sample(j, 1)
        g = local_g(j) if not full and j in ahead else 0
        return x ^ g, y ^ g

    def pack(a, b):
        return a + 2*b + (4*(a ^ b) if width == 3 else 0)

    A, B = qa(e), votes(e, old_b)
    return pack(B ^ local_g(e), A), pack(A, B)


def audit_local():
    # Actual transaction on a moving, nonzero background. Choose a face-neighbour
    # whose step has nonzero g, also test every single or double selected bit.
    for width in (2, 3):
        w = next(w for name, _, w in fixtures(24) if name == ('R008' if width == 2 else 'R028'))
        new = advance(w, False)
        j = min(grad(w[0]))
        e = min(window(j)-{j})
        for full in (True, False):
            domain = ports(e, not full)
            ahead = {j} | (set(sorted(domain-{j, e})[::2]))
            curr = {i: word(new if i in ahead else w, i) for i in domain}
            prev = {i: word(w, i) for i in ahead} if full else {}
            sources = [(prev if full and i in ahead else curr, i, 1 << k)
                       for i in sorted(domain) for k in range(width)]
            count = 0
            for r in range(width):
                for edits in itertools.combinations(sources, r):
                    for slot, i, mask in edits:
                        slot[i] ^= mask
                    assert aligned(e, width, prev, curr, ahead, full) == (word(new, e), word(w, e))
                    for slot, i, mask in edits:
                        slot[i] ^= mask
                    count += 1
            print('local', width, 'full' if full else 'zero', e, j, len(domain), count, flush=True)


def inject(w, mask):
    out = tuple(s.copy() for s in w)
    for j, e in enumerate(V):
        for i, layer in enumerate(out):
            if mask & (1 << (len(w)*j+i)):
                layer.symmetric_difference_update((e,))
    return out


def catalogue(width, bit):
    w = (K if bit else set(), set())
    if width == 3:
        w += (w[0].copy(),)
    ref = advance(w, False)
    good = []
    for m in range(1 << (2*width)):
        u = inject(w, m)
        a, b = read(u)
        ok = (a, b) == w[:2]
        good.append(ok)
        # On this pair no different q outside V can be hidden by the two probes.
        assert (a ^ w[0] | b ^ w[1]) <= set(V)
        if ok:
            assert advance(u, True) == ref
            assert advance(u, False) == (u[1], u[0]) + u[2:]
            for sub in (m & ((1 << width)-1), m >> width << width):
                assert read(inject(w, sub)) == w[:2]
        else:
            assert distance(advance(u, True), ref) > 0
    counts = [sum(not ok and pop(m) == r for m, ok in enumerate(good))
              for r in range(2*width+1)]
    witness = min((m for m, ok in enumerate(good) if not ok), key=lambda m: (pop(m), m))
    u = inject(w, witness)
    print('bad by weight', width, bit, counts, 'mask', witness,
          'qdiff', [sorted(s ^ t) for s, t in zip(read(u), w)],
          'heal_next_dH', distance(advance(u, True), ref))
    return good


def audit_cut(width, bit, safe):
    # k=2 witness. L reads the older slice before V[0],V[1] publish in turn.
    # In full, V prev edits affect L only, and curr edits affect the two V
    # transactions only. Pairing the masks suffices by that independence.
    w = (K if bit else set(), set())
    if width == 3:
        w += (w[0].copy(),)
    other = advance(w, False)
    assert advance(other, False) == w
    for full in (False, True):
        sites = (L,) + V
        domain = set(sites).union(*(gamma(i, not full) for i in sites))
        level = {i: 2-int(i == L)+int(i == R) for i in domain}
        assert all(abs(level[i]-level[j]) <= 1 for i in domain for j in gamma(i, not full) & domain)
        count = 0
        for m, ok in enumerate(safe):
            if not ok:
                continue
            curr = {i: word(w if k == 2 else other, i) for i, k in level.items()}
            prev = {i: word(other if k == 2 else w, i) for i, k in level.items()} if full else {}
            for j, i in enumerate(V):
                delta = (m >> (j*width)) & ((1 << width)-1)
                curr[i] ^= delta
                if full:
                    prev[i] ^= (delta & 4) | ((delta & 1) << 1) | ((delta & 2) >> 1)
            levels = level.copy()
            for i in sites:
                k = levels[i]
                assert all(levels[t]-k in (0, 1) for t in gamma(i, not full))
                leaders = {t for t in ports(i, not full) if levels[t] > k}
                new, old = aligned(i, width, prev, curr, leaders, full)
                assert new == word(other if k == 2 else w, i)
                assert old == word(w if k == 2 else other, i)
                curr[i] = new
                if full:
                    prev[i] = old
                levels[i] += 1
            assert all(curr[i] == word(other, i) and (not full or prev[i] == word(w, i)) for i in V)
            count += 1
        print('cut masks', width, bit, 'full' if full else 'zero', count)


def geom(rng, q):
    return 1 + int(math.log1p(-rng.random()) / math.log1p(-q))


def weighted_picker(rng, weights):
    from bisect import bisect_right
    cdf = list(itertools.accumulate(weights))
    total = cdf[-1]

    def pick():
        return bisect_right(cdf, rng.random()*total, 0, len(cdf)-1)
    return pick


def rare(rng, p, safe, copies):
    # Independent slots. Skip windows in which every slot has weight below r.
    # Each surviving candidate draws an actual mask uniformly at given weight.
    size = len(safe).bit_length()-1
    r = min(pop(m) for m, ok in enumerate(safe) if not ok)
    groups = [[m for m in range(len(safe)) if pop(m) == k] for k in range(r, size+1)]
    masses = [len(g)*p**k*(1-p)**(size-k) for k, g in enumerate(groups, r)]
    choose = weighted_picker(rng, masses)
    q = math.fsum(masses)
    bad = math.fsum(p**pop(m)*(1-p)**(size-pop(m)) for m, ok in enumerate(safe) if not ok)

    def slot():
        k = 0
        while True:
            k += geom(rng, q)
            m = rng.choice(groups[choose()])
            if not safe[m]:
                return k, m

    def sample():
        k, m = slot()
        if copies == 2:
            t, u = slot()
            if t < k:
                k, m = t, u
        return k, m
    return sample, 1/(bad if copies == 1 else bad*(2-bad))


def linear_mean(mat):
    # Solve (I-P) t = 1 on transient masks.
    n = len(mat)
    for i in range(n):
        v = mat[i][i]
        assert v > 0
        mat[i] = [x/v for x in mat[i]]
        for j in range(n):
            if j != i:
                u = mat[j][i]
                mat[j] = [a-u*b for a, b in zip(mat[j], mat[i])]
    return mat[0][-1]


def retention(rng, p, safe, full):
    # Co-moving coordinates. Before edits, curr and the full prev correspond
    # to the same mask; a prev edit lasts only until the next publication.
    size = len(safe).bit_length()-1
    prob = [p**pop(m)*(1-p)**(size-pop(m)) for m in range(len(safe))]
    states = [m for m, ok in enumerate(safe) if ok]
    mat = []
    for x in states:
        survive_prev = math.fsum(prob[x ^ y] for y in states) if full else 1
        mat.append([int(x == y)-survive_prev*prob[x ^ y] for y in states]+[1])
    mean = linear_mean(mat)
    n = size*(1+int(full))
    masks = [[m for m in range(1, 1 << n) if pop(m) == r] for r in range(1, n+1)]
    mass = [len(g)*p**r*(1-p)**(n-r) for r, g in enumerate(masks, 1)]
    pick = weighted_picker(rng, mass)
    any_hit = math.fsum(mass)
    low = len(safe)-1

    def sample():
        k = x = 0
        while True:
            k += geom(rng, any_hit)
            mask = rng.choice(masks[pick()])
            y = x ^ (mask & low)
            if not safe[y] or (full and not safe[x ^ (mask >> size)]):
                return k
            x = y
    return sample, mean


def slope(series):
    x = list(map(math.log, PS))
    avg = statistics.mean(x)
    return sum((u-avg)*math.log(v) for u, v in zip(x, series))/sum((u-avg)**2 for u in x)


def show(name, rows):
    print(name, 'mean,median,exact_mean | [mixed mean,median,mem%,tie%] or [phase invalid%]')
    for p, row in zip(PS, rows):
        print(f' {p:g}', ' '.join(f'{x:.7g}' for x in row))
    print('slopes', name, *(f'{slope(col):.4f}' for col in list(zip(*rows))[:5 if len(rows[0]) == 7 else 3]), flush=True)


def scout():
    rng = random.Random(SEED)
    print('seed, N per cell', SEED, N)
    clocks, rows, errors = [], [], []
    for p in PS:
        draw, exact = rare(rng, p, [decode(x) == 0 for x in range(32)], 2)
        stops = [draw() for _ in range(N)]
        invalid = sum(decode(CODES[k % 3] ^ m) is None for k, m in stops)
        ts = [k for k, _ in stops]
        clocks.append(ts)
        rows.append((statistics.mean(ts), statistics.median(ts), exact, 100*invalid/N))
    errors.extend(abs(r[0]/r[2]-1) for r in rows)
    show('P5', rows)
    for width in (2, 3):
        for bit in (1, 0):
            safe = catalogue(width, bit)
            audit_cut(width, bit, safe)
            for full in (False, True):
                for heal in (False, True):
                    rows = []
                    for p, stalls in zip(PS, clocks):
                        if heal:
                            draw, exact = rare(rng, p, safe, 1+int(full))
                            mem = [draw()[0] for _ in range(N)]
                        else:
                            draw, exact = retention(rng, p, safe, full)
                            mem = [draw() for _ in range(N)]
                        race = list(map(min, mem, stalls))
                        win = sum(t < s for t, s in zip(mem, stalls))
                        ties = sum(t == s for t, s in zip(mem, stalls))
                        rows.append((statistics.mean(mem), statistics.median(mem), exact,
                                     statistics.mean(race), statistics.median(race),
                                     100*win/N, 100*ties/N))
                    errors.extend(abs(r[0]/r[2]-1) for r in rows)
                    show(('v9c' if width == 3 else 'v9') + f' M{bit} ' +
                         ('full' if full else 'zero') + (' heal' if heal else ' keep'), rows)

    print('mean checks', len(errors), 'max relative error', max(errors))


if __name__ == '__main__':
    audit_phase()
    audit_local()
    audit_clean()
    scout()
