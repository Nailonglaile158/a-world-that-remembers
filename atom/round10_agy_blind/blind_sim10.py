#!/usr/bin/env python3
"""Independent blind-review simulator for atom/round10 (G2b, G4a, G4b, G4c).

Implemented solely from spec/{DESIGN.md, REVIEW.md, inputs.json, cases.csv}
using only the Python 3 standard library. Does NOT access atom/round10/ reference files.
"""

from __future__ import annotations

import csv
import json
import math
import random
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

HERE = Path(__file__).resolve().parent
SPEC_DIR = HERE / "spec"

N_MAX = 128
T_LONG = 2048
CUTOFFS = (384, 512, 1024, 2048)
B_DELAYS = (256, 512, 1024)
DMG_T = 384
K_NODE = (None, None)
RULES = ("G2b", "G4a", "G4b", "G4c")
HIST_KEYS = [f"{i:03b}" for i in range(8)]
PAIRS_28 = [(i, j) for i in range(8) for j in range(i + 1, 8)]


def parse_tree(s: str):
    idx = 0

    def parse():
        nonlocal idx
        ch = s[idx]
        if ch == ".":
            idx += 1
            return None
        if ch == "(":
            idx += 1
            l = parse()
            r = parse()
            assert s[idx] == ")"
            idx += 1
            return (l, r)
        raise ValueError(f"Bad char {ch!r}")

    t = parse()
    assert idx == len(s)
    return t


def tree_to_str(t) -> str:
    if t is None:
        return "."
    return f"({tree_to_str(t[0])}{tree_to_str(t[1])})"


def tree_nk(t) -> Tuple[int, int]:
    if t is None:
        return 0, 0
    l, r = t
    if l is None and r is None:
        return 1, 1
    nl, kl = tree_nk(l)
    nr, kr = tree_nk(r)
    return 1 + nl + nr, kl + kr


def sig_tree(t) -> str:
    if t is None:
        return "00"
    return ("1" if t[0] is not None else "0") + ("1" if t[1] is not None else "0")


def is_K(t) -> bool:
    return t is not None and t[0] is None and t[1] is None


def is_single_branch(t) -> bool:
    return t is not None and ((t[0] is None) != (t[1] is None))


def is_double_branch(t) -> bool:
    return t is not None and t[0] is not None and t[1] is not None


def step_phase1(t, rule: str, freeze: bool) -> Tuple[object, int, int]:
    no_protect = (rule == "G4c")
    choices: Dict[str, Optional[str]] = {}
    suppressed: Set[str] = set()

    def mark(node, path: str) -> None:
        if node is None:
            return
        l, r = node
        if r is not None:
            ch = "R"
        elif l is not None:
            ch = "L"
        else:
            ch = None
        choices[path] = ch
        if ch == "R":
            suppressed.add(path + "1")
        elif ch == "L":
            suppressed.add(path + "0")
        mark(l, path + "0")
        mark(r, path + "1")

    mark(t, "")
    rot_in = 0
    rot_out = 0

    def rebuild(node, path: str):
        nonlocal rot_in, rot_out
        if node is None:
            return None
        ch = choices[path]
        can = (ch is not None) and (path not in suppressed)
        if freeze and path != "":
            can = False
        if can:
            if path == "":
                rot_out += 1
            else:
                rot_in += 1
            l, r = node
            if ch == "R":
                A = rebuild(l, path + "0")
                B = rebuild(r[0], path + "10")
                C = rebuild(r[1], path + "11")
                if not no_protect and r[1] is None and ((l is None) != (r[0] is None)):
                    if l is None:
                        return ((A, B), C)
                    return ((B, C), A)
                return ((A, C), B)
            else:
                A = rebuild(l[0], path + "00")
                B = rebuild(l[1], path + "01")
                if not no_protect and l[0] is None and l[1] is not None:
                    return (None, (A, B))
                return (B, (A, None))
        return (rebuild(node[0], path + "0"), rebuild(node[1], path + "1"))

    return rebuild(t, ""), rot_in, rot_out


def step_phase2(t1, rule: str, freeze: bool) -> Tuple[object, int, int, dict]:
    act_in = 0
    act_out = 0
    replace_by_path: Dict[str, object] = {}
    apop_paths: Set[str] = set()
    counts = {"expand": 0, "absorb": 0, "sprout": 0, "apoptosis": 0, "new_parent_K": 0}

    def record(top_path: str, replacement, kind: str) -> None:
        nonlocal act_in, act_out
        if freeze and top_path != "":
            return
        assert top_path not in replace_by_path, f"Overlapping write zone at {top_path}"
        replace_by_path[top_path] = replacement
        counts[kind] += 1
        if kind == "apoptosis":
            apop_paths.add(top_path)
        if top_path == "":
            act_out += 1
        else:
            act_in += 1

    def decide(node, path: str, anc: List[Tuple[str, object, str]]) -> None:
        if node is None:
            return
        if is_K(node):
            p_exists = len(anc) >= 1
            gp_exists = len(anc) >= 2
            ggp_exists = len(anc) >= 3
            p_dbl = p_exists and is_double_branch(anc[-1][1])
            gp_dbl = gp_exists and is_double_branch(anc[-2][1])
            p_sng = p_exists and is_single_branch(anc[-1][1])
            gp_sng = gp_exists and is_single_branch(anc[-2][1])
            ggp_sng = ggp_exists and is_single_branch(anc[-3][1])

            if rule == "G2b":
                if p_sng and gp_sng and ggp_sng:
                    record(anc[-1][0], K_NODE, "absorb")
                else:
                    record(path, (None, K_NODE), "expand")
            elif rule == "G4a":
                if p_dbl and gp_dbl:
                    record(path, None, "apoptosis")
                elif p_dbl:
                    p_node = anc[-1][1]
                    if is_K(p_node[0]) and is_K(p_node[1]) and anc[-1][2] == "0":
                        record(path, (None, K_NODE), "expand")
                elif p_sng and gp_sng and ggp_sng:
                    if (anc[-3][2], anc[-2][2], anc[-1][2]) == ("0", "1", "1"):
                        record(anc[-1][0], (K_NODE, K_NODE), "sprout")
                    else:
                        record(anc[-1][0], K_NODE, "absorb")
                else:
                    record(path, (None, K_NODE), "expand")
            elif rule == "G4b":
                if p_dbl and anc[-1][2] == "1" and (anc[-1][1][0] is not None) and (not is_K(anc[-1][1][0])):
                    record(path, None, "apoptosis")
                elif p_dbl:
                    p_node = anc[-1][1]
                    if is_K(p_node[0]) and is_K(p_node[1]) and anc[-1][2] == "0":
                        record(path, (None, K_NODE), "expand")
                elif p_sng and gp_sng and ggp_sng:
                    if (anc[-3][2], anc[-2][2], anc[-1][2]) == ("0", "1", "1"):
                        record(anc[-1][0], (K_NODE, K_NODE), "sprout")
                    else:
                        record(anc[-1][0], K_NODE, "absorb")
                else:
                    record(path, (None, K_NODE), "expand")
            elif rule == "G4c":
                if p_dbl and anc[-1][2] == "1" and (anc[-1][1][0] is not None) and (not is_K(anc[-1][1][0])):
                    record(path, None, "apoptosis")
                elif p_dbl:
                    pass  # pause all under double-branch parent
                elif p_sng and gp_sng and ggp_sng:
                    record(anc[-1][0], K_NODE, "absorb")
                else:
                    record(path, (None, K_NODE), "expand")
            return

        decide(node[0], path + "0", anc + [(path, node, "0")])
        decide(node[1], path + "1", anc + [(path, node, "1")])

    decide(t1, "", [])

    # Assert disjoint write zones (no strict prefix among keys)
    keys_sorted = sorted(replace_by_path.keys(), key=len)
    for i, p in enumerate(keys_sorted):
        for q in keys_sorted[i + 1:]:
            assert not q.startswith(p), f"Nested write zones: {p!r} and {q!r}"

    # Count twin simultaneous apoptosis forming a new parent K
    for p in apop_paths:
        if p.endswith("0"):
            sib = p[:-1] + "1"
            if sib in apop_paths:
                counts["new_parent_K"] += 1

    def apply(node, path: str):
        if path in replace_by_path:
            return replace_by_path[path]
        if node is None:
            return None
        return (apply(node[0], path + "0"), apply(node[1], path + "1"))

    t2 = apply(t1, "")
    return t2, act_in, act_out, counts


