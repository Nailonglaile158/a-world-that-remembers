"""Separate implementation: no import of experiment.py or h1 code. Not AGY."""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def evolve(s, t, rule, variant):
    if rule == 'H':
        z = []
        for i in range(len(s)):
            if variant == 'freeze' and i < len(s)-1:
                z.append(s[i])
            elif i == 0:
                z.append(1-s[i])
            elif variant == 'cut':
                z.append(s[i])
            else:
                z.append((s[i]+s[i-1]) % 2)
        if t % 2 == 1:
            z += [z[-1]]
        return z
    if rule == 'R':
        z = []
        for i, v in enumerate(s):
            if v == 2:
                z.append(0)
            elif v == 0:
                z.append(int(variant != 'no_regen'))
            else:
                active_neighbors = sum(s[j % len(s)] == 2 for j in (i-1, i+1))
                z.append(2 if active_neighbors and variant != 'no_birth' else 1)
        return z
    # Direct geometric reflection; no mask lookup from the producer.
    phase = t % 2
    origins = {(x-((x-phase) % 2), y-((y-phase) % 2)) for x, y in s}
    z = set()
    for x, y in origins:
        local = {(dx, dy) for dx in (0, 1) for dy in (0, 1)
                 if (x+dx, y+dy) in s}
        if len(local) == 1:
            local = {(1-dx, 1-dy) for dx, dy in local}
        elif len(local) == 2:
            a, b = local
            if a[0] != b[0] and a[1] != b[1]:
                local = {(dx, dy) for dx in (0, 1) for dy in (0, 1)} - local
        z.update((x+dx, y+dy) for dx, dy in local)
    return z


def local(s, rule):
    if rule == 'H':
        return str(s[-1])
    if rule == 'R':
        codes = ('100', '010', '001')
        return ''.join(codes[s[i % len(s)]] for i in (-1, 0, 1))
    return ''.join(str(int((x, y) in s)) for y in range(-2, 3) for x in range(-2, 3))


def probe(s, t, rule, variant, on):
    s = s.copy()
    if rule == 'H':
        s[-1] = on
    elif rule == 'R':
        for i in (-1, 0, 1):
            s[i] = 1
        s[0] = 2 if on else 1
    else:
        for x in range(-2, 3):
            for y in range(-2, 3):
                s.discard((x, y))
        if on:
            s.add((0, 0))
    bits = []
    for k in range(t, t+16):
        s = evolve(s, k, rule, variant)
        bits.append(local(s, rule))
    return ''.join(bits)


def read_csv(name):
    with (HERE/name).open() as f:
        return list(csv.DictReader(f))


