#!/usr/bin/env python3
"""Independent blind-review simulator for atom/round13 (S1b, S1f, S1h, S1g).

Implemented solely from blind_input/{DESIGN.md, REVIEW.md, inputs.json, cases.csv}
using only the Python 3 standard library. Does NOT access atom/round13/ reference files,
atom/round13_analysis/, or any other round directory.
"""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

HERE = Path(__file__).resolve().parent
IN_DIR = HERE / "blind_input"

N_MAX = 128
T_LONG = 2048
CUTOFFS = (384, 512, 1024, 2048)
B_DELAYS = (256, 512, 1024)
DMG_T = 384
RULES = ("S1b", "S1f", "S1h", "S1g")
G2B_FROZEN_UNREP_30 = 3
HIST_KEYS = [f"{i:03b}" for i in range(8)]
PAIRS_28 = [(i, j) for i in range(8) for j in range(i + 1, 8)]
K_S0 = (0, None, None)


def parse_ul(s: str):
    idx = 0

    def parse():
        nonlocal idx
        ch = s[idx]
        if ch == ".":
            idx += 1; return None
        if ch == "(":
            idx += 1; l = parse(); r = parse()
            assert s[idx] == ")"; idx += 1
            return (l, r)
        raise ValueError(f"Bad char {ch!r}")

    t = parse(); assert idx == len(s); return t


def parse_s1(s: str):
    idx = 0

    def parse():
        nonlocal idx
        ch = s[idx]
        if ch == ".":
            idx += 1; return None
        if ch == "(":
            idx += 1
            b = int(s[idx]); assert b in (0, 1); idx += 1
            l = parse(); r = parse()
            assert s[idx] == ")"; idx += 1
            return (b, l, r)
        raise ValueError(f"Bad char {ch!r} at {idx} in {s}")

    t = parse(); assert idx == len(s); return t


def s1_to_str(t) -> str:
    if t is None: return "."
    return f"({t[0]}{s1_to_str(t[1])}{s1_to_str(t[2])})"


def s1_strip_bits(t):
    if t is None: return None
    return (s1_strip_bits(t[1]), s1_strip_bits(t[2]))


def s1_all_zero(t) -> bool:
    if t is None: return True
    return t[0] == 0 and s1_all_zero(t[1]) and s1_all_zero(t[2])


def s1_nk(t) -> Tuple[int, int]:
    if t is None: return 0, 0
    if t[1] is None and t[2] is None: return 1, 1
    nl, kl = s1_nk(t[1]); nr, kr = s1_nk(t[2])
    return 1 + nl + nr, kl + kr


def s1_sig(t) -> str:
    if t is None: return "00"
    b, l, r = t
    return f"{b ^ int(l is not None)}{b ^ int(r is not None)}"


def s1_is_K(t) -> bool:
    return t is not None and t[1] is None and t[2] is None


def s1_is_sng(t) -> bool:
    return t is not None and ((t[1] is None) != (t[2] is None))


def s1_is_dbl(t) -> bool:
    return t is not None and t[1] is not None and t[2] is not None


def s1_phase1(t, freeze: bool):
    choices: Dict[str, Optional[str]] = {}
    suppressed: Set[str] = set()

    def mark(node, path: str):
        if node is None: return
        b, l, r = node
        if b == 0:
            ch = "R" if r is not None else ("L" if l is not None else None)
        else:
            ch = "L" if l is not None else ("R" if r is not None else None)
        choices[path] = ch
        if ch == "R": suppressed.add(path + "1")
        elif ch == "L": suppressed.add(path + "0")
        mark(l, path + "0"); mark(r, path + "1")

    mark(t, "")
    rin = rout = 0

    def rebuild(node, path: str):
        nonlocal rin, rout
        if node is None: return None
        ch = choices[path]
        can = (ch is not None) and (path not in suppressed)
        if freeze and path != "": can = False
        b, l, r = node
        if can:
            if path == "": rout += 1
            else: rin += 1
            dbl = 1 if (l is not None and r is not None) else 0
            if ch == "R":
                side = 1
                bc, X, Y = r
                t_bit = b ^ bc ^ 1
                i_bit = (b & bc) ^ dbl ^ side
                A_p = rebuild(l, path + "0")
                X_p = rebuild(X, path + "10")
                Y_p = rebuild(Y, path + "11")
                if Y is None and ((l is None) != (X is None)):
                    if l is None:
                        return (t_bit, (i_bit, A_p, X_p), Y_p)
                    return (t_bit, (i_bit, X_p, Y_p), A_p)
                return (t_bit, (i_bit, A_p, Y_p), X_p)
            else:
                side = 0
                bc, X, Y = l
                t_bit = b ^ bc ^ 1
                i_bit = (b & bc) ^ dbl ^ side
                X_p = rebuild(X, path + "00")
                Y_p = rebuild(Y, path + "01")
                B_p = rebuild(r, path + "1")
                if X is None and ((Y is None) != (r is None)):
                    return (t_bit, B_p, (i_bit, X_p, Y_p))
                return (t_bit, Y_p, (i_bit, X_p, B_p))
        return (b, rebuild(l, path + "0"), rebuild(r, path + "1"))

    return rebuild(t, ""), rin, rout


