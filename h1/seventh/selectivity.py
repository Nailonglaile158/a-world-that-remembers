"""H1 round seven. All primary sequences are set at t=0 on an unbounded grid."""
import csv
from itertools import combinations, product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'fifth'))
from feedback import trace
from cascade import B as S, flight, frames

CORES = {'S': S, 'A': frozenset(product((1, 4), (-4, -3))),
         'B': frozenset(product((-3, 0), (0, 1)))}
PULSES = {
    'A': {(-12, -20), (-14, -22), (-18, -22), (-18, -26)},
    'B': {(-12, -8), (-14, -10), (-14, -14), (-18, -14)},
    'R': {(-12, -8), (-12, -12), (-14, -10), (-14, -14), (-14, -18), (-18, -18)},
    'X': {(-12, -20), (-14, -22)}, 'Y': {(-12, -8), (-14, -10)},
    'a': {(-16, -16)}, 'b': {(-12, -16)},
    'F': {(-10, -10), (-10, -14), (-12, -8), (-14, -10), (-14, -14)}
}
END = 48
DETECTOR = (34, -39)
OUT = HERE / 'results'


def save(name, rows):
    OUT.mkdir(exist_ok=True)
    with (OUT / (name + '.csv')).open('w', newline='') as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def box(z, r=7):
    return frozenset((x, y) for x, y in z if max(abs(x), abs(y)) <= r)


def label(z):
    return next((key for key, core in CORES.items() if box(z) == core), '-')


def dirs(far):
    # NW NE SW SE, measured in the frame END. Validate velocity against location.
    counts = [0]*4
    for p in far:
        x, y = p
        assert all(a*b > a*a for a, b in zip(p, flight(p, 1)))
        counts[2*(y > 0) + (x > 0)] += 1
    return counts


def encode(z):
    return ' '.join('(%d,%d)' % p for p in sorted(z))


def certify(core, far):
    # At even time. No pair can ever share a block if one gap stays > 1.
    h = trace(core, 0, 4)
    assert h[4] == core and all(box(f, 5) == f for f in h)
    assert not core or h[2] != core
    for p in far:
        assert min(map(abs, p)) >= 22
    for p, q in combinations(far, 2):
        assert any(abs(a-b) > 1 and (a-b)*(c-d) >= (a-b)**2
                   for a, b, c, d in zip(p, q, flight(p, 1), flight(q, 1)))


def local():
    table, rows = {}, []
    for key, s in CORES.items():
        for k, packet in PULSES.items():
            h = trace(s | packet, 0, END)
            core = box(h[-1])
            far = h[-1] - core
            nw, ne, sw, se = dirs(far)
            certify(core, far)
            if k in 'AB':
                assert core == CORES[k if key == 'S' else key]
                assert [nw, ne, sw, se] == ([2, 1, 1, 0] if key == k else [0, 0, 0, 4])
            if k in 'XY':
                target = 'A' if k == 'X' else 'B'
                assert packet < PULSES[target] and core == s
                assert (DETECTOR in far) == (key == target)
                if key == target:
                    assert [nw, ne, sw, se] == [0, 1, 1, 0]
                else:
                    assert far == shifted(packet, END)
            if k in 'ab':
                assert core == s
                bounced = (-35, -35 if k == 'a' else -39)
                assert far == ({flight(next(iter(packet)), END)} if key == k.upper() else {bounced})
            if k == 'R':
                assert core == S and se == {'S': 2, 'A': 6, 'B': 2}[key]
                assert (nw, sw) == {'S': (2, 1), 'A': (0, 0), 'B': (0, 3)}[key]
            if k == 'F':
                assert core == (set() if key == 'S' else S)
            table[key, k] = h
            rows.append(dict(before=key, pulse=k, after=label(core), NW=nw, NE=ne,
                             SW=sw, SE=se, core=encode(core), escaped=encode(far)))
    for first, other in [('A', 'B'), ('B', 'A')]:
        baseline = table['S', other][-1] - CORES[other]
        changed = table[first, other][-1] - CORES[first]
        assert len(baseline & changed) == 2
    save('local', rows)
    return table


def shifted(points, dt):
    return {flight(p, dt) for p in points}


