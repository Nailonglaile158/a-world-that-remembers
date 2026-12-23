"""R26 deterministic local-register simulation and independent ZIP replay (3.9+)."""
import csv
import hashlib
import io
import json
import random
import re
import shutil
import sys
import time
import zipfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZIP = ROOT / 'AGY-blind.zip'
DEST = Path('/Users/wang/Documents/agy_blind_sandbox/round26')
FIELDS = 'id model protocol suite group'.split()
MEMBERS = ['DESIGN.md', 'cases.csv', 'inputs.json']
EDGE, BARE, FULL, ZERO, PERM = 'edge_flag bare_phase phase5_full phase5_zero_prev phase5_perm'.split()
CODES = (0, 28, 19)
DEC = {c ^ e: s for s, c in enumerate(CODES) for e in (0, 1, 2, 4, 8, 16)}
POP = [bin(i).count('1') for i in range(32)]
COST = {p: {m: dict(r=3, curr=w, prev=0 if p == ZERO else w, progress=z,
                    total=w+(0 if p == ZERO else w)+z)
            for m, w in [('v9', 4), ('v9c', 6)]}
        for p, z in [(EDGE, 68), (BARE, 4), (FULL, 10), (ZERO, 10), (PERM, 10)]}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(data, pretty=False):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2 if pretty else None,
                       separators=None if pretty else (',', ':'))+'\n').encode()


def h(x, y):
    return x, y, 'h'


def n(x, y):
    return x, y, 'n'


def rect(x, y, a, b, c, d, direction):
    return {(x+i, y+j, direction) for i in range(a, b+1) for j in range(c, d+1)}


@lru_cache(None)
def graph(e):
    x, y, dr = e
    same = rect(x, y, -2, 2, -1, 1, dr)
    if dr == 'h':
        direct = same | rect(x, y, -2, 3, -1, 0, 'n')
        both = direct | rect(x, y, -1, 2, -2, 1, 'n')
    else:
        direct = same | rect(x, y, -2, 1, -1, 2, 'h')
        both = direct | rect(x, y, -3, 2, 0, 1, 'h')
    adj = sorted(both-{e})
    require(len(adj) == 34, 'degree')
    return tuple(adj), tuple(sorted(direct)), tuple((min(e, j), max(e, j)) for j in adj)


# Raw wiring, translated once per orientation into local data-port indices.
def face(x, y):
    return h(x, y), n(x+1, y), h(x, y+1), n(x, y)


@lru_cache(None)
def circuit(direction):
    ports = graph((0, 0, direction))[1]
    rings, votes, gates = [], [], []
    for x, y in ((0, 0), (1, 0) if direction == 'h' else (0, 1)):
        gate = []
        for e in [h(x-2, y), h(x-1, y), h(x, y), h(x+1, y),
                  n(x, y-1), n(x, y), n(x-1, y-1), n(x-1, y)]:
            i, j, dr = e
            ids = []
            for a, b in [(i, j), (i, j-1) if dr == 'h' else (i-1, j)]:
                ring = tuple(ports.index(f) for f in face(a, b))
                if ring not in rings:
                    rings.append(ring)
                ids.append(rings.index(ring))
            rule = (ports.index(e), *ids)
            if rule not in votes:
                votes.append(rule)
            gate.append(votes.index(rule))
        gates.append(gate)
    require({j for ring in rings for j in ring} == set(range(len(ports))), 'data footprint')
    return rings, votes, gates


# packed samples: bit 0 = a, bit 1 = d. Word storage is little-endian a,b,c.
CUR = [((w & 1) | ((w ^ (w >> 1)) & 2)) for w in range(8)]
OLD = [((w >> 1) & 1) | (((w << 1) ^ (w >> 1)) & 2) for w in range(8)]


def gate_value(direction, samples, three):
    rings, votes, gates = circuit(direction)
    p = [samples[a] ^ samples[b] ^ samples[c] ^ samples[d] for a, b, c, d in rings]
    if three:
        q = [int(POP[samples[i]] + POP[samples[i] ^ p[f]] + POP[samples[i] ^ p[k]] >= 4)
             for i, f, k in votes]
    else:
        q = [(samples[i] ^ (p[f] & p[k])) & 1 for i, f, k in votes]
    g = 0
    for order in gates:
        ll, l, r, rr, d, u, dm, um = [q[idx] for idx in order]
        g ^= ll*l*(1-d) ^ r*rr ^ d*u*(1-l)*(1-r) ^ dm*um*(1-ll)*(1-l)
    return g


def evolve(word, g, three):
    return ((word >> 1) & 1) ^ g | ((word & 1) << 1) | (((word & 4) ^ (g << 2)) if three else 0)


def layers(model):
    return 'abc' if model == 'v9c' else 'ab'


def word(w, model):
    return ''.join(str((w >> j) & 1) for j in range(len(layers(model))))


def initial_words(obj):
    data = {tuple(e): 0 for e in obj['domain']}
    for j, s in enumerate(layers(obj['model'])):
        for e in obj['initial'][s]:
            data[tuple(e)] |= 1 << j
    return data


