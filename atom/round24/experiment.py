"""Round 24. Python 3.9+, raw infinite-plane edge sets, no global phase."""
import csv
import hashlib
import io
import json
import re
import time
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZIP = ROOT / "AGY-blind.zip"
FIELDS = "id model suite group control t_max".split()
LAYERS = {"v9": "ab", "v9c": "abc"}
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
    # A nonzero term needs L, R, D or Dm. Also include U and Um ends.
    vertices = set()
    for i, j, orient in read:
        if orient == "h":
            vertices.update(((i, j), (i+1, j)))
        else:
            vertices.update(((i, j), (i, j+1), (i+1, j), (i+1, j+1)))
    active = set()
    for i, j in vertices:
        l2, left, right, r2 = (h(k, j) in read for k in (i-2, i-1, i, i+1))
        down, up = n(i, j-1) in read, n(i, j) in read
        dm, um = n(i-1, j-1) in read, n(i-1, j) in read
        center = down and up and not left and not right
        west = dm and um and not l2 and not left
        if (l2 and left and not down) ^ (right and r2) ^ center ^ west:
            active.add((i, j))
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


K = {h(-1, 0), h(1, 0), n(0, -1), n(0, 0), n(1, -1), n(1, 0)}
F, Z = h(-2, 1), n(-1, 0)
EAST, WEST, BOX, CENTER = h(5, 1), h(-6, 1), h(-1, 0), h(0, 1)
PORTS = [EAST, WEST, BOX, CENTER]
WRITE = [BOX, h(0, 0), n(1, 0)]
GAPS = (11, 12, 13, 14)
EMPTY = (set(), set())
MEM = {"vac": EMPTY, "A": (K, set()), "B": (set(), K), "fixed": (K, K)}


def combine(*states):
    out = [set(), set()]
    for state in states:
        for dest, layer in zip(out, state):
            dest ^= layer
    return tuple(out)


def p(i, direction=1):
    return packets([(i, 1, direction)])


def pair(i, direction=1):
    return packets([(i, 1, direction), (-i, -1, -direction)])


def sample(times, edges):
    return [(t, *e) for t in times for e in edges]


