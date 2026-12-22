#!/usr/bin/env python3
"""Independent blind-review simulator for Round 14 (S1b, P-M2, P-M3, B-2B).

Pure Python 3 standard library only.
Reads ONLY from atom/round14_agy_blind/blind_input/.
Writes ONLY to atom/round14_agy_blind/.
"""
import csv
import hashlib
import json
import math
import os
from collections import Counter

BASE_DIR = "/Users/wang/Documents/ai语言推进/atom/round14_agy_blind"
IN_DIR = os.path.join(BASE_DIR, "blind_input")

RULES = ["S1b", "P-M2", "P-M3", "B-2B"]
N_MAX = 128
HISTS = [f"{i:03b}" for i in range(8)]
CUTOFFS = [384, 512, 1024, 2048]
SINGLE_K_SUBSET = {"s00", "s01", "s02", "s04", "s05"}
FIXED_COLLISION_SUBSET = (
    [(iid, h) for iid in ("r18", "r27", "r30", "r31") for h in ("100", "101", "110", "111")]
    + [("r29", h) for h in HISTS]
)


# ---------------------------------------------------------------------------
# Tree representation: Leaf = None, Fork = (b, L, R) where b in {0, 1}
# ---------------------------------------------------------------------------

def is_leaf(t):
    return t is None


def is_fork(t):
    return t is not None


def is_k(t):
    return t is not None and t[1] is None and t[2] is None


def is_sng(t):
    return t is not None and ((t[1] is None) ^ (t[2] is None))


def is_dbl(t):
    return t is not None and t[1] is not None and t[2] is not None


def parse_tree(s):
    idx = [0]
    n = len(s)

    def _p():
        ch = s[idx[0]]
        if ch == ".":
            idx[0] += 1
            return None
        if ch == "(":
            idx[0] += 1
            b = int(s[idx[0]])
            assert b in (0, 1), f"Invalid bit {b} at {idx[0]} in {s}"
            idx[0] += 1
            L = _p()
            R = _p()
            assert s[idx[0]] == ")", f"Expected ')' at {idx[0]} in {s}"
            idx[0] += 1
            return (b, L, R)
        raise ValueError(f"Unexpected char {ch!r} at {idx[0]} in {s}")

    t = _p()
    assert idx[0] == n, f"Trailing chars in {s}"
    return t


def parse_unlabeled(s):
    idx = [0]
    n = len(s)

    def _p():
        ch = s[idx[0]]
        if ch == ".":
            idx[0] += 1
            return None
        if ch == "(":
            idx[0] += 1
            L = _p()
            R = _p()
            assert s[idx[0]] == ")", f"Expected ')' at {idx[0]} in {s}"
            idx[0] += 1
            return (0, L, R)
        raise ValueError(f"Unexpected char {ch!r} at {idx[0]} in {s}")

    t = _p()
    assert idx[0] == n
    return t


def ser(t):
    if t is None:
        return "."
    return f"({t[0]}{ser(t[1])}{ser(t[2])})"


def strip_bits(t):
    if t is None:
        return None
    return (0, strip_bits(t[1]), strip_bits(t[2]))


def count_N_K(t):
    if t is None:
        return 0, 0
    ln, lk = count_N_K(t[1])
    rn, rk = count_N_K(t[2])
    k_here = 1 if (t[1] is None and t[2] is None) else 0
    return 1 + ln + rn, k_here + lk + rk


def sig2(t):
    """2-bit root signature: b^int(L is fork), b^int(R is fork)."""
    b, L, R = t
    return f"{b ^ (1 if L is not None else 0)}{b ^ (1 if R is not None else 0)}"


def all_bits_zero(t):
    if t is None:
        return True
    return t[0] == 0 and all_bits_zero(t[1]) and all_bits_zero(t[2])


def sha256_lines(lines):
    h = hashlib.sha256()
    if lines:
        h.update(("\n".join(lines) + "\n").encode("utf-8"))
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Phase 1: bit-controlled pivot selection & rewrite (O / M2 / M3)
# ---------------------------------------------------------------------------

def pivot_bits(rule, bp, bc, dbl, side):
    if rule in ("S1b", "B-2B"):
        t = bp ^ bc ^ 1
        i = (bp & bc) ^ dbl ^ side
    elif rule == "P-M2":
        t = bp ^ bc ^ 1
        i = bp ^ dbl
    elif rule == "P-M3":
        t = bc
        i = bp ^ bc ^ dbl
    else:
        raise ValueError(f"Unknown rule {rule}")
    return t, i


def phase1(rule, tree, root_only=False):
    """Execute Phase 1 on tree. Returns (T_mid, inner_rewrote_bool)."""
    # First pass: compute selection & suppression from OLD tree
    # Map path -> (side, dbl, suppressed, do_exec)
    sel_info = {}

    def _select(t, path, parent_selected_this):
        if t is None:
            return
        b, L, R = t
        l_is = L is not None
        r_is = R is not None
        side = None
        if b == 0:
            if r_is:
                side = 1
            elif l_is:
                side = 0
        else:
            if l_is:
                side = 0
            elif r_is:
                side = 1
        dbl = 1 if (l_is and r_is) else 0
        do_exec = (side is not None) and (not parent_selected_this)
        if root_only and path != "":
            do_exec = False
        sel_info[path] = (side, dbl, do_exec)
        _select(L, path + "0", side == 0)
        _select(R, path + "1", side == 1)

    _select(tree, "", False)

    inner_rewrote = [False]

    def _build(t, path):
        if t is None:
            return None
        bp, L, R = t
        side, dbl, do_exec = sel_info[path]
        if not do_exec:
            return (bp, _build(L, path + "0"), _build(R, path + "1"))
        if path != "":
            inner_rewrote[0] = True
        if side == 1:
            # Right select: (bp A (bc X Y))
            bc, X, Y = R
            tt, ii = pivot_bits(rule, bp, bc, dbl, 1)
            A_orig = L
            X_orig = X
            Y_orig = Y
            A_new = _build(A_orig, path + "0")
            X_new = _build(X_orig, path + "10")
            Y_new = _build(Y_orig, path + "11")
            if is_leaf(Y_orig) and (is_leaf(A_orig) ^ is_leaf(X_orig)):
                if is_leaf(A_orig):
                    return (tt, (ii, A_new, X_new), Y_new)
                else:
                    return (tt, (ii, X_new, Y_new), A_new)
            else:
                return (tt, (ii, A_new, Y_new), X_new)
        else:
            # Left select: (bp (bc X Y) B)
            bc, X, Y = L
            tt, ii = pivot_bits(rule, bp, bc, dbl, 0)
            X_orig = X
            Y_orig = Y
            B_orig = R
            X_new = _build(X_orig, path + "00")
            Y_new = _build(Y_orig, path + "01")
            B_new = _build(B_orig, path + "1")
            if is_leaf(X_orig) and (is_leaf(Y_orig) ^ is_leaf(B_orig)):
                return (tt, B_new, (ii, X_new, Y_new))
            else:
                return (tt, Y_new, (ii, X_new, B_new))

    t_mid = _build(tree, "")
    return t_mid, inner_rewrote[0]


# ---------------------------------------------------------------------------
# Phase 2: on T_mid (S1b / P-M2 / P-M3 / B-2B)
# ---------------------------------------------------------------------------

