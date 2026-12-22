#!/usr/bin/env python3
"""Verify exact geometric separation / clearance invariants for arbitrary-N generalization
and test boundary / counterexample sequences."""

from __future__ import annotations

from typing import Dict, List, Set, Tuple

from sim import INTERVAL, PATTERNS, READ_COORD, READ_OFFSET, RULE, build_initial_state, local_window, step

Coord = Tuple[int, int]
State = Set[Coord]

S_0 = frozenset([(0, -3), (1, -3), (0, 0), (1, 0)])
S_A = frozenset([(1, -4), (1, -3), (4, -4), (4, -3)])
S_B = frozenset([(-3, 0), (-3, 1), (0, 0), (0, 1)])
NAMED_STATES = {"S": S_0, "S_A": S_A, "S_B": S_B}

PROTOCOL_TRANSITIONS = [
    ("S", "A", "S_A"),
    ("S", "B", "S_B"),
    ("S", "X", "S"),
    ("S", "Y", "S"),
    ("S_A", "X", "S_A"),
    ("S_A", "Y", "S_A"),
    ("S_A", "R", "S"),
    ("S_B", "X", "S_B"),
    ("S_B", "Y", "S_B"),
    ("S_B", "R", "S"),
]


def unit_test_rule() -> None:
    """Verify all 16 2x2 patterns at both phases (0 and 1) and negative coords."""
    expected_swaps = {
        0b1000: 0b0001,
        0b0001: 0b1000,
        0b0100: 0b0010,
        0b0010: 0b0100,
        0b1001: 0b0110,
        0b0110: 0b1001,
    }
    for p in (0, 1):
        for bx in (-10 + p, 0 + p, 12 + p):
            for by in (-8 + p, 0 + p, 6 + p):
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
                    out = step(st, p)
                    exp_mask = expected_swaps.get(mask, mask)
                    exp_st: State = set()
                    if exp_mask & 8:
                        exp_st.add((bx, by))
                    if exp_mask & 4:
                        exp_st.add((bx + 1, by))
                    if exp_mask & 2:
                        exp_st.add((bx, by + 1))
                    if exp_mask & 1:
                        exp_st.add((bx + 1, by + 1))
                    assert out == exp_st, f"Rule mismatch p={p} block=({bx},{by}) mask={mask:04b}"
                    assert step(out, p) == st
    print("Unit test of all 16 2x2 patterns (phases 0,1; positive & negative coords): PASS")


