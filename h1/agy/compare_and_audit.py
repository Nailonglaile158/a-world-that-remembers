#!/usr/bin/env python3
"""Compare independent AGY simulation results against ../seventh/results/{reads,triples}.csv
and audit every claim in ../seventh/README.md (including the generalization argument)."""

from __future__ import annotations

import csv
import os
from typing import Dict, FrozenSet, List, Optional, Set, Tuple

from sim import INIT_S, PATTERNS, READ_COORD, READ_OFFSET, build_initial_state, local_window, step

Coord = Tuple[int, int]
State = Set[Coord]

S_0 = frozenset([(0, -3), (1, -3), (0, 0), (1, 0)])
S_A = frozenset([(1, -4), (1, -3), (4, -4), (4, -3)])
S_B = frozenset([(-3, 0), (-3, 1), (0, 0), (0, 1)])
NAMED_STATES = {"S": S_0, "A": S_A, "B": S_B}


def label_core(coords: Tuple[Coord, ...]) -> str:
    fs = frozenset(coords)
    for k, v in NAMED_STATES.items():
        if fs == v:
            return k
    return "-"


def classify_velocity_at_even_step(pt: Coord) -> Coord:
    """At any even step (phase 0), an isolated particle's velocity is determined by parity."""
    x, y = pt
    # p=0: (even,even)->TL->(+1,+1), (odd,odd)->BR->(-1,-1), (odd,even)->TR->(-1,+1), (even,odd)->BL->(+1,-1)
    xe, ye = x & 1, y & 1
    if xe == 0 and ye == 0:
        return (1, 1)
    if xe == 1 and ye == 1:
        return (-1, -1)
    if xe == 1 and ye == 0:
        return (-1, 1)
    return (1, -1)


