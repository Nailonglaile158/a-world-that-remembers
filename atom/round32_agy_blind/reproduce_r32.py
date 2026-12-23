#!/usr/bin/env python3
"""Independent from-scratch black-box replay engine for Round 32 (BLIND_SPEC.md).

Pure Python 3 standard library only.
"""

from __future__ import annotations

import array
import hashlib
import json
import os
import struct
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

PHASE_CODES = {
    5: (0b00000, 0b11100, 0b10011),
    8: (0b00000000, 0b11111000, 0b11000111),
}
PHASE_RADIUS = {5: 1, 8: 2}


def _make_decode_table(bpc: int) -> Tuple[int, ...]:
    codes = PHASE_CODES[bpc]
    rad = PHASE_RADIUS[bpc]
    table = []
    for raw in range(1 << bpc):
        hits = [p for p, cw in enumerate(codes) if bin(raw ^ cw).count("1") <= rad]
        table.append(hits[0] if len(hits) == 1 else -1)
    return tuple(table)


PHASE_DECODE = {
    5: _make_decode_table(5),
    8: _make_decode_table(8),
}


def build_wiring(box_width: int) -> dict:
    """Build local relative offsets and voting recipes for `full` and `zero`."""
    def offset(dx: int, dy: int, dz: int, self_z: int) -> int:
        return 2 * (dy * box_width + dx) + (dz - self_z)

    def face_other3(fx: int, fy: int, ex: int, ey: int, ez: int):
        edges = ((fx, fy, 0), (fx + 1, fy, 1), (fx, fy + 1, 0), (fx, fy, 1))
        return tuple(e for e in edges if e != (ex, ey, ez))

    def adj_other3(ex: int, ey: int, ez: int):
        if ez == 0:
            return (face_other3(ex, ey, ex, ey, ez), face_other3(ex, ey - 1, ex, ey, ez))
        return (face_other3(ex, ey, ex, ey, ez), face_other3(ex - 1, ey, ex, ey, ez))

    def W_edges(ex: int, ey: int, ez: int) -> List[Tuple[int, int, int]]:
        f1, f2 = adj_other3(ex, ey, ez)
        res = [(ex, ey, ez)]
        for e in f1 + f2:
            if e not in res:
                res.append(e)
        return res

    def psi_inputs(vx: int, vy: int) -> List[Tuple[int, int, int]]:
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

    data_full: Dict[int, Set[Tuple[int, int, int]]] = {
        0: {(dx, dy, 0) for dx in range(-2, 3) for dy in range(-1, 2)}
        | {(dx, dy, 1) for dx in range(-2, 4) for dy in range(-1, 1)},
        1: {(dx, dy, 0) for dx in range(-2, 2) for dy in range(-1, 3)}
        | {(dx, dy, 1) for dx in range(-2, 3) for dy in range(-1, 2)},
    }

    data_zero: Dict[int, Set[Tuple[int, int, int]]] = {}
    for z in (0, 1):
        u: Set[Tuple[int, int, int]] = set()
        for jx, jy, jz in W_edges(0, 0, z):
            for dx, dy, tz in data_full[jz]:
                u.add((jx + dx, jy + dy, tz))
        data_zero[z] = u

    def make_gamma(dmap: Dict[int, Set[Tuple[int, int, int]]]) -> Dict[int, Tuple[int, ...]]:
        out: Dict[int, Tuple[int, ...]] = {}
        for z in (0, 1):
            nbrs = set(dmap[z])
            for oz in (0, 1):
                for dx, dy, tz in dmap[oz]:
                    if tz == z:
                        nbrs.add((-dx, -dy, oz))
            nbrs.discard((0, 0, z))
            out[z] = tuple(sorted(offset(dx, dy, nz, z) for dx, dy, nz in nbrs))
        return out

    g_full = make_gamma(data_full)
    g_zero = make_gamma(data_zero)
    assert len(g_full[0]) == 34 and len(g_full[1]) == 34
    assert len(g_zero[0]) == 48 and len(g_zero[1]) == 44

    def compile_one(wire: str) -> dict:
        dmap = data_full if wire == "full" else data_zero
        gmap = g_full if wire == "full" else g_zero
        res = {}
        for z in (0, 1):
            ws = W_edges(0, 0, z)
            targets = ws if wire == "zero" else [(0, 0, z)]

            a_edges: List[Tuple[int, int, int]] = [(0, 0, z)]
            a_pos: Dict[Tuple[int, int, int], int] = {(0, 0, z): 0}

            def reg(e: Tuple[int, int, int]) -> int:
                p = a_pos.get(e)
                if p is None:
                    p = len(a_edges)
                    a_pos[e] = p
                    a_edges.append(e)
                return p

            g_recs = []
            for tx, ty, tz in targets:
                v = (tx, ty)
                t = (tx + 1, ty) if tz == 0 else (tx, ty + 1)
                pe_v = psi_inputs(v[0], v[1])
                pe_t = psi_inputs(t[0], t[1])
                uq: List[Tuple[int, int, int]] = []
                qm: Dict[Tuple[int, int, int], int] = {}
                for qe in pe_v + pe_t:
                    if qe not in qm:
                        qm[qe] = len(uq)
                        uq.append(qe)
                qrecs = []
                for qe in uq:
                    assert qe in dmap[z], f"{wire} z={z}: missing q edge {qe}"
                    f1, f2 = adj_other3(qe[0], qe[1], qe[2])
                    for fe in f1 + f2:
                        assert fe in dmap[z], f"{wire} z={z}: missing vote edge {fe}"
                    qrecs.append((
                        reg(qe),
                        reg(f1[0]), reg(f1[1]), reg(f1[2]),
                        reg(f2[0]), reg(f2[1]), reg(f2[2]),
                    ))
                g_recs.append((
                    tuple(qrecs),
                    tuple(qm[e] for e in pe_v),
                    tuple(qm[e] for e in pe_t),
                ))

            w_a_idx = tuple(reg(e) for e in ws)
            w_offs = tuple(offset(dx, dy, nz, z) for dx, dy, nz in ws)
            a_offs = tuple(offset(dx, dy, nz, z) for dx, dy, nz in a_edges[1:])
            res[z] = {
                "gamma": gmap[z],
                "a_offs": a_offs,
                "w_offs": w_offs,
                "w_a_idx": w_a_idx,
                "g_recs": tuple(g_recs),
            }
        return res

    return {"full": compile_one("full"), "zero": compile_one("zero")}


