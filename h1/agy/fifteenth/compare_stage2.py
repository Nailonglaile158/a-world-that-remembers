#!/usr/bin/env python3
"""Stage 2 comparison & audit script for Round 15 blind review.

Compares independent blind_sim.py outputs against:
  - h1/fifteenth/results.csv (all 24 rows, every column)
  - h1/fifteenth/frames.csv  (all 51 full-plane snapshots)
and inspects exact collision frames for missing/main (t=91..102, 136..145, 176..184)
plus extra adversarial probes (delayed signals, turn shifts).
"""

from __future__ import annotations

import csv
import os
from typing import Dict, List, Set, Tuple

from blind_sim import (
    PAT_A,
    PAT_B,
    TOTAL_FRAMES,
    cheb,
    classify_center,
    fmt_pts,
    parse_points,
    simulate_case,
    step,
)

Coord = Tuple[int, int]


def map_action(res: Dict[str, object]) -> str:
    cnt = res["ring128_count"]
    if cnt == 0:
        return "none"
    if cnt == 1:
        return "incomplete"
    dsum = res["ring128_disp_sum"]
    if dsum == (-2, 0):
        return "west"
    if dsum == (2, 0):
        return "east"
    if dsum == (0, -2):
        return "north"
    return f"other({dsum})"


def map_test264(res: Dict[str, object]) -> str:
    s = res["occ_40_40"]
    r = res["occ_m43_m43"]
    if s == 1 and r == 0:
        return "straight"
    if s == 0 and r == 1:
        return "reflected"
    if s == 0 and r == 0:
        return "none"
    return "both"


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    fifteenth = os.path.normpath(os.path.join(here, "..", "..", "fifteenth"))

    cases = list(csv.DictReader(open(os.path.join(fifteenth, "cases.csv"), encoding="utf-8")))
    sim_map = {
        (r["signal"], r["variant"]): simulate_case(r["signal"], r["variant"], r["start"], r["edit"])
        for r in cases
    }

    # 1. Compare results.csv row-by-row, column-by-column
    print("=== 1. Comparing against h1/fifteenth/results.csv (24 rows) ===")
    res_rows = list(csv.DictReader(open(os.path.join(fifteenth, "results.csv"), encoding="utf-8")))
    assert len(res_rows) == len(cases)
    res_mismatches = []
    for row in res_rows:
        key = (row["signal"], row["variant"])
        mine = sim_map[key]
        mine_dict = {
            "n0": str(mine["start_count"]),
            "n264": str(mine["end_count"]),
            "t64": mine["center"][64]["label"],
            "out128": fmt_pts(mine["ring128_points"]),
            "action": map_action(mine),
            "t208": mine["center"][208]["label"],
            "test264": map_test264(mine),
            "t264": mine["center"][264]["label"],
        }
        diffs = []
        for col, mval in mine_dict.items():
            if mval != row[col]:
                diffs.append((col, row[col], mval))
        if diffs:
            res_mismatches.append((key, diffs))
    print(f"Checked {len(res_rows)} rows across 8 output columns. Mismatches: {len(res_mismatches)}")
    for item in res_mismatches:
        print("  MISMATCH:", item)

    # 2. Compare frames.csv (all 51 full-plane snapshots)
    print("\n=== 2. Comparing against h1/fifteenth/frames.csv (51 full-plane snapshots) ===")
    frame_rows = list(csv.DictReader(open(os.path.join(fifteenth, "frames.csv"), encoding="utf-8")))
    frame_mismatches = []
    for row in frame_rows:
        sig = row["signal"]
        t = int(row["t"])
        ref_pts = frozenset(parse_points(row["occupied"]))
        my_pts = sim_map[(sig, "main")]["frames"][t]
        if my_pts != ref_pts:
            sym_diff = sorted(my_pts ^ ref_pts)
            frame_mismatches.append((sig, t, sym_diff))
    print(f"Checked {len(frame_rows)} full-plane frames. Mismatches: {len(frame_mismatches)}")
    for item in frame_mismatches:
        print("  FRAME MISMATCH:", item)

    # 3. Verify exact physics of missing/main at t=91..102 (checking README's narration)
    print("\n=== 3. Exact frame-by-frame trace of missing/main (t=91..102) ===")
    m_frames = sim_map[("missing", "main")]["frames"]
    for t in range(91, 103):
        # Show particles inside [-2, 12] x [-8, 6]
        near = sorted(p for p in m_frames[t] if -2 <= p[0] <= 12 and -8 <= p[1] <= 6)
        # Also highlight non-A/B particles if we subtract undisturbed A/B at t mod 4
        print(f"  t={t:3d}: {near}")

    # 4. Verify exact physics of missing/main at t=136..145 and t=176..184
    print("\n=== 4. Exact trace of missing/main turn (t=136..145) & A-dissolution (t=176..184) ===")
    for t in (136, 137, 138, 139, 144):
        near = sorted(p for p in m_frames[t] if 30 <= p[0] <= 55 and -45 <= p[1] <= -30)
        print(f"  turn t={t:3d}: {near}")
    for t in range(176, 185):
        near = sorted(p for p in m_frames[t] if -4 <= p[0] <= 6 and -6 <= p[1] <= 4)
        print(f"  hitA t={t:3d}: {near}")

    # 5. Extra adversarial probes: late signal arrival & turn sensitivity
    print("\n=== 5. Adversarial Probes: Late Signal Arrival (delayed 0 or 1) & Turn Perturbation ===")
    base_missing = next(r["start"] for r in cases if r["signal"] == "missing" and r["variant"] == "main")
    base_pts = parse_points(base_missing)

    for label, sig_pt, delays in [
        ("late_0", (31, 29), [4, 8, 16, 40, 64, 128]),
        ("late_1", (31, 25), [4, 8, 16, 40, 64, 128]),
    ]:
        for d in delays:
            # Moving NW (-1,-1): delaying arrival by d steps means shifting initial pos by (+d, +d)
            pt = (sig_pt[0] + d, sig_pt[1] + d)
            if pt in base_pts:
                print(f"  {label}+{d:3d}: overlap at start")
                continue
            pts_str = fmt_pts(base_pts | {pt})
            res = simulate_case(f"{label}+{d}", "probe", pts_str, "")
            print(
                f"  {label}+{d:3d}: c64={res['center'][64]['label']:7s} c128={res['center'][128]['label']:7s} "
                f"act={map_action(res):10s} c208={res['center'][208]['label']:7s} "
                f"test264={map_test264(res):9s} c264={res['center'][264]['label']:7s}"
            )

    # Check turn perturbations around (179, 97)
    print("\n  Turn coordinate perturbations around (179, 97) on missing/main:")
    base_no_turn = parse_points(
        next(r["start"] for r in cases if r["signal"] == "missing" and r["variant"] == "no_turn")
    )
    for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-2, -2), (2, 2)]:
        tpt = (179 + dx, 97 + dy)
        res = simulate_case("missing", f"turn_{tpt}", fmt_pts(base_no_turn | {tpt}), "")
        print(
            f"  turn={str(tpt):10s} (dx={dx:+d},dy={dy:+d}): "
            f"act={map_action(res):6s} c208={res['center'][208]['label']:7s} "
            f"test264={map_test264(res):9s} c264={res['center'][264]['label']:7s}"
        )


if __name__ == "__main__":
    main()
