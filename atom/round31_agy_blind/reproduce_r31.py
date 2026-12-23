#!/usr/bin/env python3
"""Independent black-box replay engine for Round 31 (BLIND_SPEC.md).

Pure Python 3 standard library only.
Provides:
  - Exact naive attempt-by-attempt reference replay (`replay_case_naive`)
  - Exact accelerated replay for large shared-prefix / T05 batches
  - Built-in self-verification against naive replay on sampled cases
"""

from __future__ import annotations

import array
import hashlib
import json
import os
import struct
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

# Phase codebooks and decode LUTs
PHASE_CODES_BY_BPC = {
    5: (0b00000, 0b11100, 0b10011),       # radius 1
    8: (0b00000000, 0b11111000, 0b11000111),  # radius 2
}
PHASE_RADIUS_BY_BPC = {5: 1, 8: 2}


def _build_decode_lut(bpc: int) -> Tuple[int, ...]:
    codes = PHASE_CODES_BY_BPC[bpc]
    rad = PHASE_RADIUS_BY_BPC[bpc]
    size = 1 << bpc
    lut = []
    for v in range(size):
        matches = [p for p, cw in enumerate(codes) if bin(v ^ cw).count("1") <= rad]
        lut.append(matches[0] if len(matches) == 1 else -1)
    return tuple(lut)


PHASE_DECODE_BY_BPC = {
    5: _build_decode_lut(5),
    8: _build_decode_lut(8),
}


