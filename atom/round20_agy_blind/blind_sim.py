#!/usr/bin/env python3
"""
Independent blind recomputation for Round 20: 4-incident-edge star operator.
Implemented strictly from DESIGN.md, cases.csv, inputs.json using Python 3 stdlib only.
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

Edge = Tuple[int, int, str]  # (x, y, 'h' or 'n')
Face = Tuple[int, int]       # southwest corner (x, y)
Vertex = Tuple[int, int]     # (x, y)


def odd_faces(edges: Set[Edge]) -> Set[Face]:
    """Return set of faces F(v) with odd parity p_s(v) = 1."""
    faces: Set[Face] = set()
    for x, y, d in edges:
        if d == "h":
            f1 = (x, y)
            f2 = (x, y - 1)
        elif d == "n":
            f1 = (x, y)
            f2 = (x - 1, y)
        else:
            raise ValueError(f"Invalid direction: {d}")
        if f1 in faces:
            faces.remove(f1)
        else:
            faces.add(f1)
        if f2 in faces:
            faces.remove(f2)
        else:
            faces.add(f2)
    return faces


def corrected_edges(a: Set[Edge], p_a: Optional[Set[Face]] = None) -> Tuple[Set[Edge], Set[Face]]:
    """Compute r_h(w) and r_n(w) as a sparse set of edges."""
    if p_a is None:
        p_a = odd_faces(a)
    r: Set[Edge] = set(a)
    # r_h(w) = a[h(w)] ^ (p_a(w) & p_a(w - N))
    # r_n(w) = a[n(w)] ^ (p_a(w) & p_a(w - E))
    for x, y in p_a:
        if (x, y - 1) in p_a:
            e = (x, y, "h")
            if e in r:
                r.remove(e)
            else:
                r.add(e)
        if (x - 1, y) in p_a:
            e = (x, y, "n")
            if e in r:
                r.remove(e)
            else:
                r.add(e)
    return r, p_a


def compute_corrected_edge_vote(a: Set[Edge], e: Edge) -> int:
    """Independent 3-vote majority check for a single edge e."""
    x, y, d = e
    direct = 1 if e in a else 0
    if d == "h":
        # Face (x, y) other 3 edges
        v1 = (
            (1 if (x + 1, y, "n") in a else 0)
            ^ (1 if (x, y + 1, "h") in a else 0)
            ^ (1 if (x, y, "n") in a else 0)
        )
        # Face (x, y-1) other 3 edges
        v2 = (
            (1 if (x, y - 1, "h") in a else 0)
            ^ (1 if (x + 1, y - 1, "n") in a else 0)
            ^ (1 if (x, y - 1, "n") in a else 0)
        )
    elif d == "n":
        # Face (x, y) other 3 edges
        v1 = (
            (1 if (x, y, "h") in a else 0)
            ^ (1 if (x + 1, y, "n") in a else 0)
            ^ (1 if (x, y + 1, "h") in a else 0)
        )
        # Face (x-1, y) other 3 edges
        v2 = (
            (1 if (x - 1, y, "h") in a else 0)
            ^ (1 if (x - 1, y + 1, "h") in a else 0)
            ^ (1 if (x - 1, y, "n") in a else 0)
        )
    else:
        raise ValueError(f"Invalid direction: {d}")
    return 1 if (direct + v1 + v2) >= 2 else 0


def compute_G(a: Set[Edge]) -> Tuple[Set[Edge], Set[Edge], Set[Face]]:
    """Compute G(a)[vw] = psi(v) ^ psi(w). Returns (G_a, r_edges, p_a)."""
    r, p_a = corrected_edges(a)
    # Candidate vertices: endpoints of all edges in r
    verts: Set[Vertex] = set()
    for x, y, d in r:
        verts.add((x, y))
        if d == "h":
            verts.add((x + 1, y))
        else:
            verts.add((x, y + 1))

    g_a: Set[Edge] = set()
    for vx, vy in verts:
        L = 1 if (vx - 1, vy, "h") in r else 0
        R = 1 if (vx, vy, "h") in r else 0
        D = 1 if (vx, vy - 1, "n") in r else 0
        U = 1 if (vx, vy, "n") in r else 0
        T = R & (D ^ U)
        psi = L ^ R ^ T
        if psi:
            for e in (
                (vx - 1, vy, "h"),
                (vx, vy, "h"),
                (vx, vy - 1, "n"),
                (vx, vy, "n"),
            ):
                if e in g_a:
                    g_a.remove(e)
                else:
                    g_a.add(e)
    return g_a, r, p_a


def step_H(a: Set[Edge], b: Set[Edge]) -> Tuple[Set[Edge], Set[Edge], Set[Edge], Set[Face]]:
    g_a, r, p_a = compute_G(a)
    return g_a ^ b, set(a), r, p_a


def step_H_inv(c: Set[Edge], d: Set[Edge]) -> Tuple[Set[Edge], Set[Edge]]:
    g_d, _, _ = compute_G(d)
    return set(d), c ^ g_d


def frame_digest(a: Set[Edge], b: Set[Edge]) -> str:
    lines: List[str] = []
    for x, y, d in sorted(a):
        lines.append(f"a,{x},{y},{d}\n")
    for x, y, d in sorted(b):
        lines.append(f"b,{x},{y},{d}\n")
    payload = "".join(lines).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def symdiff_size(a1: Set[Edge], b1: Set[Edge], a2: Set[Edge], b2: Set[Edge]) -> int:
    return len(a1 ^ a2) + len(b1 ^ b2)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    base_dir = Path("/Users/wang/Documents/ai语言推进/atom/round20_agy_blind")
    in_dir = base_dir / "input"
    design_path = in_dir / "DESIGN.md"
    cases_path = in_dir / "cases.csv"
    inputs_path = in_dir / "inputs.json"

    input_hashes = {
        "DESIGN.md": sha256_file(design_path),
        "cases.csv": sha256_file(cases_path),
        "inputs.json": sha256_file(inputs_path),
    }

    with open(cases_path, "r", encoding="utf-8", newline="") as f:
        case_rows = list(csv.DictReader(f))
    with open(inputs_path, "r", encoding="utf-8") as f:
        input_records = json.load(f)

    assert len(case_rows) == len(input_records), "cases.csv and inputs.json length mismatch"
    rec_by_id = {rec["id"]: rec for rec in input_records}
    assert len(rec_by_id) == len(input_records), "Duplicate ids in inputs.json"
    for row in case_rows:
        assert row["id"] in rec_by_id, f"Missing id in inputs.json: {row['id']}"

    frame_lines: List[str] = []
    # Store full trajectories for comparisons: id -> list of (a, b, p_a, p_b, r)
    trajs: Dict[str, List[Tuple[Set[Edge], Set[Edge], Set[Face], Set[Face], Set[Edge]]]] = {}
    track_summaries: Dict[str, dict] = {}

    total_frames = 0
    total_roundtrip_fails = 0
    total_parity_swap_fails = 0
    total_vote_check_fails = 0
    vote_checks_performed = 0
    events_after_tmax = []

    read_port: Edge = (0, 2, "h")
    read_t = 4

    for row in case_rows:
        cid = row["id"]
        suite = row["suite"]
        group = row["group"]
        branch = row["branch"]
        control = row["control"]
        t_max = int(row["t_max"])
        rec = rec_by_id[cid]

        a: Set[Edge] = {(int(x), int(y), d) for x, y, d in rec["initial"]["a"]}
        b: Set[Edge] = {(int(x), int(y), d) for x, y, d in rec["initial"]["b"]}
        ev_by_t: Dict[int, List[Tuple[str, Edge]]] = defaultdict(list)
        for ev in rec["events"]:
            et, el, ex, ey, ed = int(ev[0]), str(ev[1]), int(ev[2]), int(ev[3]), str(ev[4])
            if et < 0 or et > t_max:
                events_after_tmax.append({"id": cid, "event": ev, "t_max": t_max})
            ev_by_t[et].append((el, (ex, ey, ed)))

        traj = []
        frame_hashes = []
        rt_fails = 0
        ps_fails = 0
        odd_counts_a = []
        odd_counts_b = []
        edge_counts_a = []
        edge_counts_b = []
        read_raw_t4: Optional[int] = None
        read_corr_t4: Optional[int] = None
        injected_log = []

        for t in range(t_max + 1):
            if t in ev_by_t:
                for el, e in ev_by_t[t]:
                    if el == "a":
                        if e in a:
                            a.remove(e)
                        else:
                            a.add(e)
                    elif el == "b":
                        if e in b:
                            b.remove(e)
                        else:
                            b.add(e)
                    else:
                        raise ValueError(f"Invalid layer: {el}")
                injected_log.append({"t": t, "count": len(ev_by_t[t])})

            # One step H (no new events) & H_inv roundtrip
            c, d, r, p_a = step_H(a, b)
            p_b = odd_faces(b)
            p_c = odd_faces(c)
            p_d = odd_faces(d)
            a_rt, b_rt = step_H_inv(c, d)

            if a_rt != a or b_rt != b:
                rt_fails += 1
                total_roundtrip_fails += 1
            if p_d != p_a or p_c != p_b:
                ps_fails += 1
                total_parity_swap_fails += 1

            # Cross-check 3-vote majority on read_port and a sample of corrected edges
            if t == read_t:
                read_raw_t4 = 1 if read_port in a else 0
                read_corr_t4 = 1 if read_port in r else 0
                vote_val = compute_corrected_edge_vote(a, read_port)
                vote_checks_performed += 1
                if vote_val != read_corr_t4:
                    total_vote_check_fails += 1
            if t == 0 or t == t_max:
                for e_chk in (a ^ r):
                    vote_val = compute_corrected_edge_vote(a, e_chk)
                    vote_checks_performed += 1
                    if vote_val != (1 if e_chk in r else 0):
                        total_vote_check_fails += 1

            h = frame_digest(a, b)
            frame_hashes.append(h)
            frame_lines.append(f"{h}  {cid}/{t}")
            total_frames += 1

            traj.append((set(a), set(b), set(p_a), set(p_b), set(r)))
            odd_counts_a.append(len(p_a))
            odd_counts_b.append(len(p_b))
            edge_counts_a.append(len(a))
            edge_counts_b.append(len(b))

            if t < t_max:
                a, b = c, d

        trajs[cid] = traj
        track_summaries[cid] = {
            "id": cid,
            "suite": suite,
            "group": group,
            "branch": branch,
            "control": control,
            "t_max": t_max,
            "num_frames": t_max + 1,
            "events": rec["events"],
            "injected_log": injected_log,
            "roundtrip_fails": rt_fails,
            "parity_swap_fails": ps_fails,
            "edge_counts_a": edge_counts_a,
            "edge_counts_b": edge_counts_b,
            "odd_face_counts_a": odd_counts_a,
            "odd_face_counts_b": odd_counts_b,
            "odd_faces_a_t0": [list(f) for f in sorted(traj[0][2])],
            "odd_faces_b_t0": [list(f) for f in sorted(traj[0][3])],
            "odd_faces_a_tend": [list(f) for f in sorted(traj[-1][2])],
            "odd_faces_b_tend": [list(f) for f in sorted(traj[-1][3])],
            "read_t4_raw_a_h_0_2": read_raw_t4,
            "read_t4_corr_r_h_0_2": read_corr_t4,
            "frame0_sha256": frame_hashes[0],
            "frame_end_sha256": frame_hashes[-1],
            "trajectory_sha256": hashlib.sha256("".join(frame_hashes).encode("ascii")).hexdigest(),
        }

    # Control pair d_H curves
    control_comparisons: Dict[str, dict] = {}
    for row in case_rows:
        cid = row["id"]
        ctrl = row["control"]
        if not ctrl:
            continue
        t_cur = trajs[cid]
        t_ref = trajs[ctrl]
        assert len(t_cur) == len(t_ref), f"Length mismatch {cid} vs {ctrl}"
        d_h_curve = [
            symdiff_size(t_cur[t][0], t_cur[t][1], t_ref[t][0], t_ref[t][1])
            for t in range(len(t_cur))
        ]
        odd_diff_curve = [
            len(t_cur[t][2] ^ t_ref[t][2]) + len(t_cur[t][3] ^ t_ref[t][3])
            for t in range(len(t_cur))
        ]
        control_comparisons[cid] = {
            "control": ctrl,
            "group": row["group"],
            "suite": row["suite"],
            "d_H": d_h_curve,
            "d_H_max": max(d_h_curve),
            "d_H_end": d_h_curve[-1],
            "odd_diff": odd_diff_curve,
            "odd_diff_max": max(odd_diff_curve),
            "odd_diff_end": odd_diff_curve[-1],
        }

    # Scatter comparison: AB vs A ^ B
    scatter_cmp = []
    for t in range(len(trajs["scatter_AB"])):
        aa, ab_b = trajs["scatter_A"][t][0], trajs["scatter_A"][t][1]
        ba, bb = trajs["scatter_B"][t][0], trajs["scatter_B"][t][1]
        aba, abb = trajs["scatter_AB"][t][0], trajs["scatter_AB"][t][1]
        diff_a = aba ^ (aa ^ ba)
        diff_b = abb ^ (ab_b ^ bb)
        scatter_cmp.append({
            "t": t,
            "diff_count_a": len(diff_a),
            "diff_count_b": len(diff_b),
            "diff_total": len(diff_a) + len(diff_b),
            "diff_edges_a": [list(e) for e in sorted(diff_a)],
            "diff_edges_b": [list(e) for e in sorted(diff_b)],
        })

    # Motion check: odd face positions for east and west
    motion_info = {}
    for mid in ("east", "west"):
        frames = []
        for t in range(len(trajs[mid])):
            pa = [list(f) for f in sorted(trajs[mid][t][2])]
            pb = [list(f) for f in sorted(trajs[mid][t][3])]
            frames.append({"t": t, "odd_a": pa, "odd_b": pb})
        motion_info[mid] = frames

    # Read-port XOR I helper
    def eval_read_quad(ids_4: List[str]) -> dict:
        raws = {k: track_summaries[k]["read_t4_raw_a_h_0_2"] for k in ids_4}
        corrs = {k: track_summaries[k]["read_t4_corr_r_h_0_2"] for k in ids_4}
        i_raw = 0
        i_corr = 0
        for k in ids_4:
            i_raw ^= raws[k]
            i_corr ^= corrs[k]
        return {
            "ids": ids_4,
            "raw_a_h_0_2": raws,
            "corr_r_h_0_2": corrs,
            "I_raw": i_raw,
            "I_corr": i_corr,
        }

    readouts = {
        "with": eval_read_quad(["with_empty", "with_A", "with_B", "with_AB"]),
        "without": eval_read_quad(["without_empty", "without_A", "without_B", "without_AB"]),
        "base": eval_read_quad(["base_empty", "base_A", "base_B", "base_AB"]),
        "contact_an_replace_AB": eval_read_quad(["base_empty", "base_A", "base_B", "contact_an"]),
        "contact_bn_replace_AB": eval_read_quad(["base_empty", "base_A", "base_B", "contact_bn"]),
        "contact_ah_replace_AB": eval_read_quad(["base_empty", "base_A", "base_B", "contact_ah"]),
        "read_replace_AB_only": eval_read_quad(["base_empty", "base_A", "base_B", "read_AB"]),
        "read_replace_all_4": eval_read_quad(["read_empty", "read_A", "read_B", "read_AB"]),
    }

    # Write blind_frames.sha256
    frames_path = base_dir / "blind_frames.sha256"
    with open(frames_path, "w", encoding="utf-8", newline="\n") as f:
        for line in frame_lines:
            f.write(line + "\n")

    summary = {
        "input_sha256": input_hashes,
        "meta": {
            "num_tracks": len(case_rows),
            "num_frames": total_frames,
            "read_port": "a[h(0,2)] and r_h(0,2) at t=4",
            "events_out_of_range": events_after_tmax,
        },
        "self_checks": {
            "roundtrip_fails": total_roundtrip_fails,
            "parity_swap_fails": total_parity_swap_fails,
            "vote_checks_performed": vote_checks_performed,
            "vote_check_fails": total_vote_check_fails,
        },
        "readouts": readouts,
        "scatter_AB_vs_AxorB": scatter_cmp,
        "control_comparisons": control_comparisons,
        "motion": motion_info,
        "tracks": track_summaries,
    }

    summary_path = base_dir / "blind_summary.json"
    with open(summary_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"Done: {len(case_rows)} tracks, {total_frames} frames")
    print(f"Self-checks: roundtrip_fails={total_roundtrip_fails}, parity_swap_fails={total_parity_swap_fails}, vote_check_fails={total_vote_check_fails}/{vote_checks_performed}, events_out_of_range={len(events_after_tmax)}")
    print("=== Readouts (t=4, h(0,2)) ===")
    for k, v in readouts.items():
        print(f"  {k:24s}: I_raw={v['I_raw']} I_corr={v['I_corr']} raw={list(v['raw_a_h_0_2'].values())} corr={list(v['corr_r_h_0_2'].values())}")
    print("=== Scatter AB vs A^B diff_total ===")
    print(" ", [(x["t"], x["diff_total"]) for x in scatter_cmp])


if __name__ == "__main__":
    main()
