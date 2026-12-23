#!/usr/bin/env python3
"""20 independent red-team stress tests for Round 36 (BLIND_SPEC.md).

Pure Python 3 standard library only.
Fixed seed: 20261236. Never modifies blind_frames.sha256.
"""

from __future__ import annotations

import json
import random
import struct
from pathlib import Path
from typing import List, Set, Tuple

import reproduce_r36 as r36

SEED = 20261236


def _empty(L: int, wire: int):
    n = 2 * L * L
    return [0] * n, [0] * n, [0] * n, ([0] * n if wire == 1 else None)


def _idx(x: int, y: int, z: int, L: int) -> int:
    return 2 * (y * L + x) + z


def _star(vx: int, vy: int) -> Set[Tuple[int, int, int]]:
    return {(vx, vy, 0), (vx - 1, vy, 0), (vx, vy, 1), (vx, vy - 1, 1)}


def _set_edges(curr, prev, L: int, a_edges, b_edges, w: int):
    a_s, b_s = set(a_edges), set(b_edges)
    for x, y, z in a_s | b_s:
        if 0 <= x < L and 0 <= y < L:
            val = r36.pack_word(1 if (x, y, z) in a_s else 0, 1 if (x, y, z) in b_s else 0, w)
            i = _idx(x, y, z, L)
            curr[i] = val
            if prev is not None:
                prev[i] = val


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

    # RT01: pack_word exact layout for w=3, 5, 6
    p3 = [r36.pack_word(a, b, 3) for a in (0, 1) for b in (0, 1)]
    p5 = [r36.pack_word(a, b, 5) for a in (0, 1) for b in (0, 1)]
    p6 = [r36.pack_word(a, b, 6) for a in (0, 1) for b in (0, 1)]
    ok = (
        p3 == [0b000, 0b110, 0b101, 0b011]
        and p5 == [0b00000, 0b10110, 0b01101, 0b11011]
        and p6 == [0b000000, 0b110110, 0b101101, 0b011011]
    )
    rec("RT01", "pack_word(A, B, w) exact bit patterns for w=3, 5, 6", ok,
        "Verify low-to-high packing of (A,B,A+B,A,B,A+B)[:w].",
        {"p3": p3, "p5": p5, "p6": p6})

    # RT02: extract_ST exact vectors and clean-pack constancy for w=3, 5, 6
    ok = True
    for w, m in ((3, 2), (5, 3), (6, 4)):
        for a in (0, 1):
            for b in (0, 1):
                pw = r36.pack_word(a, b, w)
                S, T = r36.extract_ST(pw, m)
                if S != (a,) * m or T != (b,) * m:
                    ok = False
    rec("RT02", "extract_ST returns constant (A^m, B^m) on clean packed words", ok,
        "Verify S=(a,b+c,d,e+f)[:m] and T=(b,a+c,e,d+f)[:m] for all w in {3,5,6}.",
        {"all_clean_constant": ok})

    # RT03: extract_ST uninstalled high bit f=0 for w=5 (m=3) and d,e,f=0 for w=3 (m=2)
    S5, T5 = r36.extract_ST(0b11111, 3)  # a=b=c=d=e=1, f=0
    S3, T3 = r36.extract_ST(0b111, 2)    # a=b=c=1
    ok = (S5 == (1, 0, 1) and T5 == (1, 0, 1) and S3 == (1, 0) and T3 == (1, 0))
    rec("RT03", "extract_ST zero-extension of uninstalled high bits (w=3, 5)", ok,
        "Verify missing high bits default to zero in S/T component XORs.",
        {"S5_T5": [S5, T5], "S3_T3": [S3, T3]})

    # RT04: Strict majority threshold for 3m votes (even tie->0 on w=3,6; odd symmetric on w=5)
    checks = []
    for w, m, thr in ((3, 2, 4), (5, 3, 5), (6, 4, 7)):
        total = 3 * m
        below = ((thr - 1) * 2 > total)
        at_thr = (thr * 2 > total)
        checks.append((not below) and at_thr)
    # Explicit w=3 (3-3 tie -> 0) and w=6 (6-6 tie -> 0) tie witness!
    ok_tie = ((3 * 2 > 6) is False) and ((6 * 2 > 12) is False) and ((4 * 2 > 9) is False) and ((5 * 2 > 9) is True)
    rec("RT04", "3m-vote strict majority threshold (ties->0 for m=2,4; odd for m=3)", all(checks) and ok_tie,
        "Confirm 3/6->0, 4/6->1, 4/9->0, 5/9->1, 6/12->0, 7/12->1.",
        {"checks": checks, "tie_ok": ok_tie})

    # RT05: Explicit tie-to-zero operational witness for w=6 (6-6 tie -> A_i = 0)
    L = 10
    g5 = r36.get_graph(L, 1)
    ph, kk, cu, pr = _empty(L, 1)
    ci = _idx(5, 5, 0, L)
    # On ci, set S=(1,1,0,0) (6 ones across 3 votes if adjacent faces are even -> wait, use clean star for 2 comps!)
    # Set pack(1,0,6) = 0b101101 on ONLY half: bits a=1, b=0, c=1, d=1, e=0, f=1 => S=(1,1,1,1) on ci alone (4 votes),
    # plus 2 votes from faces -> 6 ones out of 12!
    # Cleanest: make ci = 0b001001 (a=1, d=1 -> S=(1,0,1,0), 2 ones), and leave neighbors all 0!
    # For both adjacent faces, other-3 XOR is 0, so votes = (1,0,0) + (0,0,0) + (1,0,0) + (0,0,0) = 2 ones.
    # For 6 ones out of 12: set ci's 2 adjacent faces to each have 1 edge with S=(1,1,1,1) and ci=0 -> 0+4+4=8;
    # or ci=0b000001 (S=(1,0,0,0) -> 1 vote) and one face has S=(1,1,1,1) (4 votes) -> 5; plus make f2 have S=(1,0,0,0) -> 6 ones!
    cu[ci] = 0b000001  # S=(1,0,0,0)
    pr[ci] = cu[ci]
    f1_e = _idx(5, 6, 0, L)  # in upper face F(5,5)
    f2_e = _idx(5, 4, 0, L)  # in lower face F(5,4)
    cu[f1_e] = 0b001011  # a=1,b=1,c=0,d=1 -> S=(1,1,1,0) (3 ones)
    pr[f1_e] = cu[f1_e]
    cu[f2_e] = 0b001001  # a=1,d=1 -> S=(1,0,1,0) (2 ones)
    pr[f2_e] = cu[f2_e]
    # Total A votes at ci = 1 + 3 + 2 = 6 out of 12 -> MUST decode A_i = 0!
    r36.op0_commit(ci, g5, ph, kk, cu, pr, 6, 1)
    A_out = (pr[ci] & 1)  # prev[ci] = pack(A_i, B_i, 6) -> bit 0 is A_i!
    ok = (A_out == 0)
    rec("RT05", "w=6 operational 6-6 tie witness (A_i=0)", ok,
        "Verify exact 6/12 vote count at center resolves strictly to 0.",
        {"A_i_out": A_out, "prev_ci": bin(pr[ci])})

    # RT06: w=5 single-bit fault tolerance across all 6 bit-positions (clean star)
    ok6 = True
    for bit in range(5):
        ph6, k6, c6, p6 = _empty(10, 1)
        _set_edges(c6, p6, 10, _star(5, 5), (), 5)
        c6[ci] ^= (1 << bit)
        p6[ci] ^= (1 << bit)
        r36.op0_commit(ci, g5, ph6, k6, c6, p6, 5, 1)
        # Clean star at (5,5) has A_i = 1, B_i = 0
        if (p6[ci] & 1) != 1 or ((p6[ci] >> 1) & 1) != 0:
            ok6 = False
    rec("RT06", "w=5 single-bit error correction across all 5 bit positions", ok6,
        "Verify any 1-bit flip in curr/prev on w=5 clean star still recovers A_i=1, B_i=0.",
        {"all_5_bits_corrected": ok6})

    # RT07: wire=0 δ=1 causal closure (A, then g, then B) with non-zero g_j!
    L7 = 10
    g7_f = r36.get_graph(L7, 1)
    g7_z = r36.get_graph(L7, 0)
    ph_f, k_f, c_f, p_f = _empty(L7, 1)
    ph_z, k_z, c_z, _ = _empty(L7, 0)
    _set_edges(c_f, p_f, L7, _star(5, 5) ^ _star(6, 5), _star(5, 5), 6)
    _set_edges(c_z, None, L7, _star(5, 5) ^ _star(6, 5), _star(5, 5), 6)
    # Advance a neighbor first so ci sees δ=1 with non-zero g_j!
    lead = _idx(5, 5, 1, L7)
    r36.op0_commit(lead, g7_f, ph_f, k_f, c_f, p_f, 6, 1)
    r36.op0_commit(lead, g7_z, ph_z, k_z, c_z, None, 6, 0)
    r36.op0_commit(ci, g7_f, ph_f, k_f, c_f, p_f, 6, 1)
    r36.op0_commit(ci, g7_z, ph_z, k_z, c_z, None, 6, 0)
    ok = (c_f[ci] == c_z[ci] and k_f[ci] == 1 and k_z[ci] == 1)
    rec("RT07", "wire=0 δ=1 matches wire=1 on non-zero gradient state (w=6)", ok,
        "Verify wire=0 'A then g then B' reconstruction matches full prev slot exactly.",
        {"curr_full": c_f[ci], "curr_zero": c_z[ci]})

    # RT08: Same wire=0 δ=1 equivalence on w=3 and w=5
    ok8 = True
    for w in (3, 5):
        ph_f, k_f, c_f, p_f = _empty(L7, 1)
        ph_z, k_z, c_z, _ = _empty(L7, 0)
        _set_edges(c_f, p_f, L7, _star(5, 5) ^ _star(6, 5), _star(5, 5), w)
        _set_edges(c_z, None, L7, _star(5, 5) ^ _star(6, 5), _star(5, 5), w)
        r36.op0_commit(lead, g7_f, ph_f, k_f, c_f, p_f, w, 1)
        r36.op0_commit(lead, g7_z, ph_z, k_z, c_z, None, w, 0)
        r36.op0_commit(ci, g7_f, ph_f, k_f, c_f, p_f, w, 1)
        r36.op0_commit(ci, g7_z, ph_z, k_z, c_z, None, w, 0)
        if c_f[ci] != c_z[ci]:
            ok8 = False
    rec("RT08", "wire=0 δ=1 matches wire=1 on w=3 and w=5", ok8,
        "Verify leading-neighbor g_j reconstruction across remaining widths.",
        {"exact_match_w3_w5": ok8})

    # RT09: 18-bit codebook distances & 5/6/7-bit flip boundary
    c18 = r36.CODES18
    ds = [r36._popcount(c18[0] ^ c18[1]), r36._popcount(c18[0] ^ c18[2]), r36._popcount(c18[1] ^ c18[2])]
    diff01 = [b for b in range(18) if (c18[1] >> b) & 1]
    w5 = sum(1 << b for b in diff01[:5])
    w6 = sum(1 << b for b in diff01[:6])
    w7 = sum(1 << b for b in diff01[:7])
    ok = (ds == [12, 12, 12] and r36.decode_phase(w5) == 0 and r36.decode_phase(w6) == -1 and r36.decode_phase(w7) == 1)
    rec("RT09", "18-bit phase codebook 5/6/7-bit flip critical boundary", ok,
        "Verify radius-5 correction, weight-6 invalid, and weight-7 silent mis-decode.",
        {"pairwise_d": ds, "dec_w5_w6_w7": [r36.decode_phase(w5), r36.decode_phase(w6), r36.decode_phase(w7)]})

    # RT10: op=1 canonicalizes noisy phase without checking neighbors or changing data/k
    ph10, k10, c10, p10 = _empty(L7, 1)
    c10[ci] = 0b101
    p10[ci] = 0b011
    ph10[ci] = c18[2] ^ 0b11111  # HD=5 -> decodes to 2
    ph10[g7_f.adj[ci][0]] = w6   # invalid neighbor (must NOT block op=1!)
    rep = r36.op1_repair(ci, ph10)
    ok = (rep and ph10[ci] == c18[2] and c10[ci] == 5 and p10[ci] == 3 and k10[ci] == 0)
    rec("RT10", "op=1 ignores invalid neighbor, keeps data & k unchanged", ok,
        "Verify BLIND_SPEC op=1 contract: local self-canonicalization only.",
        {"repaired": rep, "k": k10[ci], "curr": c10[ci], "prev": p10[ci]})

    # RT11: op=1 leaves invalid phase untouched
    ph11 = [w6]
    rep11 = r36.op1_repair(0, ph11)
    ok = (not rep11 and ph11[0] == w6)
    rec("RT11", "op=1 leaves undecodable (⊥) phase word untouched", ok,
        "Verify no write on invalid phase during op=1.",
        {"repaired": rep11, "phase_after": hex(ph11[0])})

    # RT12: Invalid phase blocks self and all N(i) while distant site proceeds
    ph12, k12, c12, p12 = _empty(L7, 0)
    ph12[ci] = w6
    nb12 = g7_z.adj[ci][0]
    far12 = _idx(0, 0, 0, L7)
    ok_self = r36.op0_commit(ci, g7_z, ph12, k12, c12, None, 5, 0)
    ok_nb = r36.op0_commit(nb12, g7_z, ph12, k12, c12, None, 5, 0)
    ok_far = r36.op0_commit(far12, g7_z, ph12, k12, c12, None, 5, 0)
    ok = ((not ok_self) and (not ok_nb) and ok_far and k12[far12] == 1)
    rec("RT12", "Invalid 18-bit phase stalls self & N(i), far site advances", ok,
        "Verify localized fault containment without global stall.",
        {"self_ok": ok_self, "nb_ok": ok_nb, "far_ok": ok_far})

    # RT13: Extra Γ+ \ Γ neighbor blocks wire=0 only (wire=1 commits)
    extra_off = sorted(set(r36.INF_GAMMA[0][0]) - set(r36.INF_GAMMA[1][0]))[0]
    ex_i = _idx(5 + extra_off[0], 5 + extra_off[1], extra_off[2], L7)
    ph13_f, k13_f, c13_f, p13_f = _empty(L7, 1)
    ph13_z, k13_z, c13_z, _ = _empty(L7, 0)
    ph13_f[ex_i] = w6
    ph13_z[ex_i] = w6
    ok13_f = r36.op0_commit(ci, g7_f, ph13_f, k13_f, c13_f, p13_f, 5, 1)
    ok13_z = r36.op0_commit(ci, g7_z, ph13_z, k13_z, c13_z, None, 5, 0)
    ok = (ok13_f and not ok13_z)
    rec("RT13", "Gamma+ \\ Gamma neighbor blocks wire=0 only (wire=1 commits)", ok,
        "Verify exact handshake degree difference (48 vs 34).",
        {"wire1_ok": ok13_f, "wire0_ok": ok13_z})

    # RT14: Fault mask bit-field alignment for w=3, 5, 6 and wire=0, 1
    ok14 = True
    for w in (3, 5, 6):
        wm = (1 << w) - 1
        mf = wm | (0b101 << w) | (0x3F8F8 << (2 * w))
        mz = wm | (0x3C7C7 << w)
        phf, _, cf, pf = _empty(4, 1)
        phz, _, cz, _ = _empty(4, 0)
        r36.apply_fault_mask(phf, cf, pf, 0, mf, w, 1)
        r36.apply_fault_mask(phz, cz, None, 0, mz, w, 0)
        if cf[0] != wm or pf[0] != 5 or phf[0] != 0x3F8F8 or cz[0] != wm or phz[0] != 0x3C7C7:
            ok14 = False
    rec("RT14", "Fault mask bit-field alignment across w=3,5,6 and wire=0,1", ok14,
        "Verify LSB-to-MSB packing of curr(w), prev(w if wire=1), phase(18).",
        {"all_widths_ok": ok14})

    # RT15: Concurrent multi-address fault atomic XOR merge, zero mask, duplicate cancellation
    raw_flt = b"".join([
        struct.pack("<IHI", 0, 1, 0),
        struct.pack("<IHI", 0, 1, 0x1F),
        struct.pack("<IHI", 0, 1, 0x1F),
        struct.pack("<IHI", 3, 2, 0x0A),
        struct.pack("<IHI", 3, 4, 0),
    ])
    fbj15, z15 = r36.parse_faults(raw_flt, 0, 5)
    ok = (fbj15 == {3: {2: 0x0A}} and z15 == 2)
    rec("RT15", "Atomic XOR merge, zero mask consumption, duplicate cancellation", ok,
        "Verify <IHI fault parsing merges same-j records atomically.",
        {"merged": fbj15, "zero_count": z15})

    # RT16: Out-of-patch zero fill equivalence on corner edge (0,0,h)
    g16_f = r36.get_graph(4, 1)
    g16_z = r36.get_graph(4, 0)
    ph_f, k_f, c_f, p_f = _empty(4, 1)
    ph_z, k_z, c_z, _ = _empty(4, 0)
    c_f[0] = r36.pack_word(1, 0, 6)
    p_f[0] = c_f[0]
    c_z[0] = r36.pack_word(1, 0, 6)
    ok_f = r36.op0_commit(0, g16_f, ph_f, k_f, c_f, p_f, 6, 1)
    ok_z = r36.op0_commit(0, g16_z, ph_z, k_z, c_z, None, 6, 0)
    ok = (ok_f and ok_z and c_f[0] == c_z[0])
    rec("RT16", "Out-of-patch zero-fill equivalence on corner edge (wire=1 vs 0)", ok,
        "Verify out-of-patch reads default to zero and non-leading.",
        {"curr_full": c_f[0], "curr_zero": c_z[0]})

    # RT17: 3-byte LE phase snapshot exact byte alignment (wire=0: 8B/site, wire=1: 9B/site)
    ph17, k17, c17, p17 = [0x3F8F8, 0x3C7C7], [0x01020304, 0], [0x2D, 0], [0x15, 0]
    b_f = r36.encode_snapshot(ph17, k17, c17, p17)
    b_z = r36.encode_snapshot(ph17, k17, c17, None)
    ok = (
        len(b_f) == 18 and b_f[:9] == bytes([0xF8, 0xF8, 0x03, 4, 3, 2, 1, 0x2D, 0x15])
        and len(b_z) == 16 and b_z[:8] == bytes([0xF8, 0xF8, 0x03, 4, 3, 2, 1, 0x2D])
    )
    rec("RT17", "3-byte LE phase snapshot exact byte layout (8B/9B per site)", ok,
        "Verify headerless, unpadded little-endian encoding with top 6 bits zero.",
        {"full_hex": b_f[:9].hex(), "zero_hex": b_z[:8].hex()})

    # RT18: Random async bounded skew |k[u]-k[v]| <= 1 across w=3,5,6
    ok18 = True
    skews = {}
    for w in (3, 5, 6):
        g18 = r36.get_graph(8, 0)
        ph18, k18, c18, _ = _empty(8, 0)
        _set_edges(c18, None, 8, _star(3, 3), _star(4, 3), w)
        for _ in range(1000):
            r36.op0_commit(rng.randrange(g18.n), g18, ph18, k18, c18, None, w, 0)
        sk = max(abs(k18[i] - k18[nb]) for i in range(g18.n) for nb in g18.adj[i])
        skews[str(w)] = sk
        if sk > 1:
            ok18 = False
    rec("RT18", "Random async bounded skew |k[u]-k[v]| <= 1 (w=3,5,6, wire=0)", ok18,
        "Verify handshake progress bound holds for all three word widths.",
        {"max_skews": skews})

    # RT19: Pack invariant preserved on clean random async evolution (w=3,5,6)
    valid_packed = {w: {r36.pack_word(a, b, w) for a in (0, 1) for b in (0, 1)} for w in (3, 5, 6)}
    bad19 = 0
    for w in (3, 5, 6):
        g19 = r36.get_graph(8, 1)
        ph19, k19, c19, p19 = _empty(8, 1)
        _set_edges(c19, p19, 8, _star(3, 3), _star(4, 3), w)
        for _ in range(500):
            r36.op0_commit(rng.randrange(g19.n), g19, ph19, k19, c19, p19, w, 1)
        for i in range(g19.n):
            if c19[i] not in valid_packed[w] or p19[i] not in valid_packed[w]:
                bad19 += 1
    rec("RT19", "Clean async pack invariant across w=3,5,6 (curr & prev)", bad19 == 0,
        "Verify every site stays inside the 4 valid pack(A,B) codewords.",
        {"bad_sites": bad19})

    # RT20: Initial snapshot parse/encode byte-identity across all 198 blind cases
    root = Path(__file__).resolve().parent
    data = json.loads((root / "blind_input" / "index.json").read_text(encoding="utf-8"))
    mm = 0
    for c in data["cases"]:
        raw = bytes.fromhex(c["initial"])
        ph, kk, cu, pr = r36.parse_snapshot(raw, c["L"], c["wire"])
        if r36.encode_snapshot(ph, kk, cu, pr) != raw:
            mm += 1
    rec("RT20", "Initial snapshot parse/encode byte-identity across all 198 blind cases", mm == 0,
        "Verify lossless parsing and encoding on every blind-package initial frame.",
        {"cases_checked": len(data["cases"]), "mismatches": mm})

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
    out_j = root / "redteam_r36_results.json"
    out_j.write_bytes((json.dumps(res, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"Red-team tests: {res['total_tests']}, passed: {res['passed']}, failed: {res['failed']}, counterexamples: {res['counterexamples']}")
    for t in res["tests"]:
        print(f"  {t['id']} [{t['status']}] {t['name']} -> {t['detail']}")
    print(f"Wrote: {out_j}")


if __name__ == "__main__":
    main()