def phase2(rule, t_mid, root_only=False, no_growth=False):
    """Execute Phase 2 on T_mid.
    Returns (T_next, ledger_dict, inner_rewrote_bool).
    ledger keys: expand, absorb, sprout, apoptosis, new_parent_K, phase1_dK
    """
    if no_growth:
        return t_mid, {"expand": 0, "absorb": 0, "sprout": 0, "apoptosis": 0, "new_parent_K": 0, "phase1_dK": 0}, False

    # Collect actions by scanning K nodes with ancestor chain
    # Each action: write_top -> (kind, payload)
    # Plus apoptosis parent bit flips: p_path -> new_bp
    actions = {}
    apop_parent_bits = {}

    def _walk(t, path, ancestors):
        # ancestors: list of (node, path, child_side) from root to parent
        if t is None:
            return
        if is_k(t):
            bk = t[0]
            if not ancestors:
                # Root K -> rule 4: expand
                top = path
                if not root_only or top == "":
                    actions[top] = ("expand", (bk, path))
                return
            p_node, p_path, side = ancestors[-1]
            bp = p_node[0]
            # Rule 1: p is dbl (bp X K), X non-K fork, current is right K -> apoptosis
            if is_dbl(p_node) and side == 1:
                x_node = p_node[1]
                if is_fork(x_node) and not is_k(x_node):
                    top = path
                    if not root_only or top == "":
                        actions[top] = ("apoptosis", (p_path, bp ^ bk ^ 1))
                        assert p_path not in apop_parent_bits
                        apop_parent_bits[p_path] = bp ^ bk ^ 1
                    return
            # Rule 2: else if p is dbl -> only if both children K and current is left K, expand
            if is_dbl(p_node):
                if is_k(p_node[1]) and is_k(p_node[2]) and side == 0:
                    top = path
                    if not root_only or top == "":
                        actions[top] = ("expand", (bk, path))
                return
            # Rule 3: else if p, gp, ggp all single-branch
            if len(ancestors) >= 3:
                gp_node, gp_path, _ = ancestors[-2]
                ggp_node, ggp_path, _ = ancestors[-3]
                if is_sng(p_node) and is_sng(gp_node) and is_sng(ggp_node):
                    if bk == 1 and bp == 1 and gp_node[0] == 1:
                        if rule == "B-2B":
                            top = ggp_path
                            keep_b = ggp_node[0]
                        else:
                            top = p_path
                            keep_b = bp
                        if not root_only or top == "":
                            actions[top] = ("sprout", (keep_b, bk))
                        return
                    else:
                        top = p_path
                        if not root_only or top == "":
                            actions[top] = ("absorb", (bp ^ bk,))
                        return
            # Rule 4: else expand
            top = path
            if not root_only or top == "":
                actions[top] = ("expand", (bk, path))
            return

        _walk(t[1], path + "0", ancestors + [(t, path, 0)])
        _walk(t[2], path + "1", ancestors + [(t, path, 1)])

    _walk(t_mid, "", [])

    # Assert disjointness of action write tops
    top_list = sorted(actions.keys())
    for i in range(len(top_list)):
        for j in range(i + 1, len(top_list)):
            a, b = top_list[i], top_list[j]
            assert not b.startswith(a), f"Overlapping Phase 2 tops: {a!r} vs {b!r}"
    # Assert apoptosis parent bit writes are NOT inside any action write top
    for pp in apop_parent_bits:
        for tp in top_list:
            assert not pp.startswith(tp), f"Apoptosis parent {pp!r} inside write top {tp!r}"

    ledger = {"expand": 0, "absorb": 0, "sprout": 0, "apoptosis": 0, "new_parent_K": 0, "phase1_dK": 0}
    inner_rewrote = [False]

    def _apply(t, path):
        if t is None:
            return None
        if path in actions:
            kind, payload = actions[path]
            if path != "":
                inner_rewrote[0] = True
            if kind == "expand":
                bk = payload[0]
                ledger["expand"] += 1
                return (bk, None, (bk ^ 1, None, None))
            elif kind == "absorb":
                nb = payload[0]
                ledger["absorb"] += 1
                return (nb, None, None)
            elif kind == "sprout":
                keep_b, bk = payload
                ledger["sprout"] += 1
                return (keep_b, (bk, None, None), (bk ^ 1, None, None))
            elif kind == "apoptosis":
                ledger["apoptosis"] += 1
                return None
        b = apop_parent_bits.get(path, t[0])
        if path in apop_parent_bits and path != "":
            inner_rewrote[0] = True
        return (b, _apply(t[1], path + "0"), _apply(t[2], path + "1"))

    t_next = _apply(t_mid, "")
    return t_next, ledger, inner_rewrote[0]


def step_tree(rule, tree, variant="main"):
    """One full step: Phase 1 then Phase 2, with ledger identity assertions."""
    n0, k0 = count_N_K(tree)
    u0 = n0 - 2 * k0 + 1
    root_only = variant in ("freeze_inner", "skip")
    no_growth = variant == "no_growth"

    t_mid, p1_inner = phase1(rule, tree, root_only=root_only)
    nm, km = count_N_K(t_mid)
    assert nm == n0 and km == k0, f"Phase 1 conservation failed ({rule}): {(n0,k0)} -> {(nm,km)}"

    t_next, led, p2_inner = phase2(rule, t_mid, root_only=root_only, no_growth=no_growth)
    n1, k1 = count_N_K(t_next)
    u1 = n1 - 2 * k1 + 1
    assert n1 >= 1 and k1 >= 1, f"Empty/non-fork tree after step ({rule}): N={n1}, K={k1}"

    E, H, B, D = led["expand"], led["absorb"], led["sprout"], led["apoptosis"]
    if rule == "B-2B":
        assert n1 - n0 == E - H - B - D, f"B-2B dN fail: {n1-n0} != {E-H-B-D}"
        assert k1 - k0 == B - D, f"B-2B dK fail: {k1-k0} != {B-D}"
        assert u1 - u0 == E - H - 3 * B + D, f"B-2B dU fail: {u1-u0} != {E-H-3*B+D}"
    else:
        assert n1 - n0 == E - H + B - D, f"{rule} dN fail: {n1-n0} != {E-H+B-D}"
        assert k1 - k0 == B - D, f"{rule} dK fail: {k1-k0} != {B-D}"
        assert u1 - u0 == E - H - B + D, f"{rule} dU fail: {u1-u0} != {E-H-B+D}"

    return t_next, led, (p1_inner or p2_inner)


# ---------------------------------------------------------------------------
# Preflight assertions (216 pivots x 3, 4x6 hand trace, B-2B isolated Phase 2)
# ---------------------------------------------------------------------------

def run_preflight():
    # 1. Exhaustive 216 pivots for O (S1b), M2 (P-M2), M3 (P-M3)
    vars_3 = [None, (0, None, None), (1, None, None)]
    pivot_checks = 0
    for rule in ("S1b", "P-M2", "P-M3"):
        cnt = 0
        for side_pref in ("right", "left"):
            for bp in (0, 1):
                for bc in (0, 1):
                    for v1 in vars_3:
                        for v2 in vars_3:
                            for v3 in vars_3:
                                # Make sure preferred side is chosen
                                if side_pref == "right":
                                    if bp == 1 and v1 is not None:
                                        continue
                                    tree = (bp, v1, (bc, v2, v3))
                                else:
                                    if bp == 0 and v3 is not None:
                                        continue
                                    tree = (bp, (bc, v1, v2), v3)
                                n0, k0 = count_N_K(tree)
                                t_mid, _ = phase1(rule, tree, root_only=True)
                                nm, km = count_N_K(t_mid)
                                assert (n0, k0) == (nm, km), f"Pivot conservation fail {rule} {side_pref} {ser(tree)}"
                                cnt += 1
        assert cnt <= 216
        # Full literal 2x4x27=216 test directly on formula helper (ignoring pref override)
        c216 = 0
        for side in (0, 1):
            for bp in (0, 1):
                for bc in (0, 1):
                    for v1 in vars_3:
                        for v2 in vars_3:
                            for v3 in vars_3:
                                if side == 1:
                                    A, X, Y = v1, v2, v3
                                    dbl = 1 if (is_fork(A) and is_fork(X)) else 0
                                    old = (bp, A, (bc, X, Y))
                                    dbl = 1 if (is_fork(A) and True) else 0
                                    tt, ii = pivot_bits(rule, bp, bc, dbl, 1)
                                    if is_leaf(Y) and (is_leaf(A) ^ is_leaf(X)):
                                        new = (tt, (ii, A, X), Y) if is_leaf(A) else (tt, (ii, X, Y), A)
                                    else:
                                        new = (tt, (ii, A, Y), X)
                                else:
                                    X, Y, B = v1, v2, v3
                                    dbl = 1 if (is_fork(B) and True) else 0
                                    old = (bp, (bc, X, Y), B)
                                    tt, ii = pivot_bits(rule, bp, bc, dbl, 0)
                                    if is_leaf(X) and (is_leaf(Y) ^ is_leaf(B)):
                                        new = (tt, B, (ii, X, Y))
                                    else:
                                        new = (tt, Y, (ii, X, B))
                                assert count_N_K(old) == count_N_K(new), f"216 fail {rule} {side} {ser(old)} -> {ser(new)}"
                                c216 += 1
        assert c216 == 216
        pivot_checks += c216

    # 2. 6-step hand-trace tables for all 4 rules
    hand = {
        "S1b": [
            ("(0..)", "(0.(1..))"),
            ("(0(1..).)", "(0(1.(0..)).)"),
            ("(0.(0.(0..)))", "(0.(0.(0.(1..))))"),
            ("(1(1.(0.(1..))).)", "(1(1.(1..)).)"),
            ("(1.(1.(1..)))", "(1.(1.(1.(0..))))"),
            ("(1(0.(1.(0..))).)", "(1(0.(1..)).)"),
        ],
        "P-M2": [
            ("(0..)", "(0.(1..))"),
            ("(0(0..).)", "(0(0.(1..)).)"),  # DESIGN.md line 72 typo: printed (0(0.(0..)).)
            ("(1.(0.(1..)))", "(1.(0.(1.(0..))))"),
            ("(0(1.(1.(0..))).)", "(0(1.(1..)).)"),
            ("(0.(0.(1..)))", "(0.(0.(1.(0..))))"),
            ("(1(0.(1.(0..))).)", "(1(0.(1..)).)"),
        ],
        "P-M3": [
            ("(0..)", "(0.(1..))"),
            ("(1(1..).)", "(1(1.(0..)).)"),
            ("(1.(0.(0..)))", "(1.(0.(0.(1..))))"),
            ("(0(1.(0.(1..))).)", "(0(1.(1..)).)"),  # DESIGN.md line 80 typo: printed (0(1.(0..)).)
            ("(1.(1.(1..)))", "(1.(1.(1.(0..))))"),
            ("(1(0.(1.(0..))).)", "(1(0.(1..)).)"),
        ],
    }
    hand["B-2B"] = hand["S1b"]
    for rule in RULES:
        t = parse_tree("(0..)")
        for s_idx, (exp_mid, exp_next) in enumerate(hand[rule], start=1):
            tm, _ = phase1(rule, t, root_only=False)
            assert ser(tm) == exp_mid, f"Hand trace {rule} step {s_idx} mid: {ser(tm)} != {exp_mid}"
            tn, _, _ = phase2(rule, tm, root_only=False, no_growth=False)
            assert ser(tn) == exp_next, f"Hand trace {rule} step {s_idx} next: {ser(tn)} != {exp_next}"
            t = tn

    # 3. B-2B isolated Phase 2 checks
    iso_cnt = 0
    for q in (0, 1):
        gq = f"({q}.(1.(1.(1..))))"
        fq = f"({q}(1..)(0..))"
        cases = [
            (f"(0.{gq})", f"(0.{fq})", {"sprout": 1}, f"(0.{gq})", {}, f"(0.{gq})", {}),
            (gq, fq, {"sprout": 1}, fq, {"sprout": 1}, gq, {}),
            (f"(0{gq}(0..))", f"(1{fq}.)", {"sprout": 1, "apoptosis": 1}, f"(0{gq}(0..))", {}, f"(0{gq}(0..))", {}),
        ]
        for inp, exp_main, l_main, exp_fi, l_fi, exp_ng, l_ng in cases:
            tm = parse_tree(inp)
            for var, exp, exp_l in [
                ("main", exp_main, l_main),
                ("freeze_inner", exp_fi, l_fi),
                ("skip", exp_fi, l_fi),
                ("no_growth", exp_ng, l_ng),
            ]:
                tn, led, _ = phase2("B-2B", tm, root_only=var in ("freeze_inner", "skip"), no_growth=(var == "no_growth"))
                assert ser(tn) == exp, f"B-2B iso {inp} {var}: {ser(tn)} != {exp}"
                for k in ("expand", "absorb", "sprout", "apoptosis"):
                    assert led[k] == exp_l.get(k, 0), f"B-2B iso ledger {inp} {var} {k}: {led[k]} != {exp_l.get(k, 0)}"
                n0, k0 = count_N_K(tm)
                n1, k1 = count_N_K(tn)
                assert n1 - n0 == led["expand"] - led["absorb"] - led["sprout"] - led["apoptosis"]
                assert k1 - k0 == led["sprout"] - led["apoptosis"]
                iso_cnt += 1

    print(f"Preflight PASSED: 216x3={pivot_checks} pivots, 24 hand-trace steps, {iso_cnt} B-2B isolated Phase 2 checks (0 errors).")


