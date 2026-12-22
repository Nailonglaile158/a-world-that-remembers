#!/usr/bin/env python3
"""Deep physics and counterexample probe for AGY Round 7 independent review."""

from __future__ import annotations

import itertools
from typing import Dict, FrozenSet, List, Set, Tuple

from sim import INIT_S, PATTERNS, READ_COORD, READ_OFFSET, build_initial_state, local_window, step

Coord = Tuple[int, int]
State = Set[Coord]

S_0 = frozenset([(0, -3), (1, -3), (0, 0), (1, 0)])
S_A = frozenset([(1, -4), (1, -3), (4, -4), (4, -3)])
S_B = frozenset([(-3, 0), (-3, 1), (0, 0), (0, 1)])

NAMED_STATES = {"S": S_0, "S_A": S_A, "S_B": S_B}


def name_local(coords: Tuple[Coord, ...]) -> str:
    fs = frozenset(coords)
    for k, v in NAMED_STATES.items():
        if fs == v:
            return k
    if not fs:
        return "EMPTY"
    return f"OTHER({sorted(fs)})"


def classify_outgoing(state_128: State, local_box: Set[Coord]) -> List[Tuple[Coord, Coord]]:
    """Run 16 more steps from t=128 (without further inputs) and check ballistic velocities."""
    st = set(state_128)
    # Check free propagation of exterior particles if simulated alone vs together
    ext = set(state_128) - local_box
    # Track each exterior particle's velocity by checking 1-step movement in isolation
    # First check if exterior particles interact with each other or local_box between t=128 and t=512
    st_full = set(state_128)
    st_loc = set(local_box)
    # Determine individual velocities of each particle in ext at t=128
    velocities: List[Tuple[Coord, Coord]] = []
    for pt in sorted(ext):
        s1 = step({pt}, 0)
        assert len(s1) == 1
        p1 = next(iter(s1))
        vx, vy = p1[0] - pt[0], p1[1] - pt[1]
        # Verify constant velocity for 4 steps in isolation
        cur = {pt}
        ok = True
        for t in range(4):
            cur = step(cur, t & 1)
            q = next(iter(cur))
            if q != (pt[0] + (t + 1) * vx, pt[1] + (t + 1) * vy):
                ok = False
        velocities.append((pt, (vx, vy) if ok else (999, 999)))

    # Verify that from t=128 to t=1024, full state equals evolved local_box union ballistically moved ext!
    ballistic_ok = True
    first_ballistic_break = None
    cur_full = set(state_128)
    cur_loc = set(local_box)
    for dt in range(1, 513):
        p = (128 + dt - 1) & 1
        cur_full = step(cur_full, p)
        cur_loc = step(cur_loc, p)
        pred_ext = {(pt[0] + dt * vx, pt[1] + dt * vy) for pt, (vx, vy) in velocities}
        if cur_full != (cur_loc | pred_ext):
            ballistic_ok = False
            first_ballistic_break = 128 + dt
            break
    return velocities, ballistic_ok, first_ballistic_break


def inspect_all_single_transitions() -> None:
    print("=== Single-step transition table (all 3 local states x 5 inputs) ===")
    for sname, s_init in NAMED_STATES.items():
        for sym in ("A", "B", "X", "Y", "R"):
            st: State = set(s_init) | set(PATTERNS[sym])
            read_bit = None
            for t in range(128):
                if t == READ_OFFSET:
                    read_bit = 1 if READ_COORD in st else 0
                st = step(st, t & 1)
            loc = local_window(st)
            loc_set = set(loc)
            vels, ball_ok, brk = classify_outgoing(st, loc_set)
            vel_counts: Dict[Coord, int] = {}
            nw_pts = []
            for pt, v in vels:
                vel_counts[v] = vel_counts.get(v, 0) + 1
                if v == (-1, -1):
                    nw_pts.append((pt, pt[0] - pt[1]))
            print(
                f"  ({sname:3s}, {sym}) -> {name_local(loc):6s} | read@48={read_bit} | "
                f"ext_n={len(vels)} vels={dict(sorted(vel_counts.items()))} | "
                f"ballistic_to_640={ball_ok}(brk={brk})"
            )
            if nw_pts:
                print(f"      WARNING NW(-1,-1) particles at t=128: (coord, x-y)={nw_pts}")
            for pt, v in vels:
                if v == (999, 999):
                    print(f"      NON-BALLISTIC particle at t=128: {pt}")


