#!/usr/bin/env python3
"""Independent blind-room implementation for Round 17 (Stage 4 E2 + E2-M Scout).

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

# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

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
# E2 / E2-M core rules
# ---------------------------------------------------------------------------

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


def step_ring(ring: List[str], r_idx: int, f_idx: int) -> Tuple[List[str], int, int]:
    L = len(ring)
    d = (f_idx - r_idx - 1) % L
    r_tok = ring[r_idx]
    f_tok = ring[f_idx]
    r_c, r_b = int(r_tok[1]), int(r_tok[2])
    f_c, f_b = int(f_tok[1]), int(f_tok[2])

    if d >= 2:
        r_tgt = (r_idx + 1) % L
        f_tgt = (f_idx - 1) % L
        assert len({r_idx, f_idx, r_tgt, f_tgt}) == 4
        x = int(ring[r_tgt])
        y = int(ring[f_tgt])
        surv: List[Optional[str]] = list(ring)
        dels = 0
        if r_c < 3:
            surv[r_tgt] = f"R{r_c + 1}{r_b}"
            surv[r_idx] = str(1 - x)
        else:
            surv[r_tgt] = f"R0{r_b ^ x}"
            surv[r_idx] = None
            dels += 1
        if f_c < 3:
            surv[f_tgt] = f"F{f_c + 1}{f_b}"
            surv[f_idx] = str(1 - y)
        else:
            surv[f_tgt] = f"F0{f_b ^ y}"
            surv[f_idx] = None
            dels += 1
        nxt = [tok for tok in surv if tok is not None]
        assert len(nxt) - L == -dels
        validate_ring(nxt)
        return nxt, 0, dels
    else:
        s_r, s_f = BIRTH_TABLE[(r_b, f_b)]
        s_f_rev = (s_f[1], s_f[0])
        surv2 = list(ring)
        surv2[r_idx] = f"F{f_c}{f_b}"
        surv2[f_idx] = f"R{r_c}{r_b}"
        if d == 1:
            c_idx = (r_idx + 1) % L
            surv2[c_idx] = str(1 - int(ring[c_idx]))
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


def step_state(
    f: int, a: List[str], b: List[str], mu: int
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
        a_in = f
        f_next = oa
        a_work[0] = a[0][:2] + str(a_in)
        raw_send = (f, None)
        recv = (a_in, None)
        old_b = (oa, None)
    elif (not a_arr) and b_arr:
        side = "B"
        ob = int(b[0][2])
        b_in = f ^ mu
        f_next = ob
        b_work[0] = b[0][:2] + str(b_in)
        raw_send = (None, f)
        recv = (None, b_in)
        old_b = (None, ob)
    else:
        side = "AB"
        oa = int(a[0][2])
        ob = int(b[0][2])
        a_in = ob
        b_in = oa ^ mu
        f_next = f
        a_work[0] = a[0][:2] + str(a_in)
        b_work[0] = b[0][:2] + str(b_in)
        raw_send = (ob, oa)
        recv = (a_in, b_in)
        old_b = (oa, ob)

    na, ba_born, da_del = step_ring(a_work, ra, fa)
    nb, bb_born, db_del = step_ring(b_work, rb, fb)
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


def evolve(
    f0: int, a0: List[str], b0: List[str], mu: int, steps: int, enforce_limit: bool = True
) -> Dict[str, object]:
    validate_ring(a0)
    validate_ring(b0)
    fs = [f0]
    a_states = [list(a0)]
    b_states = [list(b0)]
    keys = [state_key(f0, a0, b0)]
    events: List[Dict[str, object]] = []
    first_md: Optional[int] = 0 if (enforce_limit and len(a0) + len(b0) >= MELTDOWN_LEN) else None
    cf, ca, cb = f0, list(a0), list(b0)
    if first_md is None:
        for t in range(1, steps + 1):
            nf, na, nb, evt = step_state(cf, ca, cb, mu)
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
    f0: Optional[int], a0: Optional[List[str]], b0: Optional[List[str]], mu: int
) -> Dict[str, object]:
    if f0 is None or a0 is None or b0 is None or len(a0) + len(b0) >= MELTDOWN_LEN:
        return {"N": None, "P0": None, "P1": None, "J": None, "md_hits": []}
    md_hits = []
    n_ev = evolve(f0, a0, b0, mu, 31, enforce_limit=True)
    if n_ev["first_meltdown"] is not None:
        md_hits.append(("N", n_ev["first_meltdown"]))
    n_str = (
        None
        if (n_ev["first_meltdown"] is not None or n_ev["steps_run"] < 31)
        else "".join(
            read_frame(ff, aa, bb)
            for ff, aa, bb in zip(n_ev["fs"], n_ev["a_states"], n_ev["b_states"])  # type: ignore[arg-type]
        )
    )

    p0_a = list(a0)
    p0_a[0] = flip_cell(p0_a[0])
    p0_ev = evolve(f0, p0_a, b0, mu, 15, enforce_limit=True)
    for t in range(min(16, len(p0_ev["a_states"]))):  # type: ignore[arg-type]
        assert motion_proj(p0_ev["a_states"][t]) == motion_proj(n_ev["a_states"][t])  # type: ignore[index]
        assert motion_proj(p0_ev["b_states"][t]) == motion_proj(n_ev["b_states"][t])  # type: ignore[index]
    if p0_ev["first_meltdown"] is not None:
        md_hits.append(("P0", p0_ev["first_meltdown"]))
    p0_str = (
        None
        if (p0_ev["first_meltdown"] is not None or p0_ev["steps_run"] < 15)
        else "".join(
            read_frame(ff, aa, bb)
            for ff, aa, bb in zip(p0_ev["fs"], p0_ev["a_states"], p0_ev["b_states"])  # type: ignore[arg-type]
        )
    )

    p1_b = list(b0)
    p1_b[0] = flip_cell(p1_b[0])
    p1_ev = evolve(f0, a0, p1_b, mu, 15, enforce_limit=True)
    for t in range(min(16, len(p1_ev["a_states"]))):  # type: ignore[arg-type]
        assert motion_proj(p1_ev["a_states"][t]) == motion_proj(n_ev["a_states"][t])  # type: ignore[index]
        assert motion_proj(p1_ev["b_states"][t]) == motion_proj(n_ev["b_states"][t])  # type: ignore[index]
    if p1_ev["first_meltdown"] is not None:
        md_hits.append(("P1", p1_ev["first_meltdown"]))
    p1_str = (
        None
        if (p1_ev["first_meltdown"] is not None or p1_ev["steps_run"] < 15)
        else "".join(
            read_frame(ff, aa, bb)
            for ff, aa, bb in zip(p1_ev["fs"], p1_ev["a_states"], p1_ev["b_states"])  # type: ignore[arg-type]
        )
    )

    j_str = None if (p0_str is None or p1_str is None) else (p0_str + p1_str)
    return {"N": n_str, "P0": p0_str, "P1": p1_str, "J": j_str, "md_hits": md_hits, "n_ev": n_ev}


def analyze_transfers(events: List[Dict[str, object]]) -> Dict[str, object]:
    last_single: Optional[Tuple[str, int]] = None
    counts = {"first_single": 0, "AA": 0, "BB": 0, "AB": 0, "BA": 0, "AB_both": 0}
    waits: Dict[str, List[int]] = {"AA": [], "BB": [], "AB": [], "BA": []}
    field_changed: Dict[str, int] = {"first_single": 0, "AA": 0, "BB": 0, "AB": 0, "BA": 0, "AB_both": 0}
    raw_send_diff: Dict[str, int] = {"first_single": 0, "AA": 0, "BB": 0, "AB": 0, "BA": 0, "AB_both": 0}
    recv_diff: Dict[str, int] = {"first_single": 0, "AA": 0, "BB": 0, "AB": 0, "BA": 0, "AB_both": 0}
    cross_records: List[Tuple[int, int, str, int]] = []  # (prev_t, read_t, dir, raw_send_bit)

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
    fr_s, fr_t, fr_p = first_repeat(rkeys)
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
    # Finite window 1024..2048 at least 2 full cycles
    win = rkeys[1024:]
    n = len(win)
    fin_p = None
    for d in range(1, n // 2 + 1):
        if all(win[i] == win[i - d] for i in range(d, n)):
            fin_p = d
            break
    return {"first_repeat": [fr_s, fr_t] if fr_s is not None else None, "period": fin_p, "proven": False}


# ---------------------------------------------------------------------------
# Paper checks (K8, KX, KF, KS)
# ---------------------------------------------------------------------------

def build_sparse_ring(length: int, spec: Dict[str, str]) -> List[str]:
    ring = ["0"] * length
    for k, v in spec.items():
        ring[int(k)] = v
    return ring


def run_paper_checks(paper_spec: Dict) -> Dict[str, object]:
    out: Dict[str, object] = {}

    # K8 (E2 only, steps=8)
    f0, a0, b0 = paper_spec["K8"]
    k8_ev = evolve(f0, a0, b0, mu=0, steps=8, enforce_limit=False)
    k8_table = [
        "0|R01,0,0,F00|0,F00,R00,0",
        "1|1,R10,F10,1|F10,1,1,R10",
        "0|1,0,0,F10,R10,1,0,1|R10,0,1,1,1,0,0,F11",
        "0|1,0,F20,1,0,R20,0,1|1,R20,1,1,1,0,F21,1",
        "0|1,F30,1,1,0,1,R30,1|1,0,R30,1,1,F31,1,1",
        "0|F01,1,1,0,1,R01|1,0,R01,F00,1,1",
        "1|R01,0,0,1,1,0,1,0,1,F00|1,0,0,1,F00,R01,0,0,1,1",
        "1|1,R11,0,1,1,0,1,0,F11,0|1,0,0,F10,0,1,R11,0,1,1",
        "1|1,1,R21,1,1,0,1,F21,1,0|1,0,F20,1,0,1,1,R21,1",
    ]
    k8_diffs = []
    for t in range(9):
        if k8_ev["keys"][t] != k8_table[t]:  # type: ignore[index]
            k8_diffs.append({"t": t, "computed": k8_ev["keys"][t], "paper": k8_table[t]})  # type: ignore[index]
    out["K8"] = {
        "E2": {
            "pass": len(k8_diffs) == 0,
            "first_diff": k8_diffs[0] if k8_diffs else None,
            "diffs": k8_diffs,
            "computed_keys": k8_ev["keys"],
            "sha256": k8_ev["sha256"],
        }
    }

    # KX (both variants, steps=1)
    kx_res = {}
    for vname, mu in (("E2", 0), ("E2-M", 1)):
        bits4 = []
        for h in (0, 1):
            hf, ha, hb = paper_spec["KX"][h]
            # P0: flip A[0]
            p0_a = list(ha)
            p0_a[0] = flip_cell(p0_a[0])
            ev0 = evolve(hf, p0_a, hb, mu=mu, steps=1, enforce_limit=False)
            b0_ch = int(read_frame(ev0["fs"][1], ev0["a_states"][1], ev0["b_states"][1])[0])  # type: ignore[index]
            # P1: flip B[0]
            p1_b = list(hb)
            p1_b[0] = flip_cell(p1_b[0])
            ev1 = evolve(hf, ha, p1_b, mu=mu, steps=1, enforce_limit=False)
            b1_ch = int(read_frame(ev1["fs"][1], ev1["a_states"][1], ev1["b_states"][1])[0])  # type: ignore[index]
            bits4.extend([b0_ch, b1_ch])
        xor_val = bits4[0] ^ bits4[1] ^ bits4[2] ^ bits4[3]
        kx_res[vname] = {"pass": xor_val == 1, "bits": bits4, "xor": xor_val}
    out["KX"] = kx_res

    # KF (both variants, steps=8)
    kf_spec = paper_spec["KF"]
    kf_a0 = build_sparse_ring(kf_spec["length"], kf_spec["A"])
    kf_b0 = build_sparse_ring(kf_spec["length"], kf_spec["B"])
    kf_a1 = list(kf_a0)
    kf_a1[kf_spec["flip"]] = flip_cell(kf_a1[kf_spec["flip"]])
    kf_res = {}
    for vname, mu in (("E2", 0), ("E2-M", 1)):
        e0 = evolve(kf_spec["field"], kf_a0, kf_b0, mu=mu, steps=8, enforce_limit=False)
        e1 = evolve(kf_spec["field"], kf_a1, kf_b0, mu=mu, steps=8, enforce_limit=False)
        f_diff_at_6 = e0["fs"][6] != e1["fs"][6]  # type: ignore[index]
        # step 5 writes field diff; step 7 B receives diff; frame 8 B has 3 data diffs
        b_diffs_8 = sum(
            1 for x, y in zip(ring_data_seq(e0["b_states"][8]), ring_data_seq(e1["b_states"][8])) if x != y  # type: ignore[index]
        )
        ok = (
            e0["events"][5]["side"] == "A"  # type: ignore[index]
            and f_diff_at_6
            and e0["events"][7]["side"] == "B"  # type: ignore[index]
            and b_diffs_8 == 3
        )
        kf_res[vname] = {
            "pass": ok,
            "step5_side": e0["events"][5]["side"],  # type: ignore[index]
            "f_diff_at_6": f_diff_at_6,
            "step7_side": e0["events"][7]["side"],  # type: ignore[index]
            "b_diffs_at_8": b_diffs_8,
            "sha256_base": e0["sha256"],
            "sha256_flip": e1["sha256"],
        }
    out["KF"] = kf_res

    # KS (both variants, steps=95)
    ks_spec = paper_spec["KS"]
    ks_a0 = build_sparse_ring(ks_spec["length"], ks_spec["A"])
    ks_b0 = build_sparse_ring(ks_spec["length"], ks_spec["B"])
    ks_a1 = list(ks_a0)
    ks_a1[ks_spec["flip"]] = flip_cell(ks_a1[ks_spec["flip"]])
    ks_res = {}
    for vname, mu in (("E2", 0), ("E2-M", 1)):
        e0 = evolve(ks_spec["field"], ks_a0, ks_b0, mu=mu, steps=95, enforce_limit=False)
        e1 = evolve(ks_spec["field"], ks_a1, ks_b0, mu=mu, steps=95, enforce_limit=False)
        hold_6_84 = all(e0["fs"][t] != e1["fs"][t] for t in range(6, 85))  # type: ignore[index]
        n0 = "".join(read_frame(e0["fs"][t], e0["a_states"][t], e0["b_states"][t]) for t in range(64, 96))  # type: ignore[index]
        n1 = "".join(read_frame(e1["fs"][t], e1["a_states"][t], e1["b_states"][t]) for t in range(64, 96))  # type: ignore[index]
        dist = hamming(n0, n1)
        ok = (
            e0["events"][5]["side"] == "A"  # type: ignore[index]
            and hold_6_84
            and e0["events"][84]["side"] == "B"  # type: ignore[index]
            and dist is not None and dist >= 21
        )
        ks_res[vname] = {
            "pass": ok,
            "hold_6_84": hold_6_84,
            "step84_side": e0["events"][84]["side"],  # type: ignore[index]
            "N_64_95_hamming": dist,
            "sha256_base": e0["sha256"],
            "sha256_flip": e1["sha256"],
        }
    out["KS"] = ks_res

    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    inputs = json.loads((INPUT_DIR / "inputs.json").read_text(encoding="utf-8"))
    with (INPUT_DIR / "cases.csv").open("r", encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    variants: Dict[str, int] = inputs["variants"]
    seeds: Dict[str, List] = inputs["seeds"]

    # 1. Paper checks
    paper_checks = run_paper_checks(inputs["paper"])

    # 2. Natural trajectories (32 total)
    nat_evs: Dict[Tuple[str, str], Dict[str, object]] = {}
    nat_transfers: Dict[Tuple[str, str], Dict[str, object]] = {}
    trajs_summary: List[Dict[str, object]] = []
    nat_md: Dict[str, List[str]] = {v: [] for v in variants}

    for row in cases:
        if row["kind"] != "natural":
            continue
        vname = row["variant"]
        sid = row["key"]
        steps = int(row["T"])
        mu = variants[vname]
        f0, a0, b0 = seeds[sid]
        ev = evolve(f0, a0, b0, mu=mu, steps=steps, enforce_limit=True)
        nat_evs[(vname, sid)] = ev
        tr = analyze_transfers(ev["events"])  # type: ignore[arg-type]
        nat_transfers[(vname, sid)] = tr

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
            nat_md[vname].append(sid)

        joint_rep = (s_rep, t_rep) if s_rep is not None else None
        rp_a = ring_period(ev["a_states"], joint_rep)  # type: ignore[arg-type]
        rp_b = ring_period(ev["b_states"], joint_rep)  # type: ignore[arg-type]

        trajs_summary.append({
            "variant": vname,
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

    # Verify E2 vs E2-M identical motion projection for every seed
    for sid in seeds:
        e0 = nat_evs[("E2", sid)]
        e1 = nat_evs[("E2-M", sid)]
        assert len(e0["a_states"]) == len(e1["a_states"])  # type: ignore[arg-type]
        for t in range(len(e0["a_states"])):  # type: ignore[arg-type]
            assert motion_proj(e0["a_states"][t]) == motion_proj(e1["a_states"][t])  # type: ignore[index]
            assert motion_proj(e0["b_states"][t]) == motion_proj(e1["b_states"][t])  # type: ignore[index]

    # 3. Sample tasks (clean, flip, cut)
    der_md: Dict[str, List[Dict[str, object]]] = {v: [] for v in variants}
    bundles: Dict[Tuple[str, str, int, str], Dict[str, object]] = {}
    arm_meta: Dict[Tuple[str, str, int, str], Dict[str, object]] = {}
    readings_rows: List[Dict[str, object]] = []

    for row in cases:
        if row["kind"] != "sample":
            continue
        vname = row["variant"]
        sid = row["key"]
        t_read = int(row["T"])
        mu = variants[vname]
        group = sid.rsplit("-", 1)[0]
        h = int(sid.rsplit("-", 1)[1])

        ev = nat_evs[(vname, sid)]
        fs: List[int] = ev["fs"]  # type: ignore[assignment]
        a_list: List[List[str]] = ev["a_states"]  # type: ignore[assignment]
        b_list: List[List[str]] = ev["b_states"]  # type: ignore[assignment]

        # clean
        cf = fs[t_read] if t_read < len(fs) else None
        ca = a_list[t_read] if t_read < len(a_list) else None
        cb_s = b_list[t_read] if t_read < len(b_list) else None
        cb = read_bundle(cf, ca, cb_s, mu)
        for tag, fr in cb["md_hits"]:  # type: ignore[union-attr]
            der_md[vname].append({"seed": sid, "T": t_read, "branch": f"clean_{tag}", "frame": fr})
        bundles[(vname, sid, t_read, "clean")] = cb
        readings_rows.append({
            "variant": vname, "group": group, "seed": sid, "T": t_read, "history": h, "arm": "clean",
            "state": state_key(cf, ca, cb_s) if cf is not None and ca is not None and cb_s is not None else "",
            "N": cb["N"] or "", "P0": cb["P0"] or "", "P1": cb["P1"] or "", "J": cb["J"] or "",
            "reason": "" if cb["N"] is not None and cb["J"] is not None else "meltdown",
        })

        # flip & cut from T-64
        src_idx = t_read - 64
        sf, sa, sb = fs[src_idx], a_list[src_idx], b_list[src_idx]
        L = len(sa)
        j = 4 % L
        tgt_ok = (min(j, L - j) == 4) and (not is_ant(sa[j]))
        for arm_name in ("flip", "cut"):
            if not tgt_ok:
                bundles[(vname, sid, t_read, arm_name)] = {"N": None, "P0": None, "P1": None, "J": None}
                arm_meta[(vname, sid, t_read, arm_name)] = {
                    "target_ok": False, "reason": "no_target",
                    "edit16": None, "edit64": None, "f_diff16": None, "f_diff64": None,
                    "edit_ok": False,
                    "field_diff_frames": None, "first_field_diff": None,
                    "first_b_data_diff": None, "first_b_read_diff": None,
                }
                readings_rows.append({
                    "variant": vname, "group": group, "seed": sid, "T": t_read, "history": h, "arm": arm_name,
                    "state": "", "N": "", "P0": "", "P1": "", "J": "", "reason": "no_target",
                })
                continue

            da0 = list(sa)
            if arm_name == "flip":
                da0[j] = flip_cell(da0[j])
            else:
                del da0[j]
            d_ev = evolve(sf, da0, list(sb), mu=mu, steps=64, enforce_limit=True)
            if d_ev["first_meltdown"] is not None:
                der_md[vname].append({"seed": sid, "T": t_read, "branch": f"{arm_name}_0_64", "frame": d_ev["first_meltdown"]})

            dfs: List[int] = d_ev["fs"]  # type: ignore[assignment]
            da_states: List[List[str]] = d_ev["a_states"]  # type: ignore[assignment]
            db_states: List[List[str]] = d_ev["b_states"]  # type: ignore[assignment]

            # Strict motion isolation assertions (0..64)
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

            df_t = dfs[64] if 64 < len(dfs) else None
            da_t = da_states[64] if 64 < len(da_states) else None
            db_t = db_states[64] if 64 < len(db_states) else None
            rb = read_bundle(df_t, da_t, db_t, mu)
            # Also assert motion isolation during N read window (0..31)
            if rb["N"] is not None and cb["N"] is not None:
                dn_ev = rb["n_ev"]
                cn_ev = cb["n_ev"]
                for rel in range(32):
                    assert motion_proj(dn_ev["b_states"][rel]) == motion_proj(cn_ev["b_states"][rel])  # type: ignore[index]
                    if arm_name == "flip":
                        assert motion_proj(dn_ev["a_states"][rel]) == motion_proj(cn_ev["a_states"][rel])  # type: ignore[index]

            for tag, fr in rb["md_hits"]:  # type: ignore[union-attr]
                der_md[vname].append({"seed": sid, "T": t_read, "branch": f"{arm_name}_{tag}", "frame": fr})
            bundles[(vname, sid, t_read, arm_name)] = rb
            arm_meta[(vname, sid, t_read, arm_name)] = {
                "target_ok": True, "target": j, "reason": "ok",
                "edit16": e16, "edit64": e64, "f_diff16": fd16, "f_diff64": fd64,
                "edit_ok": edit_ok,
                "field_diff_frames": field_diff_frames,
                "first_field_diff": first_field_diff,
                "first_b_data_diff": first_b_data_diff,
                "first_b_read_diff": first_b_read_diff,
            }
            readings_rows.append({
                "variant": vname, "group": group, "seed": sid, "T": t_read, "history": h, "arm": arm_name,
                "state": state_key(df_t, da_t, db_t) if df_t is not None and da_t is not None and db_t is not None else "",
                "N": rb["N"] or "", "P0": rb["P0"] or "", "P1": rb["P1"] or "", "J": rb["J"] or "",
                "reason": "" if rb["N"] is not None and rb["J"] is not None else "meltdown",
            })

    # 4. Evaluate gates, paired cross-ring history diffs, and rescue stats
    traj_by_key = {(r["variant"], r["seed"]): r for r in trajs_summary}
    groups = ["I-00", "I-01", "I-10", "I-11", "II-00", "II-01", "II-10", "II-11"]

    summary: Dict[str, object] = {"paper": paper_checks}
    diagnostics: Dict[str, object] = {}

    for vname in ("E2", "E2-M"):
        g2_s, g3_s, g4_s, cut_g4_s = [], [], [], []
        g2_c, g3_c, g4_c = [], [], []
        v_diag: Dict[str, object] = {}
        rescue_summary: Dict[str, Dict[str, int]] = {}
        paired_cross = {"AB_pairs": 0, "AB_diff": 0, "BA_pairs": 0, "BA_diff": 0}

        for g in groups:
            s0, s1 = f"{g}-0", f"{g}-1"
            # Paired cross-ring history bit differences
            cr0 = {(pt, rt, dr): bit for pt, rt, dr, bit in nat_transfers[(vname, s0)]["cross_records"]}  # type: ignore[misc]
            cr1 = {(pt, rt, dr): bit for pt, rt, dr, bit in nat_transfers[(vname, s1)]["cross_records"]}  # type: ignore[misc]
            for k in sorted(set(cr0.keys()) & set(cr1.keys())):
                dr = k[2]
                paired_cross[f"{dr}_pairs"] += 1
                if cr0[k] != cr1[k]:
                    paired_cross[f"{dr}_diff"] += 1

            g2 = bool(traj_by_key[(vname, s0)]["gate2_pass"] and traj_by_key[(vname, s1)]["gate2_pass"])
            g3_t = {}
            g4_t = {}
            cut_t_pass = True
            for t_read in (256, 1024):
                e0 = nat_evs[(vname, s0)]
                e1 = nat_evs[(vname, s1)]
                k0 = e0["keys"][t_read]  # type: ignore[index]
                k1 = e1["keys"][t_read]  # type: ignore[index]
                st_diff = k0 != k1
                only_f_diff = (e0["a_states"][t_read] == e1["a_states"][t_read]) and (e0["b_states"][t_read] == e1["b_states"][t_read]) and (e0["fs"][t_read] != e1["fs"][t_read])  # type: ignore[index]
                c0 = bundles[(vname, s0, t_read, "clean")]
                c1 = bundles[(vname, s1, t_read, "clean")]
                n_diff = (c0["N"] is not None and c1["N"] is not None and c0["N"] != c1["N"])
                j_diff = (c0["J"] is not None and c1["J"] is not None and c0["J"] != c1["J"])
                ix = xor_bits(c0["P0"], c0["P1"], c1["P0"], c1["P1"])  # type: ignore[arg-type]
                ix_w = ix.count("1") if ix is not None else 0
                g3_t[str(t_read)] = {
                    "pass": st_diff and n_diff and j_diff and ix_w > 0,
                    "state_diff": st_diff,
                    "only_field_diff": only_f_diff,
                    "N_diff": n_diff,
                    "J_diff": j_diff,
                    "inter_weight": ix_w,
                }

                h_diag = {}
                fam = g.split("-")[0]
                for h, sid in ((0, s0), (1, s1)):
                    own = c0 if h == 0 else c1
                    oth = c1 if h == 0 else c0
                    h_arms = {}
                    for arm_name in ("flip", "cut"):
                        ab = bundles[(vname, sid, t_read, arm_name)]
                        meta = arm_meta[(vname, sid, t_read, arm_name)]
                        scores = {}
                        for road in ("N", "J"):
                            s_dmg = ab[road]
                            s_own = own[road]
                            s_oth = oth[road]
                            d_own = hamming(s_dmg, s_own)  # type: ignore[arg-type]
                            d_oth = hamming(s_dmg, s_oth)  # type: ignore[arg-type]
                            da_own = hamming(s_dmg[::2], s_own[::2]) if (s_dmg and s_own) else None  # type: ignore[index]
                            da_oth = hamming(s_dmg[::2], s_oth[::2]) if (s_dmg and s_oth) else None  # type: ignore[index]
                            valid = (d_own is not None and d_oth is not None)
                            hit = valid and (d_own <= 16) and (d_own < d_oth)  # type: ignore[operator]
                            rescue = valid and (da_own >= da_oth) and hit  # type: ignore[operator]
                            rescue_nn = valid and (da_own >= da_oth) and (d_own < d_oth)  # type: ignore[operator]
                            scores[road] = {
                                "dist": [d_own, d_oth],
                                "left": [da_own, da_oth],
                                "hit": hit,
                                "rescue": rescue,
                                "rescue_nn": rescue_nn,
                            }
                            cell_key = f"{fam}|{arm_name}|{t_read}|{road}"
                            rec = rescue_summary.setdefault(cell_key, {
                                "fixed": 0, "valid": 0, "hit": 0, "rescue": 0, "rescue_nn": 0,
                                "zero": 0, "tie": 0, "farther": 0, "unique_over16": 0,
                            })
                            rec["fixed"] += 1
                            if valid:
                                rec["valid"] += 1
                                if d_own == 0:
                                    rec["zero"] += 1
                                if d_own == d_oth:
                                    rec["tie"] += 1
                                elif d_own > d_oth:  # type: ignore[operator]
                                    rec["farther"] += 1
                                elif d_own > 16:  # type: ignore[operator]
                                    rec["unique_over16"] += 1
                                if hit:
                                    rec["hit"] += 1
                                if rescue:
                                    rec["rescue"] += 1
                                if rescue_nn:
                                    rec["rescue_nn"] += 1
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
            v_diag[g] = {"gate2": g2, "gate3": g3, "gate3_by_t": g3_t, "gate4": g4, "gate4_by_t": g4_t}

        safe = (len(nat_md[vname]) == 0) and (len(der_md[vname]) == 0)
        passed = safe and len(g2_c) >= 2 and len(g3_c) >= 2 and len(g4_c) >= 2
        summary[vname] = {
            "decision": "PASS" if passed else "FAIL",
            "safe": safe,
            "natural_limit": nat_md[vname],
            "derived_limit": der_md[vname],
            "single": {"G2": g2_s, "G3": g3_s, "G4": g4_s, "cut_G4": cut_g4_s},
            "cumulative": {"G2": g2_c, "G3": g3_c, "G4": g4_c},
            "paired_cross_history": paired_cross,
            "rescue_summary": rescue_summary,
        }
        diagnostics[vname] = v_diag

    (BASE_DIR / "blind_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (BASE_DIR / "blind_diagnostics.json").write_text(json.dumps(diagnostics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (BASE_DIR / "blind_trajectories_summary.json").write_text(json.dumps(trajs_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (BASE_DIR / "blind_readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["variant", "group", "seed", "T", "history", "arm", "state", "N", "P0", "P1", "J", "reason"])
        w.writeheader()
        for r in readings_rows:
            w.writerow(r)

    print("Paper checks:", {
        "K8": paper_checks["K8"]["E2"]["pass"],  # type: ignore[index]
        "KX": {v: paper_checks["KX"][v]["pass"] for v in ("E2", "E2-M")},  # type: ignore[index]
        "KF": {v: paper_checks["KF"][v]["pass"] for v in ("E2", "E2-M")},  # type: ignore[index]
        "KS": {v: paper_checks["KS"][v]["pass"] for v in ("E2", "E2-M")},  # type: ignore[index]
    })
    if not paper_checks["K8"]["E2"]["pass"]:  # type: ignore[index]
        print("K8 first diff:", paper_checks["K8"]["E2"]["first_diff"])  # type: ignore[index]
    for vname in ("E2", "E2-M"):
        s = summary[vname]
        print(f"{vname}: {s['decision']} | safe={s['safe']} | single={s['single']} | cum={s['cumulative']} | paired_cross={s['paired_cross_history']}")  # type: ignore[index]
    print(f"Trajectories: {len(trajs_summary)} | Readings: {len(readings_rows)}")


if __name__ == "__main__":
    main()
