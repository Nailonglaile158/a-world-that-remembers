"""Round nine. The same two occupied cells (in local coordinates) at every handoff."""
from itertools import combinations
from pathlib import Path
import csv
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'eighth'))
sys.path.insert(0, str(HERE.parent / 'agy' / 'eighth'))
from transfer import CORES, S, PING, ECHO, DECODE, encode, shifted, flight
from cascade import step
from fixed_r import step as independent

MESSAGE = {'A': {(-10, -18), (-10, -14)}, 'B': {(-18, -14), (-14, -14)}}
DIVERT = {(49, 49), (51, 47)}
TRIGGER = {(17, 13), (17, 17), (17, 21), (21, 13)}
AUX = DIVERT | shifted(TRIGGER, -64)
BACK = {'A': {(-31, -31), (-31, -27)}, 'B': {(-31, -35), (-27, -35)}}
CYCLE = {}
for key, points in CORES.items():
    seq = [points]
    for t in range(4):
        seq.append(step(seq[-1], t))
    assert seq[4] == points != seq[2]
    CYCLE[key] = seq[:4]


def save(name, rows):
    folder = HERE / 'results'
    folder.mkdir(exist_ok=True)
    with (folder / (name+'.csv')).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def tr(points, offset):
    return {(x+offset, y+offset) for x, y in points}


def checked(z, t):
    u = step(z, t)
    assert len(u) == len(z)
    assert independent(z, t % 2) == u and independent(u, t % 2) == z
    return u


def crop(z, x, radius=7):
    return {(a-x, b-x) for a, b in z if abs(a-x) <= radius and abs(b-x) <= radius}


def state(z, loc, t):
    known = []
    for x in loc:
        q = crop(z, x)
        known.append(next((k for k, c in CYCLE.items() if q == c[t % 4]), '-' if not q else '?'))
    return ''.join(known)


def layout(n):
    times = [164*((1 << i)-1) for i in range(n)]
    return [t-66*i for i, t in enumerate(times)], times


def prepare(n, key, read=True, skip=None):
    loc, times = layout(n)
    read_at = 2*times[-1]+256
    parts = [MESSAGE[key]]
    for i, (x, t) in enumerate(zip(loc, times)):
        parts.append(tr(S, x))
        if i < n-1:
            parts.append(tr(AUX if i != skip else DIVERT, x+t))
        if read:
            parts.append(shifted(tr({PING}, x), -read_at))
    z = set.union(*parts)
    assert sum(map(len, parts)) == len(z)
    assert state(z, loc, 0) == 'S'*n
    return z, loc, times, read_at


def local_checks():
    rows = []
    for key in 'AB':
        for active in (True, False):
            z = S | MESSAGE[key] | (AUX if active else set())
            h = [z]
            for t in range(112):
                h.append(checked(h[-1], t))
            assert all(crop(h[t], 0) == CYCLE[key][t % 4] for t in range(48, 65))
            assert crop(h[-1], 0) == CORES[key]
            far = h[-1] - CORES[key]
            if active:
                assert all(-66 <= a+b <= 166 for q in h for a, b in q)
                assert TRIGGER <= h[64]
                assert far >= BACK[key] | tr(MESSAGE[key], 46)
                side = far - BACK[key] - tr(MESSAGE[key], 46)
                assert len(side) == 4 and len(far) == 8
                assert all(31 <= a+b <= 35 and abs(a-b) >= 150 for a, b in side)
                assert all(abs(x-y) > abs(a-b) and x+y == a+b for a, b in side
                           for x, y in [flight((a, b), 1)])
                for p, q in combinations(side, 2):
                    assert any(abs(a-b) > 1 and (a-b)*(u-v) >= (a-b)**2
                               for a,b,u,v in zip(p, q, flight(p, 1), flight(q, 1)))
                for q in CYCLE[key]:
                    assert all(abs((a-b)-(u-v)) >= 4 for a,b in BACK[key] for u,v in q)
            else:
                assert all(a > 90 and b > 90 for a,b in far)
            rows.append(dict(input=key, role='relay' if active else 'last',
                             at48=encode(crop(h[48], 0)), at112=encode(h[-1])))
    save('local', rows)


def certify(z, loc, key):
    # A sufficient geometric condition for the remaining closed world.
    rest = z - set.union(*(tr(CORES[key], x) for x in loc))
    assert len(rest) == len(z)-4*len(loc)
    for p in rest:
        for x in loc:
            assert any((a < x-7 and b < a) or (a > x+7 and b > a)
                       for a, b in zip(p, flight(p, 1)))
    for p, q in combinations(rest, 2):
        assert any(abs(a-b) > 1 and (a-b)*(u-v) >= (a-b)**2
                   for a,b,u,v in zip(p, q, flight(p, 1), flight(q, 1)))


def primary(n, key, read):
    z, loc, times, rd = prepare(n, key, read)
    count = len(z)
    assert count == 10*n-4 + (n if read else 0)
    events = {t+lag: (i, lag) for i,t in enumerate(times) for lag in (0, 48, 64, 112)}
    stamps = [[] for _ in loc]
    rows = []
    finish = rd+128
    for t in range(finish+1):
        if t in events:
            i, lag = events[t]
            x = loc[i]
            if lag == 0:
                assert crop(z, x, 20) == S | MESSAGE[key]
                assert state(z, loc, t) == key*i+'S'*(n-i)
            elif lag == 48:
                assert state(z, loc, t) == key*(i+1)+'S'*(n-i-1)
                rows.append(dict(n=n, input=key, read=int(read), site=i+1, x=x, arrival=t-48,
                                 verified_at=t, memories=state(z,loc,t),
                                 outgoing_at=(t+64 if i<n-1 else '')))
            elif lag == 64 and i < n-1:
                assert tr(TRIGGER, x) <= z
            elif lag == 112 and i < n-1:
                assert tr(MESSAGE[key], x+46) | tr(BACK[key], x) <= z
        if t == rd:
            assert state(z,loc,t) == key*n
            assert all(((x+PING[0], x+PING[1]) in z) == read for x in loc)
        if 36 <= t-rd <= 60:
            for i,x in enumerate(loc):
                if (x+ECHO[0], x+ECHO[1]) in z:
                    stamps[i].append(t-rd)
        if t < finish:
            z = checked(z, t)
    assert all((len(v) == 1 and DECODE[v[0]] == key) if read else not v for v in stamps)
    assert state(z, loc, finish) == key*n
    certify(z, loc, key)
    return dict(n=n, input=key, read=int(read), points=count, distance=loc[-1],
                last_verified=times[-1]+48, read_at=rd if read else '',
                echo=' '.join(str(v[0]) for v in stamps if v), final=state(z,loc,finish),
                steps=finish), rows


if __name__ == '__main__':
    local_checks()
    runs, events = [], []
    for n in (2, 3, 4, 5, 6, 7, 8):
        for key in 'AB':
            for read in (True, False):
                row, log = primary(n, key, read)
                runs.append(row)
                events.extend(log)
        print('passed', n, flush=True)
    save('runs', runs)
    save('events', events)
    print(len(runs), 'runs,', sum(r['steps'] for r in runs), 'updates')
