"""R28 raw-edge experiment. No third-party imports or external inputs."""
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BLIND_SPEC = r"""# R28 · 原始边场复算规范

## 输入

无限二维方格的局部端口 E=(1,0)、N=(0,1)。无向边 h(v) 连 v 与 v+E，n(v) 连 v 与 v+N。坐标只作索引。规则只读取相对端口，不读取绝对坐标、全局时刻、奇偶、广播或尺寸。无环绕、截断、后续投放或清理。用同一逻辑份的局部数据定义下一份，份号只用于记录。

用例清单 cases_blind.csv 按 UTF-8 CSV 解析，首行 id,model,t_max,initial。initial 是 CSV 引号内的 JSON 对象。v9、v9c 仅有字段 H，v10、v10c 有 H,V。每场为一对象，v9、v10 列 a,b 层，v9c、v10c 列 a,b,c 层。每层是全部置位边 [x,y,"h"] 或 [x,y,"n"] 的数组，(x,y) 为起点。空数组表示空层，未列位全零。每条记录独立从给定原始位开始。逐份记录 t=0 到 t_max，含两端。

## 局部规则

位加法为异或，位乘法为与。面 F(w) 以 w 为西南角，边界是 h(w),n(w+E),h(w+N),n(w)。边 f=h(w) 的邻面为 F(w),F(w−N)，f=n(w) 的为 F(w),F(w−E)。V_f(s) 为三个比特，分别是 s[f] 和两个邻面各自另外三条边的 s 值异或。

每个场分别复核。v9、v10 的 q[f] 取 V_f(a) 的三票多数。v9c、v10c 用当前物理位组成 d=b⊕c，q[f] 取 V_f(a) 与 V_f(d) 六票中 1 的整数个数至少为 4 的指示位。三三平票取 0。复核结果只参与组合计算。

对 H 取 (e,u)=(E,N)，对 V 取 (e,u)=(N,E)。q_e(v)、q_u(v) 取 v 沿相应正端口出发的边。每场在各顶点 v 计算

```text
L2=q_e(v−2e)   L=q_e(v−e)   R=q_e(v)   R2=q_e(v+e)
D=q_u(v−u)     U=q_u(v)
C(v)=D U (1+L)(1+R)
ψ(v)=L2 L (1+D) + R R2 + C(v) + C(v−e)
```

v9、v9c 取 φ_H=ψ_H。v10、v10c 用两场的旧份复核值同时计算下式。下标 h,n 始终指物理边 h,n，未随 e,u 换名。

```text
m(v)=q_V,n(v+E−N)
I_H(v)=m(v) q_H,h(v−E) q_H,h(v)
I_V(v)=m(v) q_V,n(v−N) q_V,n(v)
φ_H(v)=ψ_H(v)+I_H(v−E)+I_V(v)
φ_V(v)=ψ_V(v)+I_H(v)+I_V(v+N)
```

场内边 f={v,w} 取 g[f]=φ(v)+φ(w)。逐边以旧值发布整字

```text
v9、v10     (a',b')    = (g+b,a)
v9c、v10c   (a',b',c') = (g+b,a,c+g)
```

## 帧字节与摘要

每一份只编码完整原始置位边。场顺序 H 再 V，场内层序 a,b,c，不存在的场或层跳过。层内按 (x 数值,y 数值,方向字母) 升序，h 在 n 前。每条一行 `场,层,x,y,方向\n`，场为 H 或 V，层为 a、b 或 c，英文逗号，无空格。整数十进制，无加号或多余前导零，零写 0。UTF-8 无 BOM，行尾 LF，最后一条也带 LF。无标题、括号、ID、帧号或空层占位。全空帧为零字节。

对每份字节独立取 SHA-256 小写十六进制。摘要索引按 CSV 记录顺序，记录内按 t 数值升序，每份一行 `摘要  id/t\n`。摘要后两个 ASCII 空格，id 保留原样，斜杠后为不补零的十进制 t。文件 UTF-8 无 BOM，无标题，逐行 LF。

"""
NOTE = """请在隔离环境仅据 SPEC.md 和 cases_blind.csv 独立实现原始边演算。
按规范生成 blind_frames.sha256，保留程序、运行命令、复算报告及文件清单。
请另行自行设计并运行 20 例独立红队压测，先固定输入、检验方法与随机种子（如使用）。
单列红队输入、完整轨道摘要、观察和异常，不混入 blind_frames.sha256。
先冻结全部产物再交回比对。如有歧义，记录解释和可复现的最小见证。
"""
MODELS = ("v9", "v9c", "v10", "v10c")
HEADER = ["id", "model", "t_max", "initial"]
MEMBERS = ["SPEC.md", "cases_blind.csv", "BLIND_README.txt"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def save(name, obj):
    (ROOT / name).write_bytes((json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode())


def csv_bytes(rows, fields):
    s = io.StringIO(newline="")
    writer = csv.DictWriter(s, fields, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return s.getvalue().encode()


def star(x, y=0):
    return {(x-1, y, "h"), (x, y, "h"), (x, y-1, "n"), (x, y, "n")}


def K(x=0, y=0):
    return star(x, y) ^ star(x+1, y)


def combine(*pairs):
    a, b = set(), set()
    for u, v in pairs:
        a ^= u
        b ^= v
    return a, b


O = combine()
J = star(1, -2) ^ star(1, -1)


def B(p, x=0, y=0):
    return K(x, y) if p & 1 else set(), K(x, y) if p & 2 else set()


def E(x, y=0):
    return star(x, y), star(x-1, y)


def F(x, y=0):
    return star(x, y), star(x+1, y)


Q = combine(B(1, 0, -2), B(1, 0, 2))


def encode(model, *pairs):
    return tuple((a, b, a ^ b) if model.endswith("c") else (a, b) for a, b in pairs)


def record(s):
    return {field: {key: sorted(layer) for key, layer in zip("abc", channel)}
            for field, channel in zip("HV", s)}


def definitions():
    for axis, d, p, q in product("xy", range(1, 7), range(1, 4), range(1, 4)):
        x, y = (d, 0) if axis == "x" else (0, d)
        yield "T1", "pair", [axis, d, p, q], 4, combine(B(p), B(q, x, y))
    for p, w in product(range(4), (18, 19, 21)):
        yield "T1", "link", [p, w], 24, combine(B(p), E(-3, 1), F(w, -1))
    offsets = [(0, 0)] + [uv for k in (1, 2, 3) for uv in ((0, k), (k, 0))]
    for (u, v), r in product(offsets, (4, 5)):
        yield "T2", "cross", [u, v, r], 26, combine(E(-4, u), F(r, v))
    for g in (11, 12, 13, 14):
        yield "T2", "gap", [g], 40, combine(B(1), E(-3, 1), E(-3-g, 1))
    for load, bit in product(range(2), repeat=2):
        u = combine(Q, E(-6) if bit else O, combine(F(50, 2), E(-50, -2)) if load else O)
        yield "T3", "split", [load, bit], 44, u
    for y, direction, p in product(range(-2, 3), "EF", (1, 2, 3)):
        u = combine(B(p), E(-6, y) if direction == "E" else F(7, y))
        yield "T3", "single", [y, direction, p], 40, u
    for kind, t in (("AA", 36), ("NA", 38), ("NN", 55), ("offset", 50)):
        for a, b, c in product((0, 1), repeat=3):
            bits = f"{a}{b}{c}"
            if kind == "offset" and bits not in ("001", "111"):
                continue
            if kind == "AA":
                u = combine(E(-3) if a else O, F(3, 2) if b else O, F(35, 4) if c else O)
            else:
                u = combine(E(-3, 1) if a else O, F(3, -1) if b else O, E(-14, 1),
                            F(38, 3) if c else O)
                if kind != "NA":
                    u = combine(u, E(-30, 2) if kind == "NN" else E(-29, 3))
            yield "T4", kind, [bits], t, u


def matrix():
    rows, seeds = [], {}
    for m in MODELS:
        if m.startswith("v10"):
            starts = [(E(-3), (J, J)), (E(-3), O), (O, (J, J)),
                      (O, (star(0), star(0, -1)))]
            items = [("T5", "channels", [i], 16, encode(m, *s)) for i, s in enumerate(starts)]
        else:
            items = [(g, k, p, t, encode(m, s)) for g, k, p, t, s in definitions()]
        for g, k, p, t, s in items:
            key = f"R{len(rows)+1:03}"
            rows.append(dict(id=key, model=m, t_max=t, initial=compact(record(s)),
                             suite=g, family=k, params=compact(p)))
            seeds[key] = s
    return rows, seeds


def package(rows):
    content = [BLIND_SPEC.encode(), csv_bytes(rows, HEADER), NOTE.encode()]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, data in zip(MEMBERS, content):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_STORED)
    path = ROOT / "AGY-blind.zip"
    path.write_bytes(buf.getvalue())
    with zipfile.ZipFile(path) as f:
        if f.namelist() != MEMBERS or f.comment or f.testzip() is not None:
            raise ValueError("ZIP structure")
        for member, data in zip(f.infolist(), content):
            if member.extra or member.comment or f.read(member) != data:
                raise ValueError(member.filename)
        reader = csv.DictReader(io.StringIO(f.read(MEMBERS[1]).decode(), newline=""))
        if reader.fieldnames != HEADER:
            raise ValueError("CSV schema")
        blind = list(reader)
        if len(blind) != 404:
            raise ValueError("matrix")
    return blind, dict(members=MEMBERS, columns=HEADER, rows=len(blind),
                       sha256=digest(path.read_bytes()), crc_and_bytes_checked=True)


# Engine 1. Direct paths on the physical lattice. No time or case metadata.
@lru_cache(None)
def boundary(x, y):
    return frozenset(((x, y, "h"), (x+1, y, "n"), (x, y+1, "h"), (x, y, "n")))


@lru_cache(None)
def sides(f):
    x, y, z = f
    return ((x, y), (x, y-1) if z == "h" else (x-1, y))


@lru_cache(None)
def paths(f):
    return tuple(boundary(*w) - {f} for w in sides(f))


def odd(s):
    return {w for f in s for w in sides(f) if len(boundary(*w) & s) & 1}


def vote(inputs):
    # Any positive vote uses a live edge on a face adjacent to f.
    support = set().union(*inputs)
    domain = {e for f in support for w in sides(f) for e in boundary(*w)}
    q = set()
    for f in domain:
        left, right = paths(f)
        count = sum((f in layer) + (len(left & layer) & 1) + (len(right & layer) & 1)
                    for layer in inputs)
        if count >= 2 * len(inputs):
            q.add(f)
    return q


def potential(q, vertical):
    # Local e,u offsets expressed in physical coordinates.
    out = set()
    candidates = set()
    for x, y, z in q:
        for i, j in ((x, y), (x + (z == "h"), y + (z == "n"))):
            candidates.add((i, j))
            candidates.add((i + (not vertical), j + vertical))
    for x, y in candidates:
        def read(i, j, along):
            if vertical:
                return (x+j, y+i, "n" if along else "h") in q
            return (x+i, y+j, "h" if along else "n") in q
        l2, l, r, r2 = (read(i, 0, True) for i in (-2, -1, 0, 1))
        d, u, dm, um = (read(i, j, False) for i, j in ((0,-1), (0,0), (-1,-1), (-1,0)))
        if ((l2 and l and not d) ^ (r and r2) ^ (d and u and not l and not r)
                ^ (dm and um and not l2 and not l)):
            out.add((x, y))
    return out


def gradients(reads):
    qs = [vote(inputs) for inputs in reads]
    phi = [potential(q, bool(i)) for i, q in enumerate(qs)]
    if len(qs) == 2:
        h, v = qs
        for i, j, z in v:
            if z != "n":
                continue
            x, y = i-1, j+1
            if (x-1, y, "h") in h and (x, y, "h") in h:
                phi[0] ^= {(x+1, y)}
                phi[1] ^= {(x, y)}
            if (x, y-1, "n") in v and (x, y, "n") in v:
                phi[0] ^= {(x, y)}
                phi[1] ^= {(x, y-1)}
    fields = []
    for pts in phi:
        g = set()
        for x, y in pts:
            g ^= star(x, y)
        fields.append(g)
    return fields


def step(s, reverse=False):
    if reverse:
        reads = [(u[1],) if len(u) == 2 else (u[1], u[0] ^ u[2]) for u in s]
    else:
        reads = [(u[0],) if len(u) == 2 else (u[0], u[1] ^ u[2]) for u in s]
    new = []
    for u, g in zip(s, gradients(reads)):
        pair = (u[1], u[0] ^ g) if reverse else (u[1] ^ g, u[0])
        new.append(pair if len(u) == 2 else (*pair, u[2] ^ g))
    return tuple(new)


def frame(s):
    return "".join(f"{f},{k},{x},{y},{z}\n" for f, u in zip("HV", s)
                   for k, layer in zip("abc", u) for x, y, z in sorted(layer)).encode()


def distance(s, ref, ab=False):
    return sum(len(x ^ y) for u, v in zip(s, ref)
               for i, (x, y) in enumerate(zip(u, v)) if not ab or i < 2)


def weights(s):
    return [len(v) for u in s for v in u]



# Engine 2. Read only neutral CSV records. Independent edge representation,
# face syndromes, paired-edge stencil and formatter.
def unpack(row):
    data = json.loads(row["initial"])
    names = "HV" if row["model"] in ("v10", "v10c") else "H"
    keys = "abc" if row["model"][-1] == "c" else "ab"
    if list(data) != list(names):
        raise ValueError("fields")
    state = {}
    for f in names:
        if list(data[f]) != list(keys):
            raise ValueError("layers")
        state[f] = {}
        for k in keys:
            raw = data[f][k]
            layer = set()
            for x, y, z in raw:
                if type(x) != int or type(y) != int or z not in ("h", "n"):
                    raise ValueError("edge")
                layer.add((z, x, y))
            if len(raw) != len(layer):
                raise ValueError("duplicate")
            state[f][k] = layer
    return state


def recount(layer):
    holes = set()
    for z, x, y in layer:
        holes ^= {(x, y), (x-int(z == "n"), y-int(z == "h"))}
    counts = Counter({edge: 3 for edge in layer})
    for x, y in holes:
        for e in (("n", x, y), ("h", x, y), ("h", x, y+1), ("n", x+1, y)):
            counts[e] += -1 if e in layer else 1
    return counts


def replay(state):
    sites, voted = {}, {}
    for field, u in state.items():
        cnt = recount(u["a"])
        if "c" in u:
            cnt.update(recount(u["b"] ^ u["c"]))
        limit = 4 if "c" in u else 2
        q = voted[field] = {e for e, n in cnt.items() if n >= limit}
        if field == "H":
            rails = {(x, y) for z, x, y in q if z == "h"}
            cross = {(x, y) for z, x, y in q if z == "n"}
        else:
            rails = {(y, x) for z, x, y in q if z == "n"}
            cross = {(y, x) for z, x, y in q if z == "h"}
        pts = set()
        for i, j in rails:
            if (i+1, j) in rails:
                pts ^= {(i, j)}
                if (i+2, j-1) not in cross:
                    pts ^= {(i+2, j)}
        for i, j in cross:
            if (i, j-1) in cross and (i-1, j) not in rails and (i, j) not in rails:
                pts ^= {(i, j), (i+1, j)}
        sites[field] = pts if field == "H" else {(j, i) for i, j in pts}
    if "V" in state:
        h, v = voted["H"], voted["V"]
        for z, x, y in h:
            if z == "h" and ("h", x-1, y) in h and ("n", x+1, y-1) in v:
                sites["H"] ^= {(x+1, y)}
                sites["V"] ^= {(x, y)}
        for z, x, y in v:
            if z == "n" and ("n", x, y-1) in v and ("n", x+1, y-1) in v:
                sites["H"] ^= {(x, y)}
                sites["V"] ^= {(x, y-1)}
    result = {}
    for f, pts in sites.items():
        g = set()
        for x, y in pts:
            for tag, dx, dy in (("h", 1, 0), ("n", 0, 1)):
                if (x+dx, y+dy) not in pts:
                    g.add((tag, x, y))
                if (x-dx, y-dy) not in pts:
                    g.add((tag, x-dx, y-dy))
        u = state[f]
        result[f] = dict(a=u["b"] ^ g, b=u["a"])
        if "c" in u:
            result[f]["c"] = u["c"] ^ g
    return result


def reserialize(state):
    lines = bytearray()
    for f in sorted(state):
        for k in sorted(state[f]):
            for z, x, y in sorted(state[f][k], key=lambda e: (e[1], e[2], e[0])):
                lines.extend(("%s,%s,%d,%d,%s\n" % (f, k, x, y, z)).encode("ascii"))
    return bytes(lines)


# Observers below have no feedback into either engine.
SINGLE = [
    [(26, 2)]*3 + [(-25, 2)]*3,
    [(26, 2), (26, 2), (26, 1), (-25, 2), (-25, 2), (-25, 1)],
    [(-28, 2), (-22, 2), (26, 4), (29, 2), (23, 2), (23, 1)],
    [(-24, 2), (-26, 2), (-26, 1), (17, 2), (25, 4), (19, 1)],
    [(26, 2), (26, 2), (26, 2), (25, 8), (23, 4), (25, 8)]]


def evaluate(row, hist, failures):
    m, kind, args = row["model"], row["family"], json.loads(row["params"])
    last = len(hist)-1
    obs = {}

    def check(label, value, target):
        if value != target:
            failures.append(dict(check=label, actual=value, expected=target))

    def full(t, *pairs):
        target = encode(m, *pairs)
        d = distance(hist[t], target)
        obs.setdefault("full_d", {})[str(t)] = d
        check(f"full_{t}", d, 0)

    def read(t, x, y, layer=0):
        return int((x, y, "h") in hist[t][0][layer])

    def ports(t, points, expected):
        actual = [read(t, *p) for p in points]
        obs.setdefault("ports", {})[str(t)] = dict(h_xy_layer=points, bits=actual)
        check(f"ports_{t}", actual, expected)

    def compare(refs):
        ds = [distance(h, encode(m, ref)) for h, ref in zip(hist, refs)]
        dab = [distance(h, encode(m, ref), True) for h, ref in zip(hist, refs)]
        first = next((i for i, d in enumerate(ds) if d), None)
        obs.update(d=ds, d_ab=dab, first=first)
        return [first, dab[first]] if first is not None else None

    if kind == "pair":
        axis, d, p, q = args
        pair = hist[0][0][:2]
        result = compare([pair, pair[::-1], pair, pair[::-1], pair])
        expected = None
        if (p & q) and (d < 4 if axis == "x" else d == 2):
            expected = [1 if p & q & 1 else 2, (10, 8, 4)[d-1]]
        check("independent_swap", result, expected)
    elif kind == "link":
        p, w = args
        upper = E(21, 1) if p == 0 else F(-19 if p == 2 else -21, 1)
        write = {18: O, 19: B(1, 8), 21: B(2, 9)}[w] if not p else O
        full(24, combine(B(p), F(w-24, -1), upper, write))
        ports(24, [(x, 0, k) for x in (7, 8) for k in (0, 1)],
              [int(not p and w == 19), 0, 0, int(not p and w == 21)])
    elif kind == "cross":
        u, v, r = args
        result = compare([combine(E(t-4, u), F(r-t, v)) for t in range(last+1)])
        expected = None
        if u == v:
            expected = [4, 4] if r == 4 else [5, 10]
            full(26, combine(E(6), F(-6)) if r == 4 else combine(E(23), F(-22)))
            if r == 4:
                check("centre_at_12", len(hist[12][0][0] ^ K()), 0)
                # Diagnostic added after the first run. Do not change the
                # registered origin test or count this as a second trial.
                centres = [(-4,4), (-3,3), (-2,2), (-1,1), (-1,),
                           (-2,-1,0,1), (1,), (-2,-1,1,2), (-1,1), (1,),
                           (-1,0,1,2), (0,1,2), (-1,0)]
                centres += centres[-2::-1] + [(-5,5), (-6,6)]
                previous = star(-5) ^ star(5)
                ds = []
                for t, points in enumerate(centres):
                    current = set()
                    for x in points:
                        current ^= star(x)
                    ds.append(distance(hist[t], encode(m, (current, previous))))
                    previous = current
                obs["post_run_R27_table"] = dict(
                    d_by_t=ds, state12=record(hist[12]),
                    a_xor_origin=sorted(hist[12][0][0] ^ K()),
                    a_d_to_K_minus1=len(hist[12][0][0] ^ K(-1)))
        elif abs(u-v) == 1 and r == 5:
            expected = [5 if u > v else 6, 4]
        elif abs(u-v) == 2 and r == 4:
            expected = [5, 6]
        check("first_cross", result, expected)
    elif kind == "gap":
        g, = args
        a24, b24 = {11: ([-22,-11], [-21,-10]), 12: ([-8,-7,-6,-5], [-5]),
                    13: ([-22,-9], [-21,-8]), 14: ([-6], [-9,-8,-6,-5])}[g]
        ref = combine(B(1), *((star(i, 1), set()) for i in a24),
                      *((set(), star(i, 1)) for i in b24))
        full(24, ref)
        x = -38 if g in (11, 13) else -21
        bad = []
        good = []
        for t, actual in enumerate(hist):
            age = B(1) if t % 2 == 0 else B(2)
            if any((l ^ r) & K() for l, r in zip(actual[0], encode(m, age)[0])):
                bad.append(t)
            left = x+40-t
            ref = combine(age, F(left, 1), F(left+g, 1))
            if t >= 38:
                full(t, ref)
            good.append(actual == encode(m, ref))
        check("box_surface", bad, [])
        obs.update(box_errors=bad, terminal_pair_from=1+max((t for t, b in enumerate(good) if not b), default=-1),
                   centres40=sorted(i for i, j, z in hist[40][0][0] if j == 1 and z == "n"))
    elif kind == "split":
        load, bit = args
        if load:
            extra = (combine(E(38), E(-14), E(30, 2), B(2, 2), B(1, -17, -1), B(2, 22, 1))
                     if bit else F(6, 2))
            full(44, combine(Q, E(-6, -2), extra))
            ports(44, [(-14, 0), (30, 2)], [bit]*2)
        else:
            for t in range(18, 45):
                base = Q if t % 2 == 0 else Q[::-1]
                extra = combine(E(t-6), F(16-t), B(2 if t % 2 == 0 else 1, 2)) if bit else O
                full(t, combine(base, extra))
            ports(24, [(18, 0), (-8, 0)], [bit]*2)
        t = 44 if load else 24
        obs["sample_weight_ab"] = sum(weights(hist[t])[:2])
        check("split_weight", obs["sample_weight_ab"], ((12, 34), (28, 62))[load][bit])
    elif kind == "single":
        y, direction, p = args
        x, period = SINGLE[y+2][p-1+(3 if direction == "F" else 0)]
        residuals = []
        for t in range(32, 41):
            ray = E(x+t-32, y) if x > 0 else F(x-t+32, y)
            ref = encode(m, ray)[0]
            rem = tuple(l ^ r for l, r in zip(hist[t][0], ref))
            check(f"residual_bounds_{t}", sum(abs(i) > 5 for l in rem for i, j, z in l), 0)
            residuals.append(rem)
        measured = next((k for k in range(1, 9) if residuals[k] == residuals[0]), None)
        check("period", measured, period)
        for i, rem in enumerate(residuals):
            check(f"cycle_{i}", distance((rem,), (residuals[i % period],)), 0)
            if i:
                check(f"residual_step_{i}", distance(step((residuals[i-1],)), (rem,)), 0)
        obs.update(x32=x, outgoing="E" if x > 0 else "F", period=measured,
                   residual32=record((residuals[0],)))
    elif kind == "channels":
        case, = args
        for t in range(17):
            if case == 0:
                h = E(t-3) if t <= 3 else (set(), star(0)) if t == 4 else O
                v = combine((J, J), (star(0, t-4) if t >= 4 else set(),
                                      star(0, t-5) if t >= 5 else set()))
            elif case == 1:
                h, v = E(t-3), O
            elif case == 2:
                h, v = O, (J, J)
            else:
                h, v = O, (star(0, t), star(0, t-1))
            full(t, h, v)
        obs["V_a_n_0_12"] = int((0, 12, "n") in hist[16][1][0])
    else:
        a, b, c = map(int, args[0])
        d, j = a*b, a*b*c
        n, z = 1-d, (1-d)*c
        if kind == "AA":
            ref = combine(E(33) if a else O, combine(B(1, 0, 1), E(25, 2)) if d else O,
                          F(-33, 2) if n*b else O, combine(B(1, 12, 3), E(17, 4)) if j else O,
                          F(-1, 4) if n*c else O)
            ports(36, [(25, 2), (17, 4)], [d, j])
        elif kind in ("NA", "NN"):
            ports(20, [(6, 1)], [n])
            ref = combine(E(last-3, 1) if a else O, F(3-last, -1) if b else O,
                          combine(B(1 if last == 38 else 2), F(16-last, 1)) if d else E(last-14, 1))
            if kind == "NA":
                ref = combine(ref, combine(B(2, 12, 2), E(16, 3)) if z else O, F(0, 3) if j else O)
                ports(38, [(16, 3)], [z])
            else:
                ref = combine(ref, combine(F(3, 2), B(1, 12, 2), E(33, 3)) if z else E(25, 2))
                if j:
                    ref = combine(ref, E(18, 1), E(5, 3), (star(0, 1), K(0, 1)), B(2, 1, 2))
                elif d:
                    ref = combine(ref, B(1, 0, 1))
                ports(55, [(25, 2), (24, 2, 1)], [1-z]*2)
                target = (28,54,42,68,42,68,76,112) if m == "v9c" else (16,30,24,38,24,38,44,64)
                check("NN_weight", sum(weights(hist[55])), target[int(args[0], 2)])
        elif kind == "offset":
            if j:
                common = combine(E(47, 1), F(-47, -1), B(1), F(-34, 1), F(-13, 3))
                ref = combine(common, E(22, 3))
                nominal = encode(m, combine(common, E(21, 3)))
                obs["nominal_d_ab"] = distance(hist[50], nominal, True)
                obs["nominal_d"] = distance(hist[50], nominal)
                check("phase_error", obs["nominal_d_ab"], 12)
                ports(50, [(21, 3), (20, 3)], [1, 0])
            else:
                ref = combine(E(36, 1), F(5, 3), E(28, 3), B(2, 12, 2))
                ports(50, [(21, 3), (20, 3)], [0, 0])
        else:
            raise ValueError(kind)
        full(last, ref)
    return obs


def main():
    rows, seeds = matrix()
    (ROOT / "cases.csv").write_bytes(csv_bytes(rows, HEADER + ["suite", "family", "params"]))
    blind, audit = package(rows)
    lines, second = [], []
    summary, details = {}, {}
    # Independent forward runs. A projection is compared only after the
    # corresponding new frame has been calculated by its own model.
    projection = {}
    errors = {}
    for row, neutral in zip(rows, blind):
        key, m, group, end = (row[k] for k in ("id", "model", "suite", "t_max"))
        if (key, m, end) != (neutral["id"], neutral["model"], int(neutral["t_max"])):
            raise ValueError("case order")
        failure = []
        s, alt = seeds[key], unpack(neutral)
        history, mass = [], []
        checks = Counter()
        idx = (group, row["family"], row["params"])
        for t in range(end+1):
            history.append(s)
            mass.append(weights(s))
            first, other = frame(s), reserialize(alt)
            lines.append(f"{digest(first)}  {key}/{t}\n")
            second.append("%s  %s/%d\n" % (hashlib.sha256(other).hexdigest(), neutral["id"], t))
            forward = step(s)
            tests = dict(odd_free=all(not odd(layer) for u in s for layer in u),
                         roundtrip=step(forward, True) == s,
                         zip_replay=first == other)
            if m.endswith("c"):
                tests["code"] = all(u[2] == u[0] ^ u[1] for u in s)
                tests["projection"] = all(u[:2] == v for u, v in zip(s, projection[idx][t]))
            for name, passed in tests.items():
                if not passed:
                    failure.append(dict(check=name, t=t))
                else:
                    checks[name] += 1
            if t != end:
                s, alt = forward, replay(alt)
        if not m.endswith("c"):
            projection[idx] = history
        obs = evaluate(row, history, failure)
        if failure:
            errors[key] = failure
        details[key] = dict(passed=not failure, frame_checks=dict(checks), observations=obs)
        summary[key] = dict(model=m, suite=group, family=row["family"], params=json.loads(row["params"]),
                            t_max=end, weight_by_layer=mass, final=record(s), passed=not failure)
    raw = "".join(lines).encode("ascii")
    (ROOT / "frames.sha256").write_bytes(raw)
    if len(set(x.split()[1] for x in lines)) != len(lines):
        raise ValueError("duplicate frame key")
    stats = {}
    for m in MODELS:
        keys = [k for k, info in summary.items() if info["model"] == m]
        groups = {}
        for group in sorted(set(summary[k]["suite"] for k in keys)):
            kk = [k for k in keys if summary[k]["suite"] == group]
            groups[group] = dict(cases=len(kk), frames=sum(1+summary[k]["t_max"] for k in kk),
                                 passed=sum(summary[k]["passed"] for k in kk))
        cases = len(keys)
        frames = sum(v["frames"] for v in groups.values())
        if (cases, frames) != ((4, 68) if m.startswith("v10") else (198, 3950)):
            raise ValueError((m, groups))
        stats[m] = dict(cases=cases, frames=frames, passed=sum(summary[k]["passed"] for k in keys),
                        suites=groups, successful_frame_checks=dict(sum(
                            (Counter(details[k]["frame_checks"]) for k in keys), Counter())))
    report = dict(main={m: stats[m] for m in MODELS[:2]}, optional={m: stats[m] for m in MODELS[2:]})
    save("summary.json", dict(**report, layers="H.a,H.b[,H.c][,V.a,V.b[,V.c]]",
                              rows=summary))
    save("verification.json", dict(**report, failures=errors, local_replay=lines == second,
                                   frame_lines=len(lines), frame_file_sha256=digest(raw),
                                   archive=audit, cases=details))
    print(json.dumps(report, indent=2))
    print("indices", len(lines), digest(raw), "ZIP", audit["sha256"])
    print("Frozen prediction failures:", json.dumps(errors, indent=2)[:3000])
    diagnostics = [c["observations"]["post_run_R27_table"]["d_by_t"]
                   for c in details.values() if "post_run_R27_table" in c["observations"]]
    if lines != second or any(any(ds) for ds in diagnostics):
        raise SystemExit("Replay or table discrepancy")
    # A prediction failure is a research result. Exit status reports
    # reproducibility, separately from the unchanged scientific verdict.
    if any(issue["check"] in ("odd_free", "roundtrip", "zip_replay", "code", "projection")
           for issues in errors.values() for issue in issues):
        raise SystemExit("Internal consistency failure")
    print("Replay and consistency checks completed. See verification.json for the verdict.")


if __name__ == "__main__":
    main()