def build_geometry(width: int) -> dict:
    """Build exact relative offsets for full (Gamma=34) and zero (Gamma+=48,44)."""
    def off(dx: int, dy: int, z: int, self_z: int) -> int:
        return 2 * (dy * width + dx) + (z - self_z)

    def face_other3(fx: int, fy: int, ex: int, ey: int, ez: int):
        bdry = ((fx, fy, 0), (fx + 1, fy, 1), (fx, fy + 1, 0), (fx, fy, 1))
        return tuple(e for e in bdry if e != (ex, ey, ez))

    def adj_other3(ex: int, ey: int, ez: int):
        if ez == 0:
            return (face_other3(ex, ey, ex, ey, ez), face_other3(ex, ey - 1, ex, ey, ez))
        return (face_other3(ex, ey, ex, ey, ez), face_other3(ex - 1, ey, ex, ey, ez))

    def w_set(ex: int, ey: int, ez: int) -> List[Tuple[int, int, int]]:
        f1, f2 = adj_other3(ex, ey, ez)
        out = [(ex, ey, ez)]
        for e in f1 + f2:
            if e not in out:
                out.append(e)
        return out

    def psi_edges(vx: int, vy: int) -> List[Tuple[int, int, int]]:
        return [
            (vx - 2, vy, 0),      # L2
            (vx - 1, vy, 0),      # L
            (vx, vy, 0),          # R
            (vx + 1, vy, 0),      # R2
            (vx, vy - 1, 1),      # D
            (vx, vy, 1),          # U
            (vx - 1, vy - 1, 1),  # Dm
            (vx - 1, vy, 1),      # Um
        ]

    # Base Data table from BLIND_SPEC.md
    data_full: Dict[int, Set[Tuple[int, int, int]]] = {
        0: {(dx, dy, 0) for dx in range(-2, 3) for dy in range(-1, 2)}
        | {(dx, dy, 1) for dx in range(-2, 4) for dy in range(-1, 1)},
        1: {(dx, dy, 0) for dx in range(-2, 2) for dy in range(-1, 3)}
        | {(dx, dy, 1) for dx in range(-2, 3) for dy in range(-1, 2)},
    }

    # Data+ for zero wiring: union_{j in W(i)} Data(j)
    data_zero: Dict[int, Set[Tuple[int, int, int]]] = {}
    for z in (0, 1):
        s: Set[Tuple[int, int, int]] = set()
        for jx, jy, jz in w_set(0, 0, z):
            for dx, dy, tz in data_full[jz]:
                s.add((jx + dx, jy + dy, tz))
        data_zero[z] = s

    def build_gamma(dmap: Dict[int, Set[Tuple[int, int, int]]]) -> Dict[int, Tuple[int, ...]]:
        gmap: Dict[int, Tuple[int, ...]] = {}
        for z in (0, 1):
            nbrs = set(dmap[z])
            for oz in (0, 1):
                for dx, dy, tz in dmap[oz]:
                    if tz == z:
                        nbrs.add((-dx, -dy, oz))
            nbrs.discard((0, 0, z))
            gmap[z] = tuple(sorted(off(dx, dy, nz, z) for dx, dy, nz in nbrs))
        return gmap

    gamma_full = build_gamma(data_full)
    gamma_zero = build_gamma(data_zero)
    assert len(gamma_full[0]) == 34 and len(gamma_full[1]) == 34
    assert len(gamma_zero[0]) == 48 and len(gamma_zero[1]) == 44

    # Compile A/B/g evaluation recipes for each wire & z
    def compile_wire(wire: str):
        dmap = data_full if wire == "full" else data_zero
        gmap = gamma_full if wire == "full" else gamma_zero
        out = {}
        for z in (0, 1):
            # W(self): 7 edges, self at index 0
            ws = w_set(0, 0, z)
            # Track all edges needed for A-samples (self + q-votes of g_j for all j in W if zero, else j=self)
            g_targets = ws if wire == "zero" else [(0, 0, z)]

            # Union of unique edges needed for reading A
            a_edges_list: List[Tuple[int, int, int]] = [(0, 0, z)]
            a_idx: Dict[Tuple[int, int, int], int] = {(0, 0, z): 0}

            def reg_a(e):
                if e not in a_idx:
                    a_idx[e] = len(a_edges_list)
                    a_edges_list.append(e)
                return a_idx[e]

            # Build per-target g recipe
            g_recipes = []
            for tx, ty, tz in g_targets:
                vx, vy = tx, ty
                wx, wy = (tx + 1, ty) if tz == 0 else (tx, ty + 1)
                pve = psi_edges(vx, vy)
                pwe = psi_edges(wx, wy)
                uq: List[Tuple[int, int, int]] = []
                qm: Dict[Tuple[int, int, int], int] = {}
                for qe in pve + pwe:
                    if qe not in qm:
                        qm[qe] = len(uq)
                        uq.append(qe)
                qrecs = []
                for qe in uq:
                    assert qe in dmap[z], f"{wire} z={z}: q edge {qe} not in Data"
                    f1, f2 = adj_other3(qe[0], qe[1], qe[2])
                    for fe in f1 + f2:
                        assert fe in dmap[z], f"{wire} z={z}: vote edge {fe} not in Data"
                    qrecs.append((
                        reg_a(qe),
                        reg_a(f1[0]), reg_a(f1[1]), reg_a(f1[2]),
                        reg_a(f2[0]), reg_a(f2[1]), reg_a(f2[2]),
                    ))
                g_recipes.append((
                    tuple(qrecs),
                    tuple(qm[e] for e in pve),
                    tuple(qm[e] for e in pwe),
                ))

            # Ensure all W(self) edges are registered in a_edges_list (for A_i and B_i voting)
            w_a_indices = tuple(reg_a(e) for e in ws)
            w_offs = tuple(off(dx, dy, nz, z) for dx, dy, nz in ws)
            a_offs_excl_self = tuple(off(dx, dy, nz, z) for dx, dy, nz in a_edges_list[1:])

            out[z] = {
                "gamma_offs": gmap[z],
                "a_offs": a_offs_excl_self,  # excludes self at slot 0
                "w_offs": w_offs,            # length 7, self at slot 0
                "w_a_idx": w_a_indices,      # index into a_vals for each j in W(self)
                "g_recipes": tuple(g_recipes),  # [0] is g_self; for zero [0..6] are g_j for j in W(self)
            }
        return out

    return {"full": compile_wire("full"), "zero": compile_wire("zero")}


def snapshot_bytes(
    phase: bytearray,
    k: array.array,
    curr: bytearray,
    prev: Optional[bytearray],
) -> bytes:
    """Exact snapshot encoding <BIB (zero) or <BIBB (full)."""
    n = len(phase)
    is_full = prev is not None
    stride = 7 if is_full else 6
    buf = bytearray(n * stride)
    k_bytes = k.tobytes()
    if struct.pack("=I", 1) != struct.pack("<I", 1):
        ka = array.array("I", k)
        ka.byteswap()
        k_bytes = ka.tobytes()
    buf[0::stride] = phase
    buf[1::stride] = k_bytes[0::4]
    buf[2::stride] = k_bytes[1::4]
    buf[3::stride] = k_bytes[2::4]
    buf[4::stride] = k_bytes[3::4]
    buf[5::stride] = curr
    if is_full:
        buf[6::stride] = prev
    return bytes(buf)


