#!/usr/bin/env python3
"""Stage 2 exact comparison and deep independent audit for Stage 2 Round 2."""

from __future__ import annotations

import csv
import os
from collections import Counter
from typing import Dict, FrozenSet, List, Set, Tuple

from blind_sim import fmt_coords, local_box, parse_coords, step

Coord = Tuple[int, int]
State = Set[Coord]

PAT_M: FrozenSet[Coord] = frozenset([(0, 1), (0, 2), (1, 1), (1, 2)])
PAT_S: FrozenSet[Coord] = frozenset([(0, -3), (0, 0), (1, -3), (1, 0)])
PORTS0_M: FrozenSet[Coord] = frozenset([(38, 40), (40, 42)])
PORTS1_M: FrozenSet[Coord] = frozenset([(-41, -39), (-39, -37)])


def compare_all_files() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    ref_dir = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round2"))

    cases = {r["id"]: r for r in csv.DictReader(open(os.path.join(ref_dir, "cases.csv"), encoding="utf-8"))}
    blind_slots = list(csv.DictReader(open(os.path.join(here, "blind_slots.csv"), encoding="utf-8")))
    ref_events = list(csv.DictReader(open(os.path.join(ref_dir, "events.csv"), encoding="utf-8")))
    ref_results = list(csv.DictReader(open(os.path.join(ref_dir, "results.csv"), encoding="utf-8")))

    # 1. Compare events.csv (all 1352 slots)
    print("=== 1. Comparing blind_slots.csv vs h1/stage2/round2/events.csv (1352 slots) ===")
    assert len(blind_slots) == len(ref_events) == 1352
    res_by_id = {r["id"]: r for r in ref_results}

    # Build no-probe reference local states at 112, 116, 120 for M, S, empty
    # Note: both M and S have period dividing 4 (M period 1, S period 4), and 112,116,120 are all 0 mod 4
    expected_local_by_group_bit = {}
    for cid, r in res_by_id.items():
        if r["group"] == "no_probe":
            pass
    event_diffs = []
    slots_by_id: Dict[str, List[Dict[str, str]]] = {}
    for b, e in zip(blind_slots, ref_events):
        assert b["id"] == e["id"] and b["slot"] == e["slot"]
        cid = b["id"]
        slots_by_id.setdefault(cid, []).append(b)
        r = res_by_id[cid]
        bit = r["bit"]
        grp = r["group"]
        if bit == "0":
            exp_loc = ""
        elif grp == "baseline":
            exp_loc = "0,-3 0,0 1,-3 1,0"
        else:
            exp_loc = "0,1 0,2 1,1 1,2"
        my_saved = "1" if (b["local112"] == exp_loc and b["local116"] == exp_loc and b["local120"] == exp_loc) else "0"
        my_read_ok = "1" if b["read"] == bit else "0"
        my_both_ok = "1" if (my_read_ok == "1" and my_saved == "1") else "0"

        checks = [
            ("read", b["read"], e["read"]),
            ("hits0", b["hits0"], e["hits0"]),
            ("hits1", b["hits1"], e["hits1"]),
            ("saved", my_saved, e["saved"]),
            ("read_ok", my_read_ok, e["read_ok"]),
            ("both_ok", my_both_ok, e["both_ok"]),
        ]
        bad = [c for c in checks if c[1] != c[2]]
        if bad:
            event_diffs.append((cid, b["slot"], bad))
    print(f"Checked {len(blind_slots)} slots across 6 fields. Mismatches: {len(event_diffs)}")
    for d in event_diffs[:10]:
        print("  EVENT MISMATCH:", d)

    # 2. Compare results.csv (all 562 cases)
    print("\n=== 2. Comparing aggregated blind_slots vs h1/stage2/round2/results.csv (562 cases) ===")
    res_diffs = []
    for r in ref_results:
        cid = r["id"]
        sl = slots_by_id[cid]
        bit = r["bit"]
        grp = r["group"]
        if bit == "0":
            exp_loc = ""
        elif grp == "baseline":
            exp_loc = "0,-3 0,0 1,-3 1,0"
        else:
            exp_loc = "0,1 0,2 1,1 1,2"
        my_n0 = sl[0]["n0"]
        my_rok = "1" if all(s["read"] == bit for s in sl) else "0"
        my_sok = "1" if all(s["local112"] == exp_loc and s["local116"] == exp_loc and s["local120"] == exp_loc for s in sl) else "0"
        my_bok = "1" if (my_rok == "1" and my_sok == "1") else "0"
        checks = [
            ("n0", my_n0, r["n0"]),
            ("read_ok", my_rok, r["read_ok"]),
            ("save_ok", my_sok, r["save_ok"]),
            ("both_ok", my_bok, r["both_ok"]),
        ]
        bad = [c for c in checks if c[1] != c[2]]
        if bad:
            res_diffs.append((cid, bad))
    print(f"Checked {len(ref_results)} cases across 4 fields. Mismatches: {len(res_diffs)}")
    for d in res_diffs[:10]:
        print("  RESULT MISMATCH:", d)

    # 3. Compare frames.csv (all 20,120 snapshots!)
    print("\n=== 3. Comparing blind_frames.csv vs h1/stage2/round2/frames.csv (all 20,120 snapshots) ===")
    blind_map: Dict[Tuple[str, int], str] = {}
    with open(os.path.join(here, "blind_frames.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            blind_map[(row["id"], int(row["t"]))] = row["occupied"]

    common_checked = 0
    extra_ref_frames: List[Tuple[str, int, str]] = []
    frame_diffs = []
    with open(os.path.join(ref_dir, "frames.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["id"], int(row["t"]))
            ref_occ = row["occupied"]
            if key in blind_map:
                common_checked += 1
                if blind_map[key] != ref_occ:
                    s1 = set(parse_coords(blind_map[key]))
                    s2 = set(parse_coords(ref_occ))
                    frame_diffs.append((key, sorted(s1 ^ s2)))
            else:
                extra_ref_frames.append((key[0], key[1], ref_occ))

    print(f"Common snapshots checked: {common_checked}, mismatches: {len(frame_diffs)}")
    print(f"Extra snapshots in ref frames.csv (not required by REVIEW.md): {len(extra_ref_frames)}")
    # Re-simulate and verify all extra_ref_frames too!
    extra_diffs = []
    by_cid_extra: Dict[str, List[Tuple[int, str]]] = {}
    for cid, ft, occ in extra_ref_frames:
        by_cid_extra.setdefault(cid, []).append((ft, occ))
    for cid, targets in by_cid_extra.items():
        st = set(parse_coords(cases[cid]["start"]))
        max_t = max(ft for ft, _ in targets)
        tmap = dict(targets)
        for t in range(max_t + 1):
            if t in tmap:
                if fmt_coords(st) != tmap[t]:
                    extra_diffs.append((cid, t, sorted(st ^ set(parse_coords(tmap[t])))))
            if t < max_t:
                st = step(st, t & 1)
    print(f"Extra snapshots verified by independent re-simulation: {len(extra_ref_frames)}, mismatches: {len(extra_diffs)}")
    for cid, ft, _ in extra_ref_frames:
        print(f"  extra archived frame: {cid} t={ft}")


def audit_minimal_still_life_and_vulnerability() -> None:
    print("\n=== 4. Audit of Minimal Still-Life Proof & Exhaustive <=4-Point Still Life Check ===")
    # Brute-force check all non-empty subsets of size 1, 2, 3 in a 4x4 box (covers any connected/bounded <=3 set
    # because any still life of size <=3 cannot have isolated components of size 1 or 2 -> must lie in a single 2x2!)
    import itertools
    grid = [(x, y) for x in range(4) for y in range(4)]
    for k in (1, 2, 3, 4):
        still = []
        for comb in itertools.combinations(grid, k):
            st = set(comb)
            if step(st, 0) == st and step(st, 1) == st:
                still.append(comb)
        print(f"  k={k} points in [0,3]^2: {len(still)} still-life patterns -> {still[:6]}")

    print("\n=== 5. Vulnerability Test of M: Spatial Probe Shifts dx,dy in [-2,2] (delta=0) ===")
    # Nominal probe at t=0 for delta=0 is (-48, -46)
    def run_M_single(st: State) -> Tuple[str, str, str, bool]:
        cur = set(st)
        h0, h1 = [], []
        locs = {}
        for t in range(121):
            if 64 <= t <= 112:
                if cur & PORTS0_M:
                    h0.append(t)
                if cur & PORTS1_M:
                    h1.append(t)
            if t in (112, 116, 120):
                locs[t] = local_box(cur)
            if t < 120:
                cur = step(cur, t & 1)
        rd = "0" if (h0 and not h1) else ("1" if (h1 and not h0) else "?")
        m_intact = all(locs[t] == "0,1 0,2 1,1 1,2" for t in (112, 116, 120))
        empty_intact = all(locs[t] == "" for t in (112, 116, 120))
        return rd, locs[120], f"h0={h0},h1={h1}", m_intact

    for bit in (0, 1):
        read_fail = 0
        save_fail = 0
        inv_read = 0
        details = []
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if dx == 0 and dy == 0:
                    continue
                probe = (-48 + dx, -46 + dy)
                st = ({probe} | set(PAT_M)) if bit == 1 else {probe}
                rd, loc120, hinfo, m_ok = run_M_single(st)
                exp_rd = str(bit)
                exp_loc = "0,1 0,2 1,1 1,2" if bit == 1 else ""
                r_ok = (rd == exp_rd)
                s_ok = (loc120 == exp_loc)
                if not r_ok:
                    read_fail += 1
                    if rd in ("0", "1") and rd != exp_rd:
                        inv_read += 1
                if not s_ok:
                    save_fail += 1
                if (bit == 1 and (not s_ok or r_ok)) or (bit == 0 and r_ok):
                    details.append((dx, dy, rd, s_ok, loc120))
        print(
            f"  M spatial shift dx,dy in [-2,2]\\{{(0,0)}} bit={bit}: "
            f"read_fail={read_fail}/24, save_fail={save_fail}/24, inverted={inv_read}/24"
        )
        for d in details:
            print(f"    detail (dx={d[0]:+d},dy={d[1]:+d}): read={d[2]}, save_ok={d[3]}, loc120={d[4]!r}")

    print("\n=== 6. Vulnerability Test of M: Single Stray Particle on Radius-24 Perimeter (192 pts, delta=0) ===")
    perim = sorted(
        set(
            [(-24, k) for k in range(-24, 25)]
            + [(24, k) for k in range(-24, 25)]
            + [(k, -24) for k in range(-24, 25)]
            + [(k, 24) for k in range(-24, 25)]
        )
    )
    assert len(perim) == 192
    for bit in (0, 1):
        r_fail = 0
        s_fail = 0
        inv = 0
        bad_cases = []
        for stray in perim:
            base = ({(-48, -46)} | set(PAT_M)) if bit == 1 else {(-48, -46)}
            assert stray not in base
            rd, loc120, hinfo, _ = run_M_single(base | {stray})
            exp_rd = str(bit)
            exp_loc = "0,1 0,2 1,1 1,2" if bit == 1 else ""
            rok = (rd == exp_rd)
            sok = (loc120 == exp_loc)
            if not rok:
                r_fail += 1
                if rd in ("0", "1") and rd != exp_rd:
                    inv += 1
            if not sok:
                s_fail += 1
            if not rok or not sok:
                bad_cases.append((stray, rd, sok, loc120, hinfo))
        print(
            f"  M perimeter-24 single-stray bit={bit} (n=192): "
            f"read_fail={r_fail}/192 ({100*r_fail/192:.2f}%), "
            f"save_fail={s_fail}/192 ({100*s_fail/192:.2f}%), "
            f"inverted={inv}/192"
        )
        for bc in bad_cases[:15]:
            print("   ", bc)
        if len(bad_cases) > 15:
            print(f"    ... ({len(bad_cases) - 15} more)")

    print("\n=== 7. Check ALL Even SE Probe Lanes (x - y = 2k) Hitting M (Can M Reflect Off-Axis?) ===")
    for d_lane in range(-10, 11, 2):
        # Probe starts at (-48, -48 - d_lane) so x - y = d_lane (even, even) -> moves SE (+1,+1)
        p0 = (-48, -48 - d_lane)
        st = set(PAT_M) | {p0}
        for t in range(120):
            st = step(st, t & 1)
        m_ok = PAT_M.issubset(st) and len(st) == 5
        rem = sorted(st - PAT_M)
        # Check velocity of remaining particle(s) at t=120
        vels = []
        for pt in rem:
            q = next(iter(step({pt}, 0)))
            vels.append((pt, (q[0] - pt[0], q[1] - pt[1])))
        print(f"  lane x-y={d_lane:+3d} p0={str(p0):10s}: M_intact={str(m_ok):5s} out@120={vels}")

    print("\n=== 8. Exhaustive Proof Check: Immutability of M under ALL 2^8 Neighbor Configs in Both Phases ===")
    # Cells sharing phase-0 or phase-1 blocks with M={(0,1),(0,2),(1,1),(1,2)}:
    # Phase-0 blocks touching M: (0,0) has (0,0),(1,0); (0,2) has (0,3),(1,3) -> 4 neighbor cells
    # Phase-1 blocks touching M: (-1,1) has (-1,1),(-1,2); (1,1) has (2,1),(2,2) -> 4 neighbor cells
    nbrs = [(0, 0), (1, 0), (0, 3), (1, 3), (-1, 1), (-1, 2), (2, 1), (2, 2)]
    all_immutable = True
    for mask in range(1 << len(nbrs)):
        ext = {nbrs[i] for i in range(len(nbrs)) if (mask >> i) & 1}
        st = set(PAT_M) | ext
        for p in (0, 1):
            out = step(st, p)
            if not PAT_M.issubset(out):
                all_immutable = False
    print(f"  All 256 neighbor configs x 2 phases preserve M subset of step(M U ext, p): {all_immutable}")

    print("\n=== 9. Verify Odd-Phase Inverted Misread Range (delta) in events.csv ===")
    ref_dir = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "stage2", "round2"))
    res_map = {r["id"]: r for r in csv.DictReader(open(os.path.join(ref_dir, "results.csv"), encoding="utf-8"))}
    for grp in ("static", "baseline"):
        for bit in ("0", "1"):
            invs = []
            for e in csv.DictReader(open(os.path.join(ref_dir, "events.csv"), encoding="utf-8")):
                r = res_map[e["id"]]
                if r["group"] == grp and r["bit"] == bit:
                    if e["read"] in ("0", "1") and e["read"] != bit:
                        invs.append((e["id"], int(e["delta"]), e["read"]))
            print(f"  group={grp:8s} bit={bit}: {len(invs):2d} inverted reads, deltas={[x[1] for x in invs]}, first={invs[0] if invs else None}")


if __name__ == "__main__":
    compare_all_files()
    audit_minimal_still_life_and_vulnerability()
