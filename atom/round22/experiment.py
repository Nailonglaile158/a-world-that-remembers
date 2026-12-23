"""Round 22. Python 3.9+, raw infinite-plane edge sets, no global phase."""
import csv
import hashlib
import io
import itertools
import json
import re
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZIP = ROOT / "AGY-blind.zip"
FIELDS = "id model suite group control t_max".split()
LAYERS = {"v8": "ab", "v8c": "abc"}
MARK = "## 本地核验协议"
MEMBERS = ["DESIGN.md", "cases.csv", "inputs.json"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()


def h(x, y):
    return x, y, "h"


def n(x, y):
    return x, y, "n"


def incident(x, y):
    return h(x-1, y), h(x, y), n(x, y-1), n(x, y)


def faces(e):
    x, y, orient = e
    return (x, y), ((x, y-1) if orient == "h" else (x-1, y))


def odd(s):
    out = set()
    for e in s:
        out.symmetric_difference_update(faces(e))
    return out


def evaluate(a, d=None):
    """p_s and direct bit determine each path vote. No star/state decomposition."""
    p = odd(a)
    q = set() if d is None else odd(d)
    possible = set(a) if d is None else a | d
    # Outside these edges both direct reads and all incident parities vanish.
    for i, j in p | q:
        possible.update((h(i, j), n(i, j), h(i, j+1), n(i+1, j)))
    read, ties = set(), set()
    for edge in possible:
        f, k = faces(edge)
        x = edge in a
        if d is None:
            value = x ^ (f in p and k in p)
        else:
            y = edge in d
            votes = x + (x ^ (f in p)) + (x ^ (k in p))
            votes += y + (y ^ (f in q)) + (y ^ (k in q))
            if votes == 3:
                ties.add(edge)
            value = votes >= 4
        if value:
            read.add(edge)
    # A nonzero vertex requires at least one corrected horizontal edge.
    vertices = set()
    for i, j, orient in read:
        if orient == "h":
            vertices.update(((i, j), (i+1, j)))
    active = set()
    for v in vertices:
        left, right, down, up = (e in read for e in incident(*v))
        if left ^ right ^ (right and (down ^ up)):
            active.add(v)
    g = set()
    for i, j in active:
        for x, y, orient in incident(i, j):
            end = (x+1, y) if orient == "h" else (x, y+1)
            if ((x, y) in active) != (end in active):
                g.add((x, y, orient))
    return g, read, ties


def forward(state):
    a, b = state[:2]
    g, read, ties = evaluate(a, None if len(state) == 2 else b ^ state[2])
    nxt = (g ^ b, a)
    if len(state) == 3:
        nxt += (state[2] ^ g,)
    return nxt, read, ties


def inverse(out):
    u, v = out[:2]
    if len(out) == 2:
        return v, u ^ evaluate(v)[0]
    w = out[2]
    g = evaluate(v, u ^ w)[0]
    return v, u ^ g, w ^ g


def frame_hash(state):
    return digest("".join(f"{s},{x},{y},{k}\n" for s, layer in zip("abc", state)
                          for x, y, k in sorted(layer)).encode("utf-8"))


# Preparation and prediction only. No call from either transition.
def star(x, y):
    return set(incident(x, y))


def packets(items):
    a, b = set(), set()
    for x, y, direction in items:
        a ^= star(x, y)
        b ^= star(x-direction, y)
    return a, b


def gate(A, B, sides=(-1, 1), t=0, labels=(1, 2, 5, 6)):
    items = [(i+t, 0, 1) for i, flag in [(0, A), (-12, B)] if flag]
    items.extend((i-t, y, -1) for y in sides for i in labels)
    return packets(items)


JH = (h(-1, 0), h(0, 0))
JN = (n(0, -1), n(0, 0))
HH = (h(0, 0), h(0, 1))
NN = (n(0, 0), n(1, 0))
MIX = (n(-1, 0), h(0, 1))
BASE = {"vac": (set(), set()), "s0": (star(0, 0), set()), "s1": (star(0, 1), set()),
        "pair": packets([(0, 1, -1), (0, 0, 1)]), "ab": gate(1, 1)}
TABLE = {
    "west": [2, 6, 10, 16, 24], "east": [2, 8, 16, 22, 26],
    "Jn": [2, 10, 18, 26, 34], "Jh": [2]*5, "hh": [2, 10, 20, 30, 34],
    "nn": [2]*5, "h0": [2, 8, 18, 24, 26], "h1": [2, 8, 16, 22, 26],
    "h2": [2, 8, 14, 20, 26], "n": [2]*5, "far": [2]*5,
}


def pairs():
    for x, label in enumerate(("west", "east")):
        for y in (0, -1):
            yield label, (h(0, 0), n(x, y))
    yield "hh", HH
    yield "nn", NN
    yield "Jn", JN
    yield "Jh", JH
    for kind, left, right in [
        ("h", [h(0, 1), n(0, 0), n(1, 0)], [h(0, -1), n(0, -1), n(1, -1)]),
        ("n", [n(-1, 0), h(-1, 1), h(-1, 0)], [n(1, 0), h(0, 1), h(0, 0)])]:
        for i, j in itertools.product(range(3), repeat=2):
            if i == j and i:
                continue
            yield ("n" if kind == "n" else "h"+str(int(i > 0)+int(j > 0))), (left[i], right[j])
    yield "far", (h(0, 0), n(8, -5))


def build():
    rows, inputs, names = [], [], {}

    def add(name, suite, group, model, initial, end, control="", wounds=(), probes=()):
        layers = LAYERS[model]
        if model == "v8c" and len(initial) == 2:
            a, b = initial
            initial = a, b, a ^ b
        key = f"R{len(rows)+1:03d}"
        if name in names:
            raise ValueError(name)
        names[name] = key
        rows.append(dict(zip(FIELDS, [key, model, suite, group, names.get(control, ""), end])))
        inputs.append(dict(id=key, model=model,
                           initial={s: sorted(z) for s, z in zip(layers, initial)},
                           events=[[0, s, *e] for s, e in wounds],
                           probes=[list(p) for p in sorted(set(probes))]))

    memory = [(t, *h(0, 0)) for t in range(34)] + [(t, *n(0, 0)) for t in (32, 33)]
    memory += [(33, *h(i, 0)) for i in (33, 34)]
    for m, bg in enumerate(("vac", "s0")):
        add("m"+str(m), "T1", "G01", "v8", BASE[bg], 33, probes=memory)
    ports = [(t, *h(i, y)) for t, i in [(2, -2), (4, 0), (10, -7), (10, -4)]
             for y in (-1, 1)] + [(t, *h(t, 0)) for t in (2, 4, 10)]
    for a, b in itertools.product((0, 1), repeat=2):
        add(f"g{a}{b}", "T1", "G02", "v8", gate(a, b), 12, probes=ports)
    add("side", "T1", "G02", "v8", gate(1, 1, (1,)), 10, probes=ports)
    for bg in ("vac", "s0", "s1"):
        add(bg, "T2", "G03", "v8", BASE[bg], 8)
    active = [("s1", JH), ("s0", NN), ("s0", MIX), ("s0", JH)]
    for j, (_, edges) in enumerate(pairs()):
        add(f"p{j}", "T2", "G04", "v8", BASE["vac"], 8, "vac", [("a", e) for e in edges])
    for j, (bg, edges) in enumerate(active):
        add(f"act{j}", "T2", "G05", "v8", BASE[bg], 8, bg, [("a", e) for e in edges])

    add("pair", "T3", "G06", "v8", BASE["pair"], 12)
    for bg in ("pair", "ab"):
        add("c"+bg, "T3", "G06", "v8c", BASE[bg], 12, probes=ports if bg == "ab" else ())
    # Deliberate off-code words. The two vote triples disagree at the origin.
    for i in range(6):
        near = [set(), set(), set()]
        near[i % 3] = star(0, 0)
        if i >= 3:
            near[0] ^= {h(3, i-4)}
            near[1] ^= {n(-3, 0)}
            near[2] ^= star(3, i-4)
        add(f"arb{i}", "T3", "G07", "v8c", tuple(near), 6,
            probes=[(0, *e) for e in incident(0, 0)])

    for bg in ("vac", "s0", "s1"):
        add("c"+bg, "T4", "G08", "v8c", BASE[bg], 12)
    selected = {}
    for label, edges in pairs():
        if label in ("Jn", "west", "east", "hh", "h0", "h1", "h2"):
            selected.setdefault(label, edges)
    jobs = [("vac", es) for _, es in pairs()] + active
    jobs.extend((bg, es) for bg in ("pair", "ab") for es in selected.values())
    jobs.append(("ab", (h(-7, -1), h(-7, 1))))
    for j, (bg, edges) in enumerate(jobs):
        add(f"d{j}", "T4", "G09", "v8c", BASE[bg], 12, "c"+bg,
            [("a", e) for e in edges], ports if bg == "ab" else ())
    for bg in ("vac", "pair", "ab"):
        for layers in ("ab", "ac", "bc", "cc"):
            es = JN if layers == "cc" else (n(0, 0),)*2
            add("cross"+bg+layers, "T4", "G10", "v8c", BASE[bg], 12, "c"+bg,
                list(zip(layers, es)), ports if bg == "ab" else ())

    for j, (bg, ls) in enumerate([("vac", "aaa"), ("s0", "aaa"), ("s0", "ccc"),
                                  ("s0", "abc"), ("pair", "aaa"), ("ab", "aaa")]):
        add(f"tri{j}", "T5", "G11", "v8c", BASE[bg], 8, "c"+bg,
            list(zip(ls, (h(0, 0), *JN))), [(t, *h(0, 0)) for t in range(9)])
    return rows, inputs, names


def pack(rows, inputs):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    csvdata = buf.getvalue().encode()
    (ROOT / "cases.csv").write_bytes(csvdata)
    design, sep, _ = (ROOT / "SPEC.md").read_bytes().partition(MARK.encode())
    if not sep:
        raise ValueError("missing protocol delimiter")
    with zipfile.ZipFile(ZIP, "w") as z:
        for name, data in zip(MEMBERS, (design, csvdata, encode(inputs))):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_STORED)


