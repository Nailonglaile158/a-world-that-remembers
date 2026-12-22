#!/usr/bin/env python3
"""Independent blind-review simulator for atom/round5.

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
N_MAX = 128
T_MAX = 512
LATE_START = 384
SNAPSHOT_STEPS = {0, 16, 32, 64, 128, 256, 384, 400, 448, 512}
DELAYS = (32, 128, 256)

Key = Tuple[int, ...]  # (i,) for integer nodes, (u, k) for spawned children
SlotRef = Optional[Tuple[Key, int]]
Graph = Dict[Key, Tuple[SlotRef, SlotRef, SlotRef]]


# ---------------------------------------------------------------------------
# G1: Self-regulating 3-port undirected graph
# ---------------------------------------------------------------------------

def g1_key_sort_key(k: Key):
    if len(k) == 1:
        return (0, k[0], 0)
    return (1, k[0], k[1])


def g1_sorted_keys(g: Graph) -> List[Key]:
    return sorted(g.keys(), key=g1_key_sort_key)


def g1_from_peer_list(peer: Sequence[int]) -> Graph:
    n = len(peer) // 3
    g: Graph = {}
    for i in range(n):
        slots: List[SlotRef] = []
        for p in range(3):
            t = peer[3 * i + p]
            if t == -1:
                slots.append(None)
            else:
                slots.append(((t // 3,), t % 3))
        g[(i,)] = (slots[0], slots[1], slots[2])
    return g


def g1_validate(g: Graph) -> bool:
    for k, slots in g.items():
        for p, ref in enumerate(slots):
            if ref is None:
                continue
            ok, op = ref
            if ok == k:
                return False
            if ok not in g or not (0 <= op <= 2):
                return False
            if g[ok][op] != (k, p):
                return False
    return True


def g1_edges_count(g: Graph) -> int:
    return sum(1 for slots in g.values() for r in slots if r is not None) // 2


def g1_max_degree(g: Graph) -> int:
    if not g:
        return 0
    return max(sum(1 for r in slots if r is not None) for slots in g.values())


def g1_sig(g: Graph, root: Key) -> str:
    slots = g[root]
    out = []
    for r in slots:
        if r is None:
            out.append("00")
        else:
            out.append(("01", "10", "11")[r[1]])
    return "".join(out)


def g1_canon_state(g: Graph) -> tuple:
    return tuple((k, g[k]) for k in g1_sorted_keys(g))


def g1_snapshot(g: Graph) -> str:
    keys = g1_sorted_keys(g)
    kidx = {k: idx for idx, k in enumerate(keys)}
    key_list = [list(k) for k in keys]
    peers: List[int] = []
    for k in keys:
        for r in g[k]:
            if r is None:
                peers.append(-1)
            else:
                peers.append(3 * kidx[r[0]] + r[1])
    return json.dumps([key_list, peers], separators=(",", ":"))


def g1_flatten(g: Graph, root: Key) -> Graph:
    # Keep only edges incident to root; delete shell nodes with no contact except root
    keep: Set[Key] = {root}
    rslots: List[SlotRef] = [None, None, None]
    for p, r in enumerate(g[root]):
        if r is not None:
            keep.add(r[0])
            rslots[p] = r
    ng: Graph = {root: (rslots[0], rslots[1], rslots[2])}
    for k in keep:
        if k == root:
            continue
        ns: List[SlotRef] = [None, None, None]
        for p, r in enumerate(g[k]):
            if r is not None and r[0] == root:
                ns[p] = r
        ng[k] = (ns[0], ns[1], ns[2])
    return ng


def g1_step(
    g: Graph,
    variant: str,
    root: Key,
    skip_inner_once: bool = False,
) -> Tuple[Graph, int, int, int, int, int, int, int, int, bool]:
    """Advance G1 one composite step.

    Returns (new_g, inner, outer, deep, birth_in, death_in, birth_out, death_out, changed, exploded).
    """
    freeze = (variant == "freeze_inner") or skip_inner_once
    no_growth = variant in ("freeze_inner", "no_growth") or skip_inner_once

    # Copy to mid for Phase 1 rewiring
    mid: Dict[Key, List[SlotRef]] = {k: list(v) for k, v in g.items()}
    swaps = 0
    deep = 0

    if not freeze:
        seen_pairs: Set[Tuple[Key, Key]] = set()
        for u, us in g.items():
            r0 = us[0]
            if r0 is None or r0[1] != 0:
                continue
            v = r0[0]
            pair = (u, v) if g1_key_sort_key(u) < g1_key_sort_key(v) else (v, u)
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            px = us[1]
            py = g[v][1]
            if px is None or py is None:
                continue
            x, sx = px
            y, sy = py
            if sx == 1 or sy == 1:
                continue
            if x == u or x == v or y == u or y == v or x == y:
                continue
            # Swap attachments of u.1 and v.1
            mid[u][1] = py
            mid[y][sy] = (u, 1)
            mid[v][1] = px
            mid[x][sx] = (v, 1)
            swaps += 1
            if u != root and v != root and x != root and y != root:
                deep += 1

    # Decide slot permutations strictly from old g
    perm_map: Dict[Key, Tuple[int, int, int]] = {}
    outer_perm = 0
    inner_perm = 0
    for k, slots in g.items():
        if freeze and k != root:
            q = -1  # identity
        else:
            r0 = slots[0]
            if r0 is None:
                q = -1
            else:
                v, p = r0
                r2 = g[v][(p + 1) % 3]
                q = p if r2 is None else r2[1]
        if q == 0:
            # [A,B,C] -> [B,C,A]  old 0->2, 1->0, 2->1
            perm_map[k] = (2, 0, 1)
            if k == root:
                outer_perm += 1
            else:
                inner_perm += 1
        elif q == 1:
            # [A,B,C] -> [B,A,C]  old 0->1, 1->0, 2->2
            perm_map[k] = (1, 0, 2)
            if k == root:
                outer_perm += 1
            else:
                inner_perm += 1
        elif q == 2:
            # [A,B,C] -> [C,A,B]  old 0->1, 1->2, 2->0
            perm_map[k] = (1, 2, 0)
            if k == root:
                outer_perm += 1
            else:
                inner_perm += 1
        else:
            perm_map[k] = (0, 1, 2)

    # Apply permutations simultaneously to mid
    s1: Dict[Key, List[SlotRef]] = {k: [None, None, None] for k in mid}
    for k, slots in mid.items():
        pm = perm_map[k]
        for old_p, ref in enumerate(slots):
            if ref is None:
                continue
            ok, op = ref
            new_p = pm[old_p]
            new_op = perm_map[ok][op]
            s1[k][new_p] = (ok, new_op)

    # Phase 2: simultaneous split and absorb on s1
    birth_in = 0
    death_in = 0
    birth_out = 0
    death_out = 0

    s2: Dict[Key, List[SlotRef]] = {k: list(v) for k, v in s1.items()}
    if not no_growth:
        deg = {k: sum(1 for r in v if r is not None) for k, v in s1.items()}
        # Existing child indices occupied at start of Phase 2 (including those to be absorbed)
        used_child: Dict[int, Set[int]] = {}
        for k in s1:
            if len(k) == 2:
                used_child.setdefault(k[0], set()).add(k[1])

        splits: List[Tuple[Key, Key, int]] = []
        absorbs: List[Tuple[Key, Tuple[Key, int], Tuple[Key, int]]] = []

        for k, slots in s1.items():
            if deg[k] == 3 and len(k) == 1:
                r2 = slots[2]
                if r2 is not None:
                    v, pv = r2
                    if deg[v] == 3 and pv in (0, 1):
                        splits.append((k, v, pv))
            elif deg[k] == 2:
                nbrs = [r for r in slots if r is not None]
                (a, pa), (b, pb) = nbrs
                if a != b and deg[a] == 3 and deg[b] == 3:
                    absorbs.append((k, (a, pa), (b, pb)))

        # Apply splits
        for u, v, pv in splits:
            u_id = u[0]
            used = used_child.setdefault(u_id, set())
            idx = 0
            while idx in used:
                idx += 1
            used.add(idx)
            ck: Key = (u_id, idx)
            s2[ck] = [(u, 2), (v, pv), None]
            s2[u][2] = (ck, 0)
            s2[v][pv] = (ck, 1)
            birth_in += 1

        # Apply absorbs
        for w, (a, pa), (b, pb) in absorbs:
            s2[a][pa] = (b, pb)
            s2[b][pb] = (a, pa)
            del s2[w]
            death_in += 1

    res: Graph = {k: (v[0], v[1], v[2]) for k, v in s2.items()}
    inner = swaps + inner_perm + birth_in + death_in
    outer = outer_perm + birth_out + death_out

    # Check N_max BEFORE flatten projection
    exploded = len(res) >= N_MAX
    if exploded:
        changed = 1 if g1_canon_state(res) != g1_canon_state(g) else 0
        return res, inner, outer, deep, birth_in, death_in, birth_out, death_out, changed, True

    if variant == "flatten":
        res = g1_flatten(res, root)

    changed = 1 if g1_canon_state(res) != g1_canon_state(g) else 0
    return res, inner, outer, deep, birth_in, death_in, birth_out, death_out, changed, False


def g1_reset_probe(g: Graph, probe: int, n_init: int) -> Tuple[Graph, int, Key]:
    ng: Dict[Key, List[SlotRef]] = {k: list(v) for k, v in g.items()}
    old_root: Key = (0,)
    removed = 0
    r0 = ng[old_root][0]
    if r0 is not None:
        ok, op = r0
        ng[old_root][0] = None
        ng[ok][op] = None
        removed = 1
    nr: Key = (n_init,)
    l1: Key = (n_init + 1,)
    l2: Key = (n_init + 2,)
    ng[nr] = [(old_root, 0), None, None]
    ng[old_root][0] = (nr, 0)
    ng[l1] = [None, None, None]
    ng[l2] = [None, None, None]
    if probe == 0:
        ng[nr][1] = (l1, 1)
        ng[l1][1] = (nr, 1)
        ng[nr][2] = (l2, 2)
        ng[l2][2] = (nr, 2)
    else:
        ng[nr][1] = (l1, 2)
        ng[l1][2] = (nr, 1)
        ng[nr][2] = (l2, 1)
        ng[l2][1] = (nr, 2)
    return {k: (v[0], v[1], v[2]) for k, v in ng.items()}, removed, nr


def g1_damage_target(g: Graph, root: Key) -> Optional[Tuple[Key, int, Key, int, int, int, int]]:
    """Return (k1, p1, k2, p2, dense_s1, dense_s2, near_dist) or None."""
    keys = g1_sorted_keys(g)
    kidx = {k: i for i, k in enumerate(keys)}
    dist: Dict[Key, int] = {root: 0}
    dq = deque([root])
    while dq:
        u = dq.popleft()
        for r in g[u]:
            if r is not None and r[0] not in dist:
                dist[r[0]] = dist[u] + 1
                dq.append(r[0])

    best = None
    for k in keys:
        if k not in dist or dist[k] < 3:
            continue
        for p, r in enumerate(g[k]):
            if r is None:
                continue
            ok, op = r
            if ok not in dist or dist[ok] < 3:
                continue
            s1 = 3 * kidx[k] + p
            s2 = 3 * kidx[ok] + op
            if s1 >= s2:
                continue
            nd = min(dist[k], dist[ok])
            cand = (-nd, s1, s2, k, p, ok, op)
            if best is None or cand < best:
                best = cand
    if best is None:
        return None
    return (best[3], best[4], best[5], best[6], best[1], best[2], -best[0])


# ---------------------------------------------------------------------------
# G2: Self-regulating ordered full binary tree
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
        raise ValueError(f"Bad char {ch!r}")

    t = parse()
    assert idx == len(s)
    return t


def tree_to_str(t) -> str:
    if t is None:
        return "."
    return f"({tree_to_str(t[0])}{tree_to_str(t[1])})"


def tree_stats(t) -> Tuple[int, int, int, int, int]:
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


def g2_sig(t) -> str:
    if t is None:
        return "00"
    return ("1" if t[0] is not None else "0") + ("1" if t[1] is not None else "0")


def is_K(t) -> bool:
    return t is not None and t[0] is None and t[1] is None


def is_single_branch(t) -> bool:
    return t is not None and ((t[0] is None) != (t[1] is None))


def g2_step(
    t,
    variant: str,
    skip_inner_once: bool = False,
) -> Tuple[object, int, int, int, int, int, int, int, int, bool]:
    freeze = (variant == "freeze_inner") or skip_inner_once
    no_growth = variant == "no_growth"

    # Phase 1: parallel re-bracketing with K-preserving protection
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

    def rebuild_p1(node, path: str):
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
                A = rebuild_p1(l, path + "0")
                B = rebuild_p1(r[0], path + "10")
                C = rebuild_p1(r[1], path + "11")
                # Protection: if old C is leaf and old A,B have exactly one leaf
                if r[1] is None and ((l is None) != (r[0] is None)):
                    if l is None:
                        return ((A, B), C)
                    return ((B, C), A)
                return ((A, C), B)
            else:
                A = rebuild_p1(l[0], path + "00")
                B = rebuild_p1(l[1], path + "01")
                if l[0] is None and l[1] is not None:
                    return (None, (A, B))
                return (B, (A, None))
        return (rebuild_p1(node[0], path + "0"), rebuild_p1(node[1], path + "1"))

    t1 = rebuild_p1(t, "")

    # Phase 2: K expand / absorb on t1
    birth_in = 0
    death_in = 0
    birth_out = 0
    death_out = 0

    if not no_growth:
        def phase2(node, path: str, parent, grandparent):
            nonlocal birth_in, death_in, birth_out, death_out
            if node is None:
                return None
            # Check absorption of a single-branch parent whose child is K and whose grandparent is single-branch
            if is_single_branch(node) and is_single_branch(grandparent):
                pass
            # Direct check: node is parent `p` of a K, and `p` is single-branch, and `parent` (grandparent of K) is single-branch
            if is_single_branch(node) and is_single_branch(parent):
                # Which child is K?
                l, r = node
                if is_K(l) or is_K(r):
                    if freeze and path != "":
                        # Not root; leave unchanged
                        return (phase2(l, path + "0", node, parent), phase2(r, path + "1", node, parent))
                    if path == "":
                        death_out += 1
                    else:
                        death_in += 1
                    return (None, None)
            if is_K(node):
                if freeze and path != "":
                    return node
                if path == "":
                    birth_out += 1
                else:
                    birth_in += 1
                return (None, (None, None))
            return (
                phase2(node[0], path + "0", node, parent),
                phase2(node[1], path + "1", node, parent),
            )

        t2 = phase2(t1, "", None, None)
    else:
        t2 = t1

    inner = rot_in + birth_in + death_in
    outer = rot_out + birth_out + death_out
    m2, _, _, _, _ = tree_stats(t2)
    exploded = m2 >= N_MAX
    if exploded:
        changed = 1 if t2 != t else 0
        return t2, inner, outer, 0, birth_in, death_in, birth_out, death_out, changed, True

    if variant == "flatten":
        t2 = (None, None)

    changed = 1 if t2 != t else 0
    return t2, inner, outer, 0, birth_in, death_in, birth_out, death_out, changed, False


def g2_normal_rotate(t, path: str, side: int):
    if path == "":
        l, r = t
        if side == 0:
            return (l[0], (l[1], r))
        return ((l, r[0]), r[1])
    if path[0] == "0":
        return (g2_normal_rotate(t[0], path[1:], side), t[1])
    return (t[0], g2_normal_rotate(t[1], path[1:], side))


def g2_reset_probe(t, probe: int):
    return ((None, t), None) if probe == 0 else (None, (None, t))


def g2_damage_target(t) -> Optional[Tuple[str, int, int]]:
    best = None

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


def g2_gap_map(t) -> Tuple[Dict[int, Tuple[int, int]], Dict[str, int]]:
    """Return (gap -> (left_leaf, right_leaf), path -> gap)."""
    leaf_idx = 0
    mapping: Dict[int, Tuple[int, int]] = {}
    pmap: Dict[str, int] = {}

    def dfs(node, path: str) -> Tuple[int, int]:
        nonlocal leaf_idx
        if node is None:
            idx = leaf_idx
            leaf_idx += 1
            return (idx, idx)
        ll, lr = dfs(node[0], path + "0")
        rl, rr = dfs(node[1], path + "1")
        gap = lr + 1
        mapping[gap] = (ll, rr)
        pmap[path] = gap
        return (ll, rr)

    dfs(t, "")
    return mapping, pmap


def map_diff(m_orig: dict, m_dmg: dict, exclude: Set = None) -> Tuple[int, int, int]:
    """Return (diff, denom, same)."""
    if exclude:
        o = {k: v for k, v in m_orig.items() if k not in exclude}
        d = {k: v for k, v in m_dmg.items() if k not in exclude}
    else:
        o, d = m_orig, m_dmg
    denom = max(len(o), len(d))
    same = sum(1 for k, v in o.items() if d.get(k) == v)
    return denom - same, denom, same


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


def step_rule(rule: str, state, variant: str, root: Key = (0,), skip_inner_once: bool = False):
    if rule == "G1":
        return g1_step(state, variant, root, skip_inner_once=skip_inner_once)
    return g2_step(state, variant, skip_inner_once=skip_inner_once)


def sig_rule(rule: str, state, root: Key = (0,)) -> str:
    if rule == "G1":
        return g1_sig(state, root)
    return g2_sig(state)


def size_of(rule: str, state) -> int:
    if rule == "G1":
        return len(state)
    m, _, _, _, _ = tree_stats(state)
    return m


def canon_of(rule: str, state):
    if rule == "G1":
        return g1_canon_state(state)
    return state


def check_input_edit(item: dict) -> bool:
    if item["rule"] == "G1":
        a = item["a"]
        b = item["b"]
        u = item["edit"]
        exp = list(a)
        b0, b1 = 3 * u, 3 * u + 1
        t0, t1 = a[b0], a[b1]
        exp[b0], exp[b1] = t1, t0
        if t0 != -1:
            exp[t0] = b1
        if t1 != -1:
            exp[t1] = b0
        return exp == b
    else:
        ta = parse_tree(item["a"])
        tb = parse_tree(item["b"])
        path, side = item["edit"]
        return g2_normal_rotate(ta, path, side) == tb


def run_probe_pair(
    rule: str,
    variant: str,
    sa,
    sb,
    duration: int,
    n_init: int,
    skip_inner: bool = False,
) -> dict:
    if rule == "G1":
        ra0, rem_a, root_a = g1_reset_probe(sa, 0, n_init)
        ra1, _, _ = g1_reset_probe(sa, 1, n_init)
        rb0, rem_b, root_b = g1_reset_probe(sb, 0, n_init)
        rb1, _, _ = g1_reset_probe(sb, 1, n_init)
        added_edges, added_nodes = 3, 3
        root = root_a
        assert root_a == root_b
        if any(len(x) >= N_MAX for x in (ra0, ra1, rb0, rb1)):
            return {
                "status": "exploded_during_read",
                "a0": "", "a1": "", "b0": "", "b1": "",
                "D0": 0, "D1": 0, "C": 0,
                "removed_a": rem_a, "removed_b": rem_b,
                "added_edges": added_edges, "added_nodes": added_nodes,
            }
    else:
        ra0 = g2_reset_probe(sa, 0)
        ra1 = g2_reset_probe(sa, 1)
        rb0 = g2_reset_probe(sb, 0)
        rb1 = g2_reset_probe(sb, 1)
        rem_a, rem_b = 0, 0
        added_edges, added_nodes = 4, 4
        root = (0,)
        if any(size_of("G2", x) >= N_MAX for x in (ra0, ra1, rb0, rb1)):
            return {
                "status": "exploded_during_read",
                "a0": "", "a1": "", "b0": "", "b1": "",
                "D0": 0, "D1": 0, "C": 0,
                "removed_a": rem_a, "removed_b": rem_b,
                "added_edges": added_edges, "added_nodes": added_nodes,
            }

    assert sig_rule(rule, ra0, root) == sig_rule(rule, rb0, root)
    assert sig_rule(rule, ra1, root) == sig_rule(rule, rb1, root)

    seqs = {}
    for label, init_s in (("a0", ra0), ("a1", ra1), ("b0", rb0), ("b1", rb1)):
        cur = init_s
        frames = []
        for _ in range(duration):
            cur, _, _, _, _, _, _, _, _, exp = step_rule(
                rule, cur, variant, root=root, skip_inner_once=skip_inner
            )
            if exp:
                return {
                    "status": "exploded_during_read",
                    "a0": "", "a1": "", "b0": "", "b1": "",
                    "D0": 0, "D1": 0, "C": 0,
                    "removed_a": rem_a, "removed_b": rem_b,
                    "added_edges": added_edges, "added_nodes": added_nodes,
                }
            frames.append(sig_rule(rule, cur, root))
        seqs[label] = "".join(frames)

    d0 = hamming(seqs["a0"], seqs["b0"])
    d1 = hamming(seqs["a1"], seqs["b1"])
    c = interaction_c(seqs["a0"], seqs["a1"], seqs["b0"], seqs["b1"])
    return {
        "status": "ok",
        "a0": seqs["a0"], "a1": seqs["a1"], "b0": seqs["b0"], "b1": seqs["b1"],
        "D0": d0, "D1": d1, "C": c,
        "removed_a": rem_a, "removed_b": rem_b,
        "added_edges": added_edges, "added_nodes": added_nodes,
    }


def main() -> None:
    inputs = json.loads((HERE / "inputs.json").read_text(encoding="utf-8"))
    inputs_by_id = {it["id"]: it for it in inputs}
    with (HERE / "cases.csv").open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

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
    exploded_at: Dict[Tuple[str, str, str, str], int] = {}
    living_states: Dict[Tuple[str, str, str, str], Tuple[list, List[str]]] = {}
    summary_runs: List[dict] = []

    traj_f = (HERE / "blind_trajectory.csv").open("w", encoding="utf-8", newline="")
    traj_w = csv.writer(traj_f)
    traj_w.writerow([
        "input_id", "rule", "variant", "branch", "t",
        "size", "nodes", "edges", "max_degree", "depth", "encoding_bits",
        "inner", "outer", "deep", "birth_in", "death_in", "birth_out", "death_out",
        "changed", "signature", "snapshot",
    ])

    for iid, rule, variant in rv_keys:
        item = inputs_by_id[iid]
        for branch in ("a", "b"):
            if rule == "G1":
                raw = g1_from_peer_list(item[branch])
                raw_edges = g1_edges_count(raw)
                cur = g1_flatten(raw, (0,)) if variant == "flatten" else raw
                proj_loss = raw_edges - g1_edges_count(cur)
                root_key: Key = (0,)
            else:
                raw = parse_tree(item[branch])
                _, _, raw_edges, _, _ = tree_stats(raw)
                cur = (None, None) if variant == "flatten" else raw
                _, _, cur_edges, _, _ = tree_stats(cur)
                proj_loss = raw_edges - cur_edges
                root_key = (0,)

            states = [cur]
            sizes = [size_of(rule, cur)]
            sigs = [sig_rule(rule, cur, root_key)]
            inners = [0]
            outers = [0]
            deeps = [0]
            b_ins = [0]
            d_ins = [0]
            b_outs = [0]
            d_outs = [0]
            changes = [0]
            seen = {canon_of(rule, cur): 0}
            repeat: Optional[List[int]] = None
            exploded = sizes[0] >= N_MAX
            term_t = 0

            def emit_row(t: int, st, inn, out, dp, bi, di, bo, do, chg, sg, force_snap=False):
                snap = ""
                if rule == "G1":
                    sz = len(st)
                    nn = sz
                    ne = g1_edges_count(st)
                    md = g1_max_degree(st)
                    depth_s = ""
                    enc = 3 * nn * math.ceil(math.log2(3 * nn + 1))
                    if force_snap or t in SNAPSHOT_STEPS:
                        snap = g1_snapshot(st)
                else:
                    mm, nn, ne, md, dep = tree_stats(st)
                    sz = mm
                    depth_s = str(dep)
                    enc = 2 * mm + 1
                    if force_snap or t in SNAPSHOT_STEPS:
                        snap = tree_to_str(st)
                traj_w.writerow([
                    iid, rule, variant, branch, t,
                    sz, nn, ne, md, depth_s, enc,
                    inn, out, dp, bi, di, bo, do,
                    chg, sg, snap,
                ])

            emit_row(0, cur, 0, 0, 0, 0, 0, 0, 0, 0, sigs[0], force_snap=exploded)

            if exploded:
                exploded_at[(iid, rule, variant, branch)] = 0
            else:
                for t in range(T_MAX):
                    cur, inn, out, dp, bi, di, bo, do, chg, exp = step_rule(
                        rule, cur, variant, root=root_key
                    )
                    t_next = t + 1
                    sg = sig_rule(rule, cur, root_key)
                    states.append(cur)
                    sizes.append(size_of(rule, cur))
                    sigs.append(sg)
                    inners.append(inn)
                    outers.append(out)
                    deeps.append(dp)
                    b_ins.append(bi)
                    d_ins.append(di)
                    b_outs.append(bo)
                    d_outs.append(do)
                    changes.append(chg)
                    term_t = t_next

                    if not exp:
                        ck = canon_of(rule, cur)
                        if repeat is None and ck in seen:
                            repeat = [seen[ck], t_next, t_next - seen[ck]]
                        elif ck not in seen:
                            seen[ck] = t_next
                        if t_next in DELAYS:
                            delay_states[(iid, rule, variant, branch, t_next)] = cur
                    else:
                        exploded = True
                        exploded_at[(iid, rule, variant, branch)] = t_next

                    emit_row(t_next, cur, inn, out, dp, bi, di, bo, do, chg, sg, force_snap=exp)
                    if exp:
                        break

            # Classification & metrics
            init_sz = sizes[0]
            peak_sz = max(sizes)
            final_sz = sizes[-1]
            witnesses: List[Optional[List[int]]] = [None, None]
            late_min = late_max = late_up = late_down = None
            h1 = h2 = None
            late_changed = None
            self_reg = False

            if exploded:
                cls = "runaway_explosion"
            else:
                late_changed = sum(changes[385:513])
                late_sz = sizes[384:513]
                late_min = min(late_sz)
                late_max = max(late_sz)
                late_up = sum(1 for t in range(385, 513) if sizes[t] > sizes[t - 1])
                late_down = sum(1 for t in range(385, 513) if sizes[t] < sizes[t - 1])
                h1_inner = sum(1 for x in inners[385:449] if x > 0)
                h2_inner = sum(1 for x in inners[449:513] if x > 0)
                h1_sig = sum(1 for t in range(385, 449) if sigs[t] != sigs[t - 1])
                h2_sig = sum(1 for t in range(449, 513) if sigs[t] != sigs[t - 1])
                h1_deep = sum(deeps[385:449])
                h2_deep = sum(deeps[449:513])
                h1 = [h1_inner, h1_sig, h1_deep]
                h2 = [h2_inner, h2_sig, h2_deep]

                if late_changed == 0 or (repeat is not None and repeat[2] == 1):
                    cls = "frozen"
                elif repeat is not None and 2 <= repeat[2] <= 16:
                    cls = "short_cycle"
                else:
                    # Per REVIEW.md: record earliest skip-inner witnesses even if deep < 1
                    for hi, (lo, hi_end) in enumerate(((384, 444), (448, 508))):
                        for t0 in range(lo, hi_end + 1):
                            cur_w, _, _, _, _, _, _, _, _, exp_w = step_rule(
                                rule, states[t0], variant, root=root_key, skip_inner_once=True
                            )
                            if exp_w:
                                continue
                            fdiv = None
                            for k in range(1, 5):
                                if sig_rule(rule, cur_w, root_key) != sigs[t0 + k]:
                                    fdiv = t0 + k
                                    break
                                if k < 4:
                                    cur_w, _, _, _, _, _, _, _, _, exp_w = step_rule(
                                        rule, cur_w, variant, root=root_key
                                    )
                                    if exp_w:
                                        break
                            if fdiv is not None:
                                witnesses[hi] = [t0, fdiv]
                                break

                    ok_living = (
                        h1_inner >= 8 and h2_inner >= 8
                        and h1_sig >= 1 and h2_sig >= 1
                        and (rule != "G1" or (h1_deep >= 1 and h2_deep >= 1))
                        and witnesses[0] is not None and witnesses[1] is not None
                    )
                    cls = "living_folded" if ok_living else "unresolved"

                    # Self-regulated growth
                    h1_up = any(sizes[t] > sizes[t - 1] for t in range(385, 449))
                    h1_dn = any(sizes[t] < sizes[t - 1] for t in range(385, 449))
                    h2_up = any(sizes[t] > sizes[t - 1] for t in range(449, 513))
                    h2_dn = any(sizes[t] < sizes[t - 1] for t in range(449, 513))
                    sum_first32 = sum(sizes[385:417])
                    sum_last32 = sum(sizes[481:513])
                    self_reg = (
                        (2 * peak_sz >= 3 * init_sz)
                        and (final_sz > init_sz)
                        and h1_up and h1_dn and h2_up and h2_dn
                        and (late_max <= 2 * late_min)
                        and (5 * abs(sum_last32 - sum_first32) <= sum_first32)
                    )

            rec = {
                "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
                "seed": item["seed"],
                "projected_edges_removed": proj_loss,
                "term_t": term_t,
                "init_size": init_sz, "peak_size": peak_sz, "final_size": final_sz,
                "late_min": late_min, "late_max": late_max,
                "late_up": late_up, "late_down": late_down,
                "late_changes": late_changed,
                "birth_in_total": sum(b_ins), "death_in_total": sum(d_ins),
                "birth_out_total": sum(b_outs), "death_out_total": sum(d_outs),
                "inner_total": sum(inners), "outer_total": sum(outers),
                "deep_total": sum(deeps),
                "repeat": repeat,
                "classification": cls,
                "self_regulated_growth": self_reg,
                "half1": h1, "half2": h2,
                "witnesses": witnesses,
            }
            summary_runs.append(rec)

            if cls == "living_folded":
                living_states[(iid, rule, variant, branch)] = (states, sigs)

    traj_f.close()
    print(f"Runs completed: {len(summary_runs)}")

    # 2. Evaluate 792 cases + sham controls
    readings_cols = [
        "case_id", "input_id", "rule", "variant", "delay", "duration",
        "status", "a0", "a1", "b0", "b1", "D0", "D1", "C",
        "sham_D0", "sham_D1", "sham_C",
        "removed_a", "removed_b", "added_edges", "added_nodes",
    ]
    readings_rows: List[dict] = []
    sham_failures = 0
    sham_skipped = 0
    readout_blocks: List[dict] = []

    for c in cases:
        iid = c["input_id"]
        rule = c["rule"]
        variant = c["variant"]
        delay = int(c["delay"])
        dur = int(c["duration"])
        item = inputs_by_id[iid]
        n_init = item["n"] if rule == "G1" else 0

        ea = exploded_at.get((iid, rule, variant, "a"))
        eb = exploded_at.get((iid, rule, variant, "b"))
        if (ea is not None and ea <= delay) or (eb is not None and eb <= delay):
            row = dict(c)
            row.update({
                "status": "exploded_before_delay",
                "a0": "", "a1": "", "b0": "", "b1": "",
                "D0": 0, "D1": 0, "C": 0,
                "sham_D0": "", "sham_D1": "", "sham_C": "",
                "removed_a": 0, "removed_b": 0,
                "added_edges": 3 if rule == "G1" else 4,
                "added_nodes": 3 if rule == "G1" else 4,
            })
            readings_rows.append(row)
            sham_skipped += 1
            continue

        sa = delay_states[(iid, rule, variant, "a", delay)]
        sb = delay_states[(iid, rule, variant, "b", delay)]
        res = run_probe_pair(rule, variant, sa, sb, dur, n_init)

        # Sham control
        if rule == "G1":
            raw_a = g1_from_peer_list(item["a"])
            sh = g1_flatten(raw_a, (0,)) if variant == "flatten" else raw_a
        else:
            raw_a = parse_tree(item["a"])
            sh = (None, None) if variant == "flatten" else raw_a
        sh_exp = False
        if size_of(rule, sh) >= N_MAX:
            sh_exp = True
        else:
            for _ in range(delay):
                sh, _, _, _, _, _, _, _, _, exp = step_rule(rule, sh, variant, root=(0,))
                if exp:
                    sh_exp = True
                    break
        if sh_exp or res["status"] != "ok":
            sham_d0 = sham_d1 = sham_c = ""
            sham_skipped += 1
        else:
            sham = run_probe_pair(rule, variant, sa, sh, dur, n_init)
            if sham["status"] == "ok":
                sham_d0, sham_d1, sham_c = sham["D0"], sham["D1"], sham["C"]
                if sham_d0 != 0 or sham_d1 != 0 or sham_c != 0:
                    sham_failures += 1
            else:
                sham_d0 = sham_d1 = sham_c = ""
                sham_skipped += 1

        row = dict(c)
        row.update({
            "status": res["status"],
            "a0": res["a0"], "a1": res["a1"], "b0": res["b0"], "b1": res["b1"],
            "D0": res["D0"], "D1": res["D1"], "C": res["C"],
            "sham_D0": sham_d0, "sham_D1": sham_d1, "sham_C": sham_c,
            "removed_a": res["removed_a"], "removed_b": res["removed_b"],
            "added_edges": res["added_edges"], "added_nodes": res["added_nodes"],
        })
        readings_rows.append(row)

        if res["status"] == "ok" and res["C"] > 0:
            blk = run_probe_pair(rule, variant, sa, sb, dur, n_init, skip_inner=True)
            if blk["status"] == "ok":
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
            else:
                readout_blocks.append({
                    "case_id": c["case_id"], "input_id": iid, "rule": rule,
                    "variant": variant, "delay": delay,
                    "orig_C": res["C"], "blocked_status": blk["status"],
                    "block_kill_C": False, "block_chg_C": False,
                })

    print(f"Cases evaluated: {len(readings_rows)}, sham failures: {sham_failures}, sham skipped: {sham_skipped}")

    with (HERE / "blind_readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=readings_cols)
        w.writeheader()
        w.writerows(readings_rows)

    # 3. Damage tests for all living_folded trajectories (including b and ablations)
    damage_results: List[dict] = []
    for (iid, rule, variant, branch), (states, sigs) in sorted(living_states.items()):
        s384 = states[384]
        if rule == "G1":
            tgt = g1_damage_target(s384, (0,))
            if tgt is None:
                damage_results.append({
                    "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
                    "target": None, "subclass": "no_target",
                })
                continue
            k1, p1, k2, p2, s1, s2, nd = tgt
            dm = {k: list(v) for k, v in s384.items()}
            dm[k1][p1] = None
            dm[k2][p2] = None
            cur = {k: (v[0], v[1], v[2]) for k, v in dm.items()}
            exclude = {k1, k2}
            tgt_out = [s1, s2, nd]
        else:
            tgt = g2_damage_target(s384)
            if tgt is None:
                damage_results.append({
                    "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
                    "target": None, "subclass": "no_target",
                })
                continue
            path, side, dep = tgt
            _, pmap = g2_gap_map(s384)
            child_path = path + ("0" if side == 0 else "1")
            exclude = {pmap[path], pmap[child_path]}
            cur = g2_normal_rotate(s384, path, side)
            tgt_out = [path, side, dep]

        seen_d = {canon_of(rule, cur): 0}
        dmg_repeat: Optional[List[int]] = None
        dmg_exploded = False
        diffs: List[Optional[int]] = []
        denoms: List[Optional[int]] = []
        ratios: List[Optional[float]] = []
        outsides: List[Optional[int]] = []
        sig_dev_steps = 0

        for d in range(129):
            if d > 0:
                cur, _, _, _, _, _, _, _, _, exp = step_rule(rule, cur, variant, root=(0,))
                if exp:
                    dmg_exploded = True
                else:
                    ck = canon_of(rule, cur)
                    if dmg_repeat is None and ck in seen_d:
                        dmg_repeat = [seen_d[ck], d, d - seen_d[ck]]
                    elif ck not in seen_d:
                        seen_d[ck] = d
                if sig_rule(rule, cur, (0,)) != sigs[384 + d]:
                    sig_dev_steps += 1
            if dmg_exploded:
                diffs.append(None)
                denoms.append(None)
                ratios.append(None)
                outsides.append(None)
                break
            orig_s = states[384 + d]
            if rule == "G1":
                df, dn, _ = map_diff(orig_s, cur)
                odf, _, _ = map_diff(orig_s, cur, exclude=exclude)
            else:
                mo, _ = g2_gap_map(orig_s)
                md, _ = g2_gap_map(cur)
                df, dn, _ = map_diff(mo, md)
                odf, _, _ = map_diff(mo, md, exclude=exclude)
            diffs.append(df)
            denoms.append(dn)
            ratios.append(df / dn if dn > 0 else 0.0)
            outsides.append(odf)

        collapsed = (dmg_repeat is not None and 1 <= dmg_repeat[2] <= 16)
        d16 = diffs[16] if len(diffs) > 16 else None
        m16 = denoms[16] if len(denoms) > 16 else None
        r16 = ratios[16] if len(ratios) > 16 else None
        d64 = diffs[64] if len(diffs) > 64 else None
        m64 = denoms[64] if len(denoms) > 64 else None
        r64 = ratios[64] if len(ratios) > 64 else None
        out64 = outsides[64] if len(outsides) > 64 else None
        peak16 = max((r for r in ratios[:17] if r is not None), default=None)

        if dmg_exploded or (d64 is not None and m64 is not None and d64 * 2 > m64):
            subclass = "chaotic_blender"
        elif out64 == 0:
            subclass = "isolated_island"
        elif collapsed:
            subclass = "collapsed"
        elif d64 is not None and m64 is not None and d64 > 0 and d64 * 100 <= 35 * m64:
            subclass = "true_localized_64"
        else:
            subclass = "intermediate"

        damage_results.append({
            "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
            "target": tgt_out,
            "diff_16": d16, "denom_16": m16, "spread_16": r16,
            "diff_64": d64, "denom_64": m64, "spread_64": r64,
            "outside_affected_64": out64,
            "zero_diff_64": (d64 == 0),
            "peak_16": peak16,
            "damage_repeat": dmg_repeat,
            "exploded": dmg_exploded,
            "collapsed": collapsed,
            "subclass": subclass,
            "sig_dev_steps": sig_dev_steps,
            "diffs": diffs, "denoms": denoms, "outsides": outsides,
        })

    # Aggregate stats
    stats_by_rvd: Dict[str, dict] = {}
    for r in readings_rows:
        rvd = f"{r['rule']}/{r['variant']}/{r['delay']}"
        s = stats_by_rvd.setdefault(rvd, {
            "total": 0, "ok": 0, "D0_hits": 0, "D1_hits": 0, "C_hits": 0, "C_sum": 0,
            "exploded_before_delay": 0, "exploded_during_read": 0,
        })
        s["total"] += 1
        if r["status"] == "ok":
            s["ok"] += 1
        else:
            s[r["status"]] = s.get(r["status"], 0) + 1
        if r["D0"] > 0: s["D0_hits"] += 1
        if r["D1"] > 0: s["D1_hits"] += 1
        if r["C"] > 0: s["C_hits"] += 1
        s["C_sum"] += r["C"]

    summary = {
        "inputs_count": len(inputs),
        "edit_failures": edit_failures,
        "sham_failures": sham_failures,
        "sham_skipped": sham_skipped,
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
        extra = ""
        if s["exploded_before_delay"] or s["exploded_during_read"]:
            extra = f" [eb={s['exploded_before_delay']}, er={s['exploded_during_read']}]"
        print(f"  {k}: D0={s['D0_hits']}/33, D1={s['D1_hits']}/33, C={s['C_hits']}/33 (sum={s['C_sum']}){extra}")

    print("\nClassifications (branch=a, /33):")
    cls_cnt: Dict[Tuple[str, str], Counter] = {}
    srg_cnt: Counter = Counter()
    for r in summary_runs:
        if r["branch"] == "a":
            cls_cnt.setdefault((r["rule"], r["variant"]), Counter())[r["classification"]] += 1
            if r["self_regulated_growth"]:
                srg_cnt[(r["rule"], r["variant"])] += 1
    for (rule, var), cnt in sorted(cls_cnt.items()):
        print(f"  {rule}/{var}: {dict(cnt)}, self_reg={srg_cnt[(rule, var)]}")

    print("\nDamage subclasses (all living_folded):")
    dsub: Dict[Tuple[str, str], Counter] = {}
    for d in damage_results:
        dsub.setdefault((d["rule"], d["variant"]), Counter())[d["subclass"]] += 1
    for k, cnt in sorted(dsub.items()):
        print(f"  {k}: {dict(cnt)}")

    print("\nDone.")


if __name__ == "__main__":
    main()
