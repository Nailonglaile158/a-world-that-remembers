#!/usr/bin/env python3
"""20 independent red-team stress tests for R28 (SPEC.md).

Pure Python 3 standard library only.
Fixed seed, inputs, and checks recorded in redteam_results.json.
Never modifies or mixes into blind_frames.sha256.
"""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Dict, List, Set, Tuple

import blind_sim as bs

SEED = 20261223


def _sha_state(state: bs.State, model: str) -> str:
    return hashlib.sha256(bs.encode_frame(state, model)).hexdigest()


def _orbit_digest(hashes: List[str]) -> str:
    return hashlib.sha256("\n".join(hashes).encode("utf-8")).hexdigest()


def _shift_layer(layer: Set[bs.Edge], dx: int, dy: int) -> Set[bs.Edge]:
    return {(x + dx, y + dy, d) for x, y, d in layer}


def _shift_state(state: bs.State, dx: int, dy: int) -> bs.State:
    return {
        fl: {lyr: _shift_layer(edges, dx, dy) for lyr, edges in fstate.items()}
        for fl, fstate in state.items()
    }


def _star(vx: int, vy: int) -> Set[bs.Edge]:
    """Return the 4 edges incident to vertex (vx, vy) — a closed dual loop (even face parity)."""
    return {
        (vx, vy, "h"),
        (vx - 1, vy, "h"),
        (vx, vy, "n"),
        (vx, vy - 1, "n"),
    }


def _random_closed_layer(rng: random.Random, x0: int, y0: int, w: int, h: int, p: float = 0.45) -> Set[bs.Edge]:
    """Generate a guaranteed even-face-parity layer (cocycle) by XORing random vertex stars."""
    s: Set[bs.Edge] = set()
    for x in range(x0, x0 + w):
        for y in range(y0, y0 + h):
            if rng.random() < p:
                s ^= _star(x, y)
    return s


def _make_state(model: str, ha=None, hb=None, hc=None, va=None, vb=None, vc=None) -> bs.State:
    is_v10 = model in ("v10", "v10c")
    has_c = model in ("v9c", "v10c")
    ha = set() if ha is None else set(ha)
    hb = set() if hb is None else set(hb)
    if has_c:
        hc = (ha ^ hb) if hc is None else set(hc)
        st: bs.State = {"H": {"a": ha, "b": hb, "c": hc}}
    else:
        st = {"H": {"a": ha, "b": hb}}
    if is_v10:
        va = set() if va is None else set(va)
        vb = set() if vb is None else set(vb)
        if has_c:
            vc = (va ^ vb) if vc is None else set(vc)
            st["V"] = {"a": va, "b": vb, "c": vc}
        else:
            st["V"] = {"a": va, "b": vb}
    return st