def allow_apoptosis(rule: str, bk: int, bp: int, x_node) -> bool:
    if rule == "S1b":
        return True
    if rule == "S1f":
        return not (bk == 1 and bp == 1)
    if rule == "S1h":
        return not (bk == 1 and bp == 0)
    if rule == "S1g":
        return not (bk == 1 and s1_is_sng(x_node))
    raise ValueError(rule)


def s1_phase2(t1, rule: str, freeze: bool):
    ain = aout = 0
    rep: Dict[str, object] = {}
    bit_override: Dict[str, int] = {}
    cnt = {"expand": 0, "absorb": 0, "sprout": 0, "apoptosis": 0, "new_parent_K": 0}
    apop_opp = 0
    apop_spared = 0

    def record(top_path: str, val, kind: str):
        nonlocal ain, aout
        if freeze and top_path != "": return
        assert top_path not in rep
        rep[top_path] = val
        cnt[kind] += 1
        if top_path == "": aout += 1
        else: ain += 1

    def decide(node, path: str, anc):
        nonlocal apop_opp, apop_spared
        if node is None: return
        if s1_is_K(node):
            bk = node[0]
            p_ex = len(anc) >= 1
            gp_ex = len(anc) >= 2
            ggp_ex = len(anc) >= 3
            p_dbl = p_ex and s1_is_dbl(anc[-1][1])
            p_sng = p_ex and s1_is_sng(anc[-1][1])
            gp_sng = gp_ex and s1_is_sng(anc[-2][1])
            ggp_sng = ggp_ex and s1_is_sng(anc[-3][1])

            x_node = anc[-1][1][1] if p_ex else None
            is_adj_right = (p_dbl and anc[-1][2] == "1" and (x_node is not None) and (not s1_is_K(x_node)))
            if is_adj_right:
                apop_opp += 1
                bp = anc[-1][1][0]
                if allow_apoptosis(rule, bk, bp, x_node):
                    if not freeze:
                        record(path, None, "apoptosis")
                        p_path = anc[-1][0]
                        assert p_path not in bit_override
                        bit_override[p_path] = bp ^ bk ^ 1
                else:
                    apop_spared += 1
            elif p_dbl:
                pn = anc[-1][1]
                if s1_is_K(pn[1]) and s1_is_K(pn[2]) and anc[-1][2] == "0":
                    record(path, (bk, None, (bk ^ 1, None, None)), "expand")
            elif p_sng and gp_sng and ggp_sng:
                bp = anc[-1][1][0]
                gp_b = anc[-2][1][0]
                if (bk, bp, gp_b) == (1, 1, 1):
                    record(anc[-1][0], (bp, (bk, None, None), (bk ^ 1, None, None)), "sprout")
                else:
                    record(anc[-1][0], (bp ^ bk, None, None), "absorb")
            else:
                record(path, (bk, None, (bk ^ 1, None, None)), "expand")
            return
        decide(node[1], path + "0", anc + [(path, node, "0")])
        decide(node[2], path + "1", anc + [(path, node, "1")])

    decide(t1, "", [])

    def apply(node, path: str):
        if path in rep: return rep[path]
        if node is None: return None
        nb = bit_override.get(path, node[0])
        return (nb, apply(node[1], path + "0"), apply(node[2], path + "1"))

    return apply(t1, ""), ain, aout, cnt, apop_opp, apop_spared


def s1_normal_rotate(t, path: str, side: int):
    if path == "":
        bp, l, r = t
        if side == 0:
            bc, A, B = l
            return (bc, A, (bp, B, r))
        bc, B, C = r
        return (bc, (bp, l, B), C)
    if path[0] == "0":
        return (t[0], s1_normal_rotate(t[1], path[1:], side), t[2])
    return (t[0], t[1], s1_normal_rotate(t[2], path[1:], side))


def install_probe(t, probe: int):
    return (0, K_S0, t) if probe == 0 else (0, t, K_S0)


def step_rule(t, rule: str, variant: str = "main", skip_inner_once: bool = False):
    freeze = (variant == "freeze_inner") or skip_inner_once
    no_growth = (variant == "no_growth")
    n0, k0 = s1_nk(t)
    t1, rin, rout = s1_phase1(t, freeze)
    n1, k1 = s1_nk(t1)
    assert n1 == n0 and k1 == k0
    if no_growth:
        t2, ain, aout = t1, 0, 0
        cnt = {"expand": 0, "absorb": 0, "sprout": 0, "apoptosis": 0, "new_parent_K": 0}
        opp = spared = 0
    else:
        t2, ain, aout, cnt, opp, spared = s1_phase2(t1, rule, freeze)
    n2, k2 = s1_nk(t2)
    assert n2 >= 1 and k2 >= 1
    assert n2 - n1 == cnt["expand"] + cnt["sprout"] - cnt["absorb"] - cnt["apoptosis"]
    assert k2 - k1 == cnt["sprout"] - cnt["apoptosis"] + cnt["new_parent_K"]
    cnt["phase1_dK"] = k1 - k0
    return t2, rin + ain, rout + aout, (1 if t2 != t else 0), (n2 >= N_MAX), cnt, opp, spared


