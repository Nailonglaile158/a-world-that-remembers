#!/usr/bin/env python3
"""Independent black-box replay engine for R29 raw edge registers (SPEC.md).

Pure Python 3 standard library only.
"""

from __future__ import annotations

import array
import hashlib
import json
import os
import struct
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Set, Tuple

# Phase codewords (5-bit, left bit = MSB = bit index 0)
PHASE_CODES = (0b00000, 0b11100, 0b10011)  # (0, 28, 19)

# Lookup table: raw 5-bit int -> decoded phase (0, 1, 2) or -1 if invalid
PHASE_DECODE: Tuple[int, ...] = tuple(
    (
        next(
            (p for p, cw in enumerate(PHASE_CODES) if bin(val ^ cw).count("1") <= 1),
            -1,
        )
    )
    for val in range(32)
)

# Precomputed transition check table: delta_table[p_self][p_nbr]
# Only valid for p_self in (0, 1, 2), p_nbr in (0, 1, 2)
# Returns 0 (curr), 1 (prev/shifted), or -1 (blocked: invalid or delta == 2)
READ_MODE_FLAT: Tuple[int, ...] = tuple(
    (
        -1
        if (ps < 0 or pn < 0)
        else ((pn - ps) % 3 if (pn - ps) % 3 != 2 else -1)
    )
    for ps in range(-1, 3)
    for pn in range(-1, 3)
)


def _edge_offsets_in_box(xmin: int, xmax: int, ymin: int, ymax: int) -> Set[Tuple[int, int, int]]:
    return {(x, y, 0) for x in range(xmin, xmax + 1) for y in range(ymin, ymax + 1)}


