"""Local cross-check via bit-parallel matching, independent of experiment.py."""
import csv
import hashlib
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALL = (1 << 64)-1
COL = 0x0101010101010101
EVEN = 0xaa55aa55aa55aa55
DIR = (0,1,2)
WINDOW = (0,1,8,7)
OUT = ALL ^ sum(1 << i for i in WINDOW)


def count(m):
    return bin(m).count('1')


def look(m, d):
    # Each result bit takes the input at its neighbor in direction d.
    if d == 0:
        return ((m & ~COL) >> 1) | ((m & COL) << 7)
    if d == 2:
        return ((m & ~(COL << 7)) << 1) | ((m & (COL << 7)) >> 7)
    return (((m >> 8) | (m << 56)) & EVEN) | (((m << 8) | (m >> 56)) & (ALL ^ EVEN))


def neighbors(m):
    return tuple(look(m,d) for d in DIR)


def core(b):
    r, v, l = b
    return (r & v) | (r & l) | (l & v)


@lru_cache(maxsize=8192)
def step(state, rule, variant):
    s,b = state
    nb = neighbors(s)
    free = ALL ^ (b[0] | b[1] | b[2])
    enabled = ALL ^ core(b) if variant == 'freeze_core' else ALL
    nxt = []
    excited = [b[d] & nb[d] for d in DIR]
    lit = [b[d] & (s | nb[d]) for d in DIR]
    outside = [look(lit[(3-d)%3] | lit[(4-d)%3], d) for d in DIR]
    sent = received = gates = 0
    for d in DIR:
        j, k = (d+1)%3, (d+2)%3
        fresh = (s ^ nb[d]) if rule == 'C1' else (s & nb[d])
        nxt.append(0 if variant == 'no_bond' else fresh | (b[d] & (s | nb[d])))
        possible = s & enabled & ~sent & look(enabled & ~s, d)
        back = 2-d
        left, right = (back+1)%3, (back+2)%3
        if rule == 'C1':
            any_one = several = 0
            for term in (excited[j],excited[k],look(excited[left],d),look(excited[right],d)):
                several |= any_one & term
                any_one |= term
            possible &= ~b[d] | (any_one & ~several)
        else:
            ordinary = b[d] | (free & look(free,d))
            possible &= ordinary | outside[j] | outside[k] | look(outside[left] | outside[right],d)
        # Scan donor directions in order, which also visits each target's
        # incoming slots in L,V,R order. Rejected proposals cannot retry.
        accepted = possible & ~look(received,d)
        sent |= possible
        received |= look(accepted,back)
        if d == 0:
            donors = 0
        donors |= accepted
        if rule == 'C2':
            gates += count(accepted & ~ordinary)
    assert count(donors) == count(received) and not donors & received
    return (s ^ donors ^ received, tuple(nxt)), count(received), gates