# ---------------------------------------------------------------------------
# Damage target selection, rotation, and leaf-gap diff
# ---------------------------------------------------------------------------

def lcp_len(a, b):
    m = min(len(a), len(b))
    i = 0
    while i < m and a[i] == b[i]:
        i += 1
    return i


def tree_dist(a, b):
    return len(a) + len(b) - 2 * lcp_len(a, b)


def find_damage_candidates(tree):
    """Return list of (p_path, child_side, depth, preorder_idx) where depth >= 3 and child is fork."""
    cands = []
    idx = [0]

    def _walk(t, path, depth):
        if t is None:
            return
        my_idx = idx[0]
        idx[0] += 1
        for side, ch in ((0, t[1]), (1, t[2])):
            if ch is not None:
                if depth >= 3:
                    cands.append((path, side, depth, my_idx))
        _walk(t[1], path + "0", depth + 1)
        _walk(t[2], path + "1", depth + 1)

    _walk(tree, "", 0)
    return cands


def select_base_target(tree):
    cands = find_damage_candidates(tree)
    if not cands:
        return None
    # max depth, earliest preorder, left first
    cands.sort(key=lambda x: (-x[2], x[3], x[1]))
    p_path, side, depth, _ = cands[0]
    return (p_path, side, depth)


def select_sep_target(tree, endpoints6):
    cands = find_damage_candidates(tree)
    if not cands:
        return None
    scored = []
    for p_path, side, depth, pre in cands:
        c_path = p_path + str(side)
        dmin = min(
            min(tree_dist(p_path, e) for e in endpoints6),
            min(tree_dist(c_path, e) for e in endpoints6),
        )
        scored.append((p_path, side, depth, dmin, pre))
    # max depth, max dmin, earliest preorder, left first
    scored.sort(key=lambda x: (-x[2], -x[3], x[4], x[1]))
    p_path, side, depth, dmin, _ = scored[0]
    return (p_path, side, depth, dmin)


def leaf_gap_map(tree):
    """Map 0-based gap index (rightmost leaf of left subtree) -> (left_leaf, right_leaf, bit)."""
    gaps = {}
    leaf_idx = [0]

    def _walk(t):
        if t is None:
            lo = leaf_idx[0]
            leaf_idx[0] += 1
            return lo, lo
        l_lo, l_hi = _walk(t[1])
        r_lo, r_hi = _walk(t[2])
        gaps[l_hi] = (l_lo, r_hi, t[0])
        return l_lo, r_hi

    _walk(tree)
    return gaps


def gap_index_of_path(tree, target_path):
    """Return 0-based gap index for the fork at target_path."""
    leaf_idx = [0]
    found = [None]

    def _walk(t, path):
        if t is None:
            lo = leaf_idx[0]
            leaf_idx[0] += 1
            return lo, lo
        l_lo, l_hi = _walk(t[1], path + "0")
        r_lo, r_hi = _walk(t[2], path + "1")
        if path == target_path:
            found[0] = l_hi
        return l_lo, r_hi

    _walk(tree, "")
    return found[0]


def rotate_at(tree, p_path, side):
    """Preserve leaf-order rotation at (p_path, side), carrying bits."""
    def _rot(t, path):
        if path == p_path:
            bp, L, R = t
            if side == 0:
                bc, X, Y = L
                return (bc, X, (bp, Y, R))
            else:
                bc, X, Y = R
                return (bc, (bp, L, X), Y)
        if p_path.startswith(path + "0"):
            return (t[0], _rot(t[1], path + "0"), t[2])
        else:
            return (t[0], t[1], _rot(t[2], path + "1"))

    return _rot(tree, "")


def compute_gap_diff(orig_tree, dmg_tree, exclude_0based):
    go = leaf_gap_map(orig_tree)
    gd = leaf_gap_map(dmg_tree)
    no = len(go)
    nd = len(gd)
    M = max(no, nd)
    same = sum(1 for k, v in go.items() if gd.get(k) == v)
    diff = M - same
    ex = set(exclude_0based)
    go_out = {k: v for k, v in go.items() if k not in ex}
    gd_out = {k: v for k, v in gd.items() if k not in ex}
    M_out = max(len(go_out), len(gd_out))
    same_out = sum(1 for k, v in go_out.items() if gd_out.get(k) == v)
    outside = M_out - same_out
    sig_dev = 1 if sig2(orig_tree) != sig2(dmg_tree) else 0
    return diff, M, outside, sig_dev


def classify_damage(d, diffs, denoms, outsides, peak_16, dmg_exploded, nat_exploded, dmg_repeat):
    if dmg_exploded or nat_exploded:
        return f"chaotic_blender_{d}"
    df = diffs[d]
    M = denoms[d]
    out = outsides[d]
    if 2 * df > M:
        return f"chaotic_blender_{d}"
    if dmg_repeat is not None and dmg_repeat[2] <= 16:
        return f"collapsed_{d}"
    if df == 0 and peak_16 > 0:
        return f"self_healed_{d}"
    if df > 0 and 100 * df <= 35 * M and out > 0:
        return f"true_localized_{d}"
    if out == 0:
        return f"dead_island_{d}"
    return f"intermediate_{d}"


# ---------------------------------------------------------------------------
# Natural simulation & witness / classification
# ---------------------------------------------------------------------------

def simulate_natural(rule, init_tree, max_t, variant="main"):
    """Run natural trajectory up to max_t or N>=N_MAX.
    Returns dict with states, strs, Ns, Ks, repeat, exploded_at, ledger, events_row.
    """
    states = [init_tree]
    s0 = ser(init_tree)
    n0, k0 = count_N_K(init_tree)
    strs = [s0]
    Ns = [n0]
    Ks = [k0]
    sigs = [sig2(init_tree)]
    seen = {s0: 0}
    repeat = None
    exploded_at = None
    total_led = {"expand": 0, "absorb": 0, "sprout": 0, "apoptosis": 0, "new_parent_K": 0, "phase1_dK": 0}
    inner_flags = [False]  # index t means transition t-1 -> t had inner rewrite

    if n0 >= N_MAX:
        exploded_at = 0
    else:
        cur = init_tree
        for t in range(1, max_t + 1):
            nxt, led, had_inner = step_tree(rule, cur, variant=variant)
            for k in total_led:
                total_led[k] += led[k]
            sn = ser(nxt)
            nn, kn = count_N_K(nxt)
            states.append(nxt)
            strs.append(sn)
            Ns.append(nn)
            Ks.append(kn)
            sigs.append(sig2(nxt))
            inner_flags.append(had_inner)
            if repeat is None:
                if sn in seen:
                    repeat = [seen[sn], t, t - seen[sn]]
                else:
                    seen[sn] = t
            cur = nxt
            if nn >= N_MAX:
                exploded_at = t
                break

    return {
        "states": states,
        "strs": strs,
        "Ns": Ns,
        "Ks": Ks,
        "sigs": sigs,
        "inner_flags": inner_flags,
        "repeat": repeat,
        "exploded_at": exploded_at,
        "term_t": len(states) - 1,
        "ledger": total_led,
    }


