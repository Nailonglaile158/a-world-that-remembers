#!/usr/bin/env python3
"""Independent from-scratch naive reference replay for Round 34 (BLIND_SPEC.md).

Pure Python 3 standard library only. Zero approximations.
"""

from __future__ import annotations

import array
import hashlib
import json
import struct
import time
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

PHASE_CODES = {
    0: (0, 248, 199),
    1: (0, 248, 199),
    2: (0x0, 0x3F8F8, 0x3C7C7),
}
PHASE_RADIUS = {0: 2, 1: 2, 2: 5}
PHASE_BITS = {0: 8, 1: 8, 2: 18}
PHASE_BYTES = {0: 1, 1: 1, 2: 3}


def _popcount(x: int) -> int:
    return bin(x).count("1")


def _build_decode_lut8() -> Tuple[int, ...]:
    codes = PHASE_CODES[0]
    out = []
    for v in range(256):
        hits = [p for p, cw in enumerate(codes) if _popcount(v ^ cw) <= 2]
        out.append(hits[0] if len(hits) == 1 else -1)
    return tuple(out)


LUT8 = _build_decode_lut8()
CODES18 = PHASE_CODES[2]


def decode_phase(raw: int, u: int) -> int:
    """Return 0, 1, 2 if uniquely within Hamming radius, else -1."""
    if u in (0, 1):
        return LUT8[raw]
    # u == 2 (18-bit, radius 5, pairwise distances all 12)
    if _popcount(raw ^ CODES18[0]) <= 5:
        return 0
    if _popcount(raw ^ CODES18[1]) <= 5:
        return 1
    if _popcount(raw ^ CODES18[2]) <= 5:
        return 2
    return -1


def is_standard_phase(raw: int, u: int) -> bool:
    return raw in PHASE_CODES[u]


def _face_other3(fx: int, fy: int, ex: int, ey: int, ez: int):
    b = ((fx, fy, 0), (fx + 1, fy, 1), (fx, fy + 1, 0), (fx, fy, 1))
    return tuple(e for e in b if e != (ex, ey, ez))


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


# Infinite-lattice relative dependency and Gamma sets
_DATA_FULL: Dict[int, Set[Tuple[int, int, int]]] = {
    0: {(dx, dy, 0) for dx in range(-2, 3) for dy in range(-1, 2)}
    | {(dx, dy, 1) for dx in range(-2, 4) for dy in range(-1, 1)},
    1: {(dx, dy, 0) for dx in range(-2, 2) for dy in range(-1, 3)}
    | {(dx, dy, 1) for dx in range(-2, 3) for dy in range(-1, 2)},
}

_DATA_ZERO: Dict[int, Set[Tuple[int, int, int]]] = {}
for _z in (0, 1):
    _s: Set[Tuple[int, int, int]] = set()
    for _jx, _jy, _jz in _W_edges(0, 0, _z):
        for _dx, _dy, _tz in _DATA_FULL[_jz]:
            _s.add((_jx + _dx, _jy + _dy, _tz))
    _DATA_ZERO[_z] = _s


def _build_inf_gamma(dmap: Dict[int, Set[Tuple[int, int, int]]]) -> Dict[int, Tuple[Tuple[int, int, int], ...]]:
    out = {}
    for z in (0, 1):
        nbrs = set(dmap[z])
        for oz in (0, 1):
            for dx, dy, tz in dmap[oz]:
                if tz == z:
                    nbrs.add((-dx, -dy, oz))
        nbrs.discard((0, 0, z))
        out[z] = tuple(sorted(nbrs))
    return out


INF_GAMMA = {
    1: _build_inf_gamma(_DATA_FULL),
    0: _build_inf_gamma(_DATA_ZERO),
}
assert len(INF_GAMMA[1][0]) == 34 and len(INF_GAMMA[1][1]) == 34
assert len(INF_GAMMA[0][0]) == 48 and len(INF_GAMMA[0][1]) == 44


