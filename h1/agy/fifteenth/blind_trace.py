#!/usr/bin/env python3
"""Blind causal & collision tracer for Round 15 (Stage 1 only; reads only cases.csv)."""

from __future__ import annotations

import csv
import os
from typing import Dict, FrozenSet, List, Set, Tuple

from blind_sim import PAT_A, PAT_B, TOTAL_FRAMES, cheb, classify_center, simulate_case, step

Coord = Tuple[int, int]
State = Set[Coord]


def get_undisturbed_oscillator_frames(pat: FrozenSet[Coord]) -> List[FrozenSet[Coord]]:
    frames = [pat]
    st = set(pat)
    for t in range(4):
        st = step(st, t & 1)
        frames.append(frozenset(st))
    assert frames[4] == pat
    return frames[:4]


OSC_A = get_undisturbed_oscillator_frames(PAT_A)
OSC_B = get_undisturbed_oscillator_frames(PAT_B)


def find_collisions(frames: List[FrozenSet[Coord]]) -> List[Tuple[int, Coord, List[Coord], List[Coord]]]:
    """Find every 2x2 block at step t -> t+1 with >= 2 particles that is NOT
    purely part of an undisturbed A or B 4-step oscillator."""
    events = []
    for t in range(TOTAL_FRAMES):
        p = t & 1
        st = frames[t]
        nxt = frames[t + 1]
        a_t = OSC_A[t & 3]
        b_t = OSC_B[t & 3]
        # Group into 2x2 blocks
        blocks: Dict[Coord, List[Coord]] = {}
        for x, y in st:
            bx = x - ((x - p) & 1)
            by = y - ((y - p) & 1)
            blocks.setdefault((bx, by), []).append((x, y))
        for (bx, by), pts in sorted(blocks.items()):
            if len(pts) >= 2:
                pset = frozenset(pts)
                # Ignore standard internal 2-particle resting blocks of A or B
                if (pset <= a_t and a_t <= st) or (pset <= b_t and b_t <= st):
                    continue
                out_pts = sorted(
                    q for q in nxt if bx <= q[0] <= bx + 1 and by <= q[1] <= by + 1
                )
                events.append((t, (bx, by), sorted(pts), out_pts))
    return events


