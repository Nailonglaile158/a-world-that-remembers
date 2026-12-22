#!/usr/bin/env python3
"""Independent BBM (Margolus 2x2) simulator for AGY Round 7 verification.

Uses Python standard library only. Does not import any project scripts.
"""

from __future__ import annotations

import csv
import itertools
import json
import os
import time
from typing import Dict, FrozenSet, Iterable, List, Sequence, Set, Tuple

Coord = Tuple[int, int]
State = Set[Coord]

# Bit order in a 2x2 block: TL(8), TR(4), BL(2), BR(1)
# Swaps: 1000 <-> 0001 (8 <-> 1), 0100 <-> 0010 (4 <-> 2), 1001 <-> 0110 (9 <-> 6)
RULE = (
    0,  # 0000 -> 0000
    8,  # 0001 -> 1000
    4,  # 0010 -> 0100
    3,  # 0011 -> 0011
    2,  # 0100 -> 0010
    5,  # 0101 -> 0101
    9,  # 0110 -> 1001
    7,  # 0111 -> 0111
    1,  # 1000 -> 0001
    6,  # 1001 -> 0110
    10,  # 1010 -> 1010
    11,  # 1011 -> 1011
    12,  # 1100 -> 1100
    13,  # 1101 -> 1101
    14,  # 1110 -> 1110
    15,  # 1111 -> 1111
)

INIT_S: FrozenSet[Coord] = frozenset([(0, -3), (1, -3), (0, 0), (1, 0)])
PAT_X: FrozenSet[Coord] = frozenset([(-12, -20), (-14, -22)])
PAT_Y: FrozenSet[Coord] = frozenset([(-12, -8), (-14, -10)])
PAT_A: FrozenSet[Coord] = PAT_X | frozenset([(-18, -22), (-18, -26)])
PAT_B: FrozenSet[Coord] = PAT_Y | frozenset([(-14, -14), (-18, -14)])
PAT_R: FrozenSet[Coord] = frozenset(
    [(-12, -8), (-12, -12), (-14, -10), (-14, -14), (-14, -18), (-18, -18)]
)

PATTERNS: Dict[str, FrozenSet[Coord]] = {
    "X": PAT_X,
    "Y": PAT_Y,
    "A": PAT_A,
    "B": PAT_B,
    "R": PAT_R,
}

INTERVAL = 128
READ_OFFSET = 48
READ_COORD: Coord = (34, -39)
LOCAL_HALF = 7


def step(state: State, phase: int) -> State:
    """Apply one Margolus 2x2 BBM step at given phase (0 or 1)."""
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


def build_initial_state(seq: Sequence[str], interval: int = INTERVAL) -> Tuple[State, int]:
    """Place S and all inputs j shifted by (-interval*j, -interval*j) at t=0."""
    state: State = set(INIT_S)
    expected_count = len(INIT_S)
    for j, sym in enumerate(seq):
        pat = PATTERNS[sym]
        shift = interval * j
        for x, y in pat:
            pt = (x - shift, y - shift)
            if pt in state:
                raise ValueError(f"Initial overlap at {pt} for j={j}, sym={sym}, seq={seq}")
            state.add(pt)
            expected_count += 1
    assert len(state) == expected_count
    return state, expected_count


def local_window(state: State, half: int = LOCAL_HALF) -> Tuple[Coord, ...]:
    return tuple(sorted((x, y) for (x, y) in state if -half <= x <= half and -half <= y <= half))


def fmt_coords(coords: Iterable[Coord]) -> str:
    return ";".join(f"({x},{y})" for x, y in sorted(coords))