def inspect_failure(seq: List[str], label: str) -> None:
    print(f"\n=== Detailed collision trace for {label} ({''.join(seq)}) ===")
    st, n = build_initial_state(seq)
    # Track exact first step where any particle of input j=2 deviates from free (+1,+1) trajectory
    p2_init = {(x - 256, y - 256) for (x, y) in PATTERNS[seq[2]]}
    first_dev = None
    for t in range(384):
        expected_p2 = {(x + t, y + t) for (x, y) in p2_init}
        missing = expected_p2 - st
        if missing and first_dev is None:
            first_dev = t
            print(f"  First deviation of j=2 packet at t={t}: missing={sorted(missing)}")
            # Show all particles near missing
            for mx, my in sorted(missing):
                near = sorted((x, y) for (x, y) in st if abs(x - mx) <= 4 and abs(y - my) <= 4)
                print(f"    Near ({mx},{my}) at t={t}: {near}")
        if t == 128:
            print(f"  t=128 local={name_local(local_window(st))}")
        if t == 256:
            print(f"  t=256 local={name_local(local_window(st))}, j=2 missing={sorted(PATTERNS[seq[2]] - st)}")
        st = step(st, t & 1)
    print(f"  t=384 local={name_local(local_window(st))}")


def check_extra_sequences() -> None:
    print("\n=== Adversarial / Extended Sequences ===")
    tests = [
        ("A_X_10", ["A"] + ["X"] * 10),
        ("A_Y_10", ["A"] + ["Y"] * 10),
        ("A_XY_5", ["A"] + ["X", "Y"] * 5),
        ("B_XY_5", ["B"] + ["X", "Y"] * 5),
        ("A_YX_5", ["A"] + ["Y", "X"] * 5),
        ("B_YX_5", ["B"] + ["Y", "X"] * 5),
        ("A_A", ["A", "A"]),
        ("B_B", ["B", "B"]),
        ("A_B", ["A", "B"]),
        ("B_A", ["B", "A"]),
        ("A_B_X_Y", ["A", "B", "X", "Y"]),
        ("B_A_X_Y", ["B", "A", "X", "Y"]),
        ("S_R_X_Y", ["R", "X", "Y"]),
        ("A_R_R", ["A", "R", "R"]),
        ("B_R_R", ["B", "R", "R"]),
        ("A_X_R_B_Y_R", ["A", "X", "R", "B", "Y", "R"]),
        ("A_R_A_R_B_R_B_R", ["A", "R", "A", "R", "B", "R", "B", "R"]),
        ("12_rounds_alt", ["A", "X", "Y", "R", "B", "X", "Y", "R"] * 6),
    ]
    for name, seq in tests:
        st, _ = build_initial_state(seq)
        n = len(seq)
        intact_list = []
        reads = []
        locals_end = []
        for t in range(128 * n + 1):
            if t % 128 == 0 and t // 128 < n:
                j = t // 128
                intact_list.append(PATTERNS[seq[j]].issubset(st))
            if t % 128 == READ_OFFSET and t // 128 < n:
                j = t // 128
                if seq[j] in ("X", "Y"):
                    reads.append((j, seq[j], 1 if READ_COORD in st else 0))
            if t > 0 and t % 128 == 0:
                locals_end.append(name_local(local_window(st)))
            if t < 128 * n:
                st = step(st, t & 1)
        all_intact = all(intact_list)
        first_fail = next((i for i, ok in enumerate(intact_list) if not ok), None)
        print(
            f"  {name:18s} (len={n:2d}): all_intact={str(all_intact):5s} first_fail={str(first_fail):4s} "
            f"| locals={locals_end[:6]}{'...' if len(locals_end) > 6 else ''} "
            f"| reads={reads[:6]}{'...' if len(reads) > 6 else ''}"
        )


def check_exact_outgoing_lanes_for_protocol() -> None:
    print("\n=== Detailed particle coordinates & velocities at t=128 for all protocol transitions ===")
    protocol_pairs = [
        ("S", "A"), ("S", "B"), ("S", "X"), ("S", "Y"),
        ("S_A", "X"), ("S_A", "Y"), ("S_A", "R"),
        ("S_B", "X"), ("S_B", "Y"), ("S_B", "R"),
    ]
    for sname, sym in protocol_pairs:
        st: State = set(NAMED_STATES[sname]) | set(PATTERNS[sym])
        # Also record min/max coordinates of ALL particles over t=0..128
        for t in range(128):
            st = step(st, t & 1)
        loc = set(local_window(st))
        vels, ball_ok, _ = classify_outgoing(st, loc)
        print(f"  ({sname:3s}, {sym}) -> {name_local(local_window(st)):3s} (ballistic={ball_ok}):")
        for pt, v in vels:
            # Back-project to t=0: pt0 = pt - 128*v
            x0, y0 = pt[0] - 128 * v[0], pt[1] - 128 * v[1]
            print(f"    at t=128: {pt}  v={v}  (virtual t=0: ({x0},{y0}))")


if __name__ == "__main__":
    inspect_all_single_transitions()
    inspect_failure(["A", "A", "A"], "AAA")
    inspect_failure(["B", "B", "B"], "BBB")
    check_extra_sequences()
    check_exact_outgoing_lanes_for_protocol()
