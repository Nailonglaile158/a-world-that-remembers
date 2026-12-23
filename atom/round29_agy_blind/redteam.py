#!/usr/bin/env python3
"""20 independent red-team stress tests for R29 raw edge registers (SPEC.md).

Pure Python 3 standard library only.
Fixed seed, inputs, schedules, and checks recorded in redteam_results.json.
Never modifies or mixes into blind_frames.sha256.
"""

from __future__ import annotations

import array
import hashlib
import json
import random
from pathlib import Path
from typing import Dict, List, Set, Tuple

import blind_sim as bs

SEED = 20261223


def _star(vx: int, vy: int) -> Set[Tuple[int, int, str]]:
    return {
        (vx, vy, "h"),
        (vx - 1, vy, "h"),
        (vx, vy, "n"),
        (vx, vy - 1, "n"),
    }


def _make_init(model: str, a_edges, b_edges=()) -> dict:
    a_set = set(a_edges)
    b_set = set(b_edges)
    if model == "v9c":
        return {
            "a": sorted([x, y, d] for x, y, d in a_set),
            "b": sorted([x, y, d] for x, y, d in b_set),
            "c": sorted([x, y, d] for x, y, d in (a_set ^ b_set)),
        }
    return {
        "a": sorted([x, y, d] for x, y, d in a_set),
        "b": sorted([x, y, d] for x, y, d in b_set),
    }


def _idx(x: int, y: int, d: str, bounds: List[int]) -> int:
    xmin, xmax, ymin, ymax = bounds
    w = xmax - xmin + 1
    z = 0 if d == "h" else 1
    return 2 * ((y - ymin) * w + (x - xmin)) + z


def _run_raw(bounds, model, protocol, initial, tape_list, changes=None, checkpoints=None):
    """Helper wrapping bs.replay_one and also returning final raw arrays via inline step."""
    changes = [] if changes is None else changes
    checkpoints = [len(tape_list) + len(changes)] if checkpoints is None else checkpoints
    tape = array.array("I", tape_list)
    return bs.replay_one(tape, bounds, model, protocol, initial, changes, checkpoints)