def step_rule(t, rule: str, variant: str = "main", skip_inner_once: bool = False) -> Tuple[object, int, int, int, bool, dict]:
    freeze = (variant == "freeze_inner") or skip_inner_once
    no_growth = (variant == "no_growth")
    n0, k0 = tree_nk(t)
    t1, rin, rout = step_phase1(t, rule, freeze)
    n1, k1 = tree_nk(t1)
    assert n1 == n0, f"Phase 1 changed N: {n0} -> {n1}"
    p1_dk = k1 - k0
    if no_growth:
        t2, ain, aout = t1, 0, 0
        counts = {"expand": 0, "absorb": 0, "sprout": 0, "apoptosis": 0, "new_parent_K": 0}
    else:
        t2, ain, aout, counts = step_phase2(t1, rule, freeze)
    n2, k2 = tree_nk(t2)
    assert n2 >= 1 and k2 >= 1, f"Invariant failed for {rule}: N={n2}, K={k2}"
    assert n2 - n1 == counts["expand"] + counts["sprout"] - counts["absorb"] - counts["apoptosis"]
    assert k2 - k1 == counts["sprout"] - counts["apoptosis"] + counts["new_parent_K"]
    counts["phase1_dK"] = p1_dk
    return t2, rin + ain, rout + aout, (1 if t2 != t else 0), (n2 >= N_MAX), counts


def normal_rotate(t, path: str, side: int):
    if path == "":
        l, r = t
        return (l[0], (l[1], r)) if side == 0 else ((l, r[0]), r[1])
    if path[0] == "0":
        return (normal_rotate(t[0], path[1:], side), t[1])
    return (t[0], normal_rotate(t[1], path[1:], side))


def install_probe(t, probe: int):
    return (K_NODE, t) if probe == 0 else (t, K_NODE)


def verify_hand_traces() -> None:
    K = "(..)"
    U = "(.(..))"
    V = "((..).)"
    D = "((..)(..))"
    W = f"({U}.)"
    X = f"(.{U})"
    Y = f"({V}.)"
    Z = f"(.{V})"
    F = f"({W}.)"
    G = f"({X}.)"
    H = f"(.{X})"
    I = f"(.{W})"
    tables = [
        ("G4a", [(K, U), (V, W), (X, H), (G, f"((.{D}).)"), (f"(.(.{D}))", f"(.(.({U}{K})))")]),
        ("G4b", [(K, U), (V, W), (X, H), (G, f"((.{D}).)"), (f"(.(.{D}))", f"(.(.({U}{K})))")]),
        ("G4c", [(K, U), (V, W), (D, D), (Y, F), (I, Z)]),
    ]
    for rule, seq in tables:
        cur = parse_tree(K)
        for i, (em, ee) in enumerate(seq, 1):
            t1, _, _ = step_phase1(cur, rule, False)
            t2, _, _, _ = step_phase2(t1, rule, False)
            assert tree_to_str(t1) == em, f"{rule} step {i} mid: {tree_to_str(t1)} != {em}"
            assert tree_to_str(t2) == ee, f"{rule} step {i} end: {tree_to_str(t2)} != {ee}"
            cur = t2

    # Isolated Phase 2 apoptosis assertions on (D K)
    dk = parse_tree(f"({D}{K})")
    for rule, exp in [("G4a", D), ("G4b", f"(({U}{K}).)"), ("G4c", f"({D}.)")]:
        out, _, _, _ = step_phase2(dk, rule, False)
        assert tree_to_str(out) == exp, f"Isolated (D K) {rule}: {tree_to_str(out)} != {exp}"
    print("All 15 hand-trace assertions + 3 isolated (D K) apoptosis assertions VERIFIED (0 errors).")


def gap_map(t) -> Tuple[Dict[int, Tuple[int, int]], Dict[str, int]]:
    leaf_idx = 0
    mapping, pmap = {}, {}

    def dfs(node, path: str) -> Tuple[int, int]:
        nonlocal leaf_idx
        if node is None:
            idx = leaf_idx; leaf_idx += 1; return (idx, idx)
        ll, lr = dfs(node[0], path + "0")
        rl, rr = dfs(node[1], path + "1")
        gap = lr + 1
        mapping[gap] = (ll, rr); pmap[path] = gap
        return (ll, rr)

    dfs(t, "")
    return mapping, pmap