def _build_geometry(width: int) -> dict:
    """Build exact relative index offsets for Gamma (34), Data, q-edges, and psi."""
    def off(dx: int, dy: int, z: int, self_z: int) -> int:
        return 2 * (dy * width + dx) + (z - self_z)

    # Data table from SPEC.md (relative to output edge origin, inclusive)
    data_spec = {
        0: (  # output h
            [(dx, dy, 0) for dx in range(-2, 3) for dy in range(-1, 2)],
            [(dx, dy, 1) for dx in range(-2, 4) for dy in range(-1, 1)],
        ),
        1: (  # output n
            [(dx, dy, 0) for dx in range(-2, 2) for dy in range(-1, 3)],
            [(dx, dy, 1) for dx in range(-2, 3) for dy in range(-1, 2)],
        ),
    }

    # Build forward Data sets
    data_sets = {
        z: set(data_spec[z][0]) | set(data_spec[z][1])
        for z in (0, 1)
    }

    # Build Gamma = (Data U Reverse(Data)) \ {self}
    gamma_offs: Dict[int, Tuple[int, ...]] = {}
    for z in (0, 1):
        nbrs = set(data_sets[z])
        for oz in (0, 1):
            for dx, dy, tz in data_sets[oz]:
                if tz == z:
                    # edge (0,0,z) is used by output (-dx,-dy,oz)
                    nbrs.add((-dx, -dy, oz))
        nbrs.discard((0, 0, z))
        assert len(nbrs) == 34, f"Expected 34 Gamma neighbors for z={z}, got {len(nbrs)}"
        gamma_offs[z] = tuple(sorted(off(dx, dy, nz, z) for dx, dy, nz in nbrs))

    # Build local q-edge definitions for computing g = psi(v) ^ psi(w)
    def face_other3(fx: int, fy: int, ex: int, ey: int, ez: int) -> Tuple[Tuple[int, int, int], ...]:
        bdry = (
            (fx, fy, 0),
            (fx + 1, fy, 1),
            (fx, fy + 1, 0),
            (fx, fy, 1),
        )
        return tuple(e for e in bdry if e != (ex, ey, ez))

    def adj_other3(ex: int, ey: int, ez: int) -> Tuple[Tuple[Tuple[int, int, int], ...], Tuple[Tuple[int, int, int], ...]]:
        if ez == 0:
            return (
                face_other3(ex, ey, ex, ey, ez),
                face_other3(ex, ey - 1, ex, ey, ez),
            )
        return (
            face_other3(ex, ey, ex, ey, ez),
            face_other3(ex - 1, ey, ex, ey, ez),
        )

    def psi_edges(vx: int, vy: int) -> List[Tuple[int, int, int]]:
        return [
            (vx - 2, vy, 0),      # 0: L2
            (vx - 1, vy, 0),      # 1: L
            (vx, vy, 0),          # 2: R
            (vx + 1, vy, 0),      # 3: R2
            (vx, vy - 1, 1),      # 4: D
            (vx, vy, 1),          # 5: U
            (vx - 1, vy - 1, 1),  # 6: Dm
            (vx - 1, vy, 1),      # 7: Um
        ]

    # For each output z in (0, 1), compile:
    # - list of unique Data edges (excluding self, which is always index 0)
    # - for each unique q-edge, tuple of 7 local slot indices: (self, f1_0, f1_1, f1_2, f2_0, f2_1, f2_2)
    # - for psi(v) and psi(w), tuples of 8 q-slot indices
    compiled: Dict[int, dict] = {}
    for z in (0, 1):
        v = (0, 0)
        w = (1, 0) if z == 0 else (0, 1)
        pv_edges = psi_edges(v[0], v[1])
        pw_edges = psi_edges(w[0], w[1])
        unique_q: List[Tuple[int, int, int]] = []
        q_idx_map: Dict[Tuple[int, int, int], int] = {}
        for e in pv_edges + pw_edges:
            if e not in q_idx_map:
                q_idx_map[e] = len(unique_q)
                unique_q.append(e)

        # Verify all edges needed for q votes lie in Data(z)
        dset = data_sets[z]
        data_list: List[Tuple[int, int, int]] = [(0, 0, z)]
        d_idx_map: Dict[Tuple[int, int, int], int] = {(0, 0, z): 0}
        for qe in unique_q:
            assert qe in dset, f"q edge {qe} not in Data({z})"
            if qe not in d_idx_map:
                d_idx_map[qe] = len(data_list)
                data_list.append(qe)
            f1, f2 = adj_other3(qe[0], qe[1], qe[2])
            for fe in f1 + f2:
                assert fe in dset, f"vote edge {fe} not in Data({z})"
                if fe not in d_idx_map:
                    d_idx_map[fe] = len(data_list)
                    data_list.append(fe)

        # Note: we only need to read the Data edges actually referenced by q votes!
        # Self (0,0,z) is always slot 0.
        data_offs_excl_self = tuple(off(dx, dy, nz, z) for dx, dy, nz in data_list[1:])

        q_recipes = []
        for qe in unique_q:
            f1, f2 = adj_other3(qe[0], qe[1], qe[2])
            q_recipes.append((
                d_idx_map[qe],
                d_idx_map[f1[0]], d_idx_map[f1[1]], d_idx_map[f1[2]],
                d_idx_map[f2[0]], d_idx_map[f2[1]], d_idx_map[f2[2]],
            ))

        compiled[z] = {
            "gamma_offs": gamma_offs[z],
            "data_offs": data_offs_excl_self,  # indices relative to site idx (excludes self)
            "q_recipes": tuple(q_recipes),
            "pv": tuple(q_idx_map[e] for e in pv_edges),
            "pw": tuple(q_idx_map[e] for e in pw_edges),
        }
    return compiled


def load_tape(path: Path, expected_length: int) -> array.array:
    raw = path.read_bytes()
    if len(raw) != expected_length * 4:
        raise ValueError(f"{path}: expected {expected_length * 4} bytes, got {len(raw)}")
    arr = array.array("I")
    arr.frombytes(raw)
    if struct.pack("=I", 1) != struct.pack("<I", 1):
        arr.byteswap()
    return arr