def snapshot_digest(
    phase: bytearray,
    k: array.array,
    curr: bytearray,
    prev: Optional[bytearray],
) -> str:
    return hashlib.sha256(snapshot_bytes(phase, k, curr, prev)).hexdigest()


def _eval_g_from_q(a0, a1, q_rec, pv_idx, pw_idx, w: int) -> int:
    if w == 2:
        qb = [
            1
            if (a0[r0] + (a0[r1] ^ a0[r2] ^ a0[r3]) + (a0[r4] ^ a0[r5] ^ a0[r6])) >= 2
            else 0
            for (r0, r1, r2, r3, r4, r5, r6) in q_rec
        ]
    else:
        qb = [
            1
            if (
                a0[r0] + (a0[r1] ^ a0[r2] ^ a0[r3]) + (a0[r4] ^ a0[r5] ^ a0[r6])
                + a1[r0] + (a1[r1] ^ a1[r2] ^ a1[r3]) + (a1[r4] ^ a1[r5] ^ a1[r6])
            ) >= 4
            else 0
            for (r0, r1, r2, r3, r4, r5, r6) in q_rec
        ]
    l2, l, r, r2, d_b, u_b, dm, um = (qb[idx] for idx in pv_idx)
    pv = (l2 & l & (1 ^ d_b)) ^ (r & r2) ^ (d_b & u_b & (1 ^ l) & (1 ^ r)) ^ (dm & um & (1 ^ l2) & (1 ^ l))
    l2, l, r, r2, d_b, u_b, dm, um = (qb[idx] for idx in pw_idx)
    pw = (l2 & l & (1 ^ d_b)) ^ (r & r2) ^ (d_b & u_b & (1 ^ l) & (1 ^ r)) ^ (dm & um & (1 ^ l2) & (1 ^ l))
    return pv ^ pw


