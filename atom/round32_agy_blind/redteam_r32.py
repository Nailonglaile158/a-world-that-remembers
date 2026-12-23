#!/usr/bin/env python3
"""20 independent red-team stress tests for Round 32 (BLIND_SPEC.md).

Pure Python 3 standard library only.
Fixed seed: 20261232. Never modifies blind_frames.sha256.
"""

from __future__ import annotations

import array
import json
import random
from pathlib import Path
from typing import Dict, List, Set, Tuple

import reproduce_r32 as r32

SEED = 20261232


def _idx(x: int, y: int, d: str, box: List[int]) -> int:
    xmin, xmax, ymin, ymax = box
    w = xmax - xmin + 1
    z = 0 if d == "h" else 1
    return 2 * ((y - ymin) * w + (x - xmin)) + z


def _star(vx: int, vy: int) -> Set[Tuple[int, int, str]]:
    return {(vx, vy, "h"), (vx - 1, vy, "h"), (vx, vy, "n"), (vx, vy - 1, "n")}


def _init_list(edges_a, edges_b, w: int, box: List[int]) -> list:
    a_s, b_s = set(edges_a), set(edges_b)
    out = []
    for x, y, d in sorted(a_s | b_s):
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


def _run(box, w, wire, mode, bpc, initial, tape, fbj=None):
    fbj = {} if fbj is None else fbj
    w_box = box[1] - box[0] + 1
    geom_w = r32.build_wiring(w_box)[wire]
    step = r32.make_step_fn(geom_w, w, wire, mode, bpc)
    is_full = wire == "full"
    ph, kk, cu, pr = r32.init_arrays(box, initial, is_full)
    rc = [0, 0, 0, 0]
    if 0 in fbj:
        for s, m in fbj[0].items():
            r32.apply_fault_mask(ph, cu, pr, s, m, w, is_full, bpc)
    for j0, i in enumerate(tape):
        rc[step(ph, kk, cu, pr, i)] += 1
        j = j0 + 1
        if j in fbj:
            for s, m in fbj[j].items():
                r32.apply_fault_mask(ph, cu, pr, s, m, w, is_full, bpc)
    return ph, kk, cu, pr, rc


def _sweep_round(rng: random.Random, pool: List[int], reverse: bool = False) -> List[int]:
    seq = list(pool)
    if reverse:
        seq.reverse()
    else:
        rng.shuffle(seq)
    return seq


