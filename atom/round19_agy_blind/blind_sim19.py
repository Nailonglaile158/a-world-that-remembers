#!/usr/bin/env python3
"""
Independent blind recomputation for R19: Cross Voting & Omnidirectional Backscattering.
Implemented strictly from DESIGN.md, REVIEW.md, cases.csv, inputs.json using Python 3 stdlib only.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import time
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

S_PERIOD = 11
TAIL_LEN = 21  # frames 180..200 inclusive (20 transitions)
G4_SAMPLES = [0, 1, 2, 5, 10, 20, 50]
G3_PAIRS = [(0, 2), (0, 3), (1, 2), (1, 3)]


def popcount(x: int) -> int:
    return bin(x).count("1")


def make_geom(d: int):
    n = 2 * d
    h = (d + 1) // 2
    f = d // 2
    theta = d + 2
    vecs: List[Tuple[int, ...]] = []
    for i in range(d):
        v_pos = [0] * d
        v_pos[i] = 1
        v_neg = [0] * d
        v_neg[i] = -1
        vecs.append(tuple(v_pos))
        vecs.append(tuple(v_neg))
    origin = tuple(0 for _ in range(d))
    K = [origin] + vecs
    phys_bits_main = n + h * n + f
    phys_bits_bare = n
    # r=3 and r=2 port counts
    r3_ports = sum((2 ** j) * math.comb(d, j) * math.comb(3, j) for j in range(1, min(d, 3) + 1))
    r2_ports = 2 * d * (d + 1)
    shared_edges_per_cell = r3_ports // 2
    num_cells = S_PERIOD ** d
    total_edges = num_cells * shared_edges_per_cell
    return {
        "d": d,
        "n": n,
        "h": h,
        "f": f,
        "theta": theta,
        "vecs": vecs,
        "origin": origin,
        "K": K,
        "b_mask": (1 << n) - 1,
        "phys_bits_main": phys_bits_main,
        "phys_bits_bare": phys_bits_bare,
        "r3_ports": r3_ports,
        "r2_ports": r2_ports,
        "shared_edges_per_cell": shared_edges_per_cell,
        "num_cells": num_cells,
        "total_edges": total_edges,
        "parity_mask": ((1 << f) - 1) << (h * n),
    }


def make_codeword_table(geom: dict) -> Tuple[List[int], Dict[int, int]]:
    n = geom["n"]
    h = geom["h"]
    f = geom["f"]
    c_of_m = [0] * (1 << n)
    decode_exact: Dict[int, int] = {}
    for m in range(1 << n):
        g = 0
        for j in range(h):
            g |= m << (j * n)
        p = popcount(m) & 1
        if p:
            for j in range(f):
                g |= 1 << (h * n + j)
        c_of_m[m] = g
        decode_exact[g] = m
    return c_of_m, decode_exact


def make_rev_table(n: int) -> List[int]:
    rev = [0] * (1 << n)
    for m in range(1 << n):
        r = 0
        for c in range(n):
            if (m >> c) & 1:
                r |= 1 << (c ^ 1)
        rev[m] = r
    return rev


def norm_coord(coord: Tuple[int, ...]) -> Tuple[int, ...]:
    return tuple(x % S_PERIOD for x in coord)


def vec_add(a: Tuple[int, ...], b: Tuple[int, ...], periodic: bool) -> Tuple[int, ...]:
    if periodic:
        return tuple((x + y) % S_PERIOD for x, y in zip(a, b))
    return tuple(x + y for x, y in zip(a, b))


def vec_sub(a: Tuple[int, ...], b: Tuple[int, ...], periodic: bool) -> Tuple[int, ...]:
    if periodic:
        return tuple((x - y) % S_PERIOD for x, y in zip(a, b))
    return tuple(x - y for x, y in zip(a, b))


def vec_scale_add(base: Tuple[int, ...], v: Tuple[int, ...], s: int, periodic: bool) -> Tuple[int, ...]:
    if periodic:
        return tuple((x + s * y) % S_PERIOD for x, y in zip(base, v))
    return tuple(x + s * y for x, y in zip(base, v))


def manhattan_dist(a: Tuple[int, ...], b: Tuple[int, ...], periodic: bool) -> int:
    total = 0
    for x, y in zip(a, b):
        diff = abs(x - y)
        if periodic:
            total += min(diff, S_PERIOD - diff)
        else:
            total += diff
    return total


def encode_particles(
    particles: List[Tuple[Tuple[int, ...], int]],
    geom: dict,
    c_of_m: List[int],
    bare: bool,
    periodic: bool,
) -> Tuple[Dict[Tuple[int, ...], int], Dict[Tuple[int, ...], int]]:
    n = geom["n"]
    K = geom["K"]
    centers: Dict[Tuple[int, ...], int] = {}
    for p, c in particles:
        if periodic:
            p = tuple(x % S_PERIOD for x in p)
        else:
            p = tuple(p)
        centers[p] = centers.get(p, 0) | (1 << c)
    field: Dict[Tuple[int, ...], int] = {}
    for p, m in centers.items():
        if m == 0:
            continue
        for k in K:
            x = vec_add(p, k, periodic)
            field[x] = field.get(x, 0) | m
        if not bare:
            g = c_of_m[m]
            if g:
                field[p] = field.get(p, 0) | (g << n)
    # Remove any zero entries (none expected if m != 0)
    field = {x: v for x, v in field.items() if v != 0}
    return field, centers


def frame_hash(field: Dict[Tuple[int, ...], int], periodic: bool = False) -> str:
    if periodic:
        for coord in field:
            for x in coord:
                assert 0 <= x < S_PERIOD, f"Out-of-range periodic coord {coord} (S={S_PERIOD})"
    rows = [[*coord, val] for coord, val in sorted(field.items()) if val != 0]
    payload = json.dumps(rows, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def canonical_shift_key(field: Dict[Tuple[int, ...], int]) -> Tuple[Tuple[int, Tuple[int, ...]], ...]:
    if not field:
        return ()
    counts = Counter(field.values())
    # Choose least frequent nonzero cell integer; break ties by smallest integer
    target_val = min(counts.keys(), key=lambda v: (counts[v], v))
    anchors = [p for p, v in field.items() if v == target_val]
    best: Optional[Tuple[Tuple[int, Tuple[int, ...]], ...]] = None
    for anchor in anchors:
        shifted = tuple(
            sorted((v, vec_sub(p, anchor, True)) for p, v in field.items())
        )
        if best is None or shifted < best:
            best = shifted
    assert best is not None
    return best


def detect_drift(tail_fields: List[Dict[Tuple[int, ...], int]]) -> Tuple[bool, Optional[Tuple[int, ...]]]:
    """Check if tail_fields (length 21) drift by a fixed nonzero shift per step."""
    if len(tail_fields) < 2:
        return False, None
    f0 = tail_fields[0]
    if not f0:
        return False, None
    f1 = tail_fields[1]
    if len(f0) != len(f1):
        return False, None
    p0, v0 = sorted(f0.items())[0]
    candidates = sorted(p for p, v in f1.items() if v == v0)
    for p1 in candidates:
        delta = vec_sub(p1, p0, True)
        if all(x == 0 for x in delta):
            continue
        ok = True
        for i in range(len(tail_fields) - 1):
            fa = tail_fields[i]
            fb = tail_fields[i + 1]
            if len(fa) != len(fb):
                ok = False
                break
            for x, val in fa.items():
                if fb.get(vec_add(x, delta, True), 0) != val:
                    ok = False
                    break
            if not ok:
                break
        if ok:
            return True, delta
    return False, None


def count_close_same_channel(centers: Dict[Tuple[int, ...], int], n: int, periodic: bool) -> int:
    """Return number of same-channel center pairs with Manhattan dist < 5 (0 if none, >0 if close)."""
    by_ch: List[List[Tuple[int, ...]]] = [[] for _ in range(n)]
    for p, m in centers.items():
        for c in range(n):
            if (m >> c) & 1:
                by_ch[c].append(p)
    for c in range(n):
        pts = by_ch[c]
        if len(pts) < 2:
            continue
        for i in range(len(pts)):
            pi = pts[i]
            for j in range(i + 1, len(pts)):
                if manhattan_dist(pi, pts[j], periodic) < 5:
                    return 1
    return 0


def step_field(
    field: Dict[Tuple[int, ...], int],
    geom: dict,
    c_of_m: List[int],
    decode_exact: Dict[int, int],
    rev_table: List[int],
    bare: bool,
    periodic: bool,
):
    d = geom["d"]
    n = geom["n"]
    theta = geom["theta"]
    b_mask = geom["b_mask"]
    K = geom["K"]
    vecs = geom["vecs"]

    # Step 1: Collect votes for all points x that have at least one nonzero neighbor in x + K.
    # For each occupied y with B(y) != 0, y contributes to votes at x = y - k (same set as y + k).
    vote_lists: Dict[Tuple[int, ...], List[int]] = {}
    for y, val in field.items():
        b = val & b_mask
        if b == 0:
            continue
        for k in K:
            x = vec_sub(y, k, periodic)
            counts = vote_lists.get(x)
            if counts is None:
                counts = [0] * n
                vote_lists[x] = counts
            tb = b
            while tb:
                lsb = tb & -tb
                c = lsb.bit_length() - 1
                counts[c] += 1
                tb ^= lsb

    encounters = 0
    effective_scatter = 0
    fake_votes = 0
    emitted_count = 0
    next_centers: Dict[Tuple[int, ...], int] = {}

    for x, counts in vote_lists.items():
        q = 0
        for c in range(n):
            if counts[c] >= theta:
                q |= 1 << c
        if q == 0:
            continue
        if bare:
            a = q
        else:
            g = field.get(x, 0) >> n
            m_exact = decode_exact.get(g)
            if m_exact is not None:
                a = q & m_exact
            elif popcount(g ^ c_of_m[q]) < d:
                a = q
            else:
                a = 0
        fake_votes += popcount(q) - popcount(a)
        if a == 0:
            continue
        pop_a = popcount(a)
        emitted_count += pop_a
        if pop_a >= 2:
            encounters += 1
            f_mask = rev_table[a]
            if f_mask != a:
                effective_scatter += 1
        else:
            f_mask = a
        tf = f_mask
        while tf:
            lsb = tf & -tf
            c = lsb.bit_length() - 1
            p = vec_add(x, vecs[c], periodic)
            next_centers[p] = next_centers.get(p, 0) | lsb
            tf ^= lsb

    # Encode next field from next_centers
    next_field: Dict[Tuple[int, ...], int] = {}
    for p, m in next_centers.items():
        if m == 0:
            continue
        for k in K:
            x = vec_add(p, k, periodic)
            next_field[x] = next_field.get(x, 0) | m
        if not bare:
            g = c_of_m[m]
            if g:
                next_field[p] = next_field.get(p, 0) | (g << n)
    next_field = {x: v for x, v in next_field.items() if v != 0}

    return next_field, next_centers, encounters, effective_scatter, fake_votes, emitted_count


def xor_distance(a: Dict[Tuple[int, ...], int], b: Dict[Tuple[int, ...], int]) -> int:
    dist = 0
    for x, va in a.items():
        vb = b.get(x, 0)
        if va != vb:
            dist += popcount(va ^ vb)
    for x, vb in b.items():
        if x not in a:
            dist += popcount(vb)
    return dist


def field_stats(field: Dict[Tuple[int, ...], int], b_mask: int) -> Tuple[int, int, int]:
    """Return (dir_bits_popcount, active_channels_count, total_phys_bits_popcount)."""
    dir_bits = 0
    phys_bits = 0
    union_b = 0
    for v in field.values():
        b = v & b_mask
        dir_bits += popcount(b)
        union_b |= b
        phys_bits += popcount(v)
    return dir_bits, popcount(union_b), phys_bits


def field_mismatch_count(
    field: Dict[Tuple[int, ...], int],
    reenc: Dict[Tuple[int, ...], int],
) -> Tuple[int, int]:
    mismatch = 0
    union_keys = set(field.keys()) | set(reenc.keys())
    for x in union_keys:
        if field.get(x, 0) != reenc.get(x, 0):
            mismatch += 1
    return mismatch, len(union_keys)


def build_g3_particles(base_case_name: str, geom: dict) -> List[Tuple[Tuple[int, ...], int]]:
    # g3-<grp>-<spec>-<branch>
    parts = base_case_name.split("-")
    grp = int(parts[1])
    spec = int(parts[2])
    branch = parts[3]
    a, b = G3_PAIRS[grp]
    vecs = geom["vecs"]
    origin = geom["origin"]
    p_a = vec_sub(origin, vecs[a], True)
    p_b = vec_sub(origin, vecs[b], True)
    p_b_star = vec_scale_add(p_b, vecs[a], 3, True)
    particles: List[Tuple[Tuple[int, ...], int]] = []
    if branch == "empty":
        pass
    elif branch == "A":
        particles.append((p_a, a))
    elif branch == "B":
        particles.append((p_b, b))
    elif branch == "AB":
        particles.append((p_a, a))
        particles.append((p_b, b))
    elif branch == "star":
        particles.append((p_a, a))
        particles.append((p_b_star, b))
    else:
        raise ValueError(f"Unknown G3 branch: {branch}")
    if spec == 1:
        p_spec = [0] * geom["d"]
        p_spec[0] = 5
        p_spec[1] = 5
        particles.append((tuple(p_spec), a ^ 1))
    return particles


def build_g4_field(
    base_case_name: str,
    geom: dict,
    c_of_m: List[int],
    bare: bool,
) -> Tuple[Dict[Tuple[int, ...], int], List[Tuple[Tuple[int, ...], int]]]:
    d = geom["d"]
    n = geom["n"]
    K = geom["K"]
    vecs = geom["vecs"]
    origin = geom["origin"]
    v0 = vecs[0]
    neg_v0 = vec_sub(origin, v0, True)

    if base_case_name in ("dense-base", "dense-hit"):
        particles = [(norm_coord(vecs[c]), 0) for c in range(n)]
        field, _ = encode_particles(particles, geom, c_of_m, bare, True)
        if base_case_name == "dense-hit":
            bit_idx = 0 if bare else n
            pos = norm_coord(origin)
            field[pos] = field.get(pos, 0) ^ (1 << bit_idx)
            if field[pos] == 0:
                del field[pos]
        return field, particles

    # g4-<loc>-<suffix>
    parts = base_case_name.split("-")
    loc = parts[1]
    suffix = parts[2]
    K_mod = [norm_coord(k) for k in K]
    if loc == "vacuum":
        particles = []
        flip_sites = [(nk, 0) for nk in K_mod]
    elif loc == "moving":
        particles = [(norm_coord(origin), 0)]
        flip_sites = [(nk, 0) for nk in K_mod]
    elif loc == "near":
        particles = [(vec_sub(origin, vecs[0], True), 0), (vec_sub(origin, vecs[2], True), 2)]
        excluded = {vec_add(neg_v0, k, True) for k in K}
        ordered = [nk for nk in K_mod if nk not in excluded]
        ordered.append(vec_scale_add(origin, v0, 2, True))
        flip_sites = [(pos, 0) for pos in ordered]
    elif loc == "guard":
        if bare:
            raise ValueError("bare-g4-guard does not exist")
        particles = [(vec_sub(origin, vecs[0], True), 0), (vec_sub(origin, vecs[2], True), 2)]
        flip_sites = [(neg_v0, n + j) for j in range(4)]
    else:
        raise ValueError(f"Unknown G4 loc: {loc}")

    field, _ = encode_particles(particles, geom, c_of_m, bare, True)
    if suffix != "base":
        k_num = int(suffix)
        for pos, bit_idx in flip_sites[:k_num]:
            pos = norm_coord(pos)
            field[pos] = field.get(pos, 0) ^ (1 << bit_idx)
            if field[pos] == 0:
                del field[pos]
    return field, particles


def main():
    t0 = time.time()
    base_dir = Path("/Users/wang/Documents/ai语言推进/atom/round19_agy_blind")
    in_dir = base_dir / "input"
    with open(in_dir / "inputs.json", "r", encoding="utf-8") as f:
        inputs = json.load(f)
    with open(in_dir / "cases.csv", "r", encoding="utf-8") as f:
        case_rows = list(csv.DictReader(f))

    frame_lines: List[str] = []
    # Store run results keyed by (dim, bare, base_case_name)
    runs: Dict[Tuple[str, bool, str], dict] = {}
    # Store G4 full trajectories for d_H calculation
    g4_trajs: Dict[Tuple[str, bool, str], List[Dict[Tuple[int, ...], int]]] = {}
    # Store G3 frame 2 fields & centers
    g3_frame2: Dict[Tuple[str, bool, str], Tuple[Dict[Tuple[int, ...], int], Dict[Tuple[int, ...], int]]] = {}

    geoms = {f"D{d}": make_geom(d) for d in (2, 3, 4, 5)}
    cw_tables = {dim: make_codeword_table(g) for dim, g in geoms.items()}
    rev_tables = {dim: make_rev_table(g["n"]) for dim, g in geoms.items()}

    # Double-check inputs.json orth matches our G4 orth
    for dim, g in geoms.items():
        expected_orth = sorted([[list(vec_sub(g["origin"], g["vecs"][0], True)), 0],
                                [list(vec_sub(g["origin"], g["vecs"][2], True)), 2]])
        actual_orth = sorted(inputs[dim]["orth"])
        assert expected_orth == actual_orth, f"{dim} orth mismatch: {expected_orth} vs {actual_orth}"
        expected_solo = [[list(g["origin"]), 0]]
        assert inputs[dim]["solo"] == expected_solo, f"{dim} solo mismatch"

    for row in case_rows:
        dim = row["dimension"]
        suite = row["suite"]
        case_name = row["case"]
        steps = int(row["steps"])
        bare = case_name.startswith("bare-")
        base_name = case_name[5:] if bare else case_name
        periodic = base_name != "open"
        geom = geoms[dim]
        n = geom["n"]
        b_mask = geom["b_mask"]
        c_of_m, decode_exact = cw_tables[dim]
        rev_table = rev_tables[dim]

        if suite == "G1/G2":
            raw_particles = inputs[dim][base_name]
            particles = [(tuple(p), int(c)) for p, c in raw_particles]
            field, centers0 = encode_particles(particles, geom, c_of_m, bare, periodic)
            init_count = len(particles)
        elif suite == "G3":
            particles = build_g3_particles(base_name, geom)
            field, centers0 = encode_particles(particles, geom, c_of_m, bare, True)
            init_count = len(particles)
        elif suite == "G4":
            field, particles = build_g4_field(base_name, geom, c_of_m, bare)
            _, centers0 = encode_particles(particles, geom, c_of_m, bare, True)
            init_count = len(particles)
        else:
            raise ValueError(f"Unknown suite: {suite}")

        # Frame 0
        h0 = frame_hash(field, periodic=periodic)
        hashes = [h0]
        frame_lines.append(f"{h0}  {dim}/{case_name}/000")

        # Initial stats
        init_dir_bits, init_active_ch, init_phys_bits = field_stats(field, b_mask)
        peak_count = init_count
        first_growth_frame: Optional[int] = None
        peak_dir_bits = init_dir_bits
        peak_active_ch = init_active_ch
        peak_phys_bits = init_phys_bits
        close_same_ch_frames = count_close_same_channel(centers0, n, periodic)
        debris_frames = 0
        max_debris_rate = 0.0
        reenc0, _ = encode_particles(particles, geom, c_of_m, bare, periodic)
        mm0, un0 = field_mismatch_count(field, reenc0)
        if mm0 > 0:
            debris_frames += 1
            max_debris_rate = max(max_debris_rate, mm0 / un0 if un0 else 0.0)

        encounters_total = 0
        effective_total = 0
        effective_late_100 = 0
        fake_votes_total = 0
        last_count = init_count

        exact_seen: Dict[str, int] = {h0: 0}
        exact_period: Optional[int] = None
        shift_seen: Dict[Tuple, int] = {}
        shift_period: Optional[int] = None
        if periodic and suite == "G1/G2":
            shift_seen[canonical_shift_key(field)] = 0

        tail_fields: List[Dict[Tuple[int, ...], int]] = []
        if suite == "G1/G2" and steps >= TAIL_LEN - 1 and 0 >= steps - (TAIL_LEN - 1):
            tail_fields.append(field)

        if suite == "G4":
            g4_trajs[(dim, bare, base_name)] = [field]

        cur_field = field
        cur_centers = centers0
        for step_idx in range(steps):
            next_field, next_centers, enc, eff, fv, emitted = step_field(
                cur_field, geom, c_of_m, decode_exact, rev_table, bare, periodic
            )
            encounters_total += enc
            effective_total += eff
            if suite == "G1/G2" and step_idx >= 100:
                effective_late_100 += eff
            fake_votes_total += fv

            frame_num = step_idx + 1
            hf = frame_hash(next_field, periodic=periodic)
            hashes.append(hf)
            frame_lines.append(f"{hf}  {dim}/{case_name}/{frame_num:03d}")

            if emitted > peak_count:
                peak_count = emitted
            if first_growth_frame is None and emitted > init_count:
                first_growth_frame = frame_num
            last_count = emitted

            db, ac, pb = field_stats(next_field, b_mask)
            if db > peak_dir_bits:
                peak_dir_bits = db
            if ac > peak_active_ch:
                peak_active_ch = ac
            if pb > peak_phys_bits:
                peak_phys_bits = pb

            if count_close_same_channel(next_centers, n, periodic):
                close_same_ch_frames += 1

            # Check debris against re-encoding of emitted centers (always 0 by step 4 construction)
            # We verify explicitly on frame 1 or dense-base
            if suite == "G1/G2" or base_name == "dense-base":
                # Build particle list from next_centers
                p_list = []
                for p, m in next_centers.items():
                    for c in range(n):
                        if (m >> c) & 1:
                            p_list.append((p, c))
                reenc_f, _ = encode_particles(p_list, geom, c_of_m, bare, periodic)
                mm, un = field_mismatch_count(next_field, reenc_f)
                if mm > 0:
                    debris_frames += 1
                    max_debris_rate = max(max_debris_rate, mm / un if un else 0.0)

            if exact_period is None:
                if hf in exact_seen:
                    exact_period = frame_num - exact_seen[hf]
                else:
                    exact_seen[hf] = frame_num

            if periodic and suite == "G1/G2" and shift_period is None:
                sk = canonical_shift_key(next_field)
                if sk in shift_seen:
                    shift_period = frame_num - shift_seen[sk]
                else:
                    shift_seen[sk] = frame_num

            if suite == "G1/G2" and frame_num >= steps - (TAIL_LEN - 1):
                tail_fields.append(next_field)

            if suite == "G4":
                g4_trajs[(dim, bare, base_name)].append(next_field)

            cur_field = next_field
            cur_centers = next_centers

        if suite == "G3":
            g3_frame2[(dim, bare, base_name)] = (cur_field, cur_centers)

        traj_digest = hashlib.sha256("".join(hashes).encode("ascii")).hexdigest()
        end_empty = len(cur_field) == 0
        static = False
        drift = False
        drift_delta: Optional[List[int]] = None
        if suite == "G1/G2" and len(tail_fields) == TAIL_LEN:
            tail_hashes = hashes[-TAIL_LEN:]
            if len(set(tail_hashes)) == 1:
                static = True
            elif periodic and not end_empty:
                d_ok, d_vec = detect_drift(tail_fields)
                drift = d_ok
                drift_delta = list(d_vec) if d_vec is not None else None

        free_flight = (effective_total == 0) and (first_growth_frame is None)
        ratio = (last_count / init_count) if init_count > 0 else None
        survival = min(1.0, ratio) if ratio is not None else None

        runs[(dim, bare, base_name)] = {
            "dimension": dim,
            "suite": suite,
            "case": case_name,
            "steps": steps,
            "bare": bare,
            "periodic": periodic,
            "trajectory_digest": traj_digest,
            "frame0_hash": h0,
            "frame_end_hash": hashes[-1],
            "init_count": init_count,
            "last_count": last_count,
            "peak_count": peak_count,
            "first_growth_frame": first_growth_frame,
            "end_over_init": ratio,
            "survival_rate": survival,
            "peak_dir_bits": peak_dir_bits,
            "peak_active_channels": peak_active_ch,
            "peak_phys_bits": peak_phys_bits,
            "debris_frames": debris_frames,
            "max_debris_rate": max_debris_rate,
            "close_same_channel_frames": close_same_ch_frames,
            "fake_votes_total": fake_votes_total,
            "encounters_total": encounters_total,
            "effective_scatter_total": effective_total,
            "effective_scatter_late_100": effective_late_100 if suite == "G1/G2" else None,
            "exact_period": exact_period,
            "shift_period": shift_period if (periodic and suite == "G1/G2") else None,
            "end_empty": end_empty,
            "static": static,
            "drift": drift,
            "drift_delta": drift_delta,
            "free_flight": free_flight,
        }

    # Build structured summary per dimension and mode (main / bare)
    summary = {
        "meta": {
            "total_cases": len(case_rows),
            "total_frames": len(frame_lines),
            "runtime_seconds": round(time.time() - t0, 3),
        },
        "dimensions": {},
    }

    seed_names = ["seed13", "seed97", "seed509", "seed3049", "seed8123", "seed17011", "seed27077", "seed65537"]
    natural_names = ["solo", "head", "orth", "all", "triple"] + seed_names + ["open"]

    for dim in ("D2", "D3", "D4", "D5"):
        geom = geoms[dim]
        d = geom["d"]
        n = geom["n"]
        K = geom["K"]
        vecs = geom["vecs"]
        origin = geom["origin"]
        dim_entry = {
            "geometry": {
                "d": d,
                "n": n,
                "h": geom["h"],
                "f": geom["f"],
                "theta": geom["theta"],
                "K_size": len(K),
                "sparse_error_bound": d - 1,
                "r2_ports": geom["r2_ports"],
                "r3_ports": geom["r3_ports"],
                "shared_edges_per_cell": geom["shared_edges_per_cell"],
                "num_cells": geom["num_cells"],
                "total_edges": geom["total_edges"],
                "phys_bits_main": geom["phys_bits_main"],
                "phys_bits_bare": geom["phys_bits_bare"],
                "cost_hard_radius_ok": True,  # r=3 <= 3
                "cost_edges_under_56": geom["shared_edges_per_cell"] < 56,
            },
            "modes": {},
        }

        for bare in (False, True):
            mode_key = "bare" if bare else "main"
            phys_bits = geom["phys_bits_bare"] if bare else geom["phys_bits_main"]

            # G1: conservation (natural samples + with dense-base)
            natural_ok = True
            natural_failures = []
            for cname in natural_names:
                r = runs[(dim, bare, cname)]
                if r["debris_frames"] != 0 or r["first_growth_frame"] is not None or r["last_count"] != r["init_count"]:
                    natural_ok = False
                    natural_failures.append(cname)
            db_run = runs[(dim, bare, "dense-base")]
            dense_base_ok = (
                db_run["debris_frames"] == 0
                and db_run["first_growth_frame"] is None
                and db_run["last_count"] == db_run["init_count"]
            )
            g1_pass = natural_ok and dense_base_ok

            # G2: multi-body non-triviality + open
            g2_seed_results = {}
            g2_seed_pass_count = 0
            for sname in seed_names:
                r = runs[(dim, bare, sname)]
                sp_ok = (r["shift_period"] is None) or (r["shift_period"] > 2 * S_PERIOD)
                ok = (
                    (not r["end_empty"])
                    and (not r["static"])
                    and (not r["drift"])
                    and sp_ok
                    and (r["effective_scatter_late_100"] > 0)
                )
                if ok:
                    g2_seed_pass_count += 1
                g2_seed_results[sname] = {
                    "pass": ok,
                    "shift_period": r["shift_period"],
                    "exact_period": r["exact_period"],
                    "end_empty": r["end_empty"],
                    "static": r["static"],
                    "drift": r["drift"],
                    "effective_scatter_total": r["effective_scatter_total"],
                    "effective_scatter_late_100": r["effective_scatter_late_100"],
                }

            open_r = runs[(dim, bare, "open")]
            open_pts = inputs[dim]["open"]
            horiz_cnt = sum(1 for _, c in open_pts if c in (0, 1))
            vert_cnt = sum(1 for _, c in open_pts if c in (2, 3))
            open_product = horiz_cnt * vert_cnt
            # Bounding box L: max axis span + 1
            coords = [p for p, _ in open_pts]
            L_bbox = max(max(p[i] for p in coords) - min(p[i] for p in coords) + 1 for i in range(d))
            open_period_ok = (open_r["exact_period"] is None) or (open_r["exact_period"] > 2 * L_bbox)
            open_ok = (open_r["effective_scatter_total"] > open_product) and open_period_ok
            g2_pass = (g2_seed_pass_count >= 4) and open_ok

            # G3: 8 rows (4 pairs x 2 spectator flags)
            g3_rows = []
            g3_pass = True
            for grp, (a, b) in enumerate(G3_PAIRS):
                read_port = vec_sub(origin, vecs[a], True)
                for spec in (0, 1):
                    ys = {}
                    vals = {}
                    effs = {}
                    centers_f2 = {}
                    for br in ("empty", "A", "B", "AB", "star"):
                        cname = f"g3-{grp}-{spec}-{br}"
                        f2, c2 = g3_frame2[(dim, bare, cname)]
                        v = f2.get(read_port, 0)
                        vals[br] = v
                        ys[br] = v & geom["b_mask"]
                        effs[br] = runs[(dim, bare, cname)]["effective_scatter_total"]
                        centers_f2[br] = c2
                    I_xor = ys["AB"] ^ ys["A"] ^ ys["B"] ^ ys["empty"]
                    row_ok = (I_xor != 0) and (effs["AB"] == 1) and (effs["star"] == 0)

                    spec_info = None
                    if spec == 1:
                        spec_ch = a ^ 1
                        p_spec0 = [0] * d
                        p_spec0[0] = 5
                        p_spec0[1] = 5
                        p_spec2 = vec_scale_add(tuple(p_spec0), vecs[spec_ch], 2, True)
                        spec_ok = True
                        rel_vecs = {}
                        for br in ("empty", "A", "B", "AB", "star"):
                            c2 = centers_f2[br]
                            if not ((c2.get(p_spec2, 0) >> spec_ch) & 1):
                                spec_ok = False
                            rv = []
                            for p, m in c2.items():
                                for c in range(n):
                                    if (m >> c) & 1:
                                        if p == p_spec2 and c == spec_ch:
                                            continue
                                        rv.append(list(vec_sub(p, p_spec2, True)))
                            rv.sort()
                            rel_vecs[br] = rv
                        combined_ab = sorted(rel_vecs["A"] + rel_vecs["B"])
                        rel_diff = (rel_vecs["AB"] != combined_ab)
                        row_ok = row_ok and spec_ok and rel_diff
                        spec_info = {
                            "spectator_free_flight_ok": spec_ok,
                            "rel_vecs_AB": rel_vecs["AB"],
                            "rel_vecs_A_plus_B": combined_ab,
                            "rel_vecs_differ": rel_diff,
                        }

                    if not row_ok:
                        g3_pass = False
                    g3_rows.append({
                        "group": grp,
                        "pair": [a, b],
                        "spectator": spec,
                        "read_port": list(read_port),
                        "vals": vals,
                        "Y": ys,
                        "I_xor": I_xor,
                        "effective_scatter": effs,
                        "spectator_check": spec_info,
                        "pass": row_ok,
                    })

            # G4: wounds
            locs = ["vacuum", "moving", "near"] if bare else ["vacuum", "moving", "near", "guard"]
            avalanche_thresh = 4 * phys_bits * len(K)
            g4_results = {}
            g4_sparse_pass = True
            for loc in locs:
                base_traj = g4_trajs[(dim, bare, f"g4-{loc}-base")]
                for k_num in (1, 2, 3, 4):
                    cname = f"g4-{loc}-{k_num}"
                    hit_traj = g4_trajs[(dim, bare, cname)]
                    curve = {str(u): xor_distance(base_traj[u], hit_traj[u]) for u in G4_SAMPLES}
                    max_after = max(xor_distance(base_traj[u], hit_traj[u]) for u in range(1, 51))
                    if curve["1"] == 0:
                        cls = "healed"
                    elif max_after <= avalanche_thresh:
                        cls = "bounded_50"
                    else:
                        cls = "avalanche"
                    if k_num <= d - 1 and cls != "healed":
                        g4_sparse_pass = False
                    g4_results[cname] = {
                        "d_H": curve,
                        "max_after_inject": max_after,
                        "avalanche_threshold": avalanche_thresh,
                        "classification": cls,
                    }

            db_traj = g4_trajs[(dim, bare, "dense-base")]
            dh_traj = g4_trajs[(dim, bare, "dense-hit")]
            dense_curve = {str(u): xor_distance(db_traj[u], dh_traj[u]) for u in G4_SAMPLES}
            dense_max = max(xor_distance(db_traj[u], dh_traj[u]) for u in range(1, 51))
            if dense_curve["1"] == 0:
                dense_cls = "healed"
            elif dense_max <= avalanche_thresh:
                dense_cls = "bounded_50"
            else:
                dense_cls = "avalanche"
            g4_results["dense-hit"] = {
                "d_H": dense_curve,
                "max_after_inject": dense_max,
                "avalanche_threshold": avalanche_thresh,
                "classification": dense_cls,
            }
            g4_pass = g4_sparse_pass and (dense_cls == "healed")

            # Cost & overall verdict
            bits_budget_ok = (phys_bits <= n)
            edges_budget_ok = (geom["shared_edges_per_cell"] < 56)
            budget_ok = bits_budget_ok and edges_budget_ok
            hard_radius_ok = True
            overall_pass = hard_radius_ok and budget_ok and g1_pass and g2_pass and g3_pass and g4_pass

            # Collect case-level metrics for G1/G2 and dense-base
            g12_cases = {}
            for cname in natural_names + ["dense-base"]:
                g12_cases[cname] = runs[(dim, bare, cname)]

            dim_entry["modes"][mode_key] = {
                "phys_bits": phys_bits,
                "bits_budget_ok": bits_budget_ok,
                "edges_budget_ok": edges_budget_ok,
                "budget_ok": budget_ok,
                "hard_radius_ok": hard_radius_ok,
                "G1_natural_pass": natural_ok,
                "G1_natural_failures": natural_failures,
                "G1_dense_base_pass": dense_base_ok,
                "G1_pass": g1_pass,
                "G2_seed_pass_count": g2_seed_pass_count,
                "G2_seeds": g2_seed_results,
                "G2_open_product_ref": open_product,
                "G2_open_L": L_bbox,
                "G2_open_pass": open_ok,
                "G2_pass": g2_pass,
                "G3_rows": g3_rows,
                "G3_pass": g3_pass,
                "G4_sparse_pass": g4_sparse_pass,
                "G4_dense_hit_class": dense_cls,
                "G4_pass": g4_pass,
                "G4_wounds": g4_results,
                "overall_verdict": "PASS" if overall_pass else "FAIL",
                "cases": g12_cases,
            }

        summary["dimensions"][dim] = dim_entry

    # Write blind_frames.sha256
    frames_path = base_dir / "blind_frames.sha256"
    with open(frames_path, "w", encoding="utf-8", newline="\n") as f:
        for line in frame_lines:
            f.write(line + "\n")

    # Write blind_summary.json
    summary_path = base_dir / "blind_summary.json"
    with open(summary_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"Done in {summary['meta']['runtime_seconds']:.3f}s")
    print(f"Total cases: {len(case_rows)}, Total frames: {len(frame_lines)}")
    for dim in ("D2", "D3", "D4", "D5"):
        for mode in ("main", "bare"):
            m = summary["dimensions"][dim]["modes"][mode]
            print(
                f"{dim} {mode:4s}: G1={m['G1_pass']} G2={m['G2_pass']}(seeds {m['G2_seed_pass_count']}/8, open={m['G2_open_pass']}) "
                f"G3={m['G3_pass']} G4={m['G4_pass']}(sparse={m['G4_sparse_pass']}, dense={m['G4_dense_hit_class']}) "
                f"bits_ok={m['bits_budget_ok']} edges_ok={m['edges_budget_ok']} -> {m['overall_verdict']}"
            )


if __name__ == "__main__":
    main()
