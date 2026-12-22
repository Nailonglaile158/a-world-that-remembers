#!/usr/bin/env python3
"""Independent blind-review simulator for atom/round4.

Implemented solely from DESIGN.md, REVIEW.md, inputs.json, and cases.csv
using only the Python standard library.
"""

from __future__ import annotations

import csv
import json
import math
from collections import Counter, deque
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

HERE = Path(__file__).resolve().parent
T_MAX = 512
LATE_START = 384
SNAPSHOT_STEPS = {0, 16, 32, 64, 128, 256, 384, 400, 448, 512}
DELAYS = (32, 128, 256)

# ---------------------------------------------------------------------------
# L1: 3-port undirected relation network
# ---------------------------------------------------------------------------

def l1_validate(peer: Sequence[int]) -> bool:
    n3 = len(peer)
    if n3 % 3 != 0:
        return False
    for s, t in enumerate(peer):
        if t == -1:
            continue
        if not (0 <= t < n3):
            return False
        if peer[t] != s:
            return False
        if s // 3 == t // 3:  # no self-loop
            return False
    return True


def l1_edges_count(peer: Sequence[int]) -> int:
    return sum(1 for t in peer if t != -1) // 2


def l1_max_degree(peer: Sequence[int]) -> int:
    n = len(peer) // 3
    if n == 0:
        return 0
    return max(
        (peer[3 * i] != -1) + (peer[3 * i + 1] != -1) + (peer[3 * i + 2] != -1)
        for i in range(n)
    )


def l1_sig(peer: Sequence[int], root: int = 0) -> str:
    codes = []
    for p in range(3):
        t = peer[3 * root + p]
        if t == -1:
            codes.append("00")
        else:
            slot = t % 3
            codes.append(("01", "10", "11")[slot])
    return "".join(codes)


def l1_flatten(peer: Sequence[int], root: int = 0) -> Tuple[int, ...]:
    res = [-1] * len(peer)
    for p in range(3):
        s = 3 * root + p
        t = peer[s]
        if t != -1:
            res[s] = t
            res[t] = s
    return tuple(res)


def l1_step(
    peer: Tuple[int, ...],
    variant: str,
    root: int = 0,
) -> Tuple[Tuple[int, ...], int, int, int, int]:
    """Advance L1 one synchronous step.

    Returns (new_peer, inner, outer, deep, changed).
    """
    n = len(peer) // 3
    mid = list(peer)
    swaps = 0
    deep = 0

    # Part 1: slot-0 pair rewiring (only when variant != 'freeze_inner')
    if variant != "freeze_inner":
        for u in range(n):
            t0 = peer[3 * u]
            if t0 == -1:
                continue
            if t0 % 3 != 0:
                continue
            v = t0 // 3
            if u >= v:
                continue
            su1 = 3 * u + 1
            sv1 = 3 * v + 1
            px = peer[su1]
            py = peer[sv1]
            if px == -1 or py == -1:
                continue
            x = px // 3
            y = py // 3
            if x == u or x == v or y == u or y == v or x == y:
                continue
            if (px % 3) == 1 or (py % 3) == 1:
                continue
            # Swap attachments
            mid[su1] = py
            mid[py] = su1
            mid[sv1] = px
            mid[px] = sv1
            swaps += 1
            if u != root and v != root and x != root and y != root:
                deep += 1

    # Part 2: synchronous local slot permutation decided strictly from old `peer`
    slot_map = [0] * (3 * n)
    outer = 0
    inner_perm = 0
    for i in range(n):
        base = 3 * i
        if variant == "freeze_inner" and i != root:
            q = 2
        else:
            t1 = peer[base]
            if t1 == -1:
                q = 2
            else:
                v = t1 // 3
                p = t1 % 3
                t2 = peer[3 * v + (p + 1) % 3]
                if t2 == -1:
                    q = p
                else:
                    q = t2 % 3
        if q == 0:
            # [A,B,C] -> [B,C,A]  => old 0->2, 1->0, 2->1
            slot_map[base] = base + 2
            slot_map[base + 1] = base
            slot_map[base + 2] = base + 1
            if i == root:
                outer += 1
            else:
                inner_perm += 1
        elif q == 1:
            # [A,B,C] -> [B,A,C]  => old 0->1, 1->0, 2->2
            slot_map[base] = base + 1
            slot_map[base + 1] = base
            slot_map[base + 2] = base + 2
            if i == root:
                outer += 1
            else:
                inner_perm += 1
        else:
            slot_map[base] = base
            slot_map[base + 1] = base + 1
            slot_map[base + 2] = base + 2

    new_peer = [-1] * (3 * n)
    for s, t in enumerate(mid):
        if t != -1:
            new_peer[slot_map[s]] = slot_map[t]

    res = tuple(new_peer)
    if variant == "flatten":
        res = l1_flatten(res, root=root)

    changed = 1 if res != peer else 0
    return res, swaps + inner_perm, outer, deep, changed