def snapshot_bytes(phase: bytearray, k: array.array, curr: bytearray, prev: Optional[bytearray]) -> bytes:
    n = len(phase)
    is_full = prev is not None
    stride = 7 if is_full else 6
    buf = bytearray(n * stride)
    kb = k.tobytes()
    if struct.pack("=I", 1) != struct.pack("<I", 1):
        ka = array.array("I", k)
        ka.byteswap()
        kb = ka.tobytes()
    buf[0::stride] = phase
    buf[1::stride] = kb[0::4]
    buf[2::stride] = kb[1::4]
    buf[3::stride] = kb[2::4]
    buf[4::stride] = kb[3::4]
    buf[5::stride] = curr
    if is_full:
        buf[6::stride] = prev
    return bytes(buf)


def snapshot_digest(phase: bytearray, k: array.array, curr: bytearray, prev: Optional[bytearray]) -> str:
    return hashlib.sha256(snapshot_bytes(phase, k, curr, prev)).hexdigest()


def _eval_g(a0, a1, qrecs, pv_idx, pt_idx, w: int) -> int:
    if w == 2:
        qb = [
            1 if (a0[r0] + (a0[r1] ^ a0[r2] ^ a0[r3]) + (a0[r4] ^ a0[r5] ^ a0[r6])) >= 2 else 0
            for (r0, r1, r2, r3, r4, r5, r6) in qrecs
        ]
    else:
        qb = [
            1 if (
                a0[r0] + (a0[r1] ^ a0[r2] ^ a0[r3]) + (a0[r4] ^ a0[r5] ^ a0[r6])
                + a1[r0] + (a1[r1] ^ a1[r2] ^ a1[r3]) + (a1[r4] ^ a1[r5] ^ a1[r6])
            ) >= 4 else 0
            for (r0, r1, r2, r3, r4, r5, r6) in qrecs
        ]
    l2, l, r, r2, d_b, u_b, dm, um = (qb[i] for i in pv_idx)
    pv = (l2 & l & (1 ^ d_b)) ^ (r & r2) ^ (d_b & u_b & (1 ^ l) & (1 ^ r)) ^ (dm & um & (1 ^ l2) & (1 ^ l))
    l2, l, r, r2, d_b, u_b, dm, um = (qb[i] for i in pt_idx)
    pt = (l2 & l & (1 ^ d_b)) ^ (r & r2) ^ (d_b & u_b & (1 ^ l) & (1 ^ r)) ^ (dm & um & (1 ^ l2) & (1 ^ l))
    return pv ^ pt


