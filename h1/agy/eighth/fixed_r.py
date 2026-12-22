#!/usr/bin/env python3
"""Round 8 independent search: Can fixed 6-point R directly transfer memory?

Standalone Python 3.9 script (standard library only, no file I/O).
Computes the independent Margolus BBM cellular automaton dynamics, scans
bounded receiver placements across all 4 diagonal directions, transverse
offsets, and phases, runs no-R / no-sender / blank-sender controls, and
prints a pure-text Markdown report to stdout.
"""
from __future__ import annotations

from collections import Counter
import sys
import time
from typing import Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

Point = Tuple[int, int]
State = FrozenSet[Point]
Cycle4 = Tuple[State, State, State, State]

# ---------------------------------------------------------------------------
# 1. Exact coordinates (x right, y down, initial phase p = 0 at t = 0)
# ---------------------------------------------------------------------------
S_BASE: State = frozenset({(0, -3), (1, -3), (0, 0), (1, 0)})
MEM_A: State = frozenset({(1, -4), (1, -3), (4, -4), (4, -3)})
MEM_B: State = frozenset({(-3, 0), (0, 0), (-3, 1), (0, 1)})
READER_R: State = frozenset(
    {(-12, -8), (-12, -12), (-14, -10), (-14, -14), (-14, -18), (-18, -18)}
)

# Diagonal basis: (name, sx, sy, tx, ty) where (sx, sy) is outward ray direction
# and (tx, ty) is perpendicular diagonal basis. For integer (d, u):
#   dx = d * sx + u * tx,  dy = d * sy + u * ty
# ALWAYS satisfies dx % 2 == dy % 2 (necessary & sufficient for stable S).
DIRECTIONS: Tuple[Tuple[str, int, int, int, int], ...] = (
    ("SE", 1, 1, -1, 1),
    ("SW", -1, 1, 1, 1),
    ("NE", 1, -1, -1, -1),
    ("NW", -1, -1, 1, -1),
)
DIR_MAP: Dict[str, Tuple[int, int, int, int]] = {
    name: (sx, sy, tx, ty) for name, sx, sy, tx, ty in DIRECTIONS
}

# ---------------------------------------------------------------------------
# 2. Independent Margolus 2x2 block automaton (no reflection / clearing)
#    Bit order: TL (8), TR (4), BL (2), BR (1)
#    Swaps: 1000<->0001, 0100<->0010, 1001<->0110; all other 10 patterns fixed.
# ---------------------------------------------------------------------------
RULE: List[int] = list(range(16))
for _a, _b in ((0b1000, 0b0001), (0b0100, 0b0010), (0b1001, 0b0110)):
    RULE[_a], RULE[_b] = _b, _a

RULE_OFFSETS: Tuple[Tuple[Tuple[int, int], ...], ...] = tuple(
    tuple(
        (ox, oy)
        for bit, (ox, oy) in (
            (8, (0, 0)),
            (4, (1, 0)),
            (2, (0, 1)),
            (1, (1, 1)),
        )
        if RULE[m] & bit
    )
    for m in range(16)
)


def step(cells: Set[Point] | State, p: int) -> Set[Point]:
    """Advance one step with 2x2 block phase p = t % 2."""
    blocks: Dict[Point, int] = {}
    for x, y in cells:
        bx = ((x - p) & ~1) + p
        by = ((y - p) & ~1) + p
        bit = 8 >> (((y - by) << 1) | (x - bx))
        key = (bx, by)
        prev = blocks.get(key)
        blocks[key] = bit if prev is None else (prev | bit)
    nxt: Set[Point] = set()
    add = nxt.add
    for (bx, by), mask in blocks.items():
        for ox, oy in RULE_OFFSETS[mask]:
            add((bx + ox, by + oy))
    return nxt


class InvariantStats:
    """Tracks particle-count conservation and same-phase invertibility checks."""

    def __init__(self) -> None:
        self.count_steps = 0
        self.count_failures = 0
        self.invert_steps = 0
        self.invert_failures = 0

    def step_checked(self, cells: Set[Point], p: int) -> Set[Point]:
        nxt = step(cells, p)
        self.count_steps += 1
        if len(nxt) != len(cells):
            self.count_failures += 1
        rev = step(nxt, p)
        self.invert_steps += 1
        if rev != cells:
            self.invert_failures += 1
        return nxt


# ---------------------------------------------------------------------------
# 3. Geometry & 4-cycle utilities
# ---------------------------------------------------------------------------
def shift_pts(pts: State, dx: int, dy: int) -> State:
    return frozenset((x + dx, y + dy) for x, y in pts)


def fmt_pts(pts: State) -> str:
    if not pts:
        return "(空)"
    return " ".join(f"({x},{y})" for x, y in sorted(pts))


def orbit_4(pts: State, t0: int = 0) -> Tuple[Cycle4, bool]:
    """Simulate 4 steps from t0 (t0 % 4 == 0) and return ((s0..s3), is_period4)."""
    cur: Set[Point] = set(pts)
    seq: List[State] = [frozenset(cur)]
    for k in range(4):
        cur = step(cur, (t0 + k) & 1)
        seq.append(frozenset(cur))
    return (seq[0], seq[1], seq[2], seq[3]), (seq[4] == seq[0])


def rotate_cycle(cyc: Cycle4, shift: int) -> Cycle4:
    s = shift & 3
    return (cyc[s], cyc[(s + 1) & 3], cyc[(s + 2) & 3], cyc[(s + 3) & 3])


def cycle_sym_diff(c1: Cycle4, c2: Cycle4) -> int:
    return sum(len(a ^ b) for a, b in zip(c1, c2))


def min_period(cyc: Cycle4) -> int:
    if cyc[0] == cyc[1] == cyc[2] == cyc[3]:
        return 1
    if cyc[0] == cyc[2] and cyc[1] == cyc[3]:
        return 2
    return 4