def classify_cutoff(rule, sim, h, variant="main"):
    """Classify trajectory at cutoff h using only prefix 0..h."""
    if sim["exploded_at"] is not None and sim["exploded_at"] <= h:
        return {"classification": "runaway_explosion", "repeat": None, "halves": []}
    # First repeat within 0..h
    rep = None
    if sim["repeat"] is not None and sim["repeat"][1] <= h:
        rep = sim["repeat"]
    if rep is not None and rep[2] == 1:
        return {"classification": "frozen", "repeat": rep, "halves": []}
    # Last 128 transitions completely static
    if h >= 128 and all(sim["strs"][t] == sim["strs"][h - 128] for t in range(h - 127, h + 1)):
        return {"classification": "frozen", "repeat": rep, "halves": []}
    if rep is not None and 2 <= rep[2] <= 16:
        return {"classification": "short_cycle", "repeat": rep, "halves": []}
    if h < 128:
        return {"classification": "unresolved", "repeat": rep, "halves": []}

    halves = []
    ok = True
    is_ng = (variant == "no_growth")
    for u in (h - 128, h - 64):
        inner_cnt = sum(1 for t in range(u + 1, u + 65) if sim["inner_flags"][t])
        sig_changes = sum(1 for t in range(u + 1, u + 65) if sim["sigs"][t] != sim["sigs"][t - 1])
        if inner_cnt < 8 or sig_changes < 1:
            halves.append({"u": u, "inner_cnt": inner_cnt, "sig_changes": sig_changes, "witness": None})
            ok = False
            continue
        witness = None
        for t in range(u, u + 61):
            # t -> t+1 root-only (skip), respecting no_growth if applicable
            if is_ng:
                tm, _ = phase1(rule, sim["states"][t], root_only=True)
                nxt = tm
            else:
                nxt, _, _ = step_tree(rule, sim["states"][t], variant="skip")
            n1, _ = count_N_K(nxt)
            if n1 >= N_MAX:
                continue
            cur = nxt
            div_t = None
            for k in range(1, 5):
                tk = t + k
                if tk > h:
                    break
                if sig2(cur) != sim["sigs"][tk]:
                    div_t = tk
                    break
                if k < 4:
                    cur, _, _ = step_tree(rule, cur, variant=variant)
                    nk, _ = count_N_K(cur)
                    if nk >= N_MAX:
                        break
            if div_t is not None:
                witness = [t, div_t]
                break
        halves.append({"u": u, "inner_cnt": inner_cnt, "sig_changes": sig_changes, "witness": witness})
        if witness is None:
            ok = False

    cls = "living_folded" if ok else "unresolved"
    return {"classification": cls, "repeat": rep, "halves": halves}


# ---------------------------------------------------------------------------
# Probe and bare readout
# ---------------------------------------------------------------------------

def read_N_channel(rule, states, delay, exploded_at, variant="main", record_event=False, meta=None, events=None):
    if exploded_at is not None and exploded_at <= delay:
        return None
    if len(states) <= delay + 32:
        if record_event and exploded_at is not None and exploded_at > delay and exploded_at <= delay + 32:
            events.append({**meta, "route": "N", "time": exploded_at, "N": count_N_K(states[exploded_at])[0], "K": count_N_K(states[exploded_at])[1], "reason": "runaway_explosion"})
        return None
    return "".join(sig2(states[delay + k]) for k in range(1, 33))


def read_probe(rule, base_tree, side_char, delay, variant="main", meta=None, events=None):
    """Install mirror probe P0=(0(0..)T) or P1=(0T(0..)) at delay, read 16 steps."""
    if base_tree is None:
        return None
    k0 = (0, None, None)
    shell = (0, k0, base_tree) if side_char == "0" else (0, base_tree, k0)
    ns, ks = count_N_K(shell)
    if ns >= N_MAX:
        if events is not None and meta is not None:
            events.append({**meta, "route": f"P{side_char}@{delay}", "time": delay, "N": ns, "K": ks, "reason": "runaway_explosion"})
        return None
    cur = shell
    bits = []
    for k in range(1, 17):
        cur, _, _ = step_tree(rule, cur, variant=variant)
        nn, kn = count_N_K(cur)
        if nn >= N_MAX:
            if events is not None and meta is not None:
                events.append({**meta, "route": f"P{side_char}@{delay}", "time": delay + k, "N": nn, "K": kn, "reason": "runaway_explosion"})
            return None
        bits.append(sig2(cur))
    return "".join(bits)


# ---------------------------------------------------------------------------
# Damage run
# ---------------------------------------------------------------------------

def run_damage(rule, orig_states, orig_exp_at, t0, max_delta, target, variant="main", meta=None, events=None):
    if orig_exp_at is not None and orig_exp_at <= t0:
        return {"status": "exploded_before_damage", "target": None, "endpoints": None, "repeat": None,
                "collapse": False, "explosion_delta": None, "natural_explosion_delta": None,
                "first_equal": None, "peak_16": None, "surface_steps": 0, "curve": []}
    if target is None:
        return {"status": "no_target", "target": None, "endpoints": None, "repeat": None,
                "collapse": False, "explosion_delta": None, "natural_explosion_delta": None,
                "first_equal": None, "peak_16": None, "surface_steps": 0, "curve": []}

    p_path, side = target[0], target[1]
    c_path = p_path + str(side)
    orig_t0 = orig_states[t0]
    g_p = gap_index_of_path(orig_t0, p_path)
    g_c = gap_index_of_path(orig_t0, c_path)
    endpoints_0 = sorted([g_p, g_c])

    dmg_cur = rotate_at(orig_t0, p_path, side)
    dmg_states = [dmg_cur]
    seen = {ser(dmg_cur): 0}
    dmg_rep = None
    dmg_exp_d = None
    nat_exp_d = (orig_exp_at - t0) if (orig_exp_at is not None and t0 < orig_exp_at <= t0 + max_delta) else None

    if count_N_K(dmg_cur)[0] >= N_MAX:
        dmg_exp_d = 0
        if events is not None and meta is not None:
            events.append({**meta, "route": "damage", "time": t0, "N": count_N_K(dmg_cur)[0], "K": count_N_K(dmg_cur)[1], "reason": "runaway_explosion"})

    curve = []
    first_equal = None
    surface_steps = 0
    for d in range(max_delta + 1):
        if d > 0:
            if dmg_exp_d is not None:
                break
            dmg_cur, _, _ = step_tree(rule, dmg_cur, variant=variant)
            dmg_states.append(dmg_cur)
            sd = ser(dmg_cur)
            if dmg_rep is None:
                if sd in seen:
                    dmg_rep = [seen[sd], d, d - seen[sd]]
                else:
                    seen[sd] = d
            nd, kd = count_N_K(dmg_cur)
            if nd >= N_MAX:
                dmg_exp_d = d
                if events is not None and meta is not None:
                    events.append({**meta, "route": "damage", "time": t0 + d, "N": nd, "K": kd, "reason": "runaway_explosion"})
        if t0 + d < len(orig_states):
            df, M, out, sdev = compute_gap_diff(orig_states[t0 + d], dmg_cur, endpoints_0)
            curve.append([df, M, out, sdev])
            if first_equal is None and df == 0:
                first_equal = d
            surface_steps += sdev

    # Trim curve to at most max_delta + 1 and handle explosion window
    diffs = [c[0] for c in curve]
    denoms = [c[1] for c in curve]
    outsides = [c[2] for c in curve]
    peak_16 = max((diffs[i] / denoms[i] for i in range(min(17, len(curve)))), default=0.0)

    res = {
        "status": "ok",
        "target": list(target),
        "endpoints": endpoints_0,
        "repeat": dmg_rep,
        "collapse": dmg_rep is not None and dmg_rep[2] <= 16,
        "explosion_delta": dmg_exp_d,
        "natural_explosion_delta": nat_exp_d,
        "first_equal": first_equal,
        "peak_16": peak_16,
        "surface_steps": surface_steps,
        "curve": curve,
        "dmg_states": dmg_states,
        "dmg_exp_d": dmg_exp_d,
    }
    for h in (16, 64, 128, 256):
        if h <= max_delta:
            if h < len(curve):
                res[f"spread_{h}"] = diffs[h] / denoms[h]
                res[f"outside_affected_{h}"] = outsides[h]
            else:
                res[f"spread_{h}"] = None
                res[f"outside_affected_{h}"] = None
            if h in (64, 128, 256):
                de = dmg_exp_d is not None and dmg_exp_d <= h
                ne = nat_exp_d is not None and nat_exp_d <= h
                dr = dmg_rep if (dmg_rep is not None and dmg_rep[1] <= h) else None
                if de or ne:
                    res[f"class_{h}"] = f"chaotic_blender_{h}"
                elif h < len(curve):
                    res[f"class_{h}"] = classify_damage(h, diffs, denoms, outsides, peak_16, False, False, dr)
                else:
                    res[f"class_{h}"] = f"chaotic_blender_{h}"
    return res