class Machine:
    """Only registers and relative wiring. No real progress array or scheduler."""
    def __init__(self, obj):
        self.model = obj['model']
        self.p = obj['protocol']
        self.curr = initial_words(obj)
        self.prev = None if self.p == ZERO else self.curr.copy()
        self.phase = {} if self.p == EDGE else dict.fromkeys(self.curr, 0)
        self.flag = {}
        if self.p == EDGE:
            self.flag = {(i, j): 0 for i in sorted(self.curr) for j in graph(i)[0]
                         if i < j and j in self.curr}

    def dec(self, w):
        if self.p == BARE:
            return w if w < 3 else None
        return DEC.get(w)

    def decide(self, i):
        adj, ports, pairs = graph(i)
        old, waits = set(), {}
        if self.p == EDGE:
            for j, pair in zip(adj, pairs):
                code = self.flag[pair]
                if code == 3:
                    waits[j] = 'invalid'
                elif code == (1 if i == pair[0] else 2):
                    waits[j] = 'behind'
                elif code:
                    old.add(j)
        else:
            me = self.dec(self.phase[i])
            for j in adj:
                other = self.dec(self.phase[j])
                if me is None or other is None:
                    waits[j] = 'invalid'
                elif (other-me) % 3 == 2:
                    waits[j] = 'behind'
                elif other != me:
                    old.add(j)
        return old, waits

    def apply(self, action):
        op, i = action[0], tuple(action[1:4])
        if op == 'flip_flag':
            self.flag[tuple(sorted((i, tuple(action[4:7]))))] ^= 2 >> action[-1]
        elif op == 'flip_phase':
            self.phase[i] ^= (2 if self.p == BARE else 16) >> action[-1]
        elif op in ('flip_curr', 'flip_prev'):
            bank = self.curr if op == 'flip_curr' else self.prev
            bank[i] ^= 1 << 'abc'.index(action[-1])
        else:
            old, waits = self.decide(i)
            if waits:
                return 'blocked', waits, None
            adj, ports, pairs = graph(i)
            if self.p == ZERO:
                samples = [(OLD if j in old else CUR)[self.curr[j]] for j in ports]
            else:
                samples = [CUR[(self.prev if j in old else self.curr)[j]] for j in ports]
            three = self.model == 'v9c'
            g = gate_value(i[2], samples, three)
            value = evolve(self.curr[i], g, three)
            if self.prev is not None:
                self.prev[i] = self.curr[i]
            self.curr[i] = value
            if self.p == EDGE:
                for j, pair in zip(adj, pairs):
                    self.flag[pair] = 0 if j in old else (1 if i == pair[0] else 2)
            else:
                raw = self.phase[i]
                s = self.dec(raw)
                if self.p == BARE:
                    self.phase[i] = (s+1) % 3
                else:
                    self.phase[i] = CODES[(s+1) % 3] ^ ((raw ^ CODES[s]) if self.p == PERM else 0)
            return 'ok', old, g
        return 'flip', {}, None


# External preparation. Neither the case names nor this graph of actions reach Machine.
X, Y, Z, I, F = h(-1, 0), h(0, 0), h(1, 0), n(0, 0), h(-2, 1)
K = {X, Z, n(0, -1), I, n(1, -1), n(1, 0)}


def star(x, y):
    return {h(x-1, y), h(x, y), n(x, y-1), n(x, y)}


BASE = {'box': (K, set()), 'east': (star(0, 0), star(-1, 0)),
        'read': (K ^ star(-3, 1), star(-4, 1)),
        'write': (star(-2, 1) ^ star(2, -1), star(-3, 1) ^ star(3, -1))}
CORE = sorted(K | {Y, F, h(-1, 1), n(-1, 0), h(0, 1), n(1, 1)})


def commit(i):
    return ['commit', *i]


@lru_cache(None)
def plan(depth, seed):
    # Random linear extension: each requested event has the preceding
    # event at this point and at every Gamma neighbor as prerequisites.
    rng = random.Random(seed)
    levels = [set(CORE)]
    for _ in range(depth-1):
        levels.append(levels[-1].union(*(graph(i)[0] for i in levels[-1])))
    levels.reverse()
    ready = [(0, i) for i in sorted(levels[0])]
    need = Counter()
    ordered = []
    while ready:
        r = rng.randrange(len(ready))
        ready[r], ready[-1] = ready[-1], ready[r]
        level, i = ready.pop()
        ordered.append((level, i))
        if level+1 < depth:
            for j in (i, *graph(i)[0]):
                if j in levels[level+1]:
                    key = (level+1, j)
                    need[key] += 1
                    if need[key] == 35:
                        ready.append(key)
    require(len(ordered) == sum(map(len, levels)), 'dependency graph')
    return tuple(ordered)


def path(bg, model, seed):
    return plan(4 if bg == 'box' else 6, seed + (model == 'v9c') + 10*list(BASE).index(bg))


def actions(order):
    return [commit(i) for _, i in order]


def short(seed, flip):
    neighbors = list(graph(X)[0])
    random.Random(seed).shuffle(neighbors)
    return [commit(X), flip] + [commit(i) for i in neighbors] + [commit(X)]


def targets(order, base, count=1):
    # Candidate sites whose current slot at the indicated stage is used
    # by at least two real data readers before its next write.
    pos = {u: t for t, u in enumerate(order)}
    for e in base:
        for level in range(3):
            if (level, e) not in pos:
                continue
            first = pos.get((level-1, e), -1)+1
            stop = pos[level, e]
            slots = sorted(pos[level, j] for j in graph(e)[0] if (level, j) in pos and
                           e in graph(j)[1] and first <= pos[level, j] < stop)
            if len(slots) >= count:
                yield e, level, first, stop, slots


def inject_curr(order, bg, layer, seed):
    rng = random.Random(seed)
    wanted = X if bg == 'box' else F
    phase = 0 if bg == 'box' else 2
    choices = [x for x in targets(order, [wanted], 2) if x[1] == phase]
    require(choices, ('need split readers', bg, seed))
    e, _, _, _, slots = choices[0]
    seq = actions(order)
    seq.insert(rng.randint(slots[0]+1, slots[-1]), ['flip_curr', *e, layer])
    return seq


