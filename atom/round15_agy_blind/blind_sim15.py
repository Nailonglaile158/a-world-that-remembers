#!/usr/bin/env python3
"""Independent blind-room implementation for Round 15 (Stage 4 A + C Scout).

Strictly derived from blind_input/{DESIGN.md, REVIEW.md, cases.csv, inputs.json}
using only Python 3 standard library.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "blind_input"

# ---------------------------------------------------------------------------
# Line A: Four-state polarized ring
# ---------------------------------------------------------------------------

A_RULES: Dict[str, str] = {
    "a0": "b",
    "a1": "00a",
    "b0": "1a",
    "b1": "10a",
}

A_BIT: Dict[str, str] = {"0": "0", "1": "1", "a": "0", "b": "1"}
A_FLIP: Dict[str, str] = {"0": "1", "1": "0", "a": "b", "b": "a"}
A_R_SYMS = ("a", "b")
A_L_SYMS = ("0", "1")


def a_check_state(s: str) -> None:
    if not s:
        raise ValueError("A state is empty")
    if s[0] not in A_R_SYMS:
        raise ValueError(f"A marked head is not R: {s}")
    for ch in s:
        if ch not in A_BIT:
            raise ValueError(f"Invalid A symbol {ch!r} in {s}")


def a_invariants(s: str) -> Tuple[int, int]:
    h = sum(1 for ch in s if ch in A_R_SYMS)
    q = len(s) + sum(1 for ch in s if ch in ("1", "b"))
    return h, q


def a_canonical(s: str) -> Tuple[str, int]:
    """Return lexicographically smallest cyclic left shift and min shift."""
    n = len(s)
    best = s
    best_shift = 0
    for k in range(1, n):
        cand = s[k:] + s[:k]
        if cand < best:
            best = cand
            best_shift = k
    return best, best_shift


def a_step(s: str) -> Tuple[str, Dict[str, int], bool]:
    """Advance A state by one synchronous step, preserving the mark on index 0."""
    n = len(s)
    out: List[str] = []
    out_len = 0
    mark_pos = 0
    counts = {"a0": 0, "a1": 0, "b0": 0, "b1": 0}
    i = 0
    while i < n:
        if s[i] in A_R_SYMS and i + 1 < n and s[i + 1] in A_L_SYMS:
            pair = s[i] + s[i + 1]
            rep = A_RULES[pair]
            counts[pair] += 1
            if i == 0:
                mark_pos = out_len + len(rep) - 1
            out.append(rep)
            out_len += len(rep)
            i += 2
        else:
            if i == 0:
                mark_pos = out_len
            out.append(s[i])
            out_len += 1
            i += 1

    # Check whether the wrap-around pair (n-1, 0) could match.
    # Impossible because s[0] is always R (never left-moving).
    assert not (s[0] in A_L_SYMS), "Marked head must always be R"

    joined = "".join(out)
    nxt = joined[mark_pos:] + joined[:mark_pos]
    expected_dl = counts["a1"] + counts["b1"] - counts["a0"]
    assert len(nxt) - len(s) == expected_dl, "A length ledger mismatch"
    h0, q0 = a_invariants(s)
    h1, q1 = a_invariants(nxt)
    assert h0 == h1 and q0 == q1, "A invariant mismatch"
    active = sum(counts.values()) > 0
    return nxt, counts, active


def a_has_activity(s: str) -> bool:
    n = len(s)
    for i in range(n):
        if s[i] in A_R_SYMS and s[(i + 1) % n] in A_L_SYMS:
            return True
    return False


def a_read_frame(s: str) -> str:
    return A_BIT[s[0]] + A_BIT[s[1 % len(s)]]


def a_set_bit(ch: str, bit: str) -> str:
    if ch in A_R_SYMS:
        return "a" if bit == "0" else "b"
    return bit


def a_probe(s: str, which: str) -> Tuple[str, bool]:
    n = len(s)
    idx = (n - 1) if which == "P0" else (1 % n)
    b0 = A_BIT[s[0]]
    b1 = A_BIT[s[idx]]
    if b0 == b1:
        return s, True
    arr = list(s)
    arr[0] = a_set_bit(arr[0], b1)
    arr[idx] = a_set_bit(arr[idx], b0)
    return "".join(arr), False


def a_read_bundle(s: str) -> Dict[str, object]:
    # N: 0..31
    n_bits = []
    cur = s
    for t in range(32):
        n_bits.append(a_read_frame(cur))
        if t < 31:
            cur, _, _ = a_step(cur)
    # P0, P1: 0..15
    p0_state, p0_noop = a_probe(s, "P0")
    p0_bits = []
    cur = p0_state
    for t in range(16):
        p0_bits.append(a_read_frame(cur))
        if t < 15:
            cur, _, _ = a_step(cur)
    p1_state, p1_noop = a_probe(s, "P1")
    p1_bits = []
    cur = p1_state
    for t in range(16):
        p1_bits.append(a_read_frame(cur))
        if t < 15:
            cur, _, _ = a_step(cur)
    p0 = "".join(p0_bits)
    p1 = "".join(p1_bits)
    return {
        "N": "".join(n_bits),
        "P0": p0,
        "P1": p1,
        "J": p0 + p1,
        "P0_noop": p0_noop,
        "P1_noop": p1_noop,
        "P0_start": p0_state,
        "P1_start": p1_state,
    }


# ---------------------------------------------------------------------------
# Line C: Two-ant ring
# ---------------------------------------------------------------------------

C_MELTDOWN_LEN = 128


def c_check_state(s: str) -> Tuple[str, str]:
    if not s or s[0] != "R":
        raise ValueError(f"C state must start with R: {s}")
    if s.count("R") != 1 or s.count("F") != 1:
        raise ValueError(f"C state must have exactly one R and one F: {s}")
    f_idx = s.index("F")
    u = s[1:f_idx]
    v = s[f_idx + 1:]
    for ch in u + v:
        if ch not in ("0", "1"):
            raise ValueError(f"Invalid C symbol {ch!r} in {s}")
    return u, v


def c_s(t_win: str) -> str:
    return "01" if t_win in ("010", "101") else "00"


def c_e(x: str, t_win: str) -> str:
    if x == "0":
        return "1"
    if t_win.startswith("00"):
        return ""
    return "0"


def c_flip(x: str) -> str:
    return "1" if x == "0" else "0"


def c_step(s: str) -> Tuple[str, int, int]:
    """Advance C state by one step. Returns (next_state, born_indicator, dels)."""
    u, v = c_check_state(s)
    d = len(u)
    t_r = v[::-1][:3]
    t_f = v[:3]
    if d == 0:
        nxt = "R" + c_s(t_r) + v + c_s(t_f)[::-1] + "F"
        born, dels = 1, 0
    elif d == 1:
        nxt = "R" + c_s(t_r) + v + c_s(t_f)[::-1] + "F" + c_flip(u)
        born, dels = 1, 0
    else:
        x = u[0]
        w = u[1:-1]
        y = u[-1]
        ex = c_e(x, t_r)
        ey = c_e(y, t_f)
        nxt = "R" + w + "F" + ey + v + ex
        born = 0
        dels = (1 if ex == "" else 0) + (1 if ey == "" else 0)
    assert len(nxt) - len(s) == 4 * born - dels, "C length ledger mismatch"
    c_check_state(nxt)
    return nxt, born, dels


def c_is_highway(s: str) -> bool:
    u, v = c_check_state(s)
    if v != "" or len(u) < 8 or len(u) % 2 != 0:
        return False
    half = len(u) // 2
    p = u[:half]
    q = u[half:][::-1]
    for h in (p, q):
        if not (h.startswith("0101") and h.endswith("0101")):
            return False
        if "000" in h or "111" in h:
            return False
    return True


def c_phi(ch: str) -> str:
    return "1" if ch == "1" else "0"


def c_read_frame(s: str) -> str:
    return c_phi(s[1 % len(s)]) + c_phi(s[len(s) - 1])


def c_probe(s: str, which: str) -> Tuple[str, bool]:
    n = len(s)
    idx = (n - 1) if which == "P0" else (1 % n)
    if s[idx] == "F":
        return s, True
    arr = list(s)
    arr[idx] = c_flip(arr[idx])
    return "".join(arr), False


def c_evolve_window(start_state: str, steps: int) -> Tuple[List[str], List[int], List[int], Optional[int], Optional[int]]:
    """Evolve up to `steps` steps with L>=128 meltdown.

    Returns (states, borns, dels, first_highway, first_meltdown).
    """
    states = [start_state]
    borns: List[int] = []
    dels: List[int] = []
    first_hw: Optional[int] = 0 if c_is_highway(start_state) else None
    first_md: Optional[int] = 0 if len(start_state) >= C_MELTDOWN_LEN else None
    if first_md is not None:
        return states, borns, dels, first_hw, first_md
    cur = start_state
    for t in range(1, steps + 1):
        nxt, b, d = c_step(cur)
        states.append(nxt)
        borns.append(b)
        dels.append(d)
        if first_hw is None and c_is_highway(nxt):
            first_hw = t
        if len(nxt) >= C_MELTDOWN_LEN:
            first_md = t
            break
        cur = nxt
    return states, borns, dels, first_hw, first_md


def c_read_bundle(s: Optional[str]) -> Dict[str, object]:
    if s is None or len(s) >= C_MELTDOWN_LEN:
        return {
            "N": None, "P0": None, "P1": None, "J": None,
            "P0_noop": None, "P1_noop": None,
            "P0_start": None, "P1_start": None,
            "hw_hits": [], "md_hits": [],
        }
    hw_hits = []
    md_hits = []

    n_states, _, _, n_hw, n_md = c_evolve_window(s, 31)
    if n_hw is not None:
        hw_hits.append(("N", n_hw))
    if n_md is not None:
        md_hits.append(("N", n_md))
    n_str = None if (n_md is not None or len(n_states) < 32) else "".join(c_read_frame(st) for st in n_states)

    p0_start, p0_noop = c_probe(s, "P0")
    p0_states, _, _, p0_hw, p0_md = c_evolve_window(p0_start, 15)
    if p0_hw is not None:
        hw_hits.append(("P0", p0_hw))
    if p0_md is not None:
        md_hits.append(("P0", p0_md))
    p0_str = None if (p0_md is not None or len(p0_states) < 16) else "".join(c_read_frame(st) for st in p0_states)

    p1_start, p1_noop = c_probe(s, "P1")
    p1_states, _, _, p1_hw, p1_md = c_evolve_window(p1_start, 15)
    if p1_hw is not None:
        hw_hits.append(("P1", p1_hw))
    if p1_md is not None:
        md_hits.append(("P1", p1_md))
    p1_str = None if (p1_md is not None or len(p1_states) < 16) else "".join(c_read_frame(st) for st in p1_states)

    j_str = None if (p0_str is None or p1_str is None) else (p0_str + p1_str)
    return {
        "N": n_str, "P0": p0_str, "P1": p1_str, "J": j_str,
        "P0_noop": p0_noop, "P1_noop": p1_noop,
        "P0_start": p0_start, "P1_start": p1_start,
        "hw_hits": hw_hits, "md_hits": md_hits,
    }


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def levenshtein(a: str, b: str) -> int:
    m, n = len(a), len(b)
    if m == 0:
        return n
    if n == 0:
        return m
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        ca = a[i - 1]
        cur = [i] + [0] * n
        for j in range(1, n + 1):
            cost = 0 if ca == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[n]


def hamming(a: Optional[str], b: Optional[str]) -> Optional[int]:
    if a is None or b is None:
        return None
    assert len(a) == len(b)
    return sum(1 for x, y in zip(a, b) if x != y)


def xor_bits(*strs: Optional[str]) -> Optional[str]:
    if any(s is None for s in strs):
        return None
    length = len(strs[0])  # type: ignore[arg-type]
    out = []
    for i in range(length):
        v = 0
        for s in strs:
            v ^= 1 if s[i] == "1" else 0  # type: ignore[index]
        out.append("1" if v else "0")
    return "".join(out)


def first_repeat(keys: List[str]) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    seen: Dict[str, int] = {}
    for t, k in enumerate(keys):
        if k in seen:
            s = seen[k]
            return s, t, t - s
        seen[k] = t
    return None, None, None


def frames_sha256(states: List[str]) -> str:
    h = hashlib.sha256()
    for s in states:
        h.update((s + "\n").encode("ascii"))
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Main computation
# ---------------------------------------------------------------------------

def main() -> None:
    with (INPUT_DIR / "inputs.json").open("r", encoding="utf-8") as f:
        inputs = json.load(f)
    with (INPUT_DIR / "cases.csv").open("r", encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    natural_seeds: Dict[str, str] = inputs["natural"]
    check_seeds: Dict[str, str] = inputs["checks"]

    # 1. Run all natural trajectories
    a_trajs: Dict[str, List[str]] = {}
    a_deltas: Dict[str, List[int]] = {}
    a_actives: Dict[str, List[bool]] = {}
    c_trajs: Dict[str, List[str]] = {}
    c_borns: Dict[str, List[int]] = {}
    c_dels: Dict[str, List[int]] = {}
    trajs_summary: List[Dict[str, object]] = []

    c_natural_hw_seeds: List[Dict[str, object]] = []
    c_natural_md_seeds: List[Dict[str, object]] = []

    for row in cases:
        if row["task"] != "natural":
            continue
        line = row["line"]
        seed_id = row["seed"]
        steps = int(row["t"])
        init = natural_seeds[seed_id]

        if line == "A":
            a_check_state(init)
            h0, q0 = a_invariants(init)
            states = [init]
            keys = [a_canonical(init)[0]]
            deltas: List[int] = []
            actives: List[bool] = [a_has_activity(init)]
            cur = init
            for _ in range(steps):
                nxt, _, act = a_step(cur)
                deltas.append(len(nxt) - len(cur))
                states.append(nxt)
                keys.append(a_canonical(nxt)[0])
                actives.append(a_has_activity(nxt))
                cur = nxt
            s_rep, t_rep, period = first_repeat(keys)
            short_period = period is not None and 1 <= period <= 16
            peak_len = max(len(s) for s in states)
            w0_max_l = max(len(states[t]) for t in range(0, 65))
            w1_pos = any(deltas[t] > 0 for t in range(128, 192))
            w1_neg = any(deltas[t] < 0 for t in range(128, 192))
            w2_pos = any(deltas[t] > 0 for t in range(192, 256))
            w2_neg = any(deltas[t] < 0 for t in range(192, 256))
            all_active = all(actives)
            g1_pass = (w0_max_l >= 8) and w1_pos and w1_neg and w2_pos and w2_neg and all_active and (not short_period)

            a_trajs[seed_id] = states
            a_deltas[seed_id] = deltas
            a_actives[seed_id] = actives
            trajs_summary.append({
                "line": "A",
                "seed": seed_id,
                "init": init,
                "init_len": len(init),
                "steps_run": steps,
                "final_len": len(states[-1]),
                "peak_len": peak_len,
                "min_len": min(len(s) for s in states),
                "h": h0,
                "Q": q0,
                "repeat_s": s_rep,
                "repeat_t": t_rep,
                "period": period,
                "short_period": short_period,
                "all_active_0_256": all_active,
                "w0_max_len_0_64": w0_max_l,
                "w1_pos_128_191": w1_pos,
                "w1_neg_128_191": w1_neg,
                "w2_pos_192_255": w2_pos,
                "w2_neg_192_255": w2_neg,
                "first_highway": None,
                "first_meltdown": None,
                "meltdown_len": None,
                "gate_pass": g1_pass,
                "frames_sha256": frames_sha256(states),
            })

        elif line == "C":
            states, borns, dels, first_hw, first_md = c_evolve_window(init, steps)
            c_trajs[seed_id] = states
            c_borns[seed_id] = borns
            c_dels[seed_id] = dels
            s_rep, t_rep, period = first_repeat(states)
            short_period = period is not None and 1 <= period <= 16
            peak_len = max(len(s) for s in states)
            completed = (first_md is None) and (len(states) == steps + 1)

            w0_max_l = max(len(states[t]) for t in range(0, min(257, len(states))))
            if completed:
                w1_in_band = sum(1 for t in range(1024, 1536) if 16 <= len(states[t]) <= 64)
                w1_born = sum(borns[t] for t in range(1024, 1536))
                w1_del = sum(dels[t] for t in range(1024, 1536))
                w1_lsum = sum(len(states[t]) for t in range(1024, 1536))
                w2_in_band = sum(1 for t in range(1536, 2048) if 16 <= len(states[t]) <= 64)
                w2_born = sum(borns[t] for t in range(1536, 2048))
                w2_del = sum(dels[t] for t in range(1536, 2048))
                w2_lsum = sum(len(states[t]) for t in range(1536, 2048))
                lsum_diff = abs(w1_lsum - w2_lsum)
                g2_pass = (
                    (w0_max_l >= 16)
                    and (w1_in_band >= 256) and (w1_born > 0) and (w1_del > 0)
                    and (w2_in_band >= 256) and (w2_born > 0) and (w2_del > 0)
                    and (lsum_diff <= 2048)
                    and (not short_period)
                )
            else:
                w1_in_band = w1_born = w1_del = w1_lsum = None
                w2_in_band = w2_born = w2_del = w2_lsum = lsum_diff = None
                g2_pass = False

            if first_hw is not None:
                c_natural_hw_seeds.append({"seed": seed_id, "init": init, "first_highway": first_hw})
            if first_md is not None:
                c_natural_md_seeds.append({
                    "seed": seed_id,
                    "init": init,
                    "first_meltdown": first_md,
                    "meltdown_len": len(states[first_md]),
                })

            trajs_summary.append({
                "line": "C",
                "seed": seed_id,
                "init": init,
                "init_len": len(init),
                "steps_run": len(states) - 1,
                "completed": completed,
                "final_len": len(states[-1]),
                "peak_len": peak_len,
                "min_len": min(len(s) for s in states),
                "repeat_s": s_rep,
                "repeat_t": t_rep,
                "period": period,
                "short_period": short_period,
                "w0_max_len_0_256": w0_max_l,
                "w1_in_band_1024_1535": w1_in_band,
                "w1_born_1024_1535": w1_born,
                "w1_del_1024_1535": w1_del,
                "w1_len_sum_1024_1535": w1_lsum,
                "w2_in_band_1536_2047": w2_in_band,
                "w2_born_1536_2047": w2_born,
                "w2_del_1536_2047": w2_del,
                "w2_len_sum_1536_2047": w2_lsum,
                "len_sum_abs_diff": lsum_diff,
                "first_highway": first_hw,
                "first_meltdown": first_md,
                "meltdown_len": len(states[first_md]) if first_md is not None else None,
                "gate_pass": g2_pass,
                "frames_sha256": frames_sha256(states),
            })

    # 2. Run read tasks (clean + damaged)
    readings_rows: List[Dict[str, object]] = []
    # Index clean bundles by (line, group, t, history)
    clean_bundles: Dict[Tuple[str, str, int, int], Dict[str, object]] = {}
    dmg_bundles: Dict[Tuple[str, str, int, int], Dict[str, object]] = {}
    dmg_meta: Dict[Tuple[str, str, int, int], Dict[str, object]] = {}
    c_derived_hw: List[Dict[str, object]] = []
    c_derived_md: List[Dict[str, object]] = []
    groups_order: Dict[str, List[str]] = {"A": [], "C": []}

    for row in cases:
        if row["task"] != "read":
            continue
        line = row["line"]
        seed_id = row["seed"]
        group = row["group"]
        history = int(row["history"])
        t_read = int(row["t"])
        if group not in groups_order[line]:
            groups_order[line].append(group)

        if line == "A":
            states = a_trajs[seed_id]
            clean_st = states[t_read]
            cb = a_read_bundle(clean_st)
            clean_bundles[(line, group, t_read, history)] = cb
            readings_rows.append({
                "line": "A", "group": group, "t": t_read, "history": history,
                "kind": "clean", "seed": seed_id, "start_state": clean_st,
                "N": cb["N"], "P0": cb["P0"], "P1": cb["P1"], "J": cb["J"],
                "P0_noop": cb["P0_noop"], "P1_noop": cb["P1_noop"],
                "target_status": "ok", "missing_reason": "",
                "Q_delta": 0, "D16": "", "M16": "", "Ldiff16": "",
                "D64": "", "M64": "", "Ldiff64": "",
                "first_del_diff": "", "first_born_diff": "",
            })

            # Damage branch from T-64, k=2
            src = states[t_read - 64]
            L = len(src)
            k = 2
            j = k % L
            if min(j, L - j) != k:
                dmg_meta[(line, group, t_read, history)] = {
                    "target_status": "no_target",
                    "Q_delta": None,
                    "D16": None, "M16": None, "Ldiff16": None,
                    "D64": None, "M64": None, "Ldiff64": None,
                    "edit_ok": False, "healed16": False, "healed64": False,
                }
                dmg_bundles[(line, group, t_read, history)] = {
                    "N": None, "P0": None, "P1": None, "J": None,
                }
                readings_rows.append({
                    "line": "A", "group": group, "t": t_read, "history": history,
                    "kind": "damaged", "seed": seed_id, "start_state": "",
                    "N": "", "P0": "", "P1": "", "J": "",
                    "P0_noop": "", "P1_noop": "",
                    "target_status": "no_target", "missing_reason": "no_target",
                    "Q_delta": "", "D16": "", "M16": "", "Ldiff16": "",
                    "D64": "", "M64": "", "Ldiff64": "",
                    "first_del_diff": "", "first_born_diff": "",
                })
            else:
                arr = list(src)
                arr[j] = A_FLIP[arr[j]]
                d_init = "".join(arr)
                _, q_nat = a_invariants(src)
                _, q_dmg = a_invariants(d_init)
                d_states = [d_init]
                cur = d_init
                for _ in range(64):
                    nxt, _, _ = a_step(cur)
                    d_states.append(nxt)
                    cur = nxt
                d16 = levenshtein(d_states[16], states[t_read - 64 + 16])
                m16 = max(len(d_states[16]), len(states[t_read - 64 + 16]))
                ld16 = len(d_states[16]) - len(states[t_read - 64 + 16])
                d64 = levenshtein(d_states[64], states[t_read])
                m64 = max(len(d_states[64]), len(states[t_read]))
                ld64 = len(d_states[64]) - len(states[t_read])
                edit_ok = (2 * d16 <= m16) and (2 * d64 <= m64)
                db = a_read_bundle(d_states[64])
                dmg_bundles[(line, group, t_read, history)] = db
                dmg_meta[(line, group, t_read, history)] = {
                    "target_status": "ok",
                    "target_idx": j,
                    "d_init": d_init,
                    "Q_delta": q_dmg - q_nat,
                    "D16": d16, "M16": m16, "Ldiff16": ld16,
                    "D64": d64, "M64": m64, "Ldiff64": ld64,
                    "edit_ok": edit_ok,
                    "healed16": d16 == 0,
                    "healed64": d64 == 0,
                }
                readings_rows.append({
                    "line": "A", "group": group, "t": t_read, "history": history,
                    "kind": "damaged", "seed": seed_id, "start_state": d_states[64],
                    "N": db["N"], "P0": db["P0"], "P1": db["P1"], "J": db["J"],
                    "P0_noop": db["P0_noop"], "P1_noop": db["P1_noop"],
                    "target_status": "ok", "missing_reason": "",
                    "Q_delta": q_dmg - q_nat,
                    "D16": d16, "M16": m16, "Ldiff16": ld16,
                    "D64": d64, "M64": m64, "Ldiff64": ld64,
                    "first_del_diff": "", "first_born_diff": "",
                })

        elif line == "C":
            states = c_trajs[seed_id]
            nat_borns = c_borns[seed_id]
            nat_dels = c_dels[seed_id]
            clean_st = states[t_read] if t_read < len(states) else None
            cb = c_read_bundle(clean_st)
            for tag, fr in cb["hw_hits"]:  # type: ignore[union-attr]
                c_derived_hw.append({"group": group, "t": t_read, "history": history, "branch": f"clean_{tag}", "frame": fr})
            for tag, fr in cb["md_hits"]:  # type: ignore[union-attr]
                c_derived_md.append({"group": group, "t": t_read, "history": history, "branch": f"clean_{tag}", "frame": fr})
            clean_bundles[(line, group, t_read, history)] = cb
            c_missing = ""
            if clean_st is None or len(clean_st) >= C_MELTDOWN_LEN:
                c_missing = "meltdown_source"
            elif cb["N"] is None or cb["J"] is None:
                c_missing = "meltdown_in_window"
            readings_rows.append({
                "line": "C", "group": group, "t": t_read, "history": history,
                "kind": "clean", "seed": seed_id, "start_state": clean_st or "",
                "N": cb["N"] or "", "P0": cb["P0"] or "", "P1": cb["P1"] or "", "J": cb["J"] or "",
                "P0_noop": "" if cb["P0_noop"] is None else cb["P0_noop"],
                "P1_noop": "" if cb["P1_noop"] is None else cb["P1_noop"],
                "target_status": "ok" if clean_st is not None else "no_source",
                "missing_reason": c_missing,
                "Q_delta": "", "D16": "", "M16": "", "Ldiff16": "",
                "D64": "", "M64": "", "Ldiff64": "",
                "first_del_diff": "", "first_born_diff": "",
            })

            # Damage branch from T-64, k=4
            src_idx = t_read - 64
            src = states[src_idx] if src_idx < len(states) else None
            if src is None or len(src) >= C_MELTDOWN_LEN:
                status = "no_source"
                dmg_bundles[(line, group, t_read, history)] = {"N": None, "P0": None, "P1": None, "J": None}
                dmg_meta[(line, group, t_read, history)] = {
                    "target_status": status, "edit_ok": False,
                    "D16": None, "M16": None, "Ldiff16": None,
                    "D64": None, "M64": None, "Ldiff64": None,
                    "healed16": False, "healed64": False,
                    "first_del_diff": None, "first_born_diff": None,
                }
                readings_rows.append({
                    "line": "C", "group": group, "t": t_read, "history": history,
                    "kind": "damaged", "seed": seed_id, "start_state": "",
                    "N": "", "P0": "", "P1": "", "J": "",
                    "P0_noop": "", "P1_noop": "",
                    "target_status": status, "missing_reason": status,
                    "Q_delta": "", "D16": "", "M16": "", "Ldiff16": "",
                    "D64": "", "M64": "", "Ldiff64": "",
                    "first_del_diff": "", "first_born_diff": "",
                })
                continue

            L = len(src)
            k = 4
            j = k % L
            if min(j, L - j) != k or src[j] not in ("0", "1"):
                status = "no_target"
                dmg_bundles[(line, group, t_read, history)] = {"N": None, "P0": None, "P1": None, "J": None}
                dmg_meta[(line, group, t_read, history)] = {
                    "target_status": status, "edit_ok": False,
                    "D16": None, "M16": None, "Ldiff16": None,
                    "D64": None, "M64": None, "Ldiff64": None,
                    "healed16": False, "healed64": False,
                    "first_del_diff": None, "first_born_diff": None,
                }
                readings_rows.append({
                    "line": "C", "group": group, "t": t_read, "history": history,
                    "kind": "damaged", "seed": seed_id, "start_state": "",
                    "N": "", "P0": "", "P1": "", "J": "",
                    "P0_noop": "", "P1_noop": "",
                    "target_status": status, "missing_reason": status,
                    "Q_delta": "", "D16": "", "M16": "", "Ldiff16": "",
                    "D64": "", "M64": "", "Ldiff64": "",
                    "first_del_diff": "", "first_born_diff": "",
                })
                continue

            arr = list(src)
            arr[j] = c_flip(arr[j])
            d_init = "".join(arr)
            d_states, d_borns, d_dels, d_hw, d_md = c_evolve_window(d_init, 64)
            if d_hw is not None:
                c_derived_hw.append({"group": group, "t": t_read, "history": history, "branch": "damaged_0_64", "frame": d_hw})
            if d_md is not None:
                c_derived_md.append({"group": group, "t": t_read, "history": history, "branch": "damaged_0_64", "frame": d_md})

            first_del_diff = None
            first_born_diff = None
            max_rel = min(len(d_dels), max(0, len(nat_dels) - src_idx))
            for r in range(max_rel):
                if first_del_diff is None and d_dels[r] != nat_dels[src_idx + r]:
                    first_del_diff = r + 1
                if first_born_diff is None and d_borns[r] != nat_borns[src_idx + r]:
                    first_born_diff = r + 1

            def edit_at(rel: int) -> Tuple[Optional[int], Optional[int], Optional[int]]:
                nat_idx = src_idx + rel
                if rel >= len(d_states) or nat_idx >= len(states):
                    return None, None, None
                ds = d_states[rel]
                ns = states[nat_idx]
                if len(ds) >= C_MELTDOWN_LEN or len(ns) >= C_MELTDOWN_LEN:
                    return None, None, None
                return levenshtein(ds, ns), max(len(ds), len(ns)), len(ds) - len(ns)

            d16, m16, ld16 = edit_at(16)
            d64, m64, ld64 = edit_at(64)
            edit_ok = (d16 is not None and d64 is not None and 2 * d16 <= m16 and 2 * d64 <= m64)  # type: ignore[operator]

            dmg_at_t = d_states[64] if 64 < len(d_states) else None
            db = c_read_bundle(dmg_at_t)
            for tag, fr in db["hw_hits"]:  # type: ignore[union-attr]
                c_derived_hw.append({"group": group, "t": t_read, "history": history, "branch": f"damaged_{tag}", "frame": fr})
            for tag, fr in db["md_hits"]:  # type: ignore[union-attr]
                c_derived_md.append({"group": group, "t": t_read, "history": history, "branch": f"damaged_{tag}", "frame": fr})

            dmg_bundles[(line, group, t_read, history)] = db
            dmg_meta[(line, group, t_read, history)] = {
                "target_status": "ok",
                "target_idx": j,
                "d_init": d_init,
                "first_highway": d_hw,
                "first_meltdown": d_md,
                "D16": d16, "M16": m16, "Ldiff16": ld16,
                "D64": d64, "M64": m64, "Ldiff64": ld64,
                "edit_ok": edit_ok,
                "healed16": d16 == 0,
                "healed64": d64 == 0,
                "first_del_diff": first_del_diff,
                "first_born_diff": first_born_diff,
            }
            d_missing = ""
            if dmg_at_t is None or len(dmg_at_t) >= C_MELTDOWN_LEN:
                d_missing = "meltdown_source"
            elif db["N"] is None or db["J"] is None:
                d_missing = "meltdown_in_window"
            readings_rows.append({
                "line": "C", "group": group, "t": t_read, "history": history,
                "kind": "damaged", "seed": seed_id, "start_state": dmg_at_t or "",
                "N": db["N"] or "", "P0": db["P0"] or "", "P1": db["P1"] or "", "J": db["J"] or "",
                "P0_noop": "" if db["P0_noop"] is None else db["P0_noop"],
                "P1_noop": "" if db["P1_noop"] is None else db["P1_noop"],
                "target_status": "ok", "missing_reason": d_missing,
                "Q_delta": "",
                "D16": "" if d16 is None else d16,
                "M16": "" if m16 is None else m16,
                "Ldiff16": "" if ld16 is None else ld16,
                "D64": "" if d64 is None else d64,
                "M64": "" if m64 is None else m64,
                "Ldiff64": "" if ld64 is None else ld64,
                "first_del_diff": "" if first_del_diff is None else first_del_diff,
                "first_born_diff": "" if first_born_diff is None else first_born_diff,
            })

    # 3. Evaluate diagnostics and gates
    traj_by_seed = {r["seed"]: r for r in trajs_summary}
    group_seed: Dict[Tuple[str, str, int], str] = {}
    for row in cases:
        if row["task"] == "read":
            group_seed[(row["line"], row["group"], int(row["history"]))] = row["seed"]

    def eval_recognition(line: str, group: str, t_read: int, history: int) -> Dict[str, object]:
        db = dmg_bundles[(line, group, t_read, history)]
        ref0 = clean_bundles[(line, group, t_read, 0)]
        ref1 = clean_bundles[(line, group, t_read, 1)]
        own = ref0 if history == 0 else ref1
        other = ref1 if history == 0 else ref0
        dn_own = hamming(db["N"], own["N"])  # type: ignore[arg-type]
        dn_oth = hamming(db["N"], other["N"])  # type: ignore[arg-type]
        dj_own = hamming(db["J"], own["J"])  # type: ignore[arg-type]
        dj_oth = hamming(db["J"], other["J"])  # type: ignore[arg-type]
        if line == "A":
            n_ok = (dn_own is not None and dn_oth is not None and dn_own < dn_oth)
            j_ok = (dj_own is not None and dj_oth is not None and dj_own < dj_oth)
        else:
            n_ok = (dn_own is not None and dn_oth is not None and dn_own < dn_oth and dn_own <= 16)
            j_ok = (dj_own is not None and dj_oth is not None and dj_own < dj_oth and dj_own <= 16)
        meta = dmg_meta[(line, group, t_read, history)]
        return {
            "N_dist_own": dn_own, "N_dist_other": dn_oth, "N_ok": n_ok,
            "J_dist_own": dj_own, "J_dist_other": dj_oth, "J_ok": j_ok,
            **meta,
            "history_pass": bool(n_ok and j_ok and meta["edit_ok"]),
        }

    # A group evaluations
    a_groups_diag: Dict[str, Dict[str, object]] = {}
    a_g1_single, a_g2_single, a_g3_single = [], [], []
    a_g1_cum, a_g2_cum, a_g3_cum = [], [], []
    for g in groups_order["A"]:
        s0 = group_seed[("A", g, 0)]
        s1 = group_seed[("A", g, 1)]
        g1 = bool(traj_by_seed[s0]["gate_pass"] and traj_by_seed[s1]["gate_pass"])
        st0 = a_trajs[s0][128]
        st1 = a_trajs[s1][128]
        unmarked_diff = (a_canonical(st0)[0] != a_canonical(st1)[0])
        marked_diff = (st0 != st1)
        c0 = clean_bundles[("A", g, 128, 0)]
        c1 = clean_bundles[("A", g, 128, 1)]
        n_diff = (c0["N"] != c1["N"])
        j_diff = (c0["J"] != c1["J"])
        inter = xor_bits(c0["P0"], c0["P1"], c1["P0"], c1["P1"])  # type: ignore[arg-type]
        inter_pos = (inter is not None and "1" in inter)
        g2 = unmarked_diff and n_diff and j_diff and inter_pos
        if not marked_diff:
            g2_label = "confluence_marked_same"
        elif not unmarked_diff:
            g2_label = "mark_only_distinguishable"
        elif not n_diff:
            g2_label = "N_collision"
        elif not j_diff:
            g2_label = "J_collision"
        elif not inter_pos:
            g2_label = "no_interaction"
        else:
            g2_label = "pass"
        r0 = eval_recognition("A", g, 128, 0)
        r1 = eval_recognition("A", g, 128, 1)
        g3 = bool(r0["history_pass"] and r1["history_pass"])
        if g1:
            a_g1_single.append(g)
            a_g1_cum.append(g)
        if g2:
            a_g2_single.append(g)
            if g1:
                a_g2_cum.append(g)
        if g3:
            a_g3_single.append(g)
            if g1 and g2:
                a_g3_cum.append(g)
        a_groups_diag[g] = {
            "gate1": g1,
            "gate2": g2,
            "gate2_label": g2_label,
            "gate2_detail": {
                "unmarked_diff": unmarked_diff,
                "marked_diff": marked_diff,
                "N_diff": n_diff,
                "J_diff": j_diff,
                "inter_xor": inter,
                "inter_pos": inter_pos,
            },
            "gate3": g3,
            "damage_h0": r0,
            "damage_h1": r1,
        }

    # C group evaluations
    c_groups_diag: Dict[str, Dict[str, object]] = {}
    c_g2_single, c_g3_single, c_g4_single = [], [], []
    c_g2_cum, c_g3_cum, c_g4_cum = [], [], []
    for g in groups_order["C"]:
        s0 = group_seed[("C", g, 0)]
        s1 = group_seed[("C", g, 1)]
        g2 = bool(traj_by_seed[s0]["gate_pass"] and traj_by_seed[s1]["gate_pass"])
        g3_by_t = {}
        g4_by_t = {}
        for t_read in (256, 1024):
            st0 = c_trajs[s0][t_read] if t_read < len(c_trajs[s0]) else None
            st1 = c_trajs[s1][t_read] if t_read < len(c_trajs[s1]) else None
            state_diff = (st0 is not None and st1 is not None and st0 != st1)
            c0 = clean_bundles[("C", g, t_read, 0)]
            c1 = clean_bundles[("C", g, t_read, 1)]
            n_diff = (c0["N"] is not None and c1["N"] is not None and c0["N"] != c1["N"])
            j_diff = (c0["J"] is not None and c1["J"] is not None and c0["J"] != c1["J"])
            inter = xor_bits(c0["P0"], c0["P1"], c1["P0"], c1["P1"])  # type: ignore[arg-type]
            inter_pos = (inter is not None and "1" in inter)
            t_g3 = state_diff and n_diff and j_diff and inter_pos
            if not state_diff:
                g3_label = "confluence_or_missing"
            elif not n_diff:
                g3_label = "N_collision_or_missing"
            elif not j_diff:
                g3_label = "J_collision_or_missing"
            elif not inter_pos:
                g3_label = "no_interaction"
            else:
                g3_label = "pass"
            g3_by_t[str(t_read)] = {
                "pass": t_g3,
                "label": g3_label,
                "state_diff": state_diff,
                "N_diff": n_diff,
                "J_diff": j_diff,
                "inter_xor": inter,
                "inter_pos": inter_pos,
            }
            r0 = eval_recognition("C", g, t_read, 0)
            r1 = eval_recognition("C", g, t_read, 1)
            g4_by_t[str(t_read)] = {
                "pass": bool(r0["history_pass"] and r1["history_pass"]),
                "damage_h0": r0,
                "damage_h1": r1,
            }
        g3 = g3_by_t["256"]["pass"] and g3_by_t["1024"]["pass"]
        g4 = g4_by_t["256"]["pass"] and g4_by_t["1024"]["pass"]
        if g2:
            c_g2_single.append(g)
            c_g2_cum.append(g)
        if g3:
            c_g3_single.append(g)
            if g2:
                c_g3_cum.append(g)
        if g4:
            c_g4_single.append(g)
            if g2 and g3:
                c_g4_cum.append(g)
        c_groups_diag[g] = {
            "gate2": g2,
            "gate3": g3,
            "gate3_by_t": g3_by_t,
            "gate4": g4,
            "gate4_by_t": g4_by_t,
        }

    # 4. Paper checks (independent)
    # K9
    k9_init = check_seeds["K9"]
    k9_states = [k9_init]
    cur = k9_init
    for _ in range(29):
        cur, _, _ = c_step(cur)
        k9_states.append(cur)
    k9_expected_0_8 = [
        "R1111F", "R11F00", "RF00", "R000000F", "R0000F11",
        "R00F1111", "RF111111", "R0011111100F", "R01111110F11",
    ]
    k9_s13 = "R" + "000011" + "000011"[::-1] + "F"
    k9_s20 = "R" + "00001111" + "00001111"[::-1] + "F"
    k9_rep_s, k9_rep_t, k9_period = first_repeat(k9_states)
    k9_ok = (
        k9_states[:9] == k9_expected_0_8
        and k9_states[13] == k9_s13
        and k9_states[20] == k9_s20
        and k9_states[29] == k9_s20
        and k9_s20 not in k9_states[21:29]
        and k9_period == 9
    )

    # K10
    k10_init = check_seeds["K10"]
    k10_states, k10_borns, k10_dels, k10_hw, k10_md = c_evolve_window(k10_init, 1020)
    k10_r_ok = True
    for r in range(31):
        t = r * r + 4 * r
        w = "01" * (2 + r)
        expected = "R" + w + w[::-1] + "F"
        if t >= len(k10_states) or k10_states[t] != expected:
            k10_r_ok = False
            break
    k10_ok = (
        k10_r_ok
        and sum(k10_dels) == 0
        and k10_hw == 0
        and k10_md == 1020
        and len(k10_states[1019]) == 126
        and len(k10_states[1020]) == 130
    )

    # K98
    k980_init = check_seeds["K980"]
    k981_init = check_seeds["K981"]
    k98_diffs = [i for i in range(len(k980_init)) if k980_init[i] != k981_init[i]]
    k980_states, k980_borns, k980_dels, _, k980_md = c_evolve_window(k980_init, 100)
    k981_states, k981_borns, k981_dels, _, k981_md = c_evolve_window(k981_init, 100)
    k98_del_diff_0_48 = [t + 1 for t in range(48) if k980_dels[t] != k981_dels[t]]
    k980_next_born = next((t + 1 for t in range(49, len(k980_borns)) if k980_borns[t] == 1), None)
    k981_next_born = next((t + 1 for t in range(49, len(k981_borns)) if k981_borns[t] == 1), None)
    k980_n = "".join(c_read_frame(k980_states[t]) for t in range(64, 96))
    k981_n = "".join(c_read_frame(k981_states[t]) for t in range(64, 96))
    k98_ham = hamming(k980_n, k981_n)
    k98_ok = (
        k98_diffs == [59]
        and k98_del_diff_0_48 == [38]
        and k981_dels[37] == k980_dels[37] + 1
        and len(k980_states[48]) == 98
        and len(k981_states[48]) == 97
        and k980_borns[48] == 1 and k981_borns[48] == 1
        and k980_next_born == 100
        and k981_next_born == 99
        and k98_ham == 64
    )

    checks_out = {
        "K9": {
            "pass": k9_ok,
            "states_0_8_match": k9_states[:9] == k9_expected_0_8,
            "t13_match": k9_states[13] == k9_s13,
            "t20_match": k9_states[20] == k9_s20,
            "t29_match": k9_states[29] == k9_s20,
            "repeat_s": k9_rep_s,
            "repeat_t": k9_rep_t,
            "period": k9_period,
            "frames_sha256": frames_sha256(k9_states),
        },
        "K10": {
            "pass": k10_ok,
            "r_0_30_match": k10_r_ok,
            "total_dels": sum(k10_dels),
            "first_highway": k10_hw,
            "first_meltdown": k10_md,
            "len_1019": len(k10_states[1019]),
            "len_1020": len(k10_states[1020]),
            "frames_sha256": frames_sha256(k10_states),
        },
        "K98": {
            "pass": k98_ok,
            "diff_positions": k98_diffs,
            "del_diff_frames_1_48": k98_del_diff_0_48,
            "len_48_orig": len(k980_states[48]),
            "len_48_dmg": len(k981_states[48]),
            "born_at_49_orig": k980_borns[48] == 1,
            "born_at_49_dmg": k981_borns[48] == 1,
            "next_born_orig": k980_next_born,
            "next_born_dmg": k981_next_born,
            "N_64_95_hamming": k98_ham,
            "N_orig": k980_n,
            "N_dmg": k981_n,
            "frames_sha256_orig": frames_sha256(k980_states),
            "frames_sha256_dmg": frames_sha256(k981_states),
        },
    }

    # Final verdicts
    a_pass = (len(a_g1_cum) >= 2) and (len(a_g2_cum) >= 2) and (len(a_g3_cum) >= 2)
    c_veto_natural_hw = len(c_natural_hw_seeds) > 0
    c_veto_natural_md = len(c_natural_md_seeds) > 0
    c_veto_derived_hw = len(c_derived_hw) > 0
    c_veto_derived_md = len(c_derived_md) > 0
    c_veto_any = c_veto_natural_hw or c_veto_natural_md or c_veto_derived_hw or c_veto_derived_md
    c_pass = (not c_veto_any) and (len(c_g2_cum) >= 2) and (len(c_g3_cum) >= 2) and (len(c_g4_cum) >= 2)

    summary = {
        "line_A": {
            "verdict": "PASS" if a_pass else "FAIL",
            "natural_count": len(a_trajs),
            "gate1_single": a_g1_single,
            "gate1_cum": a_g1_cum,
            "gate2_single": a_g2_single,
            "gate2_cum": a_g2_cum,
            "gate3_single": a_g3_single,
            "gate3_cum": a_g3_cum,
        },
        "line_C": {
            "verdict": "PASS" if c_pass else "FAIL",
            "natural_count": len(c_trajs),
            "gate1_veto": c_veto_any,
            "gate1_natural_highway_count": len(c_natural_hw_seeds),
            "gate1_natural_highway_seeds": c_natural_hw_seeds,
            "gate1_natural_meltdown_count": len(c_natural_md_seeds),
            "gate1_natural_meltdown_seeds": c_natural_md_seeds,
            "gate1_derived_highway_count": len(c_derived_hw),
            "gate1_derived_highway": c_derived_hw,
            "gate1_derived_meltdown_count": len(c_derived_md),
            "gate1_derived_meltdown": c_derived_md,
            "gate2_single": c_g2_single,
            "gate2_cum": c_g2_cum,
            "gate3_single": c_g3_single,
            "gate3_cum": c_g3_cum,
            "gate4_single": c_g4_single,
            "gate4_cum": c_g4_cum,
        },
        "paper_checks": checks_out,
    }

    diagnostics = {
        "line_A_groups": a_groups_diag,
        "line_C_groups": c_groups_diag,
    }

    # Write outputs
    (BASE_DIR / "blind_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (BASE_DIR / "blind_diagnostics.json").write_text(
        json.dumps(diagnostics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (BASE_DIR / "blind_trajectories_summary.json").write_text(
        json.dumps(trajs_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    fieldnames = [
        "line", "group", "t", "history", "kind", "seed", "start_state",
        "N", "P0", "P1", "J", "P0_noop", "P1_noop",
        "target_status", "missing_reason", "Q_delta",
        "D16", "M16", "Ldiff16", "D64", "M64", "Ldiff64",
        "first_del_diff", "first_born_diff",
    ]
    with (BASE_DIR / "blind_readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in readings_rows:
            w.writerow(r)

    print(f"A verdict: {summary['line_A']['verdict']} | G1={len(a_g1_cum)}/8 G2={len(a_g2_cum)}/8 G3={len(a_g3_cum)}/8")
    print(f"C verdict: {summary['line_C']['verdict']} | veto={c_veto_any} (nat_hw={len(c_natural_hw_seeds)}, nat_md={len(c_natural_md_seeds)}, der_hw={len(c_derived_hw)}, der_md={len(c_derived_md)}) | G2={len(c_g2_cum)}/8 G3={len(c_g3_cum)}/8 G4={len(c_g4_cum)}/8")
    print(f"Checks: K9={k9_ok} K10={k10_ok} K98={k98_ok}")
    print(f"Trajectories: {len(trajs_summary)} | Readings rows: {len(readings_rows)}")


if __name__ == "__main__":
    main()
