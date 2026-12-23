#!/usr/bin/env python3
"""20 independent red-team stress tests for Round 31 (BLIND_SPEC.md).

Pure Python 3 standard library only.
Fixed seed: 20261223. Never touches blind_frames.sha256.
"""

from __future__ import annotations

import array
import hashlib
import json
import random
from pathlib import Path
from typing import Dict, List, Set, Tuple

import reproduce_r31 as r31

SEED = 20261223


def _idx(x: int, y: int, d: str, box: List[int]) -> int:
    xmin, xmax, ymin, ymax = box
    w = xmax - xmin + 1
    z = 0 if d == "h" else 1
    return 2 * ((y - ymin) * w + (x - xmin)) + z


def _star(vx: int, vy: int) -> Set[Tuple[int, int, str]]:
    return {(vx, vy, "h"), (vx - 1, vy, "h"), (vx, vy, "n"), (vx, vy - 1, "n")}


def _make_init_list(edges_a, edges_b, w: int, box: List[int]) -> list:
    a_s = set(edges_a)
    b_s = set(edges_b)
    all_e = a_s | b_s
    out = []
    for x, y, d in sorted(all_e):
        av = 1 if (x, y, d) in a_s else 0
        bv = 1 if (x, y, d) in b_s else 0
        val = av | (bv << 1)
        if w == 3:
            val |= (av ^ bv) << 2
        out.append([_idx(x, y, d, box), val])
    return out


def _interior(box: List[int], margin: int = 5) -> List[int]:
    xmin, xmax, ymin, ymax = box
    out = []
    for y in range(ymin + margin, ymax - margin + 1):
        for x in range(xmin + margin, xmax - margin + 1):
            out.append(_idx(x, y, "h", box))
            out.append(_idx(x, y, "n", box))
    return out


def _run_capture(box, w, wire, mode, bpc, initial, tape_list, faults_by_j=None):
    faults_by_j = {} if faults_by_j is None else faults_by_j
    w_box = box[1] - box[0] + 1
    geom = r31.build_geometry(w_box)[wire]
    step = r31.make_step_fn(geom, w, wire, mode, bpc)
    is_full = wire == "full"
    ph, kk, cu, pr = r31.init_arrays(box, initial, is_full)
    counts = {0: 0, 1: 0, 2: 0, 3: 0}
    if 0 in faults_by_j:
        for s, m in faults_by_j[0].items():
            r31.apply_fault_mask(ph, cu, pr, s, m, w, is_full, bpc)
    for j0, i in enumerate(tape_list):
        rc = step(ph, kk, cu, pr, i)
        counts[rc] += 1
        j = j0 + 1
        if j in faults_by_j:
            for s, m in faults_by_j[j].items():
                r31.apply_fault_mask(ph, cu, pr, s, m, w, is_full, bpc)
    return ph, kk, cu, pr, counts


