#!/usr/bin/env python3
"""Independent blind-review simulator for atom/round3.

Implemented solely from DESIGN.md, REVIEW.md, inputs.json, and cases.csv
using only the Python standard library.
"""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

HERE = Path(__file__).resolve().parent
T_MAX = 512
LATE_START = 384  # transitions 384->385 .. 511->512 (steps t=385..512)
SNAPSHOT_STEPS = {0, 16, 32, 64, 128, 256, 384, 512}
DELAYS = (32, 128, 256)

# ---------------------------------------------------------------------------
# M1: Directed relation graph (represented as tuple of ints bitmask per row)
# ---------------------------------------------------------------------------

def m1_from_edges(n: int, edges: Sequence[Sequence[int]]) -> Tuple[int, ...]:
    rows = [0] * n
    for u, v in edges:
        if u != v:
            rows[u] |= 1 << v
    return tuple(rows)


def popcount(x: int) -> int:
    return bin(x).count("1")


def m1_edge_count(mat: Tuple[int, ...]) -> int:
    return sum(popcount(r) for r in mat)


def m1_sig(mat: Tuple[int, ...]) -> str:
    n = len(mat)
    out_p = popcount(mat[0]) & 1
    in_p = sum((mat[i] & 1) for i in range(1, n)) & 1
    return f"{out_p}{in_p}"


def m1_snapshot(mat: Tuple[int, ...]) -> str:
    n = len(mat)
    return "/".join(
        "".join("1" if (mat[i] >> j) & 1 else "0" for j in range(n))
        for i in range(n)
    )


def m1_flatten(mat: Tuple[int, ...]) -> Tuple[int, ...]:
    # Keep only row 0 and column 0 (bit 0 of rows 1..n-1)
    n = len(mat)
    res = [mat[0] & ~1]
    for i in range(1, n):
        res.append(mat[i] & 1)
    return tuple(res)


def m1_step(mat: Tuple[int, ...], variant: str) -> Tuple[Tuple[int, ...], int, int, int]:
    """Advance M1 one synchronous step.

    Returns (new_mat, inner_flips, outer_flips, changed).
    """
    n = len(mat)
    # Precompute column bitmasks for reverse edge lookup A[j, i]
    # A'[i, j] = A[j, i] ^ (parity of k with A[i, k] & A[k, j])
    # In bitmask terms, row i's 2-step parity mask is XOR of mat[k] for all k with (mat[i] >> k) & 1.
    full_mask = (1 << n) - 1
    rev = [0] * n
    for i in range(n):
        ri = mat[i]
        while ri:
            lsb = ri & -ri
            j = lsb.bit_length() - 1
            rev[j] |= 1 << i
            ri ^= lsb

    new_rows = [0] * n
    outer_flips = 0
    inner_flips = 0

    for i in range(n):
        if variant == "freeze_inner" and i != 0:
            # Only column 0 updates
            ri = mat[i]
            p0 = 0
            tmp = ri
            while tmp:
                lsb = tmp & -tmp
                k = lsb.bit_length() - 1
                p0 ^= mat[k] & 1
                tmp ^= lsb
            new_bit0 = ((rev[i] & 1) ^ p0) & 1
            nr = (ri & ~1) | new_bit0
            new_rows[i] = nr
            if (nr ^ ri) & 1:
                outer_flips += 1
        else:
            ri = mat[i]
            two = 0
            tmp = ri
            while tmp:
                lsb = tmp & -tmp
                k = lsb.bit_length() - 1
                two ^= mat[k]
                tmp ^= lsb
            nr = (rev[i] ^ two) & full_mask & ~(1 << i)
            new_rows[i] = nr

    new_mat = tuple(new_rows)
    if variant == "flatten":
        new_mat = m1_flatten(new_mat)

    if variant != "freeze_inner":
        # Count outer and inner flips accurately between mat and new_mat
        diff0 = mat[0] ^ new_mat[0]
        outer_flips += popcount(diff0)
        for i in range(1, n):
            di = mat[i] ^ new_mat[i]
            outer_flips += di & 1
            inner_flips += popcount(di >> 1)

    changed = 1 if new_mat != mat else 0
    return new_mat, inner_flips, outer_flips, changed


