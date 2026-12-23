#!/usr/bin/env python3
"""Independent from-scratch naive reference replay for Round 36 (BLIND_SPEC.md).

Pure Python 3 standard library only. Zero approximations.
"""

from __future__ import annotations

import hashlib
import json
import struct
import time
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

CODES18 = (0x0, 0x3F8F8, 0x3C7C7)
RADIUS18 = 5
M_BY_W = {3: 2, 5: 3, 6: 4}


def _popcount(x: int) -> int:
    return bin(x).count("1")


def decode_phase(raw: int) -> int:
    if _popcount(raw ^ CODES18[0]) <= RADIUS18:
        return 0
    if _popcount(raw ^ CODES18[1]) <= RADIUS18:
        return 1
    if _popcount(raw ^ CODES18[2]) <= RADIUS18:
        return 2
    return -1


def pack_word(a: int, b: int, w: int) -> int:
    bits = (a, b, a ^ b, a, b, a ^ b)
    val = 0
    for idx in range(w):
        if bits[idx]:
            val |= 1 << idx
    return val


def extract_ST(word: int, m: int) -> Tuple[Tuple[int, ...], Tuple[int, ...]]:
    a = word & 1
    b = (word >> 1) & 1
    c = (word >> 2) & 1
    d = (word >> 3) & 1
    e = (word >> 4) & 1
    f = (word >> 5) & 1
    S = (a, b ^ c, d, e ^ f)[:m]
    T = (b, a ^ c, e, d ^ f)[:m]
    return S, T


def _face_other3(fx: int, fy: int, ex: int, ey: int, ez: int):
    bd = ((fx, fy, 0), (fx + 1, fy, 1), (fx, fy + 1, 0), (fx, fy, 1))
    return tuple(e for e in bd if e != (ex, ey, ez))


def _adj_other3(ex: int, ey: int, ez: int):
    if ez == 0:
        return (_face_other3(ex, ey, ex, ey, ez), _face_other3(ex, ey - 1, ex, ey, ez))
    return (_face_other3(ex, ey, ex, ey, ez), _face_other3(ex - 1, ey, ex, ey, ez))


def _W_edges(ex: int, ey: int, ez: int) -> List[Tuple[int, int, int]]:
    f1, f2 = _adj_other3(ex, ey, ez)
    out = [(ex, ey, ez)]
    for e in f1 + f2:
        if e not in out:
            out.append(e)
    return out


def _psi_edges(vx: int, vy: int) -> List[Tuple[int, int, int]]:
    return [
        (vx - 2, vy, 0),
        (vx - 1, vy, 0),
        (vx, vy, 0),
        (vx + 1, vy, 0),
        (vx, vy - 1, 1),
        (vx, vy, 1),
        (vx - 1, vy - 1, 1),
        (vx - 1, vy, 1),
    ]


_DATA_FULL: Dict[int, Set[Tuple[int, int, int]]] = {
    0: {(dx, dy, 0) for dx in range(-2, 3) for dy in range(-1, 2)}
    | {(dx, dy, 1) for dx in range(-2, 4) for dy in range(-1, 1)},
    1: {(dx, dy, 0) for dx in range(-2, 2) for dy in range(-1, 3)}
    | {(dx, dy, 1) for dx in range(-2, 3) for dy in range(-1, 2)},
}

_DATA_ZERO: Dict[int, Set[Tuple[int, int, int]]] = {}
for _z in (0, 1):
    _u: Set[Tuple[int, int, int]] = set()
    for _jx, _jy, _jz in _W_edges(0, 0, _z):
        for _dx, _dy, _tz in _DATA_FULL[_jz]:
            _u.add((_jx + _dx, _jy + _dy, _tz))
    _DATA_ZERO[_z] = _u


def _build_inf_gamma(dmap: Dict[int, Set[Tuple[int, int, int]]]) -> Dict[int, Tuple[Tuple[int, int, int], ...]]:
    res = {}
    for z in (0, 1):
        nbrs = set(dmap[z])
        for oz in (0, 1):
            for dx, dy, tz in dmap[oz]:
                if tz == z:
                    nbrs.add((-dx, -dy, oz))
        nbrs.discard((0, 0, z))
        res[z] = tuple(sorted(nbrs))
    return res


