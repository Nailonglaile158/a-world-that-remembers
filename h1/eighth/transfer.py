"""Round eight. Store a choice, send it, then time a single reflected point per site."""
import csv
from itertools import combinations
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'seventh'))
from selectivity import CORES, PULSES, S, encode, flight, shifted, trace

# At t=64 the same pulse is incident in both histories of a given layout.
COPY = {(-16, -16), (-16, -20), (-16, -24), (-20, -16)}
MOVE = {(-16, -12), (-16, -16), (-18, -14), (-18, -22),
        (-20, -16), (-22, -22), (-22, -30)}
WRITE = {'A': {(15, 11), (19, 11)}, 'B': {(15, 15), (15, 19)}}
DIVERT = {(-50, -50), (-48, -52)}
SEND, CUT = 64, 112
PING, ECHO = (13, -12), (40, -39)
DECODE = {44: 'A', 48: 'S', 52: 'B'}
LAYOUTS = {'copy': 'ON', 'fan': 'ONE', 'move': 'OT'}


def save(name, rows):
    out = HERE / 'results'
    out.mkdir(exist_ok=True)
    with (out / (name+'.csv')).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def at(site, p, distance):
    x, y = p
    d = distance
    return {'O': (x, y), 'N': (-1-d-y, -1-d-x),
            'E': (6+d+y, 2+d+x), 'T': (d+x, d+y)}[site]


def core(site, key, d):
    return {at(site, p, d) for p in CORES[key]}


def state(z, sites, d):
    word = ''
    for s in sites:
        x0, y0 = at(s, (0, 0), d)
        local = {(x, y) for x, y in z if max(abs(x-x0), abs(y-y0)) <= 7}
        word += next((k for k in CORES if local == core(s, k, d)), '-')
    return word


def stimulus(mode):
    return MOVE if mode == 'move' else COPY


def initial(mode, k, d, read_at, action='normal'):
    sites = LAYOUTS[mode]
    parts = [core(s, 'S', d) for s in sites]
    if mode == 'copy':
        parts.append(PULSES[k])
    else:
        parts.append(WRITE[k])
        if action != 'no_diversion':
            parts.append(DIVERT)
    if action != 'no_send':
        parts.append(shifted(stimulus(mode), -SEND))
    if action != 'no_read':
        parts.append({flight(at(s, PING, d), -read_at) for s in sites})
    z = set.union(*parts)
    assert len(z) == sum(map(len, parts))
    assert state(z, sites, d) == 'S'*len(sites)
    return z


def branch(z, s):
    # Fixed windows at time 112 in the full world. No tracking of particle IDs.
    sign = -1 if s == 'N' else 1
    return {p for p in z if all(16 <= sign*u <= 46 for u in p)}


def timed_read(h, sites, d, read_at):
    stamps, answer = [], ''
    for s in sites:
        if at(s, PING, d) not in h[read_at]:
            stamps.append('missing')
            answer += '?'
            continue
        hits = [t for t in range(36, 61) if at(s, ECHO, d) in h[read_at+t]]
        stamps.append('/'.join(map(str, hits)) or '-')
        answer += DECODE.get(hits[0], '?') if len(hits) == 1 else '?'
    return ' '.join(stamps), answer


def certify(z, sites, word, d):
    # Beyond the enclosing square, every free point has one outward coordinate.
    fixed = set.union(*(core(s, k, d) for s, k in zip(sites, word)))
    assert fixed <= z
    orbit = trace(fixed, 0, 4)
    assert orbit[4] == fixed and orbit[2] != fixed
    radius = max(abs(u) for frame in orbit for p in frame for u in p)
    far = z - fixed
    for p in far:
        assert any(abs(u) > radius+1 and abs(v) > abs(u)
                   for u, v in zip(p, flight(p, 1)))
    for p, q in combinations(far, 2):
        assert any(abs(a-b) > 1 and (a-b)*(c-e) >= (a-b)**2
                   for a, b, c, e in zip(p, q, flight(p, 1), flight(q, 1)))
    return len(far)


def target(mode, key):
    return 'S'+key if mode == 'move' else key*len(LAYOUTS[mode])


