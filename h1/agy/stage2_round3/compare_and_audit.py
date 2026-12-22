#!/usr/bin/env python3
"""Stage 2 exact comparison and deep adversarial audit for Stage 2 Round 3."""

from __future__ import annotations

import csv
import os
from collections import Counter
from typing import Dict, List, Set, Tuple

from blind_sim import BLOCK_436, BLOCK_460, SNAP_FRAMES, fmt_coords, parse_coords, step

Coord = Tuple[int, int]
State = Set[Coord]


def compare_all_files() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    ref_dir = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round3"))

    # 1. Compare blind_results.csv vs results.csv
    print("=== 1. Comparing blind_results.csv vs h1/stage2/round3/results.csv (237 cases) ===")
    b_res = list(csv.DictReader(open(os.path.join(here, "blind_results.csv"), encoding="utf-8")))
    r_res = list(csv.DictReader(open(os.path.join(ref_dir, "results.csv"), encoding="utf-8")))
    assert len(b_res) == len(r_res) == 237

    res_diffs = []
    for b, r in zip(b_res, r_res):
        assert b["id"] == r["id"]
        checks = [
            ("n0", b["n0"], r["n0"]),
            ("code", b["code"], r["code"]),
            ("actual", b["actual"], r["actual"]),
        ]
        if r["expected"] in ("0", "1"):
            my_corr = "1" if b["actual"] == r["expected"] else "0"
            checks.append(("correct", my_corr, r["correct"]))
        bad = [c for c in checks if c[1] != c[2]]
        if bad:
            res_diffs.append((b["id"], bad))
    print(f"Checked {len(b_res)} rows. Mismatches: {len(res_diffs)}")
    for d in res_diffs[:10]:
        print("  RESULT MISMATCH:", d)

    # 2. Compare blind_probes.csv vs probes.csv
    print("\n=== 2. Comparing blind_probes.csv vs h1/stage2/round3/probes.csv (237 cases) ===")
    b_prb = list(csv.DictReader(open(os.path.join(here, "blind_probes.csv"), encoding="utf-8")))
    r_prb = list(csv.DictReader(open(os.path.join(ref_dir, "probes.csv"), encoding="utf-8")))
    assert len(b_prb) == len(r_prb) == 237

    prb_diffs = []
    for b, br, r in zip(b_prb, b_res, r_prb):
        assert b["id"] == r["id"] == br["id"]
        # Remember code is t0(548) then t1(544)
        p548 = br["code"][0]
        p544 = br["code"][1]
        checks = [
            ("center436", b["b436"], r["center436"]),
            ("minority437", b["p437"], r["minority437"]),
            ("router460", b["b460"], r["router460"]),
            ("port544", p544, r["port544"]),
            ("port548", p548, r["port548"]),
        ]
        bad = [c for c in checks if c[1] != c[2]]
        if bad:
            prb_diffs.append((b["id"], bad))
    print(f"Checked {len(b_prb)} probe rows across 5 fields. Mismatches: {len(prb_diffs)}")
    for d in prb_diffs[:10]:
        print("  PROBE MISMATCH:", d)

    # 3. Compare blind_frames.csv vs frames.csv (all 4029 snapshots)
    print("\n=== 3. Comparing blind_frames.csv vs h1/stage2/round3/frames.csv (4029 snapshots) ===")
    b_frm = csv.DictReader(open(os.path.join(here, "blind_frames.csv"), encoding="utf-8"))
    r_frm = csv.DictReader(open(os.path.join(ref_dir, "frames.csv"), encoding="utf-8"))
    checked = 0
    frm_diffs = []
    for b, r in zip(b_frm, r_frm):
        assert b["id"] == r["id"] and b["t"] == r["t"]
        checked += 1
        if b["occupied"] != r["occupied"]:
            s1 = set(parse_coords(b["occupied"]))
            s2 = set(parse_coords(r["occupied"]))
            frm_diffs.append((b["id"], int(b["t"]), sorted(s1 ^ s2)))
    print(f"Checked {checked} full-plane snapshots. Mismatches: {len(frm_diffs)}")
    for d in frm_diffs[:10]:
        print("  FRAME MISMATCH:", d)


def run_single(st0: State, end: int = 560, port: Coord = (-43, -99)) -> Tuple[str, str, Dict[int, str], List[int]]:
    st = set(st0)
    b0 = b1 = None
    info = {}
    port_hits = []
    for t in range(end + 1):
        if 500 <= t <= 560 and port in st:
            port_hits.append(t)
        if t == 548:
            b0 = "1" if port in st else "0"
        if t == 544:
            b1 = "1" if port in st else "0"
        if t == 436:
            info[436] = fmt_coords(st & BLOCK_436)
        if t == 437:
            info[437] = "1" if (0, 0) in st else "0"
        if t == 460:
            info[460] = fmt_coords(st & BLOCK_460)
        if t < end:
            st = step(st, t & 1)
    code = b0 + b1
    actual = "0" if code == "10" else ("1" if code == "01" else "?")
    return code, actual, info, port_hits