def tree_gap_diff(mo: dict, md: dict, exclude: Optional[Set[int]] = None) -> Tuple[int, int]:
    if exclude:
        o = {k: v for k, v in mo.items() if k not in exclude}
        d = {k: v for k, v in md.items() if k not in exclude}
    else:
        o, d = mo, md
    denom = max(len(o), len(d))
    same = sum(1 for k, v in o.items() if d.get(k) == v)
    return denom - same, denom


def path_dist(p1: str, p2: str) -> int:
    lcp = 0
    lim = min(len(p1), len(p2))
    while lcp < lim and p1[lcp] == p2[lcp]:
        lcp += 1
    return len(p1) + len(p2) - 2 * lcp


def base_target(t) -> Optional[Tuple[str, int, int]]:
    best = None; order = 0

    def dfs(node, path: str, depth: int) -> None:
        nonlocal best, order
        if node is None: return
        my_ord = order; order += 1
        l, r = node
        if depth >= 3 and (l is not None or r is not None):
            side = 0 if l is not None else 1
            cand = (-depth, my_ord, path, side)
            if best is None or cand < best: best = cand
        dfs(l, path + "0", depth + 1); dfs(r, path + "1", depth + 1)

    dfs(t, "", 0)
    return (best[2], best[3], -best[0]) if best is not None else None


def injured_target(t, init_six_paths: Sequence[str]) -> Optional[Tuple[str, int, int, int]]:
    best = None; order = 0

    def dfs(node, path: str, depth: int) -> None:
        nonlocal best, order
        if node is None: return
        my_ord = order; order += 1
        l, r = node
        if depth >= 3:
            for side, child in ((0, l), (1, r)):
                if child is None: continue
                cpath = path + str(side)
                md = min(min(path_dist(path, ep), path_dist(cpath, ep)) for ep in init_six_paths)
                cand = (-depth, -md, my_ord, side, path, side)
                if best is None or cand < best: best = cand
        dfs(l, path + "0", depth + 1); dfs(r, path + "1", depth + 1)

    dfs(t, "", 0)
    return (best[4], best[5], -best[0], -best[1]) if best is not None else None


def classify_damage_at(d, diffs, denoms, outsides, peak_16, repeat, exploded_at) -> str:
    if exploded_at is not None and exploded_at <= d: return f"chaotic_blender_{d}"
    df = diffs[d] if d < len(diffs) else None
    dn = denoms[d] if d < len(denoms) else None
    oa = outsides[d] if d < len(outsides) else None
    if df is None or dn is None or 2 * df > dn: return f"chaotic_blender_{d}"
    if repeat is not None and repeat[1] <= d and repeat[2] <= 16: return f"collapsed_{d}"
    if df == 0 and peak_16 is not None and peak_16 > 0: return f"self_healed_{d}"
    if df > 0 and 100 * df <= 35 * dn and oa is not None and oa > 0: return f"true_localized_{d}"
    if oa == 0: return f"dead_island_{d}"
    return f"intermediate_{d}"


def run_damage(rule, variant, orig_states, orig_sigs, dmg_init, excl, max_d, ev_ctx, explosions):
    cur = dmg_init; seen = {cur: 0}; repeat = None; exploded_at = None
    n0, k0 = tree_nk(cur)
    if n0 >= N_MAX:
        exploded_at = 0
        explosions.append({**ev_ctx, "phase": "damage", "t": DMG_T, "N": n0, "K": k0})
    diffs, denoms, outsides, spreads, sig_devs = [], [], [], [], []
    first_equal = None; dmg_states = [cur]
    for d in range(max_d + 1):
        if d > 0:
            if exploded_at is not None:
                diffs.append(None); denoms.append(None); outsides.append(None); spreads.append(None); sig_devs.append(None); continue
            cur, _, _, _, exp, _ = step_rule(cur, rule, variant)
            dmg_states.append(cur)
            if exp:
                exploded_at = d
                nd, kd = tree_nk(cur)
                explosions.append({**ev_ctx, "phase": "damage", "t": DMG_T + d, "N": nd, "K": kd})
                diffs.append(None); denoms.append(None); outsides.append(None); spreads.append(None); sig_devs.append(None); continue
            if repeat is None and cur in seen: repeat = [seen[cur], d, d - seen[cur]]
            elif cur not in seen: seen[cur] = d
        if exploded_at is not None:
            diffs.append(None); denoms.append(None); outsides.append(None); spreads.append(None); sig_devs.append(None); continue
        orig_s = orig_states[DMG_T + d]
        if d > 0 and first_equal is None and cur == orig_s: first_equal = d
        mo, _ = gap_map(orig_s); md, _ = gap_map(cur)
        df, dn = tree_gap_diff(mo, md); oa, _ = tree_gap_diff(mo, md, exclude=excl)
        diffs.append(df); denoms.append(dn); outsides.append(oa)
        spreads.append(df / dn if dn > 0 else 0.0)
        sig_devs.append(1 if sig_tree(cur) != orig_sigs[DMG_T + d] else 0)
    peak_16 = max((x for x in spreads[:17] if x is not None), default=None)
    cls_map = {str(dd): classify_damage_at(dd, diffs, denoms, outsides, peak_16, repeat, exploded_at) for dd in (64, 128, 256) if dd <= max_d}
    return {
        "dmg_states": dmg_states, "exploded_at": exploded_at, "repeat": repeat,
        "peak_16": peak_16, "first_equal": first_equal,
        "sig_dev_steps": sum(x for x in sig_devs if x is not None),
        "diffs": diffs, "denoms": denoms, "outsides": outsides,
        "spreads": spreads, "sig_devs": sig_devs, "classes": cls_map,
    }