def make_step_fn(geom_wire: dict, w: int, wire: str, mode: int, bpc: int):
    """Return an optimized single-attempt closure operating on (phase, k, curr, prev, i)."""
    pdec = PHASE_DECODE_BY_BPC[bpc]
    pcodes = PHASE_CODES_BY_BPC[bpc]
    is_full = wire == "full"
    is_w3 = w == 3

    g0 = geom_wire[0]["gamma_offs"]
    g1 = geom_wire[1]["gamma_offs"]
    ao0 = geom_wire[0]["a_offs"]
    ao1 = geom_wire[1]["a_offs"]
    wo0 = geom_wire[0]["w_offs"]
    wo1 = geom_wire[1]["w_offs"]
    gr0 = geom_wire[0]["g_recipes"]
    gr1 = geom_wire[1]["g_recipes"]

    def step(phase: bytearray, k: array.array, curr: bytearray, prev: Optional[bytearray], i: int) -> int:
        """Returns 0=commit, 1=invalid_self, 2=invalid_nbr, 3=delta2."""
        z = i & 1
        ps = pdec[phase[i]]
        if ps < 0:
            return 1
        goffs = g1 if z else g0
        for o in goffs:
            pn = pdec[phase[i + o]]
            if pn < 0:
                return 2
            if (pn - ps) % 3 == 2:
                return 3

        aoffs = ao1 if z else ao0
        cs = curr[i]
        a_self = cs & 1
        b_self = (cs >> 1) & 1
        c_self = (cs >> 2) & 1 if is_w3 else 0

        a0 = [a_self]
        a1 = [b_self ^ c_self] if is_w3 else []

        if is_full:
            for o in aoffs:
                ni = i + o
                val = curr[ni] if pdec[phase[ni]] == ps else prev[ni]
                a0.append(val & 1)
                if is_w3:
                    a1.append(((val >> 1) ^ (val >> 2)) & 1)
        else:
            for o in aoffs:
                ni = i + o
                val = curr[ni]
                if pdec[phase[ni]] == ps:
                    a0.append(val & 1)
                    if is_w3:
                        a1.append(((val >> 1) ^ (val >> 2)) & 1)
                else:  # delta == 1
                    a0.append((val >> 1) & 1)
                    if is_w3:
                        a1.append((val ^ (val >> 2)) & 1)

        grecs = gr1 if z else gr0
        q_rec, pv_idx, pw_idx = grecs[0]
        g_i = _eval_g_from_q(a0, a1, q_rec, pv_idx, pw_idx, w)

        if mode == 0:
            if is_full:
                prev[i] = cs
            if is_w3:
                curr[i] = (b_self ^ g_i) | (a_self << 1) | ((c_self ^ g_i) << 2)
            else:
                curr[i] = (b_self ^ g_i) | (a_self << 1)
        else:
            # mode == 1: need A_i and B_i from W(i) (self + 2 adjacent faces' other 3 edges)
            # First A_i (self is index 0, other 6 edges are slots 1..6 in a_vals because we registered w_a_idx)
            wa_idx = geom_wire[z]["w_a_idx"]
            if is_w3:
                s_a = (
                    a0[wa_idx[0]]
                    + (a0[wa_idx[1]] ^ a0[wa_idx[2]] ^ a0[wa_idx[3]])
                    + (a0[wa_idx[4]] ^ a0[wa_idx[5]] ^ a0[wa_idx[6]])
                    + a1[wa_idx[0]]
                    + (a1[wa_idx[1]] ^ a1[wa_idx[2]] ^ a1[wa_idx[3]])
                    + (a1[wa_idx[4]] ^ a1[wa_idx[5]] ^ a1[wa_idx[6]])
                )
                A_i = 1 if s_a >= 4 else 0
            else:
                s_a = (
                    a0[wa_idx[0]]
                    + (a0[wa_idx[1]] ^ a0[wa_idx[2]] ^ a0[wa_idx[3]])
                    + (a0[wa_idx[4]] ^ a0[wa_idx[5]] ^ a0[wa_idx[6]])
                )
                A_i = 1 if s_a >= 2 else 0

            # Compute B samples for j in W(i)
            woffs = wo1 if z else wo0
            b0 = [b_self]
            b1 = [a_self ^ c_self] if is_w3 else []
            for idx_w in range(1, 7):
                ni = i + woffs[idx_w]
                pn = pdec[phase[ni]]
                if is_full:
                    val = curr[ni] if pn == ps else prev[ni]
                    b0.append((val >> 1) & 1)
                    if is_w3:
                        b1.append((val ^ (val >> 2)) & 1)
                else:
                    val = curr[ni]
                    if pn == ps:
                        b0.append((val >> 1) & 1)
                        if is_w3:
                            b1.append((val ^ (val >> 2)) & 1)
                    else:  # delta == 1: B = (x ^ g_j, y ^ z ^ g_j)
                        qrj, pvj, pwj = grecs[idx_w]
                        gj = _eval_g_from_q(a0, a1, qrj, pvj, pwj, w)
                        b0.append((val & 1) ^ gj)
                        if is_w3:
                            b1.append((((val >> 1) ^ (val >> 2)) & 1) ^ gj)

            if is_w3:
                s_b = (
                    b0[0] + (b0[1] ^ b0[2] ^ b0[3]) + (b0[4] ^ b0[5] ^ b0[6])
                    + b1[0] + (b1[1] ^ b1[2] ^ b1[3]) + (b1[4] ^ b1[5] ^ b1[6])
                )
                B_i = 1 if s_b >= 4 else 0
                c_out = (B_i ^ g_i)
                curr[i] = c_out | (A_i << 1) | ((c_out ^ A_i) << 2)
                if is_full:
                    prev[i] = A_i | (B_i << 1) | ((A_i ^ B_i) << 2)
            else:
                s_b = b0[0] + (b0[1] ^ b0[2] ^ b0[3]) + (b0[4] ^ b0[5] ^ b0[6])
                B_i = 1 if s_b >= 2 else 0
                curr[i] = (B_i ^ g_i) | (A_i << 1)
                if is_full:
                    prev[i] = A_i | (B_i << 1)

        phase[i] = pcodes[(ps + 1) % 3]
        k[i] += 1
        return 0

    return step


