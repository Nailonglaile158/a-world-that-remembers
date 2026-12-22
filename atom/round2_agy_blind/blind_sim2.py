#!/usr/bin/env python3
"""Independent blind-review simulator for atom/round2.

Implemented solely from DESIGN.md, REVIEW.md, inputs.json, and cases.csv
using only the Python standard library.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

HERE = Path(__file__).resolve().parent
N = 64
T_MAX = 512
LATE_START = 384  # frames 384..512 (129 frames, 128 transitions)
SNAPSHOT_STEPS = {0, 16, 64, 128, 256, 512}
WINDOW = (0, 1, 8, 7)
WINDOW_SET = frozenset(WINDOW)


def canon_edge(u: int, v: int) -> Tuple[int, int]:
    return (u, v) if u < v else (v, u)


def build_brick_graph() -> Tuple[List[Tuple[int, int, int]], List[Tuple[int, int]], List[Tuple[int, int]]]:
    """Return (nbrs_rvl, edges, valid_shifts).

    nbrs_rvl[i] = (R, V, L) neighbor indices for site i.
    """
    nbrs_rvl: List[Tuple[int, int, int]] = []
    edge_set: Set[Tuple[int, int]] = set()
    for y in range(8):
        for x in range(8):
            i = 8 * y + x
            r = 8 * y + ((x + 1) % 8)
            if (x + y) % 2 == 0:
                v = 8 * ((y + 1) % 8) + x
            else:
                v = 8 * ((y - 1) % 8) + x
            l = 8 * y + ((x - 1) % 8)
            nbrs_rvl.append((r, v, l))
            edge_set.add(canon_edge(i, r))
            edge_set.add(canon_edge(i, v))
            edge_set.add(canon_edge(i, l))
    edges = sorted(edge_set)
    shifts = [
        (dx, dy)
        for dx in range(8)
        for dy in range(8)
        if (dx, dy) != (0, 0) and (dx + dy) % 2 == 0
    ]
    return nbrs_rvl, edges, shifts


NBRS_RVL, ALL_EDGES, VALID_SHIFTS = build_brick_graph()
NBRS_LVR = [(l, v, r) for (r, v, l) in NBRS_RVL]
NBRS_SET = [frozenset(t) for t in NBRS_RVL]

# Precompute shift maps for rigid translation checks
SHIFT_NODE_MAP: Dict[Tuple[int, int], List[int]] = {}
SHIFT_EDGE_MAP: Dict[Tuple[int, int], Dict[Tuple[int, int], Tuple[int, int]]] = {}
for dx, dy in VALID_SHIFTS:
    nmap = [0] * N
    for y in range(8):
        for x in range(8):
            nmap[8 * y + x] = 8 * ((y + dy) % 8) + ((x + dx) % 8)
    SHIFT_NODE_MAP[(dx, dy)] = nmap
    SHIFT_EDGE_MAP[(dx, dy)] = {
        (u, v): canon_edge(nmap[u], nmap[v]) for (u, v) in ALL_EDGES
    }


def make_adj_from_bonds(bonds: FrozenSet[Tuple[int, int]]) -> List[List[int]]:
    adj: List[List[int]] = [[] for _ in range(N)]
    for u, v in bonds:
        adj[u].append(v)
        adj[v].append(u)
    return adj


def degrees_from_bonds(bonds: FrozenSet[Tuple[int, int]]) -> List[int]:
    deg = [0] * N
    for u, v in bonds:
        deg[u] += 1
        deg[v] += 1
    return deg


def step_chem(
    bits: List[int],
    bonds: FrozenSet[Tuple[int, int]],
    rule: str,
    variant: str,
    ban_cross_w: bool = False,
    ban_core: bool = False,
    ban_catalyzed: bool = False,
    track_unique_cat: bool = False,
) -> Tuple[List[int], FrozenSet[Tuple[int, int]], int, int, int, int, List[Tuple[int, int]]]:
    """Advance chemistry one synchronous step.

    Returns (new_bits, new_bonds, swaps, formed, broken, catalysis, unique_cat_edges).
    """
    adj = make_adj_from_bonds(bonds)
    deg = [len(a) for a in adj]

    def c2_support_edges(i: int, j: int) -> List[Tuple[int, int]]:
        neigh_union = NBRS_SET[i] | NBRS_SET[j]
        found: List[Tuple[int, int]] = []
        for u, v in bonds:
            if u == i or u == j or v == i or v == j:
                continue
            if (u in neigh_union or v in neigh_union) and (bits[u] == 1 or bits[v] == 1):
                found.append((u, v))
        return found

    # Proposal phase: each donor (bits[i]==1) picks first eligible in R, V, L
    proposals: Dict[int, Tuple[int, bool, List[Tuple[int, int]]]] = {}  # donor -> (acceptor, used_cat, sup_edges)
    proposed_by: Dict[int, List[int]] = {}
    for i in range(N):
        if bits[i] != 1:
            continue
        for j in NBRS_RVL[i]:
            if bits[j] != 0:
                continue
            if variant == "freeze_core" and (deg[i] >= 2 or deg[j] >= 2):
                continue
            if ban_core and (deg[i] >= 2 or deg[j] >= 2):
                continue
            if ban_cross_w and ((i in WINDOW_SET) != (j in WINDOW_SET)):
                continue
            e = canon_edge(i, j)
            in_bond = e in bonds
            used_cat = False
            sup_edges: List[Tuple[int, int]] = []
            eligible = False
            if rule == "C1":
                if not in_bond:
                    eligible = True
                else:
                    ones = 0
                    for u in adj[i]:
                        if u != j and bits[u] == 1:
                            ones += 1
                    for v in adj[j]:
                        if v != i and bits[v] == 1:
                            ones += 1
                    eligible = (ones == 1)
            elif rule == "C2":
                if in_bond or (deg[i] == 0 and deg[j] == 0):
                    eligible = True
                else:
                    sup_edges = c2_support_edges(i, j)
                    if sup_edges:
                        eligible = True
                        used_cat = True
            else:
                raise ValueError(f"Unknown rule: {rule}")

            if ban_catalyzed and used_cat:
                continue
            if eligible:
                proposals[i] = (j, used_cat, sup_edges)
                proposed_by.setdefault(j, []).append(i)
                break  # donor only proposes to its first eligible R, V, L

    # Acceptance phase: each acceptor picks first proposer in L, V, R
    new_bits = list(bits)
    swaps = 0
    catalysis = 0
    unique_cat_edges: List[Tuple[int, int]] = []
    for j, proposers in proposed_by.items():
        pset = set(proposers)
        chosen = None
        for cand in NBRS_LVR[j]:
            if cand in pset:
                chosen = cand
                break
        if chosen is not None:
            new_bits[chosen] = 0
            new_bits[j] = 1
            swaps += 1
            _, used_cat, sup_edges = proposals[chosen]
            if used_cat:
                catalysis += 1
                if track_unique_cat and len(sup_edges) == 1:
                    unique_cat_edges.append(sup_edges[0])

    # Bond update phase (reads old bits and old bonds)
    if variant == "no_bond":
        new_bonds: FrozenSet[Tuple[int, int]] = frozenset()
    else:
        nb: Set[Tuple[int, int]] = set()
        for e in ALL_EDGES:
            u, v = e
            bu, bv = bits[u], bits[v]
            if bu == 0 and bv == 0:
                continue
            if rule == "C1":
                if bu != bv:
                    nb.add(e)
                elif e in bonds:
                    nb.add(e)
            else:  # C2
                if bu == 1 and bv == 1:
                    nb.add(e)
                elif e in bonds:
                    nb.add(e)
        new_bonds = frozenset(nb)

    formed = len(new_bonds - bonds)
    broken = len(bonds - new_bonds)
    return new_bits, new_bonds, swaps, formed, broken, catalysis, unique_cat_edges


def cluster_stats(bonds: FrozenSet[Tuple[int, int]]) -> Tuple[int, str]:
    """Return (largest_cluster_size, hist_str)."""
    adj = make_adj_from_bonds(bonds)
    seen = [False] * N
    sizes: List[int] = []
    for i in range(N):
        if not seen[i]:
            stack = [i]
            seen[i] = True
            sz = 0
            while stack:
                u = stack.pop()
                sz += 1
                for v in adj[u]:
                    if not seen[v]:
                        seen[v] = True
                        stack.append(v)
            sizes.append(sz)
    cnt = Counter(sizes)
    hist_str = " ".join(f"{sz}:{cnt[sz]}" for sz in sorted(cnt))
    return max(sizes), hist_str


def format_edges(bonds: FrozenSet[Tuple[int, int]]) -> str:
    if not bonds:
        return ""
    return " ".join(f"{u}-{v}" for u, v in sorted(bonds))


def format_bits(bits: Sequence[int]) -> str:
    return "".join("1" if b else "0" for b in bits)


def read_window(bits: Sequence[int], bonds: FrozenSet[Tuple[int, int]]) -> str:
    out = []
    for node in WINDOW:
        out.append("1" if bits[node] else "0")
        for nb in NBRS_RVL[node]:
            out.append("1" if canon_edge(node, nb) in bonds else "0")
    return "".join(out)


def reset_window(bits: Sequence[int], bonds: FrozenSet[Tuple[int, int]]) -> Tuple[List[int], FrozenSet[Tuple[int, int]], int, int]:
    nbits = list(bits)
    rem_ones = 0
    for node in WINDOW:
        if nbits[node] == 1:
            rem_ones += 1
            nbits[node] = 0
    nbonds = set()
    rem_bonds = 0
    for e in bonds:
        if e[0] in WINDOW_SET or e[1] in WINDOW_SET:
            rem_bonds += 1
        else:
            nbonds.add(e)
    return nbits, frozenset(nbonds), rem_ones, rem_bonds


def hamming(s1: str, s2: str) -> int:
    return sum(1 for a, b in zip(s1, s2) if a != b)


def interaction_c(a0: str, a1: str, b0: str, b1: str) -> int:
    return sum(
        (int(x0) ^ int(x1)) ^ (int(y0) ^ int(y1))
        for x0, x1, y0, y1 in zip(a0, a1, b0, b1)
    )


def interaction_c_state(a0: str, a1: str, b0: str, b1: str) -> int:
    return interaction_c(a0[::4], a1[::4], b0[::4], b1[::4])


def check_input_perturbation(item: dict) -> bool:
    a = item["a"]
    b = item["b"]
    if len(a) != 64 or len(b) != 64:
        return False
    if a.count("1") != item["k"] or b.count("1") != item["k"]:
        return False
    if item["bonds"] != []:
        return False
    # Find smallest i with a[i] != a[R(i)], else V(i)
    target = None
    for i in range(N):
        r = NBRS_RVL[i][0]
        if a[i] != a[r]:
            target = (i, r)
            break
    if target is None:
        for i in range(N):
            v = NBRS_RVL[i][1]
            if a[i] != a[v]:
                target = (i, v)
                break
    if target is None:
        return False
    if list(target) != item["swap"]:
        return False
    al = list(a)
    u, v = target
    al[u], al[v] = al[v], al[u]
    return "".join(al) == b


def run_probe_pair(
    rule: str,
    variant: str,
    sa_bits: List[int],
    sa_bonds: FrozenSet[Tuple[int, int]],
    sb_bits: List[int],
    sb_bonds: FrozenSet[Tuple[int, int]],
    duration: int,
    ban_cross_w: bool = False,
    ban_core: bool = False,
    ban_catalyzed: bool = False,
) -> dict:
    ra_bits, ra_bonds, a_rem_ones, a_rem_bonds = reset_window(sa_bits, sa_bonds)
    rb_bits, rb_bonds, b_rem_ones, b_rem_bonds = reset_window(sb_bits, sb_bonds)
    seqs: Dict[str, str] = {}
    for label, (bb, bn) in (("a", (ra_bits, ra_bonds)), ("b", (rb_bits, rb_bonds))):
        for probe in (0, 1):
            cur_b = list(bb)
            cur_e = bn
            if probe == 1:
                cur_b[0] = 1
            frames = []
            for _ in range(duration):
                cur_b, cur_e, _, _, _, _, _ = step_chem(
                    cur_b, cur_e, rule, variant,
                    ban_cross_w=ban_cross_w,
                    ban_core=ban_core,
                    ban_catalyzed=ban_catalyzed,
                )
                frames.append(read_window(cur_b, cur_e))
            seqs[f"{label}{probe}"] = "".join(frames)
    d0 = hamming(seqs["a0"], seqs["b0"])
    d1 = hamming(seqs["a1"], seqs["b1"])
    c = interaction_c(seqs["a0"], seqs["a1"], seqs["b0"], seqs["b1"])
    cs = interaction_c_state(seqs["a0"], seqs["a1"], seqs["b0"], seqs["b1"])
    return {
        "a0": seqs["a0"],
        "a1": seqs["a1"],
        "b0": seqs["b0"],
        "b1": seqs["b1"],
        "D0": d0,
        "D1": d1,
        "C": c,
        "C_state": cs,
        "a_removed_ones": a_rem_ones,
        "a_removed_bonds": a_rem_bonds,
        "b_removed_ones": b_rem_ones,
        "b_removed_bonds": b_rem_bonds,
        "probe0_added": 0,
        "probe1_added": 1,
    }


def classify_late(
    bits_hist: List[List[int]],
    bonds_hist: List[FrozenSet[Tuple[int, int]]],
) -> Tuple[str, object]:
    """Classify trajectory based on frames t=384..512 (indices 384..512)."""
    start = LATE_START
    end = T_MAX
    # 1. Static check
    is_static = all(
        bits_hist[t] == bits_hist[start] and bonds_hist[t] == bonds_hist[start]
        for t in range(start + 1, end + 1)
    )
    if is_static:
        if bonds_hist[start]:
            return "dead_crystal", None
        return "static_unbonded", None

    # 2. Rigid shift check (128 transitions all same non-zero shift preserving brick parity)
    for dx, dy in VALID_SHIFTS:
        nmap = SHIFT_NODE_MAP[(dx, dy)]
        emap = SHIFT_EDGE_MAP[(dx, dy)]
        ok = True
        for t in range(start, end):
            pb, pe = bits_hist[t], bonds_hist[t]
            cb, ce = bits_hist[t + 1], bonds_hist[t + 1]
            # Check bits
            if any(cb[nmap[i]] != pb[i] for i in range(N)):
                ok = False
                break
            # Check bonds
            shifted_pe = frozenset(emap[e] for e in pe)
            if ce != shifted_pe:
                ok = False
                break
        if ok:
            return "rigid_pattern", [dx, dy]

    # 3. Live core check: window start t0 in 384..496, 17 frames [t0..t0+16]
    for t0 in range(start, end - 16 + 1):
        # Count bit flips for each node over [t0..t0+16]
        flips = [0] * N
        for t in range(t0, t0 + 16):
            pb, cb = bits_hist[t], bits_hist[t + 1]
            for i in range(N):
                if pb[i] != cb[i]:
                    flips[i] += 1
        # Bonds retained in ALL 17 frames
        common_bonds = set(bonds_hist[t0])
        for t in range(t0 + 1, t0 + 17):
            common_bonds &= bonds_hist[t]
            if not common_bonds:
                break
        if not common_bonds:
            continue
        adj_common: Dict[int, List[int]] = {}
        for u, v in common_bonds:
            adj_common.setdefault(u, []).append(v)
            adj_common.setdefault(v, []).append(u)
        # Lexicographically smallest [t0, c, n1, n2]
        for c in range(N):
            if flips[c] < 2:
                continue
            nbrs = sorted(adj_common.get(c, ()))
            if len(nbrs) >= 2:
                return "live_core", [t0, c, nbrs[0], nbrs[1]]

    return "other", None


def main() -> None:
    inputs = json.loads((HERE / "inputs.json").read_text(encoding="utf-8"))
    inputs_by_id = {it["id"]: it for it in inputs}
    with (HERE / "cases.csv").open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    # 1. Verify all 33 input perturbation relations
    input_failures = [it["id"] for it in inputs if not check_input_perturbation(it)]
    print(f"Inputs checked: {len(inputs)}, perturbation failures: {len(input_failures)}")

    # Unique (input_id, rule, variant) triples
    rv_keys: List[Tuple[str, str, str]] = []
    seen_rv: Set[Tuple[str, str, str]] = set()
    for c in cases:
        k = (c["input_id"], c["rule"], c["variant"])
        if k not in seen_rv:
            seen_rv.add(k)
            rv_keys.append(k)

    # Storage for probe lookups at delay=32,128,256
    delay_states: Dict[Tuple[str, str, str, str, int], Tuple[List[int], FrozenSet[Tuple[int, int]]]] = {}
    needed_delays = {32, 128, 256}

    traj_cols = [
        "input_id", "rule", "variant", "branch", "t",
        "atoms", "ones", "conserved", "bonds", "largest",
        "hist", "cores", "swaps", "formed", "broken", "catalysis",
        "snapshot", "bits", "edges",
    ]
    traj_f = (HERE / "blind_trajectory.csv").open("w", encoding="utf-8", newline="")
    traj_w = csv.writer(traj_f)
    traj_w.writerow(traj_cols)

    summary_runs: List[dict] = []
    conservation_failures = 0
    live_core_records: List[dict] = []
    c2_persistent_cat_records: List[dict] = []

    for input_id, rule, variant in rv_keys:
        item = inputs_by_id[input_id]
        k_expected = item["k"]

        for branch in ("a", "b"):
            cur_bits = [1 if ch == "1" else 0 for ch in item[branch]]
            cur_bonds: FrozenSet[Tuple[int, int]] = frozenset()

            bits_hist: List[List[int]] = [list(cur_bits)]
            bonds_hist: List[FrozenSet[Tuple[int, int]]] = [cur_bonds]

            seen_states: Dict[Tuple[Tuple[int, ...], FrozenSet[Tuple[int, int]]], int] = {
                (tuple(cur_bits), cur_bonds): 0
            }
            first_repeat: Optional[List[int]] = None
            late_seen_states: Set[Tuple[Tuple[int, ...], FrozenSet[Tuple[int, int]]]] = {
                (tuple(cur_bits), cur_bonds)
            }
            late_has_repeat = False
            late_seen_states = set()

            cum_swaps = 0
            cum_formed = 0
            cum_broken = 0
            cum_cat = 0
            late_cat = 0
            late_state_changes = 0
            late_bit_changes = 0
            late_core_bit_changes = 0
            peak_largest = 1

            # For C2 diagnostic: persistent bonds that are unique catalyst at >= 2 distinct times in late window
            late_common_bonds: Optional[Set[Tuple[int, int]]] = None
            late_unique_cat_times: Dict[Tuple[int, int], Set[int]] = {}

            def write_traj_row(t: int, b: List[int], e: FrozenSet[Tuple[int, int]],
                               sw: int, fm: int, br: int, ct: int) -> None:
                nonlocal conservation_failures, peak_largest
                ones = sum(b)
                deg = degrees_from_bonds(e)
                ok = (len(b) == N) and (ones == k_expected) and all(d <= 3 for d in deg)
                if not ok:
                    conservation_failures += 1
                largest, hist_str = cluster_stats(e)
                if largest > peak_largest:
                    peak_largest = largest
                cores = sum(1 for d in deg if d >= 2)
                snap = 1 if t in SNAPSHOT_STEPS else 0
                traj_w.writerow([
                    input_id, rule, variant, branch, t,
                    N, ones, 1 if ok else 0, len(e), largest,
                    hist_str, cores, sw, fm, br, ct,
                    snap,
                    format_bits(b) if snap else "",
                    format_edges(e) if snap else "",
                ])

            write_traj_row(0, cur_bits, cur_bonds, 0, 0, 0, 0)

            for t in range(T_MAX):
                prev_bits = cur_bits
                prev_bonds = cur_bonds
                prev_deg = degrees_from_bonds(prev_bonds) if t >= LATE_START else None

                if t == LATE_START:
                    late_seen_states = {(tuple(prev_bits), prev_bonds)}
                    late_common_bonds = set(prev_bonds)

                cur_bits, cur_bonds, sw, fm, br, ct, ucat_edges = step_chem(
                    prev_bits, prev_bonds, rule, variant,
                    track_unique_cat=(rule == "C2" and t >= LATE_START),
                )
                t_next = t + 1
                bits_hist.append(list(cur_bits))
                bonds_hist.append(cur_bonds)

                cum_swaps += sw
                cum_formed += fm
                cum_broken += br
                cum_cat += ct
                if t_next >= LATE_START + 1:
                    late_cat += ct
                    if cur_bits != prev_bits or cur_bonds != prev_bonds:
                        late_state_changes += 1
                    if cur_bits != prev_bits:
                        late_bit_changes += 1
                    if any(cur_bits[i] != prev_bits[i] and prev_deg[i] >= 2 for i in range(N)):
                        late_core_bit_changes += 1
                    late_common_bonds &= cur_bonds
                    for ue in ucat_edges:
                        late_unique_cat_times.setdefault(ue, set()).add(t)

                    lkey = (tuple(cur_bits), cur_bonds)
                    if lkey in late_seen_states:
                        late_has_repeat = True
                    else:
                        late_seen_states.add(lkey)

                key = (tuple(cur_bits), cur_bonds)
                if first_repeat is None and key in seen_states:
                    first_repeat = [seen_states[key], t_next, t_next - seen_states[key]]
                elif key not in seen_states:
                    seen_states[key] = t_next

                if t_next in needed_delays:
                    delay_states[(input_id, rule, variant, branch, t_next)] = (list(cur_bits), cur_bonds)

                write_traj_row(t_next, cur_bits, cur_bonds, sw, fm, br, ct)

            label, witness = classify_late(bits_hist, bonds_hist)
            final_largest, _ = cluster_stats(bonds_hist[-1])
            summary_runs.append({
                "input_id": input_id,
                "rule": rule,
                "variant": variant,
                "branch": branch,
                "k": k_expected,
                "repeat": first_repeat,
                "late_repeat": late_has_repeat,
                "late_state_changes": late_state_changes,
                "late_bit_changes": late_bit_changes,
                "late_core_bit_changes": late_core_bit_changes,
                "classification": label,
                "witness": witness,
                "cum_swaps": cum_swaps,
                "cum_formed": cum_formed,
                "cum_broken": cum_broken,
                "cum_catalysis": cum_cat,
                "late_catalysis": late_cat,
                "peak_largest": peak_largest,
                "final_bonds": len(bonds_hist[-1]),
                "final_largest": final_largest,
            })

            if label == "live_core":
                t0, c, n1, n2 = witness
                e1 = canon_edge(c, n1)
                e2 = canon_edge(c, n2)
                # Cut both witness bonds at t0 and evolve 16 steps
                cut_b = list(bits_hist[t0])
                cut_e = set(bonds_hist[t0])
                cut_e.discard(e1)
                cut_e.discard(e2)
                cut_ef = frozenset(cut_e)
                both_reappeared = False
                for _ in range(16):
                    cut_b, cut_ef, _, _, _, _, _ = step_chem(cut_b, cut_ef, rule, variant)
                    if e1 in cut_ef and e2 in cut_ef:
                        both_reappeared = True
                matches_control = (cut_b == bits_hist[t0 + 16]) and (cut_ef == bonds_hist[t0 + 16])
                live_core_records.append({
                    "input_id": input_id,
                    "rule": rule,
                    "variant": variant,
                    "branch": branch,
                    "witness": witness,
                    "both_reappeared_in_16": both_reappeared,
                    "matches_control_at_t0_plus_16": matches_control,
                })

            if rule == "C2" and late_common_bonds:
                qualifying = sorted(
                    f"{u}-{v}"
                    for (u, v) in late_common_bonds
                    if len(late_unique_cat_times.get((u, v), ())) >= 2
                )
                if qualifying:
                    c2_persistent_cat_records.append({
                        "input_id": input_id,
                        "variant": variant,
                        "branch": branch,
                        "count": len(qualifying),
                        "edges": qualifying,
                    })

    traj_f.close()
    print(f"Runs completed: {len(summary_runs)}, conservation failures: {conservation_failures}")

    # 2. Evaluate all 594 cases + sham controls
    readings_cols = [
        "case_id", "input_id", "rule", "variant", "delay", "duration",
        "a0", "a1", "b0", "b1", "D0", "D1", "C", "C_state",
        "sham_D0", "sham_D1", "sham_C",
        "atom_delta", "a_removed_ones", "a_removed_bonds",
        "b_removed_ones", "b_removed_bonds", "probe0_added", "probe1_added",
    ]
    readings_rows: List[dict] = []
    sham_failures = 0
    c_pos_diag: List[dict] = []

    for c in cases:
        iid = c["input_id"]
        rule = c["rule"]
        variant = c["variant"]
        delay = int(c["delay"])
        dur = int(c["duration"])

        sa_bits, sa_bonds = delay_states[(iid, rule, variant, "a", delay)]
        sb_bits, sb_bonds = delay_states[(iid, rule, variant, "b", delay)]

        res = run_probe_pair(rule, variant, sa_bits, sa_bonds, sb_bits, sb_bonds, dur)

        # Independent sham evolution of a from t=0 to delay
        sh_b = [1 if ch == "1" else 0 for ch in inputs_by_id[iid]["a"]]
        sh_e: FrozenSet[Tuple[int, int]] = frozenset()
        for _ in range(delay):
            sh_b, sh_e, _, _, _, _, _ = step_chem(sh_b, sh_e, rule, variant)
        sham = run_probe_pair(rule, variant, sa_bits, sa_bonds, sh_b, sh_e, dur)
        if sham["D0"] != 0 or sham["D1"] != 0 or sham["C"] != 0:
            sham_failures += 1

        row = dict(c)
        row.update({
            "a0": res["a0"], "a1": res["a1"], "b0": res["b0"], "b1": res["b1"],
            "D0": res["D0"], "D1": res["D1"], "C": res["C"], "C_state": res["C_state"],
            "sham_D0": sham["D0"], "sham_D1": sham["D1"], "sham_C": sham["C"],
            "atom_delta": 0,
            "a_removed_ones": res["a_removed_ones"],
            "a_removed_bonds": res["a_removed_bonds"],
            "b_removed_ones": res["b_removed_ones"],
            "b_removed_bonds": res["b_removed_bonds"],
            "probe0_added": 0,
            "probe1_added": 1,
        })
        readings_rows.append(row)

        # Post-hoc diagnostics for C > 0 cases
        if res["C"] > 0:
            r_nc = run_probe_pair(rule, variant, sa_bits, sa_bonds, sb_bits, sb_bonds, dur, ban_cross_w=True)
            r_ncore = run_probe_pair(rule, variant, sa_bits, sa_bonds, sb_bits, sb_bonds, dur, ban_core=True)
            r_ncat = run_probe_pair(rule, variant, sa_bits, sa_bonds, sb_bits, sb_bonds, dur, ban_catalyzed=True)

            # Target core-core heterovalent bond in reset copies
            branch_target = {}
            for br_label, (bb, bn) in (("a", (sa_bits, sa_bonds)), ("b", (sb_bits, sb_bonds))):
                rb, re, _, _ = reset_window(bb, bn)
                deg = degrees_from_bonds(re)
                target = None
                for u, v in sorted(re):
                    if deg[u] >= 2 and deg[v] >= 2 and rb[u] != rb[v]:
                        target = (u, v)
                        break
                if target is None:
                    branch_target[br_label] = {"target": None}
                else:
                    u, v = target
                    sb_sw = list(rb)
                    sb_sw[u], sb_sw[v] = sb_sw[v], sb_sw[u]
                    # Compare original reset vs swapped target under probe 0 and 1
                    cmp_res = {}
                    for pr in (0, 1):
                        o_b, o_e = list(rb), re
                        m_b, m_e = list(sb_sw), re
                        if pr == 1:
                            o_b[0] = 1
                            m_b[0] = 1
                        fo, fm = [], []
                        for _ in range(dur):
                            o_b, o_e, _, _, _, _, _ = step_chem(o_b, o_e, rule, variant)
                            m_b, m_e, _, _, _, _, _ = step_chem(m_b, m_e, rule, variant)
                            fo.append(read_window(o_b, o_e))
                            fm.append(read_window(m_b, m_e))
                        cmp_res[f"p{pr}_diff"] = hamming("".join(fo), "".join(fm))
                    branch_target[br_label] = {
                        "target": [u, v],
                        "p0_diff": cmp_res["p0_diff"],
                        "p1_diff": cmp_res["p1_diff"],
                    }

            c_pos_diag.append({
                "case_id": c["case_id"],
                "input_id": iid,
                "rule": rule,
                "variant": variant,
                "delay": delay,
                "base": {"D0": res["D0"], "D1": res["D1"], "C": res["C"]},
                "ban_cross_w": {"D0": r_nc["D0"], "D1": r_nc["D1"], "C": r_nc["C"]},
                "ban_core": {"D0": r_ncore["D0"], "D1": r_ncore["D1"], "C": r_ncore["C"]},
                "ban_catalyzed": {"D0": r_ncat["D0"], "D1": r_ncat["D1"], "C": r_ncat["C"]},
                "target_core_swap": branch_target,
            })

    print(f"Cases evaluated: {len(readings_rows)}, sham failures: {sham_failures}")

    with (HERE / "blind_readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=readings_cols)
        w.writeheader()
        w.writerows(readings_rows)

    # Aggregate stats per (rule, variant, delay) and paired win/loss vs ablations
    stats_by_rvd: Dict[str, dict] = {}
    hit_map: Dict[Tuple[str, str, int, str], bool] = {}
    for row in readings_rows:
        rvd = f"{row['rule']}/{row['variant']}/{row['delay']}"
        s = stats_by_rvd.setdefault(rvd, {
            "rule": row["rule"], "variant": row["variant"], "delay": int(row["delay"]),
            "total": 0, "D0_hits": 0, "D1_hits": 0, "C_hits": 0, "C_state_hits": 0,
            "D0_sum": 0, "D1_sum": 0, "C_sum": 0,
        })
        s["total"] += 1
        if row["D0"] > 0: s["D0_hits"] += 1
        if row["D1"] > 0: s["D1_hits"] += 1
        if row["C"] > 0: s["C_hits"] += 1
        if row["C_state"] > 0: s["C_state_hits"] += 1
        s["D0_sum"] += row["D0"]
        s["D1_sum"] += row["D1"]
        s["C_sum"] += row["C"]
        hit_map[(row["rule"], row["variant"], int(row["delay"]), row["input_id"])] = (row["C"] > 0)

    paired: Dict[str, dict] = {}
    for rule in ("C1", "C2"):
        for delay in (32, 128, 256):
            for abl in ("no_bond", "freeze_core"):
                gain = []
                loss = []
                for it in inputs:
                    iid = it["id"]
                    hm = hit_map[(rule, "main", delay, iid)]
                    ha = hit_map[(rule, abl, delay, iid)]
                    if hm and not ha:
                        gain.append(iid)
                    elif ha and not hm:
                        loss.append(iid)
                paired[f"{rule}/{delay}/vs_{abl}"] = {
                    "only_main": len(gain), "only_ablation": len(loss),
                    "only_main_ids": gain, "only_ablation_ids": loss,
                }

    summary = {
        "inputs_count": len(inputs),
        "input_perturbation_failures": input_failures,
        "conservation_failures": conservation_failures,
        "sham_failures": sham_failures,
        "runs_count": len(summary_runs),
        "cases_count": len(readings_rows),
        "stats_by_rule_variant_delay": stats_by_rvd,
        "paired_vs_ablations": paired,
        "runs": summary_runs,
    }
    (HERE / "blind_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    diagnostics = {
        "C_positive_count": len(c_pos_diag),
        "C_positive_interventions": c_pos_diag,
        "live_core_lesions": live_core_records,
        "C2_persistent_unique_catalysts": c2_persistent_cat_records,
    }
    (HERE / "blind_diagnostics.json").write_text(
        json.dumps(diagnostics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print("\nSummary by rule/variant/delay (D0_hits, D1_hits, C_hits, C_state_hits):")
    for k in sorted(stats_by_rvd):
        s = stats_by_rvd[k]
        print(f"  {k}: D0={s['D0_hits']}/33 (sum={s['D0_sum']}), D1={s['D1_hits']}/33 (sum={s['D1_sum']}), C={s['C_hits']}/33 (sum={s['C_sum']}), C_state={s['C_state_hits']}/33")

    print("\nNatural trajectory classifications (branch=a, /33):")
    cls_cnt: Dict[Tuple[str, str], Counter] = {}
    for r in summary_runs:
        if r["branch"] == "a":
            cls_cnt.setdefault((r["rule"], r["variant"]), Counter())[r["classification"]] += 1
    for (rule, var), cnt in sorted(cls_cnt.items()):
        print(f"  {rule}/{var}: {dict(cnt)}")

    print("\nDone.")


if __name__ == "__main__":
    main()