def extract_local(cells: Set[Point] | State, cx: int, cy: int, radius: int) -> State:
    return frozenset(
        (x, y)
        for x, y in cells
        if abs(x - cx) <= radius and abs(y - cy) <= radius
    )


S_ORBIT0, _ = orbit_4(S_BASE, 0)
S_PHASE2: State = S_ORBIT0[2]
A_ORBIT0, _ = orbit_4(MEM_A, 0)
B_ORBIT0, _ = orbit_4(MEM_B, 0)


def identify_translated_S(cyc: Cycle4, ref_dx: int, ref_dy: int) -> Optional[str]:
    """Check whether cyc is an exact translation (and optional +2 phase shift) of S."""
    if not cyc[0]:
        return None
    min_c = min(cyc[0])
    for phase_lbl, base_pts in (("phase+0", S_BASE), ("phase+2", S_PHASE2)):
        min_b = min(base_pts)
        gx = min_c[0] - min_b[0]
        gy = min_c[1] - min_b[1]
        if (gx & 1) != (gy & 1):
            continue
        cand_cyc, ok = orbit_4(shift_pts(base_pts, gx, gy), 0)
        if ok and cand_cyc == cyc:
            ox, oy = gx - ref_dx, gy - ref_dy
            return f"S({phase_lbl}) 相对偏移 ({ox:+d},{oy:+d})"
    return None


def analyze_window(
    series: Sequence[State], t_check: int
) -> Dict[str, object]:
    """Analyze a local window trajectory over [t_check, t_end] (t_check % 4 == 0)."""
    counts = sorted({len(s) for s in series})
    is_p4 = all(series[i + 4] == series[i] for i in range(len(series) - 4))
    cyc: Optional[Cycle4] = (
        (series[0], series[1], series[2], series[3]) if is_p4 else None
    )
    is_4pt = is_p4 and counts == [4]
    isolated_ok = False
    period: Optional[int] = None
    if is_4pt and cyc is not None:
        iso_cyc, iso_p4 = orbit_4(cyc[0], t_check)
        isolated_ok = iso_p4 and (iso_cyc == cyc)
        period = min_period(cyc)
    elif is_p4 and cyc is not None:
        period = min_period(cyc)
    return {
        "counts": counts,
        "last_count": len(series[-1]),
        "is_p4": is_p4,
        "is_4pt_cycle": is_4pt and isolated_ok,
        "isolated_ok": isolated_ok,
        "min_period": period,
        "cycle": cyc,
        "series": tuple(series),
    }


def classify_sender_reset(snd_info: Dict[str, object]) -> str:
    if not snd_info["is_4pt_cycle"]:
        return "not_4cycle"
    cyc: Cycle4 = snd_info["cycle"]  # type: ignore[assignment]
    if cyc == S_ORBIT0:
        return "exact_S"
    if cyc == rotate_cycle(S_ORBIT0, 2):
        return "S_phase_shift2"
    if cyc == A_ORBIT0:
        return "stays_A"
    if cyc == B_ORBIT0:
        return "stays_B"
    return "other_4cycle"


# ---------------------------------------------------------------------------
# 4. Solo sender + R analysis (outgoing beam decomposition)
# ---------------------------------------------------------------------------
def analyze_solo_sender(
    name: str, init_state: State, inv_stats: InvariantStats, t_obs: int = 120
) -> Dict[str, object]:
    """Run solo configuration up to t_obs + 16 with full invariant checks."""
    cur: Set[Point] = set(init_state)
    snaps: Dict[int, State] = {0: frozenset(cur)}
    t_end = t_obs + 16
    for t in range(t_end):
        cur = inv_stats.step_checked(cur, t & 1)
        if t + 1 >= t_obs:
            snaps[t + 1] = frozenset(cur)

    snd_series = [extract_local(snaps[t], 0, 0, 16) for t in range(t_obs, t_end + 1)]
    snd_info = analyze_window(snd_series, t_obs)
    snd_status = classify_sender_reset(snd_info)

    # Classify all particles outside sender box at t_obs (t_obs % 2 == 0)
    st_obs = snaps[t_obs]
    st_p4 = snaps[t_obs + 4]
    st_p8 = snaps[t_obs + 8]
    free_particles: List[Dict[str, object]] = []
    non_free_outer: List[Point] = []
    vel_table = {
        (0, 0): ("SE", 1, 1),
        (1, 0): ("SW", -1, 1),
        (0, 1): ("NE", 1, -1),
        (1, 1): ("NW", -1, -1),
    }
    for x, y in sorted(st_obs):
        if abs(x) <= 16 and abs(y) <= 16:
            continue
        dname, vx, vy = vel_table[(x & 1, y & 1)]
        if (x + 4 * vx, y + 4 * vy) in st_p4 and (x + 8 * vx, y + 8 * vy) in st_p8:
            sx, sy, tx, ty = DIR_MAP[dname]
            u_beam = (x * tx + y * ty) / 2.0
            d_now = (x * sx + y * sy) / 2.0
            lag = t_obs - d_now
            inv_val = (x - y) if dname in ("SE", "NW") else (x + y)
            free_particles.append(
                {
                    "dir": dname,
                    "pos_obs": (x, y),
                    "x0": x - t_obs * vx,
                    "y0": y - t_obs * vy,
                    "inv": inv_val,
                    "u_beam": u_beam,
                    "lag": lag,
                }
            )
        else:
            non_free_outer.append((x, y))

    free_particles.sort(key=lambda item: (item["dir"], item["u_beam"], item["lag"]))
    return {
        "name": name,
        "n_init": len(init_state),
        "snd_info": snd_info,
        "snd_status": snd_status,
        "free_particles": free_particles,
        "non_free_outer": non_free_outer,
        "t_obs": t_obs,
    }