def verify_all_assertions() -> None:
    # 1. Exhaustive phase1 N/K conservation
    def mk(is_fork, b=0):
        return (b, None, None) if is_fork else None

    for bp in (0, 1):
        for bc in (0, 1):
            for x in (0, 1):
                for y in (0, 1):
                    for z in (0, 1):
                        if bp == 0:
                            tr = (bp, mk(z), (bc, mk(x), mk(y)))
                            assert s1_nk(tr) == s1_nk(s1_phase1(tr, False)[0])
                        if bp == 1:
                            tl = (bp, (bc, mk(x), mk(y)), mk(z))
                            assert s1_nk(tl) == s1_nk(s1_phase1(tl, False)[0])

    # 2. 5-step single-atom hand trace for all 4 rules
    hand = [
        ("(0..)", "(0.(1..))"),
        ("(0(1..).)", "(0(1.(0..)).)"),
        ("(0.(0.(0..)))", "(0.(0.(0.(1..))))"),
        ("(1(1.(0.(1..))).)", "(1(1.(1..)).)"),
        ("(1.(1.(1..)))", "(1.(1.(1.(0..))))"),
    ]
    for rule in RULES:
        cur = parse_s1("(0..)")
        for i, (em, ee) in enumerate(hand, 1):
            t1, _, _ = s1_phase1(cur, False)
            t2, _, _, _, _, _ = s1_phase2(t1, rule, False)
            assert s1_to_str(t1) == em, f"{rule} step {i} mid: {s1_to_str(t1)} != {em}"
            assert s1_to_str(t2) == ee, f"{rule} step {i} end: {s1_to_str(t2)} != {ee}"
            cur = t2

    # 3. All 32 isolated Phase 2 assertions (2 X-shapes x 4 rules x 4 (bk,bp))
    U = "(0.(0..))"
    Up = "(0.(0.(1..)))"
    D = "(0(0..)(1..))"
    Dp = "(0(0.(1..))(1..))"
    # Table entries: (die_bool, final_p_bit)
    expected = {
        ("U", "S1b"): {(0,0):(1,1),(0,1):(1,0),(1,0):(1,0),(1,1):(1,1)},
        ("D", "S1b"): {(0,0):(1,1),(0,1):(1,0),(1,0):(1,0),(1,1):(1,1)},
        ("U", "S1f"): {(0,0):(1,1),(0,1):(1,0),(1,0):(1,0),(1,1):(0,1)},
        ("D", "S1f"): {(0,0):(1,1),(0,1):(1,0),(1,0):(1,0),(1,1):(0,1)},
        ("U", "S1h"): {(0,0):(1,1),(0,1):(1,0),(1,0):(0,0),(1,1):(1,1)},
        ("D", "S1h"): {(0,0):(1,1),(0,1):(1,0),(1,0):(0,0),(1,1):(1,1)},
        ("U", "S1g"): {(0,0):(1,1),(0,1):(1,0),(1,0):(0,0),(1,1):(0,1)},
        ("D", "S1g"): {(0,0):(1,1),(0,1):(1,0),(1,0):(1,0),(1,1):(1,1)},
    }
    cnt_assert = 0
    for xn, xs, xp in (("U", U, Up), ("D", D, Dp)):
        for rule in RULES:
            for bk in (0, 1):
                for bp in (0, 1):
                    tm = parse_s1(f"({bp}{xs}({bk}..))")
                    out, _, _, cnt, opp, sp = s1_phase2(tm, rule, False)
                    die, q = expected[(xn, rule)][(bk, bp)]
                    exp_str = f"({q}{xp}.)" if die else f"({q}{xp}({bk}..))"
                    assert s1_to_str(out) == exp_str, f"Isolated {(xn,rule,bk,bp)}: {s1_to_str(out)} != {exp_str}"
                    assert cnt["expand"] == 1 and cnt["apoptosis"] == die
                    assert cnt["sprout"] == 0 and cnt["absorb"] == 0
                    assert opp == 1 and sp == (1 - die)
                    # freeze_inner leaves unchanged
                    out_f, _, _, _, _, _ = s1_phase2(tm, rule, True)
                    assert s1_to_str(out_f) == s1_to_str(tm)
                    cnt_assert += 1
    assert cnt_assert == 32
    print("All S1 exhaustive + 20 hand-trace assertions + 32 isolated Phase 2 assertions VERIFIED (0 errors).")


