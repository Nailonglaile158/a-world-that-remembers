#!/usr/bin/env python3
"""Independent blind-review simulator for atom/round7.

Implemented solely from blind_input/{DESIGN.md, REVIEW.md, inputs.json, cases.csv}
using only the Python standard library. Does NOT access any reference files.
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
IN_DIR = HERE / "blind_input"

N_MAX = 128
T_LONG = 2048
CUTOFFS = (384, 512, 1024, 2048)
CLEAN_DELAYS = (128, 256, 512, 1024)
DMG_T = 384
DMG_LEN_BASE = 256
DMG_LEN_INJ = 128
INJ_DELAY = 512
K_NODE = (None, None)
HIST_KEYS = [f"{i:03b}" for i in range(8)]
PAIRS_28 = [(i, j) for i in range(8) for j in range(i + 1, 8)]


# ---------------------------------------------------------------------------
# Tree primitives (G2a / G2b)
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


def tree_forks(t) -> int:
    if t is None:
        return 0
    return 1 + tree_forks(t[0]) + tree_forks(t[1])


def sig_tree(t) -> str:
    if t is None:
        return "00"
    return ("1" if t[0] is not None else "0") + ("1" if t[1] is not None else "0")


def is_K(t) -> bool:
    return t is not None and t[0] is None and t[1] is None


def is_single_branch(t) -> bool:
    return t is not None and ((t[0] is None) != (t[1] is None))


def step_g2(t, rule: str, skip_inner_once: bool = False) -> Tuple[object, int, int, int, bool]:
    """Advance G2a/G2b one composite step (main variant only).

    Returns (new_tree, inner, outer, changed, exploded).
    """
    need_gp = (rule == "G2b")

    # Phase 1: parallel K-preserving re-bracketing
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
        if skip_inner_once and path != "":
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
    birth_in = death_in = birth_out = death_out = 0

    def phase2(node, path: str, p1, p2):
        nonlocal birth_in, death_in, birth_out, death_out
        if node is None:
            return None
        if is_single_branch(node) and is_single_branch(p1) and (not need_gp or is_single_branch(p2)):
            if is_K(node[0]) or is_K(node[1]):
                if skip_inner_once and path != "":
                    return (phase2(node[0], path + "0", node, p1), phase2(node[1], path + "1", node, p1))
                if path == "":
                    death_out += 1
                else:
                    death_in += 1
                return K_NODE
        if is_K(node):
            if skip_inner_once and path != "":
                return node
            if path == "":
                birth_out += 1
            else:
                birth_in += 1
            return (None, K_NODE)
        return (
            phase2(node[0], path + "0", node, p1),
            phase2(node[1], path + "1", node, p1),
        )

    t2 = phase2(t1, "", None, None)
    inner = rot_in + birth_in + death_in
    outer = rot_out + birth_out + death_out
    exploded = tree_forks(t2) >= N_MAX
    changed = 1 if t2 != t else 0
    return t2, inner, outer, changed, exploded


def normal_rotate(t, path: str, side: int):
    if path == "":
        l, r = t
        if side == 0:
            return (l[0], (l[1], r))
        return ((l, r[0]), r[1])
    if path[0] == "0":
        return (normal_rotate(t[0], path[1:], side), t[1])
    return (t[0], normal_rotate(t[1], path[1:], side))


def install_tree_probe(t, probe: int):
    return (K_NODE, t) if probe == 0 else (t, K_NODE)


def gap_map(t) -> Tuple[Dict[int, Tuple[int, int]], Dict[str, int]]:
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


def tree_gap_diff(mo: Dict[int, Tuple[int, int]], md: Dict[int, Tuple[int, int]], exclude: Optional[Set[int]] = None) -> Tuple[int, int]:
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


def tree_base_target(t) -> Optional[Tuple[str, int, int]]:
    """Base damage target: depth>=3, deepest parent, preorder earliest, left child first."""
    best = None  # (-depth, preorder_idx, path, side)
    order = 0

    def dfs(node, path: str, depth: int) -> None:
        nonlocal best, order
        if node is None:
            return
        my_ord = order
        order += 1
        l, r = node
        if depth >= 3 and (l is not None or r is not None):
            side = 0 if l is not None else 1
            cand = (-depth, my_ord, path, side)
            if best is None or cand < best:
                best = cand
        dfs(l, path + "0", depth + 1)
        dfs(r, path + "1", depth + 1)

    dfs(t, "", 0)
    if best is None:
        return None
    return (best[2], best[3], -best[0])


def tree_injured_target(t, init_six_paths: Sequence[str]) -> Optional[Tuple[str, int, int, int]]:
    """8-history injured target: depth>=3, deepest parent, MAX min tree dist to initial 6 endpoints,
    then preorder earliest, left child first.
    Returns (path, side, depth, min_dist) or None.
    """
    best = None  # (-depth, -min_dist, preorder_idx, side_order, path, side)
    order = 0

    def dfs(node, path: str, depth: int) -> None:
        nonlocal best, order
        if node is None:
            return
        my_ord = order
        order += 1
        l, r = node
        if depth >= 3:
            for side, child in ((0, l), (1, r)):
                if child is None:
                    continue
                cpath = path + ("0" if side == 0 else "1")
                md = min(
                    min(path_dist(path, ep), path_dist(cpath, ep))
                    for ep in init_six_paths
                )
                cand = (-depth, -md, my_ord, side, path, side)
                if best is None or cand < best:
                    best = cand
        dfs(l, path + "0", depth + 1)
        dfs(r, path + "1", depth + 1)

    dfs(t, "", 0)
    if best is None:
        return None
    return (best[4], best[5], -best[0], -best[1])


def enumerate_fork_edges(t) -> List[Tuple[str, int]]:
    res: List[Tuple[str, int]] = []

    def dfs(node, path: str) -> None:
        if node is None:
            return
        l, r = node
        if l is not None:
            res.append((path, 0))
        if r is not None:
            res.append((path, 1))
        dfs(l, path + "0")
        dfs(r, path + "1")

    dfs(t, "")
    return res


def select_three_sites_tree(t) -> Optional[List[List]]:
    edges = enumerate_fork_edges(t)
    ne = len(edges)
    for i in range(ne):
        p1, s1 = edges[i]
        c1 = p1 + str(s1)
        for j in range(i + 1, ne):
            p2, s2 = edges[j]
            c2 = p2 + str(s2)
            for k in range(j + 1, ne):
                p3, s3 = edges[k]
                c3 = p3 + str(s3)
                if len({p1, c1, p2, c2, p3, c3}) == 6:
                    return [[p1, s1], [p2, s2], [p3, s3]]
    return None


def gen_random_tree(m: int, seed: int):
    rng = random.Random(seed)
    t = None
    for _ in range(m):
        # Pick leaf index from left to right
        leaves = []

        def collect(node, path: str):
            if node is None:
                leaves.append(path)
                return
            collect(node[0], path + "0")
            collect(node[1], path + "1")

        collect(t, "")
        pick = leaves[rng.randrange(len(leaves))]

        def expand(node, path: str):
            if path == pick:
                return K_NODE
            if path == "":
                return (expand(node[0], "0"), expand(node[1], "1")) if pick[0] == "0" or True else node
            return node

        def replace(node, p: str):
            if node is None:
                return K_NODE if p == pick else None
            return (replace(node[0], p + "0"), replace(node[1], p + "1"))

        t = replace(t, "")
    return t


def apply_history_tree(base_t, sites: Sequence[Sequence], hbits: str):
    ops = []
    for idx, ch in enumerate(hbits):
        if ch == "1":
            p, s = sites[idx]
            ops.append((-len(p), idx, p, s))
    ops.sort()
    cur = base_t
    for _, _, p, s in ops:
        cur = normal_rotate(cur, p, s)
    return cur


# ---------------------------------------------------------------------------
# CA primitives (R110 / R30)
# ---------------------------------------------------------------------------

def step_ca(state: str, rule_num: int) -> str:
    n = len(state)
    bits = [1 if ch == "1" else 0 for ch in state]
    out = []
    for i in range(n):
        pat = (bits[(i - 1) % n] << 2) | (bits[i] << 1) | bits[(i + 1) % n]
        out.append("1" if ((rule_num >> pat) & 1) else "0")
    return "".join(out)


def sig_ca(state: str) -> str:
    return state[0] + state[1]


def flip_ca(state: str, idx: int) -> str:
    lst = list(state)
    lst[idx] = "0" if lst[idx] == "1" else "1"
    return "".join(lst)


def gen_random_ca(length: int, seed: int) -> str:
    rng = random.Random(seed)
    return "".join(str(rng.randrange(2)) for _ in range(length))


def parse_system(sys_name: str) -> Tuple[bool, Optional[int], Optional[int]]:
    if sys_name in ("G2a", "G2b"):
        return True, None, None
    r_str, l_str = sys_name.split("_")
    return False, int(r_str[1:]), int(l_str)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def hamming(s1: str, s2: str) -> int:
    return sum(1 for a, b in zip(s1, s2) if a != b)


def interaction_c(p0_i: str, p1_i: str, p0_j: str, p1_j: str) -> int:
    return sum(
        (int(a) ^ int(b)) ^ (int(c) ^ int(d))
        for a, b, c, d in zip(p0_i, p1_i, p0_j, p1_j)
    )


def state_to_str(state, is_tree: bool) -> str:
    return tree_to_str(state) if is_tree else state


def classify_damage_at(
    d: int,
    diffs: Sequence[Optional[int]],
    denoms: Sequence[Optional[int]],
    outsides: Sequence[Optional[int]],
    peak_16: Optional[float],
    repeat: Optional[List[int]],
    exploded_at: Optional[int],
) -> str:
    if exploded_at is not None and exploded_at <= d:
        return f"chaotic_blender_{d}"
    df = diffs[d] if d < len(diffs) else None
    dn = denoms[d] if d < len(denoms) else None
    oa = outsides[d] if d < len(outsides) else None
    if df is None or dn is None:
        return f"chaotic_blender_{d}"
    if 2 * df > dn:
        return f"chaotic_blender_{d}"
    if repeat is not None and repeat[1] <= d and repeat[2] <= 16:
        return f"collapsed_{d}"
    if df == 0 and peak_16 is not None and peak_16 > 0:
        return f"self_healed_{d}"
    if df > 0 and 100 * df <= 35 * dn and oa is not None and oa > 0:
        return f"true_localized_{d}"
    if oa == 0:
        return f"dead_island_{d}"
    return f"intermediate_{d}"


def run_damage_curve(
    is_tree: bool,
    sys_name: str,
    orig_states: list,
    orig_sigs: List[str],
    dmg_init,
    exclude_set: Set,
    max_d: int,
) -> dict:
    _, rule_num, ca_len = parse_system(sys_name)
    cur = dmg_init
    seen = {cur: 0}
    repeat: Optional[List[int]] = None
    exploded_at: Optional[int] = None
    if is_tree and tree_forks(cur) >= N_MAX:
        exploded_at = 0

    diffs: List[Optional[int]] = []
    denoms: List[Optional[int]] = []
    outsides: List[Optional[int]] = []
    spreads: List[Optional[float]] = []
    sig_dev_steps = 0
    first_equal: Optional[int] = None
    dmg_states = [cur]

    for d in range(max_d + 1):
        if d > 0:
            if exploded_at is not None:
                diffs.append(None)
                denoms.append(None)
                outsides.append(None)
                spreads.append(None)
                continue
            if is_tree:
                cur, _, _, _, exp = step_g2(cur, sys_name)
                if exp:
                    exploded_at = d
            else:
                cur = step_ca(cur, rule_num)
            dmg_states.append(cur)
            if exploded_at is None:
                if repeat is None and cur in seen:
                    repeat = [seen[cur], d, d - seen[cur]]
                elif cur not in seen:
                    seen[cur] = d
            csig = sig_tree(cur) if is_tree else sig_ca(cur)
            if csig != orig_sigs[DMG_T + d]:
                sig_dev_steps += 1
        if exploded_at is not None:
            diffs.append(None)
            denoms.append(None)
            outsides.append(None)
            spreads.append(None)
            continue

        orig_s = orig_states[DMG_T + d]
        if d > 0 and first_equal is None and cur == orig_s:
            first_equal = d
        if is_tree:
            mo, _ = gap_map(orig_s)
            md, _ = gap_map(cur)
            df, dn = tree_gap_diff(mo, md)
            oa, _ = tree_gap_diff(mo, md, exclude=exclude_set)
        else:
            dn = ca_len
            df = hamming(orig_s, cur)
            ex_idx = next(iter(exclude_set))
            oa = df - (1 if orig_s[ex_idx] != cur[ex_idx] else 0)
        diffs.append(df)
        denoms.append(dn)
        outsides.append(oa)
        spreads.append(df / dn if dn > 0 else 0.0)

    peak_16 = max((x for x in spreads[:17] if x is not None), default=None)
    cls_map = {}
    for d in (64, 128, 256):
        if d <= max_d:
            cls_map[str(d)] = classify_damage_at(d, diffs, denoms, outsides, peak_16, repeat, exploded_at)

    return {
        "dmg_states": dmg_states,
        "exploded_at": exploded_at,
        "repeat": repeat,
        "diffs": diffs,
        "denoms": denoms,
        "outsides": outsides,
        "spreads": spreads,
        "peak_16": peak_16,
        "first_equal": first_equal,
        "sig_dev_steps": sig_dev_steps,
        "classes": cls_map,
    }


def read_three_channels(is_tree: bool, sys_name: str, state, delay: int, label_prefix: str) -> dict:
    """From an un-shelled state at `delay`, run N (32 steps), P0 (16 steps), P1 (16 steps)."""
    _, rule_num, _ = parse_system(sys_name)
    if is_tree and tree_forks(state) >= N_MAX:
        return {
            "status": "exploded_before_delay",
            "state": state_to_str(state, True),
            "N": "", "P0": "", "P1": "",
            "events": f"{label_prefix}:base:{delay}:{tree_forks(state)}",
        }
    events = []
    # N: 32 steps
    cur = state
    n_frames = []
    for k in range(1, 33):
        if is_tree:
            cur, _, _, _, exp = step_g2(cur, sys_name)
            if exp:
                events.append(f"{label_prefix}:N:{delay+k}:{tree_forks(cur)}")
                break
            n_frames.append(sig_tree(cur))
        else:
            cur = step_ca(cur, rule_num)
            n_frames.append(sig_ca(cur))
    n_str = "".join(n_frames) if len(n_frames) == 32 else ""

    # P0, P1: 16 steps each
    p_strs = {}
    for p_idx, p_name in ((0, "P0"), (1, "P1")):
        if is_tree:
            pc = install_tree_probe(state, p_idx)
            if tree_forks(pc) >= N_MAX:
                events.append(f"{label_prefix}:{p_name}:{delay}:{tree_forks(pc)}")
                p_strs[p_name] = ""
                continue
        else:
            pc = flip_ca(state, p_idx)
        frames = []
        ok = True
        for k in range(1, 17):
            if is_tree:
                pc, _, _, _, exp = step_g2(pc, sys_name)
                if exp:
                    events.append(f"{label_prefix}:{p_name}:{delay+k}:{tree_forks(pc)}")
                    ok = False
                    break
                frames.append(sig_tree(pc))
            else:
                pc = step_ca(pc, rule_num)
                frames.append(sig_ca(pc))
        p_strs[p_name] = "".join(frames) if ok else ""

    status = "exploded_during_read" if events else "ok"
    return {
        "status": status,
        "state": state_to_str(state, is_tree),
        "N": n_str if status == "ok" else "",
        "P0": p_strs["P0"] if status == "ok" else "",
        "P1": p_strs["P1"] if status == "ok" else "",
        "events": ";".join(events),
    }


def main() -> None:
    inputs = json.loads((IN_DIR / "inputs.json").read_text(encoding="utf-8"))
    inputs_by_id = {it["id"]: it for it in inputs}
    # Preserve history column strictly as string (leading zeros!)
    with (IN_DIR / "cases.csv").open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    # 1. Verify input generation & 8-history consistency
    gen_failures: List[str] = []
    hist_failures: List[str] = []
    for it in inputs:
        iid = it["id"]
        sys_name = it["system"]
        seed = it["seed"]
        is_tree, rnum, clen = parse_system(sys_name)
        if is_tree:
            if seed >= 0:
                m = 6 if (0 <= seed <= 14 and int(iid[1:]) <= 17) else 12
                exp_t = gen_random_tree(m, seed)
                if tree_to_str(exp_t) != it["base"]:
                    gen_failures.append(f"{iid}:base_mismatch")
            base_t = parse_tree(it["base"])
            if it.get("histories"):
                exp_sites = select_three_sites_tree(base_t)
                if exp_sites != it["sites"]:
                    hist_failures.append(f"{iid}:sites_mismatch")
                for hk in HIST_KEYS:
                    ht = apply_history_tree(base_t, it["sites"], hk)
                    if tree_to_str(ht) != it["histories"][hk]:
                        hist_failures.append(f"{iid}:hist_{hk}_mismatch")
        else:
            exp_s = gen_random_ca(clen, seed)
            if exp_s != it["base"]:
                gen_failures.append(f"{iid}:base_mismatch")
            exp_sites = [0, clen // 3, (2 * clen) // 3]
            if exp_sites != it["sites"]:
                hist_failures.append(f"{iid}:sites_mismatch")
            for hk in HIST_KEYS:
                hs = it["base"]
                for idx, ch in enumerate(hk):
                    if ch == "1":
                        hs = flip_ca(hs, it["sites"][idx])
                if hs != it["histories"][hk]:
                    hist_failures.append(f"{iid}:hist_{hk}_mismatch")

    # Verify R110 and R30 share initial states for same length & seed
    ca_share_fail = 0
    for clen in (64, 128):
        for seed in range(15):
            s110 = next(it["base"] for it in inputs if it["system"] == f"R110_{clen}" and it["seed"] == seed)
            s30 = next(it["base"] for it in inputs if it["system"] == f"R30_{clen}" and it["seed"] == seed)
            if s110 != s30:
                ca_share_fail += 1
    print(f"Input checks: total={len(inputs)}, gen_failures={len(gen_failures)}, hist_failures={len(hist_failures)}, ca_share_fail={ca_share_fail}")

    # 2. Long runs (126 base trajectories) & base damage (126)
    long_records: List[dict] = []
    long_by_id: Dict[str, dict] = {}
    base_damage_records: List[dict] = []
    base_dmg_by_id: Dict[str, dict] = {}

    for it in inputs:
        iid = it["id"]
        sys_name = it["system"]
        is_tree, rnum, clen = parse_system(sys_name)
        cur = parse_tree(it["base"]) if is_tree else it["base"]
        states = [cur]
        sigs = [sig_tree(cur) if is_tree else sig_ca(cur)]
        inners = [0]
        changes = [0]
        seen = {cur: 0}
        repeat: Optional[List[int]] = None
        exploded_at: Optional[int] = 0 if (is_tree and tree_forks(cur) >= N_MAX) else None

        if exploded_at is None:
            for t in range(T_LONG):
                prev = cur
                if is_tree:
                    cur, inn, _, chg, exp = step_g2(cur, sys_name)
                    if exp:
                        exploded_at = t + 1
                else:
                    cur = step_ca(cur, rnum)
                    inn = 0
                    chg = 1 if cur != prev else 0
                t_next = t + 1
                states.append(cur)
                sigs.append(sig_tree(cur) if is_tree else sig_ca(cur))
                inners.append(inn)
                changes.append(chg)
                if exploded_at is None:
                    if repeat is None and cur in seen:
                        repeat = [seen[cur], t_next, t_next - seen[cur]]
                    elif cur not in seen:
                        seen[cur] = t_next
                if exploded_at is not None:
                    break

        cutoff_res = {}
        for h in CUTOFFS:
            if exploded_at is not None and exploded_at <= h:
                cutoff_res[str(h)] = {"classification": "runaway_explosion", "halves": None, "witness": [None, None]}
                continue
            late_chg = sum(changes[h - 127:h + 1])
            rep_in = (repeat is not None and repeat[1] <= h)
            if (rep_in and repeat[2] == 1) or late_chg == 0:
                cls = "frozen"
                cutoff_res[str(h)] = {"classification": cls, "halves": None, "witness": [None, None]}
            elif rep_in and 2 <= repeat[2] <= 16:
                cls = "short_cycle"
                cutoff_res[str(h)] = {"classification": cls, "halves": None, "witness": [None, None]}
            elif not is_tree:
                cls = "long_cycle" if (rep_in and repeat[2] > 16) else "unrepeated"
                cutoff_res[str(h)] = {"classification": cls, "halves": None, "witness": [None, None]}
            else:
                u1, u2 = h - 128, h - 64
                h1_in = sum(1 for x in inners[u1 + 1:u1 + 65] if x > 0)
                h2_in = sum(1 for x in inners[u2 + 1:u2 + 65] if x > 0)
                h1_sg = sum(1 for t in range(u1 + 1, u1 + 65) if sigs[t] != sigs[t - 1])
                h2_sg = sum(1 for t in range(u2 + 1, u2 + 65) if sigs[t] != sigs[t - 1])
                wits: List[Optional[List[int]]] = [None, None]
                for hi, u in enumerate((u1, u2)):
                    for t0 in range(u, u + 61):
                        cw, _, _, _, expw = step_g2(states[t0], sys_name, skip_inner_once=True)
                        if expw:
                            continue
                        fdiv = None
                        for k in range(1, 5):
                            if sig_tree(cw) != sigs[t0 + k]:
                                fdiv = t0 + k
                                break
                            if k < 4:
                                cw, _, _, _, expw = step_g2(cw, sys_name)
                                if expw:
                                    break
                        if fdiv is not None:
                            wits[hi] = [t0, fdiv]
                            break
                ok = (h1_in >= 8 and h2_in >= 8 and h1_sg >= 1 and h2_sg >= 1 and wits[0] is not None and wits[1] is not None)
                cutoff_res[str(h)] = {
                    "classification": "living_folded" if ok else "unresolved",
                    "halves": [[h1_in, h1_sg], [h2_in, h2_sg]],
                    "witness": wits,
                }

        # Track late fate for 512 living_folded
        late_fate = None
        if is_tree and cutoff_res["512"]["classification"] == "living_folded":
            if exploded_at is not None and exploded_at > 512:
                late_fate = {"event": "runaway_explosion", "t": exploded_at}
            elif repeat is not None and repeat[1] > 512 and repeat[2] <= 16:
                late_fate = {"event": "frozen" if repeat[2] == 1 else "short_cycle", "t": repeat[1], "period": repeat[2]}
            elif cutoff_res["2048"]["classification"] != "living_folded":
                late_fate = {"event": cutoff_res["2048"]["classification"], "t": None}

        rec = {
            "input_id": iid, "system": sys_name, "seed": it["seed"], "cohort": bool(it.get("cohort")),
            "exploded_at": exploded_at,
            "repeat": repeat,
            "cutoffs": cutoff_res,
            "late_fate_from_512": late_fate,
        }
        long_records.append(rec)
        long_by_id[iid] = rec

        # Base damage at t=384 for 256 steps
        if exploded_at is not None and exploded_at <= DMG_T:
            drec = {
                "input_id": iid, "system": sys_name, "cohort": bool(it.get("cohort")),
                "status": "exploded_before_damage", "target": None,
                "classes": {"64": "chaotic_blender_64", "128": "chaotic_blender_128", "256": "chaotic_blender_256"},
            }
        else:
            s384 = states[DMG_T]
            if is_tree:
                tgt = tree_base_target(s384)
                if tgt is None:
                    drec = {
                        "input_id": iid, "system": sys_name, "cohort": bool(it.get("cohort")),
                        "status": "no_target", "target": None,
                        "classes": {"64": "no_target", "128": "no_target", "256": "no_target"},
                    }
                else:
                    path, side, dep = tgt
                    _, pmap = gap_map(s384)
                    excl = {pmap[path], pmap[path + str(side)]}
                    dmg_init = normal_rotate(s384, path, side)
                    res_d = run_damage_curve(True, sys_name, states, sigs, dmg_init, excl, DMG_LEN_BASE)
                    drec = {
                        "input_id": iid, "system": sys_name, "cohort": bool(it.get("cohort")),
                        "status": "ok",
                        "target": [path, side, dep],
                        "exclude": sorted(excl),
                        "exploded_at": res_d["exploded_at"],
                        "repeat": res_d["repeat"],
                        "peak_16": res_d["peak_16"],
                        "first_equal": res_d["first_equal"],
                        "sig_dev_steps": res_d["sig_dev_steps"],
                        "spread_16": res_d["spreads"][16],
                        "spread_64": res_d["spreads"][64],
                        "spread_128": res_d["spreads"][128],
                        "spread_256": res_d["spreads"][256],
                        "outside_64": res_d["outsides"][64],
                        "outside_128": res_d["outsides"][128],
                        "outside_256": res_d["outsides"][256],
                        "classes": res_d["classes"],
                        "diffs": res_d["diffs"],
                        "denoms": res_d["denoms"],
                        "outsides": res_d["outsides"],
                    }
            else:
                site = clen // 2
                dmg_init = flip_ca(s384, site)
                res_d = run_damage_curve(False, sys_name, states, sigs, dmg_init, {site}, DMG_LEN_BASE)
                drec = {
                    "input_id": iid, "system": sys_name, "cohort": bool(it.get("cohort")),
                    "status": "ok",
                    "target": site,
                    "exclude": [site],
                    "exploded_at": res_d["exploded_at"],
                    "repeat": res_d["repeat"],
                    "peak_16": res_d["peak_16"],
                    "first_equal": res_d["first_equal"],
                    "sig_dev_steps": res_d["sig_dev_steps"],
                    "spread_16": res_d["spreads"][16],
                    "spread_64": res_d["spreads"][64],
                    "spread_128": res_d["spreads"][128],
                    "spread_256": res_d["spreads"][256],
                    "outside_64": res_d["outsides"][64],
                    "outside_128": res_d["outsides"][128],
                    "outside_256": res_d["outsides"][256],
                    "classes": res_d["classes"],
                    "diffs": res_d["diffs"],
                    "denoms": res_d["denoms"],
                    "outsides": res_d["outsides"],
                }
        base_damage_records.append(drec)
        base_dmg_by_id[iid] = drec

    print(f"Long + base damage completed: {len(long_records)} / {len(base_damage_records)}")

    # 3. 8-history clean (2880) and injured (720)
    # Precompute trajectories per (input_id, history)
    hist_traj: Dict[Tuple[str, str], dict] = {}
    clean_readings: Dict[Tuple[str, str, int], dict] = {}
    inj_readings: Dict[Tuple[str, str], dict] = {}
    inj_damage: Dict[Tuple[str, str], dict] = {}
    anomaly_events: List[dict] = []

    for it in inputs:
        if not it.get("histories"):
            continue
        iid = it["id"]
        sys_name = it["system"]
        is_tree, rnum, clen = parse_system(sys_name)
        init_six_paths = []
        if is_tree:
            for p, s in it["sites"]:
                init_six_paths.append(p)
                init_six_paths.append(p + str(s))

        for hk in HIST_KEYS:
            cur = parse_tree(it["histories"][hk]) if is_tree else it["histories"][hk]
            states = [cur]
            sigs = [sig_tree(cur) if is_tree else sig_ca(cur)]
            exploded_at = 0 if (is_tree and tree_forks(cur) >= N_MAX) else None
            if exploded_at is None:
                for t in range(1024):
                    if is_tree:
                        cur, _, _, _, exp = step_g2(cur, sys_name)
                        if exp:
                            exploded_at = t + 1
                    else:
                        cur = step_ca(cur, rnum)
                    states.append(cur)
                    sigs.append(sig_tree(cur) if is_tree else sig_ca(cur))
                    if exploded_at is not None:
                        break
            hist_traj[(iid, hk)] = {"states": states, "sigs": sigs, "exploded_at": exploded_at}

            # Clean readings at 128, 256, 512, 1024
            for d in CLEAN_DELAYS:
                if exploded_at is not None and exploded_at <= d:
                    st_str = state_to_str(states[exploded_at], is_tree) if is_tree else states[exploded_at]
                    ev = f"{iid}:{hk}:natural:{exploded_at}:{tree_forks(states[exploded_at]) if is_tree else clen}"
                    rd = {"status": "exploded_before_delay", "state": st_str, "N": "", "P0": "", "P1": "", "events": ev}
                    anomaly_events.append({"kind": "clean_exploded_before", "input_id": iid, "history": hk, "delay": d, "event": ev})
                else:
                    rd = read_three_channels(is_tree, sys_name, states[d], d, f"{iid}:{hk}")
                    if rd["status"] != "ok":
                        anomaly_events.append({"kind": "clean_exploded_during", "input_id": iid, "history": hk, "delay": d, "event": rd["events"]})
                clean_readings[(iid, hk, d)] = rd

            # Injured at t=384 -> read at 512
            if exploded_at is not None and exploded_at <= DMG_T:
                ev = f"{iid}:{hk}:natural:{exploded_at}:{tree_forks(states[exploded_at]) if is_tree else clen}"
                inj_readings[(iid, hk)] = {"status": "exploded_before_delay", "state": state_to_str(states[exploded_at], is_tree), "N": "", "P0": "", "P1": "", "events": ev}
                inj_damage[(iid, hk)] = {"status": "exploded_before_delay", "target": None, "classes": {"128": "chaotic_blender_128"}}
                anomaly_events.append({"kind": "injured_exploded_before", "input_id": iid, "history": hk, "event": ev})
                continue

            s384 = states[DMG_T]
            if is_tree:
                tgt = tree_injured_target(s384, init_six_paths)
                if tgt is None:
                    inj_readings[(iid, hk)] = {"status": "no_target", "state": "", "N": "", "P0": "", "P1": "", "events": f"{iid}:{hk}:no_target"}
                    inj_damage[(iid, hk)] = {"status": "no_target", "target": None, "classes": {"128": "no_target"}}
                    anomaly_events.append({"kind": "injured_no_target", "input_id": iid, "history": hk})
                    continue
                path, side, dep, md = tgt
                _, pmap = gap_map(s384)
                excl = {pmap[path], pmap[path + str(side)]}
                dmg_init = normal_rotate(s384, path, side)
                res_d = run_damage_curve(True, sys_name, states, sigs, dmg_init, excl, DMG_LEN_INJ)
                inj_damage[(iid, hk)] = {
                    "status": "ok", "target": [path, side, dep, md], "exclude": sorted(excl),
                    "exploded_at": res_d["exploded_at"], "repeat": res_d["repeat"],
                    "peak_16": res_d["peak_16"], "first_equal": res_d["first_equal"],
                    "sig_dev_steps": res_d["sig_dev_steps"],
                    "spread_16": res_d["spreads"][16], "spread_64": res_d["spreads"][64],
                    "spread_128": res_d["spreads"][128],
                    "outside_128": res_d["outsides"][128],
                    "classes": res_d["classes"],
                    "diffs": res_d["diffs"], "denoms": res_d["denoms"], "outsides": res_d["outsides"],
                }
            else:
                site = clen // 2
                dmg_init = flip_ca(s384, site)
                res_d = run_damage_curve(False, sys_name, states, sigs, dmg_init, {site}, DMG_LEN_INJ)
                inj_damage[(iid, hk)] = {
                    "status": "ok", "target": site, "exclude": [site],
                    "exploded_at": res_d["exploded_at"], "repeat": res_d["repeat"],
                    "peak_16": res_d["peak_16"], "first_equal": res_d["first_equal"],
                    "sig_dev_steps": res_d["sig_dev_steps"],
                    "spread_16": res_d["spreads"][16], "spread_64": res_d["spreads"][64],
                    "spread_128": res_d["spreads"][128],
                    "outside_128": res_d["outsides"][128],
                    "classes": res_d["classes"],
                    "diffs": res_d["diffs"], "denoms": res_d["denoms"], "outsides": res_d["outsides"],
                }

            if res_d["exploded_at"] is not None:
                et = res_d["exploded_at"]
                ev = f"{iid}:{hk}:injured:{DMG_T + et}:{tree_forks(res_d['dmg_states'][et]) if is_tree else clen}"
                inj_readings[(iid, hk)] = {"status": "exploded_before_delay", "state": state_to_str(res_d["dmg_states"][et], is_tree), "N": "", "P0": "", "P1": "", "events": ev}
                anomaly_events.append({"kind": "injured_exploded_in_damage", "input_id": iid, "history": hk, "event": ev})
            else:
                s512_d = res_d["dmg_states"][DMG_LEN_INJ]
                rd = read_three_channels(is_tree, sys_name, s512_d, INJ_DELAY, f"{iid}:{hk}:inj")
                if rd["status"] != "ok":
                    anomaly_events.append({"kind": "injured_exploded_during_read", "input_id": iid, "history": hk, "event": rd["events"]})
                inj_readings[(iid, hk)] = rd

    # 4. Write readings.csv (3,600 rows strictly preserving cases.csv clean/injured columns)
    out_cols = ["input_id", "system", "task", "history", "delay", "duration", "status", "state", "N", "P0", "P1", "events"]
    readings_count = 0
    with (HERE / "readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols)
        w.writeheader()
        for c in cases:
            if c["task"] == "clean":
                rd = clean_readings[(c["input_id"], c["history"], int(c["delay"]))]
            elif c["task"] == "injured":
                rd = inj_readings[(c["input_id"], c["history"])]
            else:
                continue
            row = {
                "input_id": c["input_id"], "system": c["system"], "task": c["task"],
                "history": c["history"], "delay": c["delay"], "duration": c["duration"],
                "status": rd["status"], "state": rd["state"],
                "N": rd["N"], "P0": rd["P0"], "P1": rd["P1"], "events": rd["events"],
            }
            w.writerow(row)
            readings_count += 1
    print(f"readings.csv written: {readings_count} rows, anomaly_events={len(anomaly_events)}")

    # 5. Group-level 8-history metrics (90 groups)
    group_metrics: List[dict] = []

    def calc_channel_stats(seqs: List[str]) -> dict:
        d8 = len(set(seqs))
        dists = [hamming(seqs[i], seqs[j]) for i, j in PAIRS_28]
        return {
            "distinct_8": d8,
            "log2_distinct": math.log2(d8),
            "pair_sum": sum(dists),
            "pair_mean": sum(dists) / 28.0,
            "nonzero_pairs": sum(1 for x in dists if x > 0),
        }

    for it in inputs:
        if not it.get("histories"):
            continue
        iid = it["id"]
        sys_name = it["system"]
        clean_by_d = {}
        for d in CLEAN_DELAYS:
            rds = [clean_readings[(iid, hk, d)] for hk in HIST_KEYS]
            if any(r["status"] != "ok" for r in rds):
                clean_by_d[str(d)] = {"complete": False, "state_distinct": len({r["state"] for r in rds if r["state"]})}
                continue
            p0s = [r["P0"] for r in rds]
            p1s = [r["P1"] for r in rds]
            ns = [r["N"] for r in rds]
            js = [p0s[i] + p1s[i] for i in range(8)]
            c_vals = [interaction_c(p0s[i], p1s[i], p0s[j], p1s[j]) for i, j in PAIRS_28]
            clean_by_d[str(d)] = {
                "complete": True,
                "state_distinct": len({r["state"] for r in rds}),
                "N": calc_channel_stats(ns),
                "P0": calc_channel_stats(p0s),
                "P1": calc_channel_stats(p1s),
                "J": calc_channel_stats(js),
                "C_nonzero_pairs": sum(1 for x in c_vals if x > 0),
                "C_sum": sum(c_vals),
                "C_mean": sum(c_vals) / 28.0,
            }

        # Injured metrics & identity matching against clean@512
        irds = [inj_readings[(iid, hk)] for hk in HIST_KEYS]
        crds512 = [clean_readings[(iid, hk, 512)] for hk in HIST_KEYS]
        id_dmg = [inj_damage[(iid, hk)] for hk in HIST_KEYS]
        dmg_classes = [x["classes"]["128"] for x in id_dmg]

        if any(r["status"] != "ok" for r in irds) or any(r["status"] != "ok" for r in crds512):
            inj_m = {"complete": False, "dmg_classes_128": dmg_classes}
        else:
            inj_channels = {}
            for ch_name in ("N", "P0", "P1", "J"):
                if ch_name == "J":
                    c_seqs = [crds512[i]["P0"] + crds512[i]["P1"] for i in range(8)]
                    i_seqs = [irds[i]["P0"] + irds[i]["P1"] for i in range(8)]
                else:
                    c_seqs = [crds512[i][ch_name] for i in range(8)]
                    i_seqs = [irds[i][ch_name] for i in range(8)]

                # Clean self-identifiability
                clean_unique = 0
                for i in range(8):
                    ds = [hamming(c_seqs[i], c_seqs[j]) for j in range(8)]
                    mn = min(ds)
                    nb = [j for j in range(8) if ds[j] == mn]
                    if nb == [i]:
                        clean_unique += 1

                strict_hits = 0
                shared_hits = 0.0
                exact_same = 0
                matches = []
                for i in range(8):
                    ds = [hamming(i_seqs[i], c_seqs[j]) for j in range(8)]
                    mn = min(ds)
                    nb = [j for j in range(8) if ds[j] == mn]
                    matches.append(nb)
                    if i_seqs[i] == c_seqs[i]:
                        exact_same += 1
                    if nb == [i]:
                        strict_hits += 1
                        shared_hits += 1.0
                    elif i in nb:
                        shared_hits += 1.0 / len(nb)

                d_clean = len(set(c_seqs))
                d_inj = len(set(i_seqs))
                all_healed = all(c == "self_healed_128" for c in dmg_classes)
                any_healed = any(c == "self_healed_128" for c in dmg_classes)
                inj_channels[ch_name] = {
                    "clean_distinct": d_clean,
                    "damaged_distinct": d_inj,
                    "clean_unique_ident": clean_unique,
                    "strict_hits": strict_hits,
                    "shared_hits": shared_hits,
                    "exact_same": exact_same,
                    "nearest_neighbors": matches,
                    "amnesic_self_heal": (all_healed and d_inj == 1),
                    "pre_already_single": (d_clean == 1),
                    "mixed_collapsed_single": (any_healed and not all_healed and d_inj == 1),
                    "new_collapse_to_single": (d_clean > 1 and d_inj == 1),
                }
            inj_m = {
                "complete": True,
                "damaged_state_distinct": len({r["state"] for r in irds}),
                "dmg_classes_128": dmg_classes,
                "channels": inj_channels,
            }

        group_metrics.append({
            "input_id": iid, "system": sys_name, "seed": it["seed"],
            "clean": clean_by_d,
            "injured": inj_m,
            "damage_128": {
                hk: {k: v for k, v in inj_damage[(iid, hk)].items() if k not in ("diffs", "denoms", "outsides")}
                for hk in HIST_KEYS
            },
        })

    # 6. Build 6-system summary table, comparisons & verdicts
    sys_order = ("G2a", "G2b", "R110_64", "R110_128", "R30_64", "R30_128")
    sys_summary: Dict[str, dict] = {}
    cohort_metrics: Dict[str, dict] = {}

    for sn in sys_order:
        is_tree, _, _ = parse_system(sn)
        l_all = [r for r in long_records if r["system"] == sn]
        l_coh = [r for r in l_all if r["cohort"]]
        d_coh = [base_dmg_by_id[r["input_id"]] for r in l_coh]
        gms = [g for g in group_metrics if g["system"] == sn]

        cls_2048 = Counter(r["cutoffs"]["2048"]["classification"] for r in l_all)
        cls_512 = Counter(r["cutoffs"]["512"]["classification"] for r in l_all)
        cls_384 = Counter(r["cutoffs"]["384"]["classification"] for r in l_all)
        exploded_any = sum(1 for r in l_all if r["exploded_at"] is not None)

        # Retention cohorts for trees
        ret_512 = ret_384 = None
        if is_tree:
            liv512 = [r for r in l_all if r["cutoffs"]["512"]["classification"] == "living_folded"]
            still512 = [r for r in liv512 if r["cutoffs"]["2048"]["classification"] == "living_folded"]
            loc64_512 = [r for r in liv512 if base_dmg_by_id[r["input_id"]]["classes"]["64"] == "true_localized_64"]
            loc64_to_256 = [r for r in loc64_512 if base_dmg_by_id[r["input_id"]]["classes"]["256"] == "true_localized_256"]
            ret_512 = {
                "n_512_living": len(liv512),
                "n_2048_still_living": len(still512),
                "retention_r": (len(still512) / len(liv512)) if liv512 else 0.0,
                "n_loc256": sum(1 for r in liv512 if base_dmg_by_id[r["input_id"]]["classes"]["256"] == "true_localized_256"),
                "n_loc64": len(loc64_512),
                "n_loc64_still_loc256": len(loc64_to_256),
            }
            liv384 = [r for r in l_all if r["cutoffs"]["384"]["classification"] == "living_folded"]
            still384 = [r for r in liv384 if r["cutoffs"]["2048"]["classification"] == "living_folded"]
            ret_384 = {
                "n_384_living": len(liv384),
                "n_2048_still_living": len(still384),
                "retention_r": (len(still384) / len(liv384)) if liv384 else 0.0,
                "n_loc256": sum(1 for r in liv384 if base_dmg_by_id[r["input_id"]]["classes"]["256"] == "true_localized_256"),
            }

        # Clean stats (zero-contribution for incomplete groups, denom 15)
        clean_stats = {}
        for d in ("128", "256", "512", "1024"):
            comp = [g["clean"][d] for g in gms if g["clean"][d]["complete"]]
            n_sum = sum(x["N"]["distinct_8"] for x in comp)
            j_sum = sum(x["J"]["distinct_8"] for x in comp)
            p0_sum = sum(x["P0"]["distinct_8"] for x in comp)
            p1_sum = sum(x["P1"]["distinct_8"] for x in comp)
            c_nz_sum = sum(x["C_nonzero_pairs"] for x in comp)
            # Markov E = prod(distinct_8 / 2) over all 15 groups (0 if any incomplete)
            if len(comp) == 15:
                e_n = 1.0
                e_j = 1.0
                for x in comp:
                    e_n *= x["N"]["distinct_8"] / 2.0
                    e_j *= x["J"]["distinct_8"] / 2.0
                p_n = min(1.0, 1.0 / e_n) if e_n > 0 else 1.0
                p_j = min(1.0, 1.0 / e_j) if e_j > 0 else 1.0
            else:
                e_n = e_j = 0.0
                p_n = p_j = 1.0
            clean_stats[d] = {
                "complete_groups": len(comp),
                "N_mean_distinct": n_sum / 15.0,
                "J_mean_distinct": j_sum / 15.0,
                "P0_mean_distinct": p0_sum / 15.0,
                "P1_mean_distinct": p1_sum / 15.0,
                "C_nonzero_mean": c_nz_sum / 15.0,
                "N_E": e_n, "N_p_upper": p_n,
                "J_E": e_j, "J_p_upper": p_j,
            }

        # Injured stats (denom 15 groups, 120 histories)
        comp_inj = [g["injured"] for g in gms if g["injured"]["complete"]]
        inj_stats = {"complete_groups": len(comp_inj)}
        for ch_name in ("N", "J"):
            c_d_sum = sum(x["channels"][ch_name]["clean_distinct"] for x in comp_inj)
            i_d_sum = sum(x["channels"][ch_name]["damaged_distinct"] for x in comp_inj)
            strict_sum = sum(x["channels"][ch_name]["strict_hits"] for x in comp_inj)
            shared_sum = sum(x["channels"][ch_name]["shared_hits"] for x in comp_inj)
            amnesic = sum(1 for x in comp_inj if x["channels"][ch_name]["amnesic_self_heal"])
            inj_stats[ch_name] = {
                "clean_mean_distinct": c_d_sum / 15.0,
                "damaged_mean_distinct": i_d_sum / 15.0,
                "strict_hits": strict_sum,
                "strict_rate": strict_sum / 120.0,
                "shared_hits": shared_sum,
                "shared_rate": shared_sum / 120.0,
                "amnesic_self_heal_groups": amnesic,
            }

        # Cohort 15 comparison metrics
        unrep_2048 = sum(1 for r in l_coh if r["repeat"] is None or r["repeat"][1] > 2048)
        alive_2048 = sum(
            1 for r in l_coh
            if r["exploded_at"] is None
            and r["cutoffs"]["2048"]["classification"] not in ("frozen", "short_cycle")
        )
        loc256_coh = sum(1 for d in d_coh if d["classes"]["256"] == "true_localized_256")
        loc_or_heal_256 = sum(1 for d in d_coh if d["classes"]["256"] in ("true_localized_256", "self_healed_256"))
        sp256_sum = sum(
            (d["spread_256"] if (d.get("status") == "ok" and d.get("spread_256") is not None) else 1.0)
            for d in d_coh
        )
        cohort_metrics[sn] = {
            "unrepeated_2048": unrep_2048 / 15.0,
            "not_frozen_short_exploded_2048": alive_2048 / 15.0,
            "loc_256": loc256_coh / 15.0,
            "loc_or_heal_256": loc_or_heal_256 / 15.0,
            "N_256": clean_stats["256"]["N_mean_distinct"],
            "J_256": clean_stats["256"]["J_mean_distinct"],
            "C_nz_256": clean_stats["256"]["C_nonzero_mean"],
            "N_512": clean_stats["512"]["N_mean_distinct"],
            "J_512": clean_stats["512"]["J_mean_distinct"],
            "C_nz_512": clean_stats["512"]["C_nonzero_mean"],
            "inj_N_distinct": inj_stats["N"]["damaged_mean_distinct"],
            "inj_J_distinct": inj_stats["J"]["damaged_mean_distinct"],
            "inj_N_strict": inj_stats["N"]["strict_rate"],
            "inj_J_strict": inj_stats["J"]["strict_rate"],
            "spread_256_low": sp256_sum / 15.0,
        }

        sys_summary[sn] = {
            "n_base": len(l_all),
            "exploded_any": exploded_any,
            "classes_384": dict(cls_384),
            "classes_512": dict(cls_512),
            "classes_2048": dict(cls_2048),
            "retention_512": ret_512,
            "retention_384": ret_384,
            "clean": clean_stats,
            "injured": inj_stats,
            "cohort_15": cohort_metrics[sn],
        }

    # Pairwise comparisons vs R110 & R30 (15 metrics)
    higher_keys = [
        "unrepeated_2048", "not_frozen_short_exploded_2048", "loc_256", "loc_or_heal_256",
        "N_256", "J_256", "C_nz_256", "N_512", "J_512", "C_nz_512",
        "inj_N_distinct", "inj_J_distinct", "inj_N_strict", "inj_J_strict",
    ]
    comparisons = {}
    for tree_s in ("G2a", "G2b"):
        comparisons[tree_s] = {}
        for ref_s in ("R110_64", "R110_128", "R30_64", "R30_128"):
            w = l = t = 0
            detail = {}
            for k in higher_keys:
                a, b = cohort_metrics[tree_s][k], cohort_metrics[ref_s][k]
                if abs(a - b) < 1e-12:
                    t += 1; res = "tie"
                elif a > b:
                    w += 1; res = "win"
                else:
                    l += 1; res = "loss"
                detail[k] = [a, b, res]
            # spread_256_low (lower is better)
            a, b = cohort_metrics[tree_s]["spread_256_low"], cohort_metrics[ref_s]["spread_256_low"]
            if abs(a - b) < 1e-12:
                t += 1; res = "tie"
            elif a < b:
                w += 1; res = "win"
            else:
                l += 1; res = "loss"
            detail["spread_256_low"] = [a, b, res]
            comparisons[tree_s][ref_s] = {"win": w, "loss": l, "tie": t, "detail": detail}

    # Verdicts (4 gates per tree + overall)
    alpha = 0.05 / 8.0
    verdicts: Dict[str, dict] = {}
    for tree_s in ("G2a", "G2b"):
        ss = sys_summary[tree_s]
        r512 = ss["retention_512"]
        # 1. Long-horizon
        if (
            ss["exploded_any"] == 0
            and r512["n_512_living"] > 0
            and r512["retention_r"] == 1.0
            and r512["n_loc256"] >= 1
            and r512["n_loc64_still_loc256"] == r512["n_loc64"]
        ):
            v1 = "PASS"
        elif (
            r512["n_512_living"] == 0
            or r512["retention_r"] < 0.8
            or ss["exploded_any"] > 0
            or (r512["n_loc64"] > 0 and r512["n_loc64_still_loc256"] == 0)
        ):
            v1 = "FAIL"
        else:
            v1 = "PARTIAL"

        # 2. Multi-bit
        c256, c512 = ss["clean"]["256"], ss["clean"]["512"]
        sig_all = (
            c256["N_p_upper"] <= alpha and c256["J_p_upper"] <= alpha
            and c512["N_p_upper"] <= alpha and c512["J_p_upper"] <= alpha
        )
        ge4_all = (
            c256["N_mean_distinct"] >= 4 and c256["J_mean_distinct"] >= 4
            and c512["N_mean_distinct"] >= 4 and c512["J_mean_distinct"] >= 4
        )
        any_gt2_both = (
            (c256["N_mean_distinct"] > 2 and c512["N_mean_distinct"] > 2)
            or (c256["J_mean_distinct"] > 2 and c512["J_mean_distinct"] > 2)
        )
        v2 = "PASS" if (sig_all and ge4_all) else ("PARTIAL" if any_gt2_both else "FAIL")

        # 3. Memory retention
        in_n, in_j = ss["injured"]["N"], ss["injured"]["J"]
        if (
            in_n["damaged_mean_distinct"] >= 4 and in_j["damaged_mean_distinct"] >= 4
            and in_n["damaged_mean_distinct"] >= 0.9 * in_n["clean_mean_distinct"]
            and in_j["damaged_mean_distinct"] >= 0.9 * in_j["clean_mean_distinct"]
            and in_n["strict_rate"] >= 0.75 and in_j["strict_rate"] >= 0.75
            and in_n["amnesic_self_heal_groups"] == 0 and in_j["amnesic_self_heal_groups"] == 0
        ):
            v3 = "PASS"
        elif (
            (in_n["strict_rate"] <= 1 / 8 and in_j["strict_rate"] <= 1 / 8)
            or (in_n["damaged_mean_distinct"] <= 2 and in_j["damaged_mean_distinct"] <= 2)
        ):
            v3 = "FAIL"
        else:
            v3 = "PARTIAL"

        # 4. Benchmark vs R110
        c64 = comparisons[tree_s]["R110_64"]
        c128 = comparisons[tree_s]["R110_128"]
        if c64["win"] > c64["loss"] and c128["win"] > c128["loss"]:
            v4 = "PASS"
        elif c64["win"] < c64["loss"] and c128["win"] < c128["loss"]:
            v4 = "FAIL"
        else:
            v4 = "PARTIAL"

        verdicts[tree_s] = {"long": v1, "multibit": v2, "memory": v3, "vs_R110": v4}

    overall = {}
    for gk in ("long", "multibit", "memory", "vs_R110"):
        a, b = verdicts["G2a"][gk], verdicts["G2b"][gk]
        overall[gk] = "PASS" if (a == "PASS" and b == "PASS") else ("FAIL" if (a == "FAIL" and b == "FAIL") else "PARTIAL")
    verdicts["overall"] = overall

    # Special tracking for a30
    a30_d = base_dmg_by_id["a30"]
    a30_report = {
        "input_id": "a30",
        "long_2048": long_by_id["a30"]["cutoffs"]["2048"]["classification"],
        "repeat": long_by_id["a30"]["repeat"],
        "target": a30_d.get("target"),
        "spread_16": a30_d.get("spread_16"),
        "spread_64": a30_d.get("spread_64"),
        "spread_128": a30_d.get("spread_128"),
        "spread_256": a30_d.get("spread_256"),
        "outside_256": a30_d.get("outside_256"),
        "classes": a30_d.get("classes"),
        "slow_blender_exposed": (a30_d.get("spread_256") is not None and a30_d["spread_256"] > 0.5),
    }

    summary = {
        "input_verification": {
            "total": len(inputs),
            "gen_failures": gen_failures,
            "hist_failures": hist_failures,
            "ca_share_fail": ca_share_fail,
        },
        "readings_rows": readings_count,
        "anomaly_count": len(anomaly_events),
        "systems": sys_summary,
        "a30": a30_report,
        "comparisons": comparisons,
        "verdicts": verdicts,
    }
    (HERE / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    diagnostics = {
        "six_systems": sys_summary,
        "verdicts": verdicts,
        "comparisons": comparisons,
        "long_runs": long_records,
        "base_damage": base_damage_records,
        "eight_history_groups": group_metrics,
        "anomalies": anomaly_events,
    }
    (HERE / "diagnostics.json").write_text(
        json.dumps(diagnostics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print("\n=== VERDICTS ===")
    for k, v in verdicts.items():
        print(f"  {k}: {v}")
    print("\n=== a30 ===")
    print(f"  {a30_report}")
    print("\n=== COMPARISONS ===")
    for ts in ("G2a", "G2b"):
        for rs in ("R110_64", "R110_128", "R30_64", "R30_128"):
            cc = comparisons[ts][rs]
            print(f"  {ts} vs {rs}: win={cc['win']}, loss={cc['loss']}, tie={cc['tie']}")
    print("\nDone.")


if __name__ == "__main__":
    main()