def hamming(a, b):
    return sum(1 for x, y in zip(a, b) if x != y)


def pair_metrics(strs):
    """Given 8 equal-length bitstrings (or None if incomplete), compute multi-bit metrics."""
    if any(s is None for s in strs):
        return None
    d8 = len(set(strs))
    pairs = [hamming(strs[i], strs[j]) for i in range(8) for j in range(i + 1, 8)]
    return {
        "distinct_8": d8,
        "log2_distinct": math.log2(d8),
        "pair_sum": sum(pairs),
        "pair_mean": sum(pairs) / 28.0,
        "nonzero_pairs": sum(1 for p in pairs if p > 0),
    }


def xor_C_metrics(p0s, p1s):
    if any(s is None for s in p0s) or any(s is None for s in p1s):
        return None
    vals = []
    for i in range(8):
        for j in range(i + 1, 8):
            c = sum(1 for a, b, cc, d in zip(p0s[i], p1s[i], p0s[j], p1s[j]) if (a != b) != (cc != d))
            vals.append(c)
    return {
        "C_nonzero_pairs": sum(1 for v in vals if v > 0),
        "C_sum": sum(vals),
        "C_mean": sum(vals) / 28.0,
    }


def xor_C_two(p0_a, p1_a, p0_b, p1_b):
    if any(x is None for x in (p0_a, p1_a, p0_b, p1_b)):
        return 0
    return sum(1 for a, b, c, d in zip(p0_a, p1_a, p0_b, p1_b) if (a != b) != (c != d))


def identity_match(clean_strs, inj_strs):
    """Match each injured string against clean 8 reference strings."""
    clean_complete = all(s is not None for s in clean_strs)
    # Clean unique count (even if incomplete, compute None)
    clean_unique = 0
    if clean_complete:
        for i in range(8):
            dists = [hamming(clean_strs[i], clean_strs[j]) for j in range(8)]
            m = min(dists)
            nn = [j for j, dv in enumerate(dists) if dv == m]
            if nn == [i]:
                clean_unique += 1
    if not clean_complete:
        return {"valid": 0, "strict": 0, "fractional": 0.0, "same": 0, "clean_unique": 0, "matches": []}

    matches = []
    strict = 0
    frac = 0.0
    same = 0
    valid = 0
    for i in range(8):
        s = inj_strs[i]
        if s is None:
            matches.append({"history": HISTS[i], "nearest": [], "minimum": None, "unique": False, "credit": "0", "own": None, "clean_unique": (sum(1 for j in range(8) if hamming(clean_strs[i], clean_strs[j]) == 0) == 1)})
            continue
        valid += 1
        dists = [hamming(s, clean_strs[j]) for j in range(8)]
        m = min(dists)
        nn = [j for j, dv in enumerate(dists) if dv == m]
        own = dists[i]
        if own == 0:
            same += 1
        if nn == [i]:
            strict += 1
            frac += 1.0
            cred = "1"
        elif i in nn:
            frac += 1.0 / len(nn)
            cred = f"1/{len(nn)}"
        else:
            cred = "0"
        matches.append({
            "history": HISTS[i],
            "nearest": [HISTS[j] for j in nn],
            "minimum": m,
            "unique": nn == [i],
            "credit": cred,
            "own": own,
            "clean_unique": (sum(1 for j in range(8) if hamming(clean_strs[i], clean_strs[j]) == 0) == 1),
        })
    return {
        "valid": valid,
        "strict": strict,
        "fractional": frac,
        "same": same,
        "clean_unique": clean_unique,
        "matches": matches,
    }


def canonical_cycle(strs, repeat):
    """Canonicalize [a, b) ordered full-state cycle by rotating lex-smallest state to front."""
    a, b, p = repeat
    cyc = strs[a:b]
    min_i = min(range(len(cyc)), key=lambda i: cyc[i])
    rot = cyc[min_i:] + cyc[:min_i]
    sha = hashlib.sha256("\n".join(rot).encode("utf-8")).hexdigest()
    return rot, sha, p