def m1_reset_probe(mat: Tuple[int, ...], probe: int) -> Tuple[Tuple[int, ...], int]:
    n = len(mat)
    # Remove all incident edges of node 0
    removed = popcount(mat[0]) + sum(mat[i] & 1 for i in range(1, n))
    rows = [0] + [mat[i] & ~1 for i in range(1, n)]
    if probe == 0:
        rows[0] |= 1 << 1  # 0 -> 1
    else:
        rows[1] |= 1  # 1 -> 0
    return tuple(rows), removed


def m1_lesion_target(mat: Tuple[int, ...]) -> Optional[Tuple[int, int]]:
    n = len(mat)
    for i in range(1, n):
        r = mat[i] & ~1
        if r:
            j = (r & -r).bit_length() - 1
            return (i, j)
    return None


def m1_apply_lesion(mat: Tuple[int, ...], edge: Tuple[int, int]) -> Tuple[int, ...]:
    u, v = edge
    rows = list(mat)
    rows[u] &= ~(1 << v)
    return tuple(rows)


def m1_are_isomorphic(a: Tuple[int, ...], b: Tuple[int, ...]) -> bool:
    """Exact graph isomorphism check using degree-bucketed backtracking."""
    if a == b:
        return True
    n = len(a)
    out_a = [popcount(a[i]) for i in range(n)]
    out_b = [popcount(b[i]) for i in range(n)]
    if sorted(out_a) != sorted(out_b):
        return False
    in_a = [sum((a[r] >> i) & 1 for r in range(n)) for i in range(n)]
    in_b = [sum((b[r] >> i) & 1 for r in range(n)) for i in range(n)]
    if sorted(in_a) != sorted(in_b):
        return False
    # Color refinement (1-WL)
    def refine(mat, outd, ind):
        colors = [(outd[i], ind[i]) for i in range(n)]
        for _ in range(n):
            new_c = []
            for i in range(n):
                out_nb = tuple(sorted(colors[j] for j in range(n) if (mat[i] >> j) & 1))
                in_nb = tuple(sorted(colors[j] for j in range(n) if (mat[j] >> i) & 1))
                new_c.append((colors[i], out_nb, in_nb))
            uniq = {c: idx for idx, c in enumerate(sorted(set(new_c)))}
            mapped = [uniq[c] for c in new_c]
            if mapped == colors:
                break
            colors = mapped
        return colors

    ca = refine(a, out_a, in_a)
    cb = refine(b, out_b, in_b)
    if sorted(ca) != sorted(cb):
        return False

    # Backtracking on smallest color classes
    groups_a: Dict[int, List[int]] = {}
    groups_b: Dict[int, List[int]] = {}
    for i in range(n):
        groups_a.setdefault(ca[i], []).append(i)
        groups_b.setdefault(cb[i], []).append(i)
    order = []
    for col in sorted(groups_a, key=lambda c: len(groups_a[c])):
        order.extend(groups_a[col])

    p = [-1] * n
    used = [False] * n

    def bt(idx: int) -> bool:
        if idx == n:
            return True
        u = order[idx]
        for v in groups_b[ca[u]]:
            if used[v]:
                continue
            ok = True
            for k in range(idx):
                uk = order[k]
                vk = p[uk]
                if ((a[u] >> uk) & 1) != ((b[v] >> vk) & 1):
                    ok = False
                    break
                if ((a[uk] >> u) & 1) != ((b[vk] >> v) & 1):
                    ok = False
                    break
            if ok:
                p[u] = v
                used[v] = True
                if bt(idx + 1):
                    return True
                used[v] = False
                p[u] = -1
        return False

    return bt(0)


# ---------------------------------------------------------------------------
# M2: Ordered unlabeled full binary parenthesis trees
# ---------------------------------------------------------------------------

def parse_tree(s: str):
    """Parse '.' or '(AB)' into None (leaf) or (left, right) tuple."""
    idx = 0

    def parse():
        nonlocal idx
        ch = s[idx]
        if ch == ".":
            idx += 1
            return None
        if ch == "(":
            idx += 1
            left = parse()
            right = parse()
            if s[idx] != ")":
                raise ValueError(f"Expected ')' at {idx} in {s}")
            idx += 1
            return (left, right)
        raise ValueError(f"Unexpected char {ch!r} at {idx} in {s}")

    t = parse()
    if idx != len(s):
        raise ValueError(f"Trailing chars in {s}")
    return t


