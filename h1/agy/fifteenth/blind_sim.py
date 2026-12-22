#!/usr/bin/env python3
"""Independent blind BBM simulator for Round 15 review.

Uses Python standard library only. Does not import any project script.
Reads ONLY h1/fifteenth/cases.csv and saves all outputs inside h1/agy/fifteenth/.
"""

from __future__ import annotations

import csv
import json
import os
from typing import Dict, FrozenSet, Iterable, List, Optional, Set, Tuple

Coord = Tuple[int, int]
State = Set[Coord]

# Bit order: TL(8), TR(4), BL(2), BR(1)
# Swaps: 1000 <-> 0001 (8<->1), 0100 <-> 0010 (4<->2), 1001 <-> 0110 (9<->6)
RULE = (0, 8, 4, 3, 2, 5, 9, 7, 1, 6, 10, 11, 12, 13, 14, 15)

PAT_A: FrozenSet[Coord] = frozenset([(0, -3), (1, -3), (0, 0), (1, 0)])
PAT_B: FrozenSet[Coord] = frozenset((x + 8, y + 4) for x, y in PAT_A)

CENTER_FRAMES = (64, 128, 208, 264)
TOTAL_FRAMES = 264


def step(state: State, phase: int) -> State:
    """Apply one Margolus 2x2 reversible block update at phase (t mod 2)."""
    blocks: Dict[Coord, int] = {}
    for x, y in state:
        dx = (x - phase) & 1
        dy = (y - phase) & 1
        bx = x - dx
        by = y - dy
        bit = 8 >> (dy * 2 + dx)
        key = (bx, by)
        blocks[key] = blocks.get(key, 0) | bit

    nxt: State = set()
    for (bx, by), mask in blocks.items():
        out = RULE[mask]
        if out & 8:
            nxt.add((bx, by))
        if out & 4:
            nxt.add((bx + 1, by))
        if out & 2:
            nxt.add((bx, by + 1))
        if out & 1:
            nxt.add((bx + 1, by + 1))
    return nxt


def unit_test_rule() -> None:
    expected = {
        0b1000: 0b0001,
        0b0001: 0b1000,
        0b0100: 0b0010,
        0b0010: 0b0100,
        0b1001: 0b0110,
        0b0110: 0b1001,
    }
    for p in (0, 1):
        for bx in (-10 + p, 0 + p, 14 + p):
            for by in (-8 + p, 0 + p, 10 + p):
                for mask in range(16):
                    st = set()
                    if mask & 8:
                        st.add((bx, by))
                    if mask & 4:
                        st.add((bx + 1, by))
                    if mask & 2:
                        st.add((bx, by + 1))
                    if mask & 1:
                        st.add((bx + 1, by + 1))
                    out = step(st, p)
                    em = expected.get(mask, mask)
                    exp = set()
                    if em & 8:
                        exp.add((bx, by))
                    if em & 4:
                        exp.add((bx + 1, by))
                    if em & 2:
                        exp.add((bx, by + 1))
                    if em & 1:
                        exp.add((bx + 1, by + 1))
                    assert out == exp
                    assert step(out, p) == st


def cheb(pt: Coord) -> int:
    return max(abs(pt[0]), abs(pt[1]))


def parse_points(s: str) -> State:
    pts: State = set()
    tokens = s.strip().split()
    for tok in tokens:
        xs, ys = tok.split(",")
        pt = (int(xs), int(ys))
        assert pt not in pts, f"Duplicate initial point {pt}"
        pts.add(pt)
    return pts


def fmt_pts(pts: Iterable[Coord]) -> str:
    return " ".join(f"{x},{y}" for x, y in sorted(pts))


def classify_center(pts: Set[Coord]) -> str:
    fs = frozenset(pts)
    if fs == frozenset():
        return "00"
    if fs == PAT_A:
        return "10"
    if fs == PAT_B:
        return "01"
    if fs == (PAT_A | PAT_B):
        return "11"
    return f"OTHER({len(fs)})"


def apply_edit(state: State, frame: int, edit: str) -> Tuple[State, Optional[str]]:
    """Apply scheduled edit at frame 64 or 144. Returns (new_state, note)."""
    if not edit:
        return state, None
    if len(edit) == 2 and edit.isdigit() and set(edit) <= {"0", "1"}:
        if frame == 64:
            removed = {p for p in state if cheb(p) <= 12}
            nxt = {p for p in state if cheb(p) > 12}
            if edit[0] == "1":
                nxt |= PAT_A
            if edit[1] == "1":
                nxt |= PAT_B
            return nxt, f"edit64:{edit}(removed={len(removed)},added={len(nxt)-(len(state)-len(removed))})"
    elif edit in ("return", "away"):
        if frame == 144:
            target = (35, -34) if edit == "return" else (48, -34)
            assert target in state, f"Edit {edit} at frame 144 failed: {target} not present!"
            nxt = set(state)
            nxt.remove(target)
            return nxt, f"edit144:{edit}(removed={target})"
    else:
        raise ValueError(f"Unknown edit spec: {edit!r}")
    return state, None