def inject_phases(order, seed):
    # Isolated upsets in a single run, never a second upset before repair.
    rng = random.Random(seed)
    seq = actions(order)
    allowed = sorted({i for _, i in order})
    pool = list(targets(order, allowed, 1))
    insert, last = [], -1
    for level in range(3):
        for bit in rng.sample(range(5), 5):
            candidates = [r for r in pool if r[1] == level and r[3] > last+1
                          and r[4][-1] > last]
            candidates.sort(key=lambda z: z[3])
            require(candidates, ('phase window', level, bit))
            e, _, lo, stop, slots = rng.choice(candidates[:max(1, len(candidates)//9)])
            at = rng.randint(max(last+1, lo), slots[-1])
            insert.append((at, ['flip_phase', *e, bit]))
            last = stop
    for at, ev in reversed(insert):
        seq.insert(at, ev)
    return seq


def build():
    rows, items, info = [], [], {}
    groups = {}
    pairs = {}

    def add(model, p, suite, bg, kind, seq, depth=0, mate=None):
        rid = 'R%03d' % (len(rows)+1)
        group = groups.setdefault((suite, kind, bg), 'G%02d' % (len(groups)+1))
        rows.append([rid, model, p, suite, group])
        a, b = BASE[bg]
        initial = dict(a=sorted(a), b=sorted(b))
        if model == 'v9c':
            initial['c'] = sorted(a ^ b)
        sites = {tuple(ev[1:4]) for ev in seq}
        domain = (a | b | sites).union(*(graph(i)[0] for i in sites))
        checks = {0, len(seq)//2, len(seq)-1}
        for step, ev in enumerate(seq):
            if ev[0] != 'commit':
                checks.add(step)
                if ev[0] == 'flip_phase' and kind == 'phase':
                    checks.add(seq.index(['commit', *ev[1:4]], step+1))
        obj = dict(id=rid, model=model, protocol=p, domain=sorted(domain),
                   initial=initial, actions=seq, checkpoints=sorted(checks))
        items.append(obj)
        info[rid] = dict(bg=bg, kind=kind, depth=depth, compare_full=mate)
        return rid

    models = ['v9', 'v9c']
    for m in models:
        for bit in (1, 0):
            seq = [commit(X), ['flip_flag', *X, *Y, bit]]
            seq += [commit(Y)] if bit else [commit(X), commit(Y)]*5
            add(m, EDGE, 'T1', 'box', 'cross' if bit else 'illegal', seq)

    def cycle(p):
        seq = [commit(X), ['flip_phase', *Y, 0]]
        if p == FULL:
            seq.append(['flip_phase', *Y, 3])
        surround = sorted({X, Y, Z}.union(*(graph(i)[0] for i in (X, Y, Z))))
        rng = random.Random(2618)
        for _ in range(5):
            rng.shuffle(surround)
            seq.extend(map(commit, surround))
        return seq

    add('v9c', BARE, 'T2', 'box', 'cycle', cycle(BARE))
    for m in models:
        near = list(graph(I)[0])
        random.Random(2610 + (m == 'v9')).shuffle(near)
        add(m, BARE, 'T2', 'east', 'word',
            [['flip_phase', *I, 1]] + list(map(commit, near+[I])))

    def full(m, bg, kind, seq, depth=0):
        rid = add(m, FULL, 'T3', bg, kind, seq, depth)
        pairs[m, bg, kind] = rid, seq, depth

    for m in models:
        for bg in ('box', 'read', 'write'):
            full(m, bg, 'clean', actions(path(bg, m, 2601)), 4 if bg == 'box' else 6)
    for bit in range(5):
        full(models[bit % 2], 'box', 'phase', short(2700+bit, ['flip_phase', *X, bit]))
    for m in models:
        full(m, 'read', 'phase', inject_phases(path('read', m, 2601), 2800+(m == 'v9c')), 6)
        full(m, 'box', 'prev', short(2810+(m == 'v9c'), ['flip_prev', *X, 'a']))
        for bg in ('box', 'read'):
            for j, s in enumerate(layers(m)):
                full(m, bg, 'curr_'+s, inject_curr(path(bg, m, 2601), bg, s, 2820+j),
                     4 if bg == 'box' else 6)
    full('v9c', 'box', 'cycle', cycle(FULL))
    for (m, bg, kind), (rid, seq, depth) in pairs.items():
        if bg in ('read', 'box') and kind in ('clean', 'phase', 'curr_a'):
            add(m, ZERO, 'T4', bg, kind, seq, depth, rid)
    seq = actions(path('box', 'v9c', 2601))
    seq.insert(seq.index(commit(X))+1, ['flip_phase', *X, 2])
    add('v9c', PERM, 'T4', 'box', 'perm', seq, 4)
    return rows, items, info


def pack(rows, items):
    source = (ROOT/'SPEC.md').read_bytes().split('## 本地核验协议'.encode())[0]
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerows([FIELDS]+rows)
    manifest = stream.getvalue().encode()
    (ROOT/'cases.csv').write_bytes(manifest)
    with zipfile.ZipFile(ZIP, 'w') as z:
        for key, data in zip(MEMBERS, [source, manifest, dump(items)]):
            zi = zipfile.ZipInfo(key, (1980, 1, 1, 0, 0, 0))
            zi.create_system = 3
            zi.external_attr = 0o100644 << 16
            z.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(ZIP) as z:
        require(z.namelist() == MEMBERS and not z.testzip() and not z.comment and
                all(not o.comment and not o.extra for o in z.infolist()), 'zip metadata')
        require(z.read(MEMBERS[0]) == source and z.read(MEMBERS[1]) == manifest, 'zip prefix')
        require(not re.search(r'预期|断言|实测|本地核验|[0-9a-f]{64}|/Users/|REVIEW|expected|答案',
                              ''.join(z.read(key).decode() for key in MEMBERS)), 'spoiler')
        inputs = json.loads(z.read(MEMBERS[2]))
        require(len(inputs) == len(rows), 'row count')
        for row, obj in zip(rows, inputs):
            require(set(obj) == set('id model protocol initial actions domain checkpoints'.split())
                    and set(obj['initial']) == set(layers(row[1])) and
                    [obj[f] for f in FIELDS[:3]] == row[:3] and row[1] in COST[row[2]]
                    and re.fullmatch('R[0-9]{3}', row[0]) and re.fullmatch('T[1-4]', row[3])
                    and re.fullmatch('G[0-9]{2}', row[4]), row)
            points = set(map(tuple, obj['domain']))
            require(len(points) == len(obj['domain']) and all(type(x) is int and type(y) is int
                    and d in ('h','n') for x,y,d in points), 'domain')
            for part in obj['initial'].values():
                require(set(map(tuple, part)) <= points, 'initial')
            for ev in obj['actions']:
                name, i = ev[0], tuple(ev[1:4])
                require(len(ev) == dict(commit=4, flip_curr=5, flip_phase=5, flip_prev=5,
                        flip_flag=8)[name] and i in points, ev)
                if name == 'commit':
                    require(points.issuperset(graph(i)[0]), 'boundary')
                elif name == 'flip_flag':
                    require(row[2] == EDGE and tuple(ev[4:7]) in graph(i)[0] and
                            tuple(ev[4:7]) in points and ev[-1] in (0, 1), ev)
                elif name == 'flip_phase':
                    require(row[2] != EDGE and ev[-1] in range(2 if row[2] == BARE else 5), ev)
                else:
                    require(ev[-1] in list(layers(row[1])) and
                            not (name == 'flip_prev' and row[2] == ZERO), ev)
            steps = obj['checkpoints']
            require(steps == sorted(set(steps)) and 0 <= steps[0] <= steps[-1] <
                    len(obj['actions']), 'steps')
    return dict(members=MEMBERS, crc_ok=True, exact_schema=True, neutral_ids=True,
                no_extra_metadata=True, design_exact_prefix=True, spoiler_scan='pass',
                all_attempts_have_34_internal_neighbors=True, sha256=sha(ZIP.read_bytes()))


# External observer. Infinite vacuum via finite support and reverse data cones.
@lru_cache(None)
def reference(bg, model, k):
    if not k:
        a, b = BASE[bg]
        return {i: int(i in a) + 2*(i in b) + 4*(model == 'v9c' and i in (a ^ b))
                for i in a | b}
    src = reference(bg, model, k-1)
    result = {}
    for i in set(src).union(*(graph(j)[0] for j in src)):
        g = gate_value(i[2], [CUR[src.get(j, 0)] for j in graph(i)[1]], model == 'v9c')
        val = evolve(src.get(i, 0), g, model == 'v9c')
        if val:
            result[i] = val
    return result


def digest(machine, k):
    fmt = '02b' if machine.p == BARE else '05b'
    words = [word(w, machine.model) for w in range(8)]
    rows = []
    for i in sorted(k):
        x, y, dr = i
        prev = '-' if machine.prev is None else words[machine.prev[i]]
        ph = '-' if machine.p == EDGE else format(machine.phase[i], fmt)
        rows.append(f'N,{x},{y},{dr},{words[machine.curr[i]]},{prev},{ph},{k[i]}\n')
    for (i, j), raw in sorted(machine.flag.items()):
        rows.append('F,{},{},{},{},{},{},{:02b}\n'.format(*i, *j, raw))
    return sha(''.join(rows).encode())


def observe(obj, meta, traces, frames):
    rid, m, p = obj['id'], obj['model'], obj['protocol']
    bg, kind = meta['bg'], meta['kind']
    regular = p in (FULL, ZERO, PERM) and kind != 'cycle'
    machine = Machine(obj)
    k = dict.fromkeys(machine.curr, 0)
    def ref(i, level):
        return reference(bg, m, max(level, 0)).get(i, 0)

    def local(i):
        now = POP[machine.curr[i] ^ ref(i, k[i])]
        prev = 0 if p == ZERO else POP[machine.prev[i] ^ ref(i, k[i]-1)]
        if p == EDGE:
            phase = 0
            for a,b in graph(i)[2]:
                delta = k[a]-k[b]
                require(abs(delta) <= 1, 'flag reference')
                phase += POP[machine.flag[a,b] ^ (1 if delta == 1 else 2 if delta == -1 else 0)]
        else:
            phase = POP[machine.phase[i] ^ (k[i] % 3 if p == BARE else CODES[k[i] % 3])]
        return now, prev, phase

    require(all(w == ref(i, 0) for i,w in machine.curr.items()), 'initial reference')
    counts, waits = Counter(), Counter()
    dist, peak, changes, snapshots = [0]*3, [0]*4, [], []
    trace, evidence, phase_events, read_log = [], {}, [], []
    cycle = {X: Z, Z: Y, Y: X} if kind == 'cycle' else {X:Y, Y:X} if kind == 'illegal' else {}
    cert = 2 if kind == 'cycle' and p == FULL else 1
    fault = None
    damaged = 0
    lag_mask = 0
    unsound = 0
    slot_errors = 0
    prev_hits = set()
    scar_reads = [set(), set()]
    flips = [(s, ev) for s, ev in enumerate(obj['actions']) if ev[0] != 'commit']
    if kind.startswith('curr'):
        flip_step, flip_event = flips[0]
        scar = tuple(flip_event[1:4])
        split_k = 0 if bg == 'box' else 2
    last_level = -1
    regressions = 0
    progress_reads = Counter()
    for step, ev in enumerate(obj['actions']):
        i = tuple(ev[1:4])
        before = local(i)
        status, detail, g = machine.apply(ev)
        counts[status] += 1
        if status == 'ok':
            regressions += k[i] < last_level
            last_level = k[i]
            if regular:
                require(all(k[j]-k[i] == int(j in detail) for j in graph(i)[0]),
                        (rid,step,'progress selection'))
                if fault and kind in ('phase','perm') and fault in graph(i)[0]:
                    phase_events[-1]['neighbor_reads'] += 1
            # Later mutation is confined to the committing site and its incident flags.
            for j in graph(i)[1]:
                if i == j:
                    continue
                old = j in detail
                actual = max(0, k[j]-old)
                progress_reads['previous' if old else 'current'] += 1
                slot_errors += k[j]-old != k[i]
                unsound += actual != k[i]
                if kind == 'prev' and j == X and old:
                    prev_hits.add(i)
                if kind.startswith('curr') and j == scar and k[j] == k[i] == split_k:
                    scar_reads[int(step > flip_step)].add(i)
                if (kind == 'cross' and i == Y and j == X) or (kind == 'word' and i == I):
                    read_log.append(dict(source=j, selected='prev' if old else 'curr',
                                         wanted=k[i], actual=actual,
                                         value=word((machine.prev if old else machine.curr)[j], m)))
            if regular:
                require(g == ((ref(i, k[i]+1) & 1) ^ ((ref(i, k[i]) >> 1) & 1)), (rid,step,'g'))
            k[i] += 1
            if regular and fault == i:
                if kind in ('prev', 'phase'):
                    fault = None
                    if kind == 'phase':
                        phase_events[-1]['repair'] = step
                elif kind == 'perm':
                    phase_events[-1].setdefault('kept', []).append(step)
                    require(machine.phase[i] ^ CODES[k[i] % 3] == damaged, 'perm mask')
                else:
                    lag_mask = damaged
                    damaged = (damaged & 4) | ((damaged & 1)<<1) | ((damaged & 2)>>1)
        elif status == 'blocked':
            if i in cycle:
                require(step > cert and detail.get(cycle[i]) ==
                        ('invalid' if kind == 'illegal' else 'behind'), (rid, step, detail))
                waits[str(i)] += 1
        elif regular:
            require(fault is None, 'overlapping upsets')
            fault = i
            if ev[0] == 'flip_phase':
                raw = machine.phase[i]
                damaged = 16 >> ev[-1]
                require(machine.dec(raw) == k[i] % 3, 'decode')
                phase_events.append(dict(point=i, step=step, bit=ev[-1], phase=k[i] % 3, neighbor_reads=0,
                                         raw=format(raw, '05b')))
            else:
                damaged = 1 << 'abc'.index(ev[-1])
                if ev[0] == 'flip_curr':
                    require(k[i] == split_k, 'split level')
        if cycle and step == cert:
            evidence['closed_wait'] = [dict(site=a, needs=b, reason=machine.decide(a)[1][b])
                                        for a,b in cycle.items()]
            if kind == 'cycle':
                require([machine.dec(machine.phase[j]) for j in (X,Y,Z)] == [1,2,0], rid)
                evidence['phase_xyz'] = [format(machine.phase[j], '02b' if p == BARE else '05b')
                                         for j in (X,Y,Z)]
            else:
                require(machine.flag[X,Y] == 3, rid)
        if kind == 'cross':
            evidence.setdefault('flag', []).append(format(machine.flag[X,Y], '02b'))
        after = local(i)
        dist = [d+b-a for d,a,b in zip(dist,before,after)]
        values = dist+[sum(dist)]
        peak = list(map(max, peak, values))
        if not changes or changes[-1][1:] != values:
            changes.append([step]+values)
        if regular:
            expected = [0,0,0]
            if fault is not None:
                if kind.startswith('curr'):
                    expected = [1, int(bool(lag_mask) and p != ZERO), 0]
                    require(machine.curr[fault] ^ ref(fault, k[fault]) == damaged, (rid,'curr scar'))
                    if p != ZERO:
                        require(machine.prev[fault] ^ ref(fault, k[fault]-1) == lag_mask, 'prev scar')
                else:
                    expected[1 if kind == 'prev' else 2] = 1
            require(dist == expected and status != 'blocked' and not slot_errors, (rid,step,dist,expected))
        trace.append((status, machine.curr[i], machine.phase.get(i), k[i]))
        if step in obj['checkpoints']:
            # Independent full-domain sum also catches incremental accounting bugs.
            a = sum(POP[w ^ ref(j,k[j])] for j,w in machine.curr.items())
            b = 0 if p == ZERO else sum(POP[w ^ ref(j,k[j]-1)] for j,w in machine.prev.items())
            if p == EDGE:
                c = sum(POP[w ^ (1 if k[u]>k[v] else 2 if k[v]>k[u] else 0)]
                        for (u,v),w in machine.flag.items())
            else:
                cmap = (0,1,2) if p == BARE else CODES
                c = sum(POP[w ^ cmap[k[j]%3]] for j,w in machine.phase.items())
            require([a,b,c] == dist, (rid,step,'full register recount'))
            snapshots.append([step]+values)
            frames.append(f'{digest(machine,k)}  {rid}/{step}\n')
    require(sum(k.values()) == counts['ok'], rid)
    if cycle:
        require(all(waits[str(j)] == 5 and k[j] == int(j == X) for j in cycle), rid)
        evidence.update(blocks_by_point=dict(waits), final_k_xyz=[k.get(j) for j in (X,Y,Z)])
    if kind in ('cross', 'word'):
        dest = Y if kind == 'cross' else I
        actual, clean = word(machine.curr[dest],m), word(ref(dest,1),m)
        evidence.update(read_log=read_log, output=actual, clean=clean)
        require(not counts['blocked'] and k[dest] == 1 and len(read_log) == unsound and
                all(t['actual'] == 1 and t['wanted'] == 0 for t in read_log), rid)
        if kind == 'cross':
            require(unsound == 1 and evidence['flag'] == ['01','00','10'] and
                    actual == clean == '0'*len(layers(m)), rid)
        else:
            require(unsound == 30 and counts['ok'] == 35 and peak[0] == dist[0] == (2 if m == 'v9c' else 1) and
                    (actual,clean) == (('11','01') if m == 'v9' else ('110','011')), rid)
    if kind == 'prev':
        require(len(prev_hits) == 30 and not fault and k[X] == 2, rid)
        evidence['distinct_prev_readers'] = sorted(prev_hits)
    if kind.startswith('curr'):
        require(all(scar_reads) and lag_mask, rid)
        evidence.update(layer=kind[-1], site=scar, level=split_k, flip_step=flip_step,
                        same_level_readers_before_after=list(map(len,scar_reads)))
    if kind == 'phase':
        require(all(r['neighbor_reads'] >= (34 if bg=='box' else 1) for r in phase_events), rid)
        require(not fault and len({(r['phase'], r['bit']) for r in phase_events}) ==
                (15 if bg == 'read' else 1), rid)
    if kind == 'perm':
        require(len(phase_events[0]['kept']) >= 3, rid)
    if meta['depth']:
        require(regressions and all(k[j] == meta['depth'] for j in CORE), rid)
        evidence['final_core_k'] = [k[j] for j in CORE]
    if meta['compare_full']:
        require(trace == traces[meta['compare_full']], (rid,'full/zero mismatch'))
    if p == FULL:
        traces[rid] = trace
    return dict(id=rid, model=m, protocol=p, **meta, success=counts['ok'], blocked=counts['blocked'],
                flips=counts['flip'], actions=len(trace), checkpoints=len(snapshots),
                wrong_data_versions=unsound, wrong_data_slots=slot_errors,
                data_reads=dict(progress_reads), order_descents=regressions,
                peak=peak, final=values, distance_changes=changes, checkpoint_distances=snapshots,
                phase_events=phase_events, evidence=evidence), [e[0] for e in trace]



# Independent implementation. No primary wiring, evolution, decoder, counters,
# manifest generator, digest encoder or reference trajectory is used here.
@lru_cache(None)
def routes(orientation):
    ports = []
    tests = []
    def addr(edge):
        if edge not in ports:
            ports.append(edge)
        return ports.index(edge)

    def vote(x,y,d):
        edge = (x,y,d)
        trial = [addr(edge)]
        for u,v in [(x,y), (x-(d=='n'), y-(d=='h'))]:
            ring = [(u,v,'n'), (u,v+1,'h'), (u+1,v,'n'), (u,v,'h')]
            trial.extend(addr(f) for f in ring if f != edge)
        if trial not in tests:
            tests.append(trial)
        return tests.index(trial)

    ends = []
    for x,y in [(0,0), (int(orientation=='h'),int(orientation=='n'))]:
        ends.append([vote(x+j,y,'h') for j in range(-2,2)] +
                    [vote(x+j,y+k,'n') for j in (0,-1) for k in (-1,0)])
    return ports, tests, ends


@lru_cache(None)
def connections(site):
    x,y,o = site
    inputs = [(x+a,y+b,d) for a,b,d in routes(o)[0]]
    links = set(inputs)
    for d in 'hn':
        for a,b,r in routes(d)[0]:
            if r == o:
                links.add((x-a,y-b,d))
    links.remove(site)
    require(len(links) == 34, 'replay degree')
    return inputs, sorted(links)


def bypass(orientation, samples, width):
    _, tests, ends = routes(orientation)
    q = []
    for i,j,k,l,r,s,t in tests:
        direct = samples[i]
        top = samples[j] ^ samples[k] ^ samples[l]
        bottom = samples[r] ^ samples[s] ^ samples[t]
        score = (direct & 1)+(top & 1)+(bottom & 1)
        if width == 3:
            score += (direct >> 1)+(top >> 1)+(bottom >> 1)
        q.append(score > (1 if width == 2 else 3))
    def psi(keys):
        a,b,c,d,e,f,g,h0 = (q[j] for j in keys)
        return sum([a and b and not e, c and d, e and f and not b and not c,
                    g and h0 and not a and not b]) % 2
    return psi(ends[0]) ^ psi(ends[1])


def rerun(obj):
    # Strings store all bits in their on-wire order. Use an independent
    # table for legal Hamming balls, with '-' denoting absent registers.
    protocol = obj['protocol']
    shared = protocol == 'edge_flag'
    bare = protocol == 'bare_phase'
    virtual = protocol == 'phase5_zero_prev'
    abc = 'ab' if obj['model'] == 'v9' else 'abc'
    width = len(abc)
    points = sorted(map(tuple, obj['domain']))
    initial = {s:set(map(tuple,obj['initial'][s])) for s in abc}
    current = {v: ''.join('1' if v in initial[s] else '0' for s in abc) for v in points}
    past = dict.fromkeys(points,'-') if virtual else current.copy()
    codebook = ('00','01','10') if bare else ('00000','11100','10011')
    codes = {s: j for j,s in enumerate(codebook)}
    def invert(s, pos):
        return s[:pos]+('0' if s[pos]=='1' else '1')+s[pos+1:]
    if not bare:
        for number,standard in enumerate(codebook):
            for bit in range(5):
                codes[invert(standard, bit)] = number
    phase_reg = dict.fromkeys(points, '-' if shared else codebook[0])
    flags = {}
    if shared:
        for v in points:
            for w in connections(v)[1]:
                if w > v and w in current:
                    flags[v,w] = '00'
    straight, rewind = {}, {}
    for u in range(2**width):
        s = format(u, '0%db' % width)
        straight[s] = int(s[0]) + 2*(width == 3 and s[1] != s[2])
        rewind[s] = int(s[1]) + 2*(width == 3 and s[0] != s[2])

    def transact(v):
        data, near = connections(v)
        older = set()
        if shared:
            for w in near:
                val = flags[min(v,w),max(v,w)]
                if val == '00':
                    continue
                if val != ('10' if v<w else '01'):
                    return 'blocked'
                older.add(w)
        else:
            phase = codes.get(phase_reg[v])
            if phase is None:
                return 'blocked'
            following = (phase+1) % 3
            for w in near:
                st = codes.get(phase_reg[w])
                if st == following:
                    older.add(w)
                elif st != phase:
                    return 'blocked'
        raw = []
        for w in data:
            if w not in older:
                raw.append(straight[current[w]])
            elif virtual:
                raw.append(rewind[current[w]])
            else:
                raw.append(straight[past[w]])
        change = bypass(v[-1], raw, width)
        buf = current[v]
        result = str(change ^ int(buf[1])) + buf[0]
        if width == 3:
            result += str(int(buf[2]) ^ change)
        if not virtual:
            past[v] = buf
        current[v] = result
        if shared:
            for w in near:
                flags[min(v,w),max(v,w)] = '00' if w in older else ('01' if v<w else '10')
        else:
            target = codebook[following]
            if protocol == 'phase5_perm':
                for j,(a,b) in enumerate(zip(phase_reg[v],codebook[phase])):
                    if a != b:
                        target = invert(target, j)
            phase_reg[v] = target
        return 'ok'

    history, outcomes = [], []
    count = dict.fromkeys(points,0)
    def snapshot():
        out = hashlib.sha256()
        for v in points:
            out.update((','.join(map(str,['N',*v,current[v],past[v],phase_reg[v],count[v]]))+'\n').encode())
        for a,b in sorted(flags):
            out.update((','.join(map(str,['F',*a,*b,flags[a,b]]))+'\n').encode())
        return out.hexdigest()

    for idx, action in enumerate(obj['actions']):
        op = action[0]
        v = tuple(action[1:4])
        state = 'flip'
        if op == 'commit':
            state = transact(v)
            if state == 'ok':
                count[v] += 1
        elif op == 'flip_flag':
            key = tuple(sorted([v,tuple(action[4:7])]))
            flags[key] = invert(flags[key],action[7])
        elif op == 'flip_phase':
            phase_reg[v] = invert(phase_reg[v],action[4])
        else:
            bank = {'flip_curr':current, 'flip_prev':past}[op]
            bank[v] = invert(bank[v],abc.index(action[4]))
        outcomes.append(state)
        if idx in obj['checkpoints']:
            history.append('%s  %s/%d\n' % (snapshot(),obj['id'],idx))
    return history, outcomes


def replay(statuses):
    with zipfile.ZipFile(ZIP) as z:
        listing = list(csv.DictReader(io.StringIO(z.read('cases.csv').decode())))
        entries = json.loads(z.read('inputs.json'))
    require([r['id'] for r in listing] == [o['id'] for o in entries] == list(statuses), 'order')
    replay_lines = []
    for o in entries:
        history, outcomes = rerun(o)
        require(outcomes == statuses[o['id']], ('replay decision', o['id']))
        replay_lines.extend(history)
    raw = ''.join(replay_lines).encode()
    require(raw == (ROOT/'frames.sha256').read_bytes(), 'independent snapshot difference')
    return dict(source='AGY-blind.zip', rule='two direct three-edge bypasses per edge',
                cases=len(entries), checkpoints=raw.count(b'\n'), sha256=sha(raw),
                actions=sum(len(o['actions']) for o in entries),
                status_mismatches=0, hash_mismatches=0, byte_identical=True)



def anchors():
    # Independent R23 whole-support checks on the observer, never on the execution path.
    def B(i):
        return star(i,1) ^ star(-i,-1)
    tests = [('box',4,K,set()), ('read',3,set(),star(-1,1)^K),
             ('read',6,star(-3,1)^K,star(-2,1)), ('write',3,B(1)^K,B(0)),
             ('write',5,B(3)^K,B(2)), ('write',6,B(4),B(3)^K)]
    for model in ('v9','v9c'):
        for bg,t,a,b in tests:
            field = reference(bg,model,t)
            for j, layer in enumerate([a,b,a^b][:len(layers(model))]):
                require({i for i,w in field.items() if w & (1<<j)} == layer, (bg,t,model))
    return [(bg,t) for bg,t,_,_ in tests]


def aggregate(records):
    keys = 'actions success blocked flips checkpoints wrong_data_slots wrong_data_versions'.split()
    total = {k:sum(r[k] for r in records) for k in keys}
    total['cases'] = len(records)
    require(total['success']+total['blocked']+total['flips'] == total['actions'], 'accounting')
    return total


def review(tot, suites, recs):
    rows = '\n'.join('| {} | {} | {} | {} | {} | {} |'.format(s,t['cases'],t['success'],
                  t['blocked'],t['flips'],t['checkpoints']) for s,t in suites.items())
    pairs = sum(bool(r['compare_full']) for r in recs)
    fewer = sum(r['data_reads'].get('previous',0) for r in recs if r['protocol']==ZERO)
    descents = [r['order_descents'] for r in recs if r['kind']=='clean' and r['protocol']==FULL]
    return f"""# Stage 5C · Round 26 显式异步调度复盘

**单错试验通过，双错边界复现。** 五位相位满前份和省槽在所测单错下都推进到各自目标，逻辑伤位没有越过原地址。一次同寄存器双错就足以冻结一个三点环。这里检验的是有限动作序列与局部闭环证据，尚无外部 AGY 审核结论。

共 {tot['cases']} 例、{tot['actions']:,} 个原子动作、{tot['success']:,} 次成功、{tot['blocked']} 次阻塞、{tot['flips']} 次翻位、{tot['checkpoints']} 个全域检查点。保留了五个独立盒上相位翻位试次及两模型的配对用例，较建议上限多一例。T5 汇总前四组，不重复计数。

| 组 | 用例 | 成功 | 阻塞 | 翻位 | 检查点 |
|---|---:|---:|---:|---:|---:|
{rows}

## T1 · 标志异常的两种后果

X=h(−1,0)，Y=h(0,0)，Z=h(1,0)。R001/R003 的 XY 标志逐动作 01→00→10。Y 需要 X 第 0 份，实取 curr 第 1 份，X 的读字从应取的 10/101 变为 01/011。Y 仍写出正确的 00/000，末态 k_X=k_Y=1，标志却报 Y 领先。复核掩住了这次数据错读，进度关系仍错。

R002/R004 的 01→11 后，X、Y 各五试全阻塞，进度固定为 (1,0)。11 只有端点成功提交或另行翻位才会变，两个端点都无法通过许可。无后续外伤时这个局部停等永久成立。

## T2 · 错相位会阻塞也会算错

R005 裸相位和 R033 加固双错的真实进度均为 (1,0,0)，解码均为 (1,2,0)。X 等 Z、Z 等 Y、Y 等 X，每条依赖的模三差都是 2。每例五轮乱序覆盖三点及外围，三点各五次全阻塞，外围共成功 15 次。环内没有可率先改相位的点，外围写不了环内寄存器。永久性来自这个封闭依赖，不能仅由重试次数推出。未据此推断全平面停摆。

R006/R007 在 n(0,0) 翻 00→01。34 邻点各推进一次，26 个数据读者误选初始化 prev，内容仍等于第 0 份。随后本点误认齐平，30 个外部数据口全取第 1 份，另外 4 个只验进度。v9 写 11，应为 01，差 1 位。v9c 写 110，应为 011，差 2 位。区别于 T1 的单地址错份，这里是整片邻域错份。

## T3 · 满前份五位相位

- R008–R013 的盒、反射、写入各测两模型。12 点核心分别达到 4、6、6 份，每次成功都与独立计数对齐，全部已提交点的 curr 逐位吻合。相邻两次成功的提交前进度出现 {min(descents)} 至 {max(descents)} 次下降，确有不同进度的提交交织。生成器从依赖已齐的动作中随机抽取，正例零阻塞只说明这些计划可以完成。
- R014–R018 各翻 11100 的一个不同位置，34 个邻点均在修复前读过。R019/R025 对两模型分别覆盖 3×5 个单错码字，每次下一次本点成功即清码，之后才注入下一错。合计 35 次相位单错均无错份。
- R020/R026 的 X.prev.a 分别从 10→00、101→001。每例 30 个不同数据读者在覆盖前读到该槽，curr 差始终为 0。X 第二次提交后 prev 差也归零。
- R021–R024、R027–R032 覆盖两背景、两模型全部演化层。盒在 X 的第 0 份、反射在 h(−2,1) 第 2 份受伤，同份读者分布在注入前后。伤后 curr 差恒 1，a、b 换层，c 留层。伤点首次再提交后 prev 也差 1，合计 2，其他地址始终为 0。计数详见每例 evidence。
- R033 同一相位寄存器从左数第 1、4 位翻成 10010，距 10011 仅 1，误解为 2。T3 的阻塞全部来自这一反例，见 T2 的闭环证据。

## T4 · 省槽及保错置换

R034–R045 共 {pairs} 对同初态、同动作对照。两模型各含盒和反射的干净、相位翻位、curr.a 翻位三种情况。省槽从当前字重建了 {fewer:,} 次领先数据口的上一份所需读值。两版逐动作的许可、curr 原始字、相位和进度完全相同。清洁及相位单错对齐无伤同步场差 0，curr 单错对齐带同伤预期差 0，对齐无伤同步场仍差 1。省槽没有独立 prev，不能恢复任意旧整字。

R046 的置换版在第 216 号动作翻位，11100→11000。第 494、601、648 号动作 X 成功推进，异或掩码一直为 00100。逻辑差 0，相位物理差 1，无阻塞。

## T5 · 账本与证据范围

| 协议 | 演化 v9/v9c | 前份 v9/v9c | 进度 | 总位/格 v9/v9c |
|---|---:|---:|---:|---:|
| 逐边 | 4/6 | 4/6 | 68 | 76/80 |
| 裸相位 | 4/6 | 4/6 | 4 | 12/16 |
| 五位满前份 | 4/6 | 4/6 | 10 | 18/22 |
| 五位省槽 | 4/6 | 0/0 | 10 | 14/16 |
| 五位置换满前份 | 4/6 | 4/6 | 10 | 18/22 |

各版边中点 L1 半径 3，每格两个求值点，握手度 34。旧版分摊 34 枚共享标志，新版各点独存相位。未计互斥、仲裁、驱动、故障恢复日志和能耗。H、H₆ 的可逆性不抵消前份覆盖或相位重编码的信息损失。置换只保留相位伤，仍覆盖 prev。模拟没有给出封闭硬件长期驱动和散热方案。

主实现以面奇偶求票。第二实现只从盲包装入动作和寄存器，独立从两面各三条旁边建立接线并投票。全部动作状态一致，完整 frames.sha256 逐字节相同。每个检查点另做全域寄存器距离复算。汇总见 summary.json，逐例变化、等待边、实际读槽、相位伤寿命及盲包自检见 verification.json。

## 给 Gemini 的下一步建议

优先独立复核三点等待环与 30 口错份，再试五位相位下允许失败重试的随机调度。分开测跨原子事务的第二次翻位、仲裁失效和断电中途写入。省槽只应比较上一份的必要读值，保留 curr 受伤时相对无伤轨道的真实差位。
"""


def deliver():
    require(not DEST.is_symlink(), 'delivery path is a symlink')
    DEST.mkdir(parents=True, exist_ok=True)
    target = DEST/ZIP.name
    require(set(DEST.iterdir()) <= {target} and not target.is_symlink(), 'nonisolated target')
    if target.exists():
        require(target.read_bytes() == ZIP.read_bytes(), 'different existing blind package')
    else:
        with ZIP.open('rb') as src, target.open('xb') as dst:
            shutil.copyfileobj(src,dst)
    require(list(DEST.iterdir()) == [target] and sha(target.read_bytes()) == sha(ZIP.read_bytes()),
            'isolation or digest mismatch')
    print('isolated delivery verified',target,sha(target.read_bytes()))


def main():
    start = time.monotonic()
    require(sys.argv[1:] in ([],['--deliver']), 'usage: python3 experiment.py [--deliver]')
    rows, objects, meta = build()
    blind = pack(rows,objects)
    controls = anchors()
    records, frames, traces, statuses = [], [], {}, {}
    for row, obj in zip(rows,objects):
        rid = obj['id']
        rec, statuses[rid] = observe(obj,meta[rid],traces,frames)
        rec['suite'] = row[3]
        records.append(rec)
    (ROOT/'frames.sha256').write_bytes(''.join(frames).encode())
    other = replay(statuses)
    totals = aggregate(records)
    suites = {s:aggregate([r for r in records if r['suite']==s]) for s in ('T1','T2','T3','T4')}
    require(totals['checkpoints']==other['checkpoints'] and totals['actions']==other['actions'], totals)
    require({v['bit'] for r in records if r['kind']=='phase' and r['bg']=='box'
             and r['protocol']==FULL for v in r['phase_events']} == set(range(5)), 'phase coverage')
    paired = {r['id']:r['compare_full'] for r in records if r['compare_full']}
    require(len(paired) == 12, 'pair coverage')
    common = dict(totals=totals, suites=suites, cost_bits_per_cell=COST, core=CORE,
                  distance_order=['curr_logical','prev','phase_or_flags','total_physical'],
                  closed_waits={r['id']:r['evidence']['closed_wait'] for r in records
                                if 'closed_wait' in r['evidence']}, full_zero_pairs=paired)
    summary = dict(**common, cases=[{k:v for k,v in r.items() if k not in
                   ('evidence','phase_events','distance_changes','checkpoint_distances')} for r in records])
    verification = dict(**common, blind=blind, replay=other, sync_anchors_both_models=controls,
                        full_register_recounts=len(frames), full_zero_trace_differences=0,
                        cases=records)
    for key,data in [('summary',summary),('verification',verification)]:
        (ROOT/(key+'.json')).write_bytes(dump(data,True))
    (ROOT/'REVIEW.md').write_bytes(review(totals,suites,records).encode())
    names = ['SPEC.md','experiment.py','cases.csv','frames.sha256','summary.json',
             'verification.json','REVIEW.md','AGY-blind.zip']
    checks = ROOT/'SHA256SUMS.txt'
    checks.write_bytes(''.join(f'{sha((ROOT/name).read_bytes())}  {name}\n' for name in names).encode())
    for line in checks.read_text(encoding='utf8').splitlines():
        value,name = line.split('  ')
        require(value == sha((ROOT/name).read_bytes()),name)
    print(totals,other)
    print('SHA256SUMS verified', len(names), 'files')
    if sys.argv[1:]:
        deliver()
    print('elapsed %.3fs' % (time.monotonic()-start))


if __name__ == '__main__':
    main()