def l1_reset_probe(peer: Tuple[int, ...], probe: int) -> Tuple[Tuple[int, ...], int, int]:
    """Attach 3 probe nodes n (new root), n+1, n+2.

    Returns (new_peer, removed_edges, new_root).
    """
    n = len(peer) // 3
    arr = list(peer)
    removed = 0
    t0 = arr[0]
    if t0 != -1:
        arr[0] = -1
        arr[t0] = -1
        removed = 1
    # Add 9 new slots for nodes n, n+1, n+2
    arr.extend([-1] * 9)
    nr = 3 * n
    l1 = 3 * (n + 1)
    l2 = 3 * (n + 2)
    # new root slot 0 <-> old root slot 0
    arr[nr] = 0
    arr[0] = nr
    if probe == 0:
        # leaves use slots 1 and 2
        arr[nr + 1] = l1 + 1
        arr[l1 + 1] = nr + 1
        arr[nr + 2] = l2 + 2
        arr[l2 + 2] = nr + 2
    else:
        # leaves use slots 2 and 1
        arr[nr + 1] = l1 + 2
        arr[l1 + 2] = nr + 1
        arr[nr + 2] = l2 + 1
        arr[l2 + 1] = nr + 2
    return tuple(arr), removed, n


def l1_damage_target(peer: Tuple[int, ...], root: int = 0) -> Optional[Tuple[int, int, int]]:
    """Return (s_min, s_max, near_dist) or None."""
    n = len(peer) // 3
    adj: List[List[int]] = [[] for _ in range(n)]
    edges = []
    for s, t in enumerate(peer):
        if t != -1 and s < t:
            u, v = s // 3, t // 3
            adj[u].append(v)
            adj[v].append(u)
            edges.append((s, t))
    dist = [-1] * n
    dist[root] = 0
    dq = deque([root])
    while dq:
        u = dq.popleft()
        for v in adj[u]:
            if dist[v] == -1:
                dist[v] = dist[u] + 1
                dq.append(v)
    best = None  # (-near_dist, s1, s2)
    for s1, s2 in edges:
        u, v = s1 // 3, s2 // 3
        du, dv = dist[u], dist[v]
        if du >= 3 and dv >= 3:
            nd = min(du, dv)
            cand = (-nd, s1, s2)
            if best is None or cand < best:
                best = cand
    if best is None:
        return None
    return (best[1], best[2], -best[0])