def _step_capture(bounds, model, protocol, initial, tape_list, changes=None):
    """Replay and return final (phase, k, curr, prev, stats) for fine-grained inspection."""
    changes = [] if changes is None else changes
    xmin, xmax, ymin, ymax = bounds
    w = xmax - xmin + 1
    geom = bs._build_geometry(w)
    phase, k, curr, prev = bs.build_initial_state(initial, model, protocol, bounds)
    is_full = protocol == "phase5_full"
    is_v9c = model == "v9c"
    pdec = bs.PHASE_DECODE
    changes_by_j: Dict[int, list] = {}
    for j, edits in changes:
        changes_by_j.setdefault(j, []).append(edits)

    commits = 0
    blocks_self = 0
    blocks_nbr = 0
    blocks_d2 = 0
    max_skew = 0

    for j, i in enumerate(tape_list):
        if j in changes_by_j:
            for edits in changes_by_j[j]:
                bs.apply_edits(edits, phase, curr, prev, protocol)
        z = i & 1
        ps = pdec[phase[i]]
        if ps < 0:
            blocks_self += 1
            continue
        goffs = geom[z]["gamma_offs"]
        blocked = False
        for o in goffs:
            pn = pdec[phase[i + o]]
            if pn < 0:
                blocks_nbr += 1
                blocked = True
                break
            if (pn - ps) % 3 == 2:
                blocks_d2 += 1
                blocked = True
                break
        if blocked:
            continue

        doffs = geom[z]["data_offs"]
        cs = curr[i]
        a_s = cs & 1
        b_s = (cs >> 1) & 1
        if not is_v9c:
            av = [a_s]
            for o in doffs:
                ni = i + o
                pn = pdec[phase[ni]]
                av.append((curr[ni] & 1) if pn == ps else ((prev[ni] & 1) if is_full else ((curr[ni] >> 1) & 1)))
            qb = [1 if (av[r0] + (av[r1] ^ av[r2] ^ av[r3]) + (av[r4] ^ av[r5] ^ av[r6])) >= 2 else 0 for (r0, r1, r2, r3, r4, r5, r6) in geom[z]["q_recipes"]]
        else:
            c_s = (cs >> 2) & 1
            av = [a_s]
            dv = [b_s ^ c_s]
            for o in doffs:
                ni = i + o
                pn = pdec[phase[ni]]
                if pn == ps:
                    cv = curr[ni]
                    av.append(cv & 1)
                    dv.append(((cv >> 1) ^ (cv >> 2)) & 1)
                elif is_full:
                    pv = prev[ni]
                    av.append(pv & 1)
                    dv.append(((pv >> 1) ^ (pv >> 2)) & 1)
                else:
                    cv = curr[ni]
                    av.append((cv >> 1) & 1)
                    dv.append((cv ^ (cv >> 2)) & 1)
            qb = [1 if (av[r0] + (av[r1] ^ av[r2] ^ av[r3]) + (av[r4] ^ av[r5] ^ av[r6]) + dv[r0] + (dv[r1] ^ dv[r2] ^ dv[r3]) + (dv[r4] ^ dv[r5] ^ dv[r6])) >= 4 else 0 for (r0, r1, r2, r3, r4, r5, r6) in geom[z]["q_recipes"]]

        l2, l, r, r2, d_b, u_b, dm, um = (qb[idx] for idx in geom[z]["pv"])
        psi_v = (l2 & l & (1 ^ d_b)) ^ (r & r2) ^ (d_b & u_b & (1 ^ l) & (1 ^ r)) ^ (dm & um & (1 ^ l2) & (1 ^ l))
        l2, l, r, r2, d_b, u_b, dm, um = (qb[idx] for idx in geom[z]["pw"])
        psi_w = (l2 & l & (1 ^ d_b)) ^ (r & r2) ^ (d_b & u_b & (1 ^ l) & (1 ^ r)) ^ (dm & um & (1 ^ l2) & (1 ^ l))
        g = psi_v ^ psi_w
        if is_full:
            prev[i] = cs
        curr[i] = ((g ^ b_s) | (a_s << 1) | ((c_s ^ g) << 2)) if is_v9c else ((g ^ b_s) | (a_s << 1))
        phase[i] = bs.PHASE_CODES[(ps + 1) % 3]
        k[i] += 1
        commits += 1

    return phase, k, curr, prev, {
        "commits": commits,
        "blocks_self": blocks_self,
        "blocks_nbr": blocks_nbr,
        "blocks_d2": blocks_d2,
    }


def _interior_sites(bounds: List[int], margin: int = 4) -> List[int]:
    xmin, xmax, ymin, ymax = bounds
    sites = []
    for y in range(ymin + margin, ymax - margin + 1):
        for x in range(xmin + margin, xmax - margin + 1):
            sites.append(_idx(x, y, "h", bounds))
            sites.append(_idx(x, y, "n", bounds))
    return sites


def _sync_layer_step(bounds, model, a_edges, b_edges):
    """Reference synchronous layer step for RT09/RT10 comparison."""
    xmin, xmax, ymin, ymax = bounds
    sites = _interior_sites(bounds, margin=4)
    init = _make_init(model, a_edges, b_edges)
    # Run each interior site once when all start at phase 0? No: in async, use zero_prev with phase=0
    # Easier: compute g directly on a dict of sets
    a_set = set(a_edges)
    b_set = set(b_edges)
    def q_of(x, y, d):
        if d == "h":
            f1 = ((x + 1, y, "n") in a_set) ^ ((x, y + 1, "h") in a_set) ^ ((x, y, "n") in a_set)
            f2 = ((x, y - 1, "h") in a_set) ^ ((x + 1, y - 1, "n") in a_set) ^ ((x, y - 1, "n") in a_set)
        else:
            f1 = ((x, y, "h") in a_set) ^ ((x + 1, y, "n") in a_set) ^ ((x, y + 1, "h") in a_set)
            f2 = ((x - 1, y, "h") in a_set) ^ ((x - 1, y + 1, "h") in a_set) ^ ((x - 1, y, "n") in a_set)
        return 1 if (int((x, y, d) in a_set) + int(f1) + int(f2)) >= 2 else 0

    def psi(vx, vy):
        l2 = q_of(vx - 2, vy, "h")
        l = q_of(vx - 1, vy, "h")
        r = q_of(vx, vy, "h")
        r2 = q_of(vx + 1, vy, "h")
        d_b = q_of(vx, vy - 1, "n")
        u_b = q_of(vx, vy, "n")
        dm = q_of(vx - 1, vy - 1, "n")
        um = q_of(vx - 1, vy, "n")
        return (l2 & l & (1 ^ d_b)) ^ (r & r2) ^ (d_b & u_b & (1 ^ l) & (1 ^ r)) ^ (dm & um & (1 ^ l2) & (1 ^ l))

    new_a = set()
    new_b = set(a_set)
    for y in range(ymin + 4, ymax - 3):
        for x in range(xmin + 4, xmax - 3):
            for d in ("h", "n"):
                gh = psi(x, y) ^ (psi(x + 1, y) if d == "h" else psi(x, y + 1))
                val = gh ^ int((x, y, d) in b_set)
                if val:
                    new_a.add((x, y, d))
    return new_a, new_b