INF_GAMMA = {
    1: _build_inf_gamma(_DATA_FULL),
    0: _build_inf_gamma(_DATA_ZERO),
}
assert len(INF_GAMMA[1][0]) == 34 and len(INF_GAMMA[1][1]) == 34
assert len(INF_GAMMA[0][0]) == 48 and len(INF_GAMMA[0][1]) == 44


class PatchGraph:
    def __init__(self, L: int, wire: int):
        self.L = L
        self.wire = wire
        self.n = 2 * L * L
        self.coords: List[Tuple[int, int, int]] = []
        for y in range(L):
            for x in range(L):
                self.coords.append((x, y, 0))
                self.coords.append((x, y, 1))
        g_inf = INF_GAMMA[wire]
        self.adj: List[Tuple[int, ...]] = []
        for x, y, z in self.coords:
            ns = []
            for dx, dy, nz in g_inf[z]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < L and 0 <= ny < L:
                    ns.append(2 * (ny * L + nx) + nz)
            ns.sort()
            self.adj.append(tuple(ns))

    def idx_or_none(self, x: int, y: int, z: int) -> Optional[int]:
        if 0 <= x < self.L and 0 <= y < self.L:
            return 2 * (y * self.L + x) + z
        return None


_GRAPH_CACHE: Dict[Tuple[int, int], PatchGraph] = {}


def get_graph(L: int, wire: int) -> PatchGraph:
    key = (L, wire)
    g = _GRAPH_CACHE.get(key)
    if g is None:
        g = PatchGraph(L, wire)
        _GRAPH_CACHE[key] = g
    return g


def parse_snapshot(raw: bytes, L: int, wire: int):
    n = 2 * L * L
    stride = 8 + (1 if wire == 1 else 0)
    if len(raw) != n * stride:
        raise ValueError(f"Expected {n * stride} bytes, got {len(raw)}")
    phase = [0] * n
    k = [0] * n
    curr = [0] * n
    prev = [0] * n if wire == 1 else None
    off = 0
    for i in range(n):
        phase[i] = raw[off] | (raw[off + 1] << 8) | (raw[off + 2] << 16)
        off += 3
        k[i] = struct.unpack_from("<I", raw, off)[0]
        off += 4
        curr[i] = raw[off]
        off += 1
        if wire == 1:
            prev[i] = raw[off]
            off += 1
    return phase, k, curr, prev


def encode_snapshot(phase: List[int], k: List[int], curr: List[int], prev: Optional[List[int]]) -> bytes:
    n = len(phase)
    wire = 1 if prev is not None else 0
    stride = 8 + wire
    buf = bytearray(n * stride)
    pack_u32 = struct.pack_into
    off = 0
    for i in range(n):
        pv = phase[i]
        buf[off] = pv & 0xFF
        buf[off + 1] = (pv >> 8) & 0xFF
        buf[off + 2] = (pv >> 16) & 0xFF
        off += 3
        pack_u32("<I", buf, off, k[i])
        off += 4
        buf[off] = curr[i]
        off += 1
        if wire == 1:
            buf[off] = prev[i]
            off += 1
    return bytes(buf)


def snapshot_digest(phase: List[int], k: List[int], curr: List[int], prev: Optional[List[int]]) -> str:
    return hashlib.sha256(encode_snapshot(phase, k, curr, prev)).hexdigest()


def op1_repair(i: int, phase: List[int]) -> bool:
    d = decode_phase(phase[i])
    if d >= 0:
        cw = CODES18[d]
        if phase[i] != cw:
            phase[i] = cw
            return True
    return False