def tree_to_str(t) -> str:
    if t is None:
        return "."
    return f"({tree_to_str(t[0])}{tree_to_str(t[1])})"


def tree_stats(t) -> Tuple[int, int, int, int]:
    """Return (m_forks, nodes, edges, depth)."""
    if t is None:
        return 0, 1, 0, 0
    ml, nl, el, dl = tree_stats(t[0])
    mr, nr, er, dr = tree_stats(t[1])
    m = 1 + ml + mr
    return m, 2 * m + 1, 2 * m, 1 + max(dl, dr)


def catalan_log2(m: int) -> float:
    c = math.comb(2 * m, m) // (m + 1)
    return math.log2(c)


def m2_sig(t) -> str:
    if t is None:
        return "00"
    l = "1" if t[0] is not None else "0"
    r = "1" if t[1] is not None else "0"
    return l + r


def m2_rotate_once(t, path: str, side: int):
    """Rotate fork at path with pivot side (0=left, 1=right)."""
    if path == "":
        l, r = t
        if side == 0:
            # ((A, B), C) -> (A, (B, C))
            return (l[0], (l[1], r))
        # (A, (B, C)) -> ((A, B), C)
        return ((l, r[0]), r[1])
    if path[0] == "0":
        return (m2_rotate_once(t[0], path[1:], side), t[1])
    return (t[0], m2_rotate_once(t[1], path[1:], side))


def m2_step(t, variant: str) -> Tuple[object, int, int, int]:
    """Advance M2 one parallel synchronous step.

    Returns (new_tree, inner_rotations, outer_rotations, changed).
    """
    if variant == "flatten":
        nt = (None, None)
        return nt, 0, 0, (1 if nt != t else 0)

    # Pass 1: record pivot choice for every fork in old tree & mark suppressed children
    choices: Dict[str, Optional[str]] = {}
    suppressed: Set[str] = set()

    def mark(node, path: str) -> None:
        if node is None:
            return
        l, r = node
        l_is = l is not None
        r_is = r is not None
        if not l_is and not r_is:
            ch = None
        elif l_is and not r_is:
            ch = "L"
        elif r_is and not l_is:
            ch = "R"
        else:
            # Both children are forks: choose L iff l.right and r.left are both forks
            if l[1] is not None and r[0] is not None:
                ch = "L"
            else:
                ch = "R"
        choices[path] = ch
        if ch == "L":
            suppressed.add(path + "0")
        elif ch == "R":
            suppressed.add(path + "1")
        mark(l, path + "0")
        mark(r, path + "1")

    mark(t, "")

    outer = 0
    inner = 0

    # Pass 2: simultaneously rebuild tree applying all unsuppressed rotations
    def rebuild(node, path: str):
        nonlocal outer, inner
        if node is None:
            return None
        ch = choices[path]
        can_rot = (ch is not None) and (path not in suppressed)
        if variant == "freeze_inner" and path != "":
            can_rot = False
        if can_rot:
            if path == "":
                outer += 1
            else:
                inner += 1
            l, r = node
            if ch == "L":
                # ((A, B), C) -> (A, (B, C))
                A = rebuild(l[0], path + "00")
                B = rebuild(l[1], path + "01")
                C = rebuild(r, path + "1")
                return (A, (B, C))
            else:
                # (A, (B, C)) -> ((A, B), C)
                A = rebuild(l, path + "0")
                B = rebuild(r[0], path + "10")
                C = rebuild(r[1], path + "11")
                return ((A, B), C)
        return (rebuild(node[0], path + "0"), rebuild(node[1], path + "1"))

    nt = rebuild(t, "")
    changed = 1 if nt != t else 0
    return nt, inner, outer, changed


def m2_reset_probe(t, probe: int):
    if probe == 0:
        # ((.T).)
        return ((None, t), None)
    # (.(.T))
    return (None, (None, t))


def m2_lesion_target(t) -> Optional[Tuple[str, int]]:
    """Preorder first non-root rotatable (parent, pivot side), left before right."""
    res: List[Tuple[str, int]] = []

    def dfs(node, path: str) -> None:
        if node is None or res:
            return
        l, r = node
        if path != "":
            if l is not None:
                res.append((path, 0))
                return
            if r is not None:
                res.append((path, 1))
                return
        dfs(l, path + "0")
        dfs(r, path + "1")

    dfs(t, "")
    return res[0] if res else None


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def hamming(s1: str, s2: str) -> int:
    return sum(1 for a, b in zip(s1, s2) if a != b)