def simulate_case(signal: str, variant: str, start_str: str, edit: str) -> Dict[str, object]:
    st = parse_points(start_str)
    frames: List[FrozenSet[Coord]] = [frozenset(st)]
    edit_notes: List[str] = []

    count_ok = True
    rev_ok = True
    edit_pre_count = None
    edit_post_count = None

    for t in range(TOTAL_FRAMES):
        p = t & 1
        nxt = step(st, p)
        # Check conservation & same-phase reversal BEFORE any edit at frame t+1
        if len(nxt) != len(st):
            count_ok = False
        if step(nxt, p) != st:
            rev_ok = False

        frame_idx = t + 1
        if edit:
            pre_len = len(nxt)
            nxt_edited, note = apply_edit(nxt, frame_idx, edit)
            if note is not None:
                edit_pre_count = pre_len
                edit_post_count = len(nxt_edited)
                edit_notes.append(note)
                nxt = nxt_edited

        st = nxt
        frames.append(frozenset(st))

    # Observation 1: d <= 12 at frames 64, 128, 208, 264
    center_obs: Dict[int, Dict[str, str]] = {}
    for f in CENTER_FRAMES:
        cpts = {p for p in frames[f] if cheb(p) <= 12}
        center_obs[f] = {
            "label": classify_center(cpts),
            "points": fmt_pts(cpts),
            "count": len(cpts),
        }

    # Observation 2: at frame 128, 16 <= d <= 48, check displacements 128 -> 129
    f128 = frames[128]
    f129 = frames[129]
    ring_128 = sorted(p for p in f128 if 16 <= cheb(p) <= 48)

    # Verify each ring_128 point is isolated in its phase-0 2x2 block at frame 128
    # so displacement 128->129 is unambiguously defined
    disps: List[Tuple[Coord, Coord, Coord]] = []  # (pt128, pt129, (dx, dy))
    isolated_ok = True
    for pt in ring_128:
        bx = pt[0] - (pt[0] & 1)
        by = pt[1] - (pt[1] & 1)
        block_pts = [
            q for q in f128
            if bx <= q[0] <= bx + 1 and by <= q[1] <= by + 1
        ]
        if len(block_pts) != 1:
            isolated_ok = False
        img = next(iter(step({pt}, 0)))
        assert img in f129, f"Expected image {img} of {pt} in frame 129 for {signal}/{variant}"
        disps.append((pt, img, (img[0] - pt[0], img[1] - pt[1])))

    if len(ring_128) == 2:
        disp_sum = (disps[0][2][0] + disps[1][2][0], disps[0][2][1] + disps[1][2][1])
    else:
        disp_sum = None

    # Observation 3: frame 264 occupancy of (40,40) and (-43,-43)
    f264 = frames[264]
    occ_40_40 = 1 if (40, 40) in f264 else 0
    occ_m43_m43 = 1 if (-43, -43) in f264 else 0

    return {
        "signal": signal,
        "variant": variant,
        "edit": edit,
        "start_count": len(frames[0]),
        "end_count": len(frames[TOTAL_FRAMES]),
        "count_ok": count_ok,
        "rev_ok": rev_ok,
        "edit_notes": edit_notes,
        "edit_pre_count": edit_pre_count,
        "edit_post_count": edit_post_count,
        "center": center_obs,
        "ring128_count": len(ring_128),
        "ring128_isolated_ok": isolated_ok,
        "ring128_points": ring_128,
        "ring128_disps": disps,
        "ring128_disp_sum": disp_sum,
        "occ_40_40": occ_40_40,
        "occ_m43_m43": occ_m43_m43,
        "frames": frames,
    }