def build():
    rows, inputs, names, initials = [], [], {}, {}

    def add(name, suite, group, initial, end, probes=(), model="v9", control="", at=0, wounds=()):
        if model == "v9c" and len(initial) == 2:
            a, b = initial
            initial = a, b, a ^ b
        key = f"R{len(rows)+1:03d}"
        if name in names or bool(control) != bool(wounds):
            raise ValueError(name)
        names[name] = key
        initials[name] = initial
        rows.append(dict(zip(FIELDS, [key, model, suite, group, names[control] if control else "", end])))
        inputs.append(dict(id=key, model=model,
                           initial={s: sorted(z) for s, z in zip(LAYERS[model], initial)},
                           events=[[at, s, *edge] for s, edge in wounds],
                           probes=[list(item) for item in sorted(set(probes))]))

    for name, initial in MEM.items():
        add(name, "T1", "G01", initial, 64, sample((0, 1, 2, 63, 64), sorted(K)))
    add("east", "T1", "G02", p(-3), 32)
    add("west", "T1", "G02", p(3, -1), 32)

    for name in ("vac", "A", "B"):
        add("read_"+name, "T2", "G03", combine(p(-3), MEM[name]), 16,
            sample(range(17), PORTS))
    for gap in GAPS:
        late = p(-3-gap)
        for sub, initial in [("empty", combine(p(-3), late)),
                             ("both", combine(MEM["A"], p(-3), late)),
                             ("late", combine(MEM["A"], late))]:
            add(f"{sub}_{gap}", "T2", "G04", initial, 24, sample(range(25), PORTS+[h(-9, 1)]))

    for name, initial, stop in [
            ("write", pair(-2), 16), ("top", p(-2), 12),
            ("bottom", packets([(2, -1, -1)]), 12),
            ("erase", combine(pair(3, -1), MEM["A"]), 12)]:
        add(name, "T3", "G05", initial, stop, sample(range(stop+1), WRITE))
    for name in ("vac", "A", "read_A", "write", "erase"):
        add("c_"+name, "T4", "G06", initials[name], 12,
            sample((2, 3, 4, 5, 6, 8, 10), PORTS+WRITE), "v9c")
    for i in range(6):
        raw = [set(), set(), set()]
        raw[i % 3] = star(0, 0)
        if i >= 3:
            raw[0] ^= {h(4, 0), h(5, 0)}
            raw[1] ^= {n(-3, 1)}
            raw[2] ^= {n(4, -1), n(4, 0)}
        add(f"arb{i}", "T4", "G07", tuple(raw), 6, sample([0], incident(0, 0)), "v9c")

    def inject(name, ctrl, at, ls, edges):
        count = len(ls)
        if len(edges) != count or len(set(zip(ls, edges))) != count:
            raise ValueError(name)
        stop = 8 if count == 3 else 12
        probes = sample((at,), edges) + sample((2, 3, 5, 6, 8), PORTS+WRITE+[F, Z])
        add(name, "T5" if count == 3 else "T4", {1:"G08", 2:"G09", 3:"G10"}[count],
            initials[ctrl], stop, probes, "v9" if count == 1 else "v9c", ctrl, at, list(zip(ls, edges)))

    up, down = n(0, 0), n(0, -1)
    singles = [
        ("A", 0, "a", BOX), ("A", 0, "a", up), ("A", 1, "b", down),
        ("read_A", 0, "a", F), ("read_A", 0, "a", Z),
        ("read_A", 2, "a", F), ("read_A", 2, "a", Z), ("read_A", 2, "a", up),
        ("read_A", 8, "a", WEST), ("read_vac", 8, "a", EAST),
        ("write", 2, "a", up), ("write", 2, "a", down), ("write", 2, "a", BOX),
        ("write", 3, "a", n(1, 0)), ("erase", 3, "b", BOX), ("erase", 3, "a", down)]
    for i, (bg, t, ls, edge) in enumerate(singles):
        inject(f"s{i}", bg, t, ls, (edge,))
    doubles = [
        ("read_A", 0, "aa", (F, Z)), ("read_A", 2, "aa", (F, Z)),
        ("read_A", 2, "aa", (F, up)), ("read_A", 2, "bb", (F, Z)),
        ("A", 0, "aa", (BOX, up)), ("A", 0, "aa", (up, down)),
        ("A", 0, "aa", (BOX, h(1, 0))), ("A", 1, "bb", (up, down)),
        ("write", 0, "aa", (up, down)), ("write", 2, "aa", (up, down)),
        ("write", 2, "aa", (BOX, up)), ("write", 3, "ac", (BOX, n(1, 0))),
        ("read_A", 8, "aa", (EAST, WEST)), ("read_A", 0, "aa", (EAST, WEST)),
        ("read_A", 8, "ac", (WEST, WEST)), ("erase", 3, "aa", (up, down)),
        ("erase", 3, "bc", (BOX, down)), ("vac", 0, "aa", (up, down))]
    for bg, t, edge in [("read_A", 2, F), ("write", 2, up), ("A", 0, BOX)]:
        for ls in ("ab", "ac", "bc", "cc"):
            doubles.append((bg, t, ls, (edge, down if ls == "cc" else edge)))
    for i, (bg, t, ls, es) in enumerate(doubles):
        inject(f"d{i}", "c_"+bg, t, ls, es)
    for i, (bg, t, ls, es) in enumerate([
            ("vac", 0, "aaa", (BOX, up, down)), ("A", 0, "aaa", (BOX, up, down)),
            ("A", 0, "ccc", (BOX, up, down)), ("A", 0, "abc", (BOX, up, down)),
            ("read_A", 2, "aaa", (F, Z, n(-1, 1))),
            ("read_A", 2, "aaa", (up, BOX, h(0, 1))),
            ("write", 2, "aaa", (up, h(-1, 1), h(0, 1)))]):
        inject(f"tri{i}", "c_"+bg, t, ls, es)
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
    spoiler = r"(?i)预期|答案|通过|失效|爆炸|透明|恒为|真值|级联|平票次数|R23|记忆|写入|反射|擦回|相位|无损|驻留|读出|R24_PASS|0001|expected|pass|fail|verdict|summary|verification|review|本地核验|[a-f0-9]{64}"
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
        # Scatter contributions FROM adjacent edge pairs, without a phi stencil.
        # Horizontal pair emits at its two outer endpoints (east can be blocked).
        # A vertical pair with no horizontal edges flips this vertex and its east neighbor.
        flips = set()
        for axis, i, j in reads:
            if (axis, i+1-axis, j+axis) not in reads:
                continue
            if axis == 0:
                flips ^= {(i, j)}
                if (1, i+2, j-1) not in reads:
                    flips ^= {(i+2, j)}
            elif (0, i-1, j+1) not in reads and (0, i, j+1) not in reads:
                flips ^= {(i, j+1), (i+1, j+1)}
        mask = set()
        for i, j in flips:
            mask ^= {(0, i-1, j), (0, i, j), (1, i, j-1), (1, i, j)}
        return mask, reads, tie

    output, histories = {}, {}
    for row in rows:
        key = row["id"]
        obj = data[key]
        three = obj["model"] == "v9c"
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
            if not any(at <= t for at, *_ in obj["events"]) and row["group"] != "G07":
                check("all.clean", not any(p) and (len(state) == 2 or
                      state[2] == state[0] ^ state[1]), where)
            pts = [(tuple(e), int(tuple(e) in state[0]), int(tuple(e) in read))
                   for at, *e in obj["probes"] if at == t]
            diff_edges = None if not ctrl else [sorted(u ^ v) for u, v in zip(state, states[ctrl][t])]
            diffs = None if not ctrl else list(map(len, diff_edges))
            sha = frame_hash(state)
            frames.append(dict(t=t, sha256=sha, ones=list(map(len, state)), odd_faces=p,
                               delta=diffs, diff_edges=diff_edges, d_H=None if diffs is None else sum(diffs),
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


def distance(s, z):
    return sum(len(u ^ v) for u, v in zip(s, z))


def bits(layer, edges):
    return "".join(str(int(e in layer)) for e in edges)


def verify(rows, archive, states, reads, names, check):
    def hist(name):
        return states[names[name]]

    def frames(name):
        return archive[names[name]]["frames"]

    obs = {}
    periods = {}
    for name, initial in MEM.items():
        previous = initial
        track = hist(name)
        for t, state in enumerate(track):
            check("T1.memory", state == previous and (state[0] | state[1]) ==
                  (set() if name == "vac" else K) and not any(frames(name)[t]["odd_faces"]),
                  [name, t])
            previous = previous[::-1]
        period = next((q for q in (1, 2) if track[q] == initial), None)
        check("T1.period", period == (2 if name in ("A", "B") else 1), name)
        periods[name] = period
    for name, direction in (("east", 1), ("west", -1)):
        for t, state in enumerate(hist(name)):
            check("T1.free", state == p((t-3)*direction, direction) and
                  sum(map(len, state)) == 8, [name, t])
            if t >= 2:
                check("T1.not_period_two", state != hist(name)[t-2], [name, t])
    obs["T1"] = dict(periods=periods)

    # The reference packets are built only after the raw trajectories have finished.
    readings, west_hits = {}, {}
    for bg in ("vac", "A", "B"):
        track = hist("read_"+bg)
        readings[bg] = {}
        west_hits[bg] = []
        turn = {"vac": None, "A": 3, "B": 4}[bg]
        for t, (a, b) in enumerate(track):
            if t in (3, 8, 10):
                readings[bg][str(t)] = bits(a, [CENTER, EAST, WEST, BOX])+bits(b, [BOX])
            if t >= 6 and WEST in a:
                west_hits[bg].append(t)
            if turn is None or t < turn:
                signal = p(t-3)
            elif t == turn:
                signal = set(), star(turn-4, 1)
            elif t == turn+1:
                signal = star(turn-4, 1), set()
            else:
                signal = p(2*turn-3-t, -1)
            check("T2.single_full", combine((a, b), signal) == hist(bg)[t], [bg, t])
            if t >= 6:
                check("T2.stripped", combine((a, b), signal) == hist(bg)[t], [bg, t])
    check("T2.fixed_ports", readings == {
        "vac": {"3": "10000", "8": "01000", "10": "00000"},
        "A": {"3": "00001", "8": "00110", "10": "00010"},
        "B": {"3": "10010", "8": "00001", "10": "00101"}}, "port table")
    check("T2.delay", west_hits == {"vac": [], "A":[8, 9], "B":[10, 11]}, "west pulses")
    multi = {}

    def two_west(state, box):
        # Extract candidates from raw north spokes. Require exact equality of
        # both whole layers, including the old positions and all shared edges.
        xs = sorted(i for i, y, dr in state[0] if (y, dr) == (1, "n"))
        if len(xs) != 2 or xs[1]-xs[0] < 3:
            return None
        candidate = packets([(x, 1, -1) for x in xs])
        return xs if combine(state, candidate) == box else None

    for gap in GAPS:
        empty, both, late = (hist(f"{tag}_{gap}") for tag in ("empty", "both", "late"))
        delta, box_delta, mid_diff, west, east, far = [], [], [], [], [], []
        arrivals = [t for t, (a, b) in enumerate(late) if t > gap+5 and WEST in a]
        for t, state in enumerate(both):
            box = hist("A")[t]
            first = hist("read_A")[t] if t <= 16 else combine(box, p(3-t, -1))
            separate = combine(first, late[t], box)
            delta.append(distance(state, separate))
            check("T2.empty_train", empty[t] == combine(p(t-3), p(t-3-gap)), [gap, t])
            if t >= gap+6:
                # Centers from each *isolated* return, without fitting the joint output.
                second_center = (arrivals[0]-5-t) if arrivals else 0
                check("T2.late_return", bool(arrivals) and
                      late[t] == combine(box, p(second_center, -1)), [gap, t])
                residual = combine(state, p(3-t, -1), p(second_center, -1))
                far.append(distance(residual, box))
            box_delta.append(sum(len((u ^ v) & K) for u, v in zip(state, box)))
            mid_diff.append(sum(sum(y == 0 and dr == "h" for x, y, dr in u ^ v)
                                for u, v in zip(state, box)))
            if WEST in state[0]:
                west.append(t)
            if EAST in state[0]:
                east.append(t)
        clean = not any(delta) and bool(far) and not any(far)
        exact = [two_west(state, hist("A")[t]) for t, state in enumerate(both)]
        start = len(both)
        while start > 0 and exact[start-1] is not None:
            if start < len(both) and [i-1 for i in exact[start-1]] != exact[start]:
                break
            start -= 1
        tail = start if len(both)-start >= 3 else None
        # Post-run diagnostic: test the observed phase shift against *all*
        # primary bits, from the first encounter to the last sample.
        timing = None
        if tail is not None:
            meet = (gap+5)//2
            first_in = combine(p(3-meet, -1), p(meet-3-gap), hist("A")[meet])
            check("T2.adjacent", first_in == both[meet] and
                  both[meet][0] == both[meet+1][1] and both[meet][1] == both[meet+1][0],
                  gap)
            timing = dict(encounter=meet, stops=[3, gap+2], first_two_west=tail)
            for t in range(meet+1, 25):
                if t < gap+2:
                    second = p(t-gap-2)
                elif t == gap+2:
                    second = set(), star(-1, 1)
                elif t == gap+3:
                    second = star(-1, 1), set()
                else:
                    second = p(gap+2-t, -1)
                check("T2.shifted_full", combine(hist("A")[t], p(2-t, -1), second)
                      == both[t], [gap, t])
        multi[str(gap)] = dict(ids=[names[f"{tag}_{gap}"] for tag in ("empty", "both", "late")],
            west_raw=west, east_raw=east, late_alone_returns=arrivals, clean_cross_and_return=clean,
            two_west_centers=exact, tail_start=tail, timing=timing,
            distant_west=[t for t, state in enumerate(both) if h(-9, 1) in state[0]],
            encounter_window={str(t):[sorted(z) for z in both[t]] for t in range(7, 12)},
            vs_independent=delta, first_mismatch=next((t for t, z in enumerate(delta) if z), None),
            raw_K_distance=box_delta, middle_h_distance=mid_diff,
            isolated_reference_from=gap+6, isolated_reference_distance=far,
            terminal_edges=[sorted(s) for s in both[-1]])
    successful = [gap for gap, v in multi.items() if v["clean_cross_and_return"]]
    returns = [g for g, v in multi.items() if v["tail_start"] is not None]
    check("T2.return_exists", bool(returns), "full two-packet return with intact memory")
    check("T2.observed_gaps", returns == ["11", "13"] and not successful and
          all(not any(item["raw_K_distance"]) for item in multi.values()), "observed repeat-read outcomes")
    obs["T2"] = dict(single=readings, west_hits=west_hits, gaps=multi,
                     unshifted_gaps=successful, two_west_gaps=returns)

    write, erase = hist("write"), hist("erase")
    write_ports, erase_ports, shared = {}, {}, {}
    for t, state in enumerate(write):
        signal = pair(t-2)
        residue = combine(state, signal)
        expected = EMPTY if t < 3 else hist("A")[t-3]
        check("T3.write", residue == expected, t)
        if t >= 5:
            check("T3.hold", residue == hist("A")[t-3], t)
        if t in (3, 5):
            write_ports[str(t)] = bits(state[0], WRITE)
    check("T3.write_ports", write_ports == {"3": "100", "5":"101"}, "write")
    for bg in ("top", "bottom"):
        shared[bg] = []
        for t, state in enumerate(hist(bg)):
            signal = p(t-2) if bg == "top" else packets([(2-t, -1, -1)])
            check("T3.single", state == signal and not any(
                y == 0 and dr == "h" for s in state for i, y, dr in s), [bg, t])
            shared[bg].append([sorted(s & K) for s in state])
    for t, state in enumerate(erase):
        if t <= 6:
            check("T3.reverse_write", state == write[6-t][::-1], t)
        if t >= 4:
            check("T3.exit", state == pair(3-t, -1), t)
        if t >= 6:
            check("T3.clear", not ((state[0] | state[1]) & K), t)
        if t in (3, 4, 6):
            erase_ports[str(t)] = bits(state[0], [BOX])+bits(state[1], [BOX])
    check("T3.erase_ports", erase_ports == {"3":"01", "4":"00", "6":"00"}, "erase")
    obs["T3"] = dict(write_ports=write_ports, erase_ports=erase_ports, single_shared_K=shared)

    for bg in ("vac", "A", "read_A", "write", "erase"):
        for t, (a, b, c) in enumerate(hist("c_"+bg)):
            check("T4.equivalence", (a, b) == hist(bg)[t] and c == a ^ b and
                  not odd(a) and not odd(b), [bg, t])
    arbitrary = {}
    for i in range(6):
        tag = f"arb{i}"
        a, b, c = hist(tag)[0]
        check("T4.outside", bool(odd(a) or odd(b) or (a ^ b ^ c)), tag)
        check("T4.tie", h(0, 0) in frames(tag)[0]["ties"] and
              h(0, 0) not in reads[names[tag], 0], tag)
        arbitrary[names[tag]] = [len(f["ties"]) for f in frames(tag)]
    pairs_count = Counter()
    hit_ports, triples = {}, {}
    for row in rows:
        key, ctrl = row["id"], row["control"]
        if not ctrl:
            continue
        events = archive[key]["input"]["events"]
        at = events[0][0]
        layers = LAYERS[row["model"]]
        delta = tuple({tuple(e) for _, l, *e in events if l == s} for s in layers)
        fs = archive[key]["frames"]
        amount = len(events)
        check(row["suite"]+".events", len({t for t, *_ in events}) == 1 and
              sum(map(len, delta)) == amount and fs[at]["d_H"] == amount, key)
        for t in range(at):
            check(row["suite"]+".before", states[key][t] == states[ctrl][t], [key, t])
        if row["suite"] == "T4":
            mode = row["model"]
            pairs_count[mode] += 1
            for t in range(at, len(fs)):
                actual = tuple(z ^ y for z, y in zip(states[key][t], states[ctrl][t]))
                check("T4."+mode+".distance", fs[t]["d_H"] == amount, [key, t])
                check("T4."+mode+".location", actual == delta, [key, t])
                check("T4."+mode+".read", reads[key, t] == states[ctrl][t][0], [key, t])
                for e, raw, q in fs[t]["probes"]:
                    check("T4.port", q == int(e in states[ctrl][t][0]), [key, t, e])
                delta = (delta[1], delta[0])+delta[2:]
            if {tuple(e) for _, _, *e in events} & {EAST, WEST}:
                hit_ports[key] = dict(raw=bits(states[key][8][0], [EAST, WEST]),
                                      corrected=bits(reads[key, 8], [EAST, WEST]))
        else:
            ties, lost, wrong = [], [], []
            for t in range(at, len(fs)):
                tie = set(fs[t]["ties"])
                check("T5.tie_zero", not (tie & reads[key, t]), [key, t])
                ties.append(sorted(tie))
                lost.append(sorted(tie & states[ctrl][t][0]))
                wrong.append(sorted(reads[key, t] ^ states[ctrl][t][0]))
            period = next((t-at for t in range(at+1, len(fs))
                           if states[key][t] == states[key][at]), None)
            triples[key] = dict(at=at, control=ctrl, wounds=events, d_H=[f["d_H"] for f in fs[at:]],
                                raw_state_period=period,
                                ties=ties, clean_one_ties=lost, read_diff=wrong)
    for tag in ("s3", "s5", "d0", "d1"):
        key = names[tag]
        check("T4.contact", F not in hist(tag)[2][0] and F in reads[key, 2] and
              Z in reads[key, 2] and WEST in hist(tag)[8][0] and EAST not in hist(tag)[8][0], tag)
    obs["T4"] = dict(pairs=dict(pairs_count), arbitrary_ties=arbitrary,
                     tie_total=sum(map(sum, arbitrary.values())), remote_ports=hit_ports)
    check("T5.witness", any(item["clean_one_ties"][0] and item["d_H"][1] > 3
                            for item in triples.values()), "tie changes a correct 1")
    obs["T5"] = triples
    return obs


def sequence(values):
    return ", ".join(map(str, values)) or "无"


def notation(edges):
    return sequence([f"{k}({i},{j})" for i, j, k in edges])


def review(v, obs, names):
    status = v["status"]
    tests = v["checks"]
    text = [
        "# Round 24 · 有限记忆、读写和抗伤实测", "",
        f"**{status}**。main @ 7562ee7，atom-stage4b。{v['case_count']} 条轨道，"
        f"{v['frame_count']:,} 帧，含对照且跨组复用只计一次。主实现逆推失败 {v['inverse_failures']} 次。"
        f"第二实现直接读取盲包，逐帧摘要差异 {v['hash_mismatches']} 个，复核失败 {v['replay_failures']} 项。"
        "本地双实现核对完成，尚未经 AGY 外部盲审。", "",
        "| 测试 | 轨道 | 帧 | 本地判据 |", "|---|---:|---:|---|"]
    for suite, item in v["suites"].items():
        text.append(f"| {suite} | {item['cases']} | {item['frames']} | {item['status']} |")
    if v["failures"]:
        return "\n".join(text+["", "核验分歧见 verification.json。", str(v["failures"][:10]),
                              "", "## 给 Gemini 的下一步建议", "", "优先定位最早分歧。"])
    text.extend(["", "## T1 · 六边盒和自由包", "",
        "四支各到 t=64，真空始终空。两种往复相位逐份交换 K 与空层，最小周期 2，双层总重 6。"
        "静止盒两层均为 K，周期 1，总重 12。非空三支每份的两层边集之并严格等于 K，面偶且无外扩。"
        "两向自由单星各到 t=32，66 帧全双层精确匹配逐格平移，重 8，无额外边，隔两份比较均不相等。",
        "", "## T2 · 双相位读出与连续读", "",
        "下表各五位依次为 a[h(0,1)]、a[h(5,1)]、a[h(−6,1)]、a[h(−1,0)]、b[h(−1,0)]。", "",
        "| 初态 | t=3 | t=8 | t=10 | 西口返回亮帧 |", "|---|---|---|---|---|"])
    for bg, rec in obs["T2"]["single"].items():
        text.append(f"| {bg} | "+ " | ".join(rec[str(t)] for t in (3, 8, 10))+
                    " | "+sequence(obs["T2"]["west_hits"][bg])+" |")
    text.extend(["", "空盒透射，A、B 都反射。B 首次返回比 A 晚两份。剥离完整出射包后 t=6…16 两层与未读同龄盒逐边相同。",
        "", "### 同一盒连续两次读", "",
        "首枚从 −3、第二枚从 −3 减去间距出发。空盒四组都精确透射。每个间距另跑 A 盒只放第二枚的对照。"
        "两次单读的双层态异或后再加回同龄盒，得到无相互扰动的参照。下表距离覆盖全部原始位。", "",
        "| 间距 | A 双探针 ID | 与参照首差 t | 距参照 d_H(24) | 干净双西行起点 t | t=24 两包中心 | K 上双层最大差数 |", "|---:|---|---:|---:|---|---|---:|"])
    for gap, rec in obs["T2"]["gaps"].items():
        first = rec["first_mismatch"]
        text.append(f"| {gap} | {rec['ids'][1]} | {first if first is not None else '无'} | "
                    f"{rec['vs_independent'][-1]} | {rec['tail_start'] or '未见'} | "
                    f"{sequence(rec['two_west_centers'][-1] or [])} | {max(rec['raw_K_distance'])} |")
    text.extend(["", "**11、13 格能完成两次反射，四组均不满足无扰动对穿。** "
                 "四组在 K 六条边上的双层状态都全程与同龄 A 盒相同。干净双西行要求从所列时刻直至 t=24 至少连续三份，"
                 "完整原始态恰等于两枚逐份西移的单星包与同龄盒的异或，剥离后全平面零差。"
                 "12、14 格至窗口末未得到这种出射，不能判为盒子被毁，也未证明以后不会分离。",
                 "", "11、13 格分别在 t=8、9 相遇，两个星中心相邻，公共横边抵消，"
                 "该份 G 为空。下一份的 a、b 恰好交换。以间距 g 记，相遇后第一条西行轨迹的中心由 3−t 变为 2−t，"
                 "向盒子前进的轨迹从 t−3−g 变为 t−2−g。第二次反射时 t=g+2 第二枚包在 a 层的贡献为空，"
                 "第一枚仍在远离。随后两枚西行中心为 2−t、g+2−t。"
                 "这是观察到位置变化后对原始双层做的逐位复核，不能给相同的波包赋予可追踪的个体身份。",
                 "", "| 间距 | h(−6,1) 全部亮帧 | h(−9,1) 全部亮帧 |", "|---:|---|---|"])
    for gap, rec in obs["T2"]["gaps"].items():
        text.append(f"| {gap} | {sequence(rec['west_raw'])} | {sequence(rec['distant_west'])} |")
    text.extend(["", "西口也会被入射探针经过，两份贡献可异或抵消。"
                 "较远的 h(−9,1) 在 11、13 格的首次回程均于 t=10、11 亮起，第二次分别为 t=21、22 和 t=23、24。"
                 "更早的亮帧属于第二枚探针入射。只有结合完整双层比较才能辨别返回、经过和碰撞残余。",
                 "", "## T3 · 对撞写入和擦回", "",
                 "写入 t=3、5 的 a[h(−1,0)]、a[h(0,0)]、a[n(1,0)] 依次为 100、101。"
                 "t=3 共享竖边 n(1,0) 抵消。t=5…16 逐份剥离双包后与从 t=3 启动的 A 盒相同。"
                 "两组单独入射均与自由包完全相同，中排横边全空，扣除自由包无残余。"
                 "上排单星有一条原始 n(i,0)，故若把所有起点 y=0 的竖边也要求为零，这一要求不成立。", "",
                 "擦回 s=3、4、6 的 h(−1,0) 原始 (a,b) 为 01、00、00。前七份逐边匹配写入轨道的倒序换层。"
                 "s=4 起只剩自由双包，s=6…12 两层均不与 K 相交，运动方向继续远离。此时中排横边和剥离后的剩余边全空，共享竖边仍按原始位计。"
                 "这是受控逻辑擦回。物理伤口仍然保留。", "",
                 "## T4 · 干净等价、平票与损伤透明", "",
                 f"五组干净投影 {tests['T4.equivalence']} 帧全部相等，c=a⊕b。"
                 f"六个 C+ 外初态均命中三三平票，42 帧计 {obs['T4']['tie_total']} 次。"
                 f"全套三层轨道共 {v['tie_total']} 次平票，按正推的轨道、帧、物理边去重。", "",
                 "| 模型 | 配对 | 伤后帧 | 原始距离 | 差边与复核全集 |", "|---|---:|---:|---:|---|"])
    for model, cnt in obs["T4"]["pairs"].items():
        text.append(f"| {model} | {cnt} | {tests['T4.'+model+'.distance']} | {1 if model=='v9' else 2} | 全部吻合 |")
    text.extend(["", "伤前帧与对照相同。伤后 a、b 差边原地换层，c 差边保持。"
                 "R23 §6.2 的 f 在 t=2 原始为 0，三票和六票复核均为 1，双伤的 z 也复核为 1。"
                 "下表列出直接伤及远端口的 t=8 两位，按东、西排序。", "",
                 "| ID | 原始 | 复核 |", "|---|---|---|"])
    for key, item in obs["T4"]["remote_ports"].items():
        text.append(f"| {key} | {item['raw']} | {item['corrected']} |")
    text.extend(["", "## T5 · 三伤边界", "",
                 "伤龄 u=0 从注入帧算起，轨道止于绝对 t=8。首份平票列给出全部位置，误读列为复核全集与干净 a 的对称差。"
                 "平票取 0，干净值本为 0 时不构成误读。", "",
                 "| ID | 背景 | 翻位层 | t | 首份平票 | 首份误读 | 伤态周期 | d_H(u) |", "|---|---|---|---:|---|---|---|---|"])
    bg_labels = {names["c_"+bg]: label for bg, label in
                 [("vac","真空"), ("A","往复盒 A"), ("read_A","反射接触"), ("write","对撞")]}
    for key, rec in obs["T5"].items():
        ls = "".join(evt[1] for evt in rec["wounds"])
        text.append(f"| {key} | {bg_labels[rec['control']]} | {ls} | {rec['at']} | "
                    f"{notation(rec['ties'][0])} | {notation(rec['read_diff'][0])} | "
                    f"{rec['raw_state_period'] or '未见'} | {sequence(rec['d_H'])} |")
    text.extend(["", "周期取受伤后三层原始全态首次精确回到注入份的步数。"
                 "R084 的三伤 h(−1,0)、n(0,0)、n(0,−1) 使原为 1 的盒边平票归零，距离从 3 到 15，"
                 "伤态六份后回归。R087 的受伤态自身为两周期，干净对照却带着出射包远离，二者距离仍会变化。"
                 "本组通过表示复现三伤失效并核对平票规则。有限曲线不能证明渐近发散。", "",
                 "## 证据范围", "",
                 "R23 的受检单次读写、自由包、有限盒和伤态预测均吻合。连续读及三伤为新增观测。"
                 "只仿真无故障一致逻辑份。按 R23 的整边提交方案，L1 半径 3，每格共享逻辑边 34 条，标志 68 位。"
                 "v9 的 4+4+68 为 76 位，v9c 的 6+6+68 为 80 位，未计仲裁。未实测有噪握手或能耗。", "",
                 "重建与排序见 [SPEC.md](SPEC.md)。summary.json 保留双探针对照差、末帧原始边、读口、各配对差边与三伤逐帧平票。"
                 "verification.json 记录核验及盲包检查，SHA256SUMS.txt 覆盖其余交付文件。", "",
                 "## 给 Gemini 的下一步建议", "",
                 "仅分发 AGY-blind.zip。拿到独立结果后先比全帧哈希，再核对相遇前后的双层差边、共享竖边和平票坐标。"
                 "连续读应继续检查更多间距和另一初始相位，区分盒内状态保持与探针传输质量。"])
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
    v = dict(meta, status="R24_FAIL" if check.failures else "R24_PASS",
             checks=check.counts, failures=check.failures, tie_total=ties,
             tie_total_T4=observations["T4"]["tie_total"], archive=audit_info,
             two_west_gaps=observations["T2"]["two_west_gaps"],
             unshifted_gaps=observations["T2"]["unshifted_gaps"],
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
