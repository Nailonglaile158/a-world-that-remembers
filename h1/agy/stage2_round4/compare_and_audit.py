#!/usr/bin/env python3
"""Stage 2 exact comparison (all 44 results, 264 forks, all 3608 full-plane snapshots)
and deep independent audit for Stage 2 Round 4."""

from __future__ import annotations

import csv
import os
import time
from typing import Dict, FrozenSet, List, Set, Tuple

from blind_sim import (
    ACTIVE_2048,
    CENTERS,
    FORK_BLOCKS,
    OSC_S,
    fmt_coords,
    parse_coords,
    step,
)

Coord = Tuple[int, int]
State = Set[Coord]


def get_osc_phases() -> List[FrozenSet[Coord]]:
    phases = [OSC_S]
    st = set(OSC_S)
    for t in range(4):
        st = step(st, t & 1)
        phases.append(frozenset(st))
    assert phases[4] == OSC_S
    return phases[:4]


OSC_PHASES = get_osc_phases()


def compare_all_and_verify_3608_frames() -> None:
    t0 = time.time()
    here = os.path.dirname(os.path.abspath(__file__))
    ref_dir = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round4"))

    cases = list(csv.DictReader(open(os.path.join(ref_dir, "cases.csv"), encoding="utf-8")))
    case_map = {r["id"]: r for r in cases}
    b_res = list(csv.DictReader(open(os.path.join(here, "blind_results.csv"), encoding="utf-8")))
    r_res = list(csv.DictReader(open(os.path.join(ref_dir, "results.csv"), encoding="utf-8")))
    b_frk = list(csv.DictReader(open(os.path.join(here, "blind_forks.csv"), encoding="utf-8")))
    r_frk = list(csv.DictReader(open(os.path.join(ref_dir, "forks.csv"), encoding="utf-8")))

    # 1. Compare results.csv (44 rows)
    print("=== 1. Comparing blind_results.csv vs h1/stage2/round4/results.csv (44 cases) ===")
    assert len(b_res) == len(r_res) == 44
    res_diffs = []
    for b, r in zip(b_res, r_res):
        assert b["id"] == r["id"]
        my_corr = "1" if b["actual"] == r["expected"] else "0"
        checks = [
            ("n0", b["n0"], r["n0"]),
            ("code", b["code"], r["code"]),
            ("actual", b["actual"], r["actual"]),
            ("correct", my_corr, r["correct"]),
            ("reads64", b["reads64"], r["reads64"]),
            ("cores64", b["saved64"], r["cores64"]),
            ("activeH", b["active2048"], r["activeH"]),
            ("codedH", b["lanes2048"], r["codedH"]),
            ("endcores", b["saved_end"], r["endcores"]),
        ]
        bad = [c for c in checks if c[1] != c[2]]
        if bad:
            res_diffs.append((b["id"], bad))
    print(f"Checked 44 rows across 9 fields. Mismatches: {len(res_diffs)}")
    for d in res_diffs[:10]:
        print("  RESULT MISMATCH:", d)

    # 2. Compare forks.csv (264 rows)
    print("\n=== 2. Comparing blind_forks.csv vs h1/stage2/round4/forks.csv (264 rows) ===")
    b_frk_map = {(r["id"], f"{r['ox']},{r['oy']}", int(r["t"])): (r["pat_t"], r["pat_t1"]) for r in b_frk}
    assert len(r_frk) == 264
    frk_diffs = []
    for r in r_frk:
        key = (r["id"], r["origin"], int(r["t"]))
        mine = b_frk_map[key]
        if mine != (r["before"], r["after"]):
            frk_diffs.append((key, (r["before"], r["after"]), mine))
    print(f"Checked {len(r_frk)} fork-block rows. Mismatches: {len(frk_diffs)}")
    for d in frk_diffs[:10]:
        print("  FORK MISMATCH:", d)

    # 3. Compare ALL 3,608 full-plane snapshots in frames.csv + check held_after64 & exact box cleanliness 64..2608
    print("\n=== 3. Verifying ALL 3,608 full-plane snapshots in frames.csv + held_after64 + exact box 64..2608 ===")
    ref_frames_by_id: Dict[str, Dict[int, str]] = {}
    with open(os.path.join(ref_dir, "frames.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ref_frames_by_id.setdefault(row["id"], {})[int(row["t"])] = row["occupied"]

    total_snaps_checked = 0
    snap_diffs = []
    held_diffs = []
    box_graze_events: Dict[str, List[Tuple[int, int]]] = {}

    r_res_map = {r["id"]: r for r in r_res}
    for row in cases:
        cid = row["id"]
        st = set(parse_coords(row["start"]))
        end = int(row["end"])
        target_snaps = ref_frames_by_id[cid]

        # Track held_after64 (S orbit occupied at every t=64..end) and exact_box_after64 ([-7,7]^2 == S_phase)
        held = [True, True, True]
        exact_box = [True, True, True]
        first_graze = [None, None, None]

        for t in range(end + 1):
            if t in target_snaps:
                total_snaps_checked += 1
                my_occ = fmt_coords(st)
                if my_occ != target_snaps[t]:
                    s2 = set(parse_coords(target_snaps[t]))
                    snap_diffs.append((cid, t, sorted(st ^ s2)))
            if t >= 64:
                ph = OSC_PHASES[t & 3]
                for idx, (cx, cy) in enumerate(CENTERS):
                    s_pts = {(cx + ox, cy + oy) for (ox, oy) in ph}
                    if not s_pts.issubset(st):
                        held[idx] = False
                        exact_box[idx] = False
                    else:
                        # Check if any extra particle entered [-7,7]^2 around (cx,cy)
                        extras = [
                            p for p in st
                            if cx - 7 <= p[0] <= cx + 7 and cy - 7 <= p[1] <= cy + 7 and p not in s_pts
                        ]
                        if extras:
                            exact_box[idx] = False
                            if first_graze[idx] is None:
                                first_graze[idx] = (t, extras)
            if t < end:
                st = step(st, t & 1)

        my_held = "".join("1" if h else "0" for h in held)
        if my_held != r_res_map[cid]["held_after64"]:
            held_diffs.append((cid, r_res_map[cid]["held_after64"], my_held))
        if any(held[i] and not exact_box[i] for i in range(3)):
            box_graze_events[cid] = [(i, first_graze[i]) for i in range(3) if held[i] and not exact_box[i]]

    elapsed = time.time() - t0
    print(f"Verified ALL {total_snaps_checked} snapshots in frames.csv in {elapsed:.2f}s. Mismatches: {len(snap_diffs)}")
    print(f"Verified held_after64 across all 44 cases. Mismatches: {len(held_diffs)}")
    print(f"Cases where a held marker's [-7,7]^2 box was grazed by extra particles in t=64..2608: {len(box_graze_events)}")
    for k, v in box_graze_events.items():
        print(f"  GRAZE {k}: {v}")


def audit_costs_and_adversarial() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    ref_dir = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round4"))
    cases = {r["id"]: r for r in csv.DictReader(open(os.path.join(ref_dir, "cases.csv"), encoding="utf-8"))}

    # 1. Verify bounding box of all 8 clean cases + check absence of old 6 free-projected voter inputs
    print("\n=== 4. Bounding Box & Absence of Old Free-Projected 6 Inputs at t=0 ===")
    for i in range(8):
        cid = f"c{i:04d}"
        pts = parse_coords(cases[cid]["start"])
        xs = [x for x, _ in pts]
        ys = [y for _, y in pts]
        w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        if i in (0, 7):
            print(f"  {cid}: n0={len(pts)}, x=[{min(xs)},{max(xs)}], y=[{min(ys)},{max(ys)}], bbox={w}x{h}={w*h}")

    # Back-project ACTIVE_2048 2048 steps in empty space to check old t=0 coordinates
    old_t0 = []
    for pt in ACTIVE_2048:
        st = {pt}
        for t in range(2048 - 1, -1, -1):
            st = step(st, t & 1)
        old_t0.append(next(iter(st)))
    print("  Free-back-projected t=0 coords of ACTIVE_2048:", old_t0)
    any_present = []
    for cid, row in cases.items():
        ss = set(parse_coords(row["start"]))
        hit = [p for p in old_t0 if p in ss]
        if hit:
            any_present.append((cid, hit))
    print(f"  Any of the 6 old free-projected input coords present in ANY of 44 cases? {any_present}")

    # 2. Check read-clock Q (+4 jitter) on end-to-end 000 (c0000) and 111 (c0007)
    print("\n=== 5. Adversarial Probes on End-to-End Round 4 (Q Clock Jitter & Single-Stray on 111 Read Head) ===")
    def run_e2e(st0: State) -> Tuple[str, str, List[int]]:
        st = set(st0)
        port = (-43, -99)
        b0 = b1 = None
        hits = []
        for t in range(2609):
            if 2560 <= t <= 2608 and port in st:
                hits.append(t)
            if t == 2596:
                b0 = "1" if port in st else "0"
            if t == 2592:
                b1 = "1" if port in st else "0"
            if t < 2608:
                st = step(st, t & 1)
        code = b0 + b1
        act = "0" if code == "10" else ("1" if code == "01" else "?")
        return code, act, hits

    st000 = set(parse_coords(cases["c0000"]["start"]))
    st111 = set(parse_coords(cases["c0007"]["start"]))
    q_pt = (-2536, -2592)
    assert q_pt in st000 and q_pt in st111
    for name, base in [("000", st000), ("111", st111)]:
        for d in (-4, -2, 2, 4):
            st_j = (base - {q_pt}) | {(q_pt[0] - d, q_pt[1] - d)}
            code, act, hits = run_e2e(st_j)
            print(f"  E2E {name} Q_delay={d:+d}: code={code}->{act} port_hits[2560..2608]={hits}")

    # 3. Single stray hitting Q or read-head S-marker on 111
    for label, pt in [
        ("hit_Q_at_t10", (-2536, -2571)),
        ("hit_readhead_S_(21,-33)", (21, -33)),
        ("hit_readhead_S_(23,-33)", (23, -33)),
    ]:
        code, act, hits = run_e2e(st111 | {pt})
        print(f"  E2E 111 + {label:25s} {str(pt):14s}: code={code}->{act} hits={hits}")

    # 4. Check what happened to the bypass-fork NW aux (3137, 3537) in c0009 (silent fault on C0)
    print("\n=== 6. Trace why c0009's 0-bypass fork at (1216,1616)@1920 lost its NW partner (3137,3537) ===")
    s_clean = set(parse_coords(cases["c0007"]["start"]))
    s_c0009 = set(parse_coords(cases["c0009"]["start"]))
    # Track (3137,3537) moving NW (-1,-1): at step t it should be (3137-t, 3537-t)
    first_dev = None
    for t in range(1921):
        exp = (3137 - t, 3537 - t)
        if exp not in s_c0009 and first_dev is None:
            near = sorted(p for p in s_c0009 if abs(p[0] - exp[0]) <= 3 and abs(p[1] - exp[1]) <= 3)
            first_dev = (t, exp, near)
            break
        if t < 1920:
            s_c0009 = step(s_c0009, t & 1)
    print(f"  c0009 bypass-fork NW aux (3137,3537) first deviated from free NW path: {first_dev}")


if __name__ == "__main__":
    compare_all_and_verify_3608_frames()
    audit_costs_and_adversarial()