def main() -> None:
    unit_test_rule()
    here = os.path.dirname(os.path.abspath(__file__))
    cases_path = os.path.normpath(os.path.join(here, "..", "..", "fifteenth", "cases.csv"))

    rows = []
    with open(cases_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)

    # Run the 3 main cases first, then all remaining cases
    ordered = [r for r in rows if r["variant"] == "main"] + [r for r in rows if r["variant"] != "main"]
    results_by_key: Dict[Tuple[str, str], Dict[str, object]] = {}
    results_in_csv_order: List[Dict[str, object]] = []

    print(f"Unit test PASS. Running {len(ordered)} cases from cases.csv (3 main first)...")
    for r in ordered:
        res = simulate_case(r["signal"], r["variant"], r["start"], r["edit"])
        results_by_key[(r["signal"], r["variant"])] = res

    for r in rows:
        results_in_csv_order.append(results_by_key[(r["signal"], r["variant"])])

    assert all(r["count_ok"] and r["rev_ok"] for r in results_in_csv_order), "Conservation or reversibility failed!"
    print("All 24 cases: particle conservation OK & same-phase reversibility OK at every step (0..263).")

    # Also compute frame-128 full-plane diff vs no_trigger for each signal (plus synthetic both/no_trigger)
    both_row = next(r for r in rows if r["signal"] == "both")
    both_nt_pts = [p for p in both_row["start"].split() if p not in ("-84,-92", "97,-96")]
    both_nt_res = simulate_case("both", "synthetic_no_trigger", " ".join(both_nt_pts), "")

    # Save blind_results.csv
    out_csv = os.path.join(here, "blind_results.csv")
    fieldnames = [
        "signal", "variant", "edit",
        "start_count", "end_count", "count_ok", "rev_ok",
        "c64", "c128", "c208", "c264",
        "c64_pts", "c128_pts", "c208_pts", "c264_pts",
        "ring128_count", "ring128_pts", "ring128_vecs", "ring128_disp_sum",
        "f128_added_vs_no_trigger", "f128_removed_vs_no_trigger",
        "occ_40_40", "occ_m43_m43",
    ]
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for res in results_in_csv_order:
            sig = res["signal"]
            nt = both_nt_res if sig == "both" else results_by_key[(sig, "no_trigger")]
            f128 = res["frames"][128]
            nt128 = nt["frames"][128]
            added = sorted(f128 - nt128)
            removed = sorted(nt128 - f128)
            vecs_str = "; ".join(f"{pt}->{v}" for pt, _, v in res["ring128_disps"])
            dsum = res["ring128_disp_sum"]
            dsum_str = "" if dsum is None else f"({dsum[0]},{dsum[1]})"
            w.writerow({
                "signal": sig,
                "variant": res["variant"],
                "edit": res["edit"],
                "start_count": res["start_count"],
                "end_count": res["end_count"],
                "count_ok": res["count_ok"],
                "rev_ok": res["rev_ok"],
                "c64": res["center"][64]["label"],
                "c128": res["center"][128]["label"],
                "c208": res["center"][208]["label"],
                "c264": res["center"][264]["label"],
                "c64_pts": res["center"][64]["points"],
                "c128_pts": res["center"][128]["points"],
                "c208_pts": res["center"][208]["points"],
                "c264_pts": res["center"][264]["points"],
                "ring128_count": res["ring128_count"],
                "ring128_pts": fmt_pts(res["ring128_points"]),
                "ring128_vecs": vecs_str,
                "ring128_disp_sum": dsum_str,
                "f128_added_vs_no_trigger": fmt_pts(added),
                "f128_removed_vs_no_trigger": fmt_pts(removed),
                "occ_40_40": res["occ_40_40"],
                "occ_m43_m43": res["occ_m43_m43"],
            })

    # Print full readable summary table
    print("\n=== Summary Table (All 24 Cases) ===")
    hdr = f"{'signal':7s} {'variant':11s} {'edit':6s} | {'64':6s} {'128':6s} {'208':6s} {'264':6s} | {'r128':4s} {'sum':8s} | {'(40,40)':7s} {'(-43,-43)':9s}"
    print(hdr)
    print("-" * len(hdr))
    for res in results_in_csv_order:
        dsum = res["ring128_disp_sum"]
        dsum_s = "-" if dsum is None else f"({dsum[0]:+d},{dsum[1]:+d})"
        print(
            f"{res['signal']:7s} {res['variant']:11s} {res['edit'] or '-':6s} | "
            f"{res['center'][64]['label']:6s} {res['center'][128]['label']:6s} "
            f"{res['center'][208]['label']:6s} {res['center'][264]['label']:6s} | "
            f"{res['ring128_count']:4d} {dsum_s:8s} | "
            f"{res['occ_40_40']:7d} {res['occ_m43_m43']:9d}"
        )

    print("\n=== Detailed Frame-128 Ring (16<=d<=48) & Full-Plane Diff vs no_trigger ===")
    for res in results_in_csv_order:
        sig = res["signal"]
        nt = both_nt_res if sig == "both" else results_by_key[(sig, "no_trigger")]
        added = sorted(res["frames"][128] - nt["frames"][128])
        removed = sorted(nt["frames"][128] - res["frames"][128])
        vecs = [(pt, v) for pt, _, v in res["ring128_disps"]]
        print(f"  {sig:7s}/{res['variant']:11s}: ring128={vecs} | +vs_nt={added} | -vs_nt={removed}")

    # Also save full frames for key snapshots (0, 64, 128, 129, 144, 208, 264) to blind_frames.csv
    key_fs = (0, 64, 128, 129, 144, 208, 264)
    out_frames = os.path.join(here, "blind_frames.csv")
    with open(out_frames, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["signal", "variant", "frame", "count", "points"])
        for res in results_in_csv_order:
            for fi in key_fs:
                w.writerow([res["signal"], res["variant"], fi, len(res["frames"][fi]), fmt_pts(res["frames"][fi])])

    # Print any non-AB center states at 64, 128, 208, 264
    print("\n=== Non-AB Center States (d<=12) ===")
    any_other = False
    for res in results_in_csv_order:
        for fi in CENTER_FRAMES:
            lbl = res["center"][fi]["label"]
            if lbl.startswith("OTHER"):
                any_other = True
                print(f"  {res['signal']}/{res['variant']} frame {fi}: {lbl} pts={res['center'][fi]['points']}")
    if not any_other:
        print("  None — every case at frames 64, 128, 208, 264 is an exact subset combination of A and B!")


if __name__ == "__main__":
    main()
