#!/usr/bin/env python3
"""Independent blind-room implementation for Round 18 (Stage 4 E3 Scout).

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
MELTDOWN_LEN = 128

BIRTH_TABLE: Dict[Tuple[int, int], Tuple[Tuple[str, str], Tuple[str, str]]] = {
    (0, 0): (("1", "0"), ("0", "0")),
    (0, 1): (("0", "1"), ("0", "0")),
    (1, 0): (("0", "0"), ("1", "0")),
    (1, 1): (("0", "0"), ("0", "1")),
}


def is_ant(tok: str) -> bool:
    return len(tok) == 3 and tok[0] in ("R", "F")


def cell_bit(tok: str) -> int:
    return int(tok[2]) if is_ant(tok) else int(tok)


def flip_cell(tok: str) -> str:
    if is_ant(tok):
        return tok[0] + tok[1] + ("1" if tok[2] == "0" else "0")
    return "1" if tok == "0" else "0"


def motion_proj(ring: List[str]) -> Tuple[str, ...]:
    return tuple((tok[0] + tok[1]) if is_ant(tok) else "_" for tok in ring)


def ring_data_seq(ring: List[str]) -> Tuple[int, ...]:
    return tuple(cell_bit(tok) for tok in ring)


def state_key(f: int, a: List[str], b: List[str]) -> str:
    return f"{f}|{','.join(a)}|{','.join(b)}"


def validate_ring(ring: List[str]) -> Tuple[int, int]:
    r_idxs = [i for i, t in enumerate(ring) if t.startswith("R")]
    f_idxs = [i for i, t in enumerate(ring) if t.startswith("F")]
    assert len(r_idxs) == 1 and len(f_idxs) == 1, f"Ant conservation violated: {ring}"
    for tok in ring:
        if is_ant(tok):
            assert tok[1] in "0123" and tok[2] in "01"
        else:
            assert tok in ("0", "1")
    return r_idxs[0], f_idxs[0]


def read_frame(f: int, a: List[str], b: List[str]) -> str:
    ua = cell_bit(a[0]) ^ cell_bit(a[-1])
    ub = cell_bit(b[0]) ^ cell_bit(b[-1])
    return f"{ua ^ f}{ub}"


def levenshtein_seq(a: List[str], b: List[str]) -> int:
    m, n = len(a), len(b)
    if m == 0:
        return n
    if n == 0:
        return m
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        ai = a[i - 1]
        cur = [i] + [0] * n
        for j in range(1, n + 1):
            cost = 0 if ai == b[j - 1] else 1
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
    n = len(strs[0])  # type: ignore[arg-type]
    return "".join(
        "1" if (sum(1 for s in strs if s[i] == "1") & 1) else "0"  # type: ignore[index]
        for i in range(n)
    )


def first_repeat(keys: List[str]) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    seen: Dict[str, int] = {}
    for t, k in enumerate(keys):
        if k in seen:
            s = seen[k]
            return s, t, t - s
        seen[k] = t
    return None, None, None


def frames_sha256(keys: List[str]) -> str:
    h = hashlib.sha256()
    for k in keys:
        h.update((k + "\n").encode("ascii"))
    return h.hexdigest()


# ---------------------------------------------------------------------------
# E3 step rule (snapshot semantics for y, post-swap semantics for b)
# ---------------------------------------------------------------------------

def step_ring_e3(
    old_ring: List[str], work_ring: List[str], r_idx: int, f_idx: int
) -> Tuple[List[str], int, int]:
    """Advance single ring using E3 rule.

    old_ring: frozen snapshot AFTER intervention, BEFORE junction interface swap.
    work_ring: same ring with interface-processed ant carry bit b at index 0 (if arrived).
    """
    L = len(old_ring)
    d = (f_idx - r_idx - 1) % L
    r_tok = work_ring[r_idx]
    f_tok = work_ring[f_idx]
    r_c, r_b = int(r_tok[1]), int(r_tok[2])
    f_c, f_b = int(f_tok[1]), int(f_tok[2])

    if d >= 2:
        r_tgt = (r_idx + 1) % L
        f_tgt = (f_idx - 1) % L
        assert len({r_idx, f_idx, r_tgt, f_tgt}) == 4
        # x from forward target (ordinary cell); y from behind in PRE-SWAP snapshot!
        x_r = int(old_ring[r_tgt])
        y_r = cell_bit(old_ring[(r_idx - 1) % L])
        x_f = int(old_ring[f_tgt])
        y_f = cell_bit(old_ring[(f_idx + 1) % L])

        surv: List[Optional[str]] = list(old_ring)
        dels = 0
        if r_c < 3:
            w_r = (1 - x_r) ^ (r_b & y_r)
            surv[r_tgt] = f"R{r_c + 1}{r_b}"
            surv[r_idx] = str(w_r)
        else:
            surv[r_tgt] = f"R0{r_b ^ x_r}"
            surv[r_idx] = None
            dels += 1

        if f_c < 3:
            w_f = (1 - x_f) ^ (f_b & y_f)
            surv[f_tgt] = f"F{f_c + 1}{f_b}"
            surv[f_idx] = str(w_f)
        else:
            surv[f_tgt] = f"F0{f_b ^ x_f}"
            surv[f_idx] = None
            dels += 1

        nxt = [tok for tok in surv if tok is not None]
        assert len(nxt) - L == -dels
        validate_ring(nxt)
        return nxt, 0, dels
    else:
        s_r, s_f = BIRTH_TABLE[(r_b, f_b)]
        s_f_rev = (s_f[1], s_f[0])
        surv2 = list(old_ring)
        surv2[r_idx] = f"F{f_c}{f_b}"
        surv2[f_idx] = f"R{r_c}{r_b}"
        if d == 1:
            c_idx = (r_idx + 1) % L
            surv2[c_idx] = str(1 - int(old_ring[c_idx]))
        nxt2: List[str] = []
        for i in range(L):
            if i > 0 and i == r_idx:
                nxt2.extend(s_f_rev)
            nxt2.append(surv2[i])
            if i == f_idx:
                nxt2.extend(s_r)
        if r_idx == 0:
            nxt2.extend(s_f_rev)
        assert len(nxt2) - L == 4
        validate_ring(nxt2)
        return nxt2, 1, 0


def step_state_e3(
    f: int, a: List[str], b: List[str]
) -> Tuple[int, List[str], List[str], Dict[str, object]]:
    ra, fa = validate_ring(a)
    rb, fb = validate_ring(b)
    a_work = list(a)
    b_work = list(b)
    a_arr = is_ant(a[0])
    b_arr = is_ant(b[0])

    if not a_arr and not b_arr:
        side = "none"
        f_next = f
        raw_send: Tuple[Optional[int], Optional[int]] = (None, None)
        recv: Tuple[Optional[int], Optional[int]] = (None, None)
        old_b: Tuple[Optional[int], Optional[int]] = (None, None)
    elif a_arr and not b_arr:
        side = "A"
        oa = int(a[0][2])
        f_next = oa
        a_work[0] = a[0][:2] + str(f)
        raw_send = (f, None)
        recv = (f, None)
        old_b = (oa, None)
    elif (not a_arr) and b_arr:
        side = "B"
        ob = int(b[0][2])
        f_next = ob
        b_work[0] = b[0][:2] + str(f)
        raw_send = (None, f)
        recv = (None, f)
        old_b = (None, ob)
    else:
        side = "AB"
        oa = int(a[0][2])
        ob = int(b[0][2])
        f_next = f
        a_work[0] = a[0][:2] + str(ob)
        b_work[0] = b[0][:2] + str(oa)
        raw_send = (ob, oa)
        recv = (ob, oa)
        old_b = (oa, ob)

    na, ba_born, da_del = step_ring_e3(a, a_work, ra, fa)
    nb, bb_born, db_del = step_ring_e3(b, b_work, rb, fb)
    evt = {
        "side": side,
        "old_f": f,
        "new_f": f_next,
        "raw_send": raw_send,
        "recv": recv,
        "old_b": old_b,
        "born_a": ba_born,
        "del_a": da_del,
        "born_b": bb_born,
        "del_b": db_del,
    }
    return f_next, na, nb, evt


# Independent data-free motion projection step K for KM verification
def step_motion_k(proj: Tuple[str, ...]) -> Tuple[str, ...]:
    L = len(proj)
    r_idx = next(i for i, t in enumerate(proj) if t.startswith("R"))
    f_idx = next(i for i, t in enumerate(proj) if t.startswith("F"))
    d = (f_idx - r_idx - 1) % L
    r_c = int(proj[r_idx][1])
    f_c = int(proj[f_idx][1])
    if d >= 2:
        r_tgt = (r_idx + 1) % L
        f_tgt = (f_idx - 1) % L
        surv: List[Optional[str]] = list(proj)
        if r_c < 3:
            surv[r_tgt] = f"R{r_c + 1}"
            surv[r_idx] = "_"
        else:
            surv[r_tgt] = "R0"
            surv[r_idx] = None
        if f_c < 3:
            surv[f_tgt] = f"F{f_c + 1}"
            surv[f_idx] = "_"
        else:
            surv[f_tgt] = "F0"
            surv[f_idx] = None
        return tuple(tok for tok in surv if tok is not None)
    else:
        surv2 = list(proj)
        surv2[r_idx] = f"F{f_c}"
        surv2[f_idx] = f"R{r_c}"
        nxt: List[str] = []
        for i in range(L):
            if i > 0 and i == r_idx:
                nxt.extend(("_", "_"))
            nxt.append(surv2[i])
            if i == f_idx:
                nxt.extend(("_", "_"))
        if r_idx == 0:
            nxt.extend(("_", "_"))
        return tuple(nxt)


km_stats = {"branches": 0, "frames_checked": 0, "mismatches": 0, "first_mismatch": None}


def evolve_e3(
    f0: int, a0: List[str], b0: List[str], steps: int, enforce_limit: bool = True, branch_label: str = ""
) -> Dict[str, object]:
    validate_ring(a0)
    validate_ring(b0)
    fs = [f0]
    a_states = [list(a0)]
    b_states = [list(b0)]
    keys = [state_key(f0, a0, b0)]
    events: List[Dict[str, object]] = []
    first_md: Optional[int] = 0 if (enforce_limit and len(a0) + len(b0) >= MELTDOWN_LEN) else None

    # KM independent motion tracking from frame-0 projection
    pa = motion_proj(a0)
    pb = motion_proj(b0)
    km_stats["branches"] += 1
    km_stats["frames_checked"] += 1

    cf, ca, cb = f0, list(a0), list(b0)
    if first_md is None:
        for t in range(1, steps + 1):
            nf, na, nb, evt = step_state_e3(cf, ca, cb)
            pa = step_motion_k(pa)
            pb = step_motion_k(pb)
            km_stats["frames_checked"] += 1
            if motion_proj(na) != pa or motion_proj(nb) != pb:
                km_stats["mismatches"] += 1
                if km_stats["first_mismatch"] is None:
                    km_stats["first_mismatch"] = {"branch": branch_label, "t": t}
            fs.append(nf)
            a_states.append(na)
            b_states.append(nb)
            keys.append(state_key(nf, na, nb))
            events.append(evt)
            if enforce_limit and len(na) + len(nb) >= MELTDOWN_LEN:
                first_md = t
                break
            cf, ca, cb = nf, na, nb
    return {
        "fs": fs,
        "a_states": a_states,
        "b_states": b_states,
        "keys": keys,
        "events": events,
        "steps_run": len(keys) - 1,
        "completed": (first_md is None) and (len(keys) == steps + 1),
        "first_meltdown": first_md,
        "peak": max(len(x) + len(y) for x, y in zip(a_states, b_states)),
        "peak_a": max(len(x) for x in a_states),
        "peak_b": max(len(y) for y in b_states),
        "sha256": frames_sha256(keys),
    }


def read_bundle(
    f0: Optional[int], a0: Optional[List[str]], b0: Optional[List[str]], label: str
) -> Dict[str, object]:
    if f0 is None or a0 is None or b0 is None or len(a0) + len(b0) >= MELTDOWN_LEN:
        return {"N": None, "P0": None, "P1": None, "J": None, "md_hits": []}
    md_hits = []
    n_ev = evolve_e3(f0, a0, b0, 31, enforce_limit=True, branch_label=f"{label}/N")
    if n_ev["first_meltdown"] is not None:
        md_hits.append(("N", n_ev["first_meltdown"]))
    n_str = None if (n_ev["first_meltdown"] is not None or n_ev["steps_run"] < 31) else "".join(
        read_frame(ff, aa, bb)
        for ff, aa, bb in zip(n_ev["fs"], n_ev["a_states"], n_ev["b_states"])  # type: ignore[arg-type]
    )

    p0_a = list(a0)
    p0_a[0] = flip_cell(p0_a[0])
    p0_ev = evolve_e3(f0, p0_a, b0, 15, enforce_limit=True, branch_label=f"{label}/P0")
    for t in range(min(16, len(p0_ev["a_states"]))):  # type: ignore[arg-type]
        assert motion_proj(p0_ev["a_states"][t]) == motion_proj(n_ev["a_states"][t])  # type: ignore[index]
        assert motion_proj(p0_ev["b_states"][t]) == motion_proj(n_ev["b_states"][t])  # type: ignore[index]
    if p0_ev["first_meltdown"] is not None:
        md_hits.append(("P0", p0_ev["first_meltdown"]))
    p0_str = None if (p0_ev["first_meltdown"] is not None or p0_ev["steps_run"] < 15) else "".join(
        read_frame(ff, aa, bb)
        for ff, aa, bb in zip(p0_ev["fs"], p0_ev["a_states"], p0_ev["b_states"])  # type: ignore[arg-type]
    )

    p1_b = list(b0)
    p1_b[0] = flip_cell(p1_b[0])
    p1_ev = evolve_e3(f0, a0, p1_b, 15, enforce_limit=True, branch_label=f"{label}/P1")
    for t in range(min(16, len(p1_ev["a_states"]))):  # type: ignore[arg-type]
        assert motion_proj(p1_ev["a_states"][t]) == motion_proj(n_ev["a_states"][t])  # type: ignore[index]
        assert motion_proj(p1_ev["b_states"][t]) == motion_proj(n_ev["b_states"][t])  # type: ignore[index]
    if p1_ev["first_meltdown"] is not None:
        md_hits.append(("P1", p1_ev["first_meltdown"]))
    p1_str = None if (p1_ev["first_meltdown"] is not None or p1_ev["steps_run"] < 15) else "".join(
        read_frame(ff, aa, bb)
        for ff, aa, bb in zip(p1_ev["fs"], p1_ev["a_states"], p1_ev["b_states"])  # type: ignore[arg-type]
    )

    j_str = None if (p0_str is None or p1_str is None) else (p0_str + p1_str)
    return {"N": n_str, "P0": p0_str, "P1": p1_str, "J": j_str, "md_hits": md_hits, "n_ev": n_ev}


def analyze_transfers(events: List[Dict[str, object]]) -> Dict[str, object]:
    last_single: Optional[Tuple[str, int]] = None
    counts = {"first_single": 0, "AA": 0, "BB": 0, "AB": 0, "BA": 0, "AB_both": 0}
    waits: Dict[str, List[int]] = {"AA": [], "BB": [], "AB": [], "BA": []}
    field_changed = {"first_single": 0, "AA": 0, "BB": 0, "AB": 0, "BA": 0, "AB_both": 0}
    raw_send_diff = {"first_single": 0, "AA": 0, "BB": 0, "AB": 0, "BA": 0, "AB_both": 0}
    recv_diff = {"first_single": 0, "AA": 0, "BB": 0, "AB": 0, "BA": 0, "AB_both": 0}
    cross_records: List[Tuple[int, int, str, int]] = []

    for t, e in enumerate(events):
        side = e["side"]
        if side == "none":
            continue
        if side == "AB":
            counts["AB_both"] += 1
            rs0, rs1 = e["raw_send"]  # type: ignore[misc]
            rv0, rv1 = e["recv"]  # type: ignore[misc]
            ob0, ob1 = e["old_b"]  # type: ignore[misc]
            if rs0 != ob0:
                raw_send_diff["AB_both"] += 1
            if rs1 != ob1:
                raw_send_diff["AB_both"] += 1
            if rv0 != ob0:
                recv_diff["AB_both"] += 1
            if rv1 != ob1:
                recv_diff["AB_both"] += 1
        else:
            idx = 0 if side == "A" else 1
            rs = e["raw_send"][idx]  # type: ignore[index]
            rv = e["recv"][idx]  # type: ignore[index]
            ob = e["old_b"][idx]  # type: ignore[index]
            if last_single is None:
                cat = "first_single"
            else:
                prev_side, prev_t = last_single
                cat = f"{prev_side}{side}"
                waits[cat].append(t - prev_t)
                if cat in ("AB", "BA"):
                    cross_records.append((prev_t, t, cat, int(rs)))
            counts[cat] += 1
            if e["new_f"] != e["old_f"]:
                field_changed[cat] += 1
            if rs != ob:
                raw_send_diff[cat] += 1
            if rv != ob:
                recv_diff[cat] += 1
            last_single = (str(side), t)

    return {
        "counts": counts,
        "field_changed": field_changed,
        "raw_send_diff": raw_send_diff,
        "recv_diff": recv_diff,
        "wait_min_max": {k: ([min(v), max(v)] if v else None) for k, v in waits.items()},
        "cross_records": cross_records,
    }


def ring_period(ring_states: List[List[str]], joint_rep: Optional[Tuple[int, int]]) -> Dict[str, object]:
    rkeys = [",".join(r) for r in ring_states]
    fr_s, fr_t, _ = first_repeat(rkeys)
    if joint_rep is not None:
        s, t = joint_rep
        p_joint = t - s
        cycle = rkeys[s:t]
        prov_p = p_joint
        for d in range(1, p_joint + 1):
            if p_joint % d == 0 and all(cycle[i] == cycle[i % d] for i in range(p_joint)):
                prov_p = d
                break
        return {"first_repeat": [fr_s, fr_t] if fr_s is not None else None, "period": prov_p, "proven": True}
    win = rkeys[1024:]
    n = len(win)
    fin_p = None
    for d in range(1, n // 2 + 1):
        if all(win[i] == win[i - d] for i in range(d, n)):
            fin_p = d
            break
    return {"first_repeat": [fr_s, fr_t] if fr_s is not None else None, "period": fin_p, "proven": False}


# ---------------------------------------------------------------------------
# KT paper check (4 branches: h in {0,1}, p in {0,1})
# ---------------------------------------------------------------------------

def run_kt_check(kt_inputs: List[List]) -> Dict[str, object]:
    expected_table = {
        (0, 0): ("111", "010", "101", ["11", "11", "11", "11", "11"]),
        (0, 1): ("101", "111", "010", ["00", "11", "11", "11", "11"]),
        (1, 0): ("111", "010", "101", ["01", "01", "01", "01", "01"]),
        (1, 1): ("010", "111", "010", ["10", "11", "11", "11", "11"]),
    }
    branches = {}
    all_ok = True
    reads_by_row: List[List[str]] = []

    for h in (0, 1):
        base_f, base_a, base_b = kt_inputs[h]
        for p in (0, 1):
            q = 1 - p
            a0 = list(base_a)
            b0 = list(base_b)
            if p == 0:
                a0[0] = flip_cell(a0[0])
            else:
                b0[0] = flip_cell(b0[0])
            ev = evolve_e3(base_f, a0, b0, 4, enforce_limit=False, branch_label=f"KT/h{h}p{p}")
            a_seq, b_seq, c_seq, exp_reads = expected_table[(h, p)]
            # Build expected full states for frames 0..4
            exp_states = [
                state_key(0, [f"R0{q}"] + ["0"] * 8 + ["F00", str(h)], [f"R0{p}"] + ["0"] * 8 + ["F01"]),
                state_key(0, [a_seq[0], f"R1{p}"] + ["0"] * 6 + ["F10", "1", str(h)], [b_seq[0], f"R1{q}"] + ["0"] * 6 + ["F11", c_seq[0]]),
                state_key(0, [a_seq[0], a_seq[1], f"R2{p}"] + ["0"] * 4 + ["F20", "1", "1", str(h)], [b_seq[0], b_seq[1], f"R2{q}"] + ["0"] * 4 + ["F21", c_seq[1], c_seq[0]]),
                state_key(0, [a_seq[0], a_seq[1], a_seq[2], f"R3{p}", "0", "0", "F30", "1", "1", "1", str(h)], [b_seq[0], b_seq[1], b_seq[2], f"R3{q}", "0", "0", "F31", c_seq[2], c_seq[1], c_seq[0]]),
                state_key(0, [a_seq[0], a_seq[1], a_seq[2], f"R0{p}", "F00", "1", "1", "1", str(h)], [b_seq[0], b_seq[1], b_seq[2], f"R0{q}", "F01", c_seq[2], c_seq[1], c_seq[0]]),
            ]
            got_reads = [
                read_frame(ev["fs"][t], ev["a_states"][t], ev["b_states"][t])  # type: ignore[index]
                for t in range(5)
            ]
            reads_by_row.append(got_reads)
            diffs = []
            for t in range(5):
                if ev["keys"][t] != exp_states[t] or got_reads[t] != exp_reads[t]:  # type: ignore[index]
                    diffs.append({"t": t, "got_state": ev["keys"][t], "exp_state": exp_states[t], "got_read": got_reads[t], "exp_read": exp_reads[t]})  # type: ignore[index]
            ok = len(diffs) == 0
            if not ok:
                all_ok = False
            branches[f"h{h}_p{p}"] = {
                "pass": ok,
                "reads": got_reads,
                "diffs": diffs,
                "sha256": ev["sha256"],
            }

    # Check 4-way XOR per frame across table rows (0,0), (0,1), (1,0), (1,1)
    xor_frames = []
    for t in range(5):
        b0 = sum(int(reads_by_row[r][t][0]) for r in range(4)) & 1
        b1 = sum(int(reads_by_row[r][t][1]) for r in range(4)) & 1
        xor_frames.append(f"{b0}{b1}")
    frame1_bit0_seq = "".join(reads_by_row[r][1][0] for r in range(4))
    xor_ok = (xor_frames == ["00", "10", "10", "10", "10"]) and (frame1_bit0_seq == "1101")
    return {
        "pass": all_ok and xor_ok,
        "frame1_bit0_seq": frame1_bit0_seq,
        "xor_frames": xor_frames,
        "branches": branches,
    }


def main() -> None:
    inputs = json.loads((INPUT_DIR / "inputs.json").read_text(encoding="utf-8"))
    with (INPUT_DIR / "cases.csv").open("r", encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    seeds: Dict[str, List] = inputs["seeds"]

    # 1. KT paper check
    kt_res = run_kt_check(inputs["paper"]["KT"])

    # 2. Natural trajectories (16 total)
    nat_evs: Dict[str, Dict[str, object]] = {}
    nat_transfers: Dict[str, Dict[str, object]] = {}
    trajs_summary: List[Dict[str, object]] = []
    nat_md: List[str] = []

    for row in cases:
        if row["kind"] != "natural":
            continue
        sid = row["key"]
        steps = int(row["T"])
        f0, a0, b0 = seeds[sid]
        ev = evolve_e3(f0, a0, b0, steps, enforce_limit=True, branch_label=f"E3/{sid}")
        nat_evs[sid] = ev
        tr = analyze_transfers(ev["events"])  # type: ignore[arg-type]
        nat_transfers[sid] = tr

        s_rep, t_rep, period = first_repeat(ev["keys"])  # type: ignore[arg-type]
        short_p = period is not None and 1 <= period <= 16
        la = [len(x) for x in ev["a_states"]]  # type: ignore[union-attr]
        lb = [len(y) for y in ev["b_states"]]  # type: ignore[union-attr]
        completed = bool(ev["completed"])
        w0_both16 = any(la[t] >= 16 and lb[t] >= 16 for t in range(min(257, len(la))))
        if completed:
            def wstats(ls: List[int], lo: int, hi: int) -> Dict[str, object]:
                return {
                    "pos": any(ls[t + 1] > ls[t] for t in range(lo, hi)),
                    "neg": any(ls[t + 1] < ls[t] for t in range(lo, hi)),
                    "band": sum(1 for t in range(lo, hi) if 16 <= ls[t] <= 64),
                    "total": sum(ls[t] for t in range(lo, hi)),
                }
            wa1, wa2 = wstats(la, 1024, 1536), wstats(la, 1536, 2048)
            wb1, wb2 = wstats(lb, 1024, 1536), wstats(lb, 1536, 2048)
            g2_pass = (
                w0_both16
                and all(w["pos"] and w["neg"] and w["band"] >= 256 for w in (wa1, wa2, wb1, wb2))  # type: ignore[operator]
                and abs(wa1["total"] - wa2["total"]) <= 2048  # type: ignore[operator]
                and abs(wb1["total"] - wb2["total"]) <= 2048  # type: ignore[operator]
                and (not short_p)
            )
        else:
            wa1 = wa2 = wb1 = wb2 = None
            g2_pass = False

        if ev["first_meltdown"] is not None:
            nat_md.append(sid)

        joint_rep = (s_rep, t_rep) if s_rep is not None else None
        rp_a = ring_period(ev["a_states"], joint_rep)  # type: ignore[arg-type]
        rp_b = ring_period(ev["b_states"], joint_rep)  # type: ignore[arg-type]

        trajs_summary.append({
            "seed": sid,
            "end": ev["steps_run"],
            "completed": completed,
            "peak": ev["peak"],
            "peak_a": ev["peak_a"],
            "peak_b": ev["peak_b"],
            "repeat": [s_rep, t_rep] if s_rep is not None else None,
            "period": period,
            "short_period": short_p,
            "ring_a_period": rp_a,
            "ring_b_period": rp_b,
            "first_meltdown": ev["first_meltdown"],
            "transfers": {k: v for k, v in tr.items() if k != "cross_records"},
            "w0_both16": w0_both16,
            "wa1": wa1, "wa2": wa2, "wb1": wb1, "wb2": wb2,
            "gate2_pass": g2_pass,
            "sha256": ev["sha256"],
        })

    # Verify same-group history pairs have identical motion projections
    groups = ["I-00", "I-01", "I-10", "I-11", "II-00", "II-01", "II-10", "II-11"]
    for g in groups:
        e0, e1 = nat_evs[f"{g}-0"], nat_evs[f"{g}-1"]
        for t in range(len(e0["a_states"])):  # type: ignore[arg-type]
            assert motion_proj(e0["a_states"][t]) == motion_proj(e1["a_states"][t])  # type: ignore[index]
            assert motion_proj(e0["b_states"][t]) == motion_proj(e1["b_states"][t])  # type: ignore[index]

    # 3. Sample tasks (clean, flip, cut)
    der_md: List[Dict[str, object]] = []
    bundles: Dict[Tuple[str, int, str], Dict[str, object]] = {}
    arm_meta: Dict[Tuple[str, int, str], Dict[str, object]] = {}
    readings_rows: List[Dict[str, object]] = []

    for row in cases:
        if row["kind"] != "sample":
            continue
        sid = row["key"]
        t_read = int(row["T"])
        group = sid.rsplit("-", 1)[0]
        h = int(sid.rsplit("-", 1)[1])

        ev = nat_evs[sid]
        fs: List[int] = ev["fs"]  # type: ignore[assignment]
        a_list: List[List[str]] = ev["a_states"]  # type: ignore[assignment]
        b_list: List[List[str]] = ev["b_states"]  # type: ignore[assignment]

        cf, ca, cb_s = fs[t_read], a_list[t_read], b_list[t_read]
        cb = read_bundle(cf, ca, cb_s, f"E3/{sid}/{t_read}/clean")
        for tag, fr in cb["md_hits"]:  # type: ignore[union-attr]
            der_md.append({"seed": sid, "T": t_read, "branch": f"clean_{tag}", "frame": fr})
        bundles[(sid, t_read, "clean")] = cb
        readings_rows.append({
            "group": group, "seed": sid, "T": t_read, "history": h, "arm": "clean",
            "state": state_key(cf, ca, cb_s),
            "N": cb["N"] or "", "P0": cb["P0"] or "", "P1": cb["P1"] or "", "J": cb["J"] or "",
            "reason": "" if cb["N"] is not None and cb["J"] is not None else "meltdown",
        })

        src_idx = t_read - 64
        sf, sa, sb = fs[src_idx], a_list[src_idx], b_list[src_idx]
        L = len(sa)
        j = 4 % L
        tgt_ok = (min(j, L - j) == 4) and (not is_ant(sa[j]))
        for arm_name in ("flip", "cut"):
            if not tgt_ok:
                bundles[(sid, t_read, arm_name)] = {"N": None, "P0": None, "P1": None, "J": None}
                arm_meta[(sid, t_read, arm_name)] = {
                    "target_ok": False, "reason": "no_target",
                    "edit16": None, "edit64": None, "f_diff16": None, "f_diff64": None,
                    "edit_ok": False,
                    "field_diff_frames": None, "first_field_diff": None,
                    "first_b_data_diff": None, "first_b_read_diff": None,
                }
                readings_rows.append({
                    "group": group, "seed": sid, "T": t_read, "history": h, "arm": arm_name,
                    "state": "", "N": "", "P0": "", "P1": "", "J": "", "reason": "no_target",
                })
                continue

            da0 = list(sa)
            if arm_name == "flip":
                da0[j] = flip_cell(da0[j])
            else:
                del da0[j]
            d_ev = evolve_e3(sf, da0, list(sb), 64, enforce_limit=True, branch_label=f"E3/{sid}/{t_read}/{arm_name}")
            if d_ev["first_meltdown"] is not None:
                der_md.append({"seed": sid, "T": t_read, "branch": f"{arm_name}_0_64", "frame": d_ev["first_meltdown"]})

            dfs: List[int] = d_ev["fs"]  # type: ignore[assignment]
            da_states: List[List[str]] = d_ev["a_states"]  # type: ignore[assignment]
            db_states: List[List[str]] = d_ev["b_states"]  # type: ignore[assignment]

            field_diff_frames = 0
            first_field_diff = None
            first_b_data_diff = None
            first_b_read_diff = None
            for rel in range(len(db_states)):
                ni = src_idx + rel
                assert motion_proj(db_states[rel]) == motion_proj(b_list[ni])
                if arm_name == "flip":
                    assert motion_proj(da_states[rel]) == motion_proj(a_list[ni])
                if dfs[rel] != fs[ni]:
                    field_diff_frames += 1
                    if first_field_diff is None:
                        first_field_diff = rel
                if first_b_data_diff is None and ring_data_seq(db_states[rel]) != ring_data_seq(b_list[ni]):
                    first_b_data_diff = rel
                if first_b_read_diff is None and (cell_bit(db_states[rel][0]) ^ cell_bit(db_states[rel][-1])) != (cell_bit(b_list[ni][0]) ^ cell_bit(b_list[ni][-1])):
                    first_b_read_diff = rel

            def e_edit(rel: int) -> Tuple[Optional[List[int]], Optional[bool]]:
                ni = src_idx + rel
                if rel >= len(da_states) or ni >= len(a_list):
                    return None, None
                if len(da_states[rel]) + len(db_states[rel]) >= MELTDOWN_LEN:
                    return None, None
                num = levenshtein_seq(da_states[rel], a_list[ni]) + levenshtein_seq(db_states[rel], b_list[ni])
                den = max(len(da_states[rel]), len(a_list[ni])) + max(len(db_states[rel]), len(b_list[ni]))
                return [num, den], (dfs[rel] != fs[ni])

            e16, fd16 = e_edit(16)
            e64, fd64 = e_edit(64)
            edit_ok = (e16 is not None and e64 is not None and 2 * e16[0] <= e16[1] and 2 * e64[0] <= e64[1])

            df_t, da_t, db_t = dfs[64], da_states[64], db_states[64]
            rb = read_bundle(df_t, da_t, db_t, f"E3/{sid}/{t_read}/{arm_name}")
            if rb["N"] is not None and cb["N"] is not None:
                dn_ev, cn_ev = rb["n_ev"], cb["n_ev"]
                for rel in range(32):
                    assert motion_proj(dn_ev["b_states"][rel]) == motion_proj(cn_ev["b_states"][rel])  # type: ignore[index]
                    if arm_name == "flip":
                        assert motion_proj(dn_ev["a_states"][rel]) == motion_proj(cn_ev["a_states"][rel])  # type: ignore[index]

            for tag, fr in rb["md_hits"]:  # type: ignore[union-attr]
                der_md.append({"seed": sid, "T": t_read, "branch": f"{arm_name}_{tag}", "frame": fr})
            bundles[(sid, t_read, arm_name)] = rb
            arm_meta[(sid, t_read, arm_name)] = {
                "target_ok": True, "target": j, "reason": "ok",
                "edit16": e16, "edit64": e64, "f_diff16": fd16, "f_diff64": fd64,
                "edit_ok": edit_ok,
                "field_diff_frames": field_diff_frames,
                "first_field_diff": first_field_diff,
                "first_b_data_diff": first_b_data_diff,
                "first_b_read_diff": first_b_read_diff,
            }
            readings_rows.append({
                "group": group, "seed": sid, "T": t_read, "history": h, "arm": arm_name,
                "state": state_key(df_t, da_t, db_t),
                "N": rb["N"] or "", "P0": rb["P0"] or "", "P1": rb["P1"] or "", "J": rb["J"] or "",
                "reason": "" if rb["N"] is not None and rb["J"] is not None else "meltdown",
            })

    # 4. Gates, paired cross-ring history diffs, rescue strata
    traj_by_seed = {r["seed"]: r for r in trajs_summary}
    g2_s, g3_s, g4_s, cut_g4_s = [], [], [], []
    g2_c, g3_c, g4_c = [], [], []
    diagnostics: Dict[str, object] = {}
    rescue_summary: Dict[str, Dict[str, int]] = {}
    paired_cross = {"AB_pairs": 0, "AB_diff": 0, "BA_pairs": 0, "BA_diff": 0}

    for g in groups:
        s0, s1 = f"{g}-0", f"{g}-1"
        cr0 = {(pt, rt, dr): bit for pt, rt, dr, bit in nat_transfers[s0]["cross_records"]}  # type: ignore[misc]
        cr1 = {(pt, rt, dr): bit for pt, rt, dr, bit in nat_transfers[s1]["cross_records"]}  # type: ignore[misc]
        for k in sorted(set(cr0.keys()) & set(cr1.keys())):
            dr = k[2]
            paired_cross[f"{dr}_pairs"] += 1
            if cr0[k] != cr1[k]:
                paired_cross[f"{dr}_diff"] += 1

        g2 = bool(traj_by_seed[s0]["gate2_pass"] and traj_by_seed[s1]["gate2_pass"])
        g3_t = {}
        g4_t = {}
        cut_t_pass = True
        for t_read in (256, 1024):
            e0, e1 = nat_evs[s0], nat_evs[s1]
            st_diff = e0["keys"][t_read] != e1["keys"][t_read]  # type: ignore[index]
            only_f_diff = (e0["a_states"][t_read] == e1["a_states"][t_read]) and (e0["b_states"][t_read] == e1["b_states"][t_read]) and (e0["fs"][t_read] != e1["fs"][t_read])  # type: ignore[index]
            c0, c1 = bundles[(s0, t_read, "clean")], bundles[(s1, t_read, "clean")]
            n_diff = c0["N"] != c1["N"]
            j_diff = c0["J"] != c1["J"]
            ix = xor_bits(c0["P0"], c0["P1"], c1["P0"], c1["P1"])  # type: ignore[arg-type]
            ix_w = ix.count("1") if ix is not None else 0
            g3_t[str(t_read)] = {
                "pass": bool(st_diff and n_diff and j_diff and ix_w > 0),
                "state_diff": st_diff, "only_field_diff": only_f_diff,
                "N_diff": n_diff, "J_diff": j_diff, "inter_weight": ix_w,
            }

            h_diag = {}
            fam = g.split("-")[0]
            for h, sid in ((0, s0), (1, s1)):
                own = c0 if h == 0 else c1
                oth = c1 if h == 0 else c0
                h_arms = {}
                for arm_name in ("flip", "cut"):
                    ab = bundles[(sid, t_read, arm_name)]
                    meta = arm_meta[(sid, t_read, arm_name)]
                    scores = {}
                    for road in ("N", "J"):
                        s_dmg, s_own, s_oth = ab[road], own[road], oth[road]
                        d_own = hamming(s_dmg, s_own)  # type: ignore[arg-type]
                        d_oth = hamming(s_dmg, s_oth)  # type: ignore[arg-type]
                        da_own = hamming(s_dmg[::2], s_own[::2]) if (s_dmg and s_own) else None  # type: ignore[index]
                        da_oth = hamming(s_dmg[::2], s_oth[::2]) if (s_dmg and s_oth) else None  # type: ignore[index]
                        valid = d_own is not None and d_oth is not None
                        hit = valid and (d_own <= 16) and (d_own < d_oth)  # type: ignore[operator]
                        rescue = valid and (da_own >= da_oth) and hit  # type: ignore[operator]
                        rescue_nn = valid and (da_own >= da_oth) and (d_own < d_oth)  # type: ignore[operator]
                        scores[road] = {"dist": [d_own, d_oth], "left": [da_own, da_oth], "hit": hit, "rescue": rescue, "rescue_nn": rescue_nn}
                        ck = f"{fam}|{arm_name}|{t_read}|{road}"
                        rec = rescue_summary.setdefault(ck, {"fixed": 0, "valid": 0, "win": 0, "rescue": 0, "NNrescue": 0, "exact": 0, "tie": 0, "far": 0, "over": 0})
                        rec["fixed"] += 1
                        if valid:
                            rec["valid"] += 1
                            if d_own == 0:
                                rec["exact"] += 1
                            if d_own == d_oth:
                                rec["tie"] += 1
                            elif d_own > d_oth:  # type: ignore[operator]
                                rec["far"] += 1
                            elif d_own > 16:  # type: ignore[operator]
                                rec["over"] += 1
                            if hit:
                                rec["win"] += 1
                            if rescue:
                                rec["rescue"] += 1
                            if rescue_nn:
                                rec["NNrescue"] += 1
                    passed = bool(scores["N"]["hit"] and scores["J"]["hit"] and meta["edit_ok"])
                    h_arms[arm_name] = {"scores": scores, **meta, "passed": passed}
                h_diag[str(h)] = h_arms
            g4_t[str(t_read)] = {
                "pass": bool(h_diag["0"]["flip"]["passed"] and h_diag["1"]["flip"]["passed"]),
                "cut_pass": bool(h_diag["0"]["cut"]["passed"] and h_diag["1"]["cut"]["passed"]),
                "histories": h_diag,
            }
            if not g4_t[str(t_read)]["cut_pass"]:
                cut_t_pass = False

        g3 = g3_t["256"]["pass"] and g3_t["1024"]["pass"]
        g4 = g4_t["256"]["pass"] and g4_t["1024"]["pass"]
        if g2:
            g2_s.append(g)
            g2_c.append(g)
        if g3:
            g3_s.append(g)
            if g2:
                g3_c.append(g)
        if g4:
            g4_s.append(g)
            if g2 and g3:
                g4_c.append(g)
        if cut_t_pass:
            cut_g4_s.append(g)
        diagnostics[g] = {"gate2": g2, "gate3": g3, "gate3_by_t": g3_t, "gate4": g4, "gate4_by_t": g4_t}

    safe = (len(nat_md) == 0) and (len(der_md) == 0)
    passed = safe and len(g2_c) >= 2 and len(g3_c) >= 2 and len(g4_c) >= 2
    summary = {
        "E3": {
            "decision": "PASS" if passed else "FAIL",
            "safe": safe,
            "natural_limit": nat_md,
            "derived_limit": der_md,
            "single": {"G2": g2_s, "G3": g3_s, "G4": g4_s, "cut": cut_g4_s},
            "cumulative": {"G2": g2_c, "G3": g3_c, "G4": g4_c},
            "paired_cross_history": paired_cross,
            "rescue_summary": rescue_summary,
        },
        "paper": {"KT": kt_res, "KM": km_stats},
    }

    (BASE_DIR / "blind_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (BASE_DIR / "blind_diagnostics.json").write_text(json.dumps(diagnostics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (BASE_DIR / "blind_trajectories_summary.json").write_text(json.dumps(trajs_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (BASE_DIR / "blind_readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["group", "seed", "T", "history", "arm", "state", "N", "P0", "P1", "J", "reason"])
        w.writeheader()
        for r in readings_rows:
            w.writerow(r)

    print(f"KT: pass={kt_res['pass']} frame1_bit0={kt_res['frame1_bit0_seq']} xor={kt_res['xor_frames']}")
    print(f"KM: branches={km_stats['branches']} frames={km_stats['frames_checked']} mismatches={km_stats['mismatches']}")
    print(f"E3: {summary['E3']['decision']} | safe={safe} | single={summary['E3']['single']} | cum={summary['E3']['cumulative']}")
    print(f"paired_cross: {paired_cross}")
    print(f"Trajectories: {len(trajs_summary)} | Readings: {len(readings_rows)}")


if __name__ == "__main__":
    main()