def audit():
    with zipfile.ZipFile(ZIP) as z:
        if z.namelist() != MEMBERS or z.testzip() or z.comment or any(
                info.extra or info.comment for info in z.infolist()):
            raise ValueError("archive members / CRC")
        design, csvdata, raw = [z.read(name) for name in MEMBERS]
    if design != (ROOT / "SPEC.md").read_bytes().split(MARK.encode())[0]:
        raise ValueError("design prefix")
    if csvdata != (ROOT / "cases.csv").read_bytes():
        raise ValueError("cases.csv")
    spoiler = r"(?i)预期|答案|通过|失效|爆炸|透明|恒为|真值|级联|平票次数|R21|8u|8t|0001|expected|pass|fail|verdict|summary|verification|review|本地核验|[a-f0-9]{64}"
    if re.search(spoiler, (design+csvdata+raw).decode()):
        raise ValueError("spoiler filter")
    reader = csv.DictReader(io.StringIO(csvdata.decode()))
    rows, records = list(reader), json.loads(raw)
    good = reader.fieldnames == FIELDS and len(rows) == len(records) > 0
    seen = {}

    def edge(e):
        return len(e) == 3 and all(type(v) is int for v in e[:2]) and e[2] in ("h", "n")

    for i, (row, rec) in enumerate(zip(rows, records), 1):
        key, model, end = row["id"], row["model"], int(row["t_max"])
        good &= set(row) == set(FIELDS) and key == f"R{i:03d}" and end >= 0
        good &= bool(re.fullmatch("T[1-5]", row["suite"]) and re.fullmatch("G[0-9]{2}", row["group"]))
        good &= set(rec) == {"id", "model", "initial", "events", "probes"}
        good &= rec["id"] == key and rec["model"] == model and set(rec["initial"]) == set(LAYERS[model])
        for layer in rec["initial"].values():
            good &= all(edge(e) for e in layer) and len(layer) == len(set(map(tuple, layer)))
        for t, layer, *e in rec["events"]:
            good &= type(t) is int and 0 <= t <= end and layer in list(LAYERS[model]) and edge(e)
        for t, *e in rec["probes"]:
            good &= type(t) is int and 0 <= t <= end and edge(e)
        if row["control"]:
            ctrl, stop = seen[row["control"]]
            good &= ctrl["initial"] == rec["initial"] and not ctrl["events"] and stop >= end
        seen[key] = rec, end
    if not good:
        raise ValueError("input schema")
    return dict(members=MEMBERS, cases=len(rows), fields=FIELDS, crc_checked=True,
                frames=sum(int(row["t_max"])+1 for row in rows),
                design_prefix_exact=True, input_schema_checked=True, control_checked=True,
                neutral_indices=True, spoiler_filter_checked=True, zero_spoiler_self_check=True,
                design_sha256=digest(design), zip_sha256=digest(ZIP.read_bytes()))