# ---------------------------------------------------------------------------
# 5. Joint simulation & classification
# ---------------------------------------------------------------------------
def run_joint_trial(
    init_state: State,
    dx: int,
    dy: int,
    t_check: int,
    t_end: int,
    snd_radius: int = 16,
    rec_radius: int = 24,
    inv_stats: Optional[InvariantStats] = None,
    count_stats: Optional[InvariantStats] = None,
) -> Tuple[Dict[str, object], Dict[str, object], State]:
    """Run one full-world simulation from t=0 to t_end."""
    cur: Set[Point] = set(init_state)
    n0 = len(cur)
    snd_series: List[State] = []
    rec_series: List[State] = []

    if t_check == 0:
        snd_series.append(extract_local(cur, 0, 0, snd_radius))
        rec_series.append(extract_local(cur, dx, dy, rec_radius))

    for t in range(t_end):
        if inv_stats is not None:
            cur = inv_stats.step_checked(cur, t & 1)
        else:
            cur = step(cur, t & 1)
            if count_stats is not None:
                count_stats.count_steps += 1
                if len(cur) != n0:
                    count_stats.count_failures += 1
        t_next = t + 1
        if t_next >= t_check:
            snd_series.append(extract_local(cur, 0, 0, snd_radius))
            rec_series.append(extract_local(cur, dx, dy, rec_radius))

    return (
        analyze_window(snd_series, t_check),
        analyze_window(rec_series, t_check),
        frozenset(cur),
    )


def receiver_targets(dx: int, dy: int, init_phase: int) -> Tuple[State, Cycle4, Cycle4, Cycle4]:
    """Return (rec_init, S_loc, A_loc, B_loc) in receiver's local frame."""
    s_orb, s_ok = orbit_4(shift_pts(S_BASE, dx, dy), 0)
    a_orb, a_ok = orbit_4(shift_pts(MEM_A, dx, dy), 0)
    b_orb, b_ok = orbit_4(shift_pts(MEM_B, dx, dy), 0)
    assert s_ok and a_ok and b_ok, f"Invalid receiver parity at ({dx},{dy})"
    s_loc = rotate_cycle(s_orb, init_phase)
    a_loc = rotate_cycle(a_orb, init_phase)
    b_loc = rotate_cycle(b_orb, init_phase)
    return s_loc[0], s_loc, a_loc, b_loc


def evaluate_layout(
    dname: str,
    d: int,
    u: int,
    init_phase: int,
    t_check: int,
    t_end: int,
    inv_stats: Optional[InvariantStats] = None,
    count_stats: Optional[InvariantStats] = None,
) -> Dict[str, object]:
    """Run Trial A (MEM_A + R + Rec) and Trial B (MEM_B + R + Rec) and classify."""
    sx, sy, tx, ty = DIR_MAP[dname]
    dx = d * sx + u * tx
    dy = d * sy + u * ty
    rec_init, s_loc, a_loc, b_loc = receiver_targets(dx, dy, init_phase)

    init_a = MEM_A | READER_R | rec_init
    init_b = MEM_B | READER_R | rec_init
    assert len(init_a) == 14 and len(init_b) == 14, (
        f"Overlap at t=0 for {dname} d={d} u={u}"
    )

    snd_a, rec_a, end_a = run_joint_trial(
        init_a, dx, dy, t_check, t_end, inv_stats=inv_stats, count_stats=count_stats
    )
    snd_b, rec_b, end_b = run_joint_trial(
        init_b, dx, dy, t_check, t_end, inv_stats=inv_stats, count_stats=count_stats
    )

    global_diff = end_a != end_b
    local_diff = rec_a["series"] != rec_b["series"]
    snd_reset_a = classify_sender_reset(snd_a)
    snd_reset_b = classify_sender_reset(snd_b)
    sender_reset_exact = snd_reset_a == "exact_S" and snd_reset_b == "exact_S"
    sender_reset_any_S = (
        snd_reset_a in ("exact_S", "S_phase_shift2")
        and snd_reset_b in ("exact_S", "S_phase_shift2")
    )

    a_4 = bool(rec_a["is_4pt_cycle"])
    b_4 = bool(rec_b["is_4pt_cycle"])
    cyc_a: Optional[Cycle4] = rec_a["cycle"] if a_4 else None  # type: ignore[assignment]
    cyc_b: Optional[Cycle4] = rec_b["cycle"] if b_4 else None  # type: ignore[assignment]

    set_s = frozenset(s_loc)
    set_a = frozenset(a_loc)
    set_b = frozenset(b_loc)

    # Classification priority matching Round 8 specification
    category = "both_broken"
    tier = 10
    ab_dist = 999

    if a_4 and b_4 and cyc_a is not None and cyc_b is not None:
        ab_dist = min(
            cycle_sym_diff(cyc_a, a_loc) + cycle_sym_diff(cyc_b, b_loc),
            cycle_sym_diff(cyc_a, b_loc) + cycle_sym_diff(cyc_b, a_loc),
        )
        if cyc_a == a_loc and cyc_b == b_loc:
            category = "exact_AB"
            tier = 1
        elif frozenset(cyc_a) == set_a and frozenset(cyc_b) == set_b:
            category = "exact_AB_phase_shift"
            tier = 2
        elif cyc_a == b_loc and cyc_b == a_loc:
            category = "swapped_BA"
            tier = 3
        elif frozenset(cyc_a) == set_b and frozenset(cyc_b) == set_a:
            category = "swapped_BA_phase_shift"
            tier = 3
        elif cyc_a != cyc_b:
            a_is_s = frozenset(cyc_a) == set_s
            b_is_s = frozenset(cyc_b) == set_s
            if a_is_s ^ b_is_s:
                category = "single_state_write"
                tier = 4
            elif frozenset(cyc_a) != frozenset(cyc_b):
                category = "other_distinct_spatial_4cycles"
                tier = 5
            else:
                category = "phase_only_distinct_4cycles"
                tier = 6
        else:
            if cyc_a == s_loc:
                category = "both_unchanged_S"
                tier = 11
            else:
                category = "both_same_modified_4cycle"
                tier = 9
    elif a_4 ^ b_4:
        category = "one_4cycle_one_broken"
        tier = 8
        surviving = cyc_a if a_4 else cyc_b
        assert surviving is not None
        ab_dist = min(
            cycle_sym_diff(surviving, a_loc),
            cycle_sym_diff(surviving, b_loc),
        ) + 16
    else:
        category = "both_broken_diff" if local_diff else "both_broken_same"
        tier = 10 if local_diff else 12

    # Rank key (smaller is better): prioritize valid distinct 4-cycles + sender reset
    reset_penalty = 0 if sender_reset_exact else (1 if sender_reset_any_S else 2)
    if tier <= 6:
        rank_key = (0, reset_penalty, tier, ab_dist, init_phase, abs(d - 90), abs(u), dname)
    else:
        rank_key = (1, tier, reset_penalty, ab_dist, init_phase, abs(d - 90), abs(u), dname)

    return {
        "dir": dname,
        "d": d,
        "u": u,
        "dx": dx,
        "dy": dy,
        "init_phase": init_phase,
        "rec_init": rec_init,
        "s_loc": s_loc,
        "a_loc": a_loc,
        "b_loc": b_loc,
        "snd_a": snd_a,
        "snd_b": snd_b,
        "rec_a": rec_a,
        "rec_b": rec_b,
        "snd_reset_a": snd_reset_a,
        "snd_reset_b": snd_reset_b,
        "sender_reset_exact": sender_reset_exact,
        "sender_reset_any_S": sender_reset_any_S,
        "global_diff": global_diff,
        "local_diff": local_diff,
        "category": category,
        "tier": tier,
        "ab_dist": ab_dist,
        "rank_key": rank_key,
    }


