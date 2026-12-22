#!/usr/bin/env python3
"""Independent blind-review simulator for atom/round1.

Implemented solely from DESIGN.md, REVIEW.md, inputs.json, and cases.csv
using only the Python standard library.
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

HERE = Path(__file__).resolve().parent
SNAPSHOT_STEPS = [0, 16, 64, 128, 256, 512]
T_MAX = 512
LATE_START = 385  # t = 385..512 (128 steps)
DAMAGE_T = 384

R_CODE = ("100", "010", "001")  # E=0, F=1, A=2
B_SWAP = {1: 8, 8: 1, 2: 4, 4: 2, 6: 9, 9: 6}


# ---------------------------------------------------------------------------
# Transition rules (pure synchronous updates from old state)
# ---------------------------------------------------------------------------

def step_h(state: List[int], t: int, variant: str) -> Tuple[List[int], int]:
    """Advance H one step from phase t%2.

    Returns (new_state, old_layer_changed_count).
    old_layer_changed_count compares nodes existing before update that are not
    the pre-update surface node (indices 0 .. len(state)-2).
    """
    n = len(state)
    if variant == "main":
        nxt = [1 - state[0]]
        for i in range(1, n):
            nxt.append(state[i] ^ state[i - 1])
    elif variant == "freeze":
        if n == 1:
            nxt = [1 - state[0]]
        else:
            nxt = list(state[:-1])
            nxt.append(state[-1] ^ state[-2])
    elif variant == "cut":
        nxt = [1 - state[0]]
        if n > 1:
            nxt.extend(state[1:])
    else:
        raise ValueError(f"Unknown H variant: {variant}")

    old_changed = sum(1 for i in range(n - 1) if nxt[i] != state[i])

    if t % 2 == 1:
        nxt.append(nxt[-1])

    return nxt, old_changed


def step_r(state: List[int], variant: str) -> Tuple[List[int], int, int]:
    """Advance R one step. Returns (new_state, regen_count, consume_count)."""
    n = len(state)
    nxt = [0] * n
    regen = 0
    consume = 0
    for i in range(n):
        v = state[i]
        if v == 2:  # A -> E
            nxt[i] = 0
        elif v == 0:  # E -> F (unless no_regen)
            if variant == "no_regen":
                nxt[i] = 0
            else:
                nxt[i] = 1
                regen += 1
        else:  # F
            if variant == "no_birth":
                nxt[i] = 1
            else:
                left = state[(i - 1) % n]
                right = state[(i + 1) % n]
                if left == 2 or right == 2:
                    nxt[i] = 2
                    consume += 1
                else:
                    nxt[i] = 1
    return nxt, regen, consume


def step_b(state: Set[Tuple[int, int]], t: int) -> Set[Tuple[int, int]]:
    """Advance Margolus 2x2 billiard model B one step at phase t%2."""
    phase = t % 2
    blocks: Dict[Tuple[int, int], int] = {}
    for x, y in state:
        rx = (x - phase) % 2
        ry = (y - phase) % 2
        bx = x - rx
        by = y - ry
        bit = 1 << (rx + 2 * ry)  # TL=1(0,0), TR=2(1,0), BL=4(0,1), BR=8(1,1)
        key = (bx, by)
        blocks[key] = blocks.get(key, 0) | bit

    nxt: Set[Tuple[int, int]] = set()
    for (bx, by), mask in blocks.items():
        new_mask = B_SWAP.get(mask, mask)
        if new_mask & 1:
            nxt.add((bx, by))
        if new_mask & 2:
            nxt.add((bx + 1, by))
        if new_mask & 4:
            nxt.add((bx, by + 1))
        if new_mask & 8:
            nxt.add((bx + 1, by + 1))
    return nxt


# ---------------------------------------------------------------------------
# Reset, probe, reading, metrics helpers
# ---------------------------------------------------------------------------

def apply_reset_probe_h(state: List[int], probe: int) -> List[int]:
    s = list(state)
    s[-1] = 1 if probe else 0
    return s


def apply_reset_probe_r(state: List[int], probe: int) -> List[int]:
    s = list(state)
    n = len(s)
    s[(n - 1) % n] = 1
    s[0] = 1
    s[1 % n] = 1
    if probe:
        s[0] = 2
    return s


def apply_reset_probe_b(state: Set[Tuple[int, int]], probe: int) -> Set[Tuple[int, int]]:
    s = {(x, y) for (x, y) in state if not (-2 <= x <= 2 and -2 <= y <= 2)}
    if probe:
        s.add((0, 0))
    return s


def read_h(state: List[int]) -> str:
    return str(state[-1])


def read_r(state: List[int]) -> str:
    n = len(state)
    return R_CODE[state[(n - 1) % n]] + R_CODE[state[0]] + R_CODE[state[1 % n]]


def read_b(state: Set[Tuple[int, int]]) -> str:
    chars = []
    for y in range(-2, 3):
        for x in range(-2, 3):
            chars.append("1" if (x, y) in state else "0")
    return "".join(chars)


def hamming(s1: str, s2: str) -> int:
    return sum(1 for c1, c2 in zip(s1, s2) if c1 != c2)


def interaction_c(a0: str, a1: str, b0: str, b1: str) -> int:
    c = 0
    for x0, x1, y0, y1 in zip(a0, a1, b0, b1):
        parity = (int(x0) ^ int(x1)) ^ (int(y0) ^ int(y1))
        c += parity
    return c


def bbox_area_b(state: Set[Tuple[int, int]]) -> int:
    if not state:
        return 0
    xs = [p[0] for p in state]
    ys = [p[1] for p in state]
    return (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1)


def winding_r(state: Sequence[int]) -> float:
    n = len(state)
    total = sum(((state[i] - state[i - 1] + 1) % 3) - 1 for i in range(n))
    return total / 3.0


def run_probe_from_states(
    rule: str,
    variant: str,
    state_a,
    state_b,
    delay: int,
    duration: int,
) -> Dict[str, object]:
    seqs: Dict[str, str] = {}
    for label, base in (("a", state_a), ("b", state_b)):
        for probe in (0, 1):
            frames: List[str] = []
            if rule == "H":
                cur = apply_reset_probe_h(base, probe)
                for k in range(duration):
                    cur, _ = step_h(cur, delay + k, variant)
                    frames.append(read_h(cur))
            elif rule == "R":
                cur = apply_reset_probe_r(base, probe)
                for k in range(duration):
                    cur, _, _ = step_r(cur, variant)
                    frames.append(read_r(cur))
            elif rule == "B":
                cur = apply_reset_probe_b(base, probe)
                for k in range(duration):
                    cur = step_b(cur, delay + k)
                    frames.append(read_b(cur))
            else:
                raise ValueError(rule)
            seqs[f"{label}{probe}"] = "".join(frames)

    d0 = hamming(seqs["a0"], seqs["b0"])
    d1 = hamming(seqs["a1"], seqs["b1"])
    c = interaction_c(seqs["a0"], seqs["a1"], seqs["b0"], seqs["b1"])
    return {
        "a0": seqs["a0"],
        "a1": seqs["a1"],
        "b0": seqs["b0"],
        "b1": seqs["b1"],
        "D0": d0,
        "D1": d1,
        "C": c,
    }


def check_perturbation(item: dict) -> bool:
    rule = item["rule"]
    a = item["a"]
    b = item["b"]
    if rule == "H":
        exp = list(a)
        exp[0] = 1 - exp[0]
        return b == exp
    if rule == "R":
        exp = list(a)
        exp[0] = {2: 1, 1: 2, 0: 2}[exp[0]]
        return b == exp
    if rule == "B":
        sa = {tuple(p) for p in a}
        sb = {tuple(p) for p in b}
        exp = set(sa)
        if (0, 0) in exp:
            exp.remove((0, 0))
        else:
            exp.add((0, 0))
        return sb == exp
    raise ValueError(rule)


def evolve_all(rule: str, variant: str, init_raw, max_t: int = T_MAX):
    """Return list of states for t = 0..max_t inclusive."""
    if rule == "H":
        cur = list(init_raw)
        states = [list(cur)]
        for t in range(max_t):
            cur, _ = step_h(cur, t, variant)
            states.append(list(cur))
        return states
    if rule == "R":
        cur = list(init_raw)
        states = [list(cur)]
        for _ in range(max_t):
            cur, _, _ = step_r(cur, variant)
            states.append(list(cur))
        return states
    if rule == "B":
        cur = {(p[0], p[1]) for p in init_raw}
        states = [set(cur)]
        for t in range(max_t):
            cur = step_b(cur, t)
            states.append(set(cur))
        return states
    raise ValueError(rule)


def is_uniform_shift(prev: Sequence[int], cur: Sequence[int]) -> Optional[int]:
    n = len(prev)
    if all(cur[i] == prev[(i - 1) % n] for i in range(n)):
        return 1
    if all(cur[i] == prev[(i + 1) % n] for i in range(n)):
        return -1
    return None


def main() -> None:
    inputs = json.loads((HERE / "inputs.json").read_text(encoding="utf-8"))
    inputs_by_id = {item["id"]: item for item in inputs}
    with (HERE / "cases.csv").open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    # 1. Verify perturbation relations across all 86 inputs
    perturb_failures = [item["id"] for item in inputs if not check_perturbation(item)]
    print(f"Inputs checked: {len(inputs)}, perturbation failures: {len(perturb_failures)}")
    if perturb_failures:
        print("  FAIL:", perturb_failures[:10])

    # Determine unique (input_id, variant) pairs in cases.csv order
    run_keys: List[Tuple[str, str]] = []
    seen_rk: Set[Tuple[str, str]] = set()
    for c in cases:
        rk = (c["input_id"], c["variant"])
        if rk not in seen_rk:
            seen_rk.add(rk)
            run_keys.append(rk)
    print(f"Unique (input_id, variant): {len(run_keys)}, cases: {len(cases)}")

    # Precompute natural trajectories for a (and b for cases & diagnostics)
    # Cache by (input_id, variant, 'a'/'b')
    traj_a: Dict[Tuple[str, str], list] = {}
    traj_b: Dict[Tuple[str, str], list] = {}

    trajectory_rows: List[dict] = []
    run_summaries: List[dict] = []
    diagnostics_h_deep_flip: List[dict] = []
    diagnostics_h_delay_scan: List[dict] = []
    diagnostics_r_shift_winding: List[dict] = []
    diagnostics_r_delay_scan: List[dict] = []
    diagnostics_b_late: List[dict] = []

    for input_id, variant in run_keys:
        item = inputs_by_id[input_id]
        rule = item["rule"]

        # Evolve a with full accounting
        if rule == "H":
            cur = list(item["a"])
            states_a = [list(cur)]
            len_sum = 0
            old_changed_cum = 0
            seen_states = {(tuple(cur), 0): 0}
            first_repeat: Optional[Tuple[int, int, int]] = None
            late_change_steps = 0
            late_readings: Set[str] = set()

            snap_by_t = {
                0: {
                    "input_id": input_id,
                    "rule": rule,
                    "variant": variant,
                    "t": 0,
                    "nodes": len(cur),
                    "edges": len(cur) - 1,
                    "len_sum": 0,
                    "old_changed_cum": 0,
                    "phase": 0,
                }
            }
            for t in range(T_MAX):
                prev = cur
                len_sum += len(prev)
                cur, old_chg = step_h(prev, t, variant)
                old_changed_cum += old_chg
                t_next = t + 1
                states_a.append(list(cur))

                key = (tuple(cur), t_next % 2)
                if first_repeat is None and key in seen_states:
                    first_repeat = (seen_states[key], t_next, t_next - seen_states[key])
                elif key not in seen_states:
                    seen_states[key] = t_next

                if t_next >= LATE_START:
                    if cur != prev:
                        late_change_steps += 1
                    late_readings.add(read_h(cur))

                if t_next in SNAPSHOT_STEPS:
                    snap_by_t[t_next] = {
                        "input_id": input_id,
                        "rule": rule,
                        "variant": variant,
                        "t": t_next,
                        "nodes": len(cur),
                        "edges": len(cur) - 1,
                        "len_sum": len_sum,
                        "old_changed_cum": old_changed_cum,
                        "phase": t_next % 2,
                    }

            for st in SNAPSHOT_STEPS:
                trajectory_rows.append(snap_by_t[st])

            run_summaries.append({
                "input_id": input_id,
                "rule": rule,
                "family": item["family"],
                "seed": item["seed"],
                "variant": variant,
                "repeat_t1": first_repeat[0] if first_repeat else None,
                "repeat_t2": first_repeat[1] if first_repeat else None,
                "repeat_period": first_repeat[2] if first_repeat else None,
                "late_change_steps": late_change_steps,
                "late_distinct_readings": len(late_readings),
                "final_nodes": len(states_a[-1]),
                "final_len_sum": len_sum,
                "final_old_changed_cum": old_changed_cum,
            })

            # Evolve b
            states_b = evolve_all(rule, variant, item["b"], T_MAX)
            traj_a[(input_id, variant)] = states_a
            traj_b[(input_id, variant)] = states_b

            # Diagnostics for H main only
            if variant == "main":
                # deep_flip at t=128
                base_cur = list(states_a[128])
                flip_cur = list(states_a[128])
                flip_cur[0] = 1 - flip_cur[0]
                first_diff: Optional[int] = None
                for t in range(128, T_MAX):
                    base_cur, _ = step_h(base_cur, t, "main")
                    flip_cur, _ = step_h(flip_cur, t, "main")
                    if base_cur[-1] != flip_cur[-1]:
                        first_diff = t + 1
                        break
                diagnostics_h_deep_flip.append({
                    "input_id": input_id,
                    "family": item["family"],
                    "seed": item["seed"],
                    "len_at_128": len(states_a[128]),
                    "first_surface_diff_t": first_diff,
                })

                # delay scan 32..496
                d0_pos = 0
                d1_pos = 0
                c_pos = 0
                d0_delays = []
                d1_delays = []
                c_delays = []
                for d in range(32, 497):
                    res = run_probe_from_states("H", "main", states_a[d], states_b[d], d, 16)
                    if res["D0"] > 0:
                        d0_pos += 1
                        d0_delays.append(d)
                    if res["D1"] > 0:
                        d1_pos += 1
                        d1_delays.append(d)
                    if res["C"] > 0:
                        c_pos += 1
                        c_delays.append(d)
                diagnostics_h_delay_scan.append({
                    "input_id": input_id,
                    "family": item["family"],
                    "seed": item["seed"],
                    "n_delays": 465,
                    "D0_pos_count": d0_pos,
                    "D1_pos_count": d1_pos,
                    "C_pos_count": c_pos,
                    "first_D0_pos": d0_delays[0] if d0_delays else None,
                    "first_C_pos": c_delays[0] if c_delays else None,
                })

        elif rule == "R":
            cur = list(item["a"])
            L = len(cur)
            states_a = [list(cur)]
            regen_cum = 0
            consume_cum = 0
            seen_states = {tuple(cur): 0}
            first_repeat = None
            late_change_steps = 0
            late_readings = set()
            late_a_counts: List[int] = []
            late_a_union: Set[int] = set()

            snap_by_t = {
                0: {
                    "input_id": input_id,
                    "rule": rule,
                    "variant": variant,
                    "t": 0,
                    "L": L,
                    "E_count": cur.count(0),
                    "F_count": cur.count(1),
                    "A_count": cur.count(2),
                    "regen_cum": 0,
                    "consume_cum": 0,
                }
            }
            for t in range(T_MAX):
                prev = cur
                cur, rg, cs = step_r(prev, variant)
                regen_cum += rg
                consume_cum += cs
                t_next = t + 1
                states_a.append(list(cur))

                key = tuple(cur)
                if first_repeat is None and key in seen_states:
                    first_repeat = (seen_states[key], t_next, t_next - seen_states[key])
                elif key not in seen_states:
                    seen_states[key] = t_next

                if t_next >= LATE_START:
                    if cur != prev:
                        late_change_steps += 1
                    late_readings.add(read_r(cur))
                    ac = cur.count(2)
                    late_a_counts.append(ac)
                    for idx, val in enumerate(cur):
                        if val == 2:
                            late_a_union.add(idx)

                if t_next in SNAPSHOT_STEPS:
                    snap_by_t[t_next] = {
                        "input_id": input_id,
                        "rule": rule,
                        "variant": variant,
                        "t": t_next,
                        "L": L,
                        "E_count": cur.count(0),
                        "F_count": cur.count(1),
                        "A_count": cur.count(2),
                        "regen_cum": regen_cum,
                        "consume_cum": consume_cum,
                    }

            for st in SNAPSHOT_STEPS:
                trajectory_rows.append(snap_by_t[st])

            # Damage test at t=384
            dmg = list(states_a[DAMAGE_T])
            dmg_removed = 0
            for idx in ((L - 1) % L, 0, 1 % L):
                if dmg[idx] == 2:
                    dmg[idx] = 0
                    dmg_removed += 1
            for _ in range(T_MAX - DAMAGE_T):
                dmg, _, _ = step_r(dmg, variant)
            dmg_remaining_a = dmg.count(2)

            run_summaries.append({
                "input_id": input_id,
                "rule": rule,
                "family": item["family"],
                "seed": item["seed"],
                "variant": variant,
                "L": L,
                "repeat_t1": first_repeat[0] if first_repeat else None,
                "repeat_t2": first_repeat[1] if first_repeat else None,
                "repeat_period": first_repeat[2] if first_repeat else None,
                "late_change_steps": late_change_steps,
                "late_distinct_readings": len(late_readings),
                "late_A_min": min(late_a_counts),
                "late_A_max": max(late_a_counts),
                "late_A_union_size": len(late_a_union),
                "persistent_A": all(c > 0 for c in late_a_counts),
                "damage_removed_A": dmg_removed,
                "damage_remaining_A": dmg_remaining_a,
                "damage_survived": dmg_remaining_a > 0,
                "final_regen_cum": regen_cum,
                "final_consume_cum": consume_cum,
            })

            states_b = evolve_all(rule, variant, item["b"], T_MAX)
            traj_a[(input_id, variant)] = states_a
            traj_b[(input_id, variant)] = states_b

            # Diagnostics for R main only
            if variant == "main":
                # Pure shift check on t=385..512 (both 385->512 and 384->512)
                shifts_385 = [is_uniform_shift(states_a[t - 1], states_a[t]) for t in range(LATE_START + 1, T_MAX + 1)]
                shifts_384 = [is_uniform_shift(states_a[t - 1], states_a[t]) for t in range(LATE_START, T_MAX + 1)]
                has_a_late = all(s.count(2) > 0 for s in states_a[LATE_START:])
                pure_shift_385 = has_a_late and len(set(shifts_385)) == 1 and shifts_385[0] in (-1, 1)
                pure_shift_384 = has_a_late and len(set(shifts_384)) == 1 and shifts_384[0] in (-1, 1)

                # Winding number sets (both full 0..512 and late 385..512)
                w_a_all = sorted({winding_r(s) for s in states_a})
                w_b_all = sorted({winding_r(s) for s in states_b})
                w_a_late = sorted({winding_r(s) for s in states_a[LATE_START:]})
                w_b_late = sorted({winding_r(s) for s in states_b[LATE_START:]})

                diagnostics_r_shift_winding.append({
                    "input_id": input_id,
                    "family": item["family"],
                    "seed": item["seed"],
                    "L": L,
                    "pure_shift_385_512": pure_shift_385,
                    "shift_dir_385_512": shifts_385[0] if pure_shift_385 else None,
                    "pure_shift_384_512": pure_shift_384,
                    "winding_a_all": w_a_all,
                    "winding_b_all": w_b_all,
                    "winding_a_late": w_a_late,
                    "winding_b_late": w_b_late,
                })

                # delay scan 256..383
                d0_pos = 0
                d1_pos = 0
                c_pos = 0
                for d in range(256, 384):
                    res = run_probe_from_states("R", "main", states_a[d], states_b[d], d, 16)
                    if res["D0"] > 0:
                        d0_pos += 1
                    if res["D1"] > 0:
                        d1_pos += 1
                    if res["C"] > 0:
                        c_pos += 1
                diagnostics_r_delay_scan.append({
                    "input_id": input_id,
                    "family": item["family"],
                    "seed": item["seed"],
                    "L": L,
                    "n_delays": 128,
                    "D0_pos_count": d0_pos,
                    "D1_pos_count": d1_pos,
                    "C_pos_count": c_pos,
                })

        elif rule == "B":
            cur = {(p[0], p[1]) for p in item["a"]}
            states_a = [set(cur)]
            seen_states = {(frozenset(cur), 0): 0}
            first_repeat = None
            late_change_steps = 0
            late_readings = set()
            late_always_occupied: Optional[Set[Tuple[int, int]]] = None

            snap_by_t = {
                0: {
                    "input_id": input_id,
                    "rule": rule,
                    "variant": variant,
                    "t": 0,
                    "particles": len(cur),
                    "bbox_area": bbox_area_b(cur),
                    "causal_box_area_origin": 1,
                    "causal_box_area_32": 32 * 32,
                    "phase": 0,
                }
            }
            for t in range(T_MAX):
                prev = cur
                cur = step_b(prev, t)
                t_next = t + 1
                states_a.append(set(cur))

                key = (frozenset(cur), t_next % 2)
                if first_repeat is None and key in seen_states:
                    first_repeat = (seen_states[key], t_next, t_next - seen_states[key])
                elif key not in seen_states:
                    seen_states[key] = t_next

                if t_next >= LATE_START:
                    if cur != prev:
                        late_change_steps += 1
                    late_readings.add(read_b(cur))
                    if late_always_occupied is None:
                        late_always_occupied = set(cur)
                    else:
                        late_always_occupied &= cur

                if t_next in SNAPSHOT_STEPS:
                    snap_by_t[t_next] = {
                        "input_id": input_id,
                        "rule": rule,
                        "variant": variant,
                        "t": t_next,
                        "particles": len(cur),
                        "bbox_area": bbox_area_b(cur),
                        "causal_box_area_origin": (1 + 2 * t_next) ** 2,
                        "causal_box_area_32": (32 + 2 * t_next) ** 2,
                        "phase": t_next % 2,
                    }

            for st in SNAPSHOT_STEPS:
                trajectory_rows.append(snap_by_t[st])

            run_summaries.append({
                "input_id": input_id,
                "rule": rule,
                "family": item["family"],
                "seed": item["seed"],
                "variant": variant,
                "repeat_t1": first_repeat[0] if first_repeat else None,
                "repeat_t2": first_repeat[1] if first_repeat else None,
                "repeat_period": first_repeat[2] if first_repeat else None,
                "late_change_steps": late_change_steps,
                "late_distinct_readings": len(late_readings),
                "final_particles": len(states_a[-1]),
                "final_bbox_area": bbox_area_b(states_a[-1]),
            })

            states_b = evolve_all(rule, variant, item["b"], T_MAX)
            traj_a[(input_id, variant)] = states_a
            traj_b[(input_id, variant)] = states_b

            vis_init = sum(1 for (x, y) in states_a[0] if -2 <= x <= 2 and -2 <= y <= 2)
            vis_final = sum(1 for (x, y) in states_a[-1] if -2 <= x <= 2 and -2 <= y <= 2)
            diagnostics_b_late.append({
                "input_id": input_id,
                "family": item["family"],
                "seed": item["seed"],
                "particles": len(states_a[0]),
                "late_always_occupied_count": len(late_always_occupied) if late_always_occupied is not None else 0,
                "center_particles_t0": vis_init,
                "center_particles_t512": vis_final,
            })

    # 2. Fake perturbation control: a vs a must yield D0=D1=C=0 for all 576 cases
    fake_control_failures = 0
    readings_rows: List[dict] = []
    for c in cases:
        input_id = c["input_id"]
        rule = c["rule"]
        variant = c["variant"]
        delay = int(c["delay"])
        duration = int(c["duration"])

        sa = traj_a[(input_id, variant)][delay]
        sb = traj_b[(input_id, variant)][delay]

        fake_res = run_probe_from_states(rule, variant, sa, sa, delay, duration)
        if fake_res["D0"] != 0 or fake_res["D1"] != 0 or fake_res["C"] != 0:
            fake_control_failures += 1

        res = run_probe_from_states(rule, variant, sa, sb, delay, duration)
        row = dict(c)
        row.update(res)
        readings_rows.append(row)

    print(f"Fake perturbation control failures: {fake_control_failures} / {len(cases)}")

    # 3. Write outputs
    readings_cols = ["case_id", "input_id", "rule", "variant", "delay", "duration",
                     "a0", "a1", "b0", "b1", "D0", "D1", "C"]
    with (HERE / "blind_readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=readings_cols)
        w.writeheader()
        w.writerows(readings_rows)

    # Unified columns for blind_trajectory.csv
    traj_cols = [
        "input_id", "rule", "variant", "t",
        "nodes", "edges", "len_sum", "old_changed_cum",
        "L", "E_count", "F_count", "A_count", "regen_cum", "consume_cum",
        "particles", "bbox_area", "causal_box_area_origin", "causal_box_area_32",
        "phase",
    ]
    with (HERE / "blind_trajectory.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=traj_cols, extrasaction="ignore")
        w.writeheader()
        for row in trajectory_rows:
            w.writerow({k: row.get(k, "") for k in traj_cols})

    summary = {
        "inputs_count": len(inputs),
        "perturbation_failures": perturb_failures,
        "cases_count": len(cases),
        "runs_count": len(run_keys),
        "trajectory_rows_count": len(trajectory_rows),
        "fake_control_failures": fake_control_failures,
        "runs": run_summaries,
    }
    (HERE / "blind_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    diagnostics = {
        "H_deep_flip": diagnostics_h_deep_flip,
        "H_delay_scan_32_496": diagnostics_h_delay_scan,
        "R_shift_and_winding": diagnostics_r_shift_winding,
        "R_delay_scan_256_383": diagnostics_r_delay_scan,
        "B_late_occupied_and_center": diagnostics_b_late,
    }
    (HERE / "blind_diagnostics.json").write_text(
        json.dumps(diagnostics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # Print concise aggregate stats
    by_rv: Dict[Tuple[str, str], List[dict]] = {}
    for row in readings_rows:
        by_rv.setdefault((row["rule"], row["variant"]), []).append(row)
    print("\nAggregate case counts (D0>0, D1>0, C>0):")
    for (rule, variant), rows in sorted(by_rv.items()):
        d0n = sum(1 for r in rows if r["D0"] > 0)
        d1n = sum(1 for r in rows if r["D1"] > 0)
        cn = sum(1 for r in rows if r["C"] > 0)
        print(f"  {rule}/{variant}: total={len(rows)}, D0>0={d0n}, D1>0={d1n}, C>0={cn}")

    print("\nDone.")


if __name__ == "__main__":
    main()