# Independent replay. Physical edge is (axis, i, j), 0=east, 1=north.
# Nothing from the generator, primary simulation or its outputs is an input here.
def replay_zip(path):
    with zipfile.ZipFile(path) as z:
        rows = list(csv.DictReader(io.StringIO(z.read("cases.csv").decode())))
        data = {obj["id"]: obj for obj in json.loads(z.read("inputs.json"))}

    def local(e):
        i, j, direction = e
        return int(direction == "n"), i, j

    def export(e):
        axis, i, j = e
        return i, j, "hn"[axis]

    def around(s):
        counts = {e: 1 for e in s}
        touched = set()
        for axis, i, j in s:
            touched.add((i, j))
            touched.add((i-axis, j-1+axis))
        parity = set()
        for i, j in touched:
            ring = [(1, i, j), (0, i, j+1), (1, i+1, j), (0, i, j)]
            values = [int(e in s) for e in ring]
            if sum(values) in (1, 3):
                parity.add((i, j))
            for k, edge in enumerate(ring):
                if values[k-3] ^ values[k-2] ^ values[k-1]:
                    counts[edge] = counts.get(edge, 0)+1
        return counts, parity

    def operator(first, second):
        counts, _ = around(first)
        if second is not None:
            for e, v in around(second)[0].items():
                counts[e] = counts.get(e, 0)+v
        threshold = 2 if second is None else 4
        tie = {e for e, v in counts.items() if v == 3} if second is not None else set()
        reads = {e for e, v in counts.items() if v >= threshold}
        vertices = set()
        for axis, i, j in reads:
            vertices.add((i, j))
            vertices.add((i+1-axis, j+axis))
        mask = set()
        for i, j in vertices:
            l, r, u, down = (0, i-1, j), (0, i, j), (1, i, j), (1, i, j-1)
            bit = l in reads
            if (u in reads) == (down in reads):
                bit ^= r in reads
            if bit:
                mask ^= {l, r, u, down}
        return mask, reads, tie

    output, histories = {}, {}
    for row in rows:
        key = row["id"]
        obj = data[key]
        three = obj["model"] == "v8c"
        letters = "abc" if three else "ab"
        state = {s: set(map(local, obj["initial"][s])) for s in letters}
        histories[key] = []
        for t in range(int(row["t_max"])+1):
            for at, s, *raw in obj["events"]:
                if at == t:
                    state[s] = state[s] ^ {local(raw)}
            histories[key].append(state.copy())
            hasher = hashlib.sha256()
            for s in letters:
                for i, j, direction in sorted(map(export, state[s])):
                    hasher.update(("%s,%d,%d,%s\n" % (s, i, j, direction)).encode("ascii"))
            a, b = state["a"], state["b"]
            g, read, ties = operator(a, b ^ state["c"] if three else None)
            pts = [(tuple(e), int(local(e) in a), int(local(e) in read))
                   for at, *e in obj["probes"] if at == t]
            dist = None
            if row["control"]:
                other = histories[row["control"]][t]
                dist = sum(len(state[s] ^ other[s]) for s in letters)
            nxt = {"a": b ^ g, "b": a}
            if three:
                nxt["c"] = state["c"] ^ g
            back = operator(nxt["b"], nxt["c"] ^ nxt["a"] if three else None)[0]
            restored = {"a": nxt["b"], "b": nxt["a"] ^ back}
            if three:
                restored["c"] = nxt["c"] ^ back
            output[key, t] = (hasher.hexdigest(), sorted(map(export, ties)), pts, dist,
                              [sorted(around(state[s])[1]) for s in letters], restored == state,
                              set(map(export, read)))
            state = nxt
    return output


