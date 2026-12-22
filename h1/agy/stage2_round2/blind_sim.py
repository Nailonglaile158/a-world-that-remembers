#!/usr/bin/env python3
"""Independent blind Margolus 2x2 BBM simulator for Stage 2 Round 2.

Uses Python standard library only. Does not import any project scripts.
Reads ONLY h1/stage2/round2/cases.csv and writes ONLY inside h1/agy/stage2_round2/.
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
    print(f"Exhaustive 16-pattern unit test across phases 0,1 & pos/neg coords: PASS ({tested} cases)")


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


def local_box(st: State) -> str:
    return fmt_coords((x, y) for (x, y) in st if -10 <= x <= 10 and -10 <= y <= 10)


def main() -> None:
    t0 = time.time()
    unit_test_all_16_patterns()

    here = os.path.dirname(os.path.abspath(__file__))
    cases_path = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round2", "cases.csv"))

    out_slots = os.path.join(here, "blind_slots.csv")
    out_frames = os.path.join(here, "blind_frames.csv")

    total_cases = 0
    total_steps = 0
    total_slots = 0
    total_snapshots = 0

    # Summary statistics for blind inspection
    by_profile: Dict[Tuple[int, str, str], Counter] = defaultdict(Counter)
    single_slot_records: List[Dict[str, object]] = []
    multi_slot_records: List[Dict[str, object]] = []

    with open(cases_path, encoding="utf-8") as fin, \
         open(out_slots, "w", newline="", encoding="utf-8") as fsl, \
         open(out_frames, "w", newline="", encoding="utf-8") as ffr:

        reader = csv.DictReader(fin)
        wsl = csv.writer(fsl)
        wfr = csv.writer(ffr)

        wsl.writerow([
            "id", "n0", "n_end", "slot", "read", "hits0", "hits1",
            "local112", "local116", "local120",
        ])
        wfr.writerow(["id", "t", "occupied"])

        for row in reader:
            cid = row["id"]
            start_list = parse_coords(row["start"])
            st: State = set(start_list)
            assert len(st) == len(start_list), f"Duplicate start coordinate in {cid}"
            n0 = len(st)
            ports0 = frozenset(parse_coords(row["ports0"]))
            ports1 = frozenset(parse_coords(row["ports1"]))
            slots = int(row["slots"])
            gap = int(row["gap"])
            end = int(row["end"])

            # Determine snapshot frames to save
            snap_frames: Set[int] = {0, end}
            for j in range(slots):
                a = j * gap
                snap_frames.update([a + 64, a + 88, a + 112, a + 116, a + 120])
            if slots == 1:
                snap_frames.update(range(64, 121))
            snap_frames = {f for f in snap_frames if 0 <= f <= end}

            # Prepare slot collectors
            slot_hits0: List[List[int]] = [[] for _ in range(slots)]
            slot_hits1: List[List[int]] = [[] for _ in range(slots)]
            slot_loc: List[Dict[int, str]] = [{} for _ in range(slots)]

            # Map frame -> list of slot actions for fast O(1) lookup
            win_map: Dict[int, List[int]] = defaultdict(list)
            loc_map: Dict[int, List[Tuple[int, int]]] = defaultdict(list)
            for j in range(slots):
                a = j * gap
                for t in range(a + 64, a + 113):
                    win_map[t].append(j)
                for off in (112, 116, 120):
                    loc_map[a + off].append((j, off))

            saved_snaps: List[Tuple[int, str]] = []

            def observe(t: int, cur: State) -> None:
                if t in snap_frames:
                    saved_snaps.append((t, fmt_coords(cur)))
                if t in win_map:
                    h0 = bool(cur & ports0)
                    h1 = bool(cur & ports1)
                    if h0 or h1:
                        for j in win_map[t]:
                            if h0:
                                slot_hits0[j].append(t)
                            if h1:
                                slot_hits1[j].append(t)
                if t in loc_map:
                    lb = local_box(cur)
                    for j, off in loc_map[t]:
                        slot_loc[j][off] = lb

            observe(0, st)
            for t in range(end):
                p = t & 1
                nxt = step(st, p)
                assert len(nxt) == n0, f"Conservation failed {cid} t={t}"
                assert step(nxt, p) == st, f"Reversibility failed {cid} t={t}"
                st = nxt
                total_steps += 1
                observe(t + 1, st)

            n_end = len(st)

            # Write snapshots
            for ft, occ in saved_snaps:
                wfr.writerow([cid, ft, occ])
                total_snapshots += 1

            # Decode and write slots
            slot_reads = []
            slot_locals_final = []
            for j in range(slots):
                h0 = slot_hits0[j]
                h1 = slot_hits1[j]
                if h0 and not h1:
                    rd = "0"
                elif h1 and not h0:
                    rd = "1"
                else:
                    rd = "?"
                slot_reads.append(rd)
                l112 = slot_loc[j].get(112, "")
                l116 = slot_loc[j].get(116, "")
                l120 = slot_loc[j].get(120, "")
                slot_locals_final.append((l112, l116, l120))
                wsl.writerow([
                    cid, n0, n_end, j, rd,
                    " ".join(str(x) for x in h0),
                    " ".join(str(x) for x in h1),
                    l112, l116, l120,
                ])
                total_slots += 1

            # Record blind summary
            has_M = "0,1 0,2 1,1 1,2" in row["start"]
            has_S = "0,-3 0,0 1,-3 1,0" in row["start"]
            kind = "M" if has_M else ("S" if has_S else "empty")
            prof_key = (slots, row["ports0"], kind)
            rd_str = "".join(slot_reads)
            # Check if all local112==local116==local120 and matches initial local structure
            init_loc = local_box(set(start_list))
            all_stable = all(
                (l112 == l116 == l120) for (l112, l116, l120) in slot_locals_final
            )
            end_loc = slot_locals_final[-1][2]
            loc_tag = (
                "M" if end_loc == "0,1 0,2 1,1 1,2"
                else ("S" if end_loc == "0,-3 0,0 1,-3 1,0"
                      else ("empty" if end_loc == "" else f"OTHER({len(end_loc.split())})"))
            )
            by_profile[prof_key][(rd_str, loc_tag, all_stable)] += 1

            rec = {
                "id": cid, "slots": slots, "kind": kind, "ports0": row["ports0"],
                "start": row["start"], "reads": rd_str, "loc_tag": loc_tag,
                "all_stable": all_stable, "hits0": slot_hits0, "hits1": slot_hits1,
                "end_loc": end_loc,
            }
            if slots == 1:
                single_slot_records.append(rec)
            else:
                multi_slot_records.append(rec)

            total_cases += 1

    elapsed = time.time() - t0
    print(f"Completed {total_cases} cases, {total_slots} slots, {total_steps} steps, {total_snapshots} snapshots in {elapsed:.2f}s")
    print("Conservation OK: True | Same-phase reversibility OK: True")

    print("\n=== Blind Summary by (slots, ports0, initial_center_kind) ===")
    for pk in sorted(by_profile):
        cnt = by_profile[pk]
        tot = sum(cnt.values())
        print(f"  slots={pk[0]:2d} ports0={pk[1]:12s} init={pk[2]:5s} (n={tot:3d}):")
        for (rd, ltag, stab), n in sorted(cnt.items()):
            print(f"    reads={rd:16s} end_loc={ltag:10s} stable={str(stab):5s} : {n}")

    # Highlight any single-slot case where read contradicts init kind (e.g. inverted read!)
    print("\n=== Single-slot Inverted / Unexpected Reads or Damaged Local Structure ===")
    for r in single_slot_records:
        exp = "0" if r["kind"] == "empty" else "1"
        if r["reads"] != exp or r["loc_tag"] != r["kind"] or not r["all_stable"]:
            # Print inverted reads (read == opposite of exp) or damaged local
            if r["reads"] in ("0", "1") and r["reads"] != exp:
                print(f"  INVERTED READ! {r['id']} init={r['kind']} ports0={r['ports0']} start={r['start']} -> read={r['reads']} hits0={r['hits0']} hits1={r['hits1']} end_loc={r['loc_tag']}")
    # Summarize single-slot by (ports0, kind) for exact read distribution
    print("\n=== Single-slot Read & End-Local Distribution ===")
    for ports0_val in ("38,40 40,42", "40,40"):
        for kind in ("empty", "M", "S"):
            sub = [r for r in single_slot_records if r["ports0"] == ports0_val and r["kind"] == kind]
            if not sub:
                continue
            c = Counter((r["reads"], r["loc_tag"]) for r in sub)
            print(f"  ports0={ports0_val:11s} init={kind:5s} (n={len(sub):2d}): {sorted(c.items())}")

    # Check multi-slot cases: any failures?
    print("\n=== Multi-slot Cases with Any Error or Instability ===")
    ms_err = []
    for r in multi_slot_records:
        exp_char = "0" if r["kind"] == "empty" else "1"
        if r["reads"] != exp_char * r["slots"] or r["loc_tag"] != r["kind"] or not r["all_stable"]:
            ms_err.append(r)
    print(f"  Multi-slot total={len(multi_slot_records)}, errors/instabilities={len(ms_err)}")
    for r in ms_err[:20]:
        print(f"    {r['id']} slots={r['slots']} init={r['kind']} reads={r['reads']} end_loc={r['loc_tag']} start={r['start'][:60]}")


if __name__ == "__main__":
    main()