def op0_commit(
    i: int,
    graph: PatchGraph,
    phase: List[int],
    k: List[int],
    curr: List[int],
    prev: Optional[List[int]],
    w: int,
    wire: int,
) -> bool:
    ps = decode_phase(phase[i])
    if ps < 0:
        return False
    for nb in graph.adj[i]:
        pn = decode_phase(phase[nb])
        if pn < 0 or (pn - ps) % 3 == 2:
            return False

    m = M_BY_W[w]
    zero_vec = (0,) * m
    total_votes_half = (3 * m)  # strict majority iff 2 * ones > 3 * m

    a_cache: Dict[Tuple[int, int, int], Tuple[int, ...]] = {}

    def sample_a(coord: Tuple[int, int, int]) -> Tuple[int, ...]:
        c = a_cache.get(coord)
        if c is not None:
            return c
        j = graph.idx_or_none(coord[0], coord[1], coord[2])
        if j is None:
            res = zero_vec
        else:
            dj = 0 if j == i else (decode_phase(phase[j]) - ps) % 3
            word = prev[j] if (wire == 1 and dj == 1) else curr[j]
            S, T = extract_ST(word, m)
            res = T if (wire == 0 and dj == 1) else S
        a_cache[coord] = res
        return res

    q_cache: Dict[Tuple[int, int, int], int] = {}

    def q_at(coord: Tuple[int, int, int]) -> int:
        v = q_cache.get(coord)
        if v is not None:
            return v
        sc = sample_a(coord)
        f1, f2 = _adj_other3(coord[0], coord[1], coord[2])
        f1_s = [sample_a(e) for e in f1]
        f2_s = [sample_a(e) for e in f2]
        ones = 0
        for comp in range(m):
            ones += sc[comp]
            ones += f1_s[0][comp] ^ f1_s[1][comp] ^ f1_s[2][comp]
            ones += f2_s[0][comp] ^ f2_s[1][comp] ^ f2_s[2][comp]
        v = 1 if (ones * 2 > total_votes_half) else 0
        q_cache[coord] = v
        return v

    def psi_at(vx: int, vy: int) -> int:
        l2, l, r, r2, d_b, u_b, dm, um = (q_at(e) for e in _psi_edges(vx, vy))
        return (
            (l2 & l & (1 ^ d_b))
            ^ (r & r2)
            ^ (d_b & u_b & (1 ^ l) & (1 ^ r))
            ^ (dm & um & (1 ^ l2) & (1 ^ l))
        )

    def g_at(coord: Tuple[int, int, int]) -> int:
        vx, vy, ez = coord
        tx, ty = (vx + 1, vy) if ez == 0 else (vx, vy + 1)
        return psi_at(vx, vy) ^ psi_at(tx, ty)

    def sample_b(coord: Tuple[int, int, int]) -> Tuple[int, ...]:
        j = graph.idx_or_none(coord[0], coord[1], coord[2])
        if j is None:
            return zero_vec
        dj = 0 if j == i else (decode_phase(phase[j]) - ps) % 3
        word = prev[j] if (wire == 1 and dj == 1) else curr[j]
        S, T = extract_ST(word, m)
        if wire == 0 and dj == 1:
            gj = g_at(coord)
            return tuple(x ^ gj for x in S) if gj else S
        return T

    ci = graph.coords[i]
    # Spec order: A first, then needed g, then B
    A_i = q_at(ci)
    g_i = g_at(ci)

    sc_b = sample_b(ci)
    f1, f2 = _adj_other3(ci[0], ci[1], ci[2])
    f1_b = [sample_b(e) for e in f1]
    f2_b = [sample_b(e) for e in f2]
    ones_b = 0
    for comp in range(m):
        ones_b += sc_b[comp]
        ones_b += f1_b[0][comp] ^ f1_b[1][comp] ^ f1_b[2][comp]
        ones_b += f2_b[0][comp] ^ f2_b[1][comp] ^ f2_b[2][comp]
    B_i = 1 if (ones_b * 2 > total_votes_half) else 0

    curr[i] = pack_word(B_i ^ g_i, A_i, w)
    if wire == 1:
        prev[i] = pack_word(A_i, B_i, w)
    phase[i] = CODES18[(ps + 1) % 3]
    k[i] += 1
    return True


def apply_fault_mask(
    phase: List[int],
    curr: List[int],
    prev: Optional[List[int]],
    site: int,
    mask: int,
    w: int,
    wire: int,
) -> None:
    if mask == 0:
        return
    wm = (1 << w) - 1
    cm = mask & wm
    if cm:
        curr[site] ^= cm
    shift = w
    if wire == 1:
        pm = (mask >> shift) & wm
        if pm:
            prev[site] ^= pm
        shift += w
    phm = (mask >> shift) & 0x3FFFF
    if phm:
        phase[site] ^= phm