def earliest_divergence(
    frames1: List[FrozenSet[Coord]], frames2: List[FrozenSet[Coord]]
) -> Tuple[int, List[Coord], List[Coord]]:
    """Return earliest frame where symmetric difference changes relative to frame 0,
    or where a new interaction creates divergence."""
    for t in range(len(frames1)):
        diff1 = sorted(frames1[t] - frames2[t])
        diff2 = sorted(frames2[t] - frames1[t])
        if diff1 or diff2:
            return t, diff1, diff2
    return -1, [], []


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    cases_path = os.path.normpath(os.path.join(here, "..", "..", "fifteenth", "cases.csv"))
    rows = list(csv.DictReader(open(cases_path, encoding="utf-8")))
    results = {
        (r["signal"], r["variant"]): simulate_case(r["signal"], r["variant"], r["start"], r["edit"])
        for r in rows
    }

    print("=== 1. Non-oscillator Collision Timelines for Key Cases ===")
    key_cases = [
        ("0", "main"),
        ("1", "main"),
        ("missing", "main"),
        ("both", "invalid"),
        ("missing", "no_P"),
        ("missing", "no_Q"),
        ("missing", "no_turn"),
        ("missing", "shift_turn"),
        ("missing", "cut_return"),
        ("missing", "cut_away"),
    ]
    for key in key_cases:
        res = results[key]
        cols = find_collisions(res["frames"])
        print(f"\n--- {key[0]}/{key[1]} (total non-oscillator collision blocks: {len(cols)}) ---")
        # Group consecutive collision steps into episodes (gap > 4 steps starts new episode)
        episodes: List[List[Tuple[int, Coord, List[Coord], List[Coord]]]] = []
        for ev in cols:
            if not episodes or ev[0] - episodes[-1][-1][0] > 5:
                episodes.append([ev])
            else:
                episodes[-1].append(ev)
        for idx, ep in enumerate(episodes, 1):
            t_start, t_end = ep[0][0], ep[-1][0]
            xs = [pt[0] for e in ep for pt in e[2]]
            ys = [pt[1] for e in ep for pt in e[2]]
            print(
                f"  Episode {idx}: t={t_start}..{t_end} ({len(ep)} block-hits) "
                f"bbox=[{min(xs)},{max(xs)}]x[{min(ys)},{max(ys)}] "
                f"first={ep[0][2]} -> {ep[0][3]}"
            )

    print("\n=== 2. Exact Particle Fate at Frame 64 & 128 & 264 for Main + Both ===")
    for key in [("0", "main"), ("1", "main"), ("missing", "main"), ("both", "invalid")]:
        res = results[key]
        print(f"\n  {key[0]}/{key[1]}:")
        for f in (0, 64, 128, 144, 208, 264):
            ext = sorted(p for p in res["frames"][f] if cheb(p) > 12)
            cen = classify_center({p for p in res["frames"][f] if cheb(p) <= 12})
            print(f"    f={f:3d}: center={cen} | ext({len(ext)})={ext}")

    print("\n=== 3. Check `both/invalid` vs `1/main` — Why does `both` collapse to `10`? ===")
    f_both = results[("both", "invalid")]["frames"]
    f_1 = results[("1", "main")]["frames"]
    f_0 = results[("0", "main")]["frames"]
    print("  Comparing both/invalid vs 1/main during t=0..64:")
    for t in range(0, 65):
        # Look at symmetric difference minus the initial extra particle's free trajectory if it moved NW
        # Better: just print symmetric difference whenever its size changes or at key times
        sdiff = sorted(f_both[t] ^ f_1[t])
        if t in (0, 15, 20, 22, 24, 25, 26, 27, 28, 29, 30, 31, 32, 35, 40, 64):
            print(f"    t={t:2d}: |both^1|={len(sdiff)} only_both={sorted(f_both[t]-f_1[t])} only_1={sorted(f_1[t]-f_both[t])}")

    print("\n=== 4. Check `both/invalid` vs `1/main` for ALL frames 64..264 inside d<=60 ===")
    inside_diffs = []
    for t in range(64, 265):
        b_in = {p for p in f_both[t] if cheb(p) <= 60}
        o_in = {p for p in f_1[t] if cheb(p) <= 60}
        if b_in != o_in:
            inside_diffs.append((t, sorted(b_in ^ o_in)))
    print(f"  Frames in 64..264 where both/invalid differs from 1/main within d<=60: {len(inside_diffs)}")
    for item in inside_diffs[:10]:
        print("   ", item)

    print("\n=== 5. Check `shift_turn` and `no_P` and `1/main` near the turn particle (179,97) ===")
    for key in [("missing", "main"), ("missing", "shift_turn"), ("missing", "no_P"), ("1", "main")]:
        cols = find_collisions(results[key]["frames"])
        turn_cols = [c for c in cols if 128 <= c[0] <= 160]
        print(f"  {key[0]}/{key[1]} collisions in t=128..160: {turn_cols}")

    print("\n=== 6. Verify Reception Debris Isolation in replace_* Cases ===")
    # Compare 0/replace_10 vs 1/main, 0/replace_11 vs missing/main, 1/replace_01 vs 0/main, etc. within d<=60 for t=64..264
    pairs = [
        (("0", "replace_10"), ("1", "main")),
        (("0", "replace_11"), ("missing", "main")),
        (("1", "replace_01"), ("0", "main")),
        (("1", "replace_11"), ("missing", "main")),
        (("missing", "replace_01"), ("0", "main")),
        (("missing", "replace_10"), ("1", "main")),
    ]
    for k1, k2 in pairs:
        fr1, fr2 = results[k1]["frames"], results[k2]["frames"]
        diffs = []
        for t in range(64, 265):
            s1 = {p for p in fr1[t] if cheb(p) <= 60}
            s2 = {p for p in fr2[t] if cheb(p) <= 60}
            if s1 != s2:
                diffs.append((t, sorted(s1 ^ s2)))
        print(f"  {k1[0]}/{k1[1]} vs {k2[0]}/{k2[1]} (t=64..264, d<=60): {len(diffs)} differing frames")


if __name__ == "__main__":
    main()
