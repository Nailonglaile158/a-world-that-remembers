#!/usr/bin/env python3
"""Independent blind Margolus 2x2 BBM simulator for Stage 2 Round 3.

Uses Python standard library only. Does not import any project scripts.
Reads ONLY h1/stage2/round3/cases.csv and writes ONLY inside h1/agy/stage2_round3/.
"""

from __future__ import annotations

import csv
import os
import time
from collections import Counter
from typing import Dict, Iterable, List, Set, Tuple

Coord = Tuple[int, int]
State = Set[Coord]

# Bit order: TL(8), TR(4), BL(2), BR(1)
# Swaps: 1000<->0001 (8<->1), 0100<->0010 (4<->2), 1001<->0110 (9<->6)
RULE = (0, 8, 4, 3, 2, 5, 9, 7, 1, 6, 10, 11, 12, 13, 14, 15)

SNAP_FRAMES = (
    0, 104, 180, 181, 328, 436, 437, 438,
    460, 461, 462, 492, 494, 528, 544, 548, 560,
)
SNAP_SET = frozenset(SNAP_FRAMES)

BLOCK_436 = frozenset([(0, 0), (1, 0), (0, 1), (1, 1)])
BLOCK_460 = frozenset([(-24, -24), (-23, -24), (-24, -23), (-23, -23)])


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


def main() -> None:
    t0_wall = time.time()
    unit_test_all_16_patterns()

    here = os.path.dirname(os.path.abspath(__file__))
    cases_path = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round3", "cases.csv"))

    out_res = os.path.join(here, "blind_results.csv")
    out_prb = os.path.join(here, "blind_probes.csv")
    out_frm = os.path.join(here, "blind_frames.csv")

    total_cases = 0
    total_steps = 0
    total_snaps = 0

    records: List[Dict[str, object]] = []

    with open(cases_path, encoding="utf-8") as fin, \
         open(out_res, "w", newline="", encoding="utf-8") as fres, \
         open(out_prb, "w", newline="", encoding="utf-8") as fprb, \
         open(out_frm, "w", newline="", encoding="utf-8") as ffrm:

        reader = csv.DictReader(fin)
        wres = csv.writer(fres)
        wprb = csv.writer(fprb)
        wfrm = csv.writer(ffrm)

        wres.writerow(["id", "n0", "nend", "code", "actual"])
        wprb.writerow(["id", "b436", "p437", "b460"])
        wfrm.writerow(["id", "t", "occupied"])

        for row in reader:
            cid = row["id"]
            start_list = parse_coords(row["start"])
            st: State = set(start_list)
            assert len(st) == len(start_list), f"Duplicate start coordinate in {cid}"
            n0 = len(st)
            port_list = parse_coords(row["port"])
            assert len(port_list) == 1
            port = port_list[0]
            ft0 = int(row["t0"])
            ft1 = int(row["t1"])
            end = int(row["end"])

            b0 = None
            b1 = None
            b436 = ""
            p437 = ""
            b460 = ""
            snaps: List[Tuple[int, str]] = []

            def observe(t: int, cur: State) -> None:
                nonlocal b0, b1, b436, p437, b460
                if t in SNAP_SET:
                    snaps.append((t, fmt_coords(cur)))
                if t == ft0:
                    b0 = "1" if port in cur else "0"
                if t == ft1:
                    b1 = "1" if port in cur else "0"
                if t == 436:
                    b436 = fmt_coords(cur & BLOCK_436)
                if t == 437:
                    p437 = "1" if (0, 0) in cur else "0"
                if t == 460:
                    b460 = fmt_coords(cur & BLOCK_460)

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
            assert b0 is not None and b1 is not None
            # Strictly t0, t1 column order (NOT sorted by time!)
            code = b0 + b1
            if code == "10":
                actual = "0"
            elif code == "01":
                actual = "1"
            else:
                actual = "?"

            wres.writerow([cid, n0, nend, code, actual])
            wprb.writerow([cid, b436, p437, b460])
            for ft, occ in snaps:
                wfrm.writerow([cid, ft, occ])
                total_snaps += 1

            records.append({
                "id": cid, "n0": n0, "code": code, "actual": actual,
                "b436": b436, "p437": p437, "b460": b460,
                "start_set": frozenset(start_list),
            })
            total_cases += 1

    elapsed = time.time() - t0_wall
    print(f"Completed {total_cases} cases ({total_steps} steps, {total_snaps} snapshots) in {elapsed:.2f}s")
    print("Conservation OK: True | Same-phase reversibility OK: True")
    print("Overall (code, actual) distribution:", sorted(Counter((r["code"], r["actual"]) for r in records).items()))

    # Print first 27 cases (c0000..c0026) — clearly the 3^3 combinations!
    print("\n=== First 27 cases (c0000..c0026) ===")
    base_common = set.intersection(*(set(r["start_set"]) for r in records[:27]))
    print(f"  Common points across c0000..c0026: {len(base_common)}")
    for r in records[:27]:
        extra = sorted(r["start_set"] - base_common)
        # Split extra into x>=400 (dummy/parking?) and x<400 (active inputs!)
        active = [p for p in extra if p[0] < 400]
        park = [p for p in extra if p[0] >= 400]
        print(
            f"  {r['id']} n0={r['n0']:2d} code={r['code']} actual={r['actual']} "
            f"| b436={r['b436'] or '-':15s} p437={r['p437']} b460={r['b460'] or '-':20s} "
            f"| active_in({len(active)})={active} park={len(park)}"
        )

    # Summarize remaining cases c0027..end
    print(f"\n=== Remaining cases c0027..c{total_cases-1:04d} (n={total_cases-27}) ===")
    # Group by (code, actual) in blocks
    c_rest = Counter((r["code"], r["actual"]) for r in records[27:])
    print("  c0027..end (code, actual) counts:", sorted(c_rest.items()))
    # Identify which cases are removals vs single-stray additions relative to c0000..c0026
    base_000 = records[0]["start_set"]
    base_111 = records[13]["start_set"]  # check if c0013 is 111
    print(f"  Check c0000 n0={records[0]['n0']}, c0013 n0={records[13]['n0']}, c0026 n0={records[26]['n0']}")
    # Scan ranges by comparing to c0000..c0026
    for idx in range(27, total_cases):
        r = records[idx]
        # Find nearest among 0..26 by symmetric difference
        best_j, best_d = min(
            ((j, len(r["start_set"] ^ records[j]["start_set"])) for j in range(27)),
            key=lambda x: x[1],
        )
        r["nearest"] = best_j
        r["sym_len"] = best_d
        r["added"] = sorted(r["start_set"] - records[best_j]["start_set"])
        r["removed"] = sorted(records[best_j]["start_set"] - r["start_set"])

    # Summarize by (nearest, len(added), len(removed))
    from collections import defaultdict
    grp = defaultdict(Counter)
    for r in records[27:]:
        grp[(r["nearest"], len(r["added"]), len(r["removed"]))][(r["code"], r["actual"])] += 1
    print("\n  Breakdown of c0027..end by (nearest_base_0..26, n_added, n_removed):")
    for k in sorted(grp):
        tot = sum(grp[k].values())
        print(f"    base=c{k[0]:04d} (+{k[1]}, -{k[2]}) total={tot:3d} -> {dict(sorted(grp[k].items()))}")


if __name__ == "__main__":
    main()
