"""Exploratory checks after the registered run. Never change the blind cases."""
import json
from pathlib import Path

from verify import evolve, probe

HERE = Path(__file__).resolve().parent


def path(item, branch):
    r = item['rule']
    raw = item[branch]
    states = [set(map(tuple, raw)) if r == 'B' else raw]
    for t in range(512):
        states.append(evolve(states[-1], t, r, 'main'))
    return states


def scan(a, b, rule, delays):
    counts = dict(D0=0, D1=0, C=0)
    for t in delays:
        x, y, z, w = [int(probe(s[t], t, rule, 'main', on), 2)
                      for s in (a, b) for on in (0, 1)]
        counts['D0'] += x != z
        counts['D1'] += y != w
        counts['C'] += bool(x ^ y ^ z ^ w)
    return dict(first=delays.start, last=delays.stop-1, **counts)


def deep_flip(a):
    changed = a[128].copy()
    changed[0] ^= 1
    for t in range(128, 512):
        changed = evolve(changed, t, 'H', 'main')
        if changed[-1] != a[t+1][-1]:
            return t+1
    return None


def winding(s):
    # Signed shortest increments along the cyclic alphabet E,F,A.
    total = sum((v-s[i-1]+1) % 3 - 1 for i, v in enumerate(s))
    assert total % 3 == 0
    return total // 3


def ring(a):
    tail = a[385:]
    shifts = [d for d in (-1, 1) if 2 in tail[0] and
              all(y == x[-d:]+x[:-d] for x, y in zip(tail, tail[1:]))]
    damaged = a[384].copy()
    for i in (-1, 0, 1):
        if damaged[i] == 2:
            damaged[i] = 0
    hits = a[384].count(2) - damaged.count(2)
    for t in range(384, 512):
        damaged = evolve(damaged, t, 'R', 'main')
    active = [s.count(2) for s in tail]
    return dict(lesion_hits=hits, damage_survives=2 in damaged,
                damaged_final_active=damaged.count(2), late_translation_per_tick=shifts,
                active_min=min(active), active_max=max(active),
                winding_values=sorted(set(map(winding, a))))


def central(s):
    return sum(max(abs(x), abs(y)) <= 2 for x, y in s)


def run():
    rows = []
    for item in json.loads((HERE/'inputs.json').read_text()):
        rule = item['rule']
        row = dict(input_id=item['id'], rule=rule, family=item['family'])
        a = path(item, 'a')
        if rule == 'H':
            row['deep_flip_first_surface_time'] = deep_flip(a)
            row['scan'] = scan(a, path(item, 'b'), rule, range(32, 497))
        elif rule == 'R':
            row.update(ring(a))
            b = path(item, 'b')
            row['perturbed_winding_values'] = sorted(set(map(winding, b)))
            row['scan'] = scan(a, b, rule, range(256, 384))
        else:
            row.update(late_always_occupied_sites=len(set.intersection(*a[385:])),
                       initial_central=central(a[0]), final_central=central(a[-1]))
        rows.append(row)
    result = dict(status='post_hoc_descriptive_only', rows=rows)
    (HERE/'diagnostics.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    run()