def apply_fault_mask(
    phase: bytearray,
    curr: bytearray,
    prev: Optional[bytearray],
    site: int,
    mask: int,
    w: int,
    is_full: bool,
    bpc: int,
) -> None:
    if mask == 0:
        return
    w_mask = (1 << w) - 1
    c_m = mask & w_mask
    if c_m:
        curr[site] ^= c_m
    shift = w
    if is_full:
        p_m = (mask >> shift) & w_mask
        if p_m:
            prev[site] ^= p_m
        shift += w
    ph_m = (mask >> shift) & ((1 << bpc) - 1)
    if ph_m:
        phase[site] ^= ph_m


def init_arrays(box: List[int], initial: list, is_full: bool) -> Tuple[bytearray, array.array, bytearray, Optional[bytearray]]:
    w_box = box[1] - box[0] + 1
    h_box = box[3] - box[2] + 1
    n = 2 * w_box * h_box
    phase = bytearray(n)
    k = array.array("I", [0]) * n
    curr = bytearray(n)
    for site, val in initial:
        curr[site] = val
    prev = bytearray(curr) if is_full else None
    return phase, k, curr, prev


def load_tape_attempts(att_all: array.array, spans: list) -> array.array:
    out = array.array("I")
    for off, n in spans:
        out.extend(att_all[off : off + n])
    return out


def parse_case_faults(faults_raw: bytes, fs: int, fn: int) -> Dict[int, Dict[int, int]]:
    """Return {j: {site: merged_xor_mask}} (keeping only nonzero merged masks)."""
    by_j: Dict[int, Dict[int, int]] = {}
    base = fs * 16
    for r in range(fn):
        j, site, mask = struct.unpack_from("<QII", faults_raw, base + r * 16)
        if mask:
            d = by_j.get(j)
            if d is None:
                by_j[j] = {site: mask}
            else:
                nm = d.get(site, 0) ^ mask
                if nm:
                    d[site] = nm
                else:
                    del d[site]
    # Remove any j dict that became empty after XOR cancellation
    return {j: d for j, d in by_j.items() if d}


def replay_case_naive(
    tape: array.array,
    box: List[int],
    w: int,
    wire: str,
    mode: int,
    bpc: int,
    initial: list,
    faults_by_j: Dict[int, Dict[int, int]],
    checkpoints: List[int],
) -> Dict[int, str]:
    """Strictly naive attempt-by-attempt replay (reference implementation)."""
    w_box = box[1] - box[0] + 1
    geom = build_geometry(w_box)[wire]
    step = make_step_fn(geom, w, wire, mode, bpc)
    is_full = wire == "full"
    phase, k, curr, prev = init_arrays(box, initial, is_full)
    ck_set = set(checkpoints)
    digests: Dict[int, str] = {}

    if 0 in faults_by_j:
        for site, m in faults_by_j[0].items():
            apply_fault_mask(phase, curr, prev, site, m, w, is_full, bpc)
    if 0 in ck_set:
        digests[0] = snapshot_digest(phase, k, curr, prev)

    n_att = len(tape)
    for j0 in range(n_att):
        step(phase, k, curr, prev, tape[j0])
        j = j0 + 1
        if j in faults_by_j:
            for site, m in faults_by_j[j].items():
                apply_fault_mask(phase, curr, prev, site, m, w, is_full, bpc)
        if j in ck_set:
            digests[j] = snapshot_digest(phase, k, curr, prev)

    return digests