def check():
    if not __debug__:
        raise RuntimeError('Run without -O so verification assertions are enabled')
    design_hash = hashlib.sha256((HERE/'DESIGN.md').read_bytes()).hexdigest()
    assert design_hash == (HERE/'design.sha256').read_text().split()[0]
    protected = json.loads((HERE/'protected-before.json').read_text())
    root = HERE.parents[1]
    after = {p: hashlib.sha256((root/p).read_bytes()).hexdigest() for p in protected}
    assert after == protected
    actual_files = {str(p.relative_to(root)) for p in (root/'h1').rglob('*') if p.is_file()}
    assert actual_files == {p for p in protected if p.startswith('h1/')}
    items = {i['id']: i for i in json.loads((HERE/'inputs.json').read_text())}
    assert len(items) == 86
    for item in items.values():
        a, b = item['a'], item['b']
        if item['rule'] == 'B':
            assert set(map(tuple, a)) ^ set(map(tuple, b)) == {(0, 0)}
        else:
            assert a[1:] == b[1:]
            assert b[0] == (1-a[0] if item['rule'] == 'H' else (2, 2, 1)[a[0]])
    rows = {(r['input_id'], r['variant'], int(r['t'])): r for r in read_csv('trajectory.csv')}
    obs = read_csv('readings.csv')
    cases = read_csv('cases.csv')
    assert len(cases) == len(obs) == len({c['case_id'] for c in cases}) == 576
    assert len(rows) == 1152
    for case, result in zip(cases, obs):
        assert all(case[k] == result[k] for k in case)
    saved = {}
    summary = json.loads((HERE/'summary.json').read_text())
    assert summary['design_sha256'] == design_hash
    runs = summary['runs']
    variants = {'H': ('main', 'cut', 'freeze'), 'R': ('main', 'no_birth', 'no_regen'),
                'B': ('main',)}
    expected = {(i, v) for i, item in items.items() for v in variants[item['rule']]}
    assert len(runs) == len(expected) and {(r['input_id'], r['variant']) for r in runs} == expected
    assert {(c['input_id'], c['variant'], int(c['delay'])) for c in cases} == {
        (i, v, t) for i, v in expected for t in (32, 128, 256)}
    snapshot_count = 0
    for run in runs:
        item = items[run['input_id']]
        rule, variant = run['rule'], run['variant']
        assert (rule, run['family'], run['seed']) == (item['rule'], item['family'], item['seed'])
        for branch in ('a', 'b'):
            raw = item[branch]
            s = set(map(tuple, raw)) if rule == 'B' else list(raw)
            regen = consumed = changed_history = node_updates = 0
            seen, repeat = {}, None
            late, window, support, changed = [], set(), set(), 0
            lesion = None
            for t in range(513):
                signature = (tuple(sorted(s)) if rule == 'B' else tuple(s),
                             t % 2 if rule != 'R' else 0)
                if repeat is None and signature in seen:
                    repeat = dict(first=seen[signature], second=t, period=t-seen[signature])
                seen.setdefault(signature, t)
                if t in (32, 128, 256):
                    saved[item['id'], variant, branch, t] = s.copy()
                if branch == 'a' and t in (0, 16, 64, 128, 256, 512):
                    r = rows[item['id'], variant, t]
                    if rule == 'H':
                        assert int(r['nodes']) == len(s) == len(raw)+t//2
                        assert int(r['edges']) == len(s)-1 and int(r['capacity_bits']) == len(s)+1
                        assert int(r['ones']) == sum(s)
                        assert int(r['history_changes']) == changed_history
                        assert int(r['node_updates']) == node_updates
                    elif rule == 'R':
                        assert int(r['sites']) == len(s) and int(r['storage_bits']) == 2*len(s)
                        assert int(r['active']) == s.count(2)
                        assert int(r['fuel']) == s.count(1)
                        assert int(r['exhausted']) == s.count(0)
                    else:
                        assert len(s) == len(raw) == int(r['particles'])
                        area = 0 if not s else ((max(x for x, y in s)-min(x for x, y in s)+1)
                                  *(max(y for x, y in s)-min(y for x, y in s)+1))
                        assert area == int(r['bbox_area'])
                        assert int(r['support_box_area']) == (32+2*t)**2
                        assert int(r['sparse_coordinate_bits']) == 2*len(s)*(31+2*t).bit_length()
                        assert int(r['phase_bits']) == 1
                    if t == 512:
                        assert all(int(r[k]) == v for k, v in run['final'].items())
                    assert int(r['replenishments']) == regen
                    assert int(r['consumptions']) == consumed
                    snapshot_count += 1
                if t == 384 and rule == 'R':
                    lesion = s.copy()
                    for i in (-1, 0, 1):
                        if lesion[i] == 2:
                            lesion[i] = 0
                if t == 512:
                    break
                z = evolve(s, t, rule, variant)
                if rule == 'B':
                    assert len(z) == len(s)
                    if t in (0, 127, 511):
                        assert evolve(z, t, rule, variant) == s
                if rule == 'R':
                    regen += sum((a, b) == (0, 1) for a, b in zip(s, z))
                    consumed += sum((a, b) == (1, 2) for a, b in zip(s, z))
                if rule == 'H':
                    node_updates += len(s)
                    changed_history += sum(a != b for a, b in zip(s[:-1], z[:-1]))
                if t >= 384:
                    changed += int(z != s)
                    window.add(local(z, rule))
                    if rule == 'R':
                        late.append(z.count(2))
                        support.update(i for i, v in enumerate(z) if v == 2)
                s = z
            if branch == 'a':
                assert run['repeat'] == repeat
                assert run['late_changed_steps'] == changed
                assert run['local_patterns'] == len(window)
                assert run['persistent_activity'] == (bool(late) and min(late) > 0)
                assert run['late_support'] == len(support)
                assert run['late_min_active'] == min(late, default=None)
                assert run['late_max_active'] == max(late, default=None)
                assert run['history_changes'] == changed_history
                assert run['node_updates'] == node_updates
                assert run['replenishments'] == regen and run['consumptions'] == consumed
                if lesion is not None:
                    for t in range(384, 512):
                        lesion = evolve(lesion, t, rule, variant)
                    assert run['damage_survives'] == (2 in lesion)
    checked_bits = 0
    for r in obs:
        assert r['duration'] == '16' and r['rule'] == items[r['input_id']]['rule']
        traces = []
        for branch in ('a', 'b'):
            s = saved[r['input_id'], r['variant'], branch, int(r['delay'])]
            for on in (0, 1):
                result = probe(s, int(r['delay']), r['rule'], r['variant'], on)
                assert result == r[branch+str(on)], r['case_id']
                traces.append(result)
                checked_bits += len(result)
        a, b, c, d = traces
        assert int(r['D0']) == sum(x != y for x, y in zip(a, c))
        assert int(r['D1']) == sum(x != y for x, y in zip(b, d))
        assert int(r['C']) == sum((w != x) != (y != z) for w, x, y, z in zip(a, b, c, d))
    def digest(mapping):
        return hashlib.sha256(json.dumps(mapping, sort_keys=True).encode()).hexdigest()
    result = dict(status='passed', inputs=len(items), runs=len(runs), cases=len(obs),
                  snapshot_rows=snapshot_count, readout_bits=checked_bits,
                  design_sha256=design_hash, protected_before_sha256=digest(protected),
                  protected_after_sha256=digest(after),
                  protected_files=len(protected), independent_reviewer=False)
    (HERE/'verification.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    check()