class Checks:
    def __init__(self):
        self.counts = Counter()
        self.failures = []

    def __call__(self, label, condition, where):
        self.counts[label] += 1
        if not condition:
            self.failures.append({"check": label, "where": where})


def simulate(rows, inputs, check):
    archive, states, reads, lines = {}, {}, {}, []
    for row, obj in zip(rows, inputs):
        key, ctrl = row["id"], row["control"]
        layers = LAYERS[row["model"]]
        state = tuple(set(map(tuple, obj["initial"][s])) for s in layers)
        history, frames = [], []
        states[key] = history
        archive[key] = dict(row, **{"input": obj, "frames": frames})
        for t in range(row["t_max"]+1):
            where = f"{key}/{t}"
            events = {s: set() for s in layers}
            for at, layer, *e in obj["events"]:
                if at == t:
                    events[layer] ^= {tuple(e)}
            state = tuple(z ^ events[s] for s, z in zip(layers, state))
            history.append(state)
            nxt, read, ties = forward(state)
            reads[key, t] = read
            check("all.inverse", inverse(nxt) == state, where)
            p = [sorted(odd(z)) for z in state]
            check("all.faces", [sorted(odd(z)) for z in nxt[:2]] == p[1::-1], where)
            if len(state) == 3:
                check("all.check_invariant", state[0] ^ state[1] ^ state[2] ==
                      nxt[0] ^ nxt[1] ^ nxt[2] and odd(nxt[2]) == set(p[2]), where)
            if not obj["events"] and row["group"] != "G07":
                check("all.clean", not any(p) and (len(state) == 2 or
                      state[2] == state[0] ^ state[1]), where)
            pts = [(tuple(e), int(tuple(e) in state[0]), int(tuple(e) in read))
                   for at, *e in obj["probes"] if at == t]
            diffs = None if not ctrl else [len(u ^ v) for u, v in zip(state, states[ctrl][t])]
            sha = frame_hash(state)
            frames.append(dict(t=t, sha256=sha, ones=list(map(len, state)), odd_faces=p,
                               delta=diffs, d_H=None if diffs is None else sum(diffs),
                               probes=pts, ties=sorted(ties)))
            lines.append(f"{sha}  {where}\n")
            state = nxt
    (ROOT / "frames.sha256").write_bytes("".join(lines).encode())
    return archive, states, reads