def check_clearances() -> None:
    print("\n=== Exact clearance & ballistic proof checks for all 10 protocol transitions ===")
    # Incoming packet bounding box at t=0: x in [-18, -12], y in [-26, -8]
    # For any future input j' >= j+1, at tau in [0, 128], its points satisfy:
    # x_in <= -12 - 128 + tau = -140 + tau, y_in <= -8 - 128 + tau = -136 + tau
    all_outgoing_virtual = []

    for sname, sym, expected_next in PROTOCOL_TRANSITIONS:
        st: State = set(NAMED_STATES[sname]) | set(PATTERNS[sym])
        min_gap_to_future_in = 10**9
        min_gap_tau = None
        min_x_minus_tau = 10**9
        min_y_minus_tau = 10**9
        max_x_minus_tau = -10**9
        max_y_minus_tau = -10**9

        # Track during tau = 0..128
        for tau in range(129):
            # Future incoming packet box for j' = j+1 at time tau:
            # x <= -140 + tau, y <= -136 + tau
            fx_max = -140 + tau
            fy_max = -136 + tau
            for x, y in st:
                # Chebyshev distance from (x, y) to half-quadrant (-inf, fx_max] x (-inf, fy_max]
                dx = max(0, x - fx_max)
                dy = max(0, y - fy_max)
                gap = max(dx, dy)
                if gap < min_gap_to_future_in:
                    min_gap_to_future_in = gap
                    min_gap_tau = tau
                min_x_minus_tau = min(min_x_minus_tau, x - tau)
                min_y_minus_tau = min(min_y_minus_tau, y - tau)
                max_x_minus_tau = max(max_x_minus_tau, x - tau)
                max_y_minus_tau = max(max_y_minus_tau, y - tau)
            if tau < 128:
                st = step(st, tau & 1)

        loc = frozenset(local_window(st))
        assert loc == NAMED_STATES[expected_next], f"Expected {expected_next}, got {loc}"

        ext = sorted(st - set(loc))
        rays = []
        for pt in ext:
            p1 = next(iter(step({pt}, 0)))
            v = (p1[0] - pt[0], p1[1] - pt[1])
            assert v in ((1, 1), (1, -1), (-1, 1)), f"Unexpected velocity {v} in ({sname},{sym})"
            x0, y0 = pt[0] - 128 * v[0], pt[1] - 128 * v[1]
            rays.append((pt, v, (x0, y0)))
            all_outgoing_virtual.append((sname, sym, v, (x0, y0), pt))

        # Verify pairwise separation of outgoing rays of THIS transition for all t >= 128
        # Two rays (p_a + dt*v_a) and (p_b + dt*v_b) never share a 2x2 block (which requires
        # Chebyshev dist <= 1) if for all dt >= 0, max(|dx|, |dy|) >= 2.
        min_pair_sep = 10**9
        for i in range(len(rays)):
            for k in range(i + 1, len(rays)):
                pa, va, _ = rays[i]
                pb, vb, _ = rays[k]
                # Check analytical minimum of max(|(pa_x-pb_x) + dt*(va_x-vb_x)|, |(pa_y-pb_y) + dt*(va_y-vb_y)|) for dt >= 0
                dx0, dy0 = pa[0] - pb[0], pa[1] - pb[1]
                dvx, dvy = va[0] - vb[0], va[1] - vb[1]
                # Since dvx, dvy in {-2, 0, 2}, check if moving closer in both axes simultaneously
                # Test dt = 0 and critical points where dx0 + dt*dvx ~ 0 or dy0 + dt*dvy ~ 0
                cand_dts = {0}
                if dvx != 0:
                    dt_c = -dx0 / dvx
                    if dt_c >= 0:
                        cand_dts.update([max(0, int(dt_c) - 1), int(dt_c), int(dt_c) + 1])
                if dvy != 0:
                    dt_c = -dy0 / dvy
                    if dt_c >= 0:
                        cand_dts.update([max(0, int(dt_c) - 1), int(dt_c), int(dt_c) + 1])
                pair_min = min(
                    max(abs(dx0 + dt * dvx), abs(dy0 + dt * dvy)) for dt in cand_dts
                )
                min_pair_sep = min(min_pair_sep, pair_min)

        print(
            f"  ({sname:3s}, {sym}) -> {expected_next:3s}: "
            f"min_gap_to_future_in={min_gap_to_future_in:3d} (at tau={min_gap_tau:3d}) | "
            f"intra_ray_min_sep_t>=128={min_pair_sep if rays and len(rays)>1 else 'N/A'}"
        )

    # Now check global virtual-origin bounds for outgoing rays across all 10 protocol transitions
    by_v: Dict[Coord, List[Coord]] = {}
    for _, _, v, p0, _ in all_outgoing_virtual:
        by_v.setdefault(v, []).append(p0)
    print("\nGlobal virtual t=0 coordinate bounds across all 10 protocol transitions:")
    for v, pts in sorted(by_v.items()):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        print(f"  v={v}: x0 in [{min(xs)}, {max(xs)}], y0 in [{min(ys)}, {max(ys)}] (n={len(pts)})")


def check_counterexamples() -> None:
    print("\n=== Counterexample / Out-of-Protocol Breakage Tests ===")
    cases = [
        ("AAA", ["A", "A", "A"]),
        ("BBB", ["B", "B", "B"]),
        ("AAX", ["A", "A", "X"]),
        ("AAR", ["A", "A", "R"]),
        ("BBY", ["B", "B", "Y"]),
        ("BBR", ["B", "B", "R"]),
        ("RA", ["R", "A"]),
        ("RB", ["R", "B"]),
        ("RR", ["R", "R"]),
        ("ARR_A", ["A", "R", "R", "A"]),
        ("BRR_B", ["B", "R", "R", "B"]),
        ("AB_X_Y", ["A", "B", "X", "Y"]),
        ("BA_X_Y", ["B", "A", "X", "Y"]),
        ("ABA", ["A", "B", "A"]),
        ("BAB", ["B", "A", "B"]),
    ]
    for name, seq in cases:
        st, _ = build_initial_state(seq)
        n = len(seq)
        intact = []
        reads = []
        first_collision = None
        # Track free expected positions of all not-yet-arrived packets
        for t in range(128 * n + 1):
            for j in range(n):
                if t <= 128 * j:
                    shift = 128 * j - t
                    exp_j = {(x - shift, y - shift) for (x, y) in PATTERNS[seq[j]]}
                    if not exp_j.issubset(st) and first_collision is None:
                        first_collision = (t, j, seq[j])
            if t % 128 == 0 and t // 128 < n:
                j = t // 128
                intact.append(PATTERNS[seq[j]].issubset(st))
            if t % 128 == READ_OFFSET and t // 128 < n:
                j = t // 128
                if seq[j] in ("X", "Y"):
                    reads.append((j, seq[j], 1 if READ_COORD in st else 0))
            if t < 128 * n:
                st = step(st, t & 1)
        loc_end = local_window(st)
        print(
            f"  {name:8s} ({''.join(seq):6s}): intact={intact} first_dev={first_collision} "
            f"reads={reads} final_local_n={len(loc_end)}"
        )


if __name__ == "__main__":
    unit_test_rule()
    check_clearances()
    check_counterexamples()