def build_initial_state(
    initial: dict,
    model: str,
    protocol: str,
    bounds: List[int],
) -> Tuple[bytearray, bytearray, bytearray, bytearray]:
    xmin, xmax, ymin, ymax = bounds
    w = xmax - xmin + 1
    h = ymax - ymin + 1
    n_sites = 2 * w * h

    phase = bytearray(n_sites)  # all 0b00000
    k = bytearray(n_sites)      # all 0
    curr = bytearray(n_sites)   # all 0

    layers = ("a", "b", "c") if model == "v9c" else ("a", "b")
    for bit_idx, lyr in enumerate(layers):
        mask = 1 << bit_idx
        for x, y, d in initial[lyr]:
            z = 0 if d == "h" else 1
            idx = 2 * ((y - ymin) * w + (x - xmin)) + z
            curr[idx] |= mask

    prev = bytearray(curr) if protocol == "phase5_full" else bytearray()
    return phase, k, curr, prev


def apply_edits(edits: list, phase: bytearray, curr: bytearray, prev: bytearray, protocol: str) -> None:
    bit_map = {"a": 1, "b": 2, "c": 4}
    for site, reg, bit in edits:
        if reg == "phase":
            phase[site] ^= 1 << (4 - int(bit))
        elif reg == "curr":
            curr[site] ^= bit_map[bit]
        elif reg == "prev":
            if protocol != "phase5_full":
                raise ValueError(f"Edit to prev on protocol {protocol}")
            prev[site] ^= bit_map[bit]
        else:
            raise ValueError(f"Unknown register {reg!r}")


def snapshot_digest(phase: bytearray, k: bytearray, curr: bytearray, prev: bytearray, is_full: bool) -> str:
    h = hashlib.sha256()
    h.update(phase)
    h.update(k)
    h.update(curr)
    if is_full:
        h.update(prev)
    return h.hexdigest()