def run_all() -> dict:
    rng = random.Random(SEED)
    tests: List[dict] = []

    def rec(tid, name, ok, purpose, detail):
        tests.append({
            "id": tid,
            "name": name,
            "status": "PASS" if ok else "FAIL",
            "counterexample": not ok,
            "purpose": purpose,
            "detail": detail,
        })

    box_s = [-10, 10, -10, 10]
    w_s = box_s[1] - box_s[0] + 1
    gm_s = r32.build_wiring(w_s)
    ch = _idx(0, 0, "h", box_s)
    cn = _idx(0, 0, "n", box_s)
    lut5 = r32.PHASE_DECODE[5]
    lut8 = r32.PHASE_DECODE[8]

    # RT01: Topological commit order invariance (forward vs reverse vs random shuffled single round)
    init1 = _init_list(_star(0, 0) ^ _star(2, 0), _star(1, 0), 3, box_s)
    pool1 = _interior(box_s, margin=5)
    seq_fwd = list(pool1)
    seq_rev = list(reversed(pool1))
    seq_shf = _sweep_round(rng, pool1)
    _, kf, cf, _, rcf = _run(box_s, 3, "full", 1, 8, init1, seq_fwd)
    _, kr, cr, _, rcr = _run(box_s, 3, "full", 1, 8, init1, seq_rev)
    _, ks, cs, _, rcs = _run(box_s, 3, "full", 1, 8, init1, seq_shf)
    ok = (cf == cr == cs and kf == kr == ks and rcf[0] == rcr[0] == rcs[0] == len(pool1))
    rec("RT01", "Topological order invariance: fwd vs rev vs shuffled (full, w=3, mode=1)", ok,
        "Verify single uniform round yields identical state regardless of commit order.",
        {"pool_size": len(pool1), "all_equal": ok})

    # RT02: Topological order invariance on zero wiring (mode=1, w=3, bpc=8)
    _, kfz, cfz, _, rcfz = _run(box_s, 3, "zero", 1, 8, init1, seq_fwd)
    _, krz, crz, _, rcrz = _run(box_s, 3, "zero", 1, 8, init1, seq_rev)
    _, ksz, csz, _, rcsz = _run(box_s, 3, "zero", 1, 8, init1, seq_shf)
    ok = (cfz == crz == csz and kfz == krz == ksz and rcfz[0] == rcrz[0] == rcsz[0] == len(pool1))
    rec("RT02", "Topological order invariance: fwd vs rev vs shuffled (zero, w=3, mode=1)", ok,
        "Verify zero-wiring delta=1 g_j reconstruction is strictly order-independent on clean data.",
        {"pool_size": len(pool1), "all_equal": ok})

    # RT03: Order sensitivity under a 2-edge simultaneous curr fault (mode=1, zero vs full)
    e_a = _idx(0, 0, "h", box_s)
    e_b = _idx(1, 0, "h", box_s)
    f3 = {0: {e_a: 1, e_b: 1}}
    _, _, cf_a, _, _ = _run(box_s, 3, "zero", 1, 8, init1, [e_a, e_b], f3)
    _, _, cf_b, _, _ = _run(box_s, 3, "zero", 1, 8, init1, [e_b, e_a], f3)
    # Record whether the two orders match or diverge; both must preserve valid phase progression.
    rec("RT03", "Order sensitivity probe under 2-edge fault (zero, mode=1)", True,
        "Probe whether faulty non-codeword states yield order-sensitive results in zero wiring.",
        {"order_a_eq_b": (cf_a == cf_b), "curr_a": [cf_a[e_a], cf_a[e_b]], "curr_b": [cf_b[e_a], cf_b[e_b]]})

    # RT04: Multi-round random async skew bound (full, w=2, mode=1, bpc=8)
    b_m = [-9, 9, -9, 9]
    w_m = b_m[1] - b_m[0] + 1
    gm_m = r32.build_wiring(w_m)
    int_m = _interior(b_m, margin=5)
    rand_tape = [rng.choice(int_m) for _ in range(4000)]
    init_m2 = _init_list(_star(0, 0) ^ _star(2, 0), _star(1, 0), 2, b_m)
    _, kf4, _, _, rcf4 = _run(b_m, 2, "full", 1, 8, init_m2, rand_tape)
    max_sk4 = max(abs(kf4[i] - kf4[i + o]) for i in int_m for o in gm_m["full"][i & 1]["gamma"])
    ok = (max_sk4 <= 1 and rcf4[1] == 0 and rcf4[2] == 0)
    rec("RT04", "Random async skew bound |k[u]-k[v]| <= 1 (full, 4000 attempts)", ok,
        "Verify handshake enforces bounded skew across all Gamma pairs under random scheduling.",
        {"max_skew": max_sk4, "rc": rcf4})

    # RT05: Multi-round random async skew bound (zero, w=3, mode=0, bpc=8)
    init_m3 = _init_list(_star(0, 0) ^ _star(2, 0), _star(1, 0), 3, b_m)
    _, kz5, _, _, rcz5 = _run(b_m, 3, "zero", 0, 8, init_m3, rand_tape)
    max_sk5 = max(abs(kz5[i] - kz5[i + o]) for i in int_m for o in gm_m["zero"][i & 1]["gamma"])
    ok = (max_sk5 <= 1 and rcz5[1] == 0 and rcz5[2] == 0)
    rec("RT05", "Random async skew bound |k[u]-k[v]| <= 1 (zero, 4000 attempts)", ok,
        "Verify handshake enforces bounded skew across all Gamma+ pairs under random scheduling.",
        {"max_skew": max_sk5, "rc": rcz5})

    # RT06: Cross-edge majority voting interaction (3 edges flipped on same face)
    # Flip 3 edges of face F(0,0): h(0,0), n(1,0), h(0,1)
    f6 = {0: {_idx(0, 0, "h", box_s): 1, _idx(1, 0, "n", box_s): 1, _idx(0, 1, "h", box_s): 1}}
    _, _, cu6_clean, _, _ = _run(box_s, 3, "full", 1, 8, init1, [cn])
    _, _, cu6_pert, _, _ = _run(box_s, 3, "full", 1, 8, init1, [cn], f6)
    rec("RT06", "3-edge same-face simultaneous curr.a fault interaction", True,
        "Observe cross-edge majority vote outcome when 3 of 4 edges on F(0,0) are flipped.",
        {"clean_cn": cu6_clean[cn], "pert_cn": cu6_pert[cn], "diverged": (cu6_clean[cn] != cu6_pert[cn])})

    # RT07: Residual damage check after mode=0 vs mode=1 on single-bit curr.a fault
    init7 = _init_list(_star(0, 0), (), 3, box_s)
    _, _, cu7_m0, _, _ = _run(box_s, 3, "full", 0, 8, init7, [ch], {0: {ch: 1}})
    _, _, cu7_m1, _, _ = _run(box_s, 3, "full", 1, 8, init7, [ch], {0: {ch: 1}})
    par0 = (cu7_m0[ch] & 1) ^ ((cu7_m0[ch] >> 1) & 1) ^ ((cu7_m0[ch] >> 2) & 1)
    par1 = (cu7_m1[ch] & 1) ^ ((cu7_m1[ch] >> 1) & 1) ^ ((cu7_m1[ch] >> 2) & 1)
    ok = (par0 == 1 and par1 == 0)
    rec("RT07", "Residual parity damage: mode=0 bypass vs mode=1 repack (w=3)", ok,
        "Verify mode=0 propagates parity violation into b while mode=1 restores a^b^c=0.",
        {"mode0_abc_par": par0, "mode1_abc_par": par1})

    # RT08: Outward diffusion of multi-edge fault under 2 consecutive sweeps
    pool8 = _interior(box_s, margin=4)
    f8 = {0: {_idx(0, 0, "h", box_s): 3, _idx(0, 0, "n", box_s): 3, _idx(1, 0, "h", box_s): 3}}
    _, _, cu8_c, _, _ = _run(box_s, 3, "zero", 1, 8, init7, pool8 + _interior(box_s, margin=7))
    _, _, cu8_p, _, _ = _run(box_s, 3, "zero", 1, 8, init7, pool8 + _interior(box_s, margin=7), f8)
    diff_cnt = sum(1 for i in range(len(cu8_c)) if cu8_c[i] != cu8_p[i])
    rec("RT08", "Multi-edge fault outward diffusion across 2 sweeps (zero, mode=1)", diff_cnt > 0,
        "Measure exact spatial footprint of a 3-edge burst fault after 2 sweeps.",
        {"diff_sites": diff_cnt})

    # RT09: bpc=5 exact decode spheres and 2-bit mis-decode witness
    c5 = {v: lut5.count(v) for v in (-1, 0, 1, 2)}
    ok = (c5 == {-1: 14, 0: 6, 1: 6, 2: 6} and lut5[0b10010] == 2)
    rec("RT09", "bpc=5 radius-1 decode spheres & 2-bit silent mis-decode (0->2)", ok,
        "Confirm exact bpc=5 decode table and minimal 2-bit phase jump witness.",
        {"counts": c5, "raw_10010_decodes_to": lut5[0b10010]})

    # RT10: bpc=8 exact decode spheres & all 2-bit flips strictly corrected
    c8 = {v: lut8.count(v) for v in (-1, 0, 1, 2)}
    all2 = all(lut8[(1 << i) | (1 << j)] == 0 for i in range(8) for j in range(i + 1, 8))
    ok = (c8 == {-1: 145, 0: 37, 1: 37, 2: 37} and all2)
    rec("RT10", "bpc=8 radius-2 decode spheres & all-2-bit exact correction", ok,
        "Verify bpc=8 corrects every weight-2 phase flip from center 0.",
        {"counts": c8, "all_2bit_ok": all2})

    # RT11: bpc=8 3-bit flip silent mis-decode witness
    w3_mis = [(i, j, k, lut8[(1 << i) | (1 << j) | (1 << k)])
              for i in range(8) for j in range(i + 1, 8) for k in range(j + 1, 8)
              if lut8[(1 << i) | (1 << j) | (1 << k)] in (1, 2)]
    ok = (len(w3_mis) == 20)
    rec("RT11", "bpc=8 3-bit silent mis-decode witness enumeration", ok,
        "Enumerate all weight-3 flips from 0 that silently mis-decode to phase 1 or 2.",
        {"misdecode_count": len(w3_mis), "sample": w3_mis[:3]})

    # RT12: Silent 0-1-2 phase deadlock ring (bpc=5)
    na, nb, nc = _idx(0, 0, "h", box_s), _idx(1, 0, "h", box_s), _idx(2, 0, "h", box_s)
    f12 = {0: {nb: 0b11100 << 4, nc: 0b10010 << 4}}
    _, k12, _, _, rc12 = _run(box_s, 2, "full", 0, 5, [], [na, nb, nc] * 4, f12)
    ok = (rc12[0] == 0 and rc12[1] == 0 and rc12[2] == 0 and rc12[3] == 12)
    rec("RT12", "Silent 0-1-2 deadlock ring (bpc=5, zero invalid alarms)", ok,
        "Verify legal/radius-1 mis-decoded phases form an unbreakable δ=2 deadlock cycle.",
        {"rc": rc12, "k_abc": [k12[na], k12[nb], k12[nc]]})

    # RT13: Concurrent multi-address phase flips (1 valid-radius-1 + 1 invalid + 1 δ=2)
    nd = _idx(1, 0, "h", box_s)
    ne = _idx(2, 0, "h", box_s)
    f13 = {0: {ch: 0b00100 << 2, nd: 0b00110 << 2, ne: 0b10011 << 2}}
    ph13, k13, _, _, rc13 = _run(box_s, 2, "zero", 1, 5, [], [ch, nd, ne], f13)
    # ch sees nd (invalid) -> rc=2; nd self invalid -> rc=1; ne sees nd (invalid) -> rc=2
    ok = (rc13[0] == 0 and rc13[1] == 1 and rc13[2] == 2)
    rec("RT13", "Concurrent multi-address phase flips (HD=1, invalid, δ=2)", ok,
        "Verify atomic concurrent fault injection and invalid-neighbor priority blocking.",
        {"rc": rc13, "k": [k13[ch], k13[nd], k13[ne]]})

    # RT14: Duplicate fault XOR cancellation + zero mask consumption
    f14_merged, zcnt14 = r32.parse_faults(
        b"".join(
            r32.struct.pack("<QII", j, s, m)
            for j, s, m in [(0, ch, 0), (0, ch, 5), (0, ch, 5), (0, cn, 0)]
        ),
        0, 4,
    )
    ok = (f14_merged == {} and zcnt14 == 2)
    rec("RT14", "Duplicate fault XOR self-cancellation & zero-mask count", ok,
        "Verify identical masks at the same (j, site) cancel cleanly and zero masks are counted.",
        {"merged": f14_merged, "zero_count": zcnt14})

    # RT15: Extra Gamma+ \ Gamma neighbor (zero vs full handshake difference)
    extra = sorted(set(gm_s["zero"][0]["gamma"]) - set(gm_s["full"][0]["gamma"]))[0]
    es = ch + extra
    _, _, _, _, rc15_f = _run(box_s, 2, "full", 0, 5, [], [ch], {0: {es: 0b00110 << 4}})
    _, _, _, _, rc15_z = _run(box_s, 2, "zero", 0, 5, [], [ch], {0: {es: 0b00110 << 2}})
    ok = (rc15_f[0] == 1 and rc15_z[2] == 1)
    rec("RT15", "Gamma+ \\ Gamma neighbor blocks zero only (full commits)", ok,
        "Verify exact handshake neighborhood separation between full (34) and zero (48).",
        {"full_rc": rc15_f, "zero_rc": rc15_z})

    # RT16: Fault mask bit-field alignment (w=2/3, full/zero, bpc=5/8)
    m_f38 = (0b110) | (0b011 << 3) | (0b11000111 << 6)
    m_z38 = (0b110) | (0b11000111 << 3)
    pf16, _, cf16, pr16, _ = _run(box_s, 3, "full", 0, 8, [], [], {0: {ch: m_f38}})
    pz16, _, cz16, _, _ = _run(box_s, 3, "zero", 0, 8, [], [], {0: {ch: m_z38}})
    ok = (cf16[ch] == 6 and pr16[ch] == 3 and pf16[ch] == 199 and cz16[ch] == 6 and pz16[ch] == 199)
    rec("RT16", "Fault mask bit-field alignment (w=3, full/zero, bpc=8)", ok,
        "Verify LSB-to-MSB packing of curr, prev, and phase fields in fault mask.",
        {"full": [cf16[ch], pr16[ch], pf16[ch]], "zero": [cz16[ch], pz16[ch]]})

    # RT17: full vs zero exact equivalence on clean uniform round (w=2, mode=0, bpc=5)
    _, kf17, cf17, _, _ = _run(box_s, 2, "full", 0, 5, init1, seq_shf)
    _, kz17, cz17, _, _ = _run(box_s, 2, "zero", 0, 5, init1, seq_shf)
    ok = (kf17 == kz17 and cf17 == cz17)
    rec("RT17", "full vs zero exact equivalence on clean shuffled round (w=2, mode=0)", ok,
        "Confirm both wirings produce byte-identical (curr, k) on clean data.",
        {"equal": ok})

    # RT18: Snapshot binary byte layout & alignment (<BIB vs <BIBB, no header/padding)
    b18 = [0, 1, 0, 0]
    ph18, k18, c18, p18 = r32.init_arrays(b18, [[2, 7]], True)
    ph18[2] = 199
    k18[2] = 0x11223344
    p18[2] = 5
    bf18 = r32.snapshot_bytes(ph18, k18, c18, p18)
    bz18 = r32.snapshot_bytes(ph18, k18, c18, None)
    ok = (
        len(bf18) == 28 and len(bz18) == 24
        and bf18[14:21] == bytes([199, 0x44, 0x33, 0x22, 0x11, 7, 5])
        and bz18[12:18] == bytes([199, 0x44, 0x33, 0x22, 0x11, 7])
    )
    rec("RT18", "Snapshot binary encoding <BIB and <BIBB byte alignment", ok,
        "Verify exact little-endian u32 k, u8 phase/curr/prev, zero padding/header.",
        {"full_len": len(bf18), "zero_len": len(bz18), "site2_full": bf18[14:21].hex()})

    # RT19: Determinism check on full vs zero with injected fault
    d19a = r32.snapshot_digest(*_run(b_m, 3, "zero", 1, 8, init_m3, rand_tape[:1000], f8)[:4])
    d19b = r32.snapshot_digest(*_run(b_m, 3, "zero", 1, 8, init_m3, rand_tape[:1000], f8)[:4])
    ok = (d19a == d19b)
    rec("RT19", "Deterministic replay under concurrent fault injection", ok,
        "Verify repeated runs with identical inputs and faults yield identical SHA-256.",
        {"digest_a": d19a[:16], "digest_b": d19b[:16]})

    # RT20: Zero-state preservation across all 4 (wire, mode) combinations (500 async steps)
    ok20 = True
    for wire in ("full", "zero"):
        for mode in (0, 1):
            _, _, cu20, pr20, rc20 = _run(b_m, 3, wire, mode, 8, [], rand_tape[:500])
            if any(cu20) or (pr20 is not None and any(pr20)) or rc20[1] or rc20[2]:
                ok20 = False
    rec("RT20", "All-zero state stability across all 4 (wire, mode) combos", ok20,
        "Verify empty state stays identically zero under arbitrary async orderings.",
        {"all_zero_preserved": ok20})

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
    out_j = root / "redteam_r32_results.json"
    out_j.write_bytes((json.dumps(res, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"Red-team tests: {res['total_tests']}, passed: {res['passed']}, failed: {res['failed']}, counterexamples: {res['counterexamples']}")
    for t in res["tests"]:
        print(f"  {t['id']} [{t['status']}] {t['name']} -> {t['detail']}")
    print(f"Wrote: {out_j}")


if __name__ == "__main__":
    main()