def l1_diff_counts(orig: Sequence[int], dmg: Sequence[int], cut_nodes: Tuple[int, int]) -> Tuple[int, int, int]:
    """Return (tuple_diff_nodes, multiset_diff_nodes, excl_cut_tuple_diff_nodes)."""
    n = len(orig) // 3
    td = 0
    md = 0
    excl = 0
    for i in range(n):
        b = 3 * i
        to = (orig[b], orig[b + 1], orig[b + 2])
        tm = (dmg[b], dmg[b + 1], dmg[b + 2])
        if to != tm:
            td += 1
            if i not in cut_nodes:
                excl += 1
        mo = sorted(x // 3 for x in to if x != -1)
        mm = sorted(x // 3 for x in tm if x != -1)
        if mo != mm:
            md += 1
    return td, md, excl


# ---------------------------------------------------------------------------
# L2: Asymmetric local re-bracketing
# ---------------------------------------------------------------------------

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
        raise ValueError(f"Bad char {ch!r} at {idx}")

    t = parse()
    assert idx == len(s)
    return t


def tree_to_str(t) -> str:
    if t is None:
        return "."
    return f"({tree_to_str(t[0])}{tree_to_str(t[1])})"


def tree_stats(t) -> Tuple[int, int, int, int, int]:
    """Return (m_forks, nodes, edges, max_degree, max_depth)."""
    if t is None:
        return 0, 1, 0, 0, 0
    max_deg = 0

    def dfs(node, depth: int, is_root: bool) -> Tuple[int, int]:
        nonlocal max_deg
        if node is None:
            deg = 0 if is_root else 1
            if deg > max_deg:
                max_deg = deg
            return 0, depth
        deg = 2 if is_root else 3
        if deg > max_deg:
            max_deg = deg
        ml, dl = dfs(node[0], depth + 1, False)
        mr, dr = dfs(node[1], depth + 1, False)
        return 1 + ml + mr, max(dl, dr)

    m, max_d = dfs(t, 0, True)
    return m, 2 * m + 1, 2 * m, max_deg, max_d


def l2_sig(t) -> str:
    if t is None:
        return "00"
    return ("1" if t[0] is not None else "0") + ("1" if t[1] is not None else "0")


def l2_step(t, variant: str) -> Tuple[object, int, int, int]:
    if variant == "flatten":
        nt = (None, None)
        return nt, 0, 0, (1 if nt != t else 0)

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
    inner = 0
    outer = 0

    def rebuild(node, path: str):
        nonlocal inner, outer
        if node is None:
            return None
        ch = choices[path]
        can = (ch is not None) and (path not in suppressed)
        if variant == "freeze_inner" and path != "":
            can = False
        if can:
            if path == "":
                outer += 1
            else:
                inner += 1
            l, r = node
            if ch == "R":
                # (A (B C)) -> ((A C) B)
                A = rebuild(l, path + "0")
                B = rebuild(r[0], path + "10")
                C = rebuild(r[1], path + "11")
                return ((A, C), B)
            else:
                # ((A B) .) -> (B (A .))
                A = rebuild(l[0], path + "00")
                B = rebuild(l[1], path + "01")
                return (B, (A, None))
        return (rebuild(node[0], path + "0"), rebuild(node[1], path + "1"))

    nt = rebuild(t, "")
    return nt, inner, outer, (1 if nt != t else 0)


def l2_normal_rotate(t, path: str, side: int):
    if path == "":
        l, r = t
        if side == 0:
            return (l[0], (l[1], r))
        return ((l, r[0]), r[1])
    if path[0] == "0":
        return (l2_normal_rotate(t[0], path[1:], side), t[1])
    return (t[0], l2_normal_rotate(t[1], path[1:], side))


def l2_reset_probe(t, probe: int):
    if probe == 0:
        return ((None, t), None)
    return (None, (None, t))


def l2_damage_target(t) -> Optional[Tuple[str, int, int]]:
    """Deepest parent with depth >= 3 having a fork child; ties preorder, left child first."""
    best = None  # (-depth, path, side)

    def dfs(node, path: str, depth: int) -> None:
        nonlocal best
        if node is None:
            return
        l, r = node
        if depth >= 3 and (l is not None or r is not None):
            side = 0 if l is not None else 1
            if best is None or depth > -best[0]:
                best = (-depth, path, side)
        dfs(l, path + "0", depth + 1)
        dfs(r, path + "1", depth + 1)

    dfs(t, "", 0)
    if best is None:
        return None
    return (best[1], best[2], -best[0])


def l2_gap_intervals(t) -> Dict[int, Tuple[int, int]]:
    """Map leaf-gap index (1..m) to (leftmost_leaf, rightmost_leaf) covered by its fork."""
    leaf_idx = 0
    mapping: Dict[int, Tuple[int, int]] = {}

    def dfs(node) -> Tuple[int, int]:
        nonlocal leaf_idx
        if node is None:
            idx = leaf_idx
            leaf_idx += 1
            return (idx, idx)
        ll, lr = dfs(node[0])
        rl, rr = dfs(node[1])
        gap = lr + 1  # unique gap between lr and rl=lr+1
        mapping[gap] = (ll, rr)
        return (ll, rr)

    dfs(t)
    return mapping


def l2_gap_diff(orig_t, dmg_t) -> Tuple[int, int]:
    mo = l2_gap_intervals(orig_t)
    md = l2_gap_intervals(dmg_t)
    denom = len(mo)
    diff = sum(1 for g, rng in mo.items() if md.get(g) != rng)
    return diff, denom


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


def xor_mask_str(a0: str, a1: str, b0: str, b1: str) -> str:
    return "".join(
        "1" if ((int(x0) ^ int(x1)) ^ (int(y0) ^ int(y1))) else "0"
        for x0, x1, y0, y1 in zip(a0, a1, b0, b1)
    )


def step_rule(rule: str, state, variant: str, root: int = 0):
    if rule == "L1":
        return l1_step(state, variant, root=root)
    nt, inn, out, chg = l2_step(state, variant)
    return nt, inn, out, None, chg


def sig_rule(rule: str, state, root: int = 0) -> str:
    if rule == "L1":
        return l1_sig(state, root=root)
    return l2_sig(state)


def check_input_edit(item: dict) -> bool:
    rule = item["rule"]
    if rule == "L1":
        a = item["a"]
        b = item["b"]
        if not l1_validate(a) or not l1_validate(b):
            return False
        u = item["edit"]
        exp = list(a)
        b0, b1 = 3 * u, 3 * u + 1
        # swap attachments of slots 0 and 1 of node u
        t0, t1 = a[b0], a[b1]
        exp[b0] = t1
        exp[b1] = t0
        if t0 != -1:
            exp[t0] = b1
        if t1 != -1:
            exp[t1] = b0
        return exp == b
    else:
        ta = parse_tree(item["a"])
        tb = parse_tree(item["b"])
        path, side = item["edit"]
        return l2_normal_rotate(ta, path, side) == tb


def run_probe_pair(
    rule: str,
    variant: str,
    sa,
    sb,
    duration: int,
    readout_variant: Optional[str] = None,
) -> dict:
    rv = variant if readout_variant is None else readout_variant
    if rule == "L1":
        ra0, rem_a, root_a = l1_reset_probe(sa, 0)
        ra1, _, _ = l1_reset_probe(sa, 1)
        rb0, rem_b, root_b = l1_reset_probe(sb, 0)
        rb1, _, _ = l1_reset_probe(sb, 1)
        added_edges, added_nodes = 3, 3
        root = root_a
        assert root_a == root_b
    else:
        ra0 = l2_reset_probe(sa, 0)
        ra1 = l2_reset_probe(sa, 1)
        rb0 = l2_reset_probe(sb, 0)
        rb1 = l2_reset_probe(sb, 1)
        rem_a, rem_b = 0, 0
        added_edges, added_nodes = 4, 4
        root = 0

    assert sig_rule(rule, ra0, root) == sig_rule(rule, rb0, root)
    assert sig_rule(rule, ra1, root) == sig_rule(rule, rb1, root)

    seqs = {}
    for label, init_s in (("a0", ra0), ("a1", ra1), ("b0", rb0), ("b1", rb1)):
        cur = init_s
        frames = []
        for _ in range(duration):
            cur, _, _, _, _ = step_rule(rule, cur, rv, root=root)
            frames.append(sig_rule(rule, cur, root=root))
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
    deeps: List[Optional[int]],
    changes: List[int],
    repeat: Optional[List[int]],
) -> dict:
    late_changed = sum(changes[385:513])
    h1_inner = sum(1 for x in inners[385:449] if x > 0)
    h2_inner = sum(1 for x in inners[449:513] if x > 0)
    h1_sig = sum(1 for t in range(385, 449) if sigs[t] != sigs[t - 1])
    h2_sig = sum(1 for t in range(449, 513) if sigs[t] != sigs[t - 1])
    h1_deep = sum(deeps[385:449]) if rule == "L1" else 0
    h2_deep = sum(deeps[449:513]) if rule == "L1" else 0

    witnesses: List[Optional[List[int]]] = [None, None]
    if late_changed == 0 or (repeat is not None and repeat[2] == 1):
        cls = "frozen"
    elif repeat is not None and 2 <= repeat[2] <= 16:
        cls = "short_cycle"
    else:
        ok = (
            variant == "main"
            and h1_inner >= 8 and h2_inner >= 8
            and h1_sig >= 1 and h2_sig >= 1
            and (rule != "L1" or (h1_deep >= 1 and h2_deep >= 1))
        )
        if ok:
            for hi, (lo, hi_end) in enumerate(((384, 444), (448, 508))):
                for t0 in range(lo, hi_end + 1):
                    cur, _, _, _, _ = step_rule(rule, states[t0], "freeze_inner", root=0)
                    fdiv = None
                    for k in range(1, 5):
                        if sig_rule(rule, cur, root=0) != sigs[t0 + k]:
                            fdiv = t0 + k
                            break
                        if k < 4:
                            cur, _, _, _, _ = step_rule(rule, cur, "main", root=0)
                    if fdiv is not None:
                        witnesses[hi] = [t0, fdiv]
                        break
            cls = "living_folded" if (witnesses[0] is not None and witnesses[1] is not None) else "unresolved"
        else:
            cls = "unresolved"

    return {
        "classification": cls,
        "witnesses": witnesses,
        "late_changes": late_changed,
        "half1": [h1_inner, h1_sig, h1_deep],
        "half2": [h2_inner, h2_sig, h2_deep],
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
    living_states: Dict[Tuple[str, str, str, str], Tuple[list, List[str]]] = {}
    summary_runs: List[dict] = []
    assert_failures = 0

    traj_f = (HERE / "blind_trajectory.csv").open("w", encoding="utf-8", newline="")
    traj_w = csv.writer(traj_f)
    traj_w.writerow([
        "input_id", "rule", "variant", "branch", "t",
        "nodes", "edges", "max_degree", "depth", "encoding_bits",
        "inner", "outer", "deep", "changed", "signature", "snapshot",
    ])

    for iid, rule, variant in rv_keys:
        item = inputs_by_id[iid]
        for branch in ("a", "b"):
            if rule == "L1":
                raw = tuple(item[branch])
                raw_edges = l1_edges_count(raw)
                cur = l1_flatten(raw, 0) if variant == "flatten" else raw
                init_nodes = len(cur) // 3
                proj_loss = raw_edges - l1_edges_count(cur)
            else:
                raw = parse_tree(item[branch])
                _, _, raw_edges, _, _ = tree_stats(raw)
                cur = (None, None) if variant == "flatten" else raw
                _, init_nodes, cur_edges, _, _ = tree_stats(cur)
                proj_loss = raw_edges - cur_edges

            states = [cur]
            sigs = [sig_rule(rule, cur, 0)]
            inners = [0]
            outers = [0]
            deeps: List[Optional[int]] = [0 if rule == "L1" else None]
            changes = [0]
            seen = {cur: 0}
            repeat: Optional[List[int]] = None

            def emit_row(t: int, st, inn: int, out: int, dp: Optional[int], chg: int, sg: str) -> None:
                nonlocal assert_failures
                snap = ""
                if rule == "L1":
                    if not l1_validate(st):
                        assert_failures += 1
                    nn = len(st) // 3
                    if nn != init_nodes:
                        assert_failures += 1
                    ne = l1_edges_count(st)
                    md = l1_max_degree(st)
                    depth_s = ""
                    enc = 3 * nn * math.ceil(math.log2(3 * nn + 1))
                    dp_s = str(dp)
                    if t in SNAPSHOT_STEPS:
                        snap = " ".join(str(x) for x in st)
                else:
                    mm, nn, ne, md, dep = tree_stats(st)
                    if nn != init_nodes:
                        assert_failures += 1
                    depth_s = str(dep)
                    enc = 2 * mm + 1
                    dp_s = ""
                    if t in SNAPSHOT_STEPS:
                        snap = tree_to_str(st)
                traj_w.writerow([
                    iid, rule, variant, branch, t,
                    nn, ne, md, depth_s, enc,
                    inn, out, dp_s, chg, sg, snap,
                ])

            emit_row(0, cur, 0, 0, 0 if rule == "L1" else None, 0, sigs[0])

            for t in range(T_MAX):
                cur, inn, out, dp, chg = step_rule(rule, cur, variant, root=0)
                t_next = t + 1
                sg = sig_rule(rule, cur, 0)
                states.append(cur)
                sigs.append(sg)
                inners.append(inn)
                outers.append(out)
                deeps.append(dp)
                changes.append(chg)
                if repeat is None and cur in seen:
                    repeat = [seen[cur], t_next, t_next - seen[cur]]
                elif cur not in seen:
                    seen[cur] = t_next
                if t_next in DELAYS:
                    delay_states[(iid, rule, variant, branch, t_next)] = cur
                emit_row(t_next, cur, inn, out, dp, chg, sg)

            cls_info = classify_trajectory(rule, variant, states, sigs, inners, deeps, changes, repeat)
            rec = {
                "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
                "seed": item["seed"],
                "size": item["n"] if rule == "L1" else item["m"],
                "projected_edges_removed": proj_loss,
                "nodes": init_nodes,
                "repeat": repeat,
                "inner_total": sum(inners),
                "outer_total": sum(outers),
                "deep_total": sum(x for x in deeps if x is not None) if rule == "L1" else None,
                "changed_total": sum(changes),
            }
            rec.update(cls_info)
            summary_runs.append(rec)

            if cls_info["classification"] == "living_folded":
                living_states[(iid, rule, variant, branch)] = (states, sigs)

    traj_f.close()
    print(f"Runs completed: {len(summary_runs)}, assert failures: {assert_failures}")

    # 2. Evaluate all 594 cases + sham controls + post-hoc readout block
    readings_cols = [
        "case_id", "input_id", "rule", "variant", "delay", "duration",
        "a0", "a1", "b0", "b1", "D0", "D1", "C",
        "sham_D0", "sham_D1", "sham_C",
        "removed_a", "removed_b", "added_edges", "added_nodes",
    ]
    readings_rows: List[dict] = []
    sham_failures = 0
    readout_blocks: List[dict] = []

    for c in cases:
        iid = c["input_id"]
        rule = c["rule"]
        variant = c["variant"]
        delay = int(c["delay"])
        dur = int(c["duration"])

        sa = delay_states[(iid, rule, variant, "a", delay)]
        sb = delay_states[(iid, rule, variant, "b", delay)]
        res = run_probe_pair(rule, variant, sa, sb, dur)

        # Sham control from independent replay of a
        if rule == "L1":
            raw_a = tuple(inputs_by_id[iid]["a"])
            sh = l1_flatten(raw_a, 0) if variant == "flatten" else raw_a
        else:
            raw_a = parse_tree(inputs_by_id[iid]["a"])
            sh = (None, None) if variant == "flatten" else raw_a
        for _ in range(delay):
            sh, _, _, _, _ = step_rule(rule, sh, variant, root=0)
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

        if res["C"] > 0:
            blk_rv = "freeze_inner" if variant == "main" else variant
            blk = run_probe_pair(rule, variant, sa, sb, dur, readout_variant=blk_rv)
            m_orig = xor_mask_str(res["a0"], res["a1"], res["b0"], res["b1"])
            m_blk = xor_mask_str(blk["a0"], blk["a1"], blk["b0"], blk["b1"])
            readout_blocks.append({
                "case_id": c["case_id"], "input_id": iid, "rule": rule,
                "variant": variant, "delay": delay,
                "orig_C": res["C"], "blocked_C": blk["C"],
                "block_kill_C": (blk["C"] == 0),
                "block_chg_C": (blk["C"] != res["C"]),
                "mask_diff_bits": hamming(m_orig, m_blk),
            })

    print(f"Cases evaluated: {len(readings_rows)}, sham failures: {sham_failures}")

    with (HERE / "blind_readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=readings_cols)
        w.writeheader()
        w.writerows(readings_rows)

    # 3. Damage tests for all living_folded trajectories (including b)
    damage_results: List[dict] = []
    for (iid, rule, variant, branch), (states, sigs) in sorted(living_states.items()):
        s384 = states[384]
        if rule == "L1":
            tgt = l1_damage_target(s384, root=0)
            if tgt is None:
                damage_results.append({
                    "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
                    "target": None, "subclass": "no_target",
                })
                continue
            s1, s2, nd = tgt
            cut_nodes = (s1 // 3, s2 // 3)
            dm = list(s384)
            dm[s1] = -1
            dm[s2] = -1
            cur = tuple(dm)
            tgt_out = [s1, s2, nd]
        else:
            tgt = l2_damage_target(s384)
            if tgt is None:
                damage_results.append({
                    "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
                    "target": None, "subclass": "no_target",
                })
                continue
            path, side, dep = tgt
            cur = l2_normal_rotate(s384, path, side)
            tgt_out = [path, side, dep]

        seen_d = {cur: 0}
        dmg_repeat: Optional[List[int]] = None
        diffs_int: List[int] = []
        denoms: List[int] = []
        ratios: List[float] = []
        ms_ratios: List[float] = []
        excl_ratios: List[float] = []
        sig_dev_steps = 0

        for d in range(129):
            if d > 0:
                cur, _, _, _, _ = step_rule(rule, cur, variant, root=0)
                if dmg_repeat is None and cur in seen_d:
                    dmg_repeat = [seen_d[cur], d, d - seen_d[cur]]
                elif cur not in seen_d:
                    seen_d[cur] = d
                if sig_rule(rule, cur, 0) != sigs[384 + d]:
                    sig_dev_steps += 1
            orig_s = states[384 + d]
            if rule == "L1":
                td, md, excl = l1_diff_counts(orig_s, cur, cut_nodes)
                den = len(orig_s) // 3
                diffs_int.append(td)
                denoms.append(den)
                ratios.append(td / den)
                ms_ratios.append(md / den)
                excl_ratios.append(excl / den)
            else:
                td, den = l2_gap_diff(orig_s, cur)
                diffs_int.append(td)
                denoms.append(den)
                ratios.append(td / den)

        spread_16 = ratios[16]
        spread_64 = ratios[64]
        peak_16 = max(ratios[:17])
        collapsed = (dmg_repeat is not None and 1 <= dmg_repeat[2] <= 16)
        # Integer comparison to avoid floating-point edge issues
        d16, den16 = diffs_int[16], denoms[16]
        if d16 * 100 > 50 * den16:
            subclass = "chaotic_blender"
        elif collapsed:
            subclass = "collapsed"
        elif d16 == 0:
            subclass = "zero_spread"
        elif d16 * 100 <= 35 * den16:
            subclass = "localized_living_folded"
        else:
            subclass = "intermediate"

        rec = {
            "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
            "target": tgt_out,
            "diffs": diffs_int, "denoms": denoms, "ratios": ratios,
            "spread_16": spread_16, "spread_64": spread_64, "peak_16": peak_16,
            "damage_repeat": dmg_repeat, "collapsed": collapsed,
            "subclass": subclass, "sig_deviation_steps": sig_dev_steps,
        }
        if rule == "L1":
            rec["multiset_spread_16"] = ms_ratios[16]
            rec["excl_cut_spread_16"] = excl_ratios[16]
        damage_results.append(rec)

    # Aggregate stats
    stats_by_rvd: Dict[str, dict] = {}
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

    summary = {
        "inputs_count": len(inputs),
        "edit_failures": edit_failures,
        "assert_failures": assert_failures,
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
        "damage_count": len(damage_results),
        "damage": damage_results,
        "readout_blocks": readout_blocks,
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

    print("\nDamage subclasses (all living_folded, incl. b):")
    dsub: Dict[str, Counter] = {}
    for d in damage_results:
        dsub.setdefault(d["rule"], Counter())[d["subclass"]] += 1
    for rule, cnt in sorted(dsub.items()):
        print(f"  {rule}: {dict(cnt)}")

    print("\nDone.")


if __name__ == "__main__":
    main()