def replay_one(
    tape: array.array,
    bounds: List[int],
    model: str,
    protocol: str,
    initial: dict,
    changes: list,
    checkpoints: List[int],
) -> Tuple[Dict[int, str], dict]:
    """Replay a single (case, protocol) track and return (checkpoint_digests, stats)."""
    xmin, xmax, ymin, ymax = bounds
    w = xmax - xmin + 1
    geom = _build_geometry(w)

    phase, k, curr, prev = build_initial_state(initial, model, protocol, bounds)
    is_full = protocol == "phase5_full"
    is_v9c = model == "v9c"
    pdec = PHASE_DECODE

    # Pre-bind per-z geometry tuples
    g0 = geom[0]["gamma_offs"]
    g1 = geom[1]["gamma_offs"]
    d0 = geom[0]["data_offs"]
    d1 = geom[1]["data_offs"]
    q0 = geom[0]["q_recipes"]
    q1 = geom[1]["q_recipes"]
    pv0 = geom[0]["pv"]
    pw0 = geom[0]["pw"]
    pv1 = geom[1]["pv"]
    pw1 = geom[1]["pw"]

    # Map changes by attempt index j
    changes_by_j: Dict[int, list] = {}
    for j, edits in changes:
        changes_by_j.setdefault(j, []).append(edits)

    ckpt_set = set(checkpoints)
    digests: Dict[int, str] = {}

    s = 0  # completed actions
    commits = 0
    blocks_invalid_self = 0
    blocks_invalid_nbr = 0
    blocks_delta2 = 0
    edit_actions = 0
    edit_bits = 0
    max_k = 0
    d1_reads = 0

    if 0 in ckpt_set:
        digests[0] = snapshot_digest(phase, k, curr, prev, is_full)

    n_attempts = len(tape)
    for j in range(n_attempts):
        # Insert any edits scheduled right after the first j attempts
        if j in changes_by_j:
            for edits in changes_by_j[j]:
                apply_edits(edits, phase, curr, prev, protocol)
                edit_actions += 1
                edit_bits += len(edits)
                s += 1
                if s in ckpt_set:
                    digests[s] = snapshot_digest(phase, k, curr, prev, is_full)

        i = tape[j]
        z = i & 1
        ps = pdec[phase[i]]
        if ps < 0:
            blocks_invalid_self += 1
            s += 1
            if s in ckpt_set:
                digests[s] = snapshot_digest(phase, k, curr, prev, is_full)
            continue

        goffs = g1 if z else g0
        blocked = False
        for o in goffs:
            pn = pdec[phase[i + o]]
            if pn < 0:
                blocks_invalid_nbr += 1
                blocked = True
                break
            if (pn - ps) % 3 == 2:
                blocks_delta2 += 1
                blocked = True
                break

        if blocked:
            s += 1
            if s in ckpt_set:
                digests[s] = snapshot_digest(phase, k, curr, prev, is_full)
            continue

        # Commit: compute selected local a (and d for v9c)
        doffs = d1 if z else d0
        c_self = curr[i]
        a_self = c_self & 1
        b_self = (c_self >> 1) & 1

        if not is_v9c:
            a_vals = [a_self]
            for o in doffs:
                ni = i + o
                pn = pdec[phase[ni]]
                if pn == ps:  # delta == 0
                    a_vals.append(curr[ni] & 1)
                else:  # delta == 1
                    d1_reads += 1
                    if is_full:
                        a_vals.append(prev[ni] & 1)
                    else:
                        a_vals.append((curr[ni] >> 1) & 1)

            q_rec = q1 if z else q0
            q_bits = [
                1
                if (
                    a_vals[r0]
                    + (a_vals[r1] ^ a_vals[r2] ^ a_vals[r3])
                    + (a_vals[r4] ^ a_vals[r5] ^ a_vals[r6])
                ) >= 2
                else 0
                for (r0, r1, r2, r3, r4, r5, r6) in q_rec
            ]
        else:
            c_bit_self = (c_self >> 2) & 1
            d_self = b_self ^ c_bit_self
            a_vals = [a_self]
            d_vals = [d_self]
            for o in doffs:
                ni = i + o
                pn = pdec[phase[ni]]
                if pn == ps:  # delta == 0
                    cv = curr[ni]
                    a_vals.append(cv & 1)
                    d_vals.append(((cv >> 1) ^ (cv >> 2)) & 1)
                else:  # delta == 1
                    d1_reads += 1
                    if is_full:
                        pv = prev[ni]
                        a_vals.append(pv & 1)
                        d_vals.append(((pv >> 1) ^ (pv >> 2)) & 1)
                    else:
                        cv = curr[ni]
                        a_vals.append((cv >> 1) & 1)
                        d_vals.append((cv ^ (cv >> 2)) & 1)

            q_rec = q1 if z else q0
            q_bits = [
                1
                if (
                    a_vals[r0]
                    + (a_vals[r1] ^ a_vals[r2] ^ a_vals[r3])
                    + (a_vals[r4] ^ a_vals[r5] ^ a_vals[r6])
                    + d_vals[r0]
                    + (d_vals[r1] ^ d_vals[r2] ^ d_vals[r3])
                    + (d_vals[r4] ^ d_vals[r5] ^ d_vals[r6])
                ) >= 4
                else 0
                for (r0, r1, r2, r3, r4, r5, r6) in q_rec
            ]

        pv_idx = pv1 if z else pv0
        pw_idx = pw1 if z else pw0

        # psi(v)
        l2, l, r, r2, d_b, u_b, dm, um = (q_bits[idx] for idx in pv_idx)
        psi_v = (
            (l2 & l & (1 ^ d_b))
            ^ (r & r2)
            ^ (d_b & u_b & (1 ^ l) & (1 ^ r))
            ^ (dm & um & (1 ^ l2) & (1 ^ l))
        )
        # psi(w)
        l2, l, r, r2, d_b, u_b, dm, um = (q_bits[idx] for idx in pw_idx)
        psi_w = (
            (l2 & l & (1 ^ d_b))
            ^ (r & r2)
            ^ (d_b & u_b & (1 ^ l) & (1 ^ r))
            ^ (dm & um & (1 ^ l2) & (1 ^ l))
        )
        g = psi_v ^ psi_w

        if is_full:
            prev[i] = c_self
        if is_v9c:
            curr[i] = (g ^ b_self) | (a_self << 1) | ((c_bit_self ^ g) << 2)
        else:
            curr[i] = (g ^ b_self) | (a_self << 1)
        phase[i] = PHASE_CODES[(ps + 1) % 3]
        new_k = k[i] + 1
        k[i] = new_k
        if new_k > max_k:
            max_k = new_k
        commits += 1

        s += 1
        if s in ckpt_set:
            digests[s] = snapshot_digest(phase, k, curr, prev, is_full)

    # Trailing edits after final attempt if any
    if n_attempts in changes_by_j:
        for edits in changes_by_j[n_attempts]:
            apply_edits(edits, phase, curr, prev, protocol)
            edit_actions += 1
            edit_bits += len(edits)
            s += 1
            if s in ckpt_set:
                digests[s] = snapshot_digest(phase, k, curr, prev, is_full)

    stats = {
        "attempts": n_attempts,
        "commits": commits,
        "blocks_total": blocks_invalid_self + blocks_invalid_nbr + blocks_delta2,
        "blocks_invalid_self": blocks_invalid_self,
        "blocks_invalid_nbr": blocks_invalid_nbr,
        "blocks_delta2": blocks_delta2,
        "edit_actions": edit_actions,
        "edit_bits": edit_bits,
        "total_actions": s,
        "max_k": max_k,
        "min_k": min(k) if k else 0,
        "d1_data_reads": d1_reads,
    }
    return digests, stats