def trial(mode, k, d=128, wait=96, action='normal', site='', prefix=None):
    sites = LAYOUTS[mode]
    read_at = SEND+d+wait
    finish = read_at+3*d+160
    assert d % 4 == wait % 4 == 0
    other = 'B' if k == 'A' else 'A'
    expected = target(mode, k)
    removed = added = set()
    if action in ('swap_source', 'block', 'swap_signal'):
        t = SEND if action == 'swap_source' else CUT
        h = prefix[k][:t]
        z = prefix[k][t]
        if action == 'swap_source':
            removed, added = CORES[k], CORES[other]
            expected = target(mode, other)
        else:
            removed = branch(z, site)
            assert len(removed) == (dict(A=7, B=4)[k] if mode == 'move' else 2)
            if action == 'swap_signal':
                added = branch(prefix[other][t], site)
            i = sites.index(site)
            expected = expected[:i]+('S' if action == 'block' else other)+expected[i+1:]
        assert removed <= z and not ((z-removed) & added)
        h += trace((z-removed) | added, t, finish)
    else:
        h = trace(initial(mode, k, d, read_at, action), 0, finish)
        if action == 'no_send':
            expected = k + 'S'*(len(sites)-1)
    written = state(h[SEND], sites, d)
    delivered = state(h[SEND+d+48], sites, d)
    final = state(h[-1], sites, d)
    times, answer = timed_read(h, sites, d, read_at)
    far = ''
    if action != 'no_diversion':
        assert written == (other if action == 'swap_source' else k)+'S'*(len(sites)-1)
        if action != 'no_send':
            assert stimulus(mode) <= h[SEND]
        assert delivered == final == expected, (mode, k, d, action, site, delivered, final, expected)
        if action == 'no_read':
            assert answer == '?'*len(sites)
        else:
            assert answer == expected, (mode, k, d, action, times, answer, expected)
        far = certify(h[-1], sites, final, d)
    else:
        assert final != expected
    row = dict(mode=mode, sites=sites, input=k, d=d, action=action, site=site,
               start_count=len(h[0]), written=written, read_at=read_at,
               delivered=delivered, echoes=times, decoded=answer, final=final,
               finish=finish, escaping=far, removed=encode(removed), added=encode(added))
    return h, row


def cases():
    for mode, sites in LAYOUTS.items():
        prefix = {}
        for k in 'AB':
            for d, wait in [(96, 96), (128, 96), (192, 96), (256, 96), (128, 1024)]:
                h, row = trial(mode, k, d, wait)
                yield h, row, None
                if (d, wait) == (128, 96):
                    prefix[k] = h
        for k in 'AB':
            controls = [('no_send', ''), ('no_read', ''), ('swap_source', '')]
            if mode != 'copy':
                controls.append(('no_diversion', ''))
            controls += [(a, s) for s in sites[1:] for a in ('block', 'swap_signal')]
            for a, s in controls:
                h, row = trial(mode, k, action=a, site=s, prefix=prefix)
                yield h, row, {'swap_source': SEND, 'block': CUT, 'swap_signal': CUT}.get(a)

    # A bare launch pulse aimed at a blank or absent sender. No writing or diversion.
    for mode, sites in LAYOUTS.items():
        for k in ('S', '-'):
            z = set.union(*(core(s, 'S', 128) for s in sites))
            if k == '-':
                z -= S
            z |= shifted(stimulus(mode), -SEND)
            z |= {flight(at(s, PING, 128), -288) for s in sites}
            h = trace(z, 0, 832)
            times, answer = timed_read(h, sites, 128, 288)
            row = dict(mode=mode, sites=sites, input=k, d=128, action='bare_pulse', site='',
                       start_count=len(z), written=state(h[64], sites, 128), read_at=288,
                       delivered=state(h[240], sites, 128), echoes=times, decoded=answer,
                       final=state(h[-1], sites, 128), finish=832, escaping='', removed='', added='')
            yield h, row, None


def main():
    runs, interventions, packets = [], [], []
    for h, row, _ in cases():
        if row['action'] != 'normal':
            interventions.append(row)
            continue
        runs.append(row)
        if (row['d'], row['read_at']) == (128, 288):
            for s in row['sites'][1:]:
                p = branch(h[CUT], s)
                assert all(shifted(p, dt) <= h[CUT+dt] for dt in range(81))
                packets.append(dict(mode=row['mode'], input=row['input'], site=s, initial=encode(h[0]),
                                    signal_112=encode(p), signal_192=encode(shifted(p, 80))))
    save('runs', runs)
    save('controls', interventions)
    save('signals', packets)
    print(f'Verified {len(runs)} full runs and {len(interventions)} controls.')


if __name__ == '__main__':
    main()