def run_sequence(
    experiment: str,
    seq: Sequence[str],
    interval: int = INTERVAL,
    verify_every_step: bool = True,
) -> Dict[str, object]:
    """Simulate a full sequence without trimming or mid-run edits."""
    state, expected_count = build_initial_state(seq, interval=interval)
    n_inputs = len(seq)
    total_steps = interval * n_inputs + 4

    # Track per-input records
    events: List[Dict[str, object]] = []
    for j, sym in enumerate(seq):
        events.append(
            {
                "experiment": experiment,
                "seq": "".join(seq),
                "j": j,
                "symbol": sym,
                "arrive_step": interval * j,
                "arrived_intact": None,
                "missing_pts": "",
                "extra_pts_near_packet": "",
                "read_step": interval * j + READ_OFFSET if sym in ("X", "Y") else "",
                "read_bit": "",
                "end_step": interval * (j + 1),
                "local_end": "",
                "local_end_plus4": "",
                "period4_match": "",
            }
        )

    arrive_map = {interval * j: j for j in range(n_inputs)}
    read_map = {interval * j + READ_OFFSET: j for j, sym in enumerate(seq) if sym in ("X", "Y")}
    end_map = {interval * (j + 1): j for j in range(n_inputs)}
    end_plus4_map = {interval * (j + 1) + 4: j for j in range(n_inputs)}

    count_ok = True
    rev_ok = True
    first_count_fail = None
    first_rev_fail = None

    def record_at(t: int, st: State) -> None:
        if t in arrive_map:
            j = arrive_map[t]
            pat = PATTERNS[seq[j]]
            missing = sorted(pat - st)
            # Check nearby packet box [-24, -6] x [-30, -4] for unexpected extra particles
            extras = sorted(
                (x, y)
                for (x, y) in st
                if -24 <= x <= -6 and -30 <= y <= -4 and (x, y) not in pat
            )
            events[j]["arrived_intact"] = len(missing) == 0
            events[j]["missing_pts"] = fmt_coords(missing)
            events[j]["extra_pts_near_packet"] = fmt_coords(extras)
        if t in read_map:
            j = read_map[t]
            events[j]["read_bit"] = 1 if READ_COORD in st else 0
        if t in end_map:
            j = end_map[t]
            events[j]["local_end"] = fmt_coords(local_window(st))
        if t in end_plus4_map:
            j = end_plus4_map[t]
            loc4 = fmt_coords(local_window(st))
            events[j]["local_end_plus4"] = loc4
            events[j]["period4_match"] = loc4 == events[j]["local_end"]

    record_at(0, state)
    for t in range(total_steps):
        p = t & 1
        nxt = step(state, p)
        if len(nxt) != expected_count:
            count_ok = False
            if first_count_fail is None:
                first_count_fail = (t, len(nxt), expected_count)
        if verify_every_step:
            back = step(nxt, p)
            if back != state:
                rev_ok = False
                if first_rev_fail is None:
                    first_rev_fail = t
        state = nxt
        record_at(t + 1, state)

    return {
        "experiment": experiment,
        "seq": "".join(seq),
        "n_inputs": n_inputs,
        "expected_count": expected_count,
        "count_ok": count_ok,
        "rev_ok": rev_ok,
        "first_count_fail": first_count_fail,
        "first_rev_fail": first_rev_fail,
        "events": events,
    }


def check_isolated_period4(coords: Iterable[Coord]) -> bool:
    st0: State = set(coords)
    st = set(st0)
    for t in range(4):
        st = step(st, t & 1)
    return st == st0