def dense_step_state(state: bs.State, model: str) -> bs.State:
    """Independent brute-force bounding-box reference evaluator per SPEC.md."""
    is_v10 = model in ("v10", "v10c")
    has_c = model in ("v9c", "v10c")
    fields = ("H", "V") if is_v10 else ("H",)

    all_edges: Set[bs.Edge] = set()
    for fl in fields:
        for lyr in state[fl].values():
            all_edges |= lyr
    if not all_edges:
        return {fl: {lyr: set() for lyr in state[fl]} for fl in fields}

    xs = [e[0] for e in all_edges]
    ys = [e[1] for e in all_edges]
    xmin, xmax = min(xs) - 5, max(xs) + 6
    ymin, ymax = min(ys) - 5, max(ys) + 6

    def edge_vote_sum(s: Set[bs.Edge], x: int, y: int, d: str) -> int:
        sf = 1 if (x, y, d) in s else 0
        if d == "h":
            f1 = ((x + 1, y, "n") in s) ^ ((x, y + 1, "h") in s) ^ ((x, y, "n") in s)
            f2 = ((x, y - 1, "h") in s) ^ ((x + 1, y - 1, "n") in s) ^ ((x, y - 1, "n") in s)
        else:
            f1 = ((x, y, "h") in s) ^ ((x + 1, y, "n") in s) ^ ((x, y + 1, "h") in s)
            f2 = ((x - 1, y, "h") in s) ^ ((x - 1, y + 1, "h") in s) ^ ((x - 1, y, "n") in s)
        return sf + int(f1) + int(f2)

    q_by_field: Dict[str, Set[bs.Edge]] = {}
    for fl in fields:
        a = state[fl]["a"]
        q: Set[bs.Edge] = set()
        if has_c:
            d_layer = state[fl]["b"] ^ state[fl]["c"]
            for x in range(xmin, xmax + 1):
                for y in range(ymin, ymax + 1):
                    for dr in ("h", "n"):
                        if edge_vote_sum(a, x, y, dr) + edge_vote_sum(d_layer, x, y, dr) >= 4:
                            q.add((x, y, dr))
        else:
            for x in range(xmin, xmax + 1):
                for y in range(ymin, ymax + 1):
                    for dr in ("h", "n"):
                        if edge_vote_sum(a, x, y, dr) >= 2:
                            q.add((x, y, dr))
        q_by_field[fl] = q

    def eval_c(q: Set[bs.Edge], x: int, y: int, ex: int, ey: int, ux: int, uy: int, ed: str, ud: str) -> int:
        D = 1 if (x - ux, y - uy, ud) in q else 0
        U = 1 if (x, y, ud) in q else 0
        L = 1 if (x - ex, y - ey, ed) in q else 0
        R = 1 if (x, y, ed) in q else 0
        return D & U & (1 ^ L) & (1 ^ R)

    psi: Dict[str, Dict[Tuple[int, int], int]] = {}
    for fl in fields:
        q = q_by_field[fl]
        (ex, ey), (ux, uy), ed, ud = ((1, 0), (0, 1), "h", "n") if fl == "H" else ((0, 1), (1, 0), "n", "h")
        p_map: Dict[Tuple[int, int], int] = {}
        for x in range(xmin, xmax + 1):
            for y in range(ymin, ymax + 1):
                L2 = 1 if (x - 2 * ex, y - 2 * ey, ed) in q else 0
                L = 1 if (x - ex, y - ey, ed) in q else 0
                R = 1 if (x, y, ed) in q else 0
                R2 = 1 if (x + ex, y + ey, ed) in q else 0
                D = 1 if (x - ux, y - uy, ud) in q else 0
                C0 = eval_c(q, x, y, ex, ey, ux, uy, ed, ud)
                Cm = eval_c(q, x - ex, y - ey, ex, ey, ux, uy, ed, ud)
                p_map[(x, y)] = (L2 & L & (1 ^ D)) ^ (R & R2) ^ C0 ^ Cm
        psi[fl] = p_map

    if is_v10:
        q_h = q_by_field["H"]
        q_v = q_by_field["V"]

        def i_h(x: int, y: int) -> int:
            m = 1 if (x + 1, y - 1, "n") in q_v else 0
            return m & (1 if (x - 1, y, "h") in q_h else 0) & (1 if (x, y, "h") in q_h else 0)

        def i_v(x: int, y: int) -> int:
            m = 1 if (x + 1, y - 1, "n") in q_v else 0
            return m & (1 if (x, y - 1, "n") in q_v else 0) & (1 if (x, y, "n") in q_v else 0)

        phi = {
            "H": {(x, y): psi["H"][(x, y)] ^ i_h(x - 1, y) ^ i_v(x, y) for x in range(xmin, xmax + 1) for y in range(ymin, ymax + 1)},
            "V": {(x, y): psi["V"][(x, y)] ^ i_h(x, y) ^ i_v(x, y + 1) for x in range(xmin, xmax + 1) for y in range(ymin, ymax + 1)},
        }
    else:
        phi = {"H": psi["H"]}

    new_state: bs.State = {}
    for fl in fields:
        g: Set[bs.Edge] = set()
        pm = phi[fl]
        for x in range(xmin, xmax):
            for y in range(ymin, ymax):
                if pm[(x, y)] ^ pm[(x + 1, y)]:
                    g.add((x, y, "h"))
                if pm[(x, y)] ^ pm[(x, y + 1)]:
                    g.add((x, y, "n"))
        old = state[fl]
        if has_c:
            new_state[fl] = {"a": g ^ old["b"], "b": set(old["a"]), "c": old["c"] ^ g}
        else:
            new_state[fl] = {"a": g ^ old["b"], "b": set(old["a"])}
    return new_state