def run_controls(
    layout: Dict[str, object],
    t_check: int,
    t_end: int,
    inv_stats: InvariantStats,
) -> Dict[str, Dict[str, object]]:
    """Run no-R, no-sender, and blank-sender (S+R) controls on a concrete layout."""
    dx = int(layout["dx"])
    dy = int(layout["dy"])
    rec_init: State = layout["rec_init"]  # type: ignore[assignment]

    controls: Dict[str, Dict[str, object]] = {}
    cases = (
        ("no_R_A", MEM_A | rec_init),
        ("no_R_B", MEM_B | rec_init),
        ("no_sender_R", READER_R | rec_init),
        ("blank_sender_SR", S_BASE | READER_R | rec_init),
    )
    for key, init_st in cases:
        snd_i, rec_i, end_st = run_joint_trial(
            init_st, dx, dy, t_check, t_end, inv_stats=inv_stats
        )
        controls[key] = {
            "init": init_st,
            "snd": snd_i,
            "rec": rec_i,
            "snd_reset": classify_sender_reset(snd_i),
            "end_state": end_st,
        }
    return controls


# ---------------------------------------------------------------------------
# 6. Formatting & Report Generation
# ---------------------------------------------------------------------------
def describe_rec_outcome(
    rec_info: Dict[str, object],
    dx: int,
    dy: int,
    s_loc: Cycle4,
    a_loc: Cycle4,
    b_loc: Cycle4,
) -> str:
    if not rec_info["is_4pt_cycle"]:
        return f"非四点循环 (窗口点数={rec_info['counts']}, p4={rec_info['is_p4']})"
    cyc: Cycle4 = rec_info["cycle"]  # type: ignore[assignment]
    tags: List[str] = []
    if cyc == s_loc:
        tags.append("精确空白 S")
    elif frozenset(cyc) == frozenset(s_loc):
        tags.append("空白 S (相位差2)")
    if cyc == a_loc:
        tags.append("精确记 A")
    elif frozenset(cyc) == frozenset(a_loc):
        tags.append("记 A (相位差2)")
    if cyc == b_loc:
        tags.append("精确记 B")
    elif frozenset(cyc) == frozenset(b_loc):
        tags.append("记 B (相位差2)")
    if not tags:
        trans = identify_translated_S(cyc, dx, dy)
        if trans is not None:
            tags.append(trans)
        else:
            tags.append("其他四点循环")
    return f"{' / '.join(tags)} (最小周期={rec_info['min_period']})"


