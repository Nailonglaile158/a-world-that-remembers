"""Round 20: reproducible edge experiments, checks and blind handoff."""
import csv
import hashlib
import io
import json
import random
import re
import sys
import time
import zipfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.dont_write_bytecode = True
import sim_r20 as sim

ROOT = Path(__file__).resolve().parent
SEED = 20261223
BRANCHES = ('empty', 'A', 'B', 'AB')
PORT = (0, 2, 'h')
Q, Z = (0, 0, 'h'), (0, 0, 'n')
J = {(0, -1, 'n'), Z}
P = {(-1, -1), (0, -1), (-1, 0), (0, 0)}
CSV_FIELDS = ('id', 'suite', 'group', 'branch', 'control', 't_max')
DESIGN_SHA = '4d122f11c9ceff5036a1f641df251cd9c7bebf172de5c74806d7580c0dbe8a0c'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()


def frame_hash(state):
    return sha(''.join(f'{s},{x},{y},{d}\n' for s, layer in zip('ab', state)
                       for x, y, d in sorted(layer)).encode())


def toggle(layer, edge):
    if edge in layer:
        del layer[edge]
    else:
        layer[edge] = 1


def expand(points):
    """Initial data and analytic checks only, never used to advance raw edges."""
    out = {}
    for x, y in points:
        for edge in ((x-1, y, 'h'), (x, y, 'h'), (x, y-1, 'n'), (x, y, 'n')):
            toggle(out, edge)
    return out


def centers(packets, t):
    result = set()
    for x, y, d in packets:
        result ^= {(x + d*t, y)}
    return result


def reference_step(now, prev):
    """Independent clean-only comparison from v8 §3."""
    left = {(x-1, y) for x, y in now}
    right = {(x+1, y) for x, y in now}
    vertical = {(x, y+1) for x, y in now} ^ {(x, y-1) for x, y in now}
    gates = (now ^ left) & vertical
    return (left ^ right ^ gates ^ prev, now), len(gates)


@dataclass(frozen=True)
class Case:
    id: str
    suite: str
    group: str
    branch: str
    control: str
    t_max: int
    packets: tuple
    events: tuple

    def initial(self):
        return tuple(expand(centers(self.packets, t)) for t in (0, -1))


