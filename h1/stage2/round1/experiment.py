"""H1 stage 2 round 1. Standard library; writes only beside this file.

No boundary, cropping, removal, repair or state-dependent intervention.
The decoder is an external fixed observation, not a CA majority circuit.
"""
import csv
import json
import random
from collections import defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'agy'))
from sim import step as independent_step

RULE = {1: 8, 8: 1, 2: 4, 4: 2, 6: 9, 9: 6}
MARK = {(0, -3), (1, -3), (0, 0), (1, 0)}
T = 64
PORTS = ((32, 32), (-35, -35))


def step(state, t):
    blocks = defaultdict(int)
    for x, y in state:
        bx, by = (x - t) // 2 * 2 + t, (y - t) // 2 * 2 + t
        blocks[bx, by] |= 1 << (x - bx + 2 * (y - by))
    out = set()
    for (x, y), mask in blocks.items():
        m = RULE.get(mask, mask)
        for i in range(4):
            if m & (1 << i):
                out.add((x + i % 2, y + i // 2))
    return out


def shift(points, center):
    cx, cy = center
    return {(x + cx, y + cy) for x, y in points}


def encode(points):
    return ' '.join('%d,%d' % p for p in sorted(points))


def decode_points(s):
    return {tuple(map(int, p.split(','))) for p in s.split()}


def ring(radius=24):
    return sorted({(x, y) for x in range(-radius, radius + 1)
                   for y in (-radius, radius)} |
                  {(x, y) for y in range(-radius + 1, radius)
                   for x in (-radius, radius)})


def probe(delay=0, dx=0, dy=0):
    # Define the free pulse at the FIXED port (-24,-24) at frame 8+delay.
    # Reverse it to frame 0 with the same absolute partition schedule.
    # Odd delays reverse heading; this is deliberately NOT parity-repaired.
    s = {(-24, -24)}
    for t in reversed(range(8 + delay)):
        s = step(s, t & 1)
    return shift(s, (dx, dy))


def layout(bit, centers, delay=0, dx=0, dy=0, junk=None):
    state = set()
    for c in centers:
        part = shift((MARK if bit else set()) | probe(delay, dx, dy), c)
        assert not state & part
        state |= part
    if junk is not None:
        assert junk not in state
        state.add(junk)
    return state


def measure(state, centers):
    reads, cores, ports = [], [], []
    for cx, cy in centers:
        hits = [int((x + cx, y + cy) in state) for x, y in PORTS]
        ports.append(''.join(map(str, hits)))
        reads.append(str(hits.index(1)) if sum(hits) == 1 else '?')
        local = {(x-cx, y-cy) for x, y in state
                 if abs(x-cx) <= 7 and abs(y-cy) <= 7}
        cores.append('0' if not local else '1' if local == MARK else '?')
    def vote(values):
        return next((v for v in '01' if values.count(v) > len(values)//2), '?')
    return dict(ports=';'.join(ports), reads=''.join(reads), cores=''.join(cores),
                decoded=vote(reads), saved=vote(cores))


def run(state, crosscheck=False):
    s = state
    for t in range(T):
        n = step(s, t & 1)
        assert len(n) == len(s) and step(n, t & 1) == s
        if crosscheck:
            assert n == independent_step(s, t & 1)
        s = n
    return s


def write(name, rows):
    with (HERE / name).open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def baseline_specs():
    for bit in (0, 1):
        yield 'clean', bit, 0, 0, 0, None
        for d in range(-4, 5):
            if d:
                yield 'time', bit, d, 0, 0, None
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if dx or dy:
                    yield 'position', bit, 0, dx, dy, None
        for p in ring():
            yield 'junk', bit, 0, 0, 0, p


def fault_specs(centers):
    for bit in (0, 1):
        yield bit, None
        occupied = layout(bit, centers)
        for junk in sorted(set().union(*(shift(ring(), c) for c in centers))):
            if junk not in occupied:
                yield bit, junk


def main():
    # Exhaust all local masks at both phases and signed block origins.
    for phase in (0, 1):
        for bx, by in ((phase, phase), (phase-6, phase-4)):
            for mask in range(16):
                s = {(bx+i%2, by+i//2) for i in range(4) if mask & (1 << i)}
                n = step(s, phase)
                assert n == independent_step(s, phase)
                assert len(n) == len(s) and step(n, phase) == s
    cases, results, frames, costs = [], [], [], []

    def record(group, bit, centers, delay=0, dx=0, dy=0, junk=None):
        s = layout(bit, centers, delay, dx, dy, junk)
        ident = 'c%05d' % len(cases)
        final = run(s, crosscheck=True)
        cases.append(dict(id=ident, centers=' '.join('%d,%d' % c for c in centers), start=encode(s)))
        m = measure(final, centers)
        results.append(dict(id=ident, group=group, bit=bit, delay=delay, dx=dx, dy=dy,
                            junk='' if junk is None else encode({junk}),
                            n0=len(s), **m, read_ok=int(m['decoded']==str(bit)),
                            save_ok=int(m['saved']==str(bit))))
        frames.append(dict(id=ident, t=T, occupied=encode(final)))
        return results[-1]

    for group, bit, d, dx, dy, junk in baseline_specs():
        record(group, bit, [(0, 0)], d, dx, dy, junk)
    print('Baseline complete:', len(results), flush=True)

    # Explore spacing only. Search observations are distinct from the certified bound.
    search = []
    for spacing in (16, 24, 32, 48, 64, 96, 136, 200):
        centers = [(0, 0), (spacing, 0), (0, spacing)]
        total = read_fail = save_fail = 0
        witnesses = {}
        for bit, junk in fault_specs(centers):
            m = measure(run(layout(bit, centers, junk=junk)), centers)
            total += 1
            read_fail += m['decoded'] != str(bit)
            save_fail += m['saved'] != str(bit)
            if m['decoded'] != str(bit):
                witnesses.setdefault('read', (bit, junk))
            if m['saved'] != str(bit):
                witnesses.setdefault('save', (bit, junk))
        for kind, (bit, junk) in witnesses.items():
            record('tight_%d_%s' % (spacing, kind), bit, centers, junk=junk)
        search.append(dict(spacing=spacing, cases=total, read_fail=read_fail, save_fail=save_fail))
        print('Spacing:', search[-1], flush=True)
    write('search.csv', search)
    passing = [r['spacing'] for r in search if not r['read_fail'] and not r['save_fail']]
    selected = sorted(set([200] + passing[:1]))
    # Backward cones of every observed cell at T=64 are disjoint at D=200.
    # Observation square [-35,32]^2 expanded by 64 -> [-99,96]^2.
    certified_centers = [(0, 0), (200, 0), (0, 200)]
    for i, a in enumerate(certified_centers):
        for b in certified_centers[i+1:]:
            assert any(abs(a[k]-b[k]) > (32+35+2*T) for k in (0, 1))
    for spacing in selected:
        centers = [(0, 0), (spacing, 0), (0, spacing)]
        for bit, junk in fault_specs(centers):
            r = record('triple_%d' % spacing, bit, centers, junk=junk)
            assert r['read_ok'] and r['save_ok']
        # Separate fixed-seed holdout; not used to select spacing.
        rng = random.Random(20261222)
        for bit in (0, 1):
            occupied = layout(bit, centers)
            sites = set()
            while len(sites) < 256:
                p = (rng.randint(-100, spacing+100), rng.randint(-100, spacing+100))
                if p not in occupied:
                    sites.add(p)
            for junk in sorted(sites):
                r = record('holdout_%d' % spacing, bit, centers, junk=junk)
                if spacing == 200:
                    assert r['read_ok'] and r['save_ok']
        # Common-mode timing/position faults are NOT correctable by mere copies.
        for d in range(-4, 5):
            if d:
                for bit in (0, 1):
                    record('common_time_%d' % spacing, bit, centers, delay=d)
        for bit in (0, 1):
            s = layout(bit, centers)
            xs, ys = zip(*s)
            costs.append(dict(spacing=spacing, bit=bit, memory_points=12*bit,
                              probes=3, clean_points=len(s), noisy_points=len(s)+1,
                              width=max(xs)-min(xs)+1, height=max(ys)-min(ys)+1,
                              area=(max(xs)-min(xs)+1)*(max(ys)-min(ys)+1), steps=T))
    write('cases.csv', cases)
    write('results.csv', results)
    write('frames.csv', frames)
    write('costs.csv', costs)
    summary = []
    for group in sorted({r['group'] for r in results}):
        for bit in (0, 1):
            rs = [r for r in results if r['group']==group and r['bit']==bit]
            summary.append(dict(group=group, bit=bit, cases=len(rs),
                                read_fail=sum(not r['read_ok'] for r in rs),
                                save_fail=sum(not r['save_ok'] for r in rs),
                                invalid=sum(r['decoded']=='?' for r in rs)))
    write('summary.csv', summary)
    (HERE / 'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print('Recorded:', len(cases), 'crosschecked whole-plane trajectories', flush=True)


if __name__ == '__main__':
    main()