def interaction_c(a0: str, a1: str, b0: str, b1: str) -> int:
    return sum(
        (int(x0) ^ int(x1)) ^ (int(y0) ^ int(y1))
        for x0, x1, y0, y1 in zip(a0, a1, b0, b1)
    )


def step_rule(rule: str, state, variant: str):
    if rule == "M1":
        return m1_step(state, variant)
    return m2_step(state, variant)


def sig_rule(rule: str, state) -> str:
    if rule == "M1":
        return m1_sig(state)
    return m2_sig(state)


def check_input_edit(item: dict) -> bool:
    rule = item["rule"]
    if rule == "M1":
        n = item["n"]
        a = m1_from_edges(n, item["a"])
        b = m1_from_edges(n, item["b"])
        u, old_v, new_v = item["edit"]
        if u == old_v or u == new_v or old_v == new_v:
            return False
        if not ((a[u] >> old_v) & 1):
            return False
        if (a[u] >> new_v) & 1:
            return False
        rows = list(a)
        rows[u] = (rows[u] & ~(1 << old_v)) | (1 << new_v)
        return tuple(rows) == b
    else:
        ta = parse_tree(item["a"])
        tb = parse_tree(item["b"])
        path, side = item["edit"]
        return m2_rotate_once(ta, path, side) == tb


def run_probe_pair(
    rule: str,
    variant: str,
    sa,
    sb,
    duration: int,
    readout_variant: Optional[str] = None,
) -> dict:
    rv = variant if readout_variant is None else readout_variant
    if rule == "M1":
        ra0, rem_a = m1_reset_probe(sa, 0)
        ra1, _ = m1_reset_probe(sa, 1)
        rb0, rem_b = m1_reset_probe(sb, 0)
        rb1, _ = m1_reset_probe(sb, 1)
        added_edges, added_nodes = 1, 0
    else:
        ra0 = m2_reset_probe(sa, 0)
        ra1 = m2_reset_probe(sa, 1)
        rb0 = m2_reset_probe(sb, 0)
        rb1 = m2_reset_probe(sb, 1)
        rem_a, rem_b = 0, 0
        added_edges, added_nodes = 4, 4

    assert sig_rule(rule, ra0) == sig_rule(rule, rb0)
    assert sig_rule(rule, ra1) == sig_rule(rule, rb1)

    seqs = {}
    for label, init_s in (("a0", ra0), ("a1", ra1), ("b0", rb0), ("b1", rb1)):
        cur = init_s
        frames = []
        for _ in range(duration):
            cur, _, _, _ = step_rule(rule, cur, rv)
            frames.append(sig_rule(rule, cur))
        seqs[label] = "".join(frames)

    d0 = hamming(seqs["a0"], seqs["b0"])
    d1 = hamming(seqs["a1"], seqs["b1"])
    c = interaction_c(seqs["a0"], seqs["a1"], seqs["b0"], seqs["b1"])
    return {
        "a0": seqs["a0"], "a1": seqs["a1"], "b0": seqs["b0"], "b1": seqs["b1"],
        "D0": d0, "D1": d1, "C": c,
        "removed_a": rem_a, "removed_b": rem_b,
        "added_edges": added_edges, "added_nodes": added_nodes,
    }