def read_channels(rule, variant, state, delay, include_N, ev_ctx, explosions):
    n0, _ = tree_nk(state)
    if n0 >= N_MAX:
        return {"status": "exploded_before_delay", "state": tree_to_str(state), "N": "", "P0": "", "P1": ""}
    bad = False; n_str = ""
    if include_N:
        cur = state; frames = []
        for k in range(1, 33):
            cur, _, _, _, exp, _ = step_rule(cur, rule, variant)
            if exp:
                nd, kd = tree_nk(cur)
                explosions.append({**ev_ctx, "phase": "N", "t": delay + k, "N": nd, "K": kd})
                bad = True; break
            frames.append(sig_tree(cur))
        if len(frames) == 32: n_str = "".join(frames)
    p_strs = {}
    for pi, pname in ((0, "P0"), (1, "P1")):
        pc = install_probe(state, pi)
        np0, kp0 = tree_nk(pc)
        if np0 >= N_MAX:
            explosions.append({**ev_ctx, "phase": pname, "t": delay, "N": np0, "K": kp0})
            bad = True; p_strs[pname] = ""; continue
        frames = []; ok = True
        for k in range(1, 17):
            pc, _, _, _, exp, _ = step_rule(pc, rule, variant)
            if exp:
                nd, kd = tree_nk(pc)
                explosions.append({**ev_ctx, "phase": pname, "t": delay + k, "N": nd, "K": kd})
                bad = True; ok = False; break
            frames.append(sig_tree(pc))
        p_strs[pname] = "".join(frames) if ok else ""
    return {"status": "exploded_during_read" if bad else "ok", "state": tree_to_str(state), "N": n_str, "P0": p_strs["P0"], "P1": p_strs["P1"]}


def gen_random_tree(m: int, seed: int):
    rng = random.Random(seed); t = None
    for _ in range(m):
        leaves = []
        def collect(node, path: str):
            if node is None: leaves.append(path); return
            collect(node[0], path + "0"); collect(node[1], path + "1")
        collect(t, "")
        pick = leaves[rng.randrange(len(leaves))]
        def replace(node, p: str):
            if node is None: return K_NODE if p == pick else None
            return (replace(node[0], p + "0"), replace(node[1], p + "1"))
        t = replace(t, "")
    return t


def select_three_sites(t):
    edges = []
    def dfs(node, path: str):
        if node is None: return
        if node[0] is not None: edges.append((path, 0))
        if node[1] is not None: edges.append((path, 1))
        dfs(node[0], path + "0"); dfs(node[1], path + "1")
    dfs(t, "")
    ne = len(edges)
    for i in range(ne):
        p1, s1 = edges[i]; c1 = p1 + str(s1)
        for j in range(i + 1, ne):
            p2, s2 = edges[j]; c2 = p2 + str(s2)
            for k in range(j + 1, ne):
                p3, s3 = edges[k]; c3 = p3 + str(s3)
                if len({p1, c1, p2, c2, p3, c3}) == 6:
                    return [[p1, s1], [p2, s2], [p3, s3]]
    return None


def apply_history(base_t, sites, hbits: str):
    ops = [(-len(sites[i][0]), i, sites[i][0], sites[i][1]) for i, ch in enumerate(hbits) if ch == "1"]
    ops.sort(); cur = base_t
    for _, _, p, s in ops: cur = normal_rotate(cur, p, s)
    return cur


def hamming(s1: str, s2: str) -> int:
    return sum(1 for a, b in zip(s1, s2) if a != b)


def interaction_c(p0_i, p1_i, p0_j, p1_j) -> int:
    return sum((int(a) ^ int(b)) ^ (int(c) ^ int(d)) for a, b, c, d in zip(p0_i, p1_i, p0_j, p1_j))


def evolve_trajectory(rule, variant, init_t, max_t, ev_ctx, explosions):
    states = [init_t]
    n0, k0 = tree_nk(init_t)
    n_seq, k_seq, sigs, inners, outers, changes = [n0], [k0], [sig_tree(init_t)], [0], [0], [0]
    ledger = {"expand": 0, "absorb": 0, "sprout": 0, "apoptosis": 0, "new_parent_K": 0, "phase1_dK": 0}
    seen = {init_t: 0}; repeat = None; exploded_at = None
    if n0 >= N_MAX:
        exploded_at = 0
        explosions.append({**ev_ctx, "phase": "natural", "t": 0, "N": n0, "K": k0})
    else:
        cur = init_t
        for t in range(max_t):
            cur, inn, out, chg, exp, cnt = step_rule(cur, rule, variant)
            tn = t + 1; nn, kk = tree_nk(cur)
            for lk in ledger: ledger[lk] += cnt[lk]
            states.append(cur); n_seq.append(nn); k_seq.append(kk); sigs.append(sig_tree(cur))
            inners.append(inn); outers.append(out); changes.append(chg)
            if exp:
                exploded_at = tn
                explosions.append({**ev_ctx, "phase": "natural", "t": tn, "N": nn, "K": kk})
                break
            if repeat is None and cur in seen: repeat = [seen[cur], tn, tn - seen[cur]]
            elif cur not in seen: seen[cur] = tn
    return {
        "states": states, "n_seq": n_seq, "k_seq": k_seq, "sigs": sigs,
        "inners": inners, "outers": outers, "changes": changes,
        "repeat": repeat, "exploded_at": exploded_at, "term_t": len(states) - 1,
        "ledger": ledger,
    }


def classify_at_cutoff(rule, variant, tr, h, ev_ctx, explosions):
    exp = tr["exploded_at"]
    if exp is not None and exp <= h: return {"classification": "runaway_explosion", "halves": None, "witness": [None, None]}
    if h > tr["term_t"]: return {"classification": "missing", "halves": None, "witness": [None, None]}
    late_chg = sum(tr["changes"][h - 127:h + 1])
    rep = tr["repeat"]; rep_in = (rep is not None and rep[1] <= h)
    if (rep_in and rep[2] == 1) or late_chg == 0: return {"classification": "frozen", "halves": None, "witness": [None, None]}
    if rep_in and 2 <= rep[2] <= 16: return {"classification": "short_cycle", "halves": None, "witness": [None, None]}
    u1, u2 = h - 128, h - 64
    h1_in = sum(1 for x in tr["inners"][u1 + 1:u1 + 65] if x > 0)
    h2_in = sum(1 for x in tr["inners"][u2 + 1:u2 + 65] if x > 0)
    h1_sg = sum(1 for t in range(u1 + 1, u1 + 65) if tr["sigs"][t] != tr["sigs"][t - 1])
    h2_sg = sum(1 for t in range(u2 + 1, u2 + 65) if tr["sigs"][t] != tr["sigs"][t - 1])
    wits = [None, None]
    for hi, u in enumerate((u1, u2)):
        for t0 in range(u, u + 61):
            cw, _, _, _, expw, _ = step_rule(tr["states"][t0], rule, variant, skip_inner_once=True)
            if expw:
                nw, kw = tree_nk(cw)
                explosions.append({**ev_ctx, "phase": f"skip_witness_{h}", "t": t0 + 1, "N": nw, "K": kw})
                continue
            fdiv = None
            for k in range(1, 5):
                if sig_tree(cw) != tr["sigs"][t0 + k]:
                    fdiv = t0 + k; break
                if k < 4:
                    cw, _, _, _, expw, _ = step_rule(cw, rule, variant)
                    if expw:
                        nw, kw = tree_nk(cw)
                        explosions.append({**ev_ctx, "phase": f"skip_witness_{h}", "t": t0 + k + 1, "N": nw, "K": kw})
                        break
            if fdiv is not None:
                wits[hi] = [t0, fdiv]; break
    ok = (h1_in >= 8 and h2_in >= 8 and h1_sg >= 1 and h2_sg >= 1 and wits[0] is not None and wits[1] is not None)
    return {"classification": "living_folded" if ok else "unresolved", "halves": [[h1_in, h1_sg], [h2_in, h2_sg]], "witness": wits}