def _worker(args: tuple) -> Tuple[str, str, Dict[int, str], dict, float]:
    case_id, model, protocol, tape_file, tape_len, bounds, initial, changes, checkpoints = args
    t0 = time.time()
    tape = load_tape(Path(tape_file), tape_len)
    digests, stats = replay_one(tape, bounds, model, protocol, initial, changes, checkpoints)
    dt = time.time() - t0
    return case_id, protocol, digests, stats, dt


def main() -> None:
    root = Path(__file__).resolve().parent
    input_dir = root / "blind_input"
    data = json.loads((input_dir / "inputs.json").read_text(encoding="utf-8"))
    tapes_meta = data["tapes"]
    cases = data["cases"]

    jobs = []
    for c in cases:
        tm = tapes_meta[c["tape"]]
        tape_path = str(input_dir / tm["file"])
        for proto in c["protocols"]:
            jobs.append((
                c["id"],
                c["model"],
                proto,
                tape_path,
                tm["length"],
                tm["bounds"],
                c["initial"],
                c["changes"],
                c["checkpoints"],
            ))

    t_start = time.time()
    workers = min(os.cpu_count() or 4, 8, len(jobs))
    results_map: Dict[Tuple[str, str], Tuple[Dict[int, str], dict, float]] = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for cid, proto, digests, stats, dt in ex.map(_worker, jobs):
            results_map[(cid, proto)] = (digests, stats, dt)
            print(
                f"{cid}/{proto}: commits={stats['commits']} blocks={stats['blocks_total']} "
                f"(self={stats['blocks_invalid_self']}, nbr={stats['blocks_invalid_nbr']}, d2={stats['blocks_delta2']}) "
                f"k=[{stats['min_k']},{stats['max_k']}] edits={stats['edit_actions']} ({dt:.2f}s)",
                flush=True,
            )

    # Write blind_frames.sha256 in exact SPEC order
    lines: List[str] = []
    stats_out: List[dict] = []
    for c in cases:
        cid = c["id"]
        for proto in c["protocols"]:
            digests, stats, dt = results_map[(cid, proto)]
            for s in sorted(c["checkpoints"]):
                lines.append(f"{digests[s]}  {cid}/{proto}/{s}\n")
            stats_out.append({
                "id": cid,
                "model": c["model"],
                "protocol": proto,
                "tape": c["tape"],
                "elapsed_s": round(dt, 3),
                **stats,
            })

    out_sha = root / "blind_frames.sha256"
    out_sha.write_bytes("".join(lines).encode("utf-8"))

    work_dir = root / "blind_work"
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "replay_stats.json").write_bytes(
        (json.dumps(stats_out, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    )
    print(f"Total jobs: {len(jobs)}, total checkpoints: {len(lines)}, wall: {time.time() - t_start:.2f}s")
    print(f"Wrote: {out_sha}")


if __name__ == "__main__":
    main()