def classify_trajectory(
    rule: str,
    variant: str,
    states: list,
    sigs: List[str],
    inners: List[int],
    changes: List[int],
    repeat: Optional[List[int]],
) -> dict:
    # Late segment: transitions t=384->385 .. 511->512 (indices 385..512 inclusive)
    late_changed_steps = sum(changes[385:513])
    half1_inner_steps = sum(1 for x in inners[385:449] if x > 0)
    half2_inner_steps = sum(1 for x in inners[449:513] if x > 0)
    half1_sig_changes = sum(1 for t in range(385, 449) if sigs[t] != sigs[t - 1])
    half2_sig_changes = sum(1 for t in range(449, 513) if sigs[t] != sigs[t - 1])

    witnesses: List[Optional[List[int]]] = [None, None]
    if late_changed_steps == 0:
        cls = "frozen"
    elif repeat is not None and 2 <= repeat[2] <= 16:
        cls = "short_cycle"
    else:
        ok_counts = (
            variant == "main"
            and half1_inner_steps >= 8
            and half2_inner_steps >= 8
            and half1_sig_changes >= 1
            and half2_sig_changes >= 1
        )
        if ok_counts:
            for hi, (lo, hi_end) in enumerate(((384, 444), (448, 508))):
                for t0 in range(lo, hi_end + 1):
                    # Skip inner rewrites on t0 -> t0+1 only (freeze_inner), then restore main
                    cur, _, _, _ = step_rule(rule, states[t0], "freeze_inner")
                    first_div = None
                    for k in range(1, 5):
                        if sig_rule(rule, cur) != sigs[t0 + k]:
                            first_div = t0 + k
                            break
                        if k < 4:
                            cur, _, _, _ = step_rule(rule, cur, "main")
                    if first_div is not None:
                        witnesses[hi] = [t0, first_div]
                        break
            if witnesses[0] is not None and witnesses[1] is not None:
                cls = "living_folded"
            else:
                cls = "unresolved"
        else:
            cls = "unresolved"

    return {
        "classification": cls,
        "witnesses": witnesses,
        "late_changed_steps": late_changed_steps,
        "half1_inner_steps": half1_inner_steps,
        "half2_inner_steps": half2_inner_steps,
        "half1_sig_changes": half1_sig_changes,
        "half2_sig_changes": half2_sig_changes,
    }


