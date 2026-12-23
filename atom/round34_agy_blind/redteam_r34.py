#!/usr/bin/env python3
"""20 independent red-team stress tests for Round 34 (BLIND_SPEC.md).

Pure Python 3 standard library only.
Fixed seed: 20261234. Never modifies blind_frames.sha256.
"""

from __future__ import annotations

import hashlib
import json
import random
import struct
from pathlib import Path
from typing import Dict, List, Set, Tuple

import reproduce_r34 as r34

SEED = 20261234


def _empty_state(L: int, wire: int, u: int):
    n = 2 * L * L
    return [0] * n, [0] * n, [0] * n, ([0] * n if wire == 1 else None)


def _idx(x: int, y: int, z: int, L: int) -> int:
    return 2 * (y * L + x) + z


def _find_two_disjoint_triples(graph: r34.PatchGraph, i: int):
    """Find two vertex-disjoint 3-vertex paths (a1,b1,c1) and (a2,b2,c2) in induced N(i)
    with no cross-edges between {a1,a2} and {c1,c2} so trial-filling midpoint s creates no 3-color triangle.
    """
    nbrs = graph.adj[i]
    nbr_set = set(nbrs)
    adj_set = graph.adj_set
    paths = []
    for b in nbrs:
        bn = sorted(adj_set[b] & nbr_set)
        for a in bn:
            for c in bn:
                if a != c and c not in adj_set[a]:
                    paths.append((a, b, c))
                    if len(paths) > 400:
                        break
            if len(paths) > 400:
                break
        if len(paths) > 400:
            break
    for p1 in paths:
        s1 = set(p1)
        for p2 in paths:
            if s1 & set(p2):
                continue
            # Ensure no edge between {p1[0], p2[0]} and {p1[2], p2[2]}
            if (p2[2] not in adj_set[p1[0]]) and (p1[2] not in adj_set[p2[0]]):
                return p1, p2
    raise RuntimeError("Could not find two disjoint triangle-free 3-paths in N(i)")