def simulate_word_full_audit(word: str, gap: int = 128) -> Dict[str, object]:
    """Run independent simulation of `word` up to (len(word)-1)*gap + 48 (and also len(word)*gap),
    and compare frame-by-frame against superposition of isolated single-input runs."""
    seq = list(word)
    n = len(seq)
    st, n_pts = build_initial_state(seq, interval=gap)

    # Precompute isolated single-input trajectories starting from S, A, B for each symbol
    # For superposition prediction: we advance local state using isolated transition from current predicted core
    iso_cache: Dict[Tuple[str, str], List[State]] = {}

    def get_iso(core_label: str, sym: str) -> List[State]:
        key = (core_label, sym)
        if key not in iso_cache:
            s = set(NAMED_STATES[core_label]) | set(PATTERNS[sym])
            frames = [set(s)]
            for t in range(gap):
                s = step(s, t & 1)
                frames.append(set(s))
            iso_cache[key] = frames
        return iso_cache[key]

    # Build predicted superposition trajectory for steps 0 .. (n-1)*gap + 48
    max_t_seventh = (n - 1) * gap + 48
    max_t_full = n * gap

    pred_core = "S"
    # Pre-build predicted active/escaped rays:
    # At step t = j*gap + tau (0 <= tau < gap, or tau <= 48 for j = n-1):
    # predicted world =
    #   (current isolated trial j at tau)
    #   U (all future incoming packets k > j shifted by -(k*gap - t))
    #   U (all past escaped rays from trials m < j propagated ballistically from m*gap + 48 to t)
    # Wait: let's track past escaped particles as (pos_at_m48, vel, t_m48)
    pred_escaped: List[Tuple[Coord, Coord, int]] = []
    pred_iso_seq: List[List[State]] = []
    cur_c = "S"
    for j, sym in enumerate(seq):
        frames = get_iso(cur_c, sym)
        pred_iso_seq.append(frames)
        loc48 = local_window(frames[48])
        next_c = label_core(loc48)
        assert next_c in NAMED_STATES, f"Unexpected isolated core {loc48} for ({cur_c},{sym})"
        cur_c = next_c

    input_ok = []
    cores_48 = []
    cores_128 = []
    nw_counts_48 = []
    probes = []
    r_decoded = []

    first_diff: Optional[int] = None
    changed_cells: List[Coord] = []

    for t in range(max_t_full + 1):
        # Superposition check up to max_t_seventh
        if t <= max_t_seventh and first_diff is None:
            j_cur = min(t // gap, n - 1)
            tau = t - j_cur * gap
            pred_st: State = set(pred_iso_seq[j_cur][tau])
            # Future incoming packets
            for k in range(j_cur + 1, n):
                shift = k * gap - t
                for x, y in PATTERNS[seq[k]]:
                    pred_st.add((x - shift, y - shift))
            # Past escaped particles (from m < j_cur, taken at frame 48 of isolated run m)
            for m in range(j_cur):
                f48 = pred_iso_seq[m][48]
                loc48 = set(local_window(f48))
                dt = t - (m * gap + 48)
                for pt in f48 - loc48:
                    vx, vy = classify_velocity_at_even_step(pt)
                    pred_st.add((pt[0] + dt * vx, pt[1] + dt * vy))
            if st != pred_st:
                first_diff = t
                changed_cells = sorted(st ^ pred_st)

        # Record arrival at j*gap
        if t % gap == 0 and t // gap < n:
            j = t // gap
            input_ok.append("+" if PATTERNS[seq[j]].issubset(st) else "-")

        # Record at j*gap + 48
        if t >= 48 and (t - 48) % gap == 0 and (t - 48) // gap < n:
            j = (t - 48) // gap
            sym = seq[j]
            loc = local_window(st)
            loc_set = set(loc)
            cores_48.append(label_core(loc))
            # Direction counts in [-44, 44]^2 excluding local
            dir_cnt = {(-1, -1): 0, (1, -1): 0, (-1, 1): 0, (1, 1): 0}
            for pt in st:
                if pt not in loc_set and -44 <= pt[0] <= 44 and -44 <= pt[1] <= 44:
                    v = classify_velocity_at_even_step(pt)
                    dir_cnt[v] += 1
            nw_counts_48.append(str(dir_cnt[(-1, -1)]))
            if sym in ("X", "Y"):
                probes.append("1" if READ_COORD in st else "0")
            if sym == "R":
                tup = (dir_cnt[(-1, -1)], dir_cnt[(1, -1)], dir_cnt[(-1, 1)], dir_cnt[(1, 1)])
                if tup == (0, 0, 0, 6):
                    r_decoded.append("A")
                elif tup == (0, 1, 3, 2):
                    r_decoded.append("B")
                elif tup == (2, 1, 1, 2):
                    r_decoded.append("S")
                else:
                    r_decoded.append("?")

        # Record at (j+1)*gap
        if t > 0 and t % gap == 0:
            cores_128.append(label_core(local_window(st)))

        if t < max_t_full:
            st = step(st, t & 1)

    return {
        "word": word,
        "gap": gap,
        "points": n_pts,
        "steps": max_t_seventh,
        "input_ok": "".join(input_ok),
        "cores": "".join(cores_48),
        "cores_128": "".join(cores_128),
        "NW": " ".join(nw_counts_48),
        "probes": "".join(probes),
        "decoded": "".join(r_decoded),
        "first_difference": "" if first_diff is None else str(first_diff),
        "changed_cells": " ".join(f"({x},{y})" for x, y in changed_cells),
    }


def compare_csv(csv_path: str, name: str) -> None:
    print(f"\n=== Comparing against {name} (gap=128 rows) ===")
    mismatches = []
    checked = 0
    with open(csv_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if int(row["gap"]) != 128:
                continue
            checked += 1
            mine = simulate_word_full_audit(row["word"], gap=128)
            cols = [
                "points", "steps", "input_ok", "cores", "NW",
                "probes", "decoded", "first_difference", "changed_cells",
            ]
            row_diffs = []
            for c in cols:
                if str(mine[c]) != str(row[c]):
                    row_diffs.append((c, row[c], mine[c]))
            if mine["cores"] != mine["cores_128"]:
                row_diffs.append(("cores_48_vs_128", mine["cores"], mine["cores_128"]))
            if row_diffs:
                mismatches.append((row["word"], row_diffs))
    print(f"Checked {checked} rows with gap=128. Mismatches: {len(mismatches)}")
    for w, diffs in mismatches:
        print(f"  MISMATCH word={w}: {diffs}")


def audit_readme_proof_claims() -> None:
    print("\n=== Auditing README.md numerical & proof claims ===")
    # 1. Check 4-phase bounding box of S, A, B
    for name, s0 in NAMED_STATES.items():
        st = set(s0)
        xs, ys = [], []
        states = []
        for t in range(4):
            states.append(frozenset(st))
            xs.extend(x for x, _ in st)
            ys.extend(y for _, y in st)
            st = step(st, t & 1)
        assert frozenset(st) == s0, f"{name} not period 4"
        period2 = (states[2] == states[0])
        print(
            f"  Core {name}: 4-phase bbox x in [{min(xs)},{max(xs)}], y in [{min(ys)},{max(ys)}] "
            f"(in [-5,5]^2: {min(xs)>=-5 and max(xs)<=5 and min(ys)>=-5 and max(ys)<=5}), "
            f"state@2==state@0: {period2}"
        )

    # 2. Check all 10 protocol transitions at t=48
    protocol = [
        ("S", "A"), ("S", "B"), ("S", "X"), ("S", "Y"),
        ("A", "X"), ("A", "Y"), ("A", "R"),
        ("B", "X"), ("B", "Y"), ("B", "R"),
    ]
    min_abs_48 = 10**9
    min_pos_128 = 10**9
    all_pair_cond_ok = True
    print("\n  Checking README Item 1 & Item 2 at t=48 and t=128:")
    for cname, sym in protocol:
        st = set(NAMED_STATES[cname]) | set(PATTERNS[sym])
        for t in range(48):
            st = step(st, t & 1)
        loc = set(local_window(st))
        ext = sorted(st - loc)
        # Check every ext particle at t=48
        rays = []
        for x, y in ext:
            vx, vy = classify_velocity_at_even_step((x, y))
            # Check outward along both axes: sign(x)==sign(vx) and sign(y)==sign(vy)
            outward = (x * vx > 0) and (y * vy > 0)
            abs_min = min(abs(x), abs(y))
            min_abs_48 = min(min_abs_48, abs_min)
            # Positive coordinate at t=128
            pos_coords_128 = []
            if vx == 1:
                pos_coords_128.append(x + 80)
            if vy == 1:
                pos_coords_128.append(y + 80)
            assert pos_coords_128, f"NW ray found in ({cname},{sym})!"
            min_pos_128 = min(min_pos_128, max(pos_coords_128))
            assert outward, f"Not outward along both axes at t=48: {(cname, sym, (x,y), (vx,vy))}"
            rays.append(((x, y), (vx, vy)))

        # Check README's exact pairwise claim at t=48:
        # "同批任意两个外逃点至少有一轴间距大于 1 且不缩小"
        pair_ok = True
        bad_pairs = []
        for i in range(len(rays)):
            for k in range(i + 1, len(rays)):
                (x1, y1), (vx1, vy1) = rays[i]
                (x2, y2), (vx2, vy2) = rays[k]
                # x-axis condition: |x1 - x2| > 1 AND does not shrink (i.e. (x1-x2)*(vx1-vx2) >= 0)
                x_ok = abs(x1 - x2) > 1 and (x1 - x2) * (vx1 - vx2) >= 0
                y_ok = abs(y1 - y2) > 1 and (y1 - y2) * (vy1 - vy2) >= 0
                if not (x_ok or y_ok):
                    pair_ok = False
                    all_pair_cond_ok = False
                    bad_pairs.append((rays[i], rays[k]))
        print(
            f"    ({cname},{sym}): n_ext={len(rays)} min(|x|,|y|)@48={min(min(abs(p[0]),abs(p[1])) for p,_ in rays):2d} "
            f"pair_cond@48={pair_ok} bad={bad_pairs}"
        )

    print(f"  Global min(|x|,|y|) at t=48: {min_abs_48} (README claims >= 22)")
    print(f"  Global min positive coord at t=128: {min_pos_128} (README claims >= 102)")
    print(f"  All pairwise non-shrinking >1 conditions at t=48: {all_pair_cond_ok}")

    # 3. Check R direction counts on S, A, B
    print("\n  Checking R outgoing direction counts (NW, NE, SW, SE) at t=48:")
    for cname in ("S", "A", "B"):
        st = set(NAMED_STATES[cname]) | set(PATTERNS["R"])
        for t in range(48):
            st = step(st, t & 1)
        loc = set(local_window(st))
        cnt = {(-1, -1): 0, (1, -1): 0, (-1, 1): 0, (1, 1): 0}
        for pt in st - loc:
            cnt[classify_velocity_at_even_step(pt)] += 1
        print(f"    ({cname}, R) -> {label_core(local_window(st))} | (NW,NE,SW,SE)={(cnt[(-1,-1)], cnt[(1,-1)], cnt[(-1,1)], cnt[(1,1)])}")

    # 4. Check single-cell probes a=(-16,-16), b=(-12,-16) and AB/BA landing points
    print("\n  Checking single-cell probes a=(-16,-16), b=(-12,-16) at t=48:")
    for pname, pt0 in [("a", (-16, -16)), ("b", (-12, -16))]:
        for cname in ("S", "A", "B"):
            st = set(NAMED_STATES[cname]) | {pt0}
            for t in range(48):
                st = step(st, t & 1)
            loc = set(local_window(st))
            ext = sorted((p, classify_velocity_at_even_step(p)) for p in st - loc)
            print(f"    ({cname}, {pname}) -> {label_core(local_window(st))} | ext@48={ext}")

    # 5. Check AB / BA cross-stimulus landing positions vs free flight
    print("\n  Checking cross-stimulus (S_A, B) and (S_B, A) vs free flight at t=48:")
    for cname, sym in [("A", "B"), ("B", "A"), ("A", "Y"), ("B", "X"), ("S", "X"), ("S", "Y")]:
        st = set(NAMED_STATES[cname]) | set(PATTERNS[sym])
        for t in range(48):
            st = step(st, t & 1)
        ext = set(st) - set(local_window(st))
        free = {(x + 48, y + 48) for x, y in PATTERNS[sym]}
        print(f"    ({cname}, {sym}): ext==free_flight? {ext == free} | diff_ext={sorted(ext - free)} diff_free={sorted(free - ext)}")

    # 6. Check minimum safe gap D (multiples of 4 >= 48) for AXYRBXYRAXYR (3 rounds)
    print("\n  Checking minimum gap D (multiples of 4 >= 48) for AXYRBXYRAXYR (3 rounds):")
    test_word = "AXYRBXYRAXYR"
    for d in (48, 52, 56, 60, 64, 68, 72, 80, 96, 128):
        try:
            res = simulate_word_full_audit(test_word, gap=d)
            ok = (res["input_ok"] == "+" * len(test_word) and res["probes"] == "100110" and res["first_difference"] == "")
            print(f"    gap={d:3d}: ok={str(ok):5s} input_ok={res['input_ok']} probes={res['probes']} first_diff={res['first_difference'] or '-'}")
        except ValueError as e:
            print(f"    gap={d:3d}: INIT OVERLAP ({e})")


if __name__ == "__main__":
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    compare_csv(os.path.join(base, "seventh", "results", "reads.csv"), "../seventh/results/reads.csv")
    compare_csv(os.path.join(base, "seventh", "results", "triples.csv"), "../seventh/results/triples.csv")
    audit_readme_proof_claims()