class PatchGraph:
    """Cached adjacency N(i) and neighbor sets for a given (L, wire)."""

    def __init__(self, L: int, wire: int):
        self.L = L
        self.wire = wire
        self.n = 2 * L * L
        self.coords: List[Tuple[int, int, int]] = []
        for y in range(L):
            for x in range(L):
                self.coords.append((x, y, 0))
                self.coords.append((x, y, 1))
        self.adj: List[Tuple[int, ...]] = []
        self.adj_set: List[frozenset] = []
        g_inf = INF_GAMMA[wire]
        for x, y, z in self.coords:
            ns = []
            for dx, dy, nz in g_inf[z]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < L and 0 <= ny < L:
                    ns.append(2 * (ny * L + nx) + nz)
            ns.sort()
            self.adj.append(tuple(ns))
            self.adj_set.append(frozenset(ns))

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


def parse_snapshot(raw: bytes, L: int, wire: int, u: int) -> Tuple[List[int], List[int], List[int], Optional[List[int]]]:
    n = 2 * L * L
    pbytes = PHASE_BYTES[u]
    stride = pbytes + 4 + 1 + (1 if wire == 1 else 0)
    if len(raw) != n * stride:
        raise ValueError(f"Expected {n * stride} bytes, got {len(raw)}")
    phase = [0] * n
    k = [0] * n
    curr = [0] * n
    prev = [0] * n if wire == 1 else None
    off = 0
    for i in range(n):
        if pbytes == 1:
            phase[i] = raw[off]
            off += 1
        else:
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


def encode_snapshot(phase: List[int], k: List[int], curr: List[int], prev: Optional[List[int]], u: int) -> bytes:
    n = len(phase)
    pbytes = PHASE_BYTES[u]
    wire = 1 if prev is not None else 0
    stride = pbytes + 4 + 1 + wire
    buf = bytearray(n * stride)
    pack_u32 = struct.pack_into
    off = 0
    for i in range(n):
        pv = phase[i]
        if pbytes == 1:
            buf[off] = pv
            off += 1
        else:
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


def snapshot_digest(phase: List[int], k: List[int], curr: List[int], prev: Optional[List[int]], u: int) -> str:
    return hashlib.sha256(encode_snapshot(phase, k, curr, prev, u)).hexdigest()


def _has_3color_triangle_at(v: int, graph: PatchGraph, dec: List[int]) -> bool:
    """Return True iff vertex `v` participates in any 3-color triangle."""
    dv = dec[v]
    if dv < 0:
        return False
    nv = graph.adj[v]
    adj_set = graph.adj_set
    for idx_a in range(len(nv)):
        a = nv[idx_a]
        da = dec[a]
        if da < 0 or da == dv:
            continue
        need = 3 - dv - da  # since 0+1+2=3
        a_nbrs = adj_set[a]
        for idx_b in range(idx_a + 1, len(nv)):
            b = nv[idx_b]
            if dec[b] == need and b in a_nbrs:
                return True
    return False


def _op1_repair(i: int, graph: PatchGraph, phase: List[int], u: int) -> bool:
    """Execute op=1 on site i. Returns True iff phase[i] was updated."""
    if u == 0:
        return False
    if u == 2:
        d = decode_phase(phase[i], u)
        if d >= 0:
            new_cw = PHASE_CODES[u][d]
            if phase[i] != new_cw:
                phase[i] = new_cw
                return True
        return False

    # u == 1: strict witness-path repair
    if is_standard_phase(phase[i], u):
        return False
    nbrs = graph.adj[i]
    dec = {i: decode_phase(phase[i], u)}
    for nb in nbrs:
        dn = decode_phase(phase[nb], u)
        if dn < 0:
            return False
        dec[nb] = dn

    nbr_set = set(nbrs)
    adj_set = graph.adj_set

    # Enumerate all directed paths (a, b, c) in induced subgraph N(i) with:
    #   a, b, c distinct, b in N(a), c in N(b),
    #   (dec[b] - dec[a]) % 3 == 1, (dec[c] - dec[b]) % 3 == 1.
    paths: List[Tuple[int, int, int]] = []
    mid_vals: Set[int] = set()
    for b in nbrs:
        db = dec[b]
        want_a = (db - 1) % 3
        want_c = (db + 1) % 3
        bn = adj_set[b] & nbr_set
        as_ = [x for x in bn if dec[x] == want_a]
        cs_ = [x for x in bn if dec[x] == want_c]
        if as_ and cs_:
            mid_vals.add(db)
            if len(mid_vals) > 1:
                return False
            for a in as_:
                for c in cs_:
                    if a != c:
                        paths.append((a, b, c))

    if len(mid_vals) != 1 or len(paths) < 2:
        return False
    s = next(iter(mid_vals))
    if dec[i] >= 0 and dec[i] == s:
        return False

    # Require at least two vertex-disjoint paths
    disjoint_found = False
    for idx1 in range(len(paths)):
        p1 = paths[idx1]
        s1 = (p1[0], p1[1], p1[2])
        for idx2 in range(idx1 + 1, len(paths)):
            p2 = paths[idx2]
            if (p2[0] not in s1) and (p2[1] not in s1) and (p2[2] not in s1):
                disjoint_found = True
                break
        if disjoint_found:
            break
    if not disjoint_found:
        return False

    # Trial fill s at i: no triangle containing i may be 3-colored
    for idx_a in range(len(nbrs)):
        a = nbrs[idx_a]
        da = dec[a]
        if da == s:
            continue
        need = 3 - s - da
        an = adj_set[a]
        for idx_b in range(idx_a + 1, len(nbrs)):
            b = nbrs[idx_b]
            if dec[b] == need and b in an:
                return False

    phase[i] = PHASE_CODES[u][s]
    return True


