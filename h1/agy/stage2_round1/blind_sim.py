#!/usr/bin/env python3
"""Independent blind Margolus 2x2 BBM simulator for Stage 2 Round 1.

Uses Python standard library only. Does not import any project scripts.
Reads ONLY h1/stage2/round1/cases.csv and writes ONLY to h1/agy/stage2_round1/.
"""

from __future__ import annotations

import csv
import os
import time
from collections import Counter, defaultdict
from typing import Dict, FrozenSet, Iterable, List, Set, Tuple

Coord = Tuple[int, int]
State = Set[Coord]

# Bit order: TL(8), TR(4), BL(2), BR(1)
# Swaps: 1000<->0001 (8<->1), 0100<->0010 (4<->2), 1001<->0110 (9<->6)
RULE = (0, 8, 4, 3, 2, 5, 9, 7, 1, 6, 10, 11, 12, 13, 14, 15)
OSC_1: FrozenSet[Coord] = frozenset([(0, -3), (1, -3), (0, 0), (1, 0)])
STEPS = 64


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
        for bx in (-12 + phase, 0 + phase, 14 + phase):
            for by in (-10 + phase, 0 + phase, 8 + phase):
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
                    assert out == exp, f"Pattern mismatch p={phase} ({bx},{by}) {mask:04b}"
                    assert len(out) == len(st), "Conservation failed in unit test"
                    assert step(out, phase) == st, "Reversibility failed in unit test"
                    tested += 1
    print(f"Exhaustive 16-pattern unit test across both phases (p=0,1): PASS ({tested} block-cases)")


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


def vote(chars: List[str]) -> str:
    k = len(chars)
    c0 = chars.count("0")
    c1 = chars.count("1")
    if 2 * c0 > k:
        return "0"
    if 2 * c1 > k:
        return "1"
    return "?"


def main() -> None:
    t0 = time.time()
    unit_test_all_16_patterns()

    here = os.path.dirname(os.path.abspath(__file__))
    cases_path = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round1", "cases.csv"))

    out_results = os.path.join(here, "blind_results.csv")
    out_frames = os.path.join(here, "blind_frames.csv")

    total_cases = 0
    total_steps_checked = 0
    all_conserved = True
    all_reversible = True

    # Aggregate blind statistics by center layout (tuple of centers)
    stats_by_layout: Dict[Tuple[Coord, ...], Counter] = defaultdict(Counter)
    # Also track any case where read_vote != saved_vote or either is '?'
    anomalies_by_layout: Dict[Tuple[Coord, ...], List[Tuple[str, str, str, str, str, str]]] = defaultdict(list)
    # Track exact counts of (n_centers, spacing_signature)
    multi_center_fails: List[Tuple[str, Tuple[Coord, ...], str, str, str, str, str]] = []

    with open(cases_path, encoding="utf-8") as fin, \
         open(out_results, "w", newline="", encoding="utf-8") as fres, \
         open(out_frames, "w", newline="", encoding="utf-8") as ffrm:

        reader = csv.DictReader(fin)
        wres = csv.writer(fres)
        wfrm = csv.writer(ffrm)

        wres.writerow([
            "id", "centers", "n0", "n64",
            "occ_pairs", "read_chars", "saved_chars",
            "read_vote", "saved_vote",
        ])
        wfrm.writerow(["id", "occupied"])

        for row in reader:
            cid = row["id"]
            centers = parse_coords(row["centers"])
            start_list = parse_coords(row["start"])
            st: State = set(start_list)
            assert len(st) == len(start_list), f"Duplicate start point in {cid}"
            n0 = len(st)

            for t in range(STEPS):
                p = t & 1
                nxt = step(st, p)
                if len(nxt) != n0:
                    all_conserved = False
                    raise AssertionError(f"Conservation failed at {cid} t={t}")
                if step(nxt, p) != st:
                    all_reversible = False
                    raise AssertionError(f"Reversibility failed at {cid} t={t}")
                st = nxt
                total_steps_checked += 1

            n64 = len(st)

            occ_pairs: List[str] = []
            read_chars: List[str] = []
            saved_chars: List[str] = []

            for cx, cy in centers:
                b0 = "1" if (cx + 32, cy + 32) in st else "0"
                b1 = "1" if (cx - 35, cy - 35) in st else "0"
                pair = b0 + b1
                occ_pairs.append(pair)
                if pair == "10":
                    read_chars.append("0")
                elif pair == "01":
                    read_chars.append("1")
                else:
                    read_chars.append("?")

                # Closed square |x-cx|<=7, |y-cy|<=7 shifted to origin
                box = frozenset(
                    (x - cx, y - cy)
                    for (x, y) in st
                    if cx - 7 <= x <= cx + 7 and cy - 7 <= y <= cy + 7
                )
                if not box:
                    saved_chars.append("0")
                elif box == OSC_1:
                    saved_chars.append("1")
                else:
                    saved_chars.append("?")

            rv = vote(read_chars)
            sv = vote(saved_chars)

            wres.writerow([
                cid,
                row["centers"],
                n0,
                n64,
                " ".join(occ_pairs),
                "".join(read_chars),
                "".join(saved_chars),
                rv,
                sv,
            ])
            wfrm.writerow([cid, fmt_coords(st)])

            layout = tuple(centers)
            stats_by_layout[layout][(rv, sv)] += 1
            if rv != sv or rv == "?" or sv == "?":
                anomalies_by_layout[layout].append(
                    (cid, " ".join(occ_pairs), "".join(read_chars), "".join(saved_chars), rv, sv)
                )
                if len(centers) > 1:
                    multi_center_fails.append(
                        (cid, layout, " ".join(occ_pairs), "".join(read_chars), "".join(saved_chars), rv, sv)
                    )

            total_cases += 1

    elapsed = time.time() - t0
    print(f"Completed {total_cases} cases ({total_steps_checked} steps) in {elapsed:.2f}s")
    print(f"Conservation OK: {all_conserved} | Same-phase reversibility OK: {all_reversible}")

    print("\n=== Blind Summary by Center Layout ===")
    for layout, cnt in sorted(stats_by_layout.items(), key=lambda kv: (len(kv[0]), kv[0])):
        tot = sum(cnt.values())
        summary_str = ", ".join(f"({rv},{sv}):{n}" for (rv, sv), n in sorted(cnt.items()))
        print(f"  k={len(layout)} centers={layout} | total={tot:4d} | {summary_str}")

    print(f"\n=== Multi-center cases where read_vote!=saved_vote or '?' (count={len(multi_center_fails)}) ===")
    for item in multi_center_fails[:40]:
        print(" ", item)
    if len(multi_center_fails) > 40:
        print(f"  ... ({len(multi_center_fails) - 40} more)")


if __name__ == "__main__":
    main()