def main() -> None:
    t0 = time.time()
    out_dir = os.path.dirname(os.path.abspath(__file__))

    all_events: List[Dict[str, object]] = []
    all_reads: List[Dict[str, object]] = []
    run_summaries: List[Dict[str, object]] = []

    # 1. All 64 six-round choices in {A, B}^6, each round = (choice, X, Y, R)
    for bits in itertools.product("AB", repeat=6):
        choice_str = "".join(bits)
        seq: List[str] = []
        for ch in bits:
            seq.extend([ch, "X", "Y", "R"])
        res = run_sequence(f"six_round:{choice_str}", seq, verify_every_step=True)
        run_summaries.append(
            {
                "experiment": res["experiment"],
                "choice": choice_str,
                "seq": res["seq"],
                "expected_count": res["expected_count"],
                "count_ok": res["count_ok"],
                "rev_ok": res["rev_ok"],
            }
        )
        for ev in res["events"]:
            ev["choice"] = choice_str
            ev["round"] = ev["j"] // 4
            ev["slot_in_round"] = ev["j"] % 4
            all_events.append(ev)
            if ev["symbol"] in ("X", "Y"):
                all_reads.append(ev)

    # 2. Control and stress sequences
    controls = [
        ("ctrl:XY", ["X", "Y"]),
        ("ctrl:AYX", ["A", "Y", "X"]),
        ("ctrl:BYX", ["B", "Y", "X"]),
        ("ctrl:AAA", ["A", "A", "A"]),
        ("ctrl:BBB", ["B", "B", "B"]),
    ]
    for name, seq in controls:
        res = run_sequence(name, seq, verify_every_step=True)
        run_summaries.append(
            {
                "experiment": res["experiment"],
                "choice": "".join(seq),
                "seq": res["seq"],
                "expected_count": res["expected_count"],
                "count_ok": res["count_ok"],
                "rev_ok": res["rev_ok"],
            }
        )
        for ev in res["events"]:
            ev["choice"] = "".join(seq)
            ev["round"] = ""
            ev["slot_in_round"] = ""
            all_events.append(ev)
            if ev["symbol"] in ("X", "Y"):
                all_reads.append(ev)

    # Write CSVs
    event_fields = [
        "experiment",
        "choice",
        "seq",
        "round",
        "slot_in_round",
        "j",
        "symbol",
        "arrive_step",
        "arrived_intact",
        "missing_pts",
        "extra_pts_near_packet",
        "read_step",
        "read_bit",
        "end_step",
        "local_end",
        "local_end_plus4",
        "period4_match",
    ]
    events_path = os.path.join(out_dir, "raw_events.csv")
    with open(events_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=event_fields)
        w.writeheader()
        w.writerows(all_events)

    read_fields = [
        "experiment",
        "choice",
        "round",
        "j",
        "symbol",
        "arrive_step",
        "arrived_intact",
        "read_step",
        "read_bit",
        "end_step",
        "local_end",
        "period4_match",
    ]
    reads_path = os.path.join(out_dir, "raw_reads.csv")
    with open(reads_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=read_fields)
        w.writeheader()
        for r in all_reads:
            w.writerow({k: r[k] for k in read_fields})

    # Verify isolated period-4 for every unique local_end observed
    unique_locals = sorted({ev["local_end"] for ev in all_events})
    local_period4_isolated = {}
    for loc_str in unique_locals:
        if not loc_str:
            coords = []
        else:
            coords = []
            for tok in loc_str.split(";"):
                x_s, y_s = tok.strip("()").split(",")
                coords.append((int(x_s), int(y_s)))
        local_period4_isolated[loc_str] = check_isolated_period4(coords)

    # Print concise summary
    elapsed = time.time() - t0
    print(f"Completed {len(run_summaries)} runs in {elapsed:.2f}s")
    print(
        f"Conservation OK: {all(r['count_ok'] for r in run_summaries)} | "
        f"Same-phase reversibility OK: {all(r['rev_ok'] for r in run_summaries)}"
    )

    six_events = [e for e in all_events if e["experiment"].startswith("six_round:")]
    six_reads = [e for e in all_reads if e["experiment"].startswith("six_round:")]
    print(f"64 six-round trajectories: {len(six_events)} input events, {len(six_reads)} reads")
    print(
        f"  All inputs arrived intact: {all(e['arrived_intact'] for e in six_events)} "
        f"(failures: {sum(not e['arrived_intact'] for e in six_events)})"
    )
    print(
        f"  Any extra pts near packet box: {sum(bool(e['extra_pts_near_packet']) for e in six_events)}"
    )
    print(
        f"  All period4_match in [-7,7]^2: {all(e['period4_match'] for e in six_events)}"
    )

    # Check read outcomes by (round choice, probe symbol)
    by_choice_sym: Dict[Tuple[str, str], Set[int]] = {}
    for e in six_reads:
        ch = e["choice"][e["round"]]
        key = (ch, e["symbol"])
        by_choice_sym.setdefault(key, set()).add(e["read_bit"])
    print("  64-run reads by (round_input, probe):", sorted(by_choice_sym.items()))

    # Check unique local states by (round_input, slot_in_round)
    by_slot: Dict[Tuple[str, int, str], Set[str]] = {}
    for e in six_events:
        ch = e["choice"][e["round"]]
        key = (ch, e["slot_in_round"], e["symbol"])
        by_slot.setdefault(key, set()).add(e["local_end"])
    print("  64-run local states in [-7,7]^2 after each slot:")
    for key in sorted(by_slot):
        vals = sorted(by_slot[key])
        print(f"    {key}: {len(vals)} unique -> {vals}")

    print("\nControls:")
    for name, _ in controls:
        evs = [e for e in all_events if e["experiment"] == name]
        print(f"  {name}:")
        for e in evs:
            print(
                f"    j={e['j']} sym={e['symbol']} t={e['arrive_step']} "
                f"intact={e['arrived_intact']} missing={e['missing_pts'] or '-'} "
                f"extra={e['extra_pts_near_packet'] or '-'} "
                f"read={e['read_bit'] if e['read_bit'] != '' else '-'} "
                f"p4={e['period4_match']} local_end={e['local_end']}"
            )

    print("\nIsolated period-4 check for all unique local_end states:")
    for loc_str, ok in local_period4_isolated.items():
        print(f"  p4={ok} | {loc_str}")

    summary_path = os.path.join(out_dir, "independent_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "elapsed_sec": round(elapsed, 3),
                "runs": run_summaries,
                "local_period4_isolated": local_period4_isolated,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )


if __name__ == "__main__":
    main()