def _op0_commit(
    i: int,
    graph: PatchGraph,
    phase: List[int],
    k: List[int],
    curr: List[int],
    prev: Optional[List[int]],
    u: int,
    wire: int,
) -> bool:
    """Execute op=0 on site i. Returns True iff committed."""
    ps = decode_phase(phase[i], u)
    if ps < 0:
        return False
    nbrs = graph.adj[i]
    for nb in nbrs:
        pn = decode_phase(phase[nb], u)
        if pn < 0 or (pn - ps) % 3 == 2:
            return False

    if u == 1:
        # Closed neighborhood {i} U N(i) must contain NO vertex of any 3-color triangle
        # (other two vertices of triangle may be outside closed neighborhood).
        dec_all = [decode_phase(p, u) for p in phase]
        if _has_3color_triangle_at(i, graph, dec_all):
            return False
        for nb in nbrs:
            if _has_3color_triangle_at(nb, graph, dec_all):
                return False

    # Helper to sample A (2 channels) for any edge coord (ex, ey, ez)
    a_cache: Dict[Tuple[int, int, int], Tuple[int, int]] = {}

    def sample_a(coord: Tuple[int, int, int]) -> Tuple[int, int]:
        cached = a_cache.get(coord)
        if cached is not None:
            return cached
        j = graph.idx_or_none(coord[0], coord[1], coord[2])
        if j is None:
            res = (0, 0)
        else:
            dj = 0 if j == i else (decode_phase(phase[j], u) - ps) % 3
            word = prev[j] if (wire == 1 and dj == 1) else curr[j]
            x = word & 1
            y = (word >> 1) & 1
            z = (word >> 2) & 1
            if wire == 0 and dj == 1:
                res = (y, x ^ z)
            else:
                res = (x, y ^ z)
        a_cache[coord] = res
        return res

    def vote_a(coord: Tuple[int, int, int]) -> int:
        c0, c1 = sample_a(coord)
        f1, f2 = _adj_other3(coord[0], coord[1], coord[2])
        s0 = c0
        s1 = c1
        p0 = 0
        p1 = 0
        for e in f1:
            e0, e1 = sample_a(e)
            p0 ^= e0
            p1 ^= e1
        s0 += p0
        s1 += p1
        p0 = 0
        p1 = 0
        for e in f2:
            e0, e1 = sample_a(e)
            p0 ^= e0
            p1 ^= e1
        s0 += p0
        s1 += p1
        return 1 if (s0 + s1) >= 4 else 0

    q_cache: Dict[Tuple[int, int, int], int] = {}

    def q_at(coord: Tuple[int, int, int]) -> int:
        v = q_cache.get(coord)
        if v is None:
            v = vote_a(coord)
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

    def sample_b(coord: Tuple[int, int, int]) -> Tuple[int, int]:
        j = graph.idx_or_none(coord[0], coord[1], coord[2])
        if j is None:
            return (0, 0)
        dj = 0 if j == i else (decode_phase(phase[j], u) - ps) % 3
        word = prev[j] if (wire == 1 and dj == 1) else curr[j]
        x = word & 1
        y = (word >> 1) & 1
        z = (word >> 2) & 1
        if wire == 0 and dj == 1:
            gj = g_at(coord)
            return (x ^ gj, y ^ z ^ gj)
        return (y, x ^ z)

    def vote_b(coord: Tuple[int, int, int]) -> int:
        c0, c1 = sample_b(coord)
        f1, f2 = _adj_other3(coord[0], coord[1], coord[2])
        s0, s1 = c0, c1
        p0 = p1 = 0
        for e in f1:
            e0, e1 = sample_b(e)
            p0 ^= e0
            p1 ^= e1
        s0 += p0
        s1 += p1
        p0 = p1 = 0
        for e in f2:
            e0, e1 = sample_b(e)
            p0 ^= e0
            p1 ^= e1
        s0 += p0
        s1 += p1
        return 1 if (s0 + s1) >= 4 else 0

    ci = graph.coords[i]
    # Spec order: compute A and needed g first, then B
    A_i = q_at(ci)
    g_i = g_at(ci)
    B_i = vote_b(ci)

    s_out = B_i ^ g_i
    curr[i] = s_out | (A_i << 1) | ((s_out ^ A_i) << 2)
    if wire == 1:
        prev[i] = A_i | (B_i << 1) | ((A_i ^ B_i) << 2)
    phase[i] = PHASE_CODES[u][(ps + 1) % 3]
    k[i] += 1
    return True