# Undirected edge table for component and witness checks.
EDGES = [(i, (i//8)*8+(i+1)%8, 0) for i in range(64)]
EDGES += [(i,(i+8)%64,1) for i in range(64) if EVEN >> i & 1]


@lru_cache(maxsize=8192)
def stats(b):
    assert b[2] == look(b[0],2) and b[1] == look(b[1],1)
    parent = list(range(64))

    def root(i):
        while i != parent[i]:
            i = parent[i]
        return i

    pairs = []
    for i,j,d in EDGES:
        if b[d] >> i & 1:
            parent[root(i)] = root(j)
            pairs.append(tuple(sorted((i,j))))
    sizes = Counter(Counter(root(i) for i in range(64)).values())
    hist = ' '.join('%d:%d' % q for q in sorted(sizes.items()))
    return len(pairs), max(sizes), hist, count(core(b)), sorted(pairs)


def displacement(state, dx, dy):
    planes = []
    for a in (state[0],*state[1]):
        for _ in range(dx):
            a = look(a,2)
        planes.append(((a << (dy*8)) | (a >> (64-dy*8))) & ALL)
    return planes[0],tuple(planes[1:])


def classify(states):
    if len(set(states)) == 1:
        return ('crystal' if any(states[0][1]) else 'still_free'), None
    for dx in range(8):
        for dy in range(8):
            if (dx+dy)%2 or dx+dy == 0:
                continue
            if all(displacement(a,dx,dy) == b for a,b in zip(states,states[1:])):
                return 'rigid', [dx,dy]
    # Accumulate centers changing twice and bonds surviving all 17 frames.
    for t in range(113):
        first = twice = 0
        common = [ALL]*3
        last = states[t][0]
        for s,b in states[t:t+17]:
            twice |= first & (s ^ last)
            first |= s ^ last
            last = s
            for d in DIR:
                common[d] &= b[d]
        hits = core(common) & twice
        if hits:
            i = (hits & -hits).bit_length()-1
            adj = sorted(x+y-i for x,y in stats(tuple(common))[4] if i in (x,y))
            return 'live', [384+t,i,*adj[:2]]
    return 'other', None


def natural(row, rule, variant, branch, reader):
    state = (sum(int(c)<<i for i,c in enumerate(row[branch])),(0,0,0))
    seen, saved, tail = {}, {}, []
    repeat = None
    changes = spins = inner = gates = late_cat = peak = total = formed = broken = 0
    nswap = ngate = 0
    prev = state
    for t in range(513):
        s,b = state
        assert count(s) == row['k']
        if t in (32,128,256):
            saved[t] = state
        if t >= 384:
            tail.append(state)
        if state in seen and repeat is None:
            repeat = [seen[state], t, t-seen[state]]
        seen.setdefault(state,t)
        if t > 384:
            changes += prev != state
            spins += prev[0] != s
            inner += bool((prev[0]^s) & core(prev[1]))
            late_cat += ngate
        bond, largest, hist, cores, pairs = stats(b)
        add = sum(count(y & ~x) for x,y in zip(prev[1],b))//2
        lost = sum(count(x & ~y) for x,y in zip(prev[1],b))//2
        peak = max(peak,largest)
        total += nswap
        formed += add
        broken += lost
        gates += ngate
        snap = t in (0,16,64,128,256,512)
        data = [row['id'],rule,variant,branch,t,64,count(s),1,bond,largest,hist,
                cores,nswap,add,lost,ngate,int(snap),format(s,'064b')[::-1] if snap else '',
                ' '.join('%d-%d' % q for q in pairs) if snap else '']
        actual = next(reader)
        assert actual == list(map(str,data)), (actual,data)
        if t < 512:
            prev = state
            state,nswap,ngate = step(state,rule,variant)
    kind,witness = classify(tail)
    return saved,dict(input_id=row['id'],rule=rule,variant=variant,branch=branch,k=row['k'],
                      repeat=repeat,late_repeat=len(set(tail)) < 129,late_changes=changes,
                      late_spins=spins,late_core=inner,classification=kind,witness=witness,
                      peak=peak,formed=formed,broken=broken,swaps=total,catalysis=gates,
                      late_catalysis=late_cat,final_bonds=bond,final_largest=largest)


def read(state,rule,variant,on):
    s,b = state
    reset = tuple(b[d] & OUT & look(OUT,d) for d in DIR)
    z = ((s & OUT) + on,reset)
    cost = (count(s & ~OUT),stats(b)[0]-stats(reset)[0])
    result = []
    for _ in range(16):
        z = step(z,rule,variant)[0]
        assert count(z[0]) == count(s & OUT)+on
        result.extend(str((m >> i)&1) for i in WINDOW for m in (z[0],*z[1]))
    return ''.join(result), cost


def protected():
    root = HERE.parents[1]
    paths = [root/'PAPER.md', root/'PAPER-v0.2-draft.md']
    for name in ('h1','atom/round1','atom/round1_agy_blind'):
        paths.extend(f for f in (root/name).rglob('*') if f.is_file())
    after = {str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    assert after == json.loads((HERE/'protected-before.json').read_text())
    return len(after), hashlib.sha256(json.dumps(after,sort_keys=True).encode()).hexdigest()


def run():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    source = json.loads((HERE/'inputs.json').read_text())
    summary = json.loads((HERE/'summary.json').read_text())
    sha = hashlib.sha256((HERE/'DESIGN.md').read_bytes()).hexdigest()
    assert sha == summary['design_sha256'] == (HERE/'design.sha256').read_text().split()[0]
    assert len(source) == len({r['id'] for r in source}) == 33
    assert [(r['k'],r['seed']) for r in source] == [(1,-1)]+[(k,s) for k in (16,32) for s in range(16)]
    for row in source:
        a = row['a']
        assert len(a) == 64 and not row['bonds'] and a.count('1') == row['k']
        ii,jj = next((i,j) for i,j,d in EDGES if a[i] != a[j])
        assert row['swap'] == [ii,jj]
        assert row['b'] == ''.join(a[jj] if i==ii else a[ii] if i==jj else a[i] for i in range(64))
    runs = iter(summary['runs'])
    n = 0
    with (HERE/'trajectory.csv').open() as f, (HERE/'cases.csv').open() as g, (HERE/'readings.csv').open() as h:
        tr, cases, obs = csv.reader(f), csv.reader(g), csv.reader(h)
        next(tr)
        assert next(cases) == next(obs)[:6]
        for rule in ('C1','C2'):
            for variant in ('main','no_bond','freeze_core'):
                for row in source:
                    saved = []
                    for branch in 'ab':
                        states, expected = natural(row,rule,variant,branch,tr)
                        assert next(runs) == expected, expected
                        saved.append(states)
                    sham = (int(row['a'][::-1],2),(0,0,0))
                    for t in range(1,257):
                        sham = step(sham,rule,variant)[0]
                        if t not in saved[0]:
                            continue
                        case = ['c%04d'%n,row['id'],rule,variant,str(t),'16']
                        assert next(cases) == case
                        values = [read(q[t],rule,variant,on) for q in saved for on in (0,1)]
                        traces = [v[0] for v in values]
                        assert [read(sham,rule,variant,on)[0] for on in (0,1)] == traces[:2]
                        a,b,c,d = traces
                        interaction = [(i!=j)!=(k!=l) for i,j,k,l in zip(a,b,c,d)]
                        metrics = [sum(i!=j for i,j in zip(a,c)),sum(i!=j for i,j in zip(b,d)),
                                   sum(interaction),sum(interaction[::4]),0,0,0,0,
                                   *values[0][1],*values[2][1],0,1]
                        assert next(obs) == case+traces+list(map(str,metrics)),case
                        n += 1
        assert all(next(it,None) is None for it in (tr,cases,obs,runs))
    old, digest = protected()
    result = dict(status='passed',independent_reviewer=False,design_sha256=sha,
                  inputs=len(source),cases=n,sham_cases=n,readout_bits=n*4*256,
                  natural_runs=len(summary['runs']),trajectory_rows=len(summary['runs'])*513,
                  protected_files=old,protected_unchanged=True,protected_sha256=digest)
    (HERE/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__ == '__main__':
    run()