def main() -> None:
    inputs = json.loads((HERE / "inputs.json").read_text(encoding="utf-8"))
    inputs_by_id = {it["id"]: it for it in inputs}
    with (HERE / "cases.csv").open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    # 1. Verify all 66 input edits
    edit_failures = [it["id"] for it in inputs if not check_input_edit(it)]
    print(f"Inputs checked: {len(inputs)}, edit failures: {len(edit_failures)}")

    rv_keys: List[Tuple[str, str, str]] = []
    seen_rv: Set[Tuple[str, str, str]] = set()
    for c in cases:
        k = (c["input_id"], c["rule"], c["variant"])
        if k not in seen_rv:
            seen_rv.add(k)
            rv_keys.append(k)

    delay_states: Dict[Tuple[str, str, str, str, int], object] = {}
    traj_f = (HERE / "blind_trajectory.csv").open("w", encoding="utf-8", newline="")
    traj_w = csv.writer(traj_f)
    traj_w.writerow([
        "input_id", "rule", "variant", "branch", "t",
        "nodes", "edges", "depth", "encoding_bits", "tree_log2",
        "inner", "outer", "changed", "signature", "snapshot",
    ])

    growth_failures = 0
    summary_runs: List[dict] = []
    living_states: Dict[Tuple[str, str, str, str], Tuple[list, List[str], List[int], List[int]]] = {}
    m1_iso_records: List[dict] = []

    for iid, rule, variant in rv_keys:
        item = inputs_by_id[iid]
        for branch in ("a", "b"):
            if rule == "M1":
                n = item["n"]
                raw = m1_from_edges(n, item[branch])
                raw_edges = m1_edge_count(raw)
                cur = m1_flatten(raw) if variant == "flatten" else raw
                init_edges = m1_edge_count(cur)
                init_nodes = n
                proj_loss_edges = raw_edges - init_edges
            else:
                raw = parse_tree(item[branch])
                _, raw_nodes, raw_edges, _ = tree_stats(raw)
                cur = (None, None) if variant == "flatten" else raw
                _, init_nodes, init_edges, _ = tree_stats(cur)
                proj_loss_edges = raw_edges - init_edges

            states = [cur]
            sigs = [sig_rule(rule, cur)]
            inners = [0]
            outers = [0]
            changes = [0]
            seen = {cur: 0}
            repeat: Optional[List[int]] = None

            def emit_row(t: int, st, inn: int, out: int, chg: int, sg: str) -> None:
                nonlocal growth_failures
                snap = ""
                if rule == "M1":
                    nn = len(st)
                    ne = m1_edge_count(st)
                    if nn != init_nodes:
                        growth_failures += 1
                    depth_s = ""
                    enc = nn * (nn - 1)
                    tlog = ""
                    if t in SNAPSHOT_STEPS:
                        snap = m1_snapshot(st)
                else:
                    mm, nn, ne, dep = tree_stats(st)
                    if nn != init_nodes:
                        growth_failures += 1
                    depth_s = str(dep)
                    enc = 2 * mm + 1
                    tlog = f"{catalan_log2(mm):.6f}"
                    if t in SNAPSHOT_STEPS:
                        snap = tree_to_str(st)
                traj_w.writerow([
                    iid, rule, variant, branch, t,
                    nn, ne, depth_s, enc, tlog,
                    inn, out, chg, sg, snap,
                ])

            emit_row(0, cur, 0, 0, 0, sigs[0])
            for t in range(T_MAX):
                cur, inn, out, chg = step_rule(rule, cur, variant)
                t_next = t + 1
                sg = sig_rule(rule, cur)
                states.append(cur)
                sigs.append(sg)
                inners.append(inn)
                outers.append(out)
                changes.append(chg)
                if repeat is None and cur in seen:
                    repeat = [seen[cur], t_next, t_next - seen[cur]]
                elif cur not in seen:
                    seen[cur] = t_next
                if t_next in DELAYS:
                    delay_states[(iid, rule, variant, branch, t_next)] = cur
                emit_row(t_next, cur, inn, out, chg, sg)

            cls_info = classify_trajectory(rule, variant, states, sigs, inners, changes, repeat)
            run_rec = {
                "input_id": iid,
                "rule": rule,
                "variant": variant,
                "branch": branch,
                "seed": item["seed"],
                "size": item["n"] if rule == "M1" else item["m"],
                "proj_loss_edges": proj_loss_edges,
                "init_nodes": init_nodes,
                "growth_zero": True,
                "cum_inner": sum(inners),
                "cum_outer": sum(outers),
                "cum_changes": sum(changes),
                "repeat": repeat,
            }
            run_rec.update(cls_info)
            summary_runs.append(run_rec)

            if cls_info["classification"] == "living_folded":
                living_states[(iid, rule, variant, branch)] = (states, sigs, inners, changes)

            # Check M1 isomorphism pairs across frames (only for non-frozen / fast check on unique states)
            if rule == "M1" and variant == "main":
                uniq_states = list(dict.fromkeys(states))
                found_iso = None
                # Only do full pairwise if <= 200 unique states to avoid blowing runtime; else bucket by sorted degree signature
                if len(uniq_states) <= 200:
                    by_deg: Dict[tuple, List[int]] = {}
                    for idx_s, st in enumerate(uniq_states):
                        n = len(st)
                        key_d = (
                            tuple(sorted(popcount(st[r]) for r in range(n))),
                            tuple(sorted(sum((st[r] >> c) & 1 for r in range(n)) for c in range(n))),
                        )
                        if key_d in by_deg:
                            for prev_idx in by_deg[key_d]:
                                if m1_are_isomorphic(uniq_states[prev_idx], st):
                                    found_iso = [states.index(uniq_states[prev_idx]), states.index(st)]
                                    break
                        if found_iso is not None:
                            break
                        by_deg.setdefault(key_d, []).append(idx_s)
                else:
                    by_deg = {}
                    for idx_s, st in enumerate(uniq_states):
                        n = len(st)
                        key_d = (
                            tuple(sorted(popcount(st[r]) for r in range(n))),
                            tuple(sorted(sum((st[r] >> c) & 1 for r in range(n)) for c in range(n))),
                        )
                        if key_d in by_deg:
                            for prev_idx in by_deg[key_d]:
                                if m1_are_isomorphic(uniq_states[prev_idx], st):
                                    found_iso = [states.index(uniq_states[prev_idx]), states.index(st)]
                                    break
                        if found_iso is not None:
                            break
                        by_deg.setdefault(key_d, []).append(idx_s)
                m1_iso_records.append({
                    "input_id": iid,
                    "branch": branch,
                    "n": item["n"],
                    "unique_states": len(uniq_states),
                    "has_iso_pair": found_iso is not None,
                    "first_iso_pair": found_iso,
                })

    traj_f.close()
    print(f"Runs completed: {len(summary_runs)}, growth failures: {growth_failures}")

    # 2. Evaluate all 594 cases + sham controls + diagnostics
    readings_cols = [
        "case_id", "input_id", "rule", "variant", "delay", "duration",
        "a0", "a1", "b0", "b1", "D0", "D1", "C",
        "sham_D0", "sham_D1", "sham_C",
        "removed_a", "removed_b", "added_edges", "added_nodes",
    ]
    readings_rows: List[dict] = []
    sham_failures = 0
    diag_four_way: List[dict] = []
    diag_lesions: List[dict] = []

    for c in cases:
        iid = c["input_id"]
        rule = c["rule"]
        variant = c["variant"]
        delay = int(c["delay"])
        dur = int(c["duration"])

        sa = delay_states[(iid, rule, variant, "a", delay)]
        sb = delay_states[(iid, rule, variant, "b", delay)]
        res = run_probe_pair(rule, variant, sa, sb, dur)

        # Independent sham evolution of a
        if rule == "M1":
            raw_a = m1_from_edges(inputs_by_id[iid]["n"], inputs_by_id[iid]["a"])
            sh = m1_flatten(raw_a) if variant == "flatten" else raw_a
        else:
            raw_a = parse_tree(inputs_by_id[iid]["a"])
            sh = (None, None) if variant == "flatten" else raw_a
        for _ in range(delay):
            sh, _, _, _ = step_rule(rule, sh, variant)
        sham = run_probe_pair(rule, variant, sa, sh, dur)
        if sham["D0"] != 0 or sham["D1"] != 0 or sham["C"] != 0:
            sham_failures += 1

        row = dict(c)
        row.update({
            "a0": res["a0"], "a1": res["a1"], "b0": res["b0"], "b1": res["b1"],
            "D0": res["D0"], "D1": res["D1"], "C": res["C"],
            "sham_D0": sham["D0"], "sham_D1": sham["D1"], "sham_C": sham["C"],
            "removed_a": res["removed_a"], "removed_b": res["removed_b"],
            "added_edges": res["added_edges"], "added_nodes": res["added_nodes"],
        })
        readings_rows.append(row)

        # Diagnostic 1: main/freeze_inner readout swap
        if variant in ("main", "freeze_inner"):
            alt_rv = "freeze_inner" if variant == "main" else "main"
            alt_res = run_probe_pair(rule, variant, sa, sb, dur, readout_variant=alt_rv)
            diag_four_way.append({
                "case_id": c["case_id"],
                "input_id": iid,
                "rule": rule,
                "evolve_variant": variant,
                "delay": delay,
                "same_readout": {"D0": res["D0"], "D1": res["D1"], "C": res["C"]},
                "alt_readout": {"variant": alt_rv, "D0": alt_res["D0"], "D1": alt_res["D1"], "C": alt_res["C"]},
            })

        # Diagnostic 2: for C > 0 cases, lesion a and b separately and pair with intact other
        if res["C"] > 0:
            les_info = {}
            for br, target_s, other_s in (("a", sa, sb), ("b", sb, sa)):
                if rule == "M1":
                    tgt = m1_lesion_target(target_s)
                    if tgt is None:
                        les_info[br] = {"target": None}
                    else:
                        ls = m1_apply_lesion(target_s, tgt)
                        if br == "a":
                            lr = run_probe_pair(rule, variant, ls, other_s, dur)
                        else:
                            lr = run_probe_pair(rule, variant, other_s, ls, dur)
                        les_info[br] = {"target": list(tgt), "D0": lr["D0"], "D1": lr["D1"], "C": lr["C"]}
                else:
                    tgt = m2_lesion_target(target_s)
                    if tgt is None:
                        les_info[br] = {"target": None}
                    else:
                        ls = m2_rotate_once(target_s, tgt[0], tgt[1])
                        if br == "a":
                            lr = run_probe_pair(rule, variant, ls, other_s, dur)
                        else:
                            lr = run_probe_pair(rule, variant, other_s, ls, dur)
                        les_info[br] = {"target": [tgt[0], tgt[1]], "D0": lr["D0"], "D1": lr["D1"], "C": lr["C"]}
            diag_lesions.append({
                "case_id": c["case_id"],
                "input_id": iid,
                "rule": rule,
                "variant": variant,
                "delay": delay,
                "base_C": res["C"],
                "lesions": les_info,
            })

    print(f"Cases evaluated: {len(readings_rows)}, sham failures: {sham_failures}")

    with (HERE / "blind_readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=readings_cols)
        w.writeheader()
        w.writerows(readings_rows)

    # Diagnostic 3: living_folded copies from t=384
    diag_living: List[dict] = []
    for (iid, rule, variant, branch), (states, sigs, _, _) in sorted(living_states.items()):
        s384 = states[384]
        # Frozen inner copy from 384->512
        fc = s384
        f_first_div = None
        for k in range(1, 129):
            fc, _, _, _ = step_rule(rule, fc, "freeze_inner")
            if f_first_div is None and sig_rule(rule, fc) != sigs[384 + k]:
                f_first_div = 384 + k
            if k == 16:
                f_eq_16 = (fc == states[400])
        f_eq_128 = (fc == states[512])

        # Lesioned copy from 384->512
        if rule == "M1":
            tgt = m1_lesion_target(s384)
            ls = m1_apply_lesion(s384, tgt) if tgt is not None else None
            tgt_out = list(tgt) if tgt is not None else None
        else:
            tgt = m2_lesion_target(s384)
            ls = m2_rotate_once(s384, tgt[0], tgt[1]) if tgt is not None else None
            tgt_out = [tgt[0], tgt[1]] if tgt is not None else None

        if ls is not None:
            l_cur = ls
            l_first_div = None
            l_eq_16 = False
            for k in range(1, 129):
                l_cur, _, _, _ = step_rule(rule, l_cur, variant)
                if l_first_div is None and sig_rule(rule, l_cur) != sigs[384 + k]:
                    l_first_div = 384 + k
                if k == 16:
                    l_eq_16 = (l_cur == states[400])
            l_eq_128 = (l_cur == states[512])
            les_res = {
                "target": tgt_out,
                "first_sig_div": l_first_div,
                "eq_16": l_eq_16,
                "eq_128": l_eq_128,
            }
        else:
            les_res = {"target": None}

        diag_living.append({
            "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
            "freeze_inner": {"first_sig_div": f_first_div, "eq_16": f_eq_16, "eq_128": f_eq_128},
            "lesion": les_res,
        })

    # Aggregate stats
    stats_by_rvd: Dict[str, dict] = {}
    hit_map: Dict[Tuple[str, str, int, str], bool] = {}
    for r in readings_rows:
        rvd = f"{r['rule']}/{r['variant']}/{r['delay']}"
        s = stats_by_rvd.setdefault(rvd, {
            "total": 0, "D0_hits": 0, "D1_hits": 0, "C_hits": 0, "C_sum": 0,
        })
        s["total"] += 1
        if r["D0"] > 0: s["D0_hits"] += 1
        if r["D1"] > 0: s["D1_hits"] += 1
        if r["C"] > 0: s["C_hits"] += 1
        s["C_sum"] += r["C"]
        hit_map[(r["rule"], r["variant"], int(r["delay"]), r["input_id"])] = (r["C"] > 0)

    summary = {
        "inputs_count": len(inputs),
        "edit_failures": edit_failures,
        "growth_failures": growth_failures,
        "sham_failures": sham_failures,
        "runs_count": len(summary_runs),
        "cases_count": len(readings_rows),
        "stats_by_rule_variant_delay": stats_by_rvd,
        "runs": summary_runs,
    }
    (HERE / "blind_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    diagnostics = {
        "four_way_readout": diag_four_way,
        "C_positive_lesions": diag_lesions,
        "living_folded_copies": diag_living,
        "M1_isomorphism_pairs": m1_iso_records,
    }
    (HERE / "blind_diagnostics.json").write_text(
        json.dumps(diagnostics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print("\nSummary by rule/variant/delay (D0, D1, C hits / 33, C sum):")
    for k in sorted(stats_by_rvd):
        s = stats_by_rvd[k]
        print(f"  {k}: D0={s['D0_hits']}/33, D1={s['D1_hits']}/33, C={s['C_hits']}/33 (sum={s['C_sum']})")

    print("\nClassifications (branch=a, /33):")
    cls_cnt: Dict[Tuple[str, str], Counter] = {}
    for r in summary_runs:
        if r["branch"] == "a":
            cls_cnt.setdefault((r["rule"], r["variant"]), Counter())[r["classification"]] += 1
    for (rule, var), cnt in sorted(cls_cnt.items()):
        print(f"  {rule}/{var}: {dict(cnt)}")

    print("\nDone.")


if __name__ == "__main__":
    main()