def apply_fault_mask(
    phase: List[int],
    curr: List[int],
    prev: Optional[List[int]],
    site: int,
    mask: int,
    wire: int,
    u: int,
) -> None:
    if mask == 0:
        return
    cm = mask & 0x7
    if cm:
        curr[site] ^= cm
    shift = 3
    if wire == 1:
        pm = (mask >> shift) & 0x7
        if pm:
            prev[site] ^= pm
        shift += 3
    ph_mask = (mask >> shift) & ((1 << PHASE_BITS[u]) - 1)
    if ph_mask:
        phase[site] ^= ph_mask


def parse_faults(raw: bytes, start: int, count: int) -> Tuple[Dict[int, Dict[int, int]], int]:
    by_j: Dict[int, Dict[int, int]] = {}
    zeros = 0
    base = start * 10  # <IHI = 4 + 2 + 4 = 10 bytes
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
    wire = case["wire"]
    u = case["u"]
    graph = get_graph(L, wire)
    phase, k, curr, prev = parse_snapshot(bytes.fromhex(case["initial"]), L, wire, u)

    att_start, att_count = case["attempts"]
    flt_start, flt_count = case["faults"]
    fbj, zeros = parse_faults(faults_raw, flt_start, flt_count)
    ck_set = set(case["checkpoints"])
    digs: Dict[int, str] = {}

    op0_ok = op0_rej = op1_ok = op1_rej = 0

    if 0 in fbj:
        for s, m in fbj[0].items():
            apply_fault_mask(phase, curr, prev, s, m, wire, u)
    if 0 in ck_set:
        digs[0] = snapshot_digest(phase, k, curr, prev, u)

    base = att_start * 3  # <HB = 2 + 1 = 3 bytes
    for j0 in range(att_count):
        site, op = struct.unpack_from("<HB", att_raw, base + j0 * 3)
        if op == 0:
            if _op0_commit(site, graph, phase, k, curr, prev, u, wire):
                op0_ok += 1
            else:
                op0_rej += 1
        elif op == 1:
            if _op1_repair(site, graph, phase, u):
                op1_ok += 1
            else:
                op1_rej += 1
        else:
            raise ValueError(f"Unknown op={op} in case {case['id']} at j0={j0}")

        j = j0 + 1
        if j in fbj:
            for s, m in fbj[j].items():
                apply_fault_mask(phase, curr, prev, s, m, wire, u)
        if j in ck_set:
            digs[j] = snapshot_digest(phase, k, curr, prev, u)

    stats = {
        "id": case["id"],
        "L": L,
        "wire": wire,
        "u": u,
        "attempts": att_count,
        "fault_records": flt_count,
        "zero_fault_records": zeros,
        "op0_ok": op0_ok,
        "op0_rej": op0_rej,
        "op1_ok": op1_ok,
        "op1_rej": op1_rej,
        "max_k": max(k) if k else 0,
    }
    return digs, stats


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