def gap_map(t) -> Tuple[Dict[int, tuple], Dict[str, int]]:
    leaf_idx = 0; mapping, pmap = {}, {}

    def dfs(node, path: str) -> Tuple[int, int]:
        nonlocal leaf_idx
        if node is None:
            idx = leaf_idx; leaf_idx += 1; return (idx, idx)
        ll, lr = dfs(node[1], path + "0"); rl, rr = dfs(node[2], path + "1")
        gap = lr + 1; mapping[gap] = (ll, rr, node[0]); pmap[path] = gap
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
    lcp = 0; lim = min(len(p1), len(p2))
    while lcp < lim and p1[lcp] == p2[lcp]: lcp += 1
    return len(p1) + len(p2) - 2 * lcp


def base_target(t) -> Optional[Tuple[str, int, int]]:
    best = None; order = 0

    def dfs(node, path: str, depth: int):
        nonlocal best, order
        if node is None: return
        my_ord = order; order += 1
        l, r = node[1], node[2]
        if depth >= 3 and (l is not None or r is not None):
            side = 0 if l is not None else 1
            cand = (-depth, my_ord, path, side)
            if best is None or cand < best: best = cand
        dfs(l, path + "0", depth + 1); dfs(r, path + "1", depth + 1)

    dfs(t, "", 0)
    return (best[2], best[3], -best[0]) if best is not None else None


def injured_target(t, init_six: Sequence[str]) -> Optional[Tuple[str, int, int, int]]:
    best = None; order = 0

    def dfs(node, path: str, depth: int):
        nonlocal best, order
        if node is None: return
        my_ord = order; order += 1
        l, r = node[1], node[2]
        if depth >= 3:
            for side, child in ((0, l), (1, r)):
                if child is None: continue
                cpath = path + str(side)
                md = min(min(path_dist(path, ep), path_dist(cpath, ep)) for ep in init_six)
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
    cur = dmg_init; seen = {cur: 0}; repeat = None; exploded_at = None; nat_exp_at = None
    n0, k0 = s1_nk(cur)
    if n0 >= N_MAX:
        exploded_at = 0
        explosions.append({**ev_ctx, "phase": "damage", "t": DMG_T, "N": n0, "K": k0})
    diffs, denoms, outsides, spreads, sig_devs = [], [], [], [], []
    first_equal = None; dmg_states = [cur]
    for d in range(max_d + 1):
        orig_gone = (DMG_T + d >= len(orig_states))
        if orig_gone and nat_exp_at is None:
            nat_exp_at = d
        if d > 0:
            if exploded_at is not None:
                diffs.append(None); denoms.append(None); outsides.append(None); spreads.append(None); sig_devs.append(None); continue
            cur, _, _, _, exp, _, _, _ = step_rule(cur, rule, variant)
            dmg_states.append(cur)
            if exp:
                exploded_at = d
                nd, kd = s1_nk(cur)
                explosions.append({**ev_ctx, "phase": "damage", "t": DMG_T + d, "N": nd, "K": kd})
                diffs.append(None); denoms.append(None); outsides.append(None); spreads.append(None); sig_devs.append(None); continue
            if repeat is None and cur in seen: repeat = [seen[cur], d, d - seen[cur]]
            elif cur not in seen: seen[cur] = d
        if exploded_at is not None or orig_gone:
            diffs.append(None); denoms.append(None); outsides.append(None); spreads.append(None); sig_devs.append(None); continue
        orig_s = orig_states[DMG_T + d]
        if d > 0 and first_equal is None and cur == orig_s: first_equal = d
        mo, _ = gap_map(orig_s); md, _ = gap_map(cur)
        df, dn = tree_gap_diff(mo, md); oa, _ = tree_gap_diff(mo, md, exclude=excl)
        diffs.append(df); denoms.append(dn); outsides.append(oa)
        spreads.append(df / dn if dn > 0 else 0.0)
        sig_devs.append(1 if s1_sig(cur) != orig_sigs[DMG_T + d] else 0)
    peak_16 = max((x for x in spreads[:17] if x is not None), default=None)
    eff_exp = exploded_at
    if nat_exp_at is not None and (eff_exp is None or nat_exp_at < eff_exp): eff_exp = nat_exp_at
    cls_map = {str(dd): classify_damage_at(dd, diffs, denoms, outsides, peak_16, repeat, eff_exp) for dd in (64, 128, 256) if dd <= max_d}
    return {
        "dmg_states": dmg_states, "exploded_at": exploded_at, "nat_exp_at": nat_exp_at, "repeat": repeat,
        "peak_16": peak_16, "first_equal": first_equal,
        "sig_dev_steps": sum(x for x in sig_devs if x is not None),
        "diffs": diffs, "denoms": denoms, "outsides": outsides,
        "spreads": spreads, "sig_devs": sig_devs, "classes": cls_map,
    }


