"""Finite contact chemistry. Run without -O from any directory."""
import csv
import hashlib
import json
import random
from collections import Counter
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITES = range(64)
N = tuple((8*(i//8)+(i+1)%8, (i+(8 if (i+i//8)%2 == 0 else -8))%64,
           8*(i//8)+(i-1)%8) for i in SITES)
W = (0,) + N[0]
SNAPS = (0, 16, 64, 128, 256, 512)
DELAYS = (32, 128, 256)
RULES = ('C1', 'C2')
VARIANTS = ('main', 'no_bond', 'freeze_core')
EDGES = frozenset((i, j) for i in SITES for j in N[i] if i < j)
TOUCH = frozenset(e for e in EDGES if set(e).intersection(W))
WINDOW = sum(1 << i for i in W)


def bit(s, i):
    return (s >> i) & 1


def bits(s):
    return format(s, '064b')[::-1]


def inputs():
    rows = []
    for k in (1, 16, 32):
        for seed in ([-1] if k == 1 else range(16)):
            selected = [0] if k == 1 else random.Random(seed).sample(SITES, k)
            a = sum(1 << i for i in selected)
            i, j = next((i, N[i][d]) for d in (0, 1) for i in SITES
                        if bit(a, i) != bit(a, N[i][d]))
            b = a ^ (1 << i) ^ (1 << j)
            rows.append(dict(id='i%02d' % len(rows), seed=seed, k=k,
                             swap=[i, j], a=bits(a), b=bits(b), bonds=[]))
    return rows


def start(row, branch):
    return int(row[branch][::-1], 2), frozenset()


def links(edges):
    adj = [set() for _ in SITES]
    for i, j in edges:
        adj[i].add(j)
        adj[j].add(i)
    return adj


def catalysts(i, j, s, adj):
    # External edges with at least one endpoint adjacent to the collision.
    for u in N[i]+N[j]:
        if u != i and u != j:
            for v in adj[u]:
                if v != i and v != j and (bit(s, u) or bit(s, v)):
                    yield (min(u, v), max(u, v))


def react(state, rule, variant, block=None):
    # block is for counterfactual copies in diagnostics only.
    s, edges = state
    adj = links(edges)
    one = [bit(s, i) for i in SITES]
    core = {i for i in SITES if len(adj[i]) >= 2}
    frozen = core if variant == 'freeze_core' else set()
    offers = {}
    gated = {}
    for i in SITES:
        if not one[i] or i in frozen:
            continue
        for j in N[i]:
            if one[j] or j in frozen:
                continue
            if block == 'boundary' and ((i in W) != (j in W)):
                continue
            if block == 'core' and (i in core or j in core):
                continue
            witness = None
            if rule == 'C1' and j in adj[i]:
                # Subtract the donor, counted at the receiving end.
                if sum(one[u] for u in adj[i])+sum(one[u] for u in adj[j]) != 2:
                    continue
            if rule == 'C2' and j not in adj[i] and (adj[i] or adj[j]):
                witness = next(catalysts(i, j, s, adj), None)
                if witness is None or block == 'catalysis':
                    continue
            offers[i] = j
            if witness is not None:
                gated[i] = witness
            break
    z = s
    swaps = []
    for j in set(offers.values()):
        i = next(i for i in reversed(N[j]) if offers.get(i) == j)
        swaps.append((i, j, gated.get(i)))
        z ^= (1 << i) | (1 << j)
    if variant == 'no_bond':
        new = frozenset()
    else:
        trigger = 1 if rule == 'C1' else 2
        new = frozenset((i, j) for i, j in EDGES if (one[i] or one[j]) and
                        ((i, j) in edges or one[i]+one[j] == trigger))
    return (z, new), swaps


@lru_cache(maxsize=4096)
def advance(state, rule, variant):
    return react(state, rule, variant)[0]


@lru_cache(maxsize=4096)
def molecular(edges):
    assert edges <= EDGES
    adj = links(edges)
    cores = frozenset(i for i in SITES if len(adj[i]) >= 2)
    unseen = set(SITES)
    hist = Counter()
    while unseen:
        stack = [unseen.pop()]
        n = 0
        while stack:
            i = stack.pop()
            n += 1
            for j in adj[i]:
                if j in unseen:
                    unseen.remove(j)
                    stack.append(j)
        hist[n] += 1
    return cores, sum(n*c for n, c in hist.items()), max(hist), ' '.join(
        '%d:%d' % pair for pair in sorted(hist.items()))


def frame(state):
    s, edges = state
    return ''.join(str(bit(s, i))+''.join(str(int((min(i,j),max(i,j)) in edges))
                   for j in N[i]) for i in W)


def reset(state, on):
    return (state[0] & ~WINDOW) | on, state[1]-TOUCH


def observe(state, rule, variant, on, block=None):
    current = reset(state, on)
    count = bin(current[0]).count('1')
    out = []
    for _ in range(16):
        current = (advance(current, rule, variant) if block is None
                   else react(current, rule, variant, block)[0])
        assert bin(current[0]).count('1') == count and current[1] <= EDGES
        out.append(frame(current))
    return ''.join(out)


def distances(traces):
    x, y, z, w = (int(t, 2) for t in traces)
    cross = x ^ y ^ z ^ w
    return [bin(v).count('1') for v in (x ^ z, y ^ w, cross, cross & int('1000'*64, 2))]


def translate(state, dx, dy):
    s, bonds = state
    perm = [8*((i//8+dy)%8)+(i+dx)%8 for i in SITES]
    return (sum(bit(s,i) << perm[i] for i in SITES),
            frozenset(tuple(sorted((perm[i],perm[j]))) for i,j in bonds))


def classify(tail):
    if len(set(tail)) == 1:
        return ('crystal' if tail[0][1] else 'still_free'), None
    for dx in range(8):
        for dy in range(dx%2, 8, 2):
            if (dx or dy) and all(translate(x, dx, dy) == y for x,y in zip(tail,tail[1:])):
                return 'rigid', [dx,dy]
    for t in range(113):
        part = tail[t:t+17]
        common = frozenset.intersection(*(s[1] for s in part))
        for i, group in enumerate(links(common)):
            if len(group) >= 2 and sum(bit(x[0]^y[0], i) for x,y in zip(part,part[1:])) >= 2:
                return 'live', [384+t, i, *sorted(group)[:2]]
    return 'other', None


def natural(row, branch, rule, variant, writer):
    state = start(row, branch)
    saved, seen, tail = {}, {}, []
    repeat = None
    changes = spins = inner = catalysis = late_cat = 0
    formed = broken = peak = total_swaps = 0
    swaps = []
    prev = state
    for t in range(513):
        s, e = state
        core, atoms, largest, hist = molecular(e)
        k = bin(s).count('1')
        assert atoms == 64 and k == row['k'] and 0 <= s < (1 << 64)
        if t in DELAYS:
            saved[t] = state
        if t >= 384:
            tail.append(state)
        if repeat is None and state in seen:
            repeat = [seen[state],t,t-seen[state]]
        seen.setdefault(state,t)
        gates = sum(w is not None for i,j,w in swaps)
        if t >= 385:
            changes += state != prev
            spins += s != prev[0]
            inner += any(bit(s ^ prev[0], i) for i in molecular(prev[1])[0])
            late_cat += gates
        added, lost = len(e-prev[1]), len(prev[1]-e)
        formed += added
        broken += lost
        peak = max(peak, largest)
        total_swaps += len(swaps)
        catalysis += gates
        writer.writerow([row['id'],rule,variant,branch,t,atoms,k,1,len(e),largest,hist,
                         len(core),len(swaps),added,lost,gates,int(t in SNAPS),
                         bits(s) if t in SNAPS else '',
                         ' '.join('%d-%d' % p for p in sorted(e)) if t in SNAPS else ''])
        if t < 512:
            prev = state
            state, swaps = react(state, rule, variant)
    kind, witness = classify(tail)
    return saved, dict(input_id=row['id'],rule=rule,variant=variant,branch=branch,k=k,
                       repeat=repeat, late_repeat=len(set(tail)) < 129,
                       late_changes=changes,late_spins=spins,late_core=inner,
                       classification=kind,witness=witness,peak=peak,formed=formed,
                       broken=broken,swaps=total_swaps,catalysis=catalysis,
                       late_catalysis=late_cat,final_bonds=len(e),final_largest=largest)


def run():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    sha = hashlib.sha256((HERE/'DESIGN.md').read_bytes()).hexdigest()
    assert sha == (HERE/'design.sha256').read_text().split()[0]
    assert (HERE/'protected-before.json').is_file()
    rows = inputs()
    (HERE/'inputs.json').write_text(json.dumps(rows,indent=2)+'\n')
    summaries = []
    n = 0
    with (HERE/'trajectory.csv').open('w',newline='') as f, (HERE/'cases.csv').open(
            'w',newline='') as g, (HERE/'readings.csv').open('w',newline='') as h:
        traj, cases, readings = (csv.writer(x,lineterminator='\n') for x in (f,g,h))
        traj.writerow('input_id rule variant branch t atoms ones conserved bonds largest hist cores swaps formed broken catalysis snapshot bits edges'.split())
        keys = 'case_id input_id rule variant delay duration'.split()
        cases.writerow(keys)
        readings.writerow(keys+'a0 a1 b0 b1 D0 D1 C C_state sham_D0 sham_D1 sham_C atom_delta a_removed_ones a_removed_bonds b_removed_ones b_removed_bonds probe0_added probe1_added'.split())
        for rule in RULES:
            for v in VARIANTS:
                for row in rows:
                    saved = []
                    for branch in 'ab':
                        states, summary = natural(row,branch,rule,v,traj)
                        summaries.append(summary)
                        saved.append(states)
                    # A full third evolution from a; no use of saved checkpoints.
                    sham = start(row,'a')
                    for t in range(1,257):
                        sham = react(sham,rule,v)[0]
                        if t not in DELAYS:
                            continue
                        case = ['c%04d' % n,row['id'],rule,v,t,16]
                        cases.writerow(case)
                        pair = [states[t] for states in saved]
                        assert sham == pair[0]
                        traces = [observe(s,rule,v,p) for s in pair for p in (0,1)]
                        controls = [observe(sham,rule,v,p) for p in (0,1)]
                        check = distances(traces[:2]+controls)[:3]
                        assert check == [0,0,0]
                        cost = [v0 for s,e in pair for v0 in
                                (bin(s & WINDOW).count('1'),len(e & TOUCH))]
                        readings.writerow(case+traces+distances(traces)+check+[0]+cost+[0,1])
                        n += 1
                print(rule,v,'completed',len(rows),'pairs; cumulative cases',n,flush=True)
    (HERE/'summary.json').write_text(json.dumps(dict(design_sha256=sha,runs=summaries),
                                               indent=2)+'\n')
    print('design',sha,'natural trajectories',len(summaries),'cases',n,'sham passed',n)


if __name__ == '__main__':
    run()