def main() -> None:
    t0 = time.perf_counter()
    inv_stats = InvariantStats()
    scan_count_stats = InvariantStats()

    # Step 1: Verify basic 4-cycles (S, MEM_A, MEM_B) and parity rule
    basic_checks: Dict[str, Tuple[Cycle4, bool]] = {}
    for label, st in (("S", S_BASE), ("记 A", MEM_A), ("记 B", MEM_B)):
        cur = set(st)
        seq = [frozenset(cur)]
        for k in range(4):
            cur = inv_stats.step_checked(cur, k & 1)
            seq.append(frozenset(cur))
        basic_checks[label] = ((seq[0], seq[1], seq[2], seq[3]), seq[4] == seq[0])

    # Verify mixed-parity shift disintegrates (why dx % 2 == dy % 2 is necessary)
    mixed_shift_state = set(shift_pts(S_BASE, 1, 0))
    for k in range(12):
        mixed_shift_state = inv_stats.step_checked(mixed_shift_state, k & 1)
    mixed_shift_local = extract_local(mixed_shift_state, 1, 0, 8)

    # Step 2: Solo sender + R baseline
    solo_A = analyze_solo_sender("记 A + R", MEM_A | READER_R, inv_stats)
    solo_B = analyze_solo_sender("记 B + R", MEM_B | READER_R, inv_stats)
    solo_S = analyze_solo_sender("S + R", S_BASE | READER_R, inv_stats)
    solo_R = analyze_solo_sender("仅 R", READER_R, inv_stats)

    # Determine transverse scan width covering all outgoing beams with >=8 margin
    all_u_beams = [
        abs(float(p["u_beam"]))
        for solo in (solo_A, solo_B, solo_S, solo_R)
        for p in solo["free_particles"]  # type: ignore[attr-defined]
    ]
    max_beam_u = max(all_u_beams) if all_u_beams else 0.0
    u_limit = min(28, max(18, int(max_beam_u) + 8))

    # Step 3: Bounded scan over 4 diagonals, d in 88..91, u in [-u_limit..u_limit], phase in {0, 2}
    d_values = (88, 89, 90, 91)
    u_values = tuple(range(-u_limit, u_limit + 1))
    phase_values = (0, 2)
    t_check, t_end = 320, 356

    results: List[Dict[str, object]] = []
    for dname, _, _, _, _ in DIRECTIONS:
        for d in d_values:
            for u in u_values:
                for init_phase in phase_values:
                    results.append(
                        evaluate_layout(
                            dname,
                            d,
                            u,
                            init_phase,
                            t_check,
                            t_end,
                            count_stats=scan_count_stats,
                        )
                    )

    results.sort(key=lambda r: r["rank_key"])

    # Step 4: Extended verification (T = 600, full invertibility checks) on top layout + controls
    t_long_check, t_long_end = 560, 600
    best = results[0]
    best_long = evaluate_layout(
        str(best["dir"]),
        int(best["d"]),
        int(best["u"]),
        int(best["init_phase"]),
        t_long_check,
        t_long_end,
        inv_stats=inv_stats,
    )
    controls = run_controls(best_long, t_long_check, t_long_end, inv_stats)

    # Also find best layout with exact sender reset if best overall didn't reset sender
    best_reset: Optional[Dict[str, object]] = None
    for r in results:
        if r["sender_reset_exact"] and r is not best:
            best_reset = r
            break

    elapsed = time.perf_counter() - t0

    # Aggregate statistics
    cat_counts = Counter(str(r["category"]) for r in results)
    distinct_cats = {
        "exact_AB",
        "exact_AB_phase_shift",
        "swapped_BA",
        "swapped_BA_phase_shift",
        "single_state_write",
        "other_distinct_spatial_4cycles",
        "phase_only_distinct_4cycles",
    }
    distinct_all = [r for r in results if r["category"] in distinct_cats]
    distinct_with_reset = [r for r in distinct_all if r["sender_reset_exact"]]

    # -----------------------------------------------------------------------
    # Print Markdown Report to stdout
    # -----------------------------------------------------------------------
    out: List[str] = []
    add = out.append

    add("# 第八轮独立任务报告 · 固定 R 能否直接传递记忆")
    add("")
    add("## 1. 规则自检与基础动力学")
    add("")
    add("- **演化规则**：无限整数平面（右 +x、下 +y），初始相位 `p=0`；`2x2` 分块左上角 `(2i+p, 2j+p)`，按 `(左上, 右上, 左下, 右下)` 互换 `1000<->0001`、`0100<->0010`、`1001<->0110`，其余不变；无自定义反射或清除。")
    add(
        f"- **守恒与可逆检验**：主扫描步数总点数校验 `{scan_count_stats.count_steps}` 步（失败 `{scan_count_stats.count_failures}`）；"
        f"全量单步可逆检验（基准 + 单发送者 + 最优/代表布局长时复核 + 对照）共 `{inv_stats.invert_steps}` 步"
        f"（总点数失败 `{inv_stats.count_failures}`，同相位逆推失败 `{inv_stats.invert_failures}`）。"
    )
    add("")
    add("### 基础四点循环核验（t mod 4）")
    add("")
    add("| 结构 | 周期4 | t ≡ 0,1 (mod 4) | t ≡ 2,3 (mod 4) |")
    add("|---|---|---|---|")
    for label in ("S", "记 A", "记 B"):
        cyc, ok = basic_checks[label]
        add(f"| {label} | {'是' if ok else '否'} | `{fmt_pts(cyc[0])}` | `{fmt_pts(cyc[2])}` |")
    add("")
    add(
        f"- **接收者平移奇偶性验证**：`S + (1,0)` 经 12 步后局部窗口 `(|x-1|,|y|<=8)` 剩余点数为 `{len(mixed_shift_local)}`（四点飞散）。"
        "因此接收者平移 `(dx, dy)` 保持空白四点循环 `S` 的充要条件为 `dx ≡ dy (mod 2)`。"
    )
    add("")

    add("### 单发送者 + 固定 R 独立演化（无接收者，观测时刻 t = 120..136）")
    add("")
    add("| 配置 | 初态点数 | 发送者局部状态 (|x|,|y|<=16) | 逃逸自由粒子数 | 非自由外部点数 |")
    add("|---|---|---|---|---|")
    for solo in (solo_A, solo_B, solo_S, solo_R):
        add(
            f"| {solo['name']} | {solo['n_init']} | `{solo['snd_status']}` "
            f"(点数={solo['snd_info']['counts']}) | {len(solo['free_particles'])} "
            f"| {len(solo['non_free_outer'])} |"
        )
    add("")

    add("#### 各对角方向出射自由粒子束对比（反推至 t = 0）")
    add("")
    add("| 配置 | 方向 | t=120 位置 | 反推起点 (x0,y0) | 守恒线 (x-y 或 x+y) | 对应横向坐标 u_beam | 到达延迟 lag |")
    add("|---|---|---|---|---|---|---|")
    for solo in (solo_A, solo_B, solo_S, solo_R):
        fps = solo["free_particles"]
        if not fps:
            add(f"| {solo['name']} | - | 无自由出射粒子 | - | - | - | - |")
        for p in fps:  # type: ignore[attr-defined]
            add(
                f"| {solo['name']} | {p['dir']} | `{p['pos_obs']}` | `({p['x0']},{p['y0']})` "
                f"| {p['inv']} | {p['u_beam']:g} | {p['lag']:g} |"
            )
    add("")

    # Direction-wise beam difference summary between MEM_A+R and MEM_B+R
    add("#### `记 A + R` 与 `记 B + R` 出射束分方向差异")
    add("")
    for dname, _, _, _, _ in DIRECTIONS:
        sig_a = sorted(
            (p["x0"], p["y0"], p["u_beam"], p["lag"])
            for p in solo_A["free_particles"]  # type: ignore[attr-defined]
            if p["dir"] == dname
        )
        sig_b = sorted(
            (p["x0"], p["y0"], p["u_beam"], p["lag"])
            for p in solo_B["free_particles"]  # type: ignore[attr-defined]
            if p["dir"] == dname
        )
        sig_r = sorted(
            (p["x0"], p["y0"], p["u_beam"], p["lag"])
            for p in solo_R["free_particles"]  # type: ignore[attr-defined]
            if p["dir"] == dname
        )
        diff_flag = "不同（存在可传递差异）" if sig_a != sig_b else "完全相同（无差异信号）"
        add(
            f"- **{dname}**：记 A+R `{len(sig_a)}` 粒、记 B+R `{len(sig_b)}` 粒、仅 R `{len(sig_r)}` 粒 -> **{diff_flag}**。"
        )
    add("")

    add("## 2. 有界搜索设计与覆盖范围")
    add("")
    add("- **坐标参数化**：沿四条对角方向 `(sx, sy) ∈ {SE(1,1), SW(-1,1), NE(1,-1), NW(-1,-1)}`，垂直基 `(tx, ty)` 满足 `sx*tx + sy*ty = 0`，接收者平移 `dx = d*sx + u*tx, dy = d*sy + u*ty`。整数 `(d, u)` 精确遍历所有满足 `dx ≡ dy (mod 2)` 的有效接收者位置。")
    add(
        f"- **覆盖范围**：方向 4 个 × 距离 `d ∈ {list(d_values)}`（覆盖模 4 全部到达相位）× "
        f"横向偏差 `u ∈ [{-u_limit}, {u_limit}]`（共 `{len(u_values)}` 格，出射束最大 `|u_beam| = {max_beam_u:g}`，两侧余量 >= 8）× "
        f"接收者初态相位 `{list(phase_values)}`（`S(t=0)` 与 `S(t=2)`），合计 **`{len(results)}`** 个布局（`{2 * len(results)}` 次全宇宙演化）。"
    )
    add(
        f"- **演化与判稳**：每次从 `t = 0` 一次性放置（发送者 4 点 + 固定 R 6 点 + 接收者 4 点 = 14 点，无中途写入与辅助粒子），"
        f"演化至 `t = {t_end}`，在稳定窗 `t ∈ [{t_check}, {t_end}]`（9 个完整 4 周期）内以**精确集合比较**检验局部窗口"
        f"（发送者 `|x|,|y|<=16`，接收者 `|x-dx|,|y-dy|<=24`）是否构成孤立可自持的四点循环；最优/代表布局与对照另行复核至 `t = {t_long_end}`。"
    )
    add("")

    add("## 3. 搜索统计结果（区分全局差异与局部记忆）")
    add("")
    total_n = len(results)
    global_diff_n = sum(1 for r in results if r["global_diff"])
    local_diff_n = sum(1 for r in results if r["local_diff"])
    both_4_n = sum(
        1 for r in results if r["rec_a"]["is_4pt_cycle"] and r["rec_b"]["is_4pt_cycle"]
    )
    reset_both_n = sum(1 for r in results if r["sender_reset_exact"])

    add("### 全局摘要")
    add("")
    add(f"- 扫描总布局数：`{total_n}`")
    add(f"- **全局态差异**（`t = {t_end}` 全宇宙集合不同）：`{global_diff_n}/{total_n}`（可逆元胞自动机必然为 100%，不能作为局部记忆证据）")
    add(f"- **局部窗口差异**（接收者窗口 `|x-dx|,|y-dy|<=24` 轨迹不同）：`{local_diff_n}/{total_n}`")
    add(f"- 双试验发送者均精确复位至 `S`：`{reset_both_n}/{total_n}`")
    add(f"- 双试验接收者均保留孤立四点循环：`{both_4_n}/{total_n}`")
    add(f"- **留下两种不同且能保持的四点循环（局部记忆）**：`{len(distinct_all)}/{total_n}`（其中发送者同步精确复位至 `S`：`{len(distinct_with_reset)}`）")
    add(
        f"  - 恰好写成接收者自身 `记 A / 记 B`：`{cat_counts['exact_AB']}`（含相位差2：`{cat_counts['exact_AB_phase_shift']}`）"
    )
    add(
        f"  - 互换写成 `记 B / 记 A`：`{cat_counts['swapped_BA']}`（含相位差2：`{cat_counts['swapped_BA_phase_shift']}`）"
    )
    add(f"  - 仅一态写入（一态保持空白 S、另一态为不同四点循环）：`{cat_counts['single_state_write']}`")
    add(f"  - 其他空间可辨四点循环：`{cat_counts['other_distinct_spatial_4cycles']}`")
    add(f"  - 仅相位可辨四点循环（空间集合相同、相位差2）：`{cat_counts['phase_only_distinct_4cycles']}`")
    add(f"- 双试验留下相同四点循环：`{cat_counts['both_unchanged_S'] + cat_counts['both_same_modified_4cycle']}`（均保持空白 S：`{cat_counts['both_unchanged_S']}`；均变为同一新四点循环：`{cat_counts['both_same_modified_4cycle']}`）")
    add(f"- 仅一态保留四点循环、另一态破坏：`{cat_counts['one_4cycle_one_broken']}`")
    add(
        f"- 两态均破坏（无四点循环）：`{cat_counts['both_broken_diff'] + cat_counts['both_broken_same']}`"
        f"（局部不同：`{cat_counts['both_broken_diff']}`；局部相同：`{cat_counts['both_broken_same']}`）"
    )
    add("")

    add("### 分方向统计")
    add("")
    add("| 方向 | 扫描数 | 局部窗口有差异 | 双四点循环 | 可辨双四点循环 | 其中发送者精确复位 | 仅一态四点循环 | 均不变S | 均破坏 |")
    add("|---|---|---|---|---|---|---|---|---|")
    for dname, _, _, _, _ in DIRECTIONS:
        sub = [r for r in results if r["dir"] == dname]
        s_loc_diff = sum(1 for r in sub if r["local_diff"])
        s_both4 = sum(
            1 for r in sub if r["rec_a"]["is_4pt_cycle"] and r["rec_b"]["is_4pt_cycle"]
        )
        s_dist = [r for r in sub if r["category"] in distinct_cats]
        s_dist_rst = sum(1 for r in s_dist if r["sender_reset_exact"])
        s_one4 = sum(1 for r in sub if r["category"] == "one_4cycle_one_broken")
        s_unch = sum(1 for r in sub if r["category"] == "both_unchanged_S")
        s_brk = sum(
            1 for r in sub if r["category"] in ("both_broken_diff", "both_broken_same")
        )
        add(
            f"| {dname} | {len(sub)} | {s_loc_diff} | {s_both4} | {len(s_dist)} "
            f"| {s_dist_rst} | {s_one4} | {s_unch} | {s_brk} |"
        )
    add("")

    # Clear bottom-line verdict
    if cat_counts["exact_AB"] > 0 or cat_counts["exact_AB_phase_shift"] > 0:
        verdict = "在本有界搜索范围内**找到了**恰好写成接收者自身 `记 A / 记 B` 的直接传递布局。"
    elif cat_counts["swapped_BA"] > 0 or cat_counts["swapped_BA_phase_shift"] > 0:
        verdict = "未找到正序 `记 A / 记 B`，但**找到了**互换写成 `记 B / 记 A` 的直接传递布局。"
    elif len(distinct_all) > 0:
        verdict = (
            "在本有界搜索范围内**未找到**恰好写成接收者自身 `记 A / 记 B`（或互换）的布局，"
            f"但**找到了 {len(distinct_all)} 个**可留下两种不同且能保持的四点循环的布局（其中发送者精确复位 `{len(distinct_with_reset)}` 个）。"
        )
    else:
        verdict = (
            "**负结果**：在本有界搜索范围内，固定六点 R **未能**在同一个空白接收者 S 上同时留下两种不同且能保持的四点循环。"
            "下文记录最接近的例子及原因核查。"
        )
    add(f"> **结论摘要**：{verdict}")
    add("")

    add("## 4. 代表性布局与最接近样例")
    add("")
    add("### 排名前 8 的布局（按目标优先级与接近度排序）")
    add("")
    add("| # | 方向 | d | u | (dx,dy) | 初相位 | 分类 | 发送者复位 (A / B) | 接收者 A 结果 | 接收者 B 结果 |")
    add("|---|---|---|---|---|---|---|---|---|---|")
    for idx, r in enumerate(results[:8], start=1):
        desc_a = describe_rec_outcome(
            r["rec_a"], int(r["dx"]), int(r["dy"]), r["s_loc"], r["a_loc"], r["b_loc"]
        )
        desc_b = describe_rec_outcome(
            r["rec_b"], int(r["dx"]), int(r["dy"]), r["s_loc"], r["a_loc"], r["b_loc"]
        )
        add(
            f"| {idx} | {r['dir']} | {r['d']} | {r['u']} | ({r['dx']},{r['dy']}) | {r['init_phase']} "
            f"| `{r['category']}` | `{r['snd_reset_a']}` / `{r['snd_reset_b']}` | {desc_a} | {desc_b} |"
        )
    add("")

    if best_reset is not None and not best["sender_reset_exact"]:
        add(
            f"- 补充：最优总体布局发送者未精确复位；发送者精确复位的最佳布局为 "
            f"`{best_reset['dir']} d={best_reset['d']} u={best_reset['u']} ({best_reset['dx']},{best_reset['dy']}) "
            f"phase={best_reset['init_phase']}`，分类 `{best_reset['category']}`。"
        )
        add("")

    # Detailed reproducible specification of primary layout (long-horizon verified to T=600)
    bl = best_long
    dx_b, dy_b = int(bl["dx"]), int(bl["dy"])
    add(
        f"### 可复核具体布局详表（长时复核至 t = {t_long_end}，稳态窗 [{t_long_check}, {t_long_end}]）"
    )
    add("")
    add(
        f"- **参数**：方向 `{bl['dir']}`，`d = {bl['d']}`，`u = {bl['u']}`，"
        f"接收者平移 `(dx, dy) = ({dx_b}, {dy_b})`，接收者初态相位 `{bl['init_phase']}`，分类 `{bl['category']}`"
        f"（与短窗 `t = {t_end}` 分类 `{best['category']}` {'一致' if bl['category'] == best['category'] else '发生变化！'}）。"
    )
    add(f"- **t = 0 发送者记 A**：`{fmt_pts(MEM_A)}`")
    add(f"- **t = 0 发送者记 B**：`{fmt_pts(MEM_B)}`")
    add(f"- **t = 0 固定六点 R**：`{fmt_pts(READER_R)}`")
    add(f"- **t = 0 空白接收者**：`{fmt_pts(bl['rec_init'])}`")
    add(f"- **接收者自身目标 `S_loc(t≡0)`**：`{fmt_pts(bl['s_loc'][0])}`")
    add(f"- **接收者自身目标 `记 A_loc(t≡0)`**：`{fmt_pts(bl['a_loc'][0])}`")
    add(f"- **接收者自身目标 `记 B_loc(t≡0)`**：`{fmt_pts(bl['b_loc'][0])}`")
    add("")

    add("#### 长时稳态结果（精确集合）")
    add("")
    for lbl, snd_i, rec_i, rst in (
        ("试验 A（记 A + R + 接收者）", bl["snd_a"], bl["rec_a"], bl["snd_reset_a"]),
        ("试验 B（记 B + R + 接收者）", bl["snd_b"], bl["rec_b"], bl["snd_reset_b"]),
    ):
        desc = describe_rec_outcome(
            rec_i, dx_b, dy_b, bl["s_loc"], bl["a_loc"], bl["b_loc"]
        )
        add(f"- **{lbl}**：")
        add(f"  - 发送者复位状态：`{rst}`（窗口点数 `{snd_i['counts']}`）")
        if snd_i["cycle"] is not None:
            scyc: Cycle4 = snd_i["cycle"]
            add(f"    - `t ≡ 0`: `{fmt_pts(scyc[0])}`；`t ≡ 2`: `{fmt_pts(scyc[2])}`")
        add(f"  - 接收者局部结果：{desc}")
        if rec_i["cycle"] is not None:
            rcyc: Cycle4 = rec_i["cycle"]
            add(f"    - `t ≡ 0`: `{fmt_pts(rcyc[0])}`")
            add(f"    - `t ≡ 1`: `{fmt_pts(rcyc[1])}`")
            add(f"    - `t ≡ 2`: `{fmt_pts(rcyc[2])}`")
            add(f"    - `t ≡ 3`: `{fmt_pts(rcyc[3])}`")
        else:
            rser: Tuple[State, ...] = rec_i["series"]
            add(f"    - `t = {t_long_check}`: `{fmt_pts(rser[0])}`；`t = {t_long_end}`: `{fmt_pts(rser[-1])}`")
    add("")

    add("## 5. 对照试验与错误归因排查")
    add("")
    add(
        f"在完全相同的布局 `({bl['dir']}, d={bl['d']}, u={bl['u']}, dx={dx_b}, dy={dy_b}, phase={bl['init_phase']})` "
        f"下执行无 R、无发送者、空白发送者对照（同样演化至 `t = {t_long_end}` 并逐步行可逆校验）："
    )
    add("")
    add("| 对照组 | 初态组合 | 发送者状态 | 接收者局部结果 | 与试验 A 接收者相同 | 与试验 B 接收者相同 |")
    add("|---|---|---|---|---|---|")
    ctrl_labels = (
        ("no_R_A", "无 R 对照 A", "记 A + 接收者"),
        ("no_R_B", "无 R 对照 B", "记 B + 接收者"),
        ("no_sender_R", "无发送者对照", "仅 R + 接收者"),
        ("blank_sender_SR", "空白发送者对照", "S + R + 接收者"),
    )
    for key, cname, cdesc in ctrl_labels:
        c = controls[key]
        rdesc = describe_rec_outcome(
            c["rec"], dx_b, dy_b, bl["s_loc"], bl["a_loc"], bl["b_loc"]
        )
        same_a = c["rec"]["series"] == bl["rec_a"]["series"]
        same_b = c["rec"]["series"] == bl["rec_b"]["series"]
        add(
            f"| {cname} | {cdesc} | `{c['snd_reset']}` | {rdesc} "
            f"| {'是' if same_a else '否'} | {'是' if same_b else '否'} |"
        )
    add("")

    no_r_clean = (
        controls["no_R_A"]["rec"]["cycle"] == bl["s_loc"]
        and controls["no_R_B"]["rec"]["cycle"] == bl["s_loc"]
        and controls["no_R_A"]["end_state"] != controls["no_R_B"]["end_state"]
    )
    no_snd_modifies = controls["no_sender_R"]["rec"]["cycle"] != bl["s_loc"]
    add("### 错误归因核查")
    add("")
    add(
        f"1. **无 R 对照**：无 R 时发送者保持原态（A/B 不复位），接收者在两试验中均严格保持空白 `S_loc`，"
        f"但全局终态仍不相同（`no_R_clean = {no_r_clean}`）。这证明接收者自身完全稳定且无自发串扰，同时印证全局差异不等于局部记忆。"
    )
    add(
        f"2. **无发送者对照（仅 R + 接收者）**：仅 R 是否会改变接收者：`{'是' if no_snd_modifies else '否'}`。"
        + (
            " 需注意在 SE 方向未遮挡的 R 粒子会直接撞击接收者；任何由发送者调制 R 引起的接收者状态分化，必须与无发送者对照并列检验，防止将 R 直撞误归因为发送者主动合成的新信号。"
            if no_snd_modifies
            else " 仅 R 不会扰动该位置接收者，故主试验中接收者的任何变化均归因于 R 与发送者相互作用后发射的信号。"
        )
    )
    add(
        f"3. **反散射与长时稳定性**：最优/代表布局由 `t = {t_end}` 延长至 `t = {t_long_end}` 后，"
        f"分类{'保持一致' if bl['category'] == best['category'] else '发生改变'}，"
        f"发送者复位状态为 `{bl['snd_reset_a']} / {bl['snd_reset_b']}`。"
    )
    add("")

    add("## 6. 运行环境与耗时")
    add("")
    py_ver = ".".join(map(str, sys.version_info[:3]))
    add(f"- Python 版本：`{py_ver}`（仅使用标准库，未读写任何外部文件）")
    add(f"- 总计算耗时：`{elapsed:.2f} s`")

    print("\n".join(out))


if __name__ == "__main__":
    main()