def parse_faults(raw: bytes, start: int, count: int) -> Tuple[Dict[int, Dict[int, int]], int]:
    by_j: Dict[int, Dict[int, int]] = {}
    zeros = 0
    base = start * 10  # <IHI
    for r in range(count):
        j, site, mask = struct.unpack_from("<IHI", raw, base + r * 10)
        if mask == 0:
            zeros += 1
            continue
        d = by_j.get(j)
        if d is None:
            by_j[j] = {site: mask}
        else:
            nm = d.get(site, 0) ^ mask
            if nm:
                d[site] = nm
            else:
                del d[site]
    return {j: d for j, d in by_j.items() if d}, zeros


def replay_case(case: dict, att_raw: bytes, faults_raw: bytes) -> Tuple[Dict[int, str], dict]:
    L = case["L"]
    w = case["w"]
    wire = case["wire"]
    graph = get_graph(L, wire)
    phase, k, curr, prev = parse_snapshot(bytes.fromhex(case["initial"]), L, wire)
    att_start, att_count = case["attempts"]
    flt_start, flt_count = case["faults"]
    fbj, zeros = parse_faults(faults_raw, flt_start, flt_count)
    ck_set = set(case["checkpoints"])
    digs: Dict[int, str] = {}

    op0_ok = op0_rej = op1_ok = op1_rej = 0

    if 0 in fbj:
        for s, m in fbj[0].items():
            apply_fault_mask(phase, curr, prev, s, m, w, wire)
    if 0 in ck_set:
        digs[0] = snapshot_digest(phase, k, curr, prev)

    base = att_start * 3  # <HB
    for j0 in range(att_count):
        site, op = struct.unpack_from("<HB", att_raw, base + j0 * 3)
        if op == 0:
            if op0_commit(site, graph, phase, k, curr, prev, w, wire):
                op0_ok += 1
            else:
                op0_rej += 1
        elif op == 1:
            if op1_repair(site, phase):
                op1_ok += 1
            else:
                op1_rej += 1
        else:
            raise ValueError(f"Unknown op={op} in {case['id']} at j0={j0}")

        j = j0 + 1
        if j in fbj:
            for s, m in fbj[j].items():
                apply_fault_mask(phase, curr, prev, s, m, w, wire)
        if j in ck_set:
            digs[j] = snapshot_digest(phase, k, curr, prev)

    return digs, {
        "id": case["id"],
        "L": L,
        "w": w,
        "wire": wire,
        "attempts": att_count,
        "fault_records": flt_count,
        "zero_fault_records": zeros,
        "op0_ok": op0_ok,
        "op0_rej": op0_rej,
        "op1_ok": op1_ok,
        "op1_rej": op1_rej,
        "max_k": max(k) if k else 0,
    }


def main() -> None:
    root = Path(__file__).resolve().parent
    inp = root / "blind_input"
    data = json.loads((inp / "index.json").read_text(encoding="utf-8"))
    att_raw = (inp / "attempts.bin").read_bytes()
    faults_raw = (inp / "faults.bin").read_bytes()
    cases = data["cases"]

    t0 = time.time()
    lines: List[str] = []
    stats_all: List[dict] = []
    for c in cases:
        digs, st = replay_case(c, att_raw, faults_raw)
        stats_all.append(st)
        for ck in sorted(c["checkpoints"]):
            lines.append(f"{digs[ck]}  {c['id']}/{ck}\n")

    out_sha = root / "blind_frames.sha256"
    out_sha.write_bytes("".join(lines).encode("utf-8"))
    sha_hex = hashlib.sha256(out_sha.read_bytes()).hexdigest()

    work = root / "blind_work"
    work.mkdir(parents=True, exist_ok=True)
    (work / "replay_stats.json").write_bytes((json.dumps(stats_all, indent=2) + "\n").encode("utf-8"))

    print(f"Done: {len(cases)} cases, {len(lines)} checkpoints in {time.time() - t0:.2f}s (100% naive replay)")
    print(f"blind_frames.sha256 SHA-256: {sha_hex}")
    print(
        f"Totals: op0_ok={sum(s['op0_ok'] for s in stats_all)}, op0_rej={sum(s['op0_rej'] for s in stats_all)}, "
        f"op1_ok={sum(s['op1_ok'] for s in stats_all)}, op1_rej={sum(s['op1_rej'] for s in stats_all)}, "
        f"zero_fault_records={sum(s['zero_fault_records'] for s in stats_all)}"
    )


if __name__ == "__main__":
    main()
