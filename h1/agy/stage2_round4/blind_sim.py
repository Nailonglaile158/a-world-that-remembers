#!/usr/bin/env python3
"""Independent blind Margolus 2x2 BBM simulator for Stage 2 Round 4 (End-to-End Integration).

Uses Python standard library only. Does not import any project scripts.
Reads ONLY h1/stage2/round4/cases.csv and writes ONLY inside h1/agy/stage2_round4/.
"""

from __future__ import annotations

import csv
import os
import time
from typing import Dict, FrozenSet, Iterable, List, Set, Tuple

Coord = Tuple[int, int]
State = Set[Coord]

# Bit order: TL(8), TR(4), BL(2), BR(1)
# Swaps: 1000<->0001 (8<->1), 0100<->0010 (4<->2), 1001<->0110 (9<->6)
RULE = (0, 8, 4, 3, 2, 5, 9, 7, 1, 6, 10, 11, 12, 13, 14, 15)

OSC_S: FrozenSet[Coord] = frozenset([(0, -3), (1, -3), (0, 0), (1, 0)])
CENTERS: Tuple[Coord, ...] = ((-672, -272), (-144, -544), (-616, 784))

ACTIVE_2048: Tuple[Coord, ...] = (
    (34, 163), (159, 419),
    (52, 62), (-158, -418),
    (-140, 131), (141, -130),
)
BYPASS_2048: Tuple[Tuple[Coord, Coord], ...] = (
    ((1344, 1489), (1089, 1744)),
    ((1872, 1217), (1617, 1472)),
    ((1400, 2545), (1145, 2800)),
)

FORK_BLOCKS: Tuple[Tuple[Coord, int], ...] = (
    ((-900, -500), 256),
    ((-500, -900), 384),
    ((-1100, 300), 512),
    ((1216, 1616), 1920),
    ((1744, 1344), 1920),
    ((1272, 2672), 1920),
)

SNAP_FRAMES: Tuple[int, ...] = tuple(
    sorted(
        {
            0, 30, 31, 32, 33, 34, 64,
            256, 257, 384, 385, 512, 513, 1920, 1921,
            2048, 2152, 2228, 2229, 2376,
            2484, 2485, 2508, 2509, 2540, 2542, 2576, 2592, 2596, 2608,
        }
    )
)
SNAP_SET = frozenset(SNAP_FRAMES)


def step(state: State, phase: int) -> State:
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


def unit_test_all_16_patterns() -> None:
    swaps = {
        0b1000: 0b0001,
        0b0001: 0b1000,
        0b0100: 0b0010,
        0b0010: 0b0100,
        0b1001: 0b0110,
        0b0110: 0b1001,
    }
    tested = 0
    for phase in (0, 1):
        for bx in (-14 + phase, 0 + phase, 12 + phase):
            for by in (-12 + phase, 0 + phase, 10 + phase):
                for mask in range(16):
                    st: State = set()
                    if mask & 8:
                        st.add((bx, by))
                    if mask & 4:
                        st.add((bx + 1, by))
                    if mask & 2:
                        st.add((bx, by + 1))
                    if mask & 1:
                        st.add((bx + 1, by + 1))
                    out = step(st, phase)
                    em = swaps.get(mask, mask)
                    exp: State = set()
                    if em & 8:
                        exp.add((bx, by))
                    if em & 4:
                        exp.add((bx + 1, by))
                    if em & 2:
                        exp.add((bx, by + 1))
                    if em & 1:
                        exp.add((bx + 1, by + 1))
                    assert out == exp, f"Mismatch p={phase} ({bx},{by}) {mask:04b}"
                    assert len(out) == len(st)
                    assert step(out, phase) == st
                    tested += 1
    print(f"Exhaustive 16-pattern unit test (p=0,1; pos/neg coords): PASS ({tested} block-cases)")


def parse_coords(s: str) -> List[Coord]:
    s = s.strip()
    if not s:
        return []
    out: List[Coord] = []
    for tok in s.split():
        xs, ys = tok.split(",")
        out.append((int(xs), int(ys)))
    return out


def fmt_coords(pts: Iterable[Coord]) -> str:
    return " ".join(f"{x},{y}" for x, y in sorted(pts))


def block4_str(st: State, ox: int, oy: int) -> str:
    return "".join(
        "1" if pt in st else "0"
        for pt in ((ox, oy), (ox + 1, oy), (ox, oy + 1), (ox + 1, oy + 1))
    )