def run_all() -> dict:
    rng = random.Random(SEED)
    tests: List[dict] = []

    def record(tid: str, name: str, status: str, counterexample: bool, detail: dict, orbit: List[str] = None):
        tests.append(
            {
                "id": tid,
                "name": name,
                "status": status,
                "counterexample": counterexample,
                "detail": detail,
                "orbit_digest": _orbit_digest(orbit) if orbit is not None else None,
            }
        )

    # RT01: Empty state stability across all 4 models
    ok = True
    empty_orbit = []
    for m in ("v9", "v9c", "v10", "v10c"):
        st = _make_state(m)
        for _ in range(20):
            b = bs.encode_frame(st, m)
            if b != b"":
                ok = False
            empty_orbit.append(hashlib.sha256(b).hexdigest())
            st = bs.step_state(st, m)
    record("RT01", "Empty state stability (all 4 models, 20 steps)", "PASS" if ok else "FAIL", not ok, {"steps_per_model": 20}, empty_orbit)

    # RT02: Single vertex star (even face parity) in H.a (v9, 40 steps) + dense equivalence
    st = _make_state("v9", ha=_star(0, 0))
    ok = True
    orbit = []
    odd_events = 0
    rt_fail = 0
    dense_fail = 0
    for t in range(40):
        orbit.append(_sha_state(st, "v9"))
        nxt = bs.step_state(st, "v9")
        if t < 6 and dense_step_state(st, "v9") != nxt:
            dense_fail += 1
        if bs.inverse_step_state(nxt, "v9") != st:
            rt_fail += 1
        if bs.face_parity_set(nxt["H"]["a"]) or bs.face_parity_set(nxt["H"]["b"]):
            odd_events += 1
        st = nxt
    ok = (odd_events == 0 and rt_fail == 0 and dense_fail == 0)
    record("RT02", "Single vertex star in H.a (v9, 40 steps)", "PASS" if ok else "FAIL", not ok,
           {"odd_events": odd_events, "rt_fail": rt_fail, "dense_fail": dense_fail}, orbit)

    # RT03: Single vertex star in H.b with v9c (a=0, b=star, c=star -> a^b^c=0)
    st_c = _make_state("v9c", ha=set(), hb=_star(0, 0))
    st_b = _make_state("v9", ha=set(), hb=_star(0, 0))
    proj_mismatch = 0
    abc_fail = 0
    orbit = []
    for _ in range(40):
        orbit.append(_sha_state(st_c, "v9c"))
        if st_c["H"]["a"] != st_b["H"]["a"] or st_c["H"]["b"] != st_b["H"]["b"]:
            proj_mismatch += 1
        if st_c["H"]["a"] ^ st_c["H"]["b"] ^ st_c["H"]["c"]:
            abc_fail += 1
        st_c = bs.step_state(st_c, "v9c")
        st_b = bs.step_state(st_b, "v9")
    ok = (proj_mismatch == 0 and abc_fail == 0)
    record("RT03", "Single vertex star in H.b (v9c vs v9 projection, 40 steps)", "PASS" if ok else "FAIL", not ok,
           {"proj_mismatch": proj_mismatch, "abc_fail": abc_fail}, orbit)

    # RT04: Translation invariance (v9 and v10c)
    dx, dy = 137, -251
    ha = _random_closed_layer(rng, -2, -2, 5, 5, 0.5)
    hb = _random_closed_layer(rng, -1, -1, 4, 4, 0.5)
    va = _random_closed_layer(rng, -2, -2, 5, 5, 0.5)
    vb = _random_closed_layer(rng, -1, -1, 4, 4, 0.5)
    s1 = _make_state("v10c", ha=ha, hb=hb, va=va, vb=vb)
    s2 = _shift_state(s1, dx, dy)
    mm = 0
    orbit = []
    for _ in range(25):
        orbit.append(_sha_state(s1, "v10c"))
        if _shift_state(s1, dx, dy) != s2:
            mm += 1
        s1 = bs.step_state(s1, "v10c")
        s2 = bs.step_state(s2, "v10c")
    record("RT04", "Translation invariance shift (+137,-251) (v10c, 25 steps)", "PASS" if mm == 0 else "FAIL", mm != 0,
           {"shift": [dx, dy], "mismatches": mm}, orbit)

    # RT05: Large negative coordinates & canonical numeric sorting (v10c)
    s_neg = _shift_state(_make_state("v10c", ha=_star(0, 0) ^ _star(9, 0), hb=_star(1, 1), va=_star(0, 0), vb=set()), -100000, -99999)
    raw = bs.encode_frame(s_neg, "v10c").decode("utf-8")
    lines = [ln for ln in raw.split("\n") if ln]
    parsed = []
    for ln in lines:
        fl, lyr, x, y, d = ln.split(",")
        parsed.append((0 if fl == "H" else 1, "abc".index(lyr), int(x), int(y), 0 if d == "h" else 1))
    ok = (parsed == sorted(parsed) and raw.endswith("\n") and " " not in raw and "+" not in raw)
    record("RT05", "Negative coords (-100000,-99999) canonical encoding (v10c)", "PASS" if ok else "FAIL", not ok,
           {"line_count": len(lines), "sorted_ok": parsed == sorted(parsed)}, [hashlib.sha256(raw.encode("utf-8")).hexdigest()])

    # RT06: Sparse vs dense bounding-box equivalence across all 4 models
    dense_mm = 0
    orbit = []
    for m in ("v9", "v9c", "v10", "v10c"):
        st = _make_state(
            m,
            ha=_random_closed_layer(rng, 0, 0, 3, 3, 0.5),
            hb=_random_closed_layer(rng, 0, 0, 3, 3, 0.5),
            va=_random_closed_layer(rng, 0, 0, 3, 3, 0.5),
            vb=_random_closed_layer(rng, 0, 0, 3, 3, 0.5),
        )
        for _ in range(4):
            orbit.append(_sha_state(st, m))
            s_sp = bs.step_state(st, m)
            s_dn = dense_step_state(st, m)
            if s_sp != s_dn:
                dense_mm += 1
            st = s_sp
    record("RT06", "Sparse vs dense evaluator equivalence (all 4 models, 4 steps each)", "PASS" if dense_mm == 0 else "FAIL", dense_mm != 0,
           {"mismatches": dense_mm}, orbit)

    # RT07: v9 single-edge flip in H.a (non-closed face parity)
    clean_a = _star(0, 0) ^ _star(2, 0)
    bad_e = (0, 0, "h")
    st_bad = _make_state("v9", ha=clean_a ^ {bad_e}, hb=_star(0, 0))
    q_bad = bs.compute_q(st_bad["H"], False)
    q_clean = bs.compute_q({"a": clean_a, "b": _star(0, 0)}, False)
    nxt = bs.step_state(st_bad, "v9")
    back = bs.inverse_step_state(nxt, "v9")
    repaired = (q_bad == q_clean)
    rt_ok = (back == st_bad)
    record("RT07", "v9 single-edge bit flip in H.a (majority repair + reversibility)", "PASS" if (repaired and rt_ok) else "FAIL", not (repaired and rt_ok),
           {"q_repaired": repaired, "roundtrip_ok": rt_ok, "odd_faces_init": len(bs.face_parity_set(st_bad["H"]["a"]))},
           [_sha_state(st_bad, "v9"), _sha_state(nxt, "v9")])

    # RT08: v9 dual-edge flip on same face (2 edges flipped on isolated star)
    clean_p = _star(0, 0)
    st_d2 = _make_state("v9", ha=clean_p ^ {(0, 0, "h"), (0, 0, "n")}, hb=set())
    q_d2 = bs.compute_q(st_d2["H"], False)
    nxt = bs.step_state(st_d2, "v9")
    back = bs.inverse_step_state(nxt, "v9")
    dense_ok = (dense_step_state(st_d2, "v9") == nxt)
    rt_ok = (back == st_d2)
    record("RT08", "v9 dual-edge flip on same face (boundary behavior + reversibility)", "PASS" if (dense_ok and rt_ok) else "FAIL", not (dense_ok and rt_ok),
           {"q_size": len(q_d2), "q_matches_clean": q_d2 == clean_p, "dense_ok": dense_ok, "roundtrip_ok": rt_ok},
           [_sha_state(st_d2, "v9"), _sha_state(nxt, "v9")])

    # RT09: v9c single-edge flip ONLY in H.a (breaks a^b^c=0)
    st_a = _make_state("v9c", ha=clean_p ^ {(0, 0, "h")}, hb=clean_p, hc=set())
    q_a = bs.compute_q(st_a["H"], True)
    nxt = bs.step_state(st_a, "v9c")
    back = bs.inverse_step_state(nxt, "v9c")
    dense_ok = (dense_step_state(st_a, "v9c") == nxt)
    record("RT09", "v9c single-edge flip ONLY in H.a (6-vote majority repair)", "PASS" if (q_a == clean_p and dense_ok and back == st_a) else "FAIL", not (q_a == clean_p and dense_ok and back == st_a),
           {"q_matches_clean": q_a == clean_p, "q_size": len(q_a), "dense_ok": dense_ok, "roundtrip_ok": back == st_a},
           [_sha_state(st_a, "v9c"), _sha_state(nxt, "v9c")])

    # RT10: v9c single-edge flip ONLY in H.b
    st_b = _make_state("v9c", ha=clean_p, hb=clean_p ^ {(0, 0, "h")}, hc=set())
    q_b = bs.compute_q(st_b["H"], True)
    nxt = bs.step_state(st_b, "v9c")
    back = bs.inverse_step_state(nxt, "v9c")
    dense_ok = (dense_step_state(st_b, "v9c") == nxt)
    record("RT10", "v9c single-edge flip ONLY in H.b (6-vote majority repair)", "PASS" if (q_b == clean_p and dense_ok and back == st_b) else "FAIL", not (q_b == clean_p and dense_ok and back == st_b),
           {"q_matches_clean": q_b == clean_p, "q_size": len(q_b), "dense_ok": dense_ok, "roundtrip_ok": back == st_b},
           [_sha_state(st_b, "v9c"), _sha_state(nxt, "v9c")])

    # RT11: v9c single-edge flip ONLY in H.c
    st_c = _make_state("v9c", ha=clean_p, hb=clean_p, hc={(0, 0, "h")})
    q_c = bs.compute_q(st_c["H"], True)
    nxt = bs.step_state(st_c, "v9c")
    back = bs.inverse_step_state(nxt, "v9c")
    dense_ok = (dense_step_state(st_c, "v9c") == nxt)
    record("RT11", "v9c single-edge flip ONLY in H.c (6-vote majority repair)", "PASS" if (q_c == clean_p and dense_ok and back == st_c) else "FAIL", not (q_c == clean_p and dense_ok and back == st_c),
           {"q_matches_clean": q_c == clean_p, "q_size": len(q_c), "dense_ok": dense_ok, "roundtrip_ok": back == st_c},
           [_sha_state(st_c, "v9c"), _sha_state(nxt, "v9c")])

    # RT12: v9c forced 3-3 tie witness (sum(V_f(a))=3, sum(V_f(d))=0 => q[f]=0 per SPEC)
    target = (0, 0, "h")
    st_tie = _make_state("v9c", ha=clean_p, hb=set(), hc=set())  # d = empty
    va = bs.edge_votes(target, st_tie["H"]["a"], set())
    vd = bs.edge_votes(target, st_tie["H"]["b"] ^ st_tie["H"]["c"], set())
    q_tie = bs.compute_q(st_tie["H"], True)
    tie_ok = (sum(va) == 3 and sum(vd) == 0 and target not in q_tie and len(q_tie) == 0)
    record("RT12", "v9c 3-3 tie witness (sum(V_a)=3, sum(V_d)=0 -> q[f]=0)", "PASS" if tie_ok else "FAIL", not tie_ok,
           {"target_edge": list(target), "V_a": list(va), "V_d": list(vd), "q_contains_target": target in q_tie, "q_size": len(q_tie)},
           [_sha_state(st_tie, "v9c")])

    # RT13: v9c 2-bit perturbation (same edge flipped in a and c)
    st_2b = _make_state("v9c", ha=clean_p ^ {target}, hb=clean_p, hc={target})
    q_2b = bs.compute_q(st_2b["H"], True)
    init_diff = st_2b["H"]["a"] ^ st_2b["H"]["b"] ^ st_2b["H"]["c"]
    diff_fixed = True
    cur = st_2b
    orbit = []
    for _ in range(15):
        orbit.append(_sha_state(cur, "v9c"))
        cur = bs.step_state(cur, "v9c")
        if (cur["H"]["a"] ^ cur["H"]["b"] ^ cur["H"]["c"]) != init_diff:
            diff_fixed = False
    # With same edge flipped in BOTH a and c (so in BOTH a and d), sum(V_a)+sum(V_d) on target is 2+2=4 -> q[target]=1!
    record("RT13", "v9c 2-bit perturbation (same edge in a and c, 15 steps)", "PASS" if (diff_fixed and q_2b == clean_p) else "FAIL", not (diff_fixed and q_2b == clean_p),
           {"q_matches_clean": q_2b == clean_p, "init_abc_diff_size": len(init_diff), "abc_diff_invariant": diff_fixed}, orbit)

    # RT14: v10 cross-field coupling direct activation witness (I_H(0,0)=1 and I_V(0,0)=1)
    # Use vertex stars so both layers are exact closed cocycles!
    # star(0,0) contains (-1,0,'h'), (0,0,'h'), (0,-1,'n'), (0,0,'n').
    # star(1,-1) contains (1,-1,'n').
    ha_10 = _star(0, 0)
    va_10 = _star(0, 0) ^ _star(1, -1)
    st_10 = _make_state("v10", ha=ha_10, hb=set(), va=va_10, vb=set())
    nxt_10 = bs.step_state(st_10, "v10")
    st_h_only = _make_state("v9", ha=ha_10, hb=set())
    nxt_h_only = bs.step_state(st_h_only, "v9")
    coupling_active = (nxt_10["H"]["a"] != nxt_h_only["H"]["a"])
    dense_ok = (dense_step_state(st_10, "v10") == nxt_10)
    rt_ok = (bs.inverse_step_state(nxt_10, "v10") == st_10)
    ok = (coupling_active and dense_ok and rt_ok)
    record("RT14", "v10 cross-field coupling active witness (I_H & I_V)", "PASS" if ok else "FAIL", not ok,
           {"coupling_active": coupling_active, "dense_ok": dense_ok, "roundtrip_ok": rt_ok,
            "H_a_diff_edges": len(nxt_10["H"]["a"] ^ nxt_h_only["H"]["a"])},
           [_sha_state(st_10, "v10"), _sha_state(nxt_10, "v10")])

    # RT15: v10c cross-field coupling with single-bit perturbation on coupling edge m(0,0)=(1,-1,'n')
    st_10c_clean = _make_state("v10c", ha=ha_10, hb=set(), va=va_10, vb=set())
    st_10c_pert = _make_state("v10c", ha=ha_10, hb=set(), va=va_10 ^ {(1, -1, "n")}, vb=set())
    q_clean = bs.compute_q(st_10c_clean["V"], True)
    q_pert = bs.compute_q(st_10c_pert["V"], True)
    nxt_p = bs.step_state(st_10c_pert, "v10c")
    dense_ok = (dense_step_state(st_10c_pert, "v10c") == nxt_p)
    rt_ok = (bs.inverse_step_state(nxt_p, "v10c") == st_10c_pert)
    ok = (q_clean == q_pert and dense_ok and rt_ok)
    record("RT15", "v10c single-bit flip on coupling edge m(0,0)", "PASS" if ok else "FAIL", not ok,
           {"q_masked_clean": q_clean == q_pert, "dense_ok": dense_ok, "roundtrip_ok": rt_ok},
           [_sha_state(st_10c_pert, "v10c"), _sha_state(nxt_p, "v10c")])

    # RT16: v10 C(v) and C(v-e) adjacent corner interaction + cross-field
    ha_c = _star(0, 0) ^ _star(0, -1) ^ _star(1, 0) ^ _star(1, -1)
    va_c = _star(0, 0) ^ _star(1, -1) ^ _star(0, 1)
    st_16 = _make_state("v10", ha=ha_c, hb=_star(0, 0), va=va_c, vb=_star(1, -1))
    dense_mm = 0
    rt_fail = 0
    orbit = []
    cur = st_16
    for _ in range(8):
        orbit.append(_sha_state(cur, "v10"))
        nxt = bs.step_state(cur, "v10")
        if dense_step_state(cur, "v10") != nxt:
            dense_mm += 1
        if bs.inverse_step_state(nxt, "v10") != cur:
            rt_fail += 1
        cur = nxt
    ok = (dense_mm == 0 and rt_fail == 0)
    record("RT16", "v10 adjacent C(v)/C(v-e) + cross-field (8 steps)", "PASS" if ok else "FAIL", not ok,
           {"dense_mm": dense_mm, "rt_fail": rt_fail}, orbit)

    # RT17: Checkerboard touching vertex stars (v9c, 30 steps)
    cb = set()
    for x in range(-2, 4):
        for y in range(-2, 4):
            if (x + y) % 2 == 0:
                cb ^= _star(x, y)
    st_17 = _make_state("v9c", ha=cb, hb=_shift_layer(cb, 1, 0))
    odd = 0
    rt_fail = 0
    abc_fail = 0
    max_edges = 0
    orbit = []
    cur = st_17
    for _ in range(30):
        orbit.append(_sha_state(cur, "v9c"))
        max_edges = max(max_edges, sum(len(cur["H"][l]) for l in ("a", "b", "c")))
        nxt = bs.step_state(cur, "v9c")
        if bs.inverse_step_state(nxt, "v9c") != cur:
            rt_fail += 1
        for l in ("a", "b", "c"):
            if bs.face_parity_set(nxt["H"][l]):
                odd += 1
        if nxt["H"]["a"] ^ nxt["H"]["b"] ^ nxt["H"]["c"]:
            abc_fail += 1
        cur = nxt
    ok = (odd == 0 and rt_fail == 0 and abc_fail == 0)
    record("RT17", "Checkerboard touching vertex stars (v9c, 30 steps)", "PASS" if ok else "FAIL", not ok,
           {"odd": odd, "rt_fail": rt_fail, "abc_fail": abc_fail, "max_active_edges": max_edges}, orbit)

    # RT18: Long-horizon evolution (v9c, 120 steps, random closed loop)
    ha_18 = _random_closed_layer(rng, 0, 0, 3, 3, 0.5)
    hb_18 = _random_closed_layer(rng, 0, 0, 3, 3, 0.5)
    st_18 = _make_state("v9c", ha=ha_18, hb=hb_18)
    seen = {}
    cycle_info = None
    odd = 0
    rt_fail = 0
    abc_fail = 0
    orbit = []
    cur = st_18
    for t in range(120):
        h = _sha_state(cur, "v9c")
        orbit.append(h)
        if h in seen and cycle_info is None:
            cycle_info = {"start": seen[h], "period": t - seen[h]}
        seen[h] = t
        nxt = bs.step_state(cur, "v9c")
        if bs.inverse_step_state(nxt, "v9c") != cur:
            rt_fail += 1
        for l in ("a", "b", "c"):
            if bs.face_parity_set(nxt["H"][l]):
                odd += 1
        if nxt["H"]["a"] ^ nxt["H"]["b"] ^ nxt["H"]["c"]:
            abc_fail += 1
        cur = nxt
    ok = (odd == 0 and rt_fail == 0 and abc_fail == 0)
    record("RT18", "Long-horizon random closed loop (v9c, 120 steps)", "PASS" if ok else "FAIL", not ok,
           {"odd": odd, "rt_fail": rt_fail, "abc_fail": abc_fail, "cycle": cycle_info}, orbit)

    # RT19: Exact reversibility even when a^b^c != 0 (random corrupted v9c and v10c)
    rt_fail = 0
    orbit = []
    for m in ("v9c", "v10c"):
        st_rand = _make_state(
            m,
            ha={(rng.randint(-2, 2), rng.randint(-2, 2), rng.choice("hn")) for _ in range(10)},
            hb={(rng.randint(-2, 2), rng.randint(-2, 2), rng.choice("hn")) for _ in range(10)},
            hc={(rng.randint(-2, 2), rng.randint(-2, 2), rng.choice("hn")) for _ in range(10)},
            va={(rng.randint(-2, 2), rng.randint(-2, 2), rng.choice("hn")) for _ in range(10)},
            vb={(rng.randint(-2, 2), rng.randint(-2, 2), rng.choice("hn")) for _ in range(10)},
            vc={(rng.randint(-2, 2), rng.randint(-2, 2), rng.choice("hn")) for _ in range(10)},
        )
        cur = st_rand
        for _ in range(10):
            orbit.append(_sha_state(cur, m))
            nxt = bs.step_state(cur, m)
            if bs.inverse_step_state(nxt, m) != cur:
                rt_fail += 1
            cur = nxt
    record("RT19", "Reversibility on arbitrary non-closed, a^b^c!=0 states (v9c, v10c)", "PASS" if rt_fail == 0 else "FAIL", rt_fail != 0,
           {"rt_fail": rt_fail}, orbit)

    # RT20: Canonical byte serialization corner cases
    test_edges = {(-11, 2, "n"), (-11, 2, "h"), (-2, -10, "h"), (0, 0, "n"), (0, 0, "h"), (10, -1, "h")}
    st_20 = _make_state("v10c", ha=test_edges, hb=set(), hc=test_edges, va={(-1, 0, "h")}, vb={(0, -1, "n")}, vc=set())
    b20 = bs.encode_frame(st_20, "v10c")
    expected_lines = [
        "H,a,-11,2,h",
        "H,a,-11,2,n",
        "H,a,-2,-10,h",
        "H,a,0,0,h",
        "H,a,0,0,n",
        "H,a,10,-1,h",
        "H,c,-11,2,h",
        "H,c,-11,2,n",
        "H,c,-2,-10,h",
        "H,c,0,0,h",
        "H,c,0,0,n",
        "H,c,10,-1,h",
        "V,a,-1,0,h",
        "V,b,0,-1,n",
    ]
    expected_bytes = ("\n".join(expected_lines) + "\n").encode("utf-8")
    ok = (b20 == expected_bytes and not b20.startswith(b"\xef\xbb\xbf"))
    record("RT20", "Canonical byte encoding exact match (sorting, negative ints, empty layers)", "PASS" if ok else "FAIL", not ok,
           {"byte_len": len(b20), "exact_match": b20 == expected_bytes}, [hashlib.sha256(b20).hexdigest()])

    summary = {
        "seed": SEED,
        "total_tests": len(tests),
        "passed": sum(1 for t in tests if t["status"] == "PASS"),
        "failed": sum(1 for t in tests if t["status"] != "PASS"),
        "counterexamples": sum(1 for t in tests if t["counterexample"]),
        "tests": tests,
    }
    return summary


def main() -> None:
    root = Path(__file__).resolve().parent
    res = run_all()
    out_path = root / "redteam_results.json"
    out_path.write_bytes((json.dumps(res, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"Red-team tests: {res['total_tests']}, passed: {res['passed']}, failed: {res['failed']}, counterexamples: {res['counterexamples']}")
    for t in res["tests"]:
        print(f"  {t['id']} [{t['status']}] {t['name']} -> {t['detail']}")
    print(f"Wrote: {out_path}")


if __name__ == "__main__":
    main()