def deep_audit() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    ref_dir = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round3"))
    cases = {r["id"]: r for r in csv.DictReader(open(os.path.join(ref_dir, "cases.csv"), encoding="utf-8"))}
    r_res = list(csv.DictReader(open(os.path.join(ref_dir, "results.csv"), encoding="utf-8")))
    r_prb = {r["id"]: r for r in csv.DictReader(open(os.path.join(ref_dir, "probes.csv"), encoding="utf-8"))}

    # 1. Inspect ALL 17 failures on 000 stray-particle tests
    print("\n=== 4. Anatomy of All 17 Failures on 000 Stray-Particle Tests ===")
    fail_000 = [r for r in r_res if r["group"] == "voter_junk" and r["word"] == "000" and r["correct"] == "0"]
    print(f"  Total junk_000 failures: {len(fail_000)}")
    for r in fail_000:
        p = r_prb[r["id"]]
        print(
            f"  {r['id']} {r['detail']:32s} | code={r['code']}->{r['actual']} "
            f"| c436={p['center436'] or '-':10s} m437={p['minority437']} r460={p['router460'] or '-':18s}"
        )

    # 2. Inspect ALL 6 failing partial_packet cases
    print("\n=== 5. All 6 Failing partial_packet Cases ===")
    for r in r_res:
        if r["group"] == "partial_packet" and r["correct"] == "0":
            p = r_prb[r["id"]]
            print(
                f"  {r['id']} word={r['word']} {r['detail']:38s} | code={r['code']}->{r['actual']} "
                f"| c436={p['center436'] or '-':10s} m437={p['minority437']}"
            )

    # 3. Adversarial Test A: Can a SINGLE stray particle silently flip 111 -> 0 (or break 111 -> ?)?
    print("\n=== 6. Adversarial Probe on 111: Single Stray Particle Impersonating F / Hitting Delay Read Head ===")
    st_111 = set(parse_coords(cases["c0013"]["start"]))
    # In 000, at t=461, the redirected NE particle appears at (-23, -24) moving NE (+1, -1)!
    # Back-project (-23, -24) moving NE (+1, -1) to t=0:
    # (-23 - 461, -24 + 461) = (-484, 437) — wait: at t=461 phase=1, (-23,-24) is at even/odd?
    # Let's check exact free back-projection of (-23, -24) at t=461!
    # At t=461 (odd), step(t=461->462) moves (-23,-24) to (-22,-25), i.e. (+1,-1).
    # So at t=462 (even), (-22,-25) is (even, odd) -> moves (+1,-1)!
    # Back-projecting (-22,-25) by 462 steps: (-22 - 462, -25 + 462) = (-484, 437)!
    # Wait: (-484, 437) WAS ALREADY in junk_111! Why didn't (-484, 437) flip 111 -> 0?!
    # Because (-484, 437) at t=460 is at (-24, -23), which hits (-24, -24) (the SE router point!) at t=460!
    # Wait: what if we inject the fake NE particle AFTER t=460, OR back-project from t=462 -> t=0 skipping (-24,-24)?
    # Wait: at t=460, (-24,-23) collides with (-24,-24) (vertical pair -> stays stationary 1 step -> changes phase!).
    # So to arrive at (-22,-25) at t=462 WITHOUT hitting (-24,-24) at t=460, just shift along the NE ray? No, same ray passes through (-24,-23) at t=460!
    # WAIT: What if a stray particle hits (-24,-24) at t=460 from the SE (NW-moving), i.e., (-23, -23) at t=460?!
    # Back-project (-23, -23) at t=460 (even, odd-odd -> NW (-1,-1)): (-23+460, -23+460) = (437, 437)!
    # And what about hitting the delay read head Q=(-488,-544) or its S-markers at (5,-48)..(12,-55)?
    # Let's test:
    # (a) (437, 437) (fake F hitting router at t=460 from SE!)
    # (b) Stray particles aimed at the delay head Q=(-488,-544) and its S-markers (5,-48)..(12,-55) at t=492!
    # (c) Clock jitter +-2, +-4 on Q=(-488,-544) on 000 and 111!
    candidates_111 = [
        ("fake_F_NW_(437,437)", (437, 437)),
        ("fake_F_NW_(435,435)", (435, 435)),
        ("fake_F_NW_(439,439)", (439, 439)),
        # Hit Q=(-488,-544) at t=10 -> Q is at (-478,-534); a NE particle hitting it from (-488,-524):
        ("hit_Q_at_t10", (-488, -523)),
        # Hit S-marker (5,-48) at t=20 with a NW particle from (25,-28) or SW from (25,-68):
        ("hit_readhead_S1_SW_(25,-68)", (25, -68)),
        ("hit_readhead_S1_NW_(25,-27)", (25, -27)),
        ("hit_readhead_S2_SW_(29,-76)", (29, -76)),
        # Hit port (-43,-99) directly at t=548 with a NW particle from (-43+548, -99+548) = (505, 449):
        ("spoof_port548_NW_(505,449)", (505, 449)),
        # Hit port (-43,-99) directly at t=548 with a NE particle from (-43-548, -99+548) = (-591, 449) (even/odd check):
        ("spoof_port548_SE_(-591,-647)", (-591, -647)),
    ]
    for label, pt in candidates_111:
        if pt in st_111:
            print(f"  {label}: overlap")
            continue
        code, actual, info, hits = run_single(st_111 | {pt})
        print(f"  111 + {label:32s} {str(pt):12s}: code={code}->{actual} hits[500..560]={hits} r460={info[460]}")

    # Also test a small sweep around (437, 437) and around read-head S1/S2 for 111
    flips_111 = []
    q_111 = []
    # Sweep NW-moving particles aimed at (0..15, -58..-45) at t=20..30 (around the delay read-head markers!)
    for dx in range(-4, 16):
        for dy in range(-58, -44):
            pt = (dx + 25, dy + 25)  # odd-odd moves NW
            if (pt[0] & 1) == 0 or (pt[1] & 1) == 0 or pt in st_111:
                continue
            code, actual, _, _ = run_single(st_111 | {pt})
            if actual == "0":
                flips_111.append(pt)
            elif actual == "?":
                q_111.append(pt)
    print(f"  111 sweep aimed at delay read-head S-markers (t~25): flips(1->0)={len(flips_111)}, invalid(?)={len(q_111)}")
    if flips_111:
        print(f"    111 SILENT FLIP (1->0) sample: {flips_111[:5]}")
    if q_111:
        print(f"    111 INVALID (?) sample: {q_111[:5]}")

    # 4. Adversarial Test B: Single-cell time-code vulnerability to ±4 step clock jitter on Q=(-488,-544)
    print("\n=== 7. Read-Clock Q Jitter Test (delta in {-4, -2, +2, +4} on 000 and 111) ===")
    st_000 = set(parse_coords(cases["c0000"]["start"]))
    for name, base_st in [("000", st_000), ("111", st_111)]:
        for d in (-4, -2, 2, 4):
            # Delay Q by +d steps (SE moving): shift Q by (-d, -d)
            st_j = (base_st - {(-488, -544)}) | {(-488 - d, -544 - d)}
            code, actual, _, hits = run_single(st_j)
            print(f"  {name} Q_delay={d:+d}: code={code}->{actual} port_hits[500..560]={hits}")

    # 5. Verify port (-43,-99) hits over [500..560] for all 8 clean binary inputs
    print("\n=== 8. Port (-43,-99) Occupancy over t=500..560 for All 8 Binary Inputs ===")
    for cid in ("c0000", "c0001", "c0003", "c0004", "c0009", "c0010", "c0012", "c0013"):
        st = set(parse_coords(cases[cid]["start"]))
        code, actual, _, hits = run_single(st)
        print(f"  {cid}: code={code}->{actual} all_port_hits[500..560]={hits}")

    # 6. Check if the 6 parked points (400..420, 0) EVER interact with anything in c0000 (000)
    print("\n=== 9. Verify Parked 0-Points (400..420, 0) Never Interact with Circuit in 000 ===")
    st_000_nopark = {p for p in st_000 if p[0] < 400}
    c_p, a_p, i_p, h_p = run_single(st_000)
    c_np, a_np, i_np, h_np = run_single(st_000_nopark)
    # Check full symmetric difference at t=560 minus free-shifted parked points
    s1 = set(st_000)
    s2 = set(st_000_nopark)
    for t in range(560):
        s1 = step(s1, t & 1)
        s2 = step(s2, t & 1)
    expected_park560 = {(x + 560, y + 560) for (x, y) in st_000 if x >= 400}
    print(f"  000 with vs without parked points: exact free-flight separation at t=560? {(s1 - s2) == expected_park560 and not (s2 - s1)}")


if __name__ == "__main__":
    compare_all_files()
    deep_audit()