def run_all() -> dict:
    rng = random.Random(SEED)
    tests: List[dict] = []

    def rec(tid: str, name: str, status: str, counterexample: bool, purpose: str, detail: dict):
        tests.append({
            "id": tid,
            "name": name,
            "status": status,
            "counterexample": counterexample,
            "purpose": purpose,
            "detail": detail,
        })

    box_s = [-10, 10, -10, 10]
    w_s = box_s[1] - box_s[0] + 1
    geom_s = r31.build_geometry(w_s)
    ch = _idx(0, 0, "h", box_s)
    cn = _idx(0, 0, "n", box_s)

    # RT01: Geometry cardinalities & symmetry for both full (34,34) and zero (48,44)
    g_ok = (
        len(geom_s["full"][0]["gamma_offs"]) == 34
        and len(geom_s["full"][1]["gamma_offs"]) == 34
        and len(geom_s["zero"][0]["gamma_offs"]) == 48
        and len(geom_s["zero"][1]["gamma_offs"]) == 44
    )
    sym_ok = True
    for wire in ("full", "zero"):
        for z, center in ((0, ch), (1, cn)):
            for o in geom_s[wire][z]["gamma_offs"]:
                nz = (center + o) & 1
                if (-o) not in geom_s[wire][nz]["gamma_offs"]:
                    sym_ok = False
    rec("RT01", "Gamma cardinality & symmetry (full 34/34, zero 48/44)", "PASS" if (g_ok and sym_ok) else "FAIL",
        not (g_ok and sym_ok), "Verify exact handshake neighborhood sizes and symmetry for both wirings.",
        {"card_ok": g_ok, "sym_ok": sym_ok})

    # RT02: Phase codebook decode LUT exhaustiveness (bpc=5 rad=1, bpc=8 rad=2)
    lut5 = r31.PHASE_DECODE_BY_BPC[5]
    lut8 = r31.PHASE_DECODE_BY_BPC[8]
    c5 = {k: lut5.count(k) for k in (-1, 0, 1, 2)}
    c8 = {k: lut8.count(k) for k in (-1, 0, 1, 2)}
    # For bpc=8, ball of radius 2 has 1 + 8 + 28 = 37 words per center; 3*37=111 valid, 256-111=145 invalid.
    ok = (c5 == {-1: 14, 0: 6, 1: 6, 2: 6} and c8 == {-1: 145, 0: 37, 1: 37, 2: 37})
    rec("RT02", "Phase codebook decode spheres (bpc=5 r=1, bpc=8 r=2)", "PASS" if ok else "FAIL", not ok,
        "Verify exact Hamming ball sizes and non-overlapping decode regions.",
        {"bpc5_counts": c5, "bpc8_counts": c8})

    # RT03: bpc=5 2-bit silent mis-decode boundary vs bpc=8 2-bit correction
    # On 00000 (0), flipping bits 0 and 3 (mask 0b10010=18) yields 10010 which decodes to phase 2!
    # On bpc=8 (00000000), ANY 2-bit flip still decodes to phase 0!
    d5_mis = lut5[0b00000 ^ 0b10010]
    b8_all2_ok = all(lut8[(1 << i) | (1 << j)] == 0 for i in range(8) for j in range(i + 1, 8))
    ok = (d5_mis == 2 and b8_all2_ok)
    rec("RT03", "bpc=5 2-bit mis-decode (0->2) vs bpc=8 all-2-bit exact correction", "PASS" if ok else "FAIL", not ok,
        "Attack decoding critical boundary at Hamming weight 2.",
        {"bpc5_0_xor_10010_decodes_to": d5_mis, "bpc8_all_2bit_decode_to_0": b8_all2_ok})

    # RT04: bpc=8 3-bit flip mis-decode / invalid boundary exhaustiveness
    b8_3_counts = {k: 0 for k in (-1, 0, 1, 2)}
    for i in range(8):
        for j in range(i + 1, 8):
            for k in range(j + 1, 8):
                b8_3_counts[lut8[(1 << i) | (1 << j) | (1 << k)]] += 1
    ok = (b8_3_counts[0] == 0 and b8_3_counts[-1] > 0 and (b8_3_counts[1] + b8_3_counts[2]) > 0)
    rec("RT04", "bpc=8 3-bit flip partition (invalid vs silent mis-decode)", "PASS" if ok else "FAIL", not ok,
        "Map exact 3-bit fault outcomes for radius-2 8-bit codebook.",
        {"bpc8_3bit_from_0": b8_3_counts})

    # RT05: Zero-wiring extra Gamma+ neighbor (in Gamma+ \ Gamma) blocks commit!
    gamma_full_h = set(geom_s["full"][0]["gamma_offs"])
    gamma_zero_h = set(geom_s["zero"][0]["gamma_offs"])
    extra_offs = sorted(gamma_zero_h - gamma_full_h)
    extra_site = ch + extra_offs[0]
    init5 = _make_init_list(_star(0, 0), (), 2, box_s)
    # Invalid phase (0b00110) on extra_site: shift = 2*2=4 (full) or 2 (zero)
    _, _, _, _, st_f = _run_capture(box_s, 2, "full", 0, 5, init5, [ch], {0: {extra_site: 0b00110 << 4}})
    _, _, _, _, st_z = _run_capture(box_s, 2, "zero", 0, 5, init5, [ch], {0: {extra_site: 0b00110 << 2}})
    ok = (len(extra_offs) == 14 and st_f[0] == 1 and st_z[2] == 1)
    rec("RT05", "Extra Gamma+ \\ Gamma neighbor blocks zero but not full", "PASS" if ok else "FAIL", not ok,
        "Verify wider handshake radius of zero wiring (48 vs 34) is strictly enforced.",
        {"extra_count_h": len(extra_offs), "full_rc": st_f, "zero_rc": st_z})

    # RT06: Non-flush cross-section δ=2 block & release after neighbor advances
    # Use a neighbor with phase 2 (δ=2 from 0), verify ch blocks; then fault neighbor back to 0, verify ch commits.
    nbr = ch + geom_s["full"][0]["gamma_offs"][0]
    ph6, kk6, _, _, st6 = _run_capture(box_s, 2, "full", 0, 5, init5, [ch, ch],
                                       {0: {nbr: 0b10011 << 4}, 1: {nbr: 0b10011 << 4}})
    ok = (st6[3] == 1 and st6[0] == 1 and kk6[ch] == 1)
    rec("RT06", "Handshake δ=2 block followed by release on neighbor repair", "PASS" if ok else "FAIL", not ok,
        "Check block-then-release boundary when δ changes from 2 to 0.",
        {"rc_counts": st6, "k_center": kk6[ch]})

    # RT07: Multi-address concurrent faults + atomic XOR merge + zero mask + duplicate cancellation
    raw_faults = [
        (0, ch, 0),            # zero mask
        (0, ch, 0b01),         # curr.a flip
        (0, ch, 0b01),         # duplicate -> cancels curr.a!
        (0, cn, 0b10),         # curr.b flip on cn
        (0, ch, 0b100 << 4),   # phase bit 2 flip on ch (HD=1, still decodes 0)
    ]
    # Merge manually
    merged: Dict[int, Dict[int, int]] = {}
    for j, s, m in raw_faults:
        if m:
            merged.setdefault(j, {})[s] = merged.get(j, {}).get(s, 0) ^ m
            if merged[j][s] == 0:
                del merged[j][s]
    ph7, kk7, cu7, _, st7 = _run_capture(box_s, 2, "full", 0, 5, [], [ch], merged)
    # ch curr cancelled to 0; cn curr.b is 2; ch phase HD=1 decodes to 0 and commits to canonical phase 1!
    ok = (cu7[ch] == 0 and cu7[cn] == 2 and st7[0] == 1 and ph7[ch] == r31.PHASE_CODES_BY_BPC[5][1])
    rec("RT07", "Concurrent faults, zero mask, duplicate XOR cancellation", "PASS" if ok else "FAIL", not ok,
        "Verify atomic XOR merge, zero-mask consumption, and self-cancelling duplicate edits.",
        {"merged": merged, "curr_ch": cu7[ch], "curr_cn": cu7[cn], "phase_ch": ph7[ch], "rc": st7})

    # RT08: Exact j=0 fault ordering (before first attempt) vs j=1 (after first attempt)
    _, kk_j0, _, _, st_j0 = _run_capture(box_s, 2, "zero", 0, 5, [], [ch], {0: {ch: 0b00110 << 2}})
    _, kk_j1, _, _, st_j1 = _run_capture(box_s, 2, "zero", 0, 5, [], [ch], {1: {ch: 0b00110 << 2}})
    ok = (kk_j0[ch] == 0 and st_j0[1] == 1 and kk_j1[ch] == 1 and st_j1[0] == 1)
    rec("RT08", "Fault timing boundary: j=0 (before att 1) vs j=1 (after att 1)", "PASS" if ok else "FAIL", not ok,
        "Verify exact SPEC execution order: attempt -> fault(j) -> checkpoint(j).",
        {"j0_k": kk_j0[ch], "j0_rc": st_j0, "j1_k": kk_j1[ch], "j1_rc": st_j1})

    # RT09: Random out-of-order async schedule: full vs zero equivalence (w=2, mode=0, bpc=5)
    b_m = [-9, 9, -9, 9]
    int_s = _interior(b_m, margin=5)
    rand_tape = [rng.choice(int_s) for _ in range(5000)]
    init_m2 = _make_init_list(_star(0, 0) ^ _star(2, 0), _star(1, 0), 2, b_m)
    pf, kf, cf, _, sf = _run_capture(b_m, 2, "full", 0, 5, init_m2, rand_tape)
    pz, kz, cz, _, sz = _run_capture(b_m, 2, "zero", 0, 5, init_m2, rand_tape)
    rec("RT09", "Random async full vs zero (w=2, mode=0, bpc=5, 5000 attempts)",
        "PASS" if (sf[0] > 0 and sz[0] > 0 and sf[3] > 0 and sz[3] > 0 and sf[1] == 0 and sf[2] == 0) else "FAIL",
        not (sf[0] > 0 and sz[0] > 0 and sf[3] > 0 and sz[3] > 0 and sf[1] == 0 and sf[2] == 0),
        "Verify both wirings advance cleanly under heavy out-of-order δ=2 blocking.",
        {"full_rc": sf, "zero_rc": sz, "curr_equal_note": (cf == cz)})

    # RT10: Random out-of-order async schedule: full vs zero (w=3, mode=1, bpc=8)
    init_m3 = _make_init_list(_star(0, 0) ^ _star(2, 0), _star(1, 0), 3, b_m)
    pf10, kf10, cf10, _, sf10 = _run_capture(b_m, 3, "full", 1, 8, init_m3, rand_tape[:3000])
    pz10, kz10, cz10, _, sz10 = _run_capture(b_m, 3, "zero", 1, 8, init_m3, rand_tape[:3000])
    ok = (sf10[0] > 0 and sz10[0] > 0 and sf10[1] == 0 and sz10[1] == 0 and sf10[2] == 0 and sz10[2] == 0)
    rec("RT10", "Random async full vs zero (w=3, mode=1, bpc=8, 3000 attempts)", "PASS" if ok else "FAIL", not ok,
        "Stress mode=1 with 6-vote A/B channels, g_j reconstruction, and 8-bit phases.",
        {"full_rc": sf10, "zero_rc": sz10, "max_k_full": max(kf10), "max_k_zero": max(kz10)})

    # RT11: Determinism check (same inputs yield byte-identical snapshots)
    h_a = r31.snapshot_digest(pf10, kf10, cf10, _) if False else r31.snapshot_digest(pf, kf, cf, None)
    pf2, kf2, cf2, _, _ = _run_capture(b_m, 2, "full", 0, 5, init_m2, rand_tape)
    h_b = r31.snapshot_digest(pf2, kf2, cf2, None)
    rec("RT11", "Replay determinism across repeated invocations", "PASS" if h_a == h_b else "FAIL", h_a != h_b,
        "Verify zero hidden state or non-determinism in replay engine.",
        {"digest_a": h_a[:16], "digest_b": h_b[:16]})

    # RT12: w=3 mode=1 pack(s,t)=(s,t,s^t) invariant under clean async evolution
    # On every committed site in mode=1 w=3, a^b^c must equal 0!
    bad_pack = sum(1 for i in range(len(cf10)) if (((cf10[i] & 1) ^ ((cf10[i] >> 1) & 1) ^ ((cf10[i] >> 2) & 1)) != 0))
    bad_pack_z = sum(1 for i in range(len(cz10)) if (((cz10[i] & 1) ^ ((cz10[i] >> 1) & 1) ^ ((cz10[i] >> 2) & 1)) != 0))
    ok = (bad_pack == 0 and bad_pack_z == 0)
    rec("RT12", "mode=1 w=3 pack invariant (a^b^c == 0) across all sites", "PASS" if ok else "FAIL", not ok,
        "Verify parity-preserving pack(B_i+g_i, A_i) encoding for both full and zero.",
        {"bad_full": bad_pack, "bad_zero": bad_pack_z})

    # RT13: mode=0 vs mode=1 on single-bit curr corruption (w=3, full, bpc=5)
    bad_curr_init = _make_init_list(_star(0, 0), (), 3, box_s)
    # Flip curr.a on ch before attempt 0
    _, _, cu_m0, pr_m0, _ = _run_capture(box_s, 3, "full", 0, 5, bad_curr_init, [ch], {0: {ch: 1}})
    _, _, cu_m1, pr_m1, _ = _run_capture(box_s, 3, "full", 1, 5, bad_curr_init, [ch], {0: {ch: 1}})
    # mode=0 self-bypass preserves corrupted a in new.b; mode=1 re-votes A_i so new.b is clean!
    m0_a_par = (cu_m0[ch] & 1) ^ ((cu_m0[ch] >> 1) & 1) ^ ((cu_m0[ch] >> 2) & 1)
    m1_a_par = (cu_m1[ch] & 1) ^ ((cu_m1[ch] >> 1) & 1) ^ ((cu_m1[ch] >> 2) & 1)
    ok = (m0_a_par == 1 and m1_a_par == 0)
    rec("RT13", "mode=0 bypass vs mode=1 vote-repair on single-bit curr.a fault", "PASS" if ok else "FAIL", not ok,
        "Contrast direct self-bypass (mode=0) against majority-packed publish (mode=1).",
        {"mode0_abc_parity": m0_a_par, "mode1_abc_parity": m1_a_par, "mode0_curr": cu_m0[ch], "mode1_curr": cu_m1[ch]})

    # RT14: Silent 0-1-2 phase deadlock ring (bpc=5 2-bit flip)
    n_a = _idx(0, 0, "h", box_s)
    n_b = _idx(1, 0, "h", box_s)
    n_c = _idx(2, 0, "h", box_s)
    # Put n_a at 0, n_b at 1 (11100), n_c at 2 (10011 -> via 2-bit mis-decode 10010 from 00000)
    f14 = {0: {n_b: 0b11100 << 4, n_c: 0b10010 << 4}}
    ph14, kk14, _, _, st14 = _run_capture(box_s, 2, "full", 0, 5, [], [n_a, n_b, n_c] * 5, f14)
    ok = (st14[0] == 0 and st14[1] == 0 and st14[2] == 0 and st14[3] == 15)
    rec("RT14", "Silent 0-1-2 phase deadlock cycle (zero invalid-codeword alarms)", "PASS" if ok else "FAIL", not ok,
        "Construct a self-sustaining δ=2 deadlock using only legal/radius-1 codewords.",
        {"rc_counts": st14, "k_abc": [kk14[n_a], kk14[n_b], kk14[n_c]]})

    # RT15: Invalid phase codeword diffusion wave (local stall without global stop)
    far = _idx(8, 8, "h", box_s)
    inv_val = 0b00001110  # HD=3 from 0, HD=3 from 248, HD=4 from 199 -> strictly invalid!
    _, kk15, _, _, st15 = _run_capture(box_s, 2, "zero", 1, 8, [], [ch, ch + 2, far, far],
                                       {0: {ch: inv_val << 2}})
    inv_ok = (lut8[inv_val] == -1)
    ok = (inv_ok and kk15[ch] == 0 and kk15[ch + 2] == 0 and kk15[far] == 1 and st15[1] == 1 and st15[2] == 1 and st15[3] == 1)
    rec("RT15", "bpc=8 invalid phase local stall while far site advances", "PASS" if ok else "FAIL", not ok,
        "Verify invalid 8-bit codeword halts self + Gamma+ neighbors while distant site runs.",
        {"raw_invalid": inv_val, "decoded": lut8[inv_val], "rc": st15, "k_far": kk15[far]})

    # RT16: Fault mask bit-layout isolation (curr vs prev vs phase) for full & zero
    # w=3, full, bpc=8: mask bits curr=[0..2], prev=[3..5], phase=[6..13]
    # w=3, zero, bpc=8: mask bits curr=[0..2], phase=[3..10]
    m_full = (0b101) | (0b011 << 3) | (0b11111000 << 6)
    m_zero = (0b101) | (0b11111000 << 3)
    phf16, _, cuf16, prf16, _ = _run_capture(box_s, 3, "full", 0, 8, [], [], {0: {ch: m_full}})
    phz16, _, cuz16, _, _ = _run_capture(box_s, 3, "zero", 0, 8, [], [], {0: {ch: m_zero}})
    ok = (cuf16[ch] == 5 and prf16[ch] == 3 and phf16[ch] == 0b11111000
          and cuz16[ch] == 5 and phz16[ch] == 0b11111000)
    rec("RT16", "Fault mask bit-layout alignment (curr/prev/phase, w=3, bpc=8)", "PASS" if ok else "FAIL", not ok,
        "Verify LSB-to-MSB packing of fault masks for both full and zero.",
        {"full": [cuf16[ch], prf16[ch], phf16[ch]], "zero": [cuz16[ch], phz16[ch]]})

    # RT17: Snapshot binary format exact byte-level verification (<BIB vs <BIBB)
    b17 = [0, 1, 0, 0]  # 4 sites
    ph_f, k_f, c_f, p_f = r31.init_arrays(b17, [[1, 5]], True)
    ph_f[1] = 0b11100
    k_f[1] = 0x01020304
    p_f[1] = 3
    bf = r31.snapshot_bytes(ph_f, k_f, c_f, p_f)
    bz = r31.snapshot_bytes(ph_f, k_f, c_f, None)
    # Site 1 starts at offset 7 (full) or 6 (zero)
    ok = (
        len(bf) == 4 * 7 and len(bz) == 4 * 6
        and bf[7:14] == bytes([28, 4, 3, 2, 1, 5, 3])
        and bz[6:12] == bytes([28, 4, 3, 2, 1, 5])
    )
    rec("RT17", "Snapshot binary encoding <BIB and <BIBB exact byte layout", "PASS" if ok else "FAIL", not ok,
        "Verify little-endian u32 k, raw u8 phase/curr/prev, zero padding/headers.",
        {"full_len": len(bf), "zero_len": len(bz), "site1_full_hex": bf[7:14].hex(), "site1_zero_hex": bz[6:12].hex()})

    # RT18: Bounded skew |k[u]-k[v]| <= 1 across Gamma+ neighbors under random async (zero)
    geom_m = r31.build_geometry(b_m[1] - b_m[0] + 1)
    max_sk = 0
    for i in int_s:
        z = i & 1
        for o in geom_m["zero"][z]["gamma_offs"]:
            d = abs(kz10[i] - kz10[i + o])
            if d > max_sk:
                max_sk = d
    ok_sk = (max_sk <= 1)
    rec("RT18", "Bounded Gamma+ neighbor skew |k[u]-k[v]| <= 1 (zero wiring)", "PASS" if ok_sk else "FAIL", not ok_sk,
        "Verify asynchronous handshake prevents any neighbor from running >1 step ahead.",
        {"max_skew": max_sk})

    # RT19: Prefix-cache equivalence vs naive attempt-by-attempt replay on real T01 case
    root = Path(__file__).resolve().parent
    idx_data = json.loads((root / "blind_input" / "index.json").read_text(encoding="utf-8"))
    att_all = array.array("I")
    att_all.frombytes((root / "blind_input" / "attempts.bin").read_bytes())
    faults_raw = (root / "blind_input" / "faults.bin").read_bytes()
    t1_cases = [c for c in idx_data["cases"] if c["tape"] == "T01"][:2]
    non_t5_digs = json.loads((root / "blind_work" / "non_t05_digests.json").read_text(encoding="utf-8"))
    mm19 = 0
    for tc in t1_cases:
        tm = idx_data["tapes"]["T01"]
        tape = r31.load_tape_attempts(att_all, tm["spans"])
        fbj = r31.parse_case_faults(faults_raw, tc["faults"][0], tc["faults"][1])
        naive = r31.replay_case_naive(tape, tm["box"], tc["w"], tc["wire"], tc["mode"], tc["bpc"], tc["initial"], fbj, tc["checkpoints"])
        for ck in tc["checkpoints"]:
            if naive[ck] != non_t5_digs[tc["id"]][str(ck)]:
                mm19 += 1
    rec("RT19", "Prefix-cache vs naive replay cross-check on T01 cases", "PASS" if mm19 == 0 else "FAIL", mm19 != 0,
        "Cross-check accelerated prefix-cached digests against strictly naive replay.",
        {"checked_cases": len(t1_cases), "mismatches": mm19})

    # RT20: Empty initial state stability across all 4 (wire, mode) combos
    empty_ok = True
    for wire in ("full", "zero"):
        for mode in (0, 1):
            _, kk20, cu20, pr20, st20 = _run_capture(b_m, 3, wire, mode, 8, [], rand_tape[:500])
            if any(cu20) or (pr20 is not None and any(pr20)) or st20[1] or st20[2]:
                empty_ok = False
    rec("RT20", "All-zero state stability across all 4 (wire, mode) combinations", "PASS" if empty_ok else "FAIL", not empty_ok,
        "Verify zero state stays strictly zero under arbitrary async orderings.",
        {"all_zero_preserved": empty_ok})

    return {
        "seed": SEED,
        "total_tests": len(tests),
        "passed": sum(1 for t in tests if t["status"] == "PASS"),
        "failed": sum(1 for t in tests if t["status"] != "PASS"),
        "counterexamples": sum(1 for t in tests if t["counterexample"]),
        "tests": tests,
    }


def main() -> None:
    root = Path(__file__).resolve().parent
    res = run_all()
    out_json = root / "redteam_r31_results.json"
    out_json.write_bytes((json.dumps(res, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"Red-team tests: {res['total_tests']}, passed: {res['passed']}, failed: {res['failed']}, counterexamples: {res['counterexamples']}")
    for t in res["tests"]:
        print(f"  {t['id']} [{t['status']}] {t['name']} -> {t['detail']}")
    print(f"Wrote: {out_json}")


if __name__ == "__main__":
    main()