def inputs():
    cases = {}

    def clean(key, suite, group, end, packets=(), branch=''):
        cases[key] = Case(key, suite, group, branch, '', end, tuple(packets), ())

    def hit(key, control, t, *flips, group=None, suite='T3'):
        c = cases[control]
        events = tuple((t, layer, *edge) for layer, edge in flips)
        cases[key] = Case(key, suite, group or c.group, c.branch, control,
                          c.t_max, c.packets, events)

    for key, d in [('east', 1), ('west', -1)]:
        clean(key, 'T2', 'motion', 20, [(0, 0, d)])
    for branch in BRANCHES[1:]:
        clean('scatter_'+branch, 'T2', 'scatter', 6,
              [p for label, p in [('A', (0, 1, -1)), ('B', (0, 0, 1))]
               if label in branch], branch)
    for group in ('with', 'without', 'base'):
        for branch in BRANCHES:
            packets = [p for label, p in [('A', (1, 1, -1)), ('B', (-1, 0, 1))]
                       if label in branch]
            if group != 'without':
                packets.append((5, 2, -1))
            extended = group == 'base'
            clean(group+'_'+branch, 'T3' if extended else 'T2', group,
                  8 if extended else 4, packets, branch)
    for s, e in [('a', Z), ('b', Z), ('a', Q)]:
        hit('contact_'+s+e[2], 'base_AB', 1, (s, e), group='contact')
    for branch in BRANCHES:
        hit('read_'+branch, 'base_'+branch, 4, ('a', PORT), group='read')

    clean('vac', 'T3', 'vacuum', 20)
    for n in (1, 2, 5):
        clean(f'train{n}', 'T3', 'train', 6*n+16,
              [(-4-6*j, 0, 1) for j in range(n)])
    for key in ('vac', 'train1', 'train2', 'train5'):
        for s in 'ab':
            for e in (Q, Z):
                hit(key+'_'+s+e[2], key, 0, (s, e))
    clean('press', 'T3', 'press', 16, [(0, 0, 1)])
    for i, flip in enumerate([('a', Q), ('a', Z), ('a', (-1, 0, 'h')),
                              ('a', (0, -1, 'n')), ('b', (-1, 0, 'h'))]):
        hit(f'press_{i}', 'press', 0, flip)
    hit('pair', 'vac', 0, *(('a', e) for e in sorted(J)), group='pair', suite='T4')

    rng = random.Random(SEED)
    for i in range(10):
        x, y = rng.randint(-5, 5), rng.randint(-3, 3)
        pts = [(x, y, 1), (x, y+1, -1)]
        pool = [(j, k) for j in range(x-5, x+6) for k in range(y-2, y+4)
                if abs(j-x) >= 2]
        pts += [(j, k, rng.choice((-1, 1))) for j, k in rng.sample(pool, 4+i%5)]
        key = f'random{i:02d}'
        clean(key, 'T5', 'random', 16, pts)
        layer, direction = 'ab'[(i//2) % 2], 'hn'[(i//4) % 2]
        occupied = cases[key].initial()['ab'.index(layer)]
        options = {(j+dx, k+dy, direction) for j, k, _ in occupied
                   for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        edge = rng.choice(sorted(e for e in options if (e in occupied) == bool(i % 2)))
        hit(key+'_event', key, 0, (layer, edge), suite='T5')
    return cases


class Checks:
    def __init__(self):
        self.counts = Counter()
        self.failures = []

    def test(self, name, condition, key='', t=None):
        self.counts[name] += 1
        if not condition:
            self.failures.append(dict(test=name, id=key, t=t))


def measure(state):
    a = state[0]
    return [a.get(PORT, 0), sim.r_h(a, 0, 2)]


def syndrome(edge):
    x, y, d = edge
    return {(x, y), (x, y-1) if d == 'h' else (x-1, y)}


def simulate(cases, checks):
    records, runs, lines = {}, {}, []
    for key, c in cases.items():
        state = c.initial()
        ref = centers(c.packets, 0), centers(c.packets, -1)
        record = dict(sha256=[], weights=[], odd_faces=[], gate_counts=[],
                      initial=[sorted(s) for s in state], events=c.events,
                      control=c.control, suite=c.suite, group=c.group, t_max=c.t_max)
        records[key] = record
        frames = runs[key] = []
        if c.events:
            record['d_H'] = []
            start, layer, x, y, direction = c.events[0]
            pos, e = 'ab'.index(layer), (x, y, direction)
        for t in range(c.t_max + 1):
            for ft, s, x, y, d in c.events:
                if ft == t:
                    toggle(state['ab'.index(s)], (x, y, d))
            frames.append(state)
            digest = frame_hash(state)
            record['sha256'].append(digest)
            lines.append(f'{digest}  {key}/{t}\n')
            record['weights'].append([len(a) for a in state])
            odd = tuple(sim.odd(a) for a in state)
            record['odd_faces'].append([sorted(f) for f in odd])
            if t == 4 and c.group in ('with', 'without', 'base', 'contact', 'read'):
                record['port_t4_raw_majority'] = measure(state)
            # Unforced local step even at t_max. Any next injection comes later.
            nxt = sim.H(*state)
            checks.test('T1.inverse', sim.H_inv(*nxt) == state, key, t)
            checks.test('T1.swap', tuple(sim.odd(a) for a in nxt) == odd[::-1], key, t)
            if not c.events:
                checks.test('T1.closed', not any(odd), key, t)
                checks.test('T1.paper', state == tuple(map(expand, ref)), key, t)
                ref, gates = reference_step(*ref)
                record['gate_counts'].append(gates)
                if c.group in ('motion', 'train', 'press'):
                    expected = tuple(expand(centers(c.packets, k)) for k in (t, t-1))
                    checks.test(c.suite+'.travel', state == expected, key, t)
                if c.group == 'motion' and t >= 2:
                    checks.test('T2.period2_excluded', state != frames[t-2], key, t)
            else:
                base = runs[c.control][t]
                diff = [a.keys() ^ b.keys() for a, b in zip(state, base)]
                dist = sum(map(len, diff))
                record['d_H'].append(dist)
                if t < start:
                    checks.test('T3.before', state == base, key, t)
                elif c.suite == 'T4':
                    points = {(j, 0) for j in range(-t, t+1, 2) if j}
                    model = expand(points)
                    if t % 2 == 0:
                        for edge in J:
                            toggle(model, edge)
                    checks.test('T4.edges', state[0] == model and
                                state[1] == (frames[t-1][0] if t else {}), key, t)
                    checks.test('T4.faces', odd[t % 2] == P and not odd[1-t % 2], key, t)
                    checks.test('T4.distance', dist == 8*t+2, key, t)
                else:
                    idx = pos ^ ((t-start) % 2)
                    checks.test(c.suite+'.distance', dist == 1, key, t)
                    checks.test(c.suite+'.edge', diff[idx] == {e} and not diff[1-idx], key, t)
                    checks.test(c.suite+'.faces', odd[idx] == syndrome(e)
                                and not odd[1-idx], key, t)
            state = nxt
        if c.events:
            del record['gate_counts']
        if c.suite == 'T5' and not c.events:
            checks.test('T5.coupling', any(record['gate_counts'][:-1]), key)
    return records, runs, ''.join(lines).encode()


def analyze(cases, records, runs, checks):
    scatter = []
    for t in range(7):
        a, b, ab = [runs['scatter_'+s][t] for s in ('A', 'B', 'AB')]
        delta = [u.keys() ^ v.keys() ^ w.keys() for u, v, w in zip(a, b, ab)]
        scatter.append(dict(t=t, a=sorted(delta[0]), b=sorted(delta[1]),
                            count=sum(map(len, delta))))
    checks.test('T2.scatter', scatter[0]['count'] == 0 and scatter[1]['count'] == 6
                and set(scatter[1]['a']) == set(expand({(0, 0), (0, 1)}))
                and not scatter[1]['b'])
    ports = {}

    def read(name, ids, expected_raw, expected_checked, suite):
        values = [measure(runs[key][4]) for key in ids]
        raw, majority = map(list, zip(*values))
        ports[name] = dict(ids=ids, raw=raw, majority=majority, I_raw=sum(raw) % 2,
                           I_majority=sum(majority) % 2)
        checks.test(suite+'.port', raw == expected_raw and majority == expected_checked,
                    name, 4)

    on, off = [1, 1, 1, 0], [0, 0, 0, 0]
    for name, expected in [('with', on), ('without', off)]:
        read(name, [name+'_'+s for s in BRANCHES], expected, expected, 'T2')
    base = ['base_'+s for s in BRANCHES]
    for key in base:
        checks.test('T3.control', runs[key][:5] == runs[key.replace('base_', 'with_')], key)
    for key, c in cases.items():
        if c.group == 'contact':
            read(key, base[:3]+[key], on, on, 'T3')
    read('only_AB', base[:3]+['read_AB'], [1, 1, 1, 1], on, 'T3')
    read('all', ['read_'+s for s in BRANCHES], [0, 0, 0, 1], on, 'T3')
    samples = {}
    for key, c in cases.items():
        if c.suite == 'T5' and c.events:
            _, s, x, y, d = c.events[0]
            added = (x, y, d) not in runs[c.control][0]['ab'.index(s)]
            samples[key] = dict(packets=c.packets, change='add' if added else 'delete',
                                gate_frames=sum(n > 0 for n in records[c.control]['gate_counts'][:-1]))
    checks.test('T5.coverage', len(samples) == 10 and
                {s['change'] for s in samples.values()} == {'add', 'delete'})
    return scatter, ports, samples


def blind_bundle(cases):
    """Allow only the audited design text and typed input fields."""
    design = (ROOT/'SPEC.md').read_bytes().split('## 本地核验协议'.encode())[0]
    if sha(design) != DESIGN_SHA:
        raise ValueError('Blind design text changed. Review it before packaging.')
    table = io.StringIO()
    writer = csv.writer(table, lineterminator='\n')
    writer.writerow(CSV_FIELDS)
    initial = []
    for c in cases.values():
        writer.writerow([getattr(c, field) for field in CSV_FIELDS])
        initial.append(dict(id=c.id, initial={s: sorted(layer)
                                             for s, layer in zip('ab', c.initial())},
                            events=c.events))
    files = {'DESIGN.md': design, 'inputs.json': dump(initial),
             'cases.csv': table.getvalue().encode()}
    forbidden = r'PASS|FAIL|SURVIVED|KILLED|expected|answer|8\s*[*×]?\s*u\s*\+|预期|答案|通过|失败|实测|结论|应为|恒为|[Ii]\s*=\s*[01]|d_H\s*='
    for name, data in files.items():
        if re.search(forbidden, data.decode(), re.I):
            raise ValueError('Unexpected content in '+name)
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
    blob = out.getvalue()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if z.namelist() != list(files) or z.testzip() or z.comment:
            raise ValueError('Invalid handoff archive')
        if any(z.read(name) != data for name, data in files.items()):
            raise ValueError('Blind archive round trip failed')
    return blob, files['cases.csv']


def bypass_vote(a, edge):
    """Second implementation. No calls into sim_r20, no face syndromes."""
    x, y, d = edge

    def h(i, j):
        return (i, j, 'h') in a

    def n(i, j):
        return (i, j, 'n') in a

    if d == 'h':
        first = n(x, y) ^ h(x, y+1) ^ n(x+1, y)
        other = n(x, y-1) ^ h(x, y-1) ^ n(x+1, y-1)
    else:
        first = h(x, y) ^ n(x+1, y) ^ h(x, y+1)
        other = h(x-1, y) ^ n(x-1, y) ^ h(x-1, y+1)
    return sum((edge in a, first, other)) >= 2


def bypass_step(a, b):
    # Every possible nonzero L/R lies on a face containing an occupied
    # edge. Enumerate a conservative local halo, not a finite board.
    vertices = {(x+i, y+j) for x, y, _ in a for i in range(-2, 3) for j in range(-2, 3)}
    c = b.copy()
    for x, y in vertices:
        left = bypass_vote(a, (x-1, y, 'h'))
        right = bypass_vote(a, (x, y, 'h'))
        down = bypass_vote(a, (x, y-1, 'n'))
        up = bypass_vote(a, (x, y, 'n'))
        if left ^ (right and (down == up)):
            c ^= {(x-1, y, 'h'), (x, y, 'h'), (x, y-1, 'n'), (x, y, 'n')}
    return c, a.copy()


def replay(blob, records, lines, checks):
    """Use only serialized inputs as the second engine's driving data."""
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        metadata = csv.DictReader(io.StringIO(z.read('cases.csv').decode()))
        rows = list(metadata)
        data = json.loads(z.read('inputs.json'))
        names = z.namelist()
    if (tuple(metadata.fieldnames) != CSV_FIELDS or
            [r['id'] for r in rows] != list(records) or
            [c['id'] for c in data] != list(records)):
        raise ValueError('Case coverage mismatch')
    regenerated = []
    for row, c in zip(rows, data):
        key = row['id']
        if set(c) != {'id', 'initial', 'events'} or set(c['initial']) != {'a', 'b'}:
            raise ValueError('Unknown fields in blind input')
        a, b = (set(map(tuple, c['initial'][s])) for s in 'ab')
        for t in range(int(row['t_max'])+1):
            for ft, layer, x, y, d in c['events']:
                if ft == t:
                    (a if layer == 'a' else b).symmetric_difference_update({(x, y, d)})
            payload = bytearray()
            for label, edges in [('a', a), ('b', b)]:
                for e in sorted(edges):
                    payload.extend(('%s,%d,%d,%s\n' % (label, *e)).encode('ascii'))
            digest = sha(payload)
            regenerated.append(f'{digest}  {key}/{t}\n')
            checks.test('T1.blind_replay', digest == records[key]['sha256'][t], key, t)
            if t == 4 and 'port_t4_raw_majority' in records[key]:
                pair = [int(PORT in a), int(bypass_vote(a, PORT))]
                checks.test('T1.blind_port', pair == records[key]['port_t4_raw_majority'], key, t)
            a, b = bypass_step(a, b)
    checks.test('T1.frame_index', ''.join(regenerated).encode() == lines)
    return dict(members=names, design_sha256=DESIGN_SHA, zip_sha256=sha(blob),
                cases=len(data), frames=len(regenerated), fields=list(CSV_FIELDS),
                input_schema_checked=True, spoiler_filter_checked=True, crc_checked=True)


def report(summary, verification):
    checks = verification['checks']
    result = summary['verdict']
    rows = []
    for label, item in summary['readouts'].items():
        raw = ''.join(map(str, item['raw']))
        voted = ''.join(map(str, item['majority']))
        rows.append(f"| {label} | {raw} | {item['I_raw']} | {voted} | {item['I_majority']} |")
    tests = '\n'.join(f"| {s} | {v['cases']} | {v['frames']} | {v['status']} |"
                      for s, v in summary['tests'].items())
    table = '\n'.join(rows)
    if result != 'R20_PASS':
        return f"# Round 20 · {result}\n\n{tests}\n\n请先定位 verification.json 中的失败项。\n\n## 给 Gemini 的下一步建议\n\n先核对首个分歧帧。\n"
    return f"""# Round 20 · 四入射边星算子实测

**{result}**。本地复现共 {summary['case_count']} 条轨道、{summary['frame_count']:,} 帧。T1 覆盖其余四项，合计不重复计算。基线 main @ 54a6ac6，atom-stage4a。规则与 [v8 纸面稿](../stage4b_design/STAR_NONLINEAR_EXACT_2D.md) 一致。

| 核验 | 轨道 | 帧 | 状态 |
|---|---:|---:|---|
{tests}

## T1 · 完整双层状态

每帧都从原始边位做 H 和逆推，含末帧的一步临时推进。{checks['T1.inverse']:,} 次逐边还原及 {checks['T1.swap']:,} 次奇面换层均相等。{checks['T1.closed']} 个干净帧处处面偶，均与独立的合法星中心递推展开相同。直接从盲包重新读取输入，用三路绕读投票、按顶点异或四边的第二实现回放，全帧摘要与读口零分歧。这是本地交叉检查，AGY 尚未独立盲审。

## T2 · 传播、散射和延迟读出

单星东西两向各至 t=20，所有帧按方向每步平移一格，{checks['T2.period2_excluded']} 次隔两帧比较均不相同。合放与两次单放异或的双层差边数按 t=0…6 依次为 {', '.join(str(r['count']) for r in summary['scatter'])}。首步差边全部在 a 层。固定 t=4 读取 a[h(0,2)]，分支顺序为空、A、B、AB。

| 组别 | 原始四位 | 原始 I | 多数四位 | 多数 I |
|---|---|---:|---|---:|
{table}

with 含后来者，without 撤去后来者。contact 后缀为翻位层和边方向。only_AB 只翻 AB 读口，all 在四支各翻一次。后来者读到传播中的历史差异，未测长期保存。

## T3 · 单边损伤

{summary['single_cases']} 条单伤轨道共 {checks['T3.distance']} 个伤后帧（含注入帧），全部 d_H=1，差边固定原位、逐帧换层，奇面恰为该边的相邻两面。另有 {checks['T3.before']} 个注入前帧与对照完全相同。真空、1/2/5 枚波列、压包、交互点及读口均已覆盖。三组接触伤均保持 AB 原始和复核读数。只伤 AB 读口会改变原始 I，四支同伤会让每一位反相而原始 I 不变。原伤始终在物理场中，多数只校正读值。

## T4 · 两边同时翻位

同层两竖边 n(0,−1)、n(0,0) 同翻，u=0…20 的 {checks['T4.distance']} 帧逐帧满足 d_H=8u+2，从 {summary['trajectories']['pair']['d_H'][0]} 增至 {summary['trajectories']['pair']['d_H'][-1]}。四个奇面位置固定，在两层间交换。该项通过表示复现了双伤失效反例，系统没有获得多错自愈。

## T5 · 随机多包

固定种子 {SEED}，10 组均有跨排门活动。5 组误加、5 组误删，覆盖两层和横竖方向。{checks['T5.distance']} 个单伤帧全部 d_H=1，干净与伤组都通过往返。有限样本不替代全称证明。

## 成本与复现

边中点 L1 半径 2，演化场 4 位/格。沿用双向接线，每格另付前份 4 位、20 条共享逻辑边的三值标志。每枚以 2 位编码合计 48 位/格，未计仲裁。仿真按一致逻辑份推进，未模拟有噪握手器。无边界环绕和外源补给，置位数不作为能量守恒量。

见 [SPEC.md](SPEC.md) 的重建命令与排序规则。summary.json 收录逐帧数据，verification.json 收录核验计数。计时仅在终端输出，避免重复生成改变摘要。

## 给 Gemini 的下一步建议

只将 AGY-blind.zip 交给独立审阅者。拿到独立输出后按轨道 ID 和帧号核对全平面双层摘要，再对照读口两种值与奇面位置。若有分歧，先确认事件在该帧取样之前执行，再定位首个差边。先完成盲审，再讨论同层两伤的适用边界。
"""


def main():
    start = time.perf_counter()
    cases = inputs()
    checks = Checks()
    records, runs, lines = simulate(cases, checks)
    scatter, ports, samples = analyze(cases, records, runs, checks)
    blob, table = blind_bundle(cases)
    audit = replay(blob, records, lines, checks)
    tests = {}
    for suite in ('T1', 'T2', 'T3', 'T4', 'T5'):
        group = [c for c in cases.values() if suite == 'T1' or c.suite == suite]
        failed = [f for f in checks.failures if f['test'].startswith(suite+'.')]
        tests[suite] = dict(cases=len(group), frames=sum(1+c.t_max for c in group),
                            status='FAIL' if failed else 'PASS', failures=len(failed))
    verdict = 'R20_FAIL' if checks.failures else 'R20_PASS'
    summary = dict(verdict=verdict, case_count=len(cases), frame_count=tests['T1']['frames'],
                   seed=SEED, tests=tests, trajectories=records, random_samples=samples,
                   scatter=scatter, readouts=ports, branch_order=BRANCHES,
                   single_cases=sum(c.suite == 'T3' and len(c.events) == 1 for c in cases.values()))
    verification = dict(verdict=verdict, checks=checks.counts, failures=checks.failures,
                        archive=audit, frames_sha256=sha(lines), cases_sha256=sha(table))
    outputs = {'summary.json': dump(summary), 'verification.json': dump(verification),
               'frames.sha256': lines, 'cases.csv': table, 'AGY-blind.zip': blob,
               'REVIEW.md': report(summary, verification).encode()}
    for name, data in outputs.items():
        (ROOT/name).write_bytes(data)
    files = sorted(p for p in ROOT.iterdir() if p.is_file() and p.name != 'SHA256SUMS.txt')
    manifest = ''.join(f'{sha(p.read_bytes())}  {p.name}\n' for p in files)
    (ROOT/'SHA256SUMS.txt').write_bytes(manifest.encode())
    elapsed = time.perf_counter() - start
    print(verdict, len(cases), 'cases,', summary['frame_count'], 'frames,',
          f'{elapsed:.3f}s including replay and packaging')
    if checks.failures:
        print(checks.failures[:10])
        raise SystemExit(1)


if __name__ == '__main__':
    main()