def read_channels(rule, variant, state, delay, include_N, record_N_event, ev_ctx, explosions):
    n0, _ = s1_nk(state)
    if n0 >= N_MAX:
        return {"status": "exploded_before_delay", "state": s1_to_str(state), "N": "", "P0": "", "P1": ""}, False
    bad_p = False; bad_n = False; n_str = ""
    if include_N:
        cur = state; frames = []
        for k in range(1, 33):
            cur, _, _, _, exp, _, _, _ = step_rule(cur, rule, variant)
            if exp:
                if record_N_event:
                    nd, kd = s1_nk(cur)
                    explosions.append({**ev_ctx, "phase": "natural_read", "t": delay + k, "N": nd, "K": kd})
                bad_n = True; break
            frames.append(s1_sig(cur))
        if len(frames) == 32: n_str = "".join(frames)
    p_strs = {}
    for pi, pname in ((0, "P0"), (1, "P1")):
        pc = install_probe(state, pi)
        np0, kp0 = s1_nk(pc)
        if np0 >= N_MAX:
            explosions.append({**ev_ctx, "phase": pname, "t": delay, "N": np0, "K": kp0})
            bad_p = True; p_strs[pname] = ""; continue
        frames = []; ok = True
        for k in range(1, 17):
            pc, _, _, _, exp, _, _, _ = step_rule(pc, rule, variant)
            if exp:
                nd, kd = s1_nk(pc)
                explosions.append({**ev_ctx, "phase": pname, "t": delay + k, "N": nd, "K": kd})
                bad_p = True; ok = False; break
            frames.append(s1_sig(pc))
        p_strs[pname] = "".join(frames) if ok else ""
    status = "exploded_during_read" if (bad_p or bad_n) else "ok"
    return {"status": status, "state": s1_to_str(state), "N": n_str, "P0": p_strs["P0"], "P1": p_strs["P1"]}, bad_p


def evolve_trajectory(rule, variant, init_t, max_t, ev_ctx, explosions):
    states = [init_t]
    n0, k0 = s1_nk(init_t)
    n_seq, k_seq, sigs, inners, outers, changes = [n0], [k0], [s1_sig(init_t)], [0], [0], [0]
    ledger = {"expand": 0, "absorb": 0, "sprout": 0, "apoptosis": 0, "new_parent_K": 0, "phase1_dK": 0}
    apop_stats = {"opportunities": 0, "apoptosis": 0, "spared": 0}
    seen = {init_t: 0}; repeat = None; exploded_at = None
    if n0 >= N_MAX:
        exploded_at = 0
        explosions.append({**ev_ctx, "phase": "natural", "t": 0, "N": n0, "K": k0})
    else:
        cur = init_t
        for t in range(max_t):
            cur, inn, out, chg, exp, cnt, opp, sp = step_rule(cur, rule, variant)
            tn = t + 1; nn, kk = s1_nk(cur)
            for lk in ledger: ledger[lk] += cnt[lk]
            apop_stats["opportunities"] += opp
            apop_stats["apoptosis"] += cnt["apoptosis"]
            apop_stats["spared"] += sp
            states.append(cur); n_seq.append(nn); k_seq.append(kk); sigs.append(s1_sig(cur))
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
        "ledger": ledger, "apop_stats": apop_stats,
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
            cw, _, _, _, expw, _, _, _ = step_rule(tr["states"][t0], rule, variant, skip_inner_once=True)
            if expw:
                nw, kw = s1_nk(cw)
                explosions.append({**ev_ctx, "phase": f"skip_witness_{h}", "t": t0 + 1, "N": nw, "K": kw})
                continue
            fdiv = None
            for k in range(1, 5):
                if s1_sig(cw) != tr["sigs"][t0 + k]:
                    fdiv = t0 + k; break
                if k < 4:
                    cw, _, _, _, expw, _, _, _ = step_rule(cw, rule, variant)
                    if expw:
                        nw, kw = s1_nk(cw)
                        explosions.append({**ev_ctx, "phase": f"skip_witness_{h}", "t": t0 + k + 1, "N": nw, "K": kw})
                        break
            if fdiv is not None:
                wits[hi] = [t0, fdiv]; break
    ok = (h1_in >= 8 and h2_in >= 8 and h1_sg >= 1 and h2_sg >= 1 and wits[0] is not None and wits[1] is not None)
    return {"classification": "living_folded" if ok else "unresolved", "halves": [[h1_in, h1_sg], [h2_in, h2_sg]], "witness": wits}


def hamming(s1: str, s2: str) -> int:
    return sum(1 for a, b in zip(s1, s2) if a != b)


def interaction_c(p0_i, p1_i, p0_j, p1_j) -> int:
    return sum((int(a) ^ int(b)) ^ (int(c) ^ int(d)) for a, b, c, d in zip(p0_i, p1_i, p0_j, p1_j))