def main():
    run_preflight()

    # Load and verify inputs.json
    with open(os.path.join(IN_DIR, "inputs.json"), "r", encoding="utf-8") as f:
        inputs = json.load(f)
    assert len(inputs) == 36
    input_map = {}
    for row in inputs:
        iid = row["id"]
        input_map[iid] = row
        # Verify stateful bits are all zero and strip matches unlabeled topology
        base_s = row["stateful"]["base"]
        base_t = parse_tree(base_s)
        assert all_bits_zero(base_t), f"Nonzero bit in stateful base {iid}"
        assert strip_bits(base_t) == parse_unlabeled(row["base"]), f"Topology mismatch in base {iid}"
        if "histories" in row.get("stateful", {}):
            for h, hs in row["stateful"]["histories"].items():
                ht = parse_tree(hs)
                assert all_bits_zero(ht), f"Nonzero bit in stateful hist {iid}/{h}"
                assert strip_bits(ht) == parse_unlabeled(row["histories"][h]), f"Topology mismatch {iid}/{h}"
    print("Input stateful checks: total=36, failures=0")

    # Load cases.csv preserving history as string with leading zeros
    with open(os.path.join(IN_DIR, "cases.csv"), "r", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    assert len(cases) == 2424

    events = []
    trajectories = {r: {"A": {}, "B": {}, "D": {}} for r in RULES}
    edits = {r: {"A": {}, "B": {}} for r in RULES}
    exposure = {r: {"A": {}, "B": {}} for r in RULES}
    details = {r: {"A_damage": {}, "groups": {}, "D_pairs": {}} for r in RULES}
    readings_lookup = {}  # (rule, queue, input_id, variant, history, delay, duration) -> dict

    m12_ids = [r["id"] for r in inputs if r["id"].startswith("r") and int(r["id"][1:]) >= 18]
    assert len(m12_ids) == 15
    random_ids = [r["id"] for r in inputs if r["id"].startswith("r")]
    assert len(random_ids) == 30

    for rule in RULES:
        # ---------------- Queue A ----------------
        for row in inputs:
            iid = row["id"]
            init_t = parse_tree(row["stateful"]["base"])
            sim = simulate_natural(rule, init_t, 2048, variant="main")
            if sim["exploded_at"] is not None:
                et = sim["exploded_at"]
                events.append({
                    "rule": rule, "queue": "A", "input_id": iid, "variant": "main",
                    "history": "base", "route": "natural", "time": et,
                    "N": sim["Ns"][et], "K": sim["Ks"][et], "reason": "runaway_explosion"
                })
            checkpoints = {str(h): classify_cutoff(rule, sim, h) for h in CUTOFFS}
            prefix_end = (sim["repeat"][1] if sim["repeat"] is not None else sim["term_t"])
            prefix_sha = sha256_lines(sim["strs"][:prefix_end + 1])

            # Record transition from 512 living_folded -> first exit
            exit_512 = None
            if checkpoints["512"]["classification"] == "living_folded":
                if sim["exploded_at"] is not None and sim["exploded_at"] > 512:
                    exit_512 = {"type": "runaway_explosion", "time": sim["exploded_at"]}
                elif sim["repeat"] is not None and sim["repeat"][1] > 512 and sim["repeat"][2] == 1:
                    exit_512 = {"type": "frozen", "time": sim["repeat"][1]}
                elif sim["repeat"] is not None and sim["repeat"][1] > 512 and 2 <= sim["repeat"][2] <= 16:
                    exit_512 = {"type": "short_cycle", "time": sim["repeat"][1]}
                elif checkpoints["1024"]["classification"] == "unresolved":
                    exit_512 = {"type": "unresolved", "time": 1024}
                elif checkpoints["2048"]["classification"] == "unresolved":
                    exit_512 = {"type": "unresolved", "time": 2048}

            trajectories[rule]["A"][iid] = {
                "stop": sim["term_t"],
                "exploded": sim["exploded_at"],
                "repeat": sim["repeat"],
                "N_init": sim["Ns"][0], "N_min": min(sim["Ns"]), "N_max": max(sim["Ns"]), "N_end": sim["Ns"][-1],
                "K_init": sim["Ks"][0], "K_min": min(sim["Ks"]), "K_max": max(sim["Ks"]), "K_end": sim["Ks"][-1],
                "K_threshold": (max(sim["Ks"]) >= 3 and sim["Ks"][-1] >= 2),
                "checkpoints": checkpoints,
                "exit_512": exit_512,
                "prefix_sha256": prefix_sha,
                "N_series": sim["Ns"],
                "K_series": sim["Ks"],
                "_strs_2048": sim["strs"] if checkpoints["2048"]["classification"] == "living_folded" else None,
            }
            edits[rule]["A"][f"{iid}/base"] = {
                "expand": sim["ledger"]["expand"],
                "absorb": sim["ledger"]["absorb"],
                "bud": sim["ledger"]["sprout"],
                "death": sim["ledger"]["apoptosis"],
                "new_parent_K": 0,
                "fold_delta_K": 0,
            }
            # A damage at t=384 for all m=12 and any s with 384 living_folded
            do_dmg = (iid in m12_ids) or (iid.startswith("s") and checkpoints["384"]["classification"] == "living_folded")
            if do_dmg:
                tgt = None
                if sim["exploded_at"] is None or sim["exploded_at"] > 384:
                    tgt = select_base_target(sim["states"][384])
                dres = run_damage(
                    rule, sim["states"], sim["exploded_at"], 384, 256, tgt, variant="main",
                    meta={"rule": rule, "queue": "A", "input_id": iid, "variant": "main", "history": "base"},
                    events=events,
                )
                dres.pop("dmg_states", None)
                dres.pop("dmg_exp_d", None)
                details[rule]["A_damage"][iid] = dres

        # ---------------- Queue B & C ----------------
        b_sims = {}
        for iid in m12_ids:
            row = input_map[iid]
            b_sims[iid] = {}
            trajectories[rule]["B"][iid] = {}
            eps6 = [p for p, s in row["sites"]] + [p + str(s) for p, s in row["sites"]]
            assert len(eps6) == 6 and len(set(eps6)) == 6, f"Bad endpoints for {iid}: {eps6}"
            # Build clean 512 readings and injured 512 readings
            clean_512 = {ch: [] for ch in ("N", "P0", "P1", "J")}
            inj_512 = {ch: [] for ch in ("N", "P0", "P1", "J")}
            clean_states_512 = []
            inj_states_512 = []
            grp_dmg = {}

            for h in HISTS:
                ht = parse_tree(row["stateful"]["histories"][h])
                sim = simulate_natural(rule, ht, 1056, variant="main")
                b_sims[iid][h] = sim
                if sim["exploded_at"] is not None:
                    et = sim["exploded_at"]
                    events.append({
                        "rule": rule, "queue": "B", "input_id": iid, "variant": "main",
                        "history": h, "route": "natural", "time": et,
                        "N": sim["Ns"][et], "K": sim["Ks"][et], "reason": "runaway_explosion"
                    })
                prefix_end = (sim["repeat"][1] if sim["repeat"] is not None else sim["term_t"])
                trajectories[rule]["B"][iid][h] = {
                    "stop": sim["term_t"],
                    "exploded": sim["exploded_at"],
                    "repeat": sim["repeat"],
                    "N_init": sim["Ns"][0], "N_min": min(sim["Ns"]), "N_max": max(sim["Ns"]), "N_end": sim["Ns"][-1],
                    "K_init": sim["Ks"][0], "K_min": min(sim["Ks"]), "K_max": max(sim["Ks"]), "K_end": sim["Ks"][-1],
                    "prefix_sha256": sha256_lines(sim["strs"][:prefix_end + 1]),
                }
                edits[rule]["B"][f"{iid}/{h}"] = {
                    "expand": sim["ledger"]["expand"],
                    "absorb": sim["ledger"]["absorb"],
                    "bud": sim["ledger"]["sprout"],
                    "death": sim["ledger"]["apoptosis"],
                    "new_parent_K": 0,
                    "fold_delta_K": 0,
                }

                # B readouts at delay = 256, 512, 1024
                for dly in (256, 512, 1024):
                    meta = {"rule": rule, "queue": "B", "input_id": iid, "variant": "main", "history": h}
                    n_str = read_N_channel(rule, sim["states"], dly, sim["exploded_at"], record_event=False)
                    if sim["exploded_at"] is not None and sim["exploded_at"] <= dly:
                        p0_str = None
                        p1_str = None
                        st_str = None
                        status = "runaway_explosion"
                    else:
                        st_str = sim["strs"][dly]
                        p0_str = read_probe(rule, sim["states"][dly], "0", dly, variant="main", meta=meta, events=events)
                        p1_str = read_probe(rule, sim["states"][dly], "1", dly, variant="main", meta=meta, events=events)
                        if n_str is None or p0_str is None or p1_str is None:
                            status = "runaway_explosion"
                        else:
                            status = "ok"
                    readings_lookup[(rule, "B", iid, "main", h, str(dly), "32")] = {
                        "status": status,
                        "state": st_str or "",
                        "N": n_str or "",
                        "P0": p0_str or "",
                        "P1": p1_str or "",
                    }
                    if dly == 512:
                        clean_states_512.append(st_str)
                        clean_512["N"].append(n_str)
                        clean_512["P0"].append(p0_str)
                        clean_512["P1"].append(p1_str)
                        clean_512["J"].append((p0_str + p1_str) if (p0_str is not None and p1_str is not None) else None)

                # C injured run at t=384 -> 512 (delta=128)
                tgt = None
                if sim["exploded_at"] is None or sim["exploded_at"] > 384:
                    tgt = select_sep_target(sim["states"][384], eps6)
                c_meta = {"rule": rule, "queue": "C", "input_id": iid, "variant": "main", "history": h}
                dres = run_damage(rule, sim["states"], sim["exploded_at"], 384, 128, tgt, variant="main", meta=c_meta, events=events)
                dmg_states = dres.pop("dmg_states", None)
                dmg_exp_d = dres.pop("dmg_exp_d", None)
                grp_dmg[h] = dres

                if dres["status"] != "ok":
                    inj_st = None
                    in_s = ip0 = ip1 = ij = None
                    c_status = dres["status"]
                elif dmg_exp_d is not None and dmg_exp_d <= 128:
                    inj_st = None
                    in_s = ip0 = ip1 = ij = None
                    c_status = "runaway_explosion"
                else:
                    assert len(dmg_states) > 128, f"dmg_states too short for {rule}/{iid}/{h}: {len(dmg_states)}"
                    dmg_512 = dmg_states[128]
                    inj_st = ser(dmg_512)
                    # Continue injured copy 32 steps for N readout
                    cur = dmg_512
                    bits = []
                    n_ok = True
                    for k in range(1, 33):
                        cur, _, _ = step_tree(rule, cur, variant="main")
                        nn, kn = count_N_K(cur)
                        if nn >= N_MAX:
                            events.append({**c_meta, "route": "N@512", "time": 512 + k, "N": nn, "K": kn, "reason": "runaway_explosion"})
                            n_ok = False
                            break
                        bits.append(sig2(cur))
                    in_s = "".join(bits) if n_ok else None
                    ip0 = read_probe(rule, dmg_512, "0", 512, variant="main", meta=c_meta, events=events)
                    ip1 = read_probe(rule, dmg_512, "1", 512, variant="main", meta=c_meta, events=events)
                    ij = (ip0 + ip1) if (ip0 is not None and ip1 is not None) else None
                    c_status = "ok" if (in_s is not None and ip0 is not None and ip1 is not None) else "runaway_explosion"

                readings_lookup[(rule, "C", iid, "main", h, "512", "32")] = {
                    "status": c_status,
                    "state": inj_st or "",
                    "N": in_s or "",
                    "P0": ip0 or "",
                    "P1": ip1 or "",
                }
                inj_states_512.append(inj_st)
                inj_512["N"].append(in_s)
                inj_512["P0"].append(ip0)
                inj_512["P1"].append(ip1)
                inj_512["J"].append(ij)

            # Group identity & flags
            ident = {ch: identity_match(clean_512[ch], inj_512[ch]) for ch in ("N", "P0", "P1", "J")}
            all_self_healed = all(grp_dmg[h].get("class_128") == "self_healed_128" for h in HISTS)
            inj_complete = all(x is not None for x in inj_states_512)
            flags = {}
            for ch in ("N", "J"):
                clean_d = len(set(clean_512[ch])) if all(x is not None for x in clean_512[ch]) else None
                dmg_d = len(set(inj_512[ch])) if all(x is not None for x in inj_512[ch]) else None
                amnesic = bool(inj_complete and all_self_healed and dmg_d == 1)
                new_collapse = bool(clean_d is not None and dmg_d is not None and clean_d > 1 and dmg_d == 1)
                mixed_single = bool(inj_complete and any(grp_dmg[h].get("class_128") == "self_healed_128" for h in HISTS) and dmg_d == 1)
                flags[ch] = {
                    "clean_distinct": clean_d,
                    "damaged_distinct": dmg_d,
                    "all_self_healed": all_self_healed,
                    "amnesic_self_heal": amnesic,
                    "amnesic_preexisting": bool(amnesic and clean_d == 1),
                    "new_collapse": new_collapse,
                    "mixed_single": mixed_single,
                }
            details[rule]["groups"][iid] = {
                "clean": {"states_512": clean_states_512, **clean_512},
                "injured": {"states_512": inj_states_512, **inj_512},
                "identity": ident,
                "flags": flags,
                "damage": grp_dmg,
            }

        # ---------------- Queue D ----------------
        for iid in m12_ids:
            row = input_map[iid]
            trajectories[rule]["D"][iid] = {}
            details[rule]["D_pairs"][iid] = {}

            # main reuses A@512, A_damage@64, B@512 H000/H001
            a_ckpt = trajectories[rule]["A"][iid]["checkpoints"]["512"]["classification"]
            a_dmg = details[rule]["A_damage"][iid]
            d_cls_main = a_dmg.get("class_64")
            sp_64_main = a_dmg.get("spread_64")
            r000 = readings_lookup[(rule, "B", iid, "main", "000", "512", "32")]
            r001 = readings_lookup[(rule, "B", iid, "main", "001", "512", "32")]
            for hh, rr in (("000", r000), ("001", r001)):
                st = "ok" if (rr["P0"] and rr["P1"]) else "runaway_explosion"
                readings_lookup[(rule, "D", iid, "main", hh, "512", "16")] = {
                    "status": st, "state": rr["state"], "N": "", "P0": rr["P0"], "P1": rr["P1"],
                }
            c_main = xor_C_two(r000["P0"] or None, r000["P1"] or None, r001["P0"] or None, r001["P1"] or None)
            liv_main = (a_ckpt == "living_folded")
            loc_main = bool(liv_main and d_cls_main == "true_localized_64")
            details[rule]["D_pairs"][iid]["main"] = {
                "C": c_main, "C_hit": c_main > 0, "living": liv_main,
                "live_local": loc_main, "damage_class": d_cls_main, "spread_64": sp_64_main,
            }

            for var in ("freeze_inner", "no_growth"):
                sim0 = simulate_natural(rule, parse_tree(row["stateful"]["histories"]["000"]), 512, variant=var)
                sim1 = simulate_natural(rule, parse_tree(row["stateful"]["histories"]["001"]), 512, variant=var)
                for hh, ss in (("000", sim0), ("001", sim1)):
                    if ss["exploded_at"] is not None:
                        et = ss["exploded_at"]
                        events.append({
                            "rule": rule, "queue": "D", "input_id": iid, "variant": var,
                            "history": hh, "route": "natural", "time": et,
                            "N": ss["Ns"][et], "K": ss["Ks"][et], "reason": "runaway_explosion"
                        })
                p_end = sim0["repeat"][1] if sim0["repeat"] is not None else sim0["term_t"]
                trajectories[rule]["D"][iid][var] = {
                    "stop": sim0["term_t"],
                    "exploded": sim0["exploded_at"],
                    "repeat": sim0["repeat"],
                    "N_init": sim0["Ns"][0], "N_min": min(sim0["Ns"]), "N_max": max(sim0["Ns"]), "N_end": sim0["Ns"][-1],
                    "K_init": sim0["Ks"][0], "K_min": min(sim0["Ks"]), "K_max": max(sim0["Ks"]), "K_end": sim0["Ks"][-1],
                    "prefix_sha256": sha256_lines(sim0["strs"][:p_end + 1]),
                    "N_series": sim0["Ns"],
                    "K_series": sim0["Ks"],
                }
                ckpt512 = classify_cutoff(rule, sim0, 512, variant=var)["classification"]
                tgt = select_base_target(sim0["states"][384]) if (sim0["exploded_at"] is None or sim0["exploded_at"] > 384) else None
                dres = run_damage(
                    rule, sim0["states"], sim0["exploded_at"], 384, 64, tgt, variant=var,
                    meta={"rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": "000"},
                    events=events,
                )
                dres.pop("dmg_states", None)
                dres.pop("dmg_exp_d", None)

                pair_p = {}
                for hh, ss in (("000", sim0), ("001", sim1)):
                    meta = {"rule": rule, "queue": "D", "input_id": iid, "variant": var, "history": hh}
                    if ss["exploded_at"] is not None and ss["exploded_at"] <= 512:
                        p0_s = p1_s = st_s = None
                        status = "runaway_explosion"
                    else:
                        st_s = ss["strs"][512]
                        p0_s = read_probe(rule, ss["states"][512], "0", 512, variant=var, meta=meta, events=events)
                        p1_s = read_probe(rule, ss["states"][512], "1", 512, variant=var, meta=meta, events=events)
                        status = "ok" if (p0_s is not None and p1_s is not None) else "runaway_explosion"
                    readings_lookup[(rule, "D", iid, var, hh, "512", "16")] = {
                        "status": status, "state": st_s or "", "N": "", "P0": p0_s or "", "P1": p1_s or "",
                    }
                    pair_p[hh] = (p0_s, p1_s)
                c_val = xor_C_two(pair_p["000"][0], pair_p["000"][1], pair_p["001"][0], pair_p["001"][1])
                liv = (ckpt512 == "living_folded")
                d_cls = dres.get("class_64")
                loc = bool(liv and d_cls == "true_localized_64")
                details[rule]["D_pairs"][iid][var] = {
                    "C": c_val, "C_hit": c_val > 0, "living": liv,
                    "live_local": loc, "damage_class": d_cls, "spread_64": dres.get("spread_64"),
                }

    # ---------------- Write readings.csv ----------------
    readings_path = os.path.join(BASE_DIR, "readings.csv")
    out_cols = ["rule", "queue", "input_id", "variant", "history", "delay", "duration", "status", "state", "N", "P0", "P1"]
    written_rows = 0
    with open(readings_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols)
        w.writeheader()
        for cr in cases:
            if cr["queue"] == "A":
                continue
            key = (cr["rule"], cr["queue"], cr["input_id"], cr["variant"], cr["history"], cr["delay"], cr["duration"])
            val = readings_lookup[key]
            w.writerow({**cr, **val})
            written_rows += 1
    assert written_rows == 2280

    # ---------------- Compute verdicts & extra diagnostics ----------------
    candidates_summary = {}
    tail_NKU = {}
    cycles_2048 = {}
    b512_split = {}

    # First compute S1b's B@512 N collision set as reference baseline
    s1b_n_collision_set = set()

    for rule in RULES:
        # Queue A summaries
        single_k_ok = False
        single_k_partial = False
        a_nat_exp = 0
        unrep_30 = 0
        unrep_12 = 0
        cls_2048 = Counter()
        fin_N = []
        fin_K = []
        fin_U = []
        cycle_map = {}
        unrep_living = []

        for row in inputs:
            iid = row["id"]
            tr = trajectories[rule]["A"][iid]
            if tr["exploded"] is not None:
                a_nat_exp += 1
            c2048 = tr["checkpoints"]["2048"]["classification"]
            cls_2048[c2048] += 1
            if iid in SINGLE_K_SUBSET and tr["exploded"] is None and tr["K_threshold"]:
                if c2048 == "living_folded":
                    single_k_ok = True
                else:
                    single_k_partial = True
            if iid in random_ids and tr["exploded"] is None:
                if tr["repeat"] is None:
                    unrep_30 += 1
                    if iid in m12_ids:
                        unrep_12 += 1
                ns_tail = tr["N_series"][1921:2049]
                ks_tail = tr["K_series"][1921:2049]
                us_tail = [n - 2 * k + 1 for n, k in zip(ns_tail, ks_tail)]
                fin_N.append(sum(ns_tail) / 128.0)
                fin_K.append(sum(ks_tail) / 128.0)
                fin_U.append(sum(us_tail) / 128.0)
            if c2048 == "living_folded":
                if tr["repeat"] is not None:
                    strs_full = tr.pop("_strs_2048")
                    rot, csha, per = canonical_cycle(strs_full, tr["repeat"])
                    cycle_map.setdefault(csha, {"period": per, "members": []})["members"].append(iid)
                else:
                    tr.pop("_strs_2048", None)
                    unrep_living.append(iid)
            else:
                tr.pop("_strs_2048", None)

        cycles_2048[rule] = {
            "living_folded_count": cls_2048["living_folded"],
            "distinct_cycles": len(cycle_map),
            "unrepeated_living": unrep_living,
            "cycles": sorted(
                [{"sha256": k, "period": v["period"], "members": v["members"]} for k, v in cycle_map.items()],
                key=lambda x: (-len(x["members"]), x["period"], x["sha256"]),
            ),
        }
        tail_NKU[rule] = {
            "count": len(fin_K),
            "N_mean": sum(fin_N) / len(fin_N) if fin_N else None,
            "K_mean": sum(fin_K) / len(fin_K) if fin_K else None,
            "U_mean": sum(fin_U) / len(fin_U) if fin_U else None,
        }

        # Queue B natural explosions & B@512 split
        b_nat_exp = 0
        for iid in m12_ids:
            for h in HISTS:
                if trajectories[rule]["B"][iid][h]["exploded"] is not None:
                    b_nat_exp += 1

        split_rule = {"N": Counter(), "J": Counter(), "incomplete_groups": [], "collision_members_N": [], "collision_members_J": []}
        for iid in m12_ids:
            g = details[rule]["groups"][iid]
            st_list = g["clean"]["states_512"]
            n_list = g["clean"]["N"]
            p0_list = g["clean"]["P0"]
            p1_list = g["clean"]["P1"]
            j_list = [(p0_list[i] + p1_list[i]) if (p0_list[i] is not None and p1_list[i] is not None) else None for i in range(8)]
            st_cnt = Counter(s for s in st_list if s is not None)
            n_cnt = Counter(s for s in n_list if s is not None)
            j_cnt = Counter(s for s in j_list if s is not None)
            if any(s is None for s in st_list) or any(s is None for s in j_list):
                split_rule["incomplete_groups"].append(iid)
            for ch, r_list, r_cnt in (("N", n_list, n_cnt), ("J", j_list, j_cnt)):
                for i in range(8):
                    st = st_list[i]
                    rd = r_list[i]
                    if st is None:
                        split_rule[ch]["missing_state"] += 1
                    elif rd is None:
                        split_rule[ch]["missing_read"] += 1
                    elif st_cnt[st] >= 2:
                        split_rule[ch]["merged"] += 1
                    elif r_cnt[rd] >= 2:
                        split_rule[ch]["collision"] += 1
                        split_rule[f"collision_members_{ch}"].append([iid, HISTS[i]])
                        if rule == "S1b" and ch == "N":
                            s1b_n_collision_set.add((iid, HISTS[i]))
                    else:
                        split_rule[ch]["unique"] += 1
        b512_split[rule] = {
            "N": dict(split_rule["N"]),
            "J": dict(split_rule["J"]),
            "incomplete_groups": split_rule["incomplete_groups"],
            "collision_members_N": split_rule["collision_members_N"],
            "collision_members_J": split_rule["collision_members_J"],
        }

        # Queue C summaries
        c_ident = {}
        amnesic_any = False
        for ch in ("N", "P0", "P1", "J"):
            strict = sum(details[rule]["groups"][iid]["identity"][ch]["strict"] for iid in m12_ids)
            frac = sum(details[rule]["groups"][iid]["identity"][ch]["fractional"] for iid in m12_ids)
            same = sum(details[rule]["groups"][iid]["identity"][ch]["same"] for iid in m12_ids)
            cu = sum(details[rule]["groups"][iid]["identity"][ch]["clean_unique"] for iid in m12_ids)
            valid = sum(details[rule]["groups"][iid]["identity"][ch]["valid"] for iid in m12_ids)
            c_ident[ch] = {
                "strict": strict, "strict_rate": strict / 120.0,
                "fractional_rate": frac / 120.0,
                "same": same, "clean_unique": cu, "valid": valid,
            }
        clean_mean_d = {}
        dmg_mean_d = {}
        for ch in ("N", "J"):
            cd_vals = [details[rule]["groups"][iid]["flags"][ch]["clean_distinct"] for iid in m12_ids]
            dd_vals = [details[rule]["groups"][iid]["flags"][ch]["damaged_distinct"] for iid in m12_ids]
            clean_mean_d[ch] = sum(v for v in cd_vals if v is not None) / 15.0
            dmg_mean_d[ch] = sum(v for v in dd_vals if v is not None) / 15.0
            if any(details[rule]["groups"][iid]["flags"][ch]["amnesic_self_heal"] for iid in m12_ids):
                amnesic_any = True

        # Queue D ablation margins
        d_res = {}
        for metric in ("C_hit", "living", "live_local"):
            counts = {v: sum(1 for iid in m12_ids if details[rule]["D_pairs"][iid][v][metric]) for v in ("main", "freeze_inner", "no_growth")}
            margin = counts["main"] - max(counts["freeze_inner"], counts["no_growth"])
            d_res[metric] = {"counts": counts, "margin": margin}

        # Verdicts
        v_seed = "PASS" if single_k_ok else ("PARTIAL" if single_k_partial else "FAIL")
        if a_nat_exp > 0 or b_nat_exp > 5:
            v_stab = "FAIL"
        elif a_nat_exp == 0 and b_nat_exp == 0 and unrep_30 > 3:
            v_stab = "PASS"
        else:
            v_stab = "PARTIAL"
        n_st = c_ident["N"]["strict"]
        j_st = c_ident["J"]["strict"]
        if n_st < 54 or j_st < 54 or amnesic_any:
            v_mem = "FAIL"
        elif (
            n_st >= 72 and j_st >= 72
            and dmg_mean_d["N"] >= 4.0 and dmg_mean_d["J"] >= 4.0
            and dmg_mean_d["N"] >= 0.9 * clean_mean_d["N"]
            and dmg_mean_d["J"] >= 0.9 * clean_mean_d["J"]
        ):
            v_mem = "PASS"
        else:
            v_mem = "PARTIAL"
        max_m = max(d_res[m]["margin"] for m in ("C_hit", "living", "live_local"))
        v_abl = "PASS" if max_m >= 2 else ("PARTIAL" if max_m == 1 else "FAIL")

        candidates_summary[rule] = {
            "verdicts": {"seed": v_seed, "stability": v_stab, "memory": v_mem, "ablation": v_abl},
            "A": {"natural_explosions": a_nat_exp, "unrepeated_30": unrep_30, "unrepeated_12": unrep_12, "classes_2048": dict(cls_2048)},
            "B": {"natural_explosions": b_nat_exp},
            "C": {"identity": c_ident, "clean_mean_distinct": clean_mean_d, "damaged_mean_distinct": dmg_mean_d, "amnesic_any": amnesic_any},
            "D": d_res,
        }

    # Add fate of S1b's N collision set & fixed 24-history subset across all rules
    for rule in RULES:
        fate_s1b = Counter()
        fate_fixed24 = Counter()
        for iid in m12_ids:
            g = details[rule]["groups"][iid]
            st_list = g["clean"]["states_512"]
            n_list = g["clean"]["N"]
            st_cnt = Counter(s for s in st_list if s is not None)
            n_cnt = Counter(s for s in n_list if s is not None)
            for i, h in enumerate(HISTS):
                st = st_list[i]
                rd = n_list[i]
                if st is None:
                    lbl = "missing_state"
                elif rd is None:
                    lbl = "missing_read"
                elif st_cnt[st] >= 2:
                    lbl = "merged"
                elif n_cnt[rd] >= 2:
                    lbl = "collision"
                else:
                    lbl = "unique"
                if (iid, h) in s1b_n_collision_set:
                    fate_s1b[lbl] += 1
                if (iid, h) in FIXED_COLLISION_SUBSET:
                    fate_fixed24[lbl] += 1
        b512_split[rule]["fate_of_s1b_N_collision"] = dict(fate_s1b)
        b512_split[rule]["fate_of_fixed_24"] = dict(fate_fixed24)

    # Total damage frames check
    total_dmg_frames = 0
    for rule in RULES:
        for d in details[rule]["A_damage"].values():
            total_dmg_frames += len(d.get("curve", []))
        for g in details[rule]["groups"].values():
            for d in g["damage"].values():
                total_dmg_frames += len(d.get("curve", []))

    summary = {
        "candidates": candidates_summary,
        "tail_NKU": tail_NKU,
        "cycles_2048": cycles_2048,
        "b512_split": b512_split,
        "counts": {
            "readings": written_rows,
            "events": len(events),
            "traces": sum(len(trajectories[r]["A"]) + sum(len(v) for v in trajectories[r]["B"].values()) + sum(len(v) for v in trajectories[r]["D"].values()) for r in RULES),
            "natural_edit_ledgers": sum(len(edits[r]["A"]) + len(edits[r]["B"]) for r in RULES),
            "damage_frames_AC": total_dmg_frames,
        },
    }
    diagnostics = {
        "events": events,
        "edits": edits,
        "exposure": exposure,
        "details": details,
        "cycles_2048": cycles_2048,
        "b512_split": b512_split,
    }

    with open(os.path.join(BASE_DIR, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    with open(os.path.join(BASE_DIR, "trajectories_summary.json"), "w", encoding="utf-8") as f:
        json.dump(trajectories, f, ensure_ascii=False)
    with open(os.path.join(BASE_DIR, "diagnostics.json"), "w", encoding="utf-8") as f:
        json.dump(diagnostics, f, ensure_ascii=False)

    print(f"DONE: readings={written_rows}, events={len(events)}, traces={summary['counts']['traces']}, ledgers={summary['counts']['natural_edit_ledgers']}, AC_damage_frames={total_dmg_frames}")
    print("\n=== VERDICTS & KEY METRICS ===")
    for rule in RULES:
        c = candidates_summary[rule]
        print(
            f"  {rule:4s}: {c['verdicts']} | A_exp={c['A']['natural_explosions']} B_exp={c['B']['natural_explosions']} "
            f"unrep30={c['A']['unrepeated_30']} | N={c['C']['identity']['N']['strict']}/{c['C']['identity']['N']['fractional_rate']*120:.1f} "
            f"J={c['C']['identity']['J']['strict']}/{c['C']['identity']['J']['fractional_rate']*120:.1f} "
            f"| cyc={cycles_2048[rule]['distinct_cycles']}/{cycles_2048[rule]['living_folded_count']} "
            f"| B512_N={b512_split[rule]['N']} B512_J={b512_split[rule]['J']} "
            f"| D=({c['D']['C_hit']['margin']},{c['D']['living']['margin']},{c['D']['live_local']['margin']})"
        )


if __name__ == "__main__":
    main()
