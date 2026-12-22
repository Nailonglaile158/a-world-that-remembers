#!/usr/bin/env python3
"""Independent blind-review simulator for atom/round6 (G2a & G2b).

Implemented solely from DESIGN.md, REVIEW.md, inputs.json, and cases.csv
using only the Python standard library.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

HERE = Path(__file__).resolve().parent
N_MAX = 128
T_MAX = 512
LATE_START = 384
SNAPSHOT_STEPS = {0, 16, 32, 64, 128, 256, 384, 400, 448, 512}
DELAYS = (32, 128, 256)
K_NODE = (None, None)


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


def sig_tree(t) -> str:
    if t is None:
        return "00"
    return ("1" if t[0] is not None else "0") + ("1" if t[1] is not None else "0")


def is_K(t) -> bool:
    return t is not None and t[0] is None and t[1] is None


def is_single_branch(t) -> bool:
    return t is not None and ((t[0] is None) != (t[1] is None))


def step_g2(
    t,
    rule: str,
    variant: str,
    skip_inner_once: bool = False,
) -> Tuple[object, int, int, int, int, int, int, int, bool]:
    """Advance G2a/G2b one composite step.

    Returns (new_tree, inner, outer, birth_in, death_in, birth_out, death_out, changed, exploded).
    """
    freeze = (variant == "freeze_inner") or skip_inner_once
    no_growth = variant == "no_growth"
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
        def phase2(node, path: str, p1, p2):
            """p1 = parent of node, p2 = grandparent of node.
            If node is parent of a K, then for K:
              parent = node, grandparent = p1, great-grandparent = p2.
            """
            nonlocal birth_in, death_in, birth_out, death_out
            if node is None:
                return None
            # Check absorption: node is parent of K
            if is_single_branch(node) and is_single_branch(p1) and (not need_gp or is_single_branch(p2)):
                if is_K(node[0]) or is_K(node[1]):
                    if freeze and path != "":
                        return (phase2(node[0], path + "0", node, p1), phase2(node[1], path + "1", node, p1))
                    if path == "":
                        death_out += 1
                    else:
                        death_in += 1
                    return K_NODE
            if is_K(node):
                if freeze and path != "":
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
    else:
        t2 = t1

    inner = rot_in + birth_in + death_in
    outer = rot_out + birth_out + death_out
    m2, _, _, _, _ = tree_stats(t2)
    exploded = m2 >= N_MAX
    if exploded:
        return t2, inner, outer, birth_in, death_in, birth_out, death_out, (1 if t2 != t else 0), True

    if variant == "flatten":
        t2 = K_NODE

    return t2, inner, outer, birth_in, death_in, birth_out, death_out, (1 if t2 != t else 0), False


def normal_rotate(t, path: str, side: int):
    if path == "":
        l, r = t
        if side == 0:
            return (l[0], (l[1], r))
        return ((l, r[0]), r[1])
    if path[0] == "0":
        return (normal_rotate(t[0], path[1:], side), t[1])
    return (t[0], normal_rotate(t[1], path[1:], side))


def damage_target(t) -> Optional[Tuple[str, int, int]]:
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


def map_diff(mo: dict, md: dict, exclude: Optional[Set[int]] = None) -> Tuple[int, int]:
    if exclude:
        o = {k: v for k, v in mo.items() if k not in exclude}
        d = {k: v for k, v in md.items() if k not in exclude}
    else:
        o, d = mo, md
    denom = max(len(o), len(d))
    same = sum(1 for k, v in o.items() if d.get(k) == v)
    return denom - same, denom


def hamming(s1: str, s2: str) -> int:
    return sum(1 for a, b in zip(s1, s2) if a != b)


def interaction_c(a0: str, a1: str, b0: str, b1: str) -> int:
    return sum(
        (int(x0) ^ int(x1)) ^ (int(y0) ^ int(y1))
        for x0, x1, y0, y1 in zip(a0, a1, b0, b1)
    )


def xor_mask(a0: str, a1: str, b0: str, b1: str) -> str:
    return "".join(
        "1" if ((int(x0) ^ int(x1)) ^ (int(y0) ^ int(y1))) else "0"
        for x0, x1, y0, y1 in zip(a0, a1, b0, b1)
    )


def install_probe(t, probe: int):
    # P0(T) = (K, T), P1(T) = (T, K)
    return (K_NODE, t) if probe == 0 else (t, K_NODE)


def run_probe_pair(rule: str, variant: str, ta, tb, duration: int, skip_inner: bool = False) -> dict:
    ra0 = install_probe(ta, 0)
    ra1 = install_probe(ta, 1)
    rb0 = install_probe(tb, 0)
    rb1 = install_probe(tb, 1)
    if any(tree_stats(x)[0] >= N_MAX for x in (ra0, ra1, rb0, rb1)):
        return {
            "status": "exploded_during_read",
            "a0": "", "a1": "", "b0": "", "b1": "",
            "D0": 0, "D1": 0, "C": 0,
        }
    assert sig_tree(ra0) == sig_tree(rb0)
    assert sig_tree(ra1) == sig_tree(rb1)

    seqs = {}
    for label, init_t in (("a0", ra0), ("a1", ra1), ("b0", rb0), ("b1", rb1)):
        cur = init_t
        frames = []
        for _ in range(duration):
            cur, _, _, _, _, _, _, _, exp = step_g2(cur, rule, variant, skip_inner_once=skip_inner)
            if exp:
                return {
                    "status": "exploded_during_read",
                    "a0": "", "a1": "", "b0": "", "b1": "",
                    "D0": 0, "D1": 0, "C": 0,
                }
            frames.append(sig_tree(cur))
        seqs[label] = "".join(frames)

    return {
        "status": "ok",
        "a0": seqs["a0"], "a1": seqs["a1"], "b0": seqs["b0"], "b1": seqs["b1"],
        "D0": hamming(seqs["a0"], seqs["b0"]),
        "D1": hamming(seqs["a1"], seqs["b1"]),
        "C": interaction_c(seqs["a0"], seqs["a1"], seqs["b0"], seqs["b1"]),
    }


def main() -> None:
    inputs = json.loads((HERE / "inputs.json").read_text(encoding="utf-8"))
    inputs_by_id = {it["id"]: it for it in inputs}
    with (HERE / "cases.csv").open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    # 1. Verify all 66 edits
    edit_fail = []
    for it in inputs:
        ta = parse_tree(it["a"])
        tb = parse_tree(it["b"])
        p, sd = it["edit"]
        if normal_rotate(ta, p, sd) != tb:
            edit_fail.append(it["id"])
    print(f"Inputs checked: {len(inputs)}, edit failures: {len(edit_fail)}")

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
            raw = parse_tree(item[branch])
            _, _, raw_edges, _, _ = tree_stats(raw)
            cur = K_NODE if variant == "flatten" else raw
            init_m, _, cur_edges, _, _ = tree_stats(cur)
            proj_loss = raw_edges - cur_edges

            states = [cur]
            sizes = [init_m]
            sigs = [sig_tree(cur)]
            inners = [0]
            outers = [0]
            b_ins = [0]
            d_ins = [0]
            b_outs = [0]
            d_outs = [0]
            changes = [0]
            seen = {cur: 0}
            repeat: Optional[List[int]] = None
            exploded = init_m >= N_MAX
            term_t = 0

            def emit_row(t: int, st, inn, out, bi, di, bo, do, chg, sg, force_snap=False):
                mm, nn, ne, md, dep = tree_stats(st)
                snap = tree_to_str(st) if (force_snap or t in SNAPSHOT_STEPS) else ""
                traj_w.writerow([
                    iid, rule, variant, branch, t,
                    mm, nn, ne, md, dep, 2 * mm + 1,
                    inn, out, 0, bi, di, bo, do,
                    chg, sg, snap,
                ])

            emit_row(0, cur, 0, 0, 0, 0, 0, 0, 0, sigs[0], force_snap=exploded)

            if exploded:
                exploded_at[(iid, rule, variant, branch)] = 0
            else:
                for t in range(T_MAX):
                    cur, inn, out, bi, di, bo, do, chg, exp = step_g2(cur, rule, variant)
                    t_next = t + 1
                    mm, _, _, _, _ = tree_stats(cur)
                    sg = sig_tree(cur)
                    states.append(cur)
                    sizes.append(mm)
                    sigs.append(sg)
                    inners.append(inn)
                    outers.append(out)
                    b_ins.append(bi)
                    d_ins.append(di)
                    b_outs.append(bo)
                    d_outs.append(do)
                    changes.append(chg)
                    term_t = t_next

                    if not exp:
                        if repeat is None and cur in seen:
                            repeat = [seen[cur], t_next, t_next - seen[cur]]
                        elif cur not in seen:
                            seen[cur] = t_next
                        if t_next in DELAYS:
                            delay_states[(iid, rule, variant, branch, t_next)] = cur
                    else:
                        exploded = True
                        exploded_at[(iid, rule, variant, branch)] = t_next

                    emit_row(t_next, cur, inn, out, bi, di, bo, do, chg, sg, force_snap=exp)
                    if exp:
                        break

            init_sz, peak_sz, final_sz = sizes[0], max(sizes), sizes[-1]
            witnesses: List[Optional[List[int]]] = [None, None]
            late_min = late_max = late_up = late_down = late_changed = None
            h1 = h2 = None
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
                h1 = [h1_inner, h1_sig, 0]
                h2 = [h2_inner, h2_sig, 0]

                if late_changed == 0 or (repeat is not None and repeat[2] == 1):
                    cls = "frozen"
                elif repeat is not None and 2 <= repeat[2] <= 16:
                    cls = "short_cycle"
                else:
                    for hi, (lo, hi_end) in enumerate(((384, 444), (448, 508))):
                        for t0 in range(lo, hi_end + 1):
                            cur_w, _, _, _, _, _, _, _, exp_w = step_g2(
                                states[t0], rule, variant, skip_inner_once=True
                            )
                            if exp_w:
                                continue
                            fdiv = None
                            for k in range(1, 5):
                                if sig_tree(cur_w) != sigs[t0 + k]:
                                    fdiv = t0 + k
                                    break
                                if k < 4:
                                    cur_w, _, _, _, _, _, _, _, exp_w = step_g2(cur_w, rule, variant)
                                    if exp_w:
                                        break
                            if fdiv is not None:
                                witnesses[hi] = [t0, fdiv]
                                break

                    ok_living = (
                        h1_inner >= 8 and h2_inner >= 8
                        and h1_sig >= 1 and h2_sig >= 1
                        and witnesses[0] is not None and witnesses[1] is not None
                    )
                    cls = "living_folded" if ok_living else "unresolved"

                    h1_up = any(sizes[t] > sizes[t - 1] for t in range(385, 449))
                    h1_dn = any(sizes[t] < sizes[t - 1] for t in range(385, 449))
                    h2_up = any(sizes[t] > sizes[t - 1] for t in range(449, 513))
                    h2_dn = any(sizes[t] < sizes[t - 1] for t in range(449, 513))
                    s_first = sum(sizes[385:417])
                    s_last = sum(sizes[481:513])
                    self_reg = (
                        (2 * peak_sz >= 3 * init_sz)
                        and (final_sz > init_sz)
                        and h1_up and h1_dn and h2_up and h2_dn
                        and (late_max <= 2 * late_min)
                        and (5 * abs(s_last - s_first) <= s_first)
                    )

            summary_runs.append({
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
                "repeat": repeat,
                "classification": cls,
                "self_regulated_growth": self_reg,
                "half1": h1, "half2": h2,
                "witnesses": witnesses,
            })
            if cls == "living_folded":
                living_states[(iid, rule, variant, branch)] = (states, sigs)

    traj_f.close()
    print(f"Runs completed: {len(summary_runs)}")

    # 2. Evaluate 792 cases + sham controls + post-hoc readout blocks
    readings_cols = [
        "case_id", "input_id", "rule", "variant", "delay", "duration",
        "status", "a0", "a1", "b0", "b1", "D0", "D1", "C",
        "sham_D0", "sham_D1", "sham_C",
        "removed_a", "removed_b", "added_edges", "added_nodes", "added_forks", "added_leaves",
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
                "added_edges": 4, "added_nodes": 4, "added_forks": 2, "added_leaves": 2,
            })
            readings_rows.append(row)
            sham_skipped += 1
            continue

        ta = delay_states[(iid, rule, variant, "a", delay)]
        tb = delay_states[(iid, rule, variant, "b", delay)]
        res = run_probe_pair(rule, variant, ta, tb, dur)

        raw_a = parse_tree(item["a"])
        sh = K_NODE if variant == "flatten" else raw_a
        sh_exp = tree_stats(sh)[0] >= N_MAX
        if not sh_exp:
            for _ in range(delay):
                sh, _, _, _, _, _, _, _, exp = step_g2(sh, rule, variant)
                if exp:
                    sh_exp = True
                    break

        if sh_exp or res["status"] != "ok":
            sham_d0 = sham_d1 = sham_c = ""
            sham_skipped += 1
        else:
            sham = run_probe_pair(rule, variant, ta, sh, dur)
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
            "removed_a": 0, "removed_b": 0,
            "added_edges": 4, "added_nodes": 4, "added_forks": 2, "added_leaves": 2,
        })
        readings_rows.append(row)

        if res["status"] == "ok" and res["C"] > 0:
            blk = run_probe_pair(rule, variant, ta, tb, dur, skip_inner=True)
            if blk["status"] == "ok":
                m_o = xor_mask(res["a0"], res["a1"], res["b0"], res["b1"])
                m_b = xor_mask(blk["a0"], blk["a1"], blk["b0"], blk["b1"])
                readout_blocks.append({
                    "case_id": c["case_id"], "input_id": iid, "rule": rule,
                    "variant": variant, "delay": delay,
                    "orig_C": res["C"], "blocked_C": blk["C"],
                    "block_kill_C": (blk["C"] == 0),
                    "block_chg_C": (blk["C"] != res["C"]),
                    "mask_diff_bits": hamming(m_o, m_b),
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

    # 3. Damage tests for all living_folded trajectories
    damage_results: List[dict] = []
    for (iid, rule, variant, branch), (states, sigs) in sorted(living_states.items()):
        s384 = states[384]
        tgt = damage_target(s384)
        if tgt is None:
            damage_results.append({
                "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
                "target": None, "subclass": "no_target",
            })
            continue
        path, side, dep = tgt
        _, pmap = gap_map(s384)
        exclude = {pmap[path], pmap[path + ("0" if side == 0 else "1")]}
        cur = normal_rotate(s384, path, side)

        seen_d = {cur: 0}
        dmg_repeat: Optional[List[int]] = None
        dmg_exploded = False
        diffs: List[Optional[int]] = []
        denoms: List[Optional[int]] = []
        ratios: List[Optional[float]] = []
        outsides: List[Optional[int]] = []
        sig_dev_steps = 0
        first_remerge: Optional[int] = None

        for d in range(129):
            if d > 0:
                cur, _, _, _, _, _, _, _, exp = step_g2(cur, rule, variant)
                if exp:
                    dmg_exploded = True
                else:
                    if dmg_repeat is None and cur in seen_d:
                        dmg_repeat = [seen_d[cur], d, d - seen_d[cur]]
                    elif cur not in seen_d:
                        seen_d[cur] = d
                if sig_tree(cur) != sigs[384 + d]:
                    sig_dev_steps += 1
            if dmg_exploded:
                diffs.append(None)
                denoms.append(None)
                ratios.append(None)
                outsides.append(None)
                break
            orig_s = states[384 + d]
            if d > 0 and first_remerge is None and cur == orig_s:
                first_remerge = d
            mo, _ = gap_map(orig_s)
            md, _ = gap_map(cur)
            df, dn = map_diff(mo, md)
            odf, _ = map_diff(mo, md, exclude=exclude)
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
        any_out_1_16 = any((x is not None and x > 0) for x in outsides[1:17])

        # Exact classification order from DESIGN.md
        if dmg_exploded or (d64 is not None and m64 is not None and d64 * 2 > m64):
            subclass = "chaotic_blender"
        elif (d64 == 0 and peak16 == 0) or (d64 is not None and d64 > 0 and out64 == 0):
            subclass = "true_dead_island"
        elif collapsed:
            subclass = "collapsed"
        elif d64 == 0 and peak16 is not None and peak16 > 0:
            subclass = "self_healed"
        elif d64 is not None and m64 is not None and d64 > 0 and d64 * 100 <= 35 * m64 and out64 is not None and out64 > 0:
            subclass = "true_localized_64"
        else:
            subclass = "intermediate"

        damage_results.append({
            "input_id": iid, "rule": rule, "variant": variant, "branch": branch,
            "target": [path, side, dep],
            "diff_16": d16, "denom_16": m16, "spread_16": r16,
            "diff_64": d64, "denom_64": m64, "spread_64": r64,
            "outside_affected_64": out64,
            "peak_16": peak16,
            "any_outside_1_16": any_out_1_16,
            "first_remerge": first_remerge,
            "damage_repeat": dmg_repeat,
            "exploded": dmg_exploded,
            "collapsed": collapsed,
            "subclass": subclass,
            "sig_dev_steps": sig_dev_steps,
            "diffs": diffs, "denoms": denoms, "outsides": outsides,
        })

    # Aggregate stats & gates
    stats_by_rvd: Dict[str, dict] = {}
    hit_map: Dict[Tuple[str, str, int, str], bool] = {}
    for r in readings_rows:
        rvd = f"{r['rule']}/{r['variant']}/{r['delay']}"
        s = stats_by_rvd.setdefault(rvd, {
            "total": 0, "ok": 0, "D0_hits": 0, "D1_hits": 0, "C_hits": 0, "C_sum": 0,
        })
        s["total"] += 1
        if r["status"] == "ok":
            s["ok"] += 1
        if r["D0"] > 0: s["D0_hits"] += 1
        if r["D1"] > 0: s["D1_hits"] += 1
        if r["C"] > 0: s["C_hits"] += 1
        s["C_sum"] += r["C"]
        hit_map[(r["rule"], r["variant"], int(r["delay"]), r["input_id"])] = (r["C"] > 0)

    gates = {}
    for rule in ("G2a", "G2b"):
        a_main = [r for r in summary_runs if r["rule"] == rule and r["variant"] == "main" and r["branch"] == "a"]
        srg_ids = {r["input_id"] for r in a_main if r["self_regulated_growth"]}
        liv_ids = {r["input_id"] for r in a_main if r["classification"] == "living_folded"}
        loc_ids = {d["input_id"] for d in damage_results if d["rule"] == rule and d["variant"] == "main" and d["branch"] == "a" and d["subclass"] == "true_localized_64"}
        heal_ids = {d["input_id"] for d in damage_results if d["rule"] == rule and d["variant"] == "main" and d["branch"] == "a" and d["subclass"] == "self_healed"}
        c128_ids = {r["input_id"] for r in a_main if hit_map[(rule, "main", 128, r["input_id"])]}
        c256_ids = {r["input_id"] for r in a_main if hit_map[(rule, "main", 256, r["input_id"])]}
        both_c = c128_ids & c256_ids
        g1_ok = all(
            stats_by_rvd[f"{rule}/main/{d}"]["C_hits"] > stats_by_rvd[f"{rule}/freeze_inner/{d}"]["C_hits"]
            and stats_by_rvd[f"{rule}/main/{d}"]["C_hits"] > stats_by_rvd[f"{rule}/flatten/{d}"]["C_hits"]
            for d in (128, 256)
        )
        gates[rule] = {
            "gate1_C_beats_freeze_and_flat": g1_ok,
            "gate2_srg_count": len(srg_ids),
            "gate3_living_count": len(liv_ids),
            "gate4_true_localized_64_count": len(loc_ids),
            "self_healed_count": len(heal_ids),
            "joint_late_strict": sorted(both_c & srg_ids & liv_ids & loc_ids),
            "joint_late_healed": sorted(both_c & srg_ids & liv_ids & heal_ids),
            "joint_late": sorted(both_c & srg_ids & liv_ids & (loc_ids | heal_ids)),
        }

    summary = {
        "inputs_count": len(inputs),
        "edit_failures": edit_fail,
        "sham_failures": sham_failures,
        "sham_skipped": sham_skipped,
        "runs_count": len(summary_runs),
        "cases_count": len(readings_rows),
        "stats_by_rule_variant_delay": stats_by_rvd,
        "gates": gates,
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

    print("\nGates:")
    for rule, g in gates.items():
        print(f"  {rule}: {g}")

    print("\nDone.")


if __name__ == "__main__":
    main()