def main() -> None:
    verify_all_assertions()

    inputs = json.loads((IN_DIR / "inputs.json").read_text(encoding="utf-8"))
    with (IN_DIR / "cases.csv").open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    in_failures = []
    for it in inputs:
        iid = it["id"]
        ul_b = parse_ul(it["base"])
        st_b = parse_s1(it["stateful"]["base"])
        if not s1_all_zero(st_b) or s1_strip_bits(st_b) != ul_b:
            in_failures.append(f"{iid}:stateful_base")
        for hk in HIST_KEYS:
            if it.get("histories"):
                uh = parse_ul(it["histories"][hk])
                sh = parse_s1(it["stateful"]["histories"][hk])
                if not s1_all_zero(sh) or s1_strip_bits(sh) != uh:
                    in_failures.append(f"{iid}:stateful_hist_{hk}")
    print(f"Input stateful checks: total={len(inputs)}, failures={len(in_failures)}")

    explosions: List[dict] = []
    trajectories_meta: List[dict] = []
    base_damage: List[dict] = []
    inj_damage: List[dict] = []
    readings_map: Dict[Tuple[str, str, str, str, str, int], dict] = {}
    group_metrics: List[dict] = []
    ledgers: List[dict] = []
    apop_ledgers: List[dict] = []
    d_results: Dict[Tuple[str, str, str], dict] = {}
    a_cutoffs, a_base_dmg, a_trajs, b_reads, b_bad_p = {}, {}, {}, {}, {}

    for rule in RULES:
        for it in inputs:
            iid = it["id"]
            ev_ctx = {"rule": rule, "queue": "A", "input_id": iid, "variant": "main", "history": "base"}
            tr = evolve_trajectory(rule, "main", parse_s1(it["stateful"]["base"]), T_LONG, ev_ctx, explosions)
            a_trajs[(rule, iid)] = tr
            ledgers.append({"rule": rule, "queue": "A", "input_id": iid, "history": "base", **tr["ledger"]})
            apop_ledgers.append({"rule": rule, "queue": "A", "input_id": iid, "history": "base", **tr["apop_stats"]})
            cut_res = {str(h): classify_at_cutoff(rule, "main", tr, h, ev_ctx, explosions) for h in CUTOFFS}
            a_cutoffs[(rule, iid)] = cut_res
            late_k_mean = (sum(tr["k_seq"][1921:2049]) / 128.0) if (tr["exploded_at"] is None and it["id"].startswith("r")) else None
            trajectories_meta.append({
                "rule": rule, "queue": "A", "input_id": iid, "variant": "main", "history": "base",
                "term_t": tr["term_t"], "exploded_at": tr["exploded_at"], "repeat": tr["repeat"],
                "N_init": tr["n_seq"][0], "N_max": max(tr["n_seq"]), "N_min": min(tr["n_seq"]), "N_end": tr["n_seq"][-1],
                "K_init": tr["k_seq"][0], "K_max": max(tr["k_seq"]), "K_min": min(tr["k_seq"]), "K_end": tr["k_seq"][-1],
                "late_128_K_mean": late_k_mean,
                "cutoffs": cut_res, "ledger": tr["ledger"], "apop_stats": tr["apop_stats"],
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
                        rd = run_damage(rule, "main", tr["states"], tr["sigs"], s1_normal_rotate(s384, p, sd), excl, 256, ev_ctx, explosions)
                        drec = {
                            "rule": rule, "queue": "A", "input_id": iid, "variant": "main", "history": "base",
                            "status": "ok", "target": [p, sd, dep], "exclude": sorted(excl),
                            "exploded_at": rd["exploded_at"], "nat_exp_at": rd["nat_exp_at"], "repeat": rd["repeat"],
                            "peak_16": rd["peak_16"], "first_equal": rd["first_equal"],
                            "sig_dev_steps": rd["sig_dev_steps"],
                            "spread_16": rd["spreads"][16], "spread_64": rd["spreads"][64],
                            "spread_128": rd["spreads"][128], "spread_256": rd["spreads"][256],
                            "outside_64": rd["outsides"][64], "outside_128": rd["outsides"][128], "outside_256": rd["outsides"][256],
                            "classes": rd["classes"], "diffs": rd["diffs"], "denoms": rd["denoms"], "outsides": rd["outsides"],
                            "sig_devs": rd["sig_devs"],
                        }
                base_damage.append(drec); a_base_dmg[(rule, iid)] = drec

        for it in inputs:
            if not it.get("histories"): continue
            iid = it["id"]
            init_six = [x for p, s in it["sites"] for x in (p, p + str(s))]
            h_src = it["stateful"]["histories"]
            b_clean_by_d = {d: {} for d in B_DELAYS}
            c_inj_by_h, c_dmg_by_h = {}, {}
            for hk in HIST_KEYS:
                ev_b = {"rule": rule, "queue": "B", "input_id": iid, "variant": "main", "history": hk}
                tr = evolve_trajectory(rule, "main", parse_s1(h_src[hk]), 1056, ev_b, explosions)
                ledgers.append({"rule": rule, "queue": "B", "input_id": iid, "history": hk, **tr["ledger"]})
                apop_ledgers.append({"rule": rule, "queue": "B", "input_id": iid, "history": hk, **tr["apop_stats"]})
                trajectories_meta.append({
                    "rule": rule, "queue": "B", "input_id": iid, "variant": "main", "history": hk,
                    "term_t": tr["term_t"], "exploded_at": tr["exploded_at"], "repeat": tr["repeat"],
                    "N_init": tr["n_seq"][0], "N_max": max(tr["n_seq"]), "N_min": min(tr["n_seq"]), "N_end": tr["n_seq"][-1],
                    "K_init": tr["k_seq"][0], "K_max": max(tr["k_seq"]), "K_min": min(tr["k_seq"]), "K_end": tr["k_seq"][-1],
                    "ledger": tr["ledger"], "apop_stats": tr["apop_stats"],
                })
                for d in B_DELAYS:
                    if tr["exploded_at"] is not None and tr["exploded_at"] <= d:
                        rd = {"status": "exploded_before_delay", "state": "", "N": "", "P0": "", "P1": ""}
                        bp = True
                    else:
                        rd, bp = read_channels(rule, "main", tr["states"][d], d, True, False, ev_b, explosions)
                    b_clean_by_d[d][hk] = rd; b_reads[(rule, iid, hk, d)] = rd; b_bad_p[(rule, iid, hk, d)] = bp
                    readings_map[(rule, "B", iid, "main", hk, d)] = rd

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
                        rd = run_damage(rule, "main", tr["states"], tr["sigs"], s1_normal_rotate(s384, p, sd), excl, 128, ev_c, explosions)
                        drec = {
                            "rule": rule, "queue": "C", "input_id": iid, "variant": "main", "history": hk,
                            "status": "ok", "target": [p, sd, dep, md], "exclude": sorted(excl),
                            "exploded_at": rd["exploded_at"], "nat_exp_at": rd["nat_exp_at"], "repeat": rd["repeat"],
                            "peak_16": rd["peak_16"], "first_equal": rd["first_equal"],
                            "sig_dev_steps": rd["sig_dev_steps"],
                            "spread_16": rd["spreads"][16], "spread_64": rd["spreads"][64],
                            "spread_128": rd["spreads"][128], "outside_128": rd["outsides"][128],
                            "classes": rd["classes"], "diffs": rd["diffs"], "denoms": rd["denoms"], "outsides": rd["outsides"],
                            "sig_devs": rd["sig_devs"],
                        }
                        if rd["exploded_at"] is not None:
                            rd_c = {"status": "exploded_before_delay", "state": "", "N": "", "P0": "", "P1": ""}
                        else:
                            rd_c, _ = read_channels(rule, "main", rd["dmg_states"][128], 512, True, True, ev_c, explosions)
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
            h_src = it["stateful"]["histories"]
            r000, r001 = b_reads[(rule, iid, "000", 512)], b_reads[(rule, iid, "001", 512)]
            st0 = "exploded_before_delay" if r000["status"] == "exploded_before_delay" else ("exploded_during_read" if b_bad_p[(rule, iid, "000", 512)] else "ok")
            st1 = "exploded_before_delay" if r001["status"] == "exploded_before_delay" else ("exploded_during_read" if b_bad_p[(rule, iid, "001", 512)] else "ok")
            readings_map[(rule, "D", iid, "main", "000", 512)] = {"status": st0, "state": r000["state"], "N": "", "P0": r000["P0"], "P1": r000["P1"]}
            readings_map[(rule, "D", iid, "main", "001", 512)] = {"status": st1, "state": r001["state"], "N": "", "P0": r001["P0"], "P1": r001["P1"]}
            c_hit_m = (st0 == "ok" and st1 == "ok" and interaction_c(r000["P0"], r000["P1"], r001["P0"], r001["P1"]) > 0)
            liv_m = (a_cutoffs[(rule, iid)]["512"]["classification"] == "living_folded")
            loc_m = liv_m and (a_base_dmg[(rule, iid)]["classes"]["64"] == "true_localized_64")
            d_results[(rule, "main", iid)] = {"C_hit": c_hit_m, "living_512": liv_m, "loc_64": loc_m}

            for var in ("freeze_inner", "no_growth"):
                trs = {}
                for hk in ("000", "001"):
                    ev_d = {"rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": hk}
                    tr = evolve_trajectory(rule, var, parse_s1(h_src[hk]), 512, ev_d, explosions)
                    trs[hk] = tr
                    trajectories_meta.append({
                        "rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": hk,
                        "term_t": tr["term_t"], "exploded_at": tr["exploded_at"], "repeat": tr["repeat"],
                        "N_init": tr["n_seq"][0], "N_max": max(tr["n_seq"]), "N_min": min(tr["n_seq"]), "N_end": tr["n_seq"][-1],
                        "K_init": tr["k_seq"][0], "K_max": max(tr["k_seq"]), "K_min": min(tr["k_seq"]), "K_end": tr["k_seq"][-1],
                    })
                    if tr["exploded_at"] is not None and tr["exploded_at"] <= 512:
                        rd = {"status": "exploded_before_delay", "state": "", "N": "", "P0": "", "P1": ""}
                    else:
                        rd, _ = read_channels(rule, var, tr["states"][512], 512, False, False, ev_d, explosions)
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
                        rd_dmg = run_damage(rule, var, tr0["states"], tr0["sigs"], s1_normal_rotate(s384, p, sd), excl, 64, ev_d0, explosions)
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

    verdicts, rule_summaries = {}, {}
    for rule in RULES:
        single_k = ["s00", "s01", "s02", "s04", "s05"]
        g1_pass = g1_partial = False
        for sid in single_k:
            tr = a_trajs[(rule, sid)]
            if tr["exploded_at"] is None and max(tr["k_seq"]) >= 3 and tr["k_seq"][-1] >= 2:
                if a_cutoffs[(rule, sid)]["2048"]["classification"] == "living_folded": g1_pass = True
                else: g1_partial = True
        v1 = "PASS" if g1_pass else ("PARTIAL" if g1_partial else "FAIL")

        a_nat_exp = sum(1 for it in inputs if a_trajs[(rule, it["id"])]["exploded_at"] is not None)
        b_nat_exp = sum(1 for t in trajectories_meta if t["rule"] == rule and t["queue"] == "B" and t["exploded_at"] is not None)
        unrep_30 = sum(1 for it in inputs if it["id"].startswith("r") and a_trajs[(rule, it["id"])]["exploded_at"] is None and (a_trajs[(rule, it["id"])]["repeat"] is None or a_trajs[(rule, it["id"])]["repeat"][1] > 2048))
        unrep_12 = sum(1 for it in inputs if it["m"] == 12 and a_trajs[(rule, it["id"])]["exploded_at"] is None and (a_trajs[(rule, it["id"])]["repeat"] is None or a_trajs[(rule, it["id"])]["repeat"][1] > 2048))
        v2 = "FAIL" if (a_nat_exp > 0 or b_nat_exp > 5) else ("PASS" if (a_nat_exp == 0 and b_nat_exp == 0 and unrep_30 > G2B_FROZEN_UNREP_30) else "PARTIAL")

        rand_fin = [a_trajs[(rule, it["id"])] for it in inputs if it["id"].startswith("r") and a_trajs[(rule, it["id"])]["exploded_at"] is None]
        rand_late_k_mean = (sum(sum(tr["k_seq"][1921:2049]) / 128.0 for tr in rand_fin) / len(rand_fin)) if rand_fin else None

        apop_agg = {}
        for q in ("A", "B"):
            qs = [x for x in apop_ledgers if x["rule"] == rule and x["queue"] == q]
            opp_s = sum(x["opportunities"] for x in qs)
            ap_s = sum(x["apoptosis"] for x in qs)
            sp_s = sum(x["spared"] for x in qs)
            apop_agg[q] = {"opportunities": opp_s, "apoptosis": ap_s, "spared": sp_s, "rate": (ap_s / opp_s) if opp_s else None}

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
            "random_finishers": len(rand_fin), "random_late_128_K_mean": rand_late_k_mean,
            "apoptosis_stats": apop_agg,
            "classes_2048": dict(Counter(a_cutoffs[(rule, it["id"])]["2048"]["classification"] for it in inputs)),
            "injured": c_stats, "ablation": abl_counts, "ablation_diffs": diffs_abl,
        }

    (HERE / "summary.json").write_text(json.dumps({
        "input_failures": in_failures, "readings_rows": rcnt, "trajectories_count": len(trajectories_meta),
        "ledgers_count": len(ledgers), "total_explosions": len(explosions),
        "verdicts": verdicts, "rules": rule_summaries,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "trajectories_summary.json").write_text(json.dumps(trajectories_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "diagnostics.json").write_text(json.dumps({
        "explosions": explosions, "ledgers": ledgers, "apoptosis_ledgers": apop_ledgers,
        "base_damage": base_damage, "injured_damage": inj_damage, "groups": group_metrics,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== VERDICTS ===")
    for r, v in verdicts.items():
        rs = rule_summaries[r]
        print(f"  {r}: {v} | a_exp={rs['a_natural_explosions']}, b_exp={rs['b_natural_explosions']}, unrep30={rs['unrepeated_30']}, inj=({rs['injured']['N']['strict_hits']},{rs['injured']['J']['strict_hits']}), abl_diffs={rs['ablation_diffs']}, apop_A={rs['apoptosis_stats']['A']}, apop_B={rs['apoptosis_stats']['B']}")
    print("\nDone.")


if __name__ == "__main__":
    main()