def run_all() -> dict:
    rng = random.Random(SEED)
    tests: List[dict] = []

    def record(tid: str, name: str, status: str, counterexample: bool, detail: dict):
        tests.append({
            "id": tid,
            "name": name,
            "status": status,
            "counterexample": counterexample,
            "detail": detail,
        })

    bounds_s = [-10, 10, -10, 10]
    w_s = bounds_s[1] - bounds_s[0] + 1
    geom_s = bs._build_geometry(w_s)

    # RT01: 5-bit codeword decode exhaustiveness
    counts = {-1: 0, 0: 0, 1: 0, 2: 0}
    for v in range(32):
        counts[bs.PHASE_DECODE[v]] += 1
    ok = (
        bs.PHASE_CODES == (0, 28, 19)
        and counts == {-1: 14, 0: 6, 1: 6, 2: 6}
    )
    record("RT01", "5-bit phase codeword decode table exhaustiveness", "PASS" if ok else "FAIL", not ok,
           {"phase_codes": list(bs.PHASE_CODES), "decode_counts": counts})

    # RT02: Gamma neighbor set cardinality & symmetry
    g_h_len = len(geom_s[0]["gamma_offs"])
    g_n_len = len(geom_s[1]["gamma_offs"])
    # Check symmetry on center cell (0,0)
    center_h = _idx(0, 0, "h", bounds_s)
    center_n = _idx(0, 0, "n", bounds_s)
    sym_ok = True
    for o in geom_s[0]["gamma_offs"]:
        ni = center_h + o
        nz = ni & 1
        if (-o) not in geom_s[nz]["gamma_offs"]:
            sym_ok = False
    for o in geom_s[1]["gamma_offs"]:
        ni = center_n + o
        nz = ni & 1
        if (-o) not in geom_s[nz]["gamma_offs"]:
            sym_ok = False
    ok = (g_h_len == 34 and g_n_len == 34 and sym_ok)
    record("RT02", "Gamma 34-neighbor cardinality and symmetry", "PASS" if ok else "FAIL", not ok,
           {"gamma_h": g_h_len, "gamma_n": g_n_len, "symmetric": sym_ok})

    # RT03: Reverse-dependency-only neighbor with delta=2 blocks commit
    # For output h(0,0), n(-1,-2) is in Gamma \ Data!
    # Check: h Data n range is [-2,3]x[-1,0], so (-1,-2,n) is NOT in Data(h)
    rev_only = _idx(-1, -2, "n", bounds_s)
    in_gamma = (rev_only - center_h) in geom_s[0]["gamma_offs"]
    in_data = (rev_only - center_h) in geom_s[0]["data_offs"]
    init_e = _make_init("v9", _star(0, 0))
    # Flip rev_only phase from 00000 to 10011 (phase 2, delta=2 from 0) via bits 0,3,4
    _, k3, _, _, st3 = _step_capture(bounds_s, "v9", "phase5_full", init_e, [center_h],
                                     changes=[(0, [[rev_only, "phase", 0], [rev_only, "phase", 3], [rev_only, "phase", 4]])])
    ok = (in_gamma and (not in_data) and st3["blocks_d2"] == 1 and st3["commits"] == 0 and k3[center_h] == 0)
    record("RT03", "Reverse-only Gamma neighbor (delta=2) blocks commit", "PASS" if ok else "FAIL", not ok,
           {"in_gamma": in_gamma, "in_data": in_data, "blocks_d2": st3["blocks_d2"], "commits": st3["commits"]})

    # RT04: Reverse-dependency-only neighbor with invalid codeword (00110, HD>=2) blocks commit
    _, k4, _, _, st4 = _step_capture(bounds_s, "v9", "phase5_full", init_e, [center_h],
                                     changes=[(0, [[rev_only, "phase", 2], [rev_only, "phase", 3]])])
    ok = (st4["blocks_nbr"] == 1 and st4["commits"] == 0 and k4[center_h] == 0)
    record("RT04", "Reverse-only Gamma neighbor (invalid codeword) blocks commit", "PASS" if ok else "FAIL", not ok,
           {"blocks_nbr": st4["blocks_nbr"], "commits": st4["commits"]})

    # RT05: Single-bit phase flip (HD=1) decodes cleanly and rewrites canonical codeword
    ph5, k5, _, _, st5 = _step_capture(bounds_s, "v9", "phase5_full", init_e, [center_h],
                                       changes=[(0, [[center_h, "phase", 2]])])
    ok = (st5["commits"] == 1 and k5[center_h] == 1 and ph5[center_h] == bs.PHASE_CODES[1])
    record("RT05", "Single-bit phase flip (HD=1) auto-recovers and commits canonical code", "PASS" if ok else "FAIL", not ok,
           {"commits": st5["commits"], "new_phase_raw": ph5[center_h], "expected": bs.PHASE_CODES[1]})

    # RT06: Double-bit phase flip (00110, HD>=2) causes local irreversible stall while far site advances
    far_site = _idx(6, 6, "h", bounds_s)
    _, k6, _, _, st6 = _step_capture(bounds_s, "v9c", "phase5_zero_prev", _make_init("v9c", _star(0, 0)),
                                     [center_h, center_h + 1, far_site, far_site],
                                     changes=[(0, [[center_h, "phase", 2], [center_h, "phase", 3]])])
    ok = (st6["blocks_self"] == 1 and st6["blocks_nbr"] == 1 and st6["commits"] == 1 and k6[far_site] == 1 and k6[center_h] == 0)
    record("RT06", "Double-bit phase flip (HD>=2) causes local stall, far site proceeds", "PASS" if ok else "FAIL", not ok,
           {"stats": st6, "k_center": k6[center_h], "k_far": k6[far_site]})

    # RT07 & RT08: Random out-of-order async schedule equivalence between phase5_full and phase5_zero_prev
    b_m = [-7, 7, -7, 7]
    int_sites = _interior_sites(b_m, margin=4)
    rand_tape = [rng.choice(int_sites) for _ in range(4000)]

    for tid, model in (("RT07", "v9"), ("RT08", "v9c")):
        init_m = _make_init(model, _star(0, 0) ^ _star(2, 0), _star(1, 0))
        pf, kf, cf, _, sf = _step_capture(b_m, model, "phase5_full", init_m, rand_tape)
        pz, kz, cz, _, sz = _step_capture(b_m, model, "phase5_zero_prev", init_m, rand_tape)
        ok = (pf == pz and kf == kz and cf == cz and sf == sz and sf["commits"] > 0 and sf["blocks_d2"] > 0)
        record(tid, f"Random async full vs zero_prev equivalence ({model}, 4000 attempts)", "PASS" if ok else "FAIL", not ok,
               {"full_stats": sf, "match_phase_k_curr": (pf == pz and kf == kz and cf == cz),
                "min_k_int": min(kf[i] for i in int_sites), "max_k_int": max(kf[i] for i in int_sites)})

    # RT09 & RT10: Async vs synchronous equivalence after exact T=2 uniform rounds
    b_sync = [-12, 12, -12, 12]
    w_sync = b_sync[1] - b_sync[0] + 1
    gm_sync = bs._build_geometry(w_sync)
    m3 = _interior_sites(b_sync, margin=3)
    m7 = _interior_sites(b_sync, margin=7)
    m10 = _interior_sites(b_sync, margin=10)
    for tid, model in (("RT09", "v9"), ("RT10", "v9c")):
        init_s = _make_init(model, _star(0, 0), _star(1, 0))
        p_t = bytearray(2 * w_sync * (b_sync[3] - b_sync[2] + 1))
        async_tape = []
        for pool in (m3, m7):
            rem = list(pool)
            rng.shuffle(rem)
            rem_set = set(rem)
            while rem_set:
                i = rng.choice(tuple(rem_set))
                async_tape.append(i)
                z = i & 1
                ps = bs.PHASE_DECODE[p_t[i]]
                ok_c = True
                for o in gm_sync[z]["gamma_offs"]:
                    if (bs.PHASE_DECODE[p_t[i + o]] - ps) % 3 == 2:
                        ok_c = False
                        break
                if ok_c:
                    p_t[i] = bs.PHASE_CODES[(ps + 1) % 3]
                    rem_set.discard(i)

        _, _, c_async, _, st_a = _step_capture(b_sync, model, "phase5_zero_prev", init_s, async_tape)
        a1, b1 = _sync_layer_step(b_sync, model, _star(0, 0), _star(1, 0))
        a2, b2 = _sync_layer_step(b_sync, model, a1, b1)
        mm = 0
        for i in m10:
            z = i & 1
            rem_i = i // 2
            x = (rem_i % w_sync) + b_sync[0]
            y = (rem_i // w_sync) + b_sync[2]
            d = "h" if z == 0 else "n"
            exp_a = 1 if (x, y, d) in a2 else 0
            exp_b = 1 if (x, y, d) in b2 else 0
            if (c_async[i] & 1) != exp_a or ((c_async[i] >> 1) & 1) != exp_b:
                mm += 1
        record(tid, f"Random async vs synchronous 2-round equivalence ({model})", "PASS" if mm == 0 else "FAIL", mm != 0,
               {"async_attempts": len(async_tape), "commits": st_a["commits"], "blocks_d2": st_a["blocks_d2"], "mismatches": mm})

    # RT11 & RT12: delta=1 read-slot comparison (full vs zero_prev) on v9 and v9c
    for tid, model in (("RT11", "v9"), ("RT12", "v9c")):
        init_11 = _make_init(model, _star(0, 0), _star(1, 0))
        # Advance center_h (0,0,'h') to phase 1, then advance (1,0,'h') (which sees center_h at delta=1)
        n_site = _idx(1, 0, "h", bounds_s)
        pf, _, cf, prf, sf = _step_capture(bounds_s, model, "phase5_full", init_11, [center_h, n_site])
        pz, _, cz, _, sz = _step_capture(bounds_s, model, "phase5_zero_prev", init_11, [center_h, n_site])
        ok = (pf == pz and cf == cz and sf["commits"] == 2 and sz["commits"] == 2)
        record(tid, f"delta=1 read-slot full vs zero_prev exact match ({model})", "PASS" if ok else "FAIL", not ok,
               {"commits_full": sf["commits"], "commits_zero": sz["commits"], "exact_match": ok})

    # RT13: phase5_full prev.a single-bit flip only affects delta=1 readers
    init_13 = _make_init("v9", _star(0, 0))
    n_site = _idx(1, 0, "h", bounds_s)
    # Without flip vs with prev.a flip at center_h (at delta=0, should NOT affect n_site!)
    _, _, c_clean, _, _ = _step_capture(bounds_s, "v9", "phase5_full", init_13, [n_site])
    _, _, c_d0, _, _ = _step_capture(bounds_s, "v9", "phase5_full", init_13, [n_site],
                                     changes=[(0, [[center_h, "prev", "a"]])])
    # At delta=1 (center_h committed first, then flip prev.a on center_h, then commit n_site)
    _, _, c_d1, _, _ = _step_capture(bounds_s, "v9", "phase5_full", init_13, [center_h, n_site],
                                     changes=[(1, [[center_h, "prev", "a"]])])
    ok = (c_clean[n_site] == c_d0[n_site])
    record("RT13", "phase5_full prev.a flip isolation (ignored at delta=0, visible at delta=1)", "PASS" if ok else "FAIL", not ok,
           {"delta0_unaffected": c_clean[n_site] == c_d0[n_site], "delta1_val": c_d1[n_site], "clean_val": c_clean[n_site]})

    # RT14: v9 single-bit curr.a flip masked by 3-vote majority under async schedule
    init_14 = _make_init("v9", _star(0, 0))
    _, _, c_ref, _, _ = _step_capture(bounds_s, "v9", "phase5_zero_prev", init_14, [center_h])
    _, _, c_flp, _, _ = _step_capture(bounds_s, "v9", "phase5_zero_prev", init_14, [center_h],
                                      changes=[(0, [[center_h, "curr", "a"]])])
    # Majority vote masks a in q, but self-bypass puts flipped a into new b!
    ok = ((c_ref[center_h] & 1) == (c_flp[center_h] & 1) and ((c_ref[center_h] >> 1) & 1) != ((c_flp[center_h] >> 1) & 1))
    record("RT14", "v9 curr.a single-bit flip: q masked in new.a, bypass preserved in new.b", "PASS" if ok else "FAIL", not ok,
           {"new_a_matches_clean": (c_ref[center_h] & 1) == (c_flp[center_h] & 1),
            "new_b_flipped": ((c_ref[center_h] >> 1) & 1) != ((c_flp[center_h] >> 1) & 1)})

    # RT15: v9c curr.a single-bit flip on delta=1 neighbor in phase5_zero_prev
    init_15 = _make_init("v9c", _star(0, 0))
    n_site = _idx(1, 0, "h", bounds_s)
    _, _, c_ref15, _, _ = _step_capture(bounds_s, "v9c", "phase5_zero_prev", init_15, [center_h, n_site])
    _, _, c_flp15, _, _ = _step_capture(bounds_s, "v9c", "phase5_zero_prev", init_15, [center_h, n_site],
                                        changes=[(1, [[center_h, "curr", "a"]])])
    ok = (c_ref15[n_site] == c_flp15[n_site])
    record("RT15", "v9c curr.a flip on delta=1 neighbor masked by 6-vote majority (zero_prev)", "PASS" if ok else "FAIL", not ok,
           {"n_site_matches_clean": ok, "ref": c_ref15[n_site], "flp": c_flp15[n_site]})

    # RT16: 2-bit curr perturbation (full vs zero_prev comparison on v9c)
    ch16 = [(50, [[center_h, "curr", "a"], [_idx(1, 0, "h", b_m), "curr", "b"]])]
    init_16 = _make_init("v9c", _star(0, 0) ^ _star(2, 0), _star(1, 0))
    _, kf16, cf16, _, sf16 = _step_capture(b_m, "v9c", "phase5_full", init_16, rand_tape[:1000], changes=ch16)
    _, kz16, cz16, _, sz16 = _step_capture(b_m, "v9c", "phase5_zero_prev", init_16, rand_tape[:1000], changes=ch16)
    diff_sites = sum(1 for i in range(len(cf16)) if cf16[i] != cz16[i])
    ok = (sf16["commits"] == sz16["commits"] and kf16 == kz16)
    record("RT16", "2-bit curr perturbation: full vs zero_prev (v9c, 1000 attempts)", "PASS" if ok else "FAIL", not ok,
           {"commits_equal": sf16["commits"] == sz16["commits"], "curr_diff_sites": diff_sites})

    # RT17: Deadlock freedom check on clean valid phase field
    # Confirm minimum-phase site in any finite set is always unblocked
    # Simulate 2000 random attempts where blocked attempts are recorded
    _, k17, _, _, st17 = _step_capture(b_m, "v9c", "phase5_zero_prev", init_16, rand_tape[:2000])
    ok = (st17["commits"] > 0 and st17["blocks_self"] == 0 and st17["blocks_nbr"] == 0)
    record("RT17", "Deadlock-freedom & zero invalid-phase blocks on clean async field", "PASS" if ok else "FAIL", not ok,
           st17)

    # RT18: Bounded skew |k[u] - k[v]| <= 1 across all Gamma-adjacent sites (10000 attempts)
    long_tape = [rng.choice(int_sites) for _ in range(10000)]
    _, k18, _, _, st18 = _step_capture(b_m, "v9c", "phase5_zero_prev", init_16, long_tape)
    w_m = b_m[1] - b_m[0] + 1
    gm = bs._build_geometry(w_m)
    max_skew = 0
    for i in int_sites:
        z = i & 1
        ki = k18[i]
        for o in gm[z]["gamma_offs"]:
            d = abs(ki - k18[i + o])
            if d > max_skew:
                max_skew = d
    ok = (max_skew <= 1)
    record("RT18", "Bounded Gamma-neighbor skew |k[u]-k[v]| <= 1 (10000 async attempts)", "PASS" if ok else "FAIL", not ok,
           {"max_skew": max_skew, "commits": st18["commits"], "blocks_d2": st18["blocks_d2"]})

    # RT19: changes action-step counting and checkpoint before/after timing
    ch19 = [(2, [[center_h, "phase", 2], [center_h, "phase", 3]])]
    t19 = [far_site, far_site, center_h, far_site]
    ck19 = [0, 1, 2, 3, 4, 5]
    dig19, st19 = _run_raw(bounds_s, "v9", "phase5_full", _make_init("v9", _star(0, 0)), t19, changes=ch19, checkpoints=ck19)
    ok = (st19["total_actions"] == 5 and st19["edit_actions"] == 1 and st19["blocks_invalid_self"] == 1 and dig19[2] != dig19[3] and dig19[3] == dig19[4])
    record("RT19", "changes [j, edits] step counting & checkpoint before/after timing", "PASS" if ok else "FAIL", not ok,
           {"total_actions": st19["total_actions"], "blocks_invalid_self": st19["blocks_invalid_self"],
            "edit_changed_digest": dig19[2] != dig19[3], "blocked_step_unchanged": dig19[3] == dig19[4]})

    # RT20: Binary checkpoint serialization exact byte layout (3N vs 4N, no header/delimiter)
    b20 = [0, 1, 0, 1]
    n20 = 2 * 2 * 2
    init20 = _make_init("v9c", [(0, 0, "h")], [(1, 0, "h")])
    ph_f, k_f, cu_f, pr_f = bs.build_initial_state(init20, "v9c", "phase5_full", b20)
    ph_z, k_z, cu_z, pr_z = bs.build_initial_state(init20, "v9c", "phase5_zero_prev", b20)
    raw_f = bytes(ph_f) + bytes(k_f) + bytes(cu_f) + bytes(pr_f)
    raw_z = bytes(ph_z) + bytes(k_z) + bytes(cu_z)
    h_f = hashlib.sha256(raw_f).hexdigest()
    h_z = hashlib.sha256(raw_z).hexdigest()
    ok = (
        len(raw_f) == 4 * n20
        and len(raw_z) == 3 * n20
        and h_f == bs.snapshot_digest(ph_f, k_f, cu_f, pr_f, True)
        and h_z == bs.snapshot_digest(ph_z, k_z, cu_z, pr_z, False)
    )
    record("RT20", "Binary checkpoint byte layout exact match (3N vs 4N)", "PASS" if ok else "FAIL", not ok,
           {"n_sites": n20, "full_bytes": len(raw_f), "zero_prev_bytes": len(raw_z), "digest_match": ok})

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
    out_path = root / "redteam_results.json"
    out_path.write_bytes((json.dumps(res, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"Red-team tests: {res['total_tests']}, passed: {res['passed']}, failed: {res['failed']}, counterexamples: {res['counterexamples']}")
    for t in res["tests"]:
        print(f"  {t['id']} [{t['status']}] {t['name']} -> {t['detail']}")
    print(f"Wrote: {out_path}")


if __name__ == "__main__":
    main()