def compare(archive, reads, check):
    replay = replay_zip(ZIP)
    count = sum(len(rec["frames"]) for rec in archive.values())
    check("replay.length", len(replay) == count, "zip")
    for key, rec in archive.items():
        for f in rec["frames"]:
            t = f["t"]
            independent = replay[key, t]
            primary = (f["sha256"], f["ties"], f["probes"], f["d_H"], f["odd_faces"],
                       True, reads[key, t])
            for field, p, q in zip(("hash", "ties", "ports", "distance", "faces", "inverse", "reads"),
                                   primary, independent):
                check("replay."+field, p == q, f"{key}/{t}")
    index = (ROOT / "frames.sha256").read_bytes()
    expected = "".join("%s  %s/%d\n" % (v[0], k, t) for (k, t), v in replay.items())
    check("replay.file", index == expected.encode(), "frames.sha256")


def verify(rows, archive, states, reads, names, check):
    def hist(name):
        return states[names[name]]

    def frames(name):
        return archive[names[name]]["frames"]

    def distances(key):
        return [f["d_H"] for f in archive[key]["frames"]]

    obs = {}
    memory = []
    for t, (zero, one) in enumerate(zip(hist("m0"), hist("m1"))):
        distance = sum(len(s ^ z) for s, z in zip(zero, one))
        memory.append(distance)
        check("T1.memory", distance == 8*t+4 and h(0, 0) in one[0] and not any(zero), t)
    for m in (0, 1):
        track = hist(f"m{m}")
        check("T1.ends", [int(n(0, 0) in track[t][0]) for t in (32, 33)] == [m, 0]
              and int(h(33, 0) in track[33][0]) == m and h(34, 0) not in track[33][0], m)

    outputs, side = {}, {}
    tags = {"00": (1, 2, 5, 6), "01": (2, 6), "10": (2, 6), "11": (2, 3, 5, 6)}

    def middle(s):
        return {e for e in s if e[1:] == (0, "h")}

    for bits, labels in tags.items():
        a, b = map(int, bits)
        track = hist("g"+bits)
        for t, state in enumerate(track):
            ideal = gate(a, b, sides=(), t=t)
            check("T1.middle", all(middle(s) == middle(i) for s, i in zip(state, ideal)), [bits, t])
        for t, x in [(2, -2), (4, 0)]:
            field = track[t][0]
            check("T1.repeat", int(h(t, 0) in field) == a and
                  all(int(h(x, y) in field) == 1-a for y in (-1, 1)), [bits, t])
        outputs[bits] = [int(h(-7, y) in track[10][0]) for y in (-1, 1)]
        check("T1.and", outputs[bits] == [a*b]*2 and
              all(h(-4, y) in track[10][0] for y in (-1, 1)), bits)
        for t in (10, 11, 12):
            check("T1.full_out", track[t] == gate(a, b, t=t, labels=labels), [bits, t])
    for t in (2, 4, 10):
        test, normal = hist("side")[t], hist("g11")[t]
        side[str(t)] = dict(front=int(h(t, 0) in test[0]),
                            middle_horizontal_diff=[sorted(middle(s) ^ middle(z))
                                                    for s, z in zip(test, normal)])
    obs["T1"] = dict(memory_distance=memory, outputs=outputs, one_side=side)

    # Table and residual checks, including translation class uniqueness.
    classes = defaultdict(list)
    shapes, curves = set(), {}
    for j, (kind, edges) in enumerate(pairs()):
        key = names[f"p{j}"]
        shape = tuple(sorted((i-min(e[0] for e in edges), y-min(e[1] for e in edges), dr)
                             for i, y, dr in edges))
        shapes.add(shape)
        classes[kind].append(key)
        curve = distances(key)
        check("T2.initial_table", curve[:5] == TABLE[kind], key)
        if kind in curves:
            check("T2.class", curves[kind] == curve, key)
        curves[kind] = curve
        if kind in ("west", "east", "hh", "nn"):
            expect = set(edges)
        elif kind in ("Jn", "Jh"):
            expect = set(JH if kind == "Jn" else JN)
        elif kind == "far":
            expect = set()
        else:
            expect = {n(0, 0) if kind == "n" else h(0, 0)}
        check("T2.residual", reads[key, 0] == expect, key)
        injury = set(edges)
        for t, (raw, _) in enumerate(states[key]):
            if kind in ("Jh", "nn", "n", "far"):
                ok = curve[t] == 2
            elif kind == "Jn":
                ok = curve[t] == 8*t+2
            elif kind == "hh":
                ok = all(n(i, 1) in raw for i in range(1-t, 1)) and curve[t] >= 2*t
            else:
                # Recover only the error-free vertical witness edges for the
                # lower bound. No such removal is made in distance or evolution.
                vertical = raw ^ injury
                ok = all((n(i, 0) in vertical) == (step % 2 == 0)
                         for step, i in enumerate(range(t, 0, -2)))
            check("T2.window", ok, [key, t])
            injury = set() if injury else set(edges)
        if TABLE[kind][-1] != 2:
            check("T2.growth_sample", curve[-1] > curve[0], key)
    check("T2.coverage", len(shapes) == 23 and [len(classes[k]) for k in TABLE]
          == [2, 2, 1, 1, 1, 1, 1, 4, 2, 7, 1], "classes")
    active = []
    for j in range(4):
        values = distances(names[f"act{j}"])
        expected = ([2]+[8*t-2 for t in range(1, 9)] if j == 0 else
                    [2, 6]+[8*t-4 for t in range(2, 9)] if j < 3 else [2]*9)
        check("T2.active", values == expected, j)
        active.append(values)
    check("T2.same_state", hist("act3") == states[classes["Jn"][0]], "double origin")
    obs["T2"] = dict(classes=dict(classes), curves=curves, activations=active)

    for old, new in (("pair", "cpair"), ("g11", "cab")):
        for t, (ab, abc) in enumerate(zip(hist(old), hist(new))):
            a, b, c = abc
            check("T3.model", (a, b) == ab and c == a ^ b and not odd(a) and not odd(b), [new, t])
    arb = {}
    for i in range(6):
        name = f"arb{i}"
        a, b, c = hist(name)[0]
        counts = [len(f["ties"]) for f in frames(name)]
        arb[names[name]] = counts
        check("T3.illegal", bool(odd(a) or odd(b) or (a ^ b ^ c)), name)
        check("T3.tie", h(0, 0) in frames(name)[0]["ties"] and h(0, 0) not in reads[names[name], 0], name)
    obs["T3"] = dict(arbitrary_ties=arb, tie_total=sum(map(sum, arb.values())))

    gate_ports, triples, witnesses = {}, {}, []
    for r in rows:
        key, ctrl = r["id"], r["control"]
        if r["suite"] == "T4" and ctrl:
            events = archive[key]["input"]["events"]
            diff = tuple({tuple(e) for _, layer, *e in events if layer == s} for s in "abc")
            for t, (state, clean) in enumerate(zip(states[key], states[ctrl])):
                actual = tuple(s ^ z for s, z in zip(state, clean))
                check("T4.distance", archive[key]["frames"][t]["d_H"] == 2, [key, t])
                check("T4.location", actual == diff, [key, t])
                check("T4.read", reads[key, t] == clean[0], [key, t])
                diff = diff[1], diff[0], diff[2]
            if ctrl == names["cab"]:
                raw = [int(h(-7, y) in states[key][10][0]) for y in (-1, 1)]
                rho = [int(h(-7, y) in reads[key, 10]) for y in (-1, 1)]
                gate_ports[key] = dict(raw=raw, rho=rho)
                check("T4.gate", rho == [1, 1], key)
        if r["suite"] == "T5":
            curve = distances(key)
            zero = archive[key]["frames"][0]
            lost = set(zero["ties"]) & states[ctrl][0][0]
            mismatch = reads[key, 0] ^ states[ctrl][0][0]
            triples[key] = dict(d_H=curve, first_ties=zero["ties"], lost_ones=sorted(lost),
                                first_read_diff=sorted(mismatch))
            check("T5.initial", curve[0] == 3 and not (set(zero["ties"]) & reads[key, 0]), key)
            if lost and lost == mismatch and curve[1] > 3:
                witnesses.append(key)
    check("T5.boundary", names["tri1"] in witnesses and len(triples) >= 3, "first step")
    obs["T4"] = dict(gate_ports=gate_ports, pairs=check.counts["T4.distance"]//13)
    obs["T5"] = dict(curves=triples, witnesses=witnesses)
    return obs


def line(values):
    return ", ".join(map(str, values))


def review(v, observations, names):
    a, b, c, d, e = (observations["T"+str(k)] for k in range(1, 6))
    counts = v["checks"]
    text = [
        "# Round 22 · 原始边位实测与盲包复核", "",
        f"**{v['status']}**。基线 main @ 7562ee7，atom-stage4b。"
        f"本地共 {v['case_count']} 条轨道、{v['frame_count']} 帧，包含干净对照，跨组引用不重复计数。"
        f"独立实现直接读取盲包，逐帧摘要差异 {v['hash_mismatches']}，"
        f"主实现逆推失败 {v['inverse_failures']}，全部判据失败 {len(v['failures'])} 项。"
        "这是本地双实现复核，AGY 外部盲审尚未进行。", "",
        "| 组 | 轨道 | 帧 | 判据 |", "|---|---:|---:|---|"]
    for suite, row in v["suites"].items():
        text.append(f"| {suite} | {row['cases']} | {row['frames']} | {row['status']} |")
    if v["failures"]:
        text.extend(["", "存在未通过的核验，以下按原始记录列示，分歧见 verification.json。",
                     str(v["failures"][:5])])
        return "\n".join(text)
    text.extend([
        "", "## T1 · 固定位与镜像探针", "",
        "m=0、1 在 t=0…33 的 a[h(0,0)] 各自保持初值，双层距离为 8t+4，"
        f"从 4 增至 {a['memory_distance'][-1]}。m=1 的 a[n(0,0)] 在 t=32、33 为 1、0，"
        "末帧 a[h(33,0)]、a[h(34,0)] 为 1、0。这是扩张场的固定读口，未得到有限静止寄存器。",
        "", "按 00、01、10、11 排列，t=2 的 h(−2,±1) 与 t=4 的 h(0,±1) 两侧均读出 1100。"
        "中排两层横边逐帧与自由控制相同。t=10 两侧 h(−7,±1) 均为 0001，h(−4,±1) 均为 1111。"
        "四支 t=10…12 的完整 a、b 都与预置出射标签的自由解相同，含公共竖边。"
        "11 支外排标签为 {2,3,5,6}，伴随标签仍在。", "",
        f"删去下排探针的 11 支（{names['side']}）与镜像 11 支对照。只统计 y=0 横边，避开外排直接改变的共享竖边。", "",
        "| t | 原始 a[h(t,0)] | 中排 a 横边差数 | 中排 b 横边差数 |", "|---|---:|---:|---:|"])
    for t, rec in a["one_side"].items():
        da, db = map(len, rec["middle_horizontal_diff"])
        text.append(f"| {t} | {rec['front']} | {da} | {db} |")
    text.extend(["", "三个时刻前沿读口均为 1，但中排至少一层横边受扰。t=4 只看当前 a 会漏掉 b 中的差异。"
                 "每条差边的位置见 summary.json 的 observations.T1。",
        "", "## T2 · 同层双伤", "",
        "按平移去重得到 6 个共面、2 个方环、14 个单连接构型，另加 1 个远隔。"
        "复核残差与 R21 B 前五帧表全部一致。下表给出各类全部九帧的原始双层距离。", "",
        "| 类别 | 轨道 ID | d_H，u=0…8 |", "|---|---|---|"])
    for kind in TABLE:
        text.append(f"| {kind} | {line(b['classes'][kind])} | {line(b['curves'][kind])} |")
    text.extend(["", "west、east 为共西端、共东端，hh、nn 为同面相对边。h0…h2 为单横连接的竖伤数分组，n 为单竖连接。"
                 "恒 2 及 Jn 的 8u+2 在窗口内逐帧吻合。其余增长类检查了原始竖边上的线性下界见证，有限帧不能单独推出渐近阶。", "",
                 "| 非空初态与伤边 | d_H，u=0…8 |", "|---|---|"])
    for label, values in zip(("S(0,1) + Jh", "S(0,0) + nn", "S(0,0) + n(−1,0),h(0,1)",
                              "S(0,0) + Jh"), b["activations"]):
        text.append(f"| {label} | {line(values)} |")
    text.extend(["", "首例从 u=1 起为 8u−2，中间两例从 u=2 起为 8u−4。"
                 "末例与真空加 Jn 的受伤原始双层态在初份及后续八份完全相同，相对各自干净组的距离却分别为 2 与 8u+2。",
                 "", "## T3 · 干净投影与平票逆推", "",
                 f"级联 11 和 R20 双包散射共 {counts['T3.model']} 帧，v8c 的 a、b 与 v8 全位相同，且 c=a⊕b。"
                 f"六条 C+ 外初态各自命中平票，42 帧记录 {c['tie_total']} 次。"
                 f"全套 v8c 正向共 {v['tie_total']} 次平票，按轨道、份、边去重，不计逆推。"
                 "两套实现均在每一份含末份做无新事件往返。", "",
                 "## T4 · 两位伤", "",
                 f"{d['pairs']} 个配对、{counts['T4.distance']} 个伤后帧的三层原始距离均为 2，"
                 "差边精确按 (Δb,Δa,Δc) 更新，六票复核全集等于干净 a。"
                 "包含真空全部近邻及远隔、单星、散射、级联，同边跨层和纯 c 伤。"
                 f"级联 {len(d['gate_ports'])} 组在 t=10 的两侧复核读数均为 1。"])
    for key, val in d["gate_ports"].items():
        if val["raw"] != val["rho"]:
            text.append(f"{key} 在 t=0 直接翻两侧 a[h(−7,±1)]，t=10 原始值为 {val['raw']}，复核为 {val['rho']}。")
    text.extend(["", "## T5 · 三位伤边界", "",
                 "下表均在 t=0 翻 h(0,0)、n(0,−1)、n(0,0)，层串依序对应三条边。"
                 "误读列只列出首份干净为 1、伤后平票归零的边。", "",
                 "| ID | 背景 | 层串 | 首份误读 | d_H，u=0…8 |", "|---|---|---|---|---|"])
    for (key, rec), bg, layers in zip(e["curves"].items(), ("真空", "S(0,0)", "S(0,0)", "S(0,0)", "散射", "级联"),
                                     ("aaa", "aaa", "ccc", "abc", "aaa", "aaa")):
        missing = line([f"{k}({i},{j})" for i, j, k in rec["lost_ones"]]) or "无"
        text.append(f"| {key} | {bg} | {layers} | {missing} | {line(rec['d_H'])} |")
    witness = names["tri1"]
    text.extend(["", f"以 {witness} 为例，干净 h(0,0) 为 1。a 的直读及上下绕读各损一票，"
                 "d=b⊕c 的三票仍为 1，三三平票使 ρ_h 变为 0。"
                 f"首步三层距离从 3 增至 {e['curves'][witness]['d_H'][1]}。"
                 "T5 通过指真实失效得到复现。不能据短轨道断言所有三伤都发散。",
                 "", "## 范围与复现", "",
                 "本轮受检预测未见与 R21 矛盾之处。上述三伤超出其两位保证。"
                 "两模型边中点 L1 半径均为 2，共享逻辑边每格 20 条。v8 与 v8c 各自的演化和前份为 4+4、6+6 位，"
                 "另加 40 位标志合计 48、52 位/格，未计仲裁。按一致逻辑份求值，未模拟有噪握手。"
                 "置位数不代表守恒能量，双伤透明仍保留原伤。无持续补给、环绕或裁剪。", "",
                 "见 [SPEC.md](SPEC.md) 的重建及校验命令。summary.json 中的 probes 依次为边、原始 a、复核值，"
                 "ones、odd_faces、delta 按模型层序列出。verification.json 记录计数、分歧和包审计。", "",
                 "## 给 Gemini 的下一步建议", "",
                 "仅交付 AGY-blind.zip。独立结果返回后先核对全帧摘要，再检查同态双对照、非镜像中排、平票坐标与受伤读口。"
                 "下一轮可单独检验握手标志或前份受损，避免外推当前演化层的两位证明。"])
    return "\n".join(text)


def main():
    start = time.perf_counter()
    rows, inputs, names = build()
    pack(rows, inputs)
    audit_info = audit()
    check = Checks()
    archive, states, reads = simulate(rows, inputs, check)
    compare(archive, reads, check)
    observations = verify(rows, archive, states, reads, names, check)
    frames = sum(r["t_max"]+1 for r in rows)
    counts = Counter(f["check"] for f in check.failures)
    suites = {}
    for k in range(1, 6):
        suite = "T"+str(k)
        selected = [r for r in rows if r["suite"] == suite]
        suites[suite] = dict(cases=len(selected), frames=sum(r["t_max"]+1 for r in selected),
                             status="FAIL" if any(s.startswith(suite+".") for s in counts) else "PASS")
    meta = dict(case_count=len(rows), frame_count=frames, suites=suites)
    summary = dict(meta, trajectories=archive, observations=observations, local_ids=names)
    ties = sum(len(f["ties"]) for r in archive.values() for f in r["frames"])
    v = dict(meta, status="R22_FAIL" if check.failures else "R22_PASS",
             checks=check.counts, failures=check.failures, tie_total=ties,
             tie_total_T3=observations["T3"]["tie_total"], archive=audit_info,
             inverse_failures=counts["all.inverse"], hash_mismatches=counts["replay.hash"],
             replay_failures=sum(n for key, n in counts.items() if key.startswith("replay.")),
             cases_sha256=digest((ROOT/"cases.csv").read_bytes()),
             frames_sha256=digest((ROOT/"frames.sha256").read_bytes()))
    (ROOT/"summary.json").write_bytes(encode(summary))
    (ROOT/"verification.json").write_bytes(encode(v))
    (ROOT/"REVIEW.md").write_bytes((review(v, observations, names)+"\n").encode())
    files = ["SPEC.md", "experiment.py", "cases.csv", "frames.sha256", "summary.json",
             "verification.json", "REVIEW.md", "AGY-blind.zip"]
    sums = "".join(f"{digest((ROOT/file).read_bytes())}  {file}\n" for file in sorted(files))
    (ROOT/"SHA256SUMS.txt").write_bytes(sums.encode())
    print(v["status"], len(rows), frames, "frames", round(time.perf_counter()-start, 3), "s")
    if check.failures:
        print(check.failures[:12])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