def make_step_fn(geom_w: dict, w: int, wire: str, mode: int, bpc: int):
    pdec = PHASE_DECODE[bpc]
    pcodes = PHASE_CODES[bpc]
    is_full = wire == "full"
    is_w3 = w == 3

    g0, g1 = geom_w[0]["gamma"], geom_w[1]["gamma"]
    ao0, ao1 = geom_w[0]["a_offs"], geom_w[1]["a_offs"]
    wo0, wo1 = geom_w[0]["w_offs"], geom_w[1]["w_offs"]
    gr0, gr1 = geom_w[0]["g_recs"], geom_w[1]["g_recs"]
    wa0, wa1 = geom_w[0]["w_a_idx"], geom_w[1]["w_a_idx"]

    def step(phase: bytearray, k: array.array, curr: bytearray, prev: Optional[bytearray], i: int) -> int:
        """0=commit, 1=invalid_self, 2=invalid_nbr, 3=delta2."""
        z = i & 1
        ps = pdec[phase[i]]
        if ps < 0:
            return 1
        for o in (g1 if z else g0):
            pn = pdec[phase[i + o]]
            if pn < 0:
                return 2
            if (pn - ps) % 3 == 2:
                return 3

        cs = curr[i]
        a_s = cs & 1
        b_s = (cs >> 1) & 1
        c_s = (cs >> 2) & 1 if is_w3 else 0

        a0 = [a_s]
        a1 = [b_s ^ c_s] if is_w3 else []

        aoffs = ao1 if z else ao0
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
        g_i = _eval_g(a0, a1, grecs[0][0], grecs[0][1], grecs[0][2], w)

        if mode == 0:
            if is_full:
                prev[i] = cs
            if is_w3:
                curr[i] = (b_s ^ g_i) | (a_s << 1) | ((c_s ^ g_i) << 2)
            else:
                curr[i] = (b_s ^ g_i) | (a_s << 1)
        else:
            wai = wa1 if z else wa0
            if is_w3:
                sa = (
                    a0[wai[0]] + (a0[wai[1]] ^ a0[wai[2]] ^ a0[wai[3]]) + (a0[wai[4]] ^ a0[wai[5]] ^ a0[wai[6]])
                    + a1[wai[0]] + (a1[wai[1]] ^ a1[wai[2]] ^ a1[wai[3]]) + (a1[wai[4]] ^ a1[wai[5]] ^ a1[wai[6]])
                )
                A_i = 1 if sa >= 4 else 0
            else:
                sa = a0[wai[0]] + (a0[wai[1]] ^ a0[wai[2]] ^ a0[wai[3]]) + (a0[wai[4]] ^ a0[wai[5]] ^ a0[wai[6]])
                A_i = 1 if sa >= 2 else 0

            woffs = wo1 if z else wo0
            b0 = [b_s]
            b1 = [a_s ^ c_s] if is_w3 else []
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
                    else:  # delta == 1
                        gj = _eval_g(a0, a1, grecs[idx_w][0], grecs[idx_w][1], grecs[idx_w][2], w)
                        b0.append((val & 1) ^ gj)
                        if is_w3:
                            b1.append((((val >> 1) ^ (val >> 2)) & 1) ^ gj)

            if is_w3:
                sb = (
                    b0[0] + (b0[1] ^ b0[2] ^ b0[3]) + (b0[4] ^ b0[5] ^ b0[6])
                    + b1[0] + (b1[1] ^ b1[2] ^ b1[3]) + (b1[4] ^ b1[5] ^ b1[6])
                )
                B_i = 1 if sb >= 4 else 0
                c0 = B_i ^ g_i
                curr[i] = c0 | (A_i << 1) | ((c0 ^ A_i) << 2)
                if is_full:
                    prev[i] = A_i | (B_i << 1) | ((A_i ^ B_i) << 2)
            else:
                sb = b0[0] + (b0[1] ^ b0[2] ^ b0[3]) + (b0[4] ^ b0[5] ^ b0[6])
                B_i = 1 if sb >= 2 else 0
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
    wm = (1 << w) - 1
    cm = mask & wm
    if cm:
        curr[site] ^= cm
    shift = w
    if is_full:
        pm = (mask >> shift) & wm
        if pm:
            prev[site] ^= pm
        shift += w
    phm = (mask >> shift) & ((1 << bpc) - 1)
    if phm:
        phase[site] ^= phm


def init_arrays(box: List[int], initial: list, is_full: bool):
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


def load_tape(att_all: array.array, spans: list) -> array.array:
    out = array.array("I")
    for off, n in spans:
        out.extend(att_all[off : off + n])
    return out


def parse_faults(faults_raw: bytes, fs: int, fn: int) -> Tuple[Dict[int, Dict[int, int]], int]:
    """Return ({j: {site: merged_xor_mask}}, zero_mask_count)."""
    by_j: Dict[int, Dict[int, int]] = {}
    zeros = 0
    base = fs * 16
    for r in range(fn):
        j, site, mask = struct.unpack_from("<QII", faults_raw, base + r * 16)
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