def main() -> None:
    verify_hand_traces()
    inputs = json.loads((SPEC_DIR / "inputs.json").read_text(encoding="utf-8"))
    with (SPEC_DIR / "cases.csv").open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    expected_minimal = {
        "s00": "(..)", "s01": "(.(..))", "s02": "((..).)",
        "s03": "((..)(..))", "s04": "(((..).).)", "s05": "(.((..).))",
    }
    in_failures = []
    for it in inputs:
        iid = it["id"]
        if iid in expected_minimal:
            if it["base"] != expected_minimal[iid]: in_failures.append(f"{iid}:minimal_mismatch")
        else:
            if tree_to_str(gen_random_tree(it["m"], it["seed"])) != it["base"]: in_failures.append(f"{iid}:gen_mismatch")
        if it.get("histories"):
            bt = parse_tree(it["base"])
            if select_three_sites(bt) != it["sites"]: in_failures.append(f"{iid}:sites_mismatch")
            for hk in HIST_KEYS:
                if tree_to_str(apply_history(bt, it["sites"], hk)) != it["histories"][hk]: in_failures.append(f"{iid}:hist_{hk}_mismatch")
    print(f"Input checks: total={len(inputs)}, failures={len(in_failures)}")

    explosions: List[dict] = []
    trajectories_meta: List[dict] = []
    base_damage: List[dict] = []
    inj_damage: List[dict] = []
    readings_map: Dict[Tuple[str, str, str, str, str, int], dict] = {}
    group_metrics: List[dict] = []
    ledgers: List[dict] = []
    d_results: Dict[Tuple[str, str, str], dict] = {}
    a_cutoffs, a_base_dmg, a_trajs, b_reads = {}, {}, {}, {}

    for rule in RULES:
        for it in inputs:
            iid = it["id"]
            ev_ctx = {"rule": rule, "queue": "A", "input_id": iid, "variant": "main", "history": "base"}
            tr = evolve_trajectory(rule, "main", parse_tree(it["base"]), T_LONG, ev_ctx, explosions)
            a_trajs[(rule, iid)] = tr
            ledgers.append({"rule": rule, "queue": "A", "input_id": iid, "history": "base", **tr["ledger"]})
            cut_res = {str(h): classify_at_cutoff(rule, "main", tr, h, ev_ctx, explosions) for h in CUTOFFS}
            a_cutoffs[(rule, iid)] = cut_res
            trajectories_meta.append({
                "rule": rule, "queue": "A", "input_id": iid, "variant": "main", "history": "base",
                "term_t": tr["term_t"], "exploded_at": tr["exploded_at"], "repeat": tr["repeat"],
                "N_init": tr["n_seq"][0], "N_max": max(tr["n_seq"]), "N_min": min(tr["n_seq"]), "N_end": tr["n_seq"][-1],
                "K_init": tr["k_seq"][0], "K_max": max(tr["k_seq"]), "K_min": min(tr["k_seq"]), "K_end": tr["k_seq"][-1],
                "cutoffs": cut_res, "ledger": tr["ledger"],
            })
            do_dmg = (it["m"] == 12) or (iid.startswith("s") and cut_res["384"]["classification"] == "living_folded")
            if do_dmg:
                if tr["exploded_at"] is not None and tr["exploded_at"] <= DMG_T:
                    drec = {"rule": rule, "queue": "A", "input_id": iid, "variant": "main", "history": "base",
                            "status": "exploded_before_damage", "target": None, "exclude": None,
                            "classes": {"64": "chaotic_blender_64", "128": "chaotic_blender_128", "256": "chaotic_blender_256"}}
                else:
                    s384 = tr["states"][DMG_T]; tgt = base_target(s384)
                    if tgt is None:
                        drec = {"rule": rule, "queue": "A", "input_id": iid, "variant": "main", "history": "base",
                                "status": "no_target", "target": None, "exclude": None,
                                "classes": {"64": "no_target", "128": "no_target", "256": "no_target"}}
                    else:
                        p, sd, dep = tgt; _, pmap = gap_map(s384); excl = {pmap[p], pmap[p + str(sd)]}
                        rd = run_damage(rule, "main", tr["states"], tr["sigs"], normal_rotate(s384, p, sd), excl, 256, ev_ctx, explosions)
                        drec = {
                            "rule": rule, "queue": "A", "input_id": iid, "variant": "main", "history": "base",
                            "status": "ok", "target": [p, sd, dep], "exclude": sorted(excl),
                            "exploded_at": rd["exploded_at"], "repeat": rd["repeat"],
                            "peak_16": rd["peak_16"], "first_equal": rd["first_equal"],
                            "sig_dev_steps": rd["sig_dev_steps"],
                            "spread_16": rd["spreads"][16], "spread_64": rd["spreads"][64],
                            "spread_128": rd["spreads"][128], "spread_256": rd["spreads"][256],
                            "outside_64": rd["outsides"][64], "outside_128": rd["outsides"][128], "outside_256": rd["outsides"][256],
                            "classes": rd["classes"], "diffs": rd["diffs"], "denoms": rd["denoms"], "outsides": rd["outsides"],
                        }
                base_damage.append(drec); a_base_dmg[(rule, iid)] = drec

        for it in inputs:
            if not it.get("histories"): continue
            iid = it["id"]
            init_six = [x for p, s in it["sites"] for x in (p, p + str(s))]
            b_clean_by_d = {d: {} for d in B_DELAYS}
            c_inj_by_h, c_dmg_by_h = {}, {}
            for hk in HIST_KEYS:
                ev_b = {"rule": rule, "queue": "B", "input_id": iid, "variant": "main", "history": hk}
                tr = evolve_trajectory(rule, "main", parse_tree(it["histories"][hk]), 1056, ev_b, explosions)
                ledgers.append({"rule": rule, "queue": "B", "input_id": iid, "history": hk, **tr["ledger"]})
                trajectories_meta.append({
                    "rule": rule, "queue": "B", "input_id": iid, "variant": "main", "history": hk,
                    "term_t": tr["term_t"], "exploded_at": tr["exploded_at"], "repeat": tr["repeat"],
                    "N_init": tr["n_seq"][0], "N_max": max(tr["n_seq"]), "N_min": min(tr["n_seq"]), "N_end": tr["n_seq"][-1],
                    "K_init": tr["k_seq"][0], "K_max": max(tr["k_seq"]), "K_min": min(tr["k_seq"]), "K_end": tr["k_seq"][-1],
                    "ledger": tr["ledger"],
                })
                for d in B_DELAYS:
                    rd = {"status": "exploded_before_delay", "state": "", "N": "", "P0": "", "P1": ""} if (tr["exploded_at"] is not None and tr["exploded_at"] <= d) else read_channels(rule, "main", tr["states"][d], d, True, ev_b, explosions)
                    b_clean_by_d[d][hk] = rd; b_reads[(rule, iid, hk, d)] = rd; readings_map[(rule, "B", iid, "main", hk, d)] = rd

                ev_c = {"rule": rule, "queue": "C", "input_id": iid, "variant": "main", "history": hk}
                if tr["exploded_at"] is not None and tr["exploded_at"] <= DMG_T:
                    rd_c = {"status": "exploded_before_delay", "state": "", "N": "", "P0": "", "P1": ""}
                    drec = {"rule": rule, "queue": "C", "input_id": iid, "variant": "main", "history": hk,
                            "status": "exploded_before_damage", "target": None, "exclude": None, "classes": {"128": "chaotic_blender_128"}}
                else:
                    s384 = tr["states"][DMG_T]; tgt = injured_target(s384, init_six)
                    if tgt is None:
                        rd_c = {"status": "no_target", "state": "", "N": "", "P0": "", "P1": ""}
                        drec = {"rule": rule, "queue": "C", "input_id": iid, "variant": "main", "history": hk,
                                "status": "no_target", "target": None, "exclude": None, "classes": {"128": "no_target"}}
                    else:
                        p, sd, dep, md = tgt; _, pmap = gap_map(s384); excl = {pmap[p], pmap[p + str(sd)]}
                        rd = run_damage(rule, "main", tr["states"], tr["sigs"], normal_rotate(s384, p, sd), excl, 128, ev_c, explosions)
                        drec = {
                            "rule": rule, "queue": "C", "input_id": iid, "variant": "main", "history": hk,
                            "status": "ok", "target": [p, sd, dep, md], "exclude": sorted(excl),
                            "exploded_at": rd["exploded_at"], "repeat": rd["repeat"],
                            "peak_16": rd["peak_16"], "first_equal": rd["first_equal"],
                            "sig_dev_steps": rd["sig_dev_steps"],
                            "spread_16": rd["spreads"][16], "spread_64": rd["spreads"][64],
                            "spread_128": rd["spreads"][128], "outside_128": rd["outsides"][128],
                            "classes": rd["classes"], "diffs": rd["diffs"], "denoms": rd["denoms"], "outsides": rd["outsides"],
                        }
                        rd_c = {"status": "exploded_before_delay", "state": "", "N": "", "P0": "", "P1": ""} if rd["exploded_at"] is not None else read_channels(rule, "main", rd["dmg_states"][128], 512, True, ev_c, explosions)
                c_inj_by_h[hk] = rd_c; c_dmg_by_h[hk] = drec; inj_damage.append(drec)
                readings_map[(rule, "C", iid, "main", hk, 512)] = rd_c

            def ch_stats(seqs):
                d8 = len(set(seqs))
                ds = [hamming(seqs[i], seqs[j]) for i, j in PAIRS_28]
                return {"distinct_8": d8, "log2_distinct": math.log2(d8), "pair_sum": sum(ds), "pair_mean": sum(ds) / 28.0, "nonzero_pairs": sum(1 for x in ds if x > 0)}

            b_stats = {}
            for d in B_DELAYS:
                rds = [b_clean_by_d[d][hk] for hk in HIST_KEYS]
                if any(r["status"] != "ok" for r in rds):
                    b_stats[str(d)] = {"complete": False, "state_distinct": len({r["state"] for r in rds if r["state"]})}; continue
                ns, p0s, p1s = [r["N"] for r in rds], [r["P0"] for r in rds], [r["P1"] for r in rds]
                js = [p0s[i] + p1s[i] for i in range(8)]
                cv = [interaction_c(p0s[i], p1s[i], p0s[j], p1s[j]) for i, j in PAIRS_28]
                b_stats[str(d)] = {
                    "complete": True, "state_distinct": len({r["state"] for r in rds}),
                    "N": ch_stats(ns), "P0": ch_stats(p0s), "P1": ch_stats(p1s), "J": ch_stats(js),
                    "C_nonzero_pairs": sum(1 for x in cv if x > 0), "C_sum": sum(cv), "C_mean": sum(cv) / 28.0,
                }

            ref_rds = [b_clean_by_d[512][hk] for hk in HIST_KEYS]
            inj_rds = [c_inj_by_h[hk] for hk in HIST_KEYS]
            dmg_cls = [c_dmg_by_h[hk]["classes"]["128"] for hk in HIST_KEYS]
            ref_complete = all(r["status"] == "ok" for r in ref_rds)
            inj_complete = all(r["status"] == "ok" for r in inj_rds)
            c_channels = {}
            for ch in ("N", "P0", "P1", "J"):
                if not ref_complete:
                    c_channels[ch] = {"ref_complete": False, "inj_complete": inj_complete, "strict_hits": 0, "shared_hits": 0.0}; continue
                c_seqs = [ref_rds[i]["P0"] + ref_rds[i]["P1"] for i in range(8)] if ch == "J" else [ref_rds[i][ch] for i in range(8)]
                i_seqs = [(inj_rds[i]["P0"] + inj_rds[i]["P1"] if ch == "J" else inj_rds[i][ch]) if inj_rds[i]["status"] == "ok" else None for i in range(8)]
                strict = 0; shared = 0.0; exact = 0; nns = []
                for i in range(8):
                    if i_seqs[i] is None: nns.append(None); continue
                    ds = [hamming(i_seqs[i], c_seqs[j]) for j in range(8)]
                    mn = min(ds); nb = [j for j in range(8) if ds[j] == mn]
                    nns.append(nb)
                    if i_seqs[i] == c_seqs[i]: exact += 1
                    if nb == [i]: strict += 1; shared += 1.0
                    elif i in nb: shared += 1.0 / len(nb)
                d_clean = len(set(c_seqs)); d_inj = len({x for x in i_seqs if x is not None})
                all_healed = inj_complete and all(c == "self_healed_128" for c in dmg_cls)
                c_channels[ch] = {
                    "ref_complete": True, "inj_complete": inj_complete,
                    "clean_distinct": d_clean, "damaged_distinct": d_inj,
                    "strict_hits": strict, "shared_hits": shared, "exact_same": exact,
                    "nearest_neighbors": nns,
                    "amnesic_self_heal": (all_healed and d_inj == 1),
                    "new_collapse_to_single": (inj_complete and d_clean > 1 and d_inj == 1),
                }
            group_metrics.append({"rule": rule, "input_id": iid, "B": b_stats, "C": {"ref_complete": ref_complete, "inj_complete": inj_complete, "dmg_classes_128": dmg_cls, "channels": c_channels}})

        for it in inputs:
            if not it.get("histories"): continue
            iid = it["id"]
            r000, r001 = b_reads[(rule, iid, "000", 512)], b_reads[(rule, iid, "001", 512)]
            readings_map[(rule, "D", iid, "main", "000", 512)] = {"status": r000["status"], "state": r000["state"], "N": "", "P0": r000["P0"], "P1": r000["P1"]}
            readings_map[(rule, "D", iid, "main", "001", 512)] = {"status": r001["status"], "state": r001["state"], "N": "", "P0": r001["P0"], "P1": r001["P1"]}
            c_hit_m = (r000["status"] == "ok" and r001["status"] == "ok" and interaction_c(r000["P0"], r000["P1"], r001["P0"], r001["P1"]) > 0)
            liv_m = (a_cutoffs[(rule, iid)]["512"]["classification"] == "living_folded")
            loc_m = liv_m and (a_base_dmg[(rule, iid)]["classes"]["64"] == "true_localized_64")
            d_results[(rule, "main", iid)] = {"C_hit": c_hit_m, "living_512": liv_m, "loc_64": loc_m}

            for var in ("freeze_inner", "no_growth"):
                trs = {}
                for hk in ("000", "001"):
                    ev_d = {"rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": hk}
                    tr = evolve_trajectory(rule, var, parse_tree(it["histories"][hk]), 512, ev_d, explosions)
                    trs[hk] = tr
                    trajectories_meta.append({
                        "rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": hk,
                        "term_t": tr["term_t"], "exploded_at": tr["exploded_at"], "repeat": tr["repeat"],
                        "N_init": tr["n_seq"][0], "N_max": max(tr["n_seq"]), "N_min": min(tr["n_seq"]), "N_end": tr["n_seq"][-1],
                        "K_init": tr["k_seq"][0], "K_max": max(tr["k_seq"]), "K_min": min(tr["k_seq"]), "K_end": tr["k_seq"][-1],
                    })
                    rd = {"status": "exploded_before_delay", "state": "", "N": "", "P0": "", "P1": ""} if (tr["exploded_at"] is not None and tr["exploded_at"] <= 512) else read_channels(rule, var, tr["states"][512], 512, False, ev_d, explosions)
                    readings_map[(rule, "D", iid, var, hk, 512)] = rd
                tr0 = trs["000"]; ev_d0 = {"rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": "000"}
                liv_v = (classify_at_cutoff(rule, var, tr0, 512, ev_d0, explosions)["classification"] == "living_folded")
                loc_v = False
                if tr0["exploded_at"] is not None and tr0["exploded_at"] <= DMG_T:
                    drec = {"rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": "000", "status": "exploded_before_damage", "target": None, "exclude": None, "classes": {"64": "chaotic_blender_64"}}
                else:
                    s384 = tr0["states"][DMG_T]; tgt = base_target(s384)
                    if tgt is None:
                        drec = {"rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": "000", "status": "no_target", "target": None, "exclude": None, "classes": {"64": "no_target"}}
                    else:
                        p, sd, dep = tgt; _, pmap = gap_map(s384); excl = {pmap[p], pmap[p + str(sd)]}
                        rd_dmg = run_damage(rule, var, tr0["states"], tr0["sigs"], normal_rotate(s384, p, sd), excl, 64, ev_d0, explosions)
                        drec = {"rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": "000", "status": "ok",
                                "target": [p, sd, dep], "exclude": sorted(excl), "exploded_at": rd_dmg["exploded_at"], "repeat": rd_dmg["repeat"],
                                "peak_16": rd_dmg["peak_16"], "first_equal": rd_dmg["first_equal"], "sig_dev_steps": rd_dmg["sig_dev_steps"],
                                "spread_16": rd_dmg["spreads"][16], "spread_64": rd_dmg["spreads"][64], "outside_64": rd_dmg["outsides"][64],
                                "classes": rd_dmg["classes"], "diffs": rd_dmg["diffs"], "denoms": rd_dmg["denoms"], "outsides": rd_dmg["outsides"]}
                        loc_v = liv_v and (rd_dmg["classes"]["64"] == "true_localized_64")
                base_damage.append(drec)
                rd0, rd1 = readings_map[(rule, "D", iid, var, "000", 512)], readings_map[(rule, "D", iid, var, "001", 512)]
                c_hit_v = (rd0["status"] == "ok" and rd1["status"] == "ok" and interaction_c(rd0["P0"], rd0["P1"], rd1["P0"], rd1["P1"]) > 0)
                d_results[(rule, var, iid)] = {"C_hit": c_hit_v, "living_512": liv_v, "loc_64": loc_v}

    out_cols = ["rule", "queue", "input_id", "variant", "history", "delay", "duration", "status", "state", "N", "P0", "P1"]
    rcnt = 0
    with (HERE / "readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols)
        w.writeheader()
        for c in cases:
            if c["queue"] == "A": continue
            rd = readings_map[(c["rule"], c["queue"], c["input_id"], c["variant"], c["history"], int(c["delay"]))]
            row = dict(c); row.update(rd)
            w.writerow(row); rcnt += 1
    print(f"readings.csv written: {rcnt} rows, trajectories={len(trajectories_meta)}, ledgers={len(ledgers)}, total explosions={len(explosions)}")

    g2b_unrep_30 = sum(1 for it in inputs if it["id"].startswith("r") and a_trajs[("G2b", it["id"])]["exploded_at"] is None and (a_trajs[("G2b", it["id"])]["repeat"] is None or a_trajs[("G2b", it["id"])]["repeat"][1] > 2048))
    verdicts, rule_summaries = {}, {}
    for rule in RULES:
        single_k = ["s00", "s01", "s02", "s04", "s05"]
        g1_pass = g1_partial = False
        for sid in single_k:
            tr = a_trajs[(rule, sid)]
            if tr["exploded_at"] is None and max(tr["k_seq"]) >= 3 and tr["k_seq"][-1] >= 2:
                if a_cutoffs[(rule, sid)]["2048"]["classification"] == "living_folded": g1_pass = True
                else: g1_partial = True
        v1 = "FAIL" if rule == "G2b" else ("PASS" if g1_pass else ("PARTIAL" if g1_partial else "FAIL"))

        a_nat_exp = sum(1 for it in inputs if a_trajs[(rule, it["id"])]["exploded_at"] is not None)
        b_nat_exp = sum(1 for t in trajectories_meta if t["rule"] == rule and t["queue"] == "B" and t["exploded_at"] is not None)
        unrep_30 = sum(1 for it in inputs if it["id"].startswith("r") and a_trajs[(rule, it["id"])]["exploded_at"] is None and (a_trajs[(rule, it["id"])]["repeat"] is None or a_trajs[(rule, it["id"])]["repeat"][1] > 2048))
        unrep_12 = sum(1 for it in inputs if it["m"] == 12 and a_trajs[(rule, it["id"])]["exploded_at"] is None and (a_trajs[(rule, it["id"])]["repeat"] is None or a_trajs[(rule, it["id"])]["repeat"][1] > 2048))
        v2 = "FAIL" if (a_nat_exp > 0 or b_nat_exp > 5) else ("PASS" if (a_nat_exp == 0 and b_nat_exp == 0 and unrep_30 > g2b_unrep_30) else "PARTIAL")

        gms = [g for g in group_metrics if g["rule"] == rule]
        c_stats = {}
        for ch in ("N", "J"):
            ref_c = [g["C"]["channels"][ch] for g in gms if g["C"]["channels"][ch]["ref_complete"]]
            c_stats[ch] = {
                "strict_hits": sum(x["strict_hits"] for x in ref_c),
                "shared_hits": sum(x["shared_hits"] for x in ref_c),
                "clean_mean_distinct": sum(x["clean_distinct"] for x in ref_c) / 15.0,
                "damaged_mean_distinct": sum(x["damaged_distinct"] for x in ref_c if x["inj_complete"]) / 15.0,
                "amnesic_self_heal_groups": sum(1 for x in ref_c if x["amnesic_self_heal"]),
            }
        cn, cj = c_stats["N"], c_stats["J"]
        if (cn["strict_hits"] >= 72 and cj["strict_hits"] >= 72 and cn["damaged_mean_distinct"] >= 4 and cj["damaged_mean_distinct"] >= 4 and cn["damaged_mean_distinct"] >= 0.9 * cn["clean_mean_distinct"] and cj["damaged_mean_distinct"] >= 0.9 * cj["clean_mean_distinct"] and cn["amnesic_self_heal_groups"] == 0 and cj["amnesic_self_heal_groups"] == 0):
            v3 = "PASS"
        elif cn["strict_hits"] < 54 or cj["strict_hits"] < 54 or cn["amnesic_self_heal_groups"] > 0 or cj["amnesic_self_heal_groups"] > 0:
            v3 = "FAIL"
        else:
            v3 = "PARTIAL"

        abl_counts = {var: {k: sum(1 for it in inputs if it.get("histories") and d_results[(rule, var, it["id"])][k]) for k in ("C_hit", "living_512", "loc_64")} for var in ("main", "freeze_inner", "no_growth")}
        diffs_abl = {k: abl_counts["main"][k] - max(abl_counts["freeze_inner"][k], abl_counts["no_growth"][k]) for k in ("C_hit", "living_512", "loc_64")}
        md = max(diffs_abl.values())
        v4 = "PASS" if md >= 2 else ("PARTIAL" if md == 1 else "FAIL")

        verdicts[rule] = {"minimal": v1, "long_safety": v2, "memory": v3, "ablation": v4}
        rule_summaries[rule] = {
            "a_natural_explosions": a_nat_exp, "b_natural_explosions": b_nat_exp,
            "unrepeated_30": unrep_30, "unrepeated_12": unrep_12,
            "classes_2048": dict(Counter(a_cutoffs[(rule, it["id"])]["2048"]["classification"] for it in inputs)),
            "injured": c_stats, "ablation": abl_counts, "ablation_diffs": diffs_abl,
        }

    (HERE / "blind_summary.json").write_text(json.dumps({
        "input_failures": in_failures, "readings_rows": rcnt, "trajectories_count": len(trajectories_meta),
        "ledgers_count": len(ledgers), "total_explosions": len(explosions),
        "verdicts": verdicts, "rules": rule_summaries,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "blind_trajectories.json").write_text(json.dumps(trajectories_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "blind_diagnostics.json").write_text(json.dumps({
        "explosions": explosions, "ledgers": ledgers,
        "base_damage": base_damage, "injured_damage": inj_damage, "groups": group_metrics,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== VERDICTS ===")
    for r, v in verdicts.items():
        rs = rule_summaries[r]
        print(f"  {r}: {v} | a_exp={rs['a_natural_explosions']}, b_exp={rs['b_natural_explosions']}, unrep30={rs['unrepeated_30']}, inj=({rs['injured']['N']['strict_hits']},{rs['injured']['J']['strict_hits']}), abl_diffs={rs['ablation_diffs']}")
    print("\nDone.")


if __name__ == "__main__":
    main()