def classify_center_box(st: State, cx: int, cy: int) -> Tuple[str, str]:
    rel = frozenset(
        (x - cx, y - cy)
        for (x, y) in st
        if cx - 7 <= x <= cx + 7 and cy - 7 <= y <= cy + 7
    )
    if not rel:
        cls = "0"
    elif rel == OSC_S:
        cls = "1"
    else:
        cls = "?"
    return cls, fmt_coords(rel)


def main() -> None:
    t0_wall = time.time()
    unit_test_all_16_patterns()

    here = os.path.dirname(os.path.abspath(__file__))
    cases_path = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round4", "cases.csv"))

    out_res = os.path.join(here, "blind_results.csv")
    out_frk = os.path.join(here, "blind_forks.csv")
    out_frm = os.path.join(here, "blind_frames.csv")

    rows = list(csv.DictReader(open(cases_path, encoding="utf-8")))
    start_sets = {r["id"]: frozenset(parse_coords(r["start"])) for r in rows}

    # Blind check 0: Pairwise initial-state diffs among c0000..c0007
    print("\n=== Blind Initial-State Diff Audit (c0000..c0007) ===")
    marker_sets = [
        frozenset((cx + ox, cy + oy) for (ox, oy) in OSC_S)
        for (cx, cy) in CENTERS
    ]
    all_markers = marker_sets[0] | marker_sets[1] | marker_sets[2]
    base0 = start_sets["c0000"]
    for i in range(8):
        cid = f"c{i:04d}"
        s = start_sets[cid]
        extra = s - base0
        missing = base0 - s
        only_in_markers = extra.issubset(all_markers) and not missing
        present = "".join("1" if ms.issubset(s) else ("0" if not (ms & s) else "?") for ms in marker_sets)
        print(f"  {cid}: n0={len(s):2d}, markers(C0C1C2)={present}, diff_vs_c0000_only_markers={only_in_markers} (+{len(extra)}, -{len(missing)})")

    total_steps = 0
    total_snaps = 0

    with open(out_res, "w", newline="", encoding="utf-8") as fres, \
         open(out_frk, "w", newline="", encoding="utf-8") as ffrk, \
         open(out_frm, "w", newline="", encoding="utf-8") as ffrm:

        wres = csv.writer(fres)
        wfrk = csv.writer(ffrk)
        wfrm = csv.writer(ffrm)

        wres.writerow([
            "id", "n0", "nend", "code", "actual",
            "ports64", "reads64", "saved64", "saved_end",
            "local64_c0", "local64_c1", "local64_c2",
            "local_end_c0", "local_end_c1", "local_end_c2",
            "active2048", "bypass2048", "lanes2048",
        ])
        wfrk.writerow(["id", "ox", "oy", "t", "pat_t", "pat_t1"])
        wfrm.writerow(["id", "t", "occupied"])

        summary_rows = []
        for row in rows:
            cid = row["id"]
            start_list = parse_coords(row["start"])
            st: State = set(start_list)
            assert len(st) == len(start_list), f"Duplicate start point in {cid}"
            n0 = len(st)
            port = parse_coords(row["port"])[0]
            ft0 = int(row["t0"])
            ft1 = int(row["t1"])
            end = int(row["end"])

            b0 = b1 = None
            ports64 = []
            reads64 = []
            saved64 = []
            loc64 = []
            saved_end = []
            loc_end = []
            active2048 = ""
            bypass2048 = ""
            lanes2048 = ""
            fork_t: Dict[Tuple[Coord, int], str] = {}
            fork_t1: Dict[Tuple[Coord, int], str] = {}
            snaps: List[Tuple[int, str]] = []

            fork_by_t: Dict[int, List[Coord]] = {}
            fork_by_t1: Dict[int, List[Coord]] = {}
            for orig, ft in FORK_BLOCKS:
                fork_by_t.setdefault(ft, []).append(orig)
                fork_by_t1.setdefault(ft + 1, []).append(orig)

            def observe(t: int, cur: State) -> None:
                nonlocal b0, b1, active2048, bypass2048, lanes2048
                if t in SNAP_SET:
                    snaps.append((t, fmt_coords(cur)))
                if t == 64:
                    for cx, cy in CENTERS:
                        p0 = "1" if (cx + 32, cy + 32) in cur else "0"
                        p1 = "1" if (cx - 35, cy - 35) in cur else "0"
                        pr = p0 + p1
                        ports64.append(pr)
                        reads64.append("0" if pr == "10" else ("1" if pr == "01" else "?"))
                        cls, raw = classify_center_box(cur, cx, cy)
                        saved64.append(cls)
                        loc64.append(raw)
                if t == 2048:
                    active2048 = "".join("1" if pt in cur else "0" for pt in ACTIVE_2048)
                    byp_list = [
                        "".join("1" if pt in cur else "0" for pt in pair)
                        for pair in BYPASS_2048
                    ]
                    bypass2048 = " ".join(byp_list)
                    l_chars = []
                    for i in range(3):
                        ap = active2048[2 * i : 2 * i + 2]
                        bp = byp_list[i]
                        if ap == "11" and bp == "00":
                            l_chars.append("1")
                        elif ap == "00" and bp == "11":
                            l_chars.append("0")
                        else:
                            l_chars.append("?")
                    lanes2048 = "".join(l_chars)
                if t in fork_by_t:
                    for orig in fork_by_t[t]:
                        fork_t[(orig, t)] = block4_str(cur, orig[0], orig[1])
                if t in fork_by_t1:
                    for orig in fork_by_t1[t]:
                        fork_t1[(orig, t - 1)] = block4_str(cur, orig[0], orig[1])
                if t == ft0:
                    b0 = "1" if port in cur else "0"
                if t == ft1:
                    b1 = "1" if port in cur else "0"
                if t == end:
                    for cx, cy in CENTERS:
                        cls, raw = classify_center_box(cur, cx, cy)
                        saved_end.append(cls)
                        loc_end.append(raw)

            observe(0, st)
            for t in range(end):
                p = t & 1
                nxt = step(st, p)
                assert len(nxt) == n0, f"Conservation failed {cid} t={t}"
                assert step(nxt, p) == st, f"Reversibility failed {cid} t={t}"
                st = nxt
                total_steps += 1
                observe(t + 1, st)

            nend = len(st)
            code = b0 + b1
            actual = "0" if code == "10" else ("1" if code == "01" else "?")

            wres.writerow([
                cid, n0, nend, code, actual,
                " ".join(ports64), "".join(reads64), "".join(saved64), "".join(saved_end),
                loc64[0], loc64[1], loc64[2],
                loc_end[0], loc_end[1], loc_end[2],
                active2048, bypass2048, lanes2048,
            ])
            for orig, ft in FORK_BLOCKS:
                wfrk.writerow([cid, orig[0], orig[1], ft, fork_t[(orig, ft)], fork_t1[(orig, ft)]])
            for ft, occ in snaps:
                wfrm.writerow([cid, ft, occ])
                total_snaps += 1

            # Compute diff vs nearest clean case c0000..c0007
            best_i, best_d = min(
                ((i, len(start_sets[cid] ^ start_sets[f"c{i:04d}"])) for i in range(8)),
                key=lambda x: x[1],
            )
            add_pts = sorted(start_sets[cid] - start_sets[f"c{best_i:04d}"])
            rem_pts = sorted(start_sets[f"c{best_i:04d}"] - start_sets[cid])
            summary_rows.append((
                cid, n0, best_i, add_pts, rem_pts,
                "".join(reads64), "".join(saved64), "".join(saved_end),
                active2048, bypass2048, lanes2048, code, actual,
                [f"{fork_t[fb]}->{fork_t1[fb]}" for fb in FORK_BLOCKS],
            ))

    elapsed = time.time() - t0_wall
    print(f"\nCompleted {len(rows)} cases ({total_steps} steps, {total_snaps} snapshots) in {elapsed:.2f}s")
    print("Conservation OK: True | Same-phase reversibility OK: True")

    print("\n=== Full Blind Results Table (All 44 Cases) ===")
    print(f"{'id':5s} {'n0':2s} {'base':4s} {'r64':3s} {'s64':3s} {'sEnd':4s} {'act2048':7s} {'byp2048':8s} {'l2048':5s} {'cd':2s} {'out':3s} | diff_vs_clean")
    for sr in summary_rows:
        cid, n0, bi, addp, remp, r64, s64, send, a2048, b2048, l2048, code, act, fks = sr
        dstr = ""
        if addp:
            dstr += f"+{addp}"
        if remp:
            dstr += f" -{remp}"
        print(f"{cid:5s} {n0:2d} c{bi:03d} {r64:3s} {s64:3s} {send:4s} {a2048:7s} {b2048:8s} {l2048:5s} {code:2s} {act:3s} | {dstr or 'CLEAN'}")

    print("\n=== Fork Block Patterns for c0000..c0007 and Non-Clean Fork Tests ===")
    for sr in summary_rows[:22]:
        cid, _, bi, addp, remp, r64, _, _, _, _, l2048, code, act, fks = sr
        print(f"  {cid} (base=c{bi:03d}, r64={r64}, l2048={l2048}, out={act}): {' | '.join(fks)}")


if __name__ == "__main__":
    main()