def replay_naive(
    tape: array.array,
    box: List[int],
    w: int,
    wire: str,
    mode: int,
    bpc: int,
    initial: list,
    faults_by_j: Dict[int, Dict[int, int]],
    checkpoints: List[int],
) -> Tuple[Dict[int, str], Dict[str, int]]:
    w_box = box[1] - box[0] + 1
    geom_w = build_wiring(w_box)[wire]
    step = make_step_fn(geom_w, w, wire, mode, bpc)
    is_full = wire == "full"
    ph, kk, cu, pr = init_arrays(box, initial, is_full)
    ck_set = set(checkpoints)
    digs: Dict[int, str] = {}
    rc_cnt = [0, 0, 0, 0]

    if 0 in faults_by_j:
        for s, m in faults_by_j[0].items():
            apply_fault_mask(ph, cu, pr, s, m, w, is_full, bpc)
    if 0 in ck_set:
        digs[0] = snapshot_digest(ph, kk, cu, pr)

    for j0 in range(len(tape)):
        rc = step(ph, kk, cu, pr, tape[j0])
        rc_cnt[rc] += 1
        j = j0 + 1
        if j in faults_by_j:
            for s, m in faults_by_j[j].items():
                apply_fault_mask(ph, cu, pr, s, m, w, is_full, bpc)
        if j in ck_set:
            digs[j] = snapshot_digest(ph, kk, cu, pr)

    stats = {
        "attempts": len(tape),
        "commits": rc_cnt[0],
        "blocks_invalid_self": rc_cnt[1],
        "blocks_invalid_nbr": rc_cnt[2],
        "blocks_delta2": rc_cnt[3],
        "max_k": max(kk) if kk else 0,
    }
    return digs, stats


def _worker_case(args: tuple):
    c, tm, att_path, faults_path = args
    att_all = array.array("I")
    att_all.frombytes(Path(att_path).read_bytes())
    if struct.pack("=I", 1) != struct.pack("<I", 1):
        att_all.byteswap()
    tape = load_tape(att_all, tm["spans"])
    faults_raw = Path(faults_path).read_bytes()
    fbj, zeros = parse_faults(faults_raw, c["faults"][0], c["faults"][1])
    digs, stats = replay_naive(
        tape, tm["box"], c["w"], c["wire"], c["mode"], c["bpc"], c["initial"], fbj, c["checkpoints"]
    )
    stats["zero_fault_records"] = zeros
    stats["fault_records_total"] = c["faults"][1]
    return c["id"], c["tape"], c["checkpoints"], digs, stats


def main() -> None:
    root = Path(__file__).resolve().parent
    inp = root / "blind_input"
    data = json.loads((inp / "index.json").read_text(encoding="utf-8"))
    tapes = data["tapes"]
    cases = data["cases"]
    att_path = str(inp / "attempts.bin")
    faults_path = str(inp / "faults.bin")

    t0 = time.time()
    jobs = [(c, tapes[c["tape"]], att_path, faults_path) for c in cases]
    workers = min(os.cpu_count() or 4, 8, len(jobs))
    results = {}
    stats_all = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for cid, tk, cks, digs, stats in ex.map(_worker_case, jobs):
            results[cid] = (cks, digs)
            stats_all.append({"id": cid, "tape": tk, **stats})

    lines = []
    for c in cases:
        cid = c["id"]
        cks, digs = results[cid]
        for ck in sorted(cks):
            lines.append(f"{digs[ck]}  {cid}/{ck}\n")

    out_sha = root / "blind_frames.sha256"
    out_sha.write_bytes("".join(lines).encode("utf-8"))
    sha_hex = hashlib.sha256(out_sha.read_bytes()).hexdigest()

    work = root / "blind_work"
    work.mkdir(parents=True, exist_ok=True)
    (work / "replay_stats.json").write_bytes((json.dumps(stats_all, indent=2) + "\n").encode("utf-8"))

    tot_inv_s = sum(s["blocks_invalid_self"] for s in stats_all)
    tot_inv_n = sum(s["blocks_invalid_nbr"] for s in stats_all)
    tot_d2 = sum(s["blocks_delta2"] for s in stats_all)
    tot_zero_f = sum(s["zero_fault_records"] for s in stats_all)
    print(f"Done: {len(cases)} cases, {len(lines)} checkpoints in {time.time()-t0:.2f}s (100% naive replay, 0 approximations)")
    print(f"blind_frames.sha256 SHA-256: {sha_hex}")
    print(f"Totals: invalid_self={tot_inv_s}, invalid_nbr={tot_inv_n}, delta2={tot_d2}, zero_fault_records={tot_zero_f}")


if __name__ == "__main__":
    main()
