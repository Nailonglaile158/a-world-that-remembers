"""Pre-registered atom round 1. Python standard library only; no old imports."""
import csv
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TIMES = (0, 16, 64, 128, 256, 512)
DELAYS = (32, 128, 256)
RULE = {1: 8, 8: 1, 2: 4, 4: 2, 6: 9, 9: 6}


def step(s, t, rule, variant='main'):
    if rule == 'H':
        if variant == 'freeze':
            z = list(s)
            z[-1] = s[-1] ^ (s[-2] if len(s) > 1 else 1)
        else:
            z = [1-s[0]] + [v ^ (s[i-1] if variant != 'cut' else 0)
                                      for i, v in enumerate(s) if i]
        if t % 2:
            z.append(z[-1])
        return z
    if rule == 'R':
        return [0 if v == 2 else (1 if variant != 'no_regen' else 0)
                if v == 0 else 2 if variant != 'no_birth' and
                (s[(i-1) % len(s)] == 2 or s[(i+1) % len(s)] == 2)
                else 1 for i, v in enumerate(s)]
    blocks = defaultdict(int)
    p = t % 2
    for x, y in s:
        bx, by = (x-p)//2*2+p, (y-p)//2*2+p
        blocks[bx, by] |= 1 << (x-bx+2*(y-by))
    out = set()
    for (x, y), v in blocks.items():
        v = RULE.get(v, v)
        out.update((x+i % 2, y+i//2) for i in range(4) if v & (1 << i))
    return out


def encode(s, rule):
    return [list(p) for p in sorted(s)] if rule == 'B' else list(s)


def decode(s, rule):
    return set(map(tuple, s)) if rule == 'B' else list(s)


def observe(s, rule):
    if rule == 'H':
        return str(s[-1])
    if rule == 'R':
        return ''.join(''.join('1' if v == j else '0' for j in range(3))
                       for v in (s[-1], s[0], s[1]))
    return ''.join('1' if (x, y) in s else '0'
                   for y in range(-2, 3) for x in range(-2, 3))


def reset_probe(s, rule, on):
    z = s.copy()
    if rule == 'H':
        z[-1] = on
    elif rule == 'R':
        z[-1] = z[0] = z[1] = 1
        if on:
            z[0] = 2
    else:
        z = {(x, y) for x, y in z if max(abs(x), abs(y)) > 2}
        if on:
            z.add((0, 0))
    return z


def reading(s, delay, rule, variant, on, stepper=step):
    z = reset_probe(s, rule, on)
    out = ''
    for t in range(delay, delay+16):
        z = stepper(z, t, rule, variant)
        out += observe(z, rule)
    return out


def distances(a0, a1, b0, b1):
    return (sum(a != b for a, b in zip(a0, b0)),
            sum(a != b for a, b in zip(a1, b1)),
            sum((a != b) != (c != d) for a, b, c, d in zip(a0, a1, b0, b1)))


def inputs():
    out = []
    def add(rule, family, seed, s):
        b = s.copy()
        if rule == 'H':
            b[0] ^= 1
        elif rule == 'R':
            b[0] = 1 if b[0] == 2 else 2
        else:
            b.symmetric_difference_update({(0, 0)})
        out.append(dict(id=f'i{len(out):03d}', rule=rule, family=family,
                        seed=seed, a=encode(s, rule), b=encode(b, rule)))
    add('H', 'single', -1, [0])
    for seed in range(16):
        rng = random.Random(seed)
        add('H', 'random8', seed, [rng.randrange(2) for _ in range(8)])
    for length in (64, 128):
        for bg in (0, 1):
            s = [bg]*length
            s[0] = 2
            add('R', f'single_L{length}_bg{bg}', -1, s)
        for seed in range(16):
            rng = random.Random(seed)
            s = []
            for _ in range(length):
                u = rng.random()
                s.append(0 if u < .45 else 1 if u < .90 else 2)
            add('R', f'random_L{length}', seed, s)
    add('B', 'single', -1, {(0, 0)})
    for density in (.1, .3):
        for seed in range(16):
            rng = random.Random(seed)
            s = {(x, y) for y in range(-16, 16) for x in range(-16, 16)
                 if rng.random() < density}
            add('B', f'random_p{density}', seed, s)
    return out


def metrics(s, rule, t):
    if rule == 'H':
        return dict(nodes=len(s), edges=len(s)-1, capacity_bits=len(s)+1,
                    ones=sum(s))
    if rule == 'R':
        return dict(sites=len(s), active=s.count(2), fuel=s.count(1),
                    exhausted=s.count(0), storage_bits=2*len(s))
    xs, ys = [x for x, _ in s], [y for _, y in s]
    box = (max(xs)-min(xs)+1)*(max(ys)-min(ys)+1) if s else 0
    # Fixed encoding in causal box containing initial [-16,15]^2 and max speed 1.
    coord_bits = (32+2*t-1).bit_length()
    return dict(particles=len(s), bbox_area=box, support_box_area=(32+2*t)**2,
                sparse_coordinate_bits=2*coord_bits*len(s), phase_bits=1)


def trajectory(initial, rule, variant, label):
    s = initial.copy()
    rows, saved, seen = [], {}, {}
    late_active, late_changes, late_window, support = [], [], set(), set()
    regen = consumed = history_changes = updates = 0
    repeat = None
    damage_state = None
    for t in range(513):
        key = (tuple(sorted(s)) if rule == 'B' else tuple(s), t % 2 if rule != 'R' else 0)
        if repeat is None and key in seen:
            repeat = dict(first=seen[key], second=t, period=t-seen[key])
        seen.setdefault(key, t)
        if t in DELAYS:
            saved[t] = s.copy()
        if t in TIMES:
            rows.append(dict(input_id=label, rule=rule, variant=variant, t=t,
                             **metrics(s, rule, t), replenishments=regen,
                             consumptions=consumed, history_changes=history_changes,
                             node_updates=updates))
        if t == 384 and rule == 'R':
            damage_state = s.copy()
            for i in (-1, 0, 1):
                if damage_state[i] == 2:
                    damage_state[i] = 0
        if t == 512:
            break
        z = step(s, t, rule, variant)
        if rule == 'H':
            updates += len(s)
            history_changes += sum(a != b for a, b in zip(s[:-1], z[:-1]))
        if rule == 'R':
            regen += sum(a == 0 and b == 1 for a, b in zip(s, z))
            consumed += sum(a == 1 and b == 2 for a, b in zip(s, z))
        if t >= 384:
            late_changes.append(int(z != s))
            late_window.add(observe(z, rule))
            if rule == 'R':
                late_active.append(z.count(2))
                support.update(i for i, v in enumerate(z) if v == 2)
        s = z
    damage_survives = None
    if damage_state is not None:
        for t in range(384, 512):
            damage_state = step(damage_state, t, rule, variant)
        damage_survives = 2 in damage_state
    summary = dict(input_id=label, rule=rule, variant=variant, final=metrics(s, rule, 512),
                   late_changed_steps=sum(late_changes), local_patterns=len(late_window),
                   persistent_activity=bool(late_active) and min(late_active) > 0,
                   late_min_active=min(late_active) if late_active else None,
                   late_max_active=max(late_active) if late_active else None,
                   late_support=len(support), damage_survives=damage_survives,
                   repeat=repeat, replenishments=regen, consumptions=consumed,
                   history_changes=history_changes, node_updates=updates)
    return rows, saved, summary


def write_csv(name, rows):
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with (HERE/name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def run():
    design_hash = hashlib.sha256((HERE/'DESIGN.md').read_bytes()).hexdigest()
    assert design_hash == (HERE/'design.sha256').read_text().split()[0]
    items = inputs()
    (HERE/'inputs.json').write_text(json.dumps(items, indent=2)+'\n')
    all_rows, summaries, readings, cases = [], [], [], []
    for item in items:
        rule = item['rule']
        variants = {'H': ('main', 'freeze', 'cut'),
                    'R': ('main', 'no_regen', 'no_birth'), 'B': ('main',)}[rule]
        a, b = decode(item['a'], rule), decode(item['b'], rule)
        for variant in variants:
            rows, sa, summary = trajectory(a, rule, variant, item['id'])
            _, sb, _ = trajectory(b, rule, variant, item['id'])
            summary.update(family=item['family'], seed=item['seed'])
            all_rows.extend(rows)
            summaries.append(summary)
            for delay in DELAYS:
                case = dict(case_id=f'c{len(cases):04d}', input_id=item['id'], rule=rule,
                            variant=variant, delay=delay, duration=16)
                cases.append(case)
                obs = [reading(state, delay, rule, variant, on)
                       for state in (sa[delay], sb[delay]) for on in (0, 1)]
                d0, d1, context = distances(*obs)
                assert distances(obs[0], obs[1], obs[0], obs[1]) == (0, 0, 0)
                readings.append(dict(**case, a0=obs[0], a1=obs[1], b0=obs[2], b1=obs[3],
                                     D0=d0, D1=d1, C=context))
        print(item['id'], rule, item['family'], flush=True)
    write_csv('trajectory.csv', all_rows)
    write_csv('readings.csv', readings)
    write_csv('cases.csv', cases)
    (HERE/'summary.json').write_text(json.dumps(dict(design_sha256=design_hash,
                                                    runs=summaries), indent=2)+'\n')


if __name__ == '__main__':
    run()