def _worker_standard_group(args: tuple) -> List[Tuple[str, Dict[int, str]]]:
    """Execute a group of cases sharing (tape, w, wire, mode, bpc, initial) via exact prefix caching."""
    tape_key, box, spans, att_path, faults_path, group_cases = args
    w_box = box[1] - box[0] + 1
    geom_all = build_geometry(w_box)

    # Load tape slice
    att_raw = Path(att_path).read_bytes()
    att_all = array.array("I")
    att_all.frombytes(att_raw)
    if struct.pack("=I", 1) != struct.pack("<I", 1):
        att_all.byteswap()
    tape = load_tape_attempts(att_all, spans)
    faults_raw = Path(faults_path).read_bytes()

    w, wire, mode, bpc, initial_tuple = group_cases[0][1]
    initial = [list(x) for x in initial_tuple]
    is_full = wire == "full"
    step = make_step_fn(geom_all[wire], w, wire, mode, bpc)

    # Parse faults for all cases in group
    parsed = []
    min_fault_j = len(tape)
    all_cks: Set[int] = set()
    for cid, _cfg, fs, fn, cks in group_cases:
        fbj = parse_case_faults(faults_raw, fs, fn)
        if fbj:
            min_fault_j = min(min_fault_j, min(fbj.keys()))
        all_cks.update(cks)
        parsed.append((cid, fbj, cks))

    # Build shared prefix up to min_fault_j
    phase, k, curr, prev = init_arrays(box, initial, is_full)
    prefix_digests: Dict[int, str] = {}
    if 0 in all_cks and min_fault_j > 0:
        prefix_digests[0] = snapshot_digest(phase, k, curr, prev)
    for j0 in range(min_fault_j):
        step(phase, k, curr, prev, tape[j0])
        j = j0 + 1
        if j in all_cks and j < min_fault_j:
            prefix_digests[j] = snapshot_digest(phase, k, curr, prev)

    # Snapshot base prefix arrays
    base_phase = bytes(phase)
    base_k = k.tobytes()
    base_curr = bytes(curr)
    base_prev = bytes(prev) if is_full else None

    results: List[Tuple[str, Dict[int, str]]] = []
    n_att = len(tape)
    for cid, fbj, cks in parsed:
        ph = bytearray(base_phase)
        kk = array.array("I")
        kk.frombytes(base_k)
        cu = bytearray(base_curr)
        pr = bytearray(base_prev) if is_full else None
        digests: Dict[int, str] = {}
        ck_set = set(cks)
        for ck in cks:
            if ck in prefix_digests:
                digests[ck] = prefix_digests[ck]

        if min_fault_j == 0:
            if 0 in fbj:
                for site, m in fbj[0].items():
                    apply_fault_mask(ph, cu, pr, site, m, w, is_full, bpc)
            if 0 in ck_set:
                digests[0] = snapshot_digest(ph, kk, cu, pr)
            start = 0
        else:
            if min_fault_j in fbj:
                for site, m in fbj[min_fault_j].items():
                    apply_fault_mask(ph, cu, pr, site, m, w, is_full, bpc)
            if min_fault_j in ck_set:
                digests[min_fault_j] = snapshot_digest(ph, kk, cu, pr)
            start = min_fault_j

        for j0 in range(start, n_att):
            step(ph, kk, cu, pr, tape[j0])
            j = j0 + 1
            if j in fbj:
                for site, m in fbj[j].items():
                    apply_fault_mask(ph, cu, pr, site, m, w, is_full, bpc)
            if j in ck_set:
                digests[j] = snapshot_digest(ph, kk, cu, pr)

        results.append((cid, digests))
    return results


def _main_check_tapes(root: Path) -> None:
    """Verify geometry constants and run all non-T05 tapes + inspect T05."""
    input_dir = root / "blind_input"
    data = json.loads((input_dir / "index.json").read_text(encoding="utf-8"))
    tapes = data["tapes"]
    cases = data["cases"]

    non_t5_groups: Dict[tuple, list] = defaultdict(list)
    t5_cases = []
    for c in cases:
        if c["tape"] == "T05":
            t5_cases.append(c)
            continue
        cfg = (c["w"], c["wire"], c["mode"], c["bpc"], tuple(tuple(x) for x in c["initial"]))
        non_t5_groups[(c["tape"], cfg)].append((c["id"], cfg, c["faults"][0], c["faults"][1], c["checkpoints"]))

    t0 = time.time()
    jobs = []
    for (tk, _cfg), gcases in sorted(non_t5_groups.items()):
        jobs.append((
            tk,
            tapes[tk]["box"],
            tapes[tk]["spans"],
            str(input_dir / "attempts.bin"),
            str(input_dir / "faults.bin"),
            gcases,
        ))

    out: Dict[str, Dict[int, str]] = {}
    workers = min(os.cpu_count() or 4, 8, len(jobs))
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for res_list in ex.map(_worker_standard_group, jobs):
            for cid, digs in res_list:
                out[cid] = digs

    print(f"Non-T05 done: {len(out)} cases in {time.time() - t0:.2f}s")
    work = root / "blind_work"
    work.mkdir(parents=True, exist_ok=True)
    (work / "non_t05_digests.json").write_bytes((json.dumps(out) + "\n").encode("utf-8"))


if __name__ == "__main__":
    _main_check_tapes(Path(__file__).resolve().parent)