def _make_u1_patch_all_mid(L: int, wire: int, center: int, s_mid: int):
    """Construct a valid u=1 state where all neighbors are set cleanly to s_mid except two disjoint paths (s-1, s, s+1)."""
    g = r34.get_graph(L, wire)
    p1, p2 = _find_two_disjoint_triples(g, center)
    ph, kk, cu, pr = _empty_state(L, wire, 1)
    cw_s = r34.PHASE_CODES[1][s_mid]
    cw_m = r34.PHASE_CODES[1][(s_mid - 1) % 3]
    cw_p = r34.PHASE_CODES[1][(s_mid + 1) % 3]
    for v in range(g.n):
        ph[v] = cw_s
    for a, b, c in (p1, p2):
        ph[a] = cw_m
        ph[b] = cw_s
        ph[c] = cw_p
    return g, ph, kk, cu, pr, p1, p2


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

    # RT01: Infinite-lattice Gamma sizes (34/34 vs 48/44) and patch boundary truncation
    g1_in = r34.get_graph(12, 1)
    g0_in = r34.get_graph(12, 0)
    ci_h = _idx(6, 6, 0, 12)
    ci_n = _idx(6, 6, 1, 12)
    cb_h = _idx(0, 0, 0, 12)
    ok = (
        len(g1_in.adj[ci_h]) == 34 and len(g1_in.adj[ci_n]) == 34
        and len(g0_in.adj[ci_h]) == 48 and len(g0_in.adj[ci_n]) == 44
        and len(g1_in.adj[cb_h]) < 34 and len(g0_in.adj[cb_h]) < 48
    )
    rec("RT01", "Interior Gamma/Gamma+ degrees (34/34 vs 48/44) & boundary truncation", ok,
        "Verify exact infinite-lattice degrees indoors and strict clipping at patch boundary.",
        {"full_h_n": [len(g1_in.adj[ci_h]), len(g1_in.adj[ci_n])],
         "zero_h_n": [len(g0_in.adj[ci_h]), len(g0_in.adj[ci_n])],
         "corner_full_zero": [len(g1_in.adj[cb_h]), len(g0_in.adj[cb_h])]})

    # RT02: 8-bit codebook (0,248,199) radius-2 exact decode sphere
    c8 = {v: r34.LUT8.count(v) for v in (-1, 0, 1, 2)}
    ok = (c8 == {-1: 145, 0: 37, 1: 37, 2: 37} and r34.decode_phase(0b11111000 ^ 0b00000011, 0) == 1)
    rec("RT02", "8-bit phase decode sphere (u=0,1 radius=2)", ok,
        "Exhaustively verify 256 8-bit words decode to disjoint radius-2 balls.",
        {"counts": c8})

    # RT03: 18-bit codebook (0x0,0x3f8f8,0x3c7c7) pairwise distances and radius-5 boundary
    c18 = r34.CODES18
    d01 = r34._popcount(c18[0] ^ c18[1])
    d02 = r34._popcount(c18[0] ^ c18[2])
    d12 = r34._popcount(c18[1] ^ c18[2])
    # Flip 5 bits -> still 0; flip 6 bits -> invalid (-1); flip 7 bits towards c18[1] -> silent mis-decode to 1!
    diff01_bits = [b for b in range(18) if (c18[1] >> b) & 1]
    m5 = sum(1 << b for b in diff01_bits[:5])
    m6 = sum(1 << b for b in diff01_bits[:6])
    m7 = sum(1 << b for b in diff01_bits[:7])
    ok = (d01 == 12 and d02 == 12 and d12 == 12
          and r34.decode_phase(m5, 2) == 0
          and r34.decode_phase(m6, 2) == -1
          and r34.decode_phase(m7, 2) == 1)
    rec("RT03", "18-bit phase codebook distances (12) & radius-5 critical boundary", ok,
        "Test weight 5 (corrected), weight 6 (invalid), and weight 7 (silent mis-decode) on u=2.",
        {"pairwise_d": [d01, d02, d12], "dec_w5_w6_w7": [r34.decode_phase(m5, 2), r34.decode_phase(m6, 2), r34.decode_phase(m7, 2)]})

    # RT04: op=1 under u=0 is always a strict no-op (even on invalid or noisy phase)
    ph4, k4, c4, p4 = _empty_state(10, 1, 0)
    g4 = r34.get_graph(10, 1)
    ci4 = _idx(5, 5, 0, 10)
    ph4[ci4] = 0b00000001  # HD=1 noisy word
    changed = r34._op1_repair(ci4, g4, ph4, 0)
    ok = (not changed and ph4[ci4] == 1 and k4[ci4] == 0)
    rec("RT04", "u=0 op=1 is strictly a no-op", ok,
        "Verify u=0 op=1 never rewrites even a decodable noisy phase word.",
        {"changed": changed, "phase_after": ph4[ci4], "k_after": k4[ci4]})

    # RT05: op=1 under u=2 normalizes decodable noisy phase, ignores invalid
    ph5, k5, c5, p5 = _empty_state(10, 0, 2)
    g5 = r34.get_graph(10, 0)
    ci5 = _idx(5, 5, 0, 10)
    ph5[ci5] = c18[1] ^ 0b11111  # HD=5 -> decodes to 1
    ok1 = r34._op1_repair(ci5, g5, ph5, 2)
    val1 = ph5[ci5]
    ph5[ci5] = m6  # invalid
    ok2 = r34._op1_repair(ci5, g5, ph5, 2)
    ok = (ok1 and val1 == c18[1] and (not ok2) and ph5[ci5] == m6 and k5[ci5] == 0)
    rec("RT05", "u=2 op=1 canonicalizes decodable word and skips invalid", ok,
        "Verify u=2 op=1 repairs radius-5 word to center, leaves invalid untouched, k unchanged.",
        {"repaired_ok": ok1, "center_match": val1 == c18[1], "invalid_skipped": not ok2})

    # RT06: u=1 op=1 succeeds with 2 vertex-disjoint directed paths and no 3-color triangle
    g6, ph6, k6, c6, p6, path1, path2 = _make_u1_patch_all_mid(12, 1, ci_h, 1)
    # Wait: (s-1, s, s+1) might form a 3-color triangle with center if a and c are adjacent!
    # Double check if our constructed patch has a triangle containing ci_h with {0,1,2}.
    dec6 = [r34.decode_phase(x, 1) for x in ph6]
    has_tri = r34._has_3color_triangle_at(ci_h, g6, dec6)
    ph6[ci_h] = 0b00001110  # invalid (non-standard)
    ok6 = r34._op1_repair(ci_h, g6, ph6, 1)
    ok = (not has_tri) and ok6 and ph6[ci_h] == r34.PHASE_CODES[1][1] and k6[ci_h] == 0
    rec("RT06", "u=1 op=1 succeeds with 2 disjoint directed paths & no 3-color triangle", ok,
        "Verify positive witness of u=1 op=1 repair to midpoint remainder s=1.",
        {"tri_at_center": has_tri, "repaired": ok6, "new_phase": ph6[ci_h], "k": k6[ci_h]})

    # RT07: u=1 op=1 rejects standard codeword at center
    g7, ph7, k7, c7, p7, _, _ = _make_u1_patch_all_mid(12, 1, ci_h, 1)
    ph7[ci_h] = r34.PHASE_CODES[1][0]  # standard 0 (differs from s=1, but standard!)
    rep7 = r34._op1_repair(ci_h, g7, ph7, 1)
    ok = (not rep7 and ph7[ci_h] == 0)
    rec("RT07", "u=1 op=1 rejects standard codeword even if different from s", ok,
        "Verify BLIND_SPEC rule: u=1 op=1 requires center phase to be non-standard.",
        {"repaired": rep7})

    # RT08: u=1 op=1 rejects when center decoded value already equals s (noisy s)
    g8, ph8, k8, c8, p8, _, _ = _make_u1_patch_all_mid(12, 1, ci_h, 1)
    ph8[ci_h] = r34.PHASE_CODES[1][1] ^ 1  # non-standard, decodes to s=1
    rep8 = r34._op1_repair(ci_h, g8, ph8, 1)
    ok = (not rep8 and ph8[ci_h] == (r34.PHASE_CODES[1][1] ^ 1))
    rec("RT08", "u=1 op=1 rejects non-standard word that already decodes to s", ok,
        "Verify BLIND_SPEC rule: original decoded value must be ⊥ or != s.",
        {"repaired": rep8})

    # RT09: u=1 op=1 rejects when any neighbor in N(i) is undecodable (⊥)
    g9, ph9, k9, c9, p9, _, _ = _make_u1_patch_all_mid(12, 1, ci_h, 1)
    ph9[ci_h] = 0b00001110  # invalid
    ph9[g9.adj[ci_h][0]] = 0b00001110  # invalid neighbor
    rep9 = r34._op1_repair(ci_h, g9, ph9, 1)
    ok = (not rep9 and ph9[ci_h] == 0b00001110)
    rec("RT09", "u=1 op=1 rejects when any neighbor in N(i) is invalid", ok,
        "Verify all neighbors in N(i) must be decodable for u=1 op=1.",
        {"repaired": rep9})

    # RT10: u=1 op=1 rejects when trial filling s would create a 3-color triangle containing i
    g10, ph10, k10, c10, p10, _, _ = _make_u1_patch_all_mid(12, 1, ci_h, 1)
    ph10[ci_h] = 0b00001110
    # Find two adjacent neighbors of ci_h not in path1/path2 and set them to 0 and 2!
    used = set(path1) | set(path2)
    pair = None
    for a in g10.adj[ci_h]:
        if a in used:
            continue
        for b in g10.adj[ci_h]:
            if b != a and b not in used and b in g10.adj_set[a]:
                pair = (a, b)
                break
        if pair:
            break
    ph10[pair[0]] = r34.PHASE_CODES[1][0]
    ph10[pair[1]] = r34.PHASE_CODES[1][2]
    rep10 = r34._op1_repair(ci_h, g10, ph10, 1)
    ok = (not rep10 and ph10[ci_h] == 0b00001110)
    rec("RT10", "u=1 op=1 3-color triangle guard blocks trial fill s", ok,
        "Verify trial fill s=1 is rejected when adjacent neighbors hold (0, 2).",
        {"guard_pair": list(pair), "repaired": rep10})

    # RT11: u=1 op=0 blocked by 3-color triangle touching closed neighborhood (other 2 outside!)
    g11 = r34.get_graph(12, 1)
    ph11, k11, c11, p11 = _empty_state(12, 1, 1)
    # Pick a neighbor nb of ci_h, then find a triangle (nb, x, y) where x, y are NOT in {ci_h} U N(ci_h)
    closed = {ci_h} | g11.adj_set[ci_h]
    tri = None
    for nb in g11.adj[ci_h]:
        ext = [v for v in g11.adj[nb] if v not in closed]
        for xa in ext:
            for xb in ext:
                if xa < xb and xb in g11.adj_set[xa]:
                    tri = (nb, xa, xb)
                    break
            if tri:
                break
        if tri:
            break
    ph11[tri[0]] = r34.PHASE_CODES[1][0]
    ph11[tri[1]] = r34.PHASE_CODES[1][1]
    ph11[tri[2]] = r34.PHASE_CODES[1][2]
    # Note: ci_h is 0, all N(ci_h) are 0 -> δ=0 everywhere! ONLY the external triangle blocks u=1 op=0!
    ok_u1 = r34._op0_commit(ci_h, g11, ph11, k11, c11, p11, 1, 1)
    # Same state under u=0 MUST commit!
    ok_u0 = r34._op0_commit(ci_h, g11, ph11, k11, c11, p11, 0, 1)
    ok = (tri is not None and (not ok_u1) and ok_u0)
    rec("RT11", "u=1 op=0 blocked by external 3-color triangle touching N(i); u=0 commits", ok,
        "Verify closed-neighborhood triangle guard applies exclusively to u=1.",
        {"external_tri": list(tri), "u1_committed": ok_u1, "u0_committed": ok_u0})

    # RT12: Fault mask bit-layout alignment (u=0/1 vs u=2, wire=0 vs wire=1)
    ph12_f, _, c12_f, p12_f = _empty_state(6, 1, 2)
    ph12_z, _, c12_z, _ = _empty_state(6, 0, 2)
    mf = 0b101 | (0b011 << 3) | (0x3F8F8 << 6)
    mz = 0b101 | (0x3C7C7 << 3)
    r34.apply_fault_mask(ph12_f, c12_f, p12_f, 0, mf, 1, 2)
    r34.apply_fault_mask(ph12_z, c12_z, None, 0, mz, 0, 2)
    ok = (c12_f[0] == 5 and p12_f[0] == 3 and ph12_f[0] == 0x3F8F8
          and c12_z[0] == 5 and ph12_z[0] == 0x3C7C7)
    rec("RT12", "Fault mask bit-field alignment (curr, prev, 18-bit phase)", ok,
        "Verify LSB-to-MSB packing for wire=1/0 and 18-bit phase mask.",
        {"wire1": [c12_f[0], p12_f[0], hex(ph12_f[0])], "wire0": [c12_z[0], hex(ph12_z[0])]})

    # RT13: Cross-batch atomic XOR merge, zero mask, and duplicate cancellation
    raw_flt = b"".join([
        struct.pack("<IHI", 0, 1, 0),
        struct.pack("<IHI", 0, 1, 7),
        struct.pack("<IHI", 0, 1, 7),
        struct.pack("<IHI", 2, 3, 5),
        struct.pack("<IHI", 2, 4, 0),
    ])
    fbj13, z13 = r34.parse_faults(raw_flt, 0, 5)
    ok = (fbj13 == {2: {3: 5}} and z13 == 2)
    rec("RT13", "Fault atomic XOR merge, zero mask, duplicate cancellation", ok,
        "Verify <IHI fault parsing merges same-j masks via XOR and ignores zero masks cleanly.",
        {"merged": fbj13, "zero_count": z13})

    # RT14: j=0 fault ordering (before first attempt) vs j=1 (after first attempt)
    ph14a, k14a, c14a, p14a = _empty_state(8, 0, 0)
    ph14b, k14b, c14b, p14b = _empty_state(8, 0, 0)
    g14 = r34.get_graph(8, 0)
    r34.apply_fault_mask(ph14a, c14a, p14a, 0, 0b00001110 << 3, 0, 0)  # j=0 invalid
    ok_a = r34._op0_commit(0, g14, ph14a, k14a, c14a, p14a, 0, 0)
    ok_b = r34._op0_commit(0, g14, ph14b, k14b, c14b, p14b, 0, 0)
    r34.apply_fault_mask(ph14b, c14b, p14b, 0, 0b00001110 << 3, 0, 0)  # j=1 invalid
    ok = ((not ok_a) and k14a[0] == 0 and ok_b and k14b[0] == 1)
    rec("RT14", "Fault timing boundary j=0 (before att 1) vs j=1 (after att 1)", ok,
        "Verify j=0 applies prior to first attempt and j=1 applies after first attempt.",
        {"j0_ok": ok_a, "j0_k": k14a[0], "j1_ok": ok_b, "j1_k": k14b[0]})

    # RT15: 1-byte vs 3-byte phase snapshot encoding exact byte layout
    ph15_8, k15_8, c15_8, p15_8 = [248, 199], [0x01020304, 0], [5, 0], [3, 0]
    b15_8f = r34.encode_snapshot(ph15_8, k15_8, c15_8, p15_8, 0)
    b15_8z = r34.encode_snapshot(ph15_8, k15_8, c15_8, None, 1)
    ph15_18, k15_18, c15_18, p15_18 = [0x3F8F8, 0], [0x11223344, 0], [6, 0], [2, 0]
    b15_18f = r34.encode_snapshot(ph15_18, k15_18, c15_18, p15_18, 2)
    b15_18z = r34.encode_snapshot(ph15_18, k15_18, c15_18, None, 2)
    ok = (
        len(b15_8f) == 14 and b15_8f[:7] == bytes([248, 4, 3, 2, 1, 5, 3])
        and len(b15_8z) == 12 and b15_8z[:6] == bytes([248, 4, 3, 2, 1, 5])
        and len(b15_18f) == 18 and b15_18f[:9] == bytes([0xF8, 0xF8, 0x03, 0x44, 0x33, 0x22, 0x11, 6, 2])
        and len(b15_18z) == 16 and b15_18z[:8] == bytes([0xF8, 0xF8, 0x03, 0x44, 0x33, 0x22, 0x11, 6])
    )
    rec("RT15", "Snapshot binary encoding (1B/3B phase, u32 LE k, optional prev)", ok,
        "Verify exact headerless, unpadded byte serialization for all (u, wire) widths.",
        {"len_8f_8z_18f_18z": [len(b15_8f), len(b15_8z), len(b15_18f), len(b15_18z)]})

    # RT16: Out-of-patch data zero-fill rule (corner edge op=0 commits cleanly)
    g16_f = r34.get_graph(4, 1)
    g16_z = r34.get_graph(4, 0)
    ph_f, k_f, c_f, p_f = _empty_state(4, 1, 0)
    ph_z, k_z, c_z, _ = _empty_state(4, 0, 0)
    # Set corner edge (0,0,h) to 1; out-of-patch reads must be treated as 0 and δ=0
    c_f[0] = 1
    c_z[0] = 1
    ok_f = r34._op0_commit(0, g16_f, ph_f, k_f, c_f, p_f, 0, 1)
    ok_z = r34._op0_commit(0, g16_z, ph_z, k_z, c_z, None, 0, 0)
    ok = (ok_f and ok_z and c_f[0] == c_z[0] and k_f[0] == 1 and k_z[0] == 1)
    rec("RT16", "Out-of-patch zero-fill equivalence on corner edge (wire=1 vs wire=0)", ok,
        "Verify out-of-patch inputs default to zero and non-leading with identical formula expansion.",
        {"curr_full": c_f[0], "curr_zero": c_z[0]})

    # RT17: wire=0 vs wire=1 extra Γ+ \ Γ neighbor handshake separation
    extra_off = sorted(set(r34.INF_GAMMA[0][0]) - set(r34.INF_GAMMA[1][0]))[0]
    ex_i = _idx(6 + extra_off[0], 6 + extra_off[1], extra_off[2], 12)
    ph17_f, k17_f, c17_f, p17_f = _empty_state(12, 1, 0)
    ph17_z, k17_z, c17_z, _ = _empty_state(12, 0, 0)
    ph17_f[ex_i] = 0b00001110  # invalid
    ph17_z[ex_i] = 0b00001110
    ok17_f = r34._op0_commit(ci_h, g1_in, ph17_f, k17_f, c17_f, p17_f, 0, 1)
    ok17_z = r34._op0_commit(ci_h, g0_in, ph17_z, k17_z, c17_z, None, 0, 0)
    ok = (ok17_f and not ok17_z)
    rec("RT17", "Extra Gamma+ \\ Gamma neighbor blocks wire=0 only (wire=1 commits)", ok,
        "Verify wider handshake neighborhood of wire=0 (48) vs wire=1 (34).",
        {"wire1_ok": ok17_f, "wire0_ok": ok17_z})

    # RT18: Random async op=0 evolution under u=2 (wire=1 and wire=0) bounded skew
    g18_f = r34.get_graph(8, 1)
    g18_z = r34.get_graph(8, 0)
    ph18_f, k18_f, c18_f, p18_f = _empty_state(8, 1, 2)
    ph18_z, k18_z, c18_z, _ = _empty_state(8, 0, 2)
    seq18 = [rng.randrange(2 * 8 * 8) for _ in range(1500)]
    for s in seq18:
        r34._op0_commit(s, g18_f, ph18_f, k18_f, c18_f, p18_f, 2, 1)
        r34._op0_commit(s, g18_z, ph18_z, k18_z, c18_z, None, 2, 0)
    sk_f = max(abs(k18_f[i] - k18_f[nb]) for i in range(g18_f.n) for nb in g18_f.adj[i])
    sk_z = max(abs(k18_z[i] - k18_z[nb]) for i in range(g18_z.n) for nb in g18_z.adj[i])
    ok = (sk_f <= 1 and sk_z <= 1 and max(k18_f) > 0 and max(k18_z) > 0)
    rec("RT18", "Random async u=2 bounded neighbor skew |k[u]-k[v]| <= 1 (1500 steps)", ok,
        "Verify handshake invariant across full L=8 patch for both wire=1 and wire=0.",
        {"max_skew_full": sk_f, "max_skew_zero": sk_z, "max_k_full": max(k18_f), "max_k_zero": max(k18_z)})

    # RT19: Pack invariant a^b^c == 0 preserved on all clean op=0 commits
    ph19, k19, c19, p19 = _empty_state(8, 1, 0)
    g19 = r34.get_graph(8, 1)
    # Seed a clean state with a=1,b=0,c=1 (par=0) on a few sites
    for s in (10, 12, 14, 20, 22):
        c19[s] = 5
        p19[s] = 5
    for _ in range(400):
        r34._op0_commit(rng.randrange(g19.n), g19, ph19, k19, c19, p19, 0, 1)
    bad = sum(1 for i in range(g19.n) if ((c19[i] & 1) ^ ((c19[i] >> 1) & 1) ^ ((c19[i] >> 2) & 1)) != 0)
    ok = (bad == 0)
    rec("RT19", "op=0 pack(s,t)=(s,t,s^t) parity invariant a^b^c == 0", ok,
        "Verify clean random async op=0 updates preserve even 3-bit word parity everywhere.",
        {"bad_sites": bad})

    # RT20: Blind-case initial snapshot roundtrip byte identity (all 104 cases)
    root = Path(__file__).resolve().parent
    data = json.loads((root / "blind_input" / "index.json").read_text(encoding="utf-8"))
    mm = 0
    for c in data["cases"]:
        raw = bytes.fromhex(c["initial"])
        ph, kk, cu, pr = r34.parse_snapshot(raw, c["L"], c["wire"], c["u"])
        re_raw = r34.encode_snapshot(ph, kk, cu, pr, c["u"])
        if re_raw != raw:
            mm += 1
    ok = (mm == 0)
    rec("RT20", "Initial snapshot parse/encode byte-identity across all 104 blind cases", ok,
        "Verify zero loss or padding/endianness bugs on all real blind-package initial frames.",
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
    out_j = root / "redteam_r34_results.json"
    out_j.write_bytes((json.dumps(res, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"Red-team tests: {res['total_tests']}, passed: {res['passed']}, failed: {res['failed']}, counterexamples: {res['counterexamples']}")
    for t in res["tests"]:
        print(f"  {t['id']} [{t['status']}] {t['name']} -> {t['detail']}")
    print(f"Wrote: {out_j}")


if __name__ == "__main__":
    main()