def preload(word, gap, table):
    """Compare the actual closed world to a superposition of isolated trials."""
    assert gap % 4 == 0 and gap >= 96
    z = set(S)
    for j, k in enumerate(word):
        z.update(shifted(PULSES[k], -j*gap))
    assert len(z) == 4 + sum(len(PULSES[k]) for k in word)
    path = trace(z, 0, (len(word)-1)*gap + END)
    key, previous = 'S', []
    mismatch, difference, probes = None, '', ''
    arrival, cores, responses, decoded = '', '', [], ''
    for j, k in enumerate(word):
        t = j*gap
        h = table[key, k]
        key = label(h[-1])
        arrival += '+' if PULSES[k] <= path[t] else '-'
        final = path[t+END]
        cores += label(final)
        measured = box(final, 44) - box(final)
        responses.append(str(sum(x < 0 and y < 0 for x, y in measured)))
        if k in 'XY':
            # Exactly one occupancy bit on the full grid, without observing the core.
            probes += str(int(DETECTOR in final))
        if k == 'R':
            # Decode only from the output, with no access to the previous state.
            counts = tuple(sum((x > 0, y > 0) == signs for x, y in measured)
                           for signs in ((False, False), (True, False), (False, True), (True, True)))
            decoded += {(0, 0, 0, 6): 'A', (0, 1, 3, 2): 'B',
                        (2, 1, 1, 2): 'S'}.get(counts, '?')
        for dt in range(gap if j+1 < len(word) else END+1):
            expected = set(h[dt] if dt <= END else
                           ORBITS[key][dt % 4])
            if dt > END:
                expected.update(shifted(h[-1] - CORES[key], dt-END))
            for time, far in previous:
                expected.update(shifted(far, t+dt-time))
            for n in range(j+1, len(word)):
                expected.update(shifted(PULSES[word[n]], t+dt-n*gap))
            if path[t+dt] != expected and mismatch is None:
                mismatch = t+dt
                difference = encode(path[t+dt] ^ expected)
        previous.append((t+END, h[-1] - CORES[key]))
    return dict(word=word, gap=gap, points=len(z), steps=len(path)-1, input_ok=arrival,
                cores=cores, NW=' '.join(responses), probes=probes, decoded=decoded,
                first_difference=mismatch, changed_cells=difference)


ORBITS = {k: trace(s, 0, 4) for k, s in CORES.items()}


def separate_inputs(table):
    # This control alone adds new points at slot boundaries. It removes nothing.
    rows = []
    for letters in product('AB', repeat=6):
        z = S
        key, read = 'S', []
        for j, k in enumerate(letters):
            assert not (z & PULSES[k])
            h = trace(z | PULSES[k], j*64, (j+1)*64)
            key = letters[0]
            assert box(h[END], 44) == table['S' if not j else key, k][-1]
            read.append(sum(x < 0 and y < 0 for x, y in box(h[END], 44)-box(h[END])))
            assert read[-1] == 2*int(j > 0 and k == key)
            z = h[-1]
            assert box(z) == CORES[key] and len(z) == 4 + 4*(j+1)
        rows.append(dict(word=''.join(letters), NW=' '.join(map(str, read)), final=label(z)))
    save('separate', rows)


def main():
    table = local()
    rows = []
    for gap in (96, 128, 256, 1024):
        for prev, test in product('AB', 'ABab'):
            rows.append(preload(prev+test, gap, table))
    for word in product('AB', 'R', 'AB', 'AB'):
        rows.append(preload(''.join(word), 128, table))
        assert rows[-1]['decoded'] == word[0]
        assert rows[-1]['NW'] == '0 0 0 ' + ('2' if word[2] == word[3] else '0')
    assert all(r['first_difference'] is None for r in rows)
    save('pairs_rewrite', rows)
    triples = []
    for gap in (96, 128, 256):
        for letters in product('AB', repeat=3):
            r = preload(''.join(letters), gap, table)
            fail = len(set(letters)) == 1
            assert (r['first_difference'] is not None) == fail
            assert r['input_ok'] == ('++-' if fail else '+++')
            triples.append(r)
    save('triples', triples)
    separate_inputs(table)
    cycles = []
    for letters in product('AB', repeat=6):
        word = ''.join(x+'R' for x in letters)
        r = preload(word, 128, table)
        assert r['first_difference'] is None
        assert r['decoded'] == ''.join(letters)
        assert r['cores'] == word.replace('R', 'S')
        cycles.append(r)
    save('cycles', cycles)
    reads = []
    for letters in product('AB', repeat=6):
        word = ''.join(x+'XYR' for x in letters)
        r = preload(word, 128, table)
        assert r['first_difference'] is None
        assert r['decoded'] == ''.join(letters)
        assert r['cores'] == ''.join(x*3+'S' for x in letters)
        assert r['probes'] == ''.join('10' if x == 'A' else '01' for x in letters)
        reads.append(r)
    for key in 'SAB':
        for order in ('XY', 'YX'):
            word = (key if key != 'S' else '') + order*8
            r = preload(word, 128, table)
            assert r['first_difference'] is None and r['cores'] == key*len(word)
            assert r['probes'] == ''.join(str(int(key == t)) for t in
                                         (order.replace('X', 'A').replace('Y', 'B')*8))
            reads.append(r)
    save('reads', reads)
    print('Checks passed: %d pairs/rewrites, %d triples, %d resets, %d probe sequences.'
          % (len(rows), len(triples), len(cycles), len(reads)))


if __name__ == '__main__':
    main()
