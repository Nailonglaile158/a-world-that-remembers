#!/usr/bin/env python3
"""Independent blind reproduction simulator for Round 22 (v8 and v8c).

Uses only Python 3 standard library. Implements both rules directly from
raw physical edge bits as specified in DESIGN.md.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import sys
from collections import defaultdict
from typing import Dict, List, Set, Tuple

Edge = Tuple[int, int, str]  # (x, y, 'h' or 'n')
Face = Tuple[int, int]       # (x, y) southwest corner
Vertex = Tuple[int, int]     # (x, y)
State = Dict[str, Set[Edge]]


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def edge_key(e: Edge) -> Tuple[int, int, str]:
    return (e[0], e[1], e[2])


def face_edges(f: Face) -> Tuple[Edge, Edge, Edge, Edge]:
    x, y = f
    return (
        (x, y, "h"),
        (x + 1, y, "n"),
        (x, y + 1, "h"),
        (x, y, "n"),
    )


def edge_faces(e: Edge) -> Tuple[Face, Face]:
    x, y, d = e
    if d == "h":
        return ((x, y), (x, y - 1))
    if d == "n":
        return ((x, y), (x - 1, y))
    raise ValueError(f"Unknown direction: {d}")


def vertex_incident_edges(v: Vertex) -> Tuple[Edge, Edge, Edge, Edge]:
    x, y = v
    return (
        (x - 1, y, "h"),  # L
        (x, y, "h"),      # R
        (x, y - 1, "n"),  # D
        (x, y, "n"),      # U
    )


def edge_endpoints(e: Edge) -> Tuple[Vertex, Vertex]:
    x, y, d = e
    if d == "h":
        return ((x, y), (x + 1, y))
    if d == "n":
        return ((x, y), (x, y + 1))
    raise ValueError(f"Unknown direction: {d}")


def xor_sets(s1: Set[Edge], s2: Set[Edge]) -> Set[Edge]:
    return s1 ^ s2


def odd_faces(layer: Set[Edge]) -> Set[Face]:
    """Compute all faces v where p_s(v) == 1."""
    counts: Dict[Face, int] = defaultdict(int)
    for e in layer:
        f1, f2 = edge_faces(e)
        counts[f1] ^= 1
        counts[f2] ^= 1
    return {f for f, v in counts.items() if v == 1}


def candidate_edges_from_layers(*layers: Set[Edge]) -> Set[Edge]:
    """All physical edges that could possibly have a non-zero vote in V_f(s)
    for at least one of the given layers."""
    cand: Set[Edge] = set()
    touched_faces: Set[Face] = set()
    for layer in layers:
        for e in layer:
            cand.add(e)
            f1, f2 = edge_faces(e)
            touched_faces.add(f1)
            touched_faces.add(f2)
    for f in touched_faces:
        for e in face_edges(f):
            cand.add(e)
    return cand


def v8_r_edge(a: Set[Edge], pa: Set[Face], e: Edge) -> int:
    f1, f2 = edge_faces(e)
    base = 1 if e in a else 0
    flip = 1 if (f1 in pa and f2 in pa) else 0
    return base ^ flip


def v8_r_layer(a: Set[Edge], pa: Set[Face]) -> Set[Edge]:
    """Return all edges e where r(e) == 1."""
    cand: Set[Edge] = set(a)
    # Flip happens only when both adjacent faces are in pa
    for f in pa:
        x, y = f
        if (x, y - 1) in pa:
            cand.add((x, y, "h"))
        if (x - 1, y) in pa:
            cand.add((x, y, "n"))
    return {e for e in cand if v8_r_edge(a, pa, e) == 1}


def compute_G_from_r(r_set: Set[Edge]) -> Set[Edge]:
    """Compute G[vw] = psi(v) ^ psi(w) from the set of edges with r/rho == 1."""
    if not r_set:
        return set()
    # Collect vertices with at least one incident edge in r_set
    verts: Set[Vertex] = set()
    for e in r_set:
        v1, v2 = edge_endpoints(e)
        verts.add(v1)
        verts.add(v2)
    psi_one: Set[Vertex] = set()
    for v in verts:
        x, y = v
        L = 1 if (x - 1, y, "h") in r_set else 0
        R = 1 if (x, y, "h") in r_set else 0
        D = 1 if (x, y - 1, "n") in r_set else 0
        U = 1 if (x, y, "n") in r_set else 0
        T = R & (D ^ U)
        if (L ^ R ^ T) == 1:
            psi_one.add(v)
    if not psi_one:
        return set()
    g: Set[Edge] = set()
    for v in psi_one:
        for e in vertex_incident_edges(v):
            if e in g:
                g.remove(e)
            else:
                g.add(e)
    return g


def step_v8(state: State) -> Tuple[State, Set[Edge]]:
    a, b = state["a"], state["b"]
    pa = odd_faces(a)
    r_set = v8_r_layer(a, pa)
    g = compute_G_from_r(r_set)
    next_state = {
        "a": xor_sets(g, b),
        "b": set(a),
    }
    return next_state, r_set


def inv_v8(state: State) -> State:
    c, d = state["a"], state["b"]
    pd = odd_faces(d)
    r_set = v8_r_layer(d, pd)
    g = compute_G_from_r(r_set)
    return {
        "a": set(d),
        "b": xor_sets(c, g),
    }


def vote3_direct(layer: Set[Edge], e: Edge) -> Tuple[int, int, int]:
    """Direct 3-vote tuple V_f(s) = (s[f], xor(dF1 \ {f}), xor(dF2 \ {f}))."""
    f1, f2 = edge_faces(e)
    v0 = 1 if e in layer else 0
    v1 = 0
    for fe in face_edges(f1):
        if fe != e and fe in layer:
            v1 ^= 1
    v2 = 0
    for fe in face_edges(f2):
        if fe != e and fe in layer:
            v2 ^= 1
    return (v0, v1, v2)


def v8c_rho_and_ties(a: Set[Edge], d: Set[Edge]) -> Tuple[Set[Edge], Set[Edge]]:
    """Compute rho_set (votes >= 4) and tie_set (votes == 3) for v8c."""
    # Only edges with at least one non-zero vote can have sum >= 3
    cand = candidate_edges_from_layers(a, d)
    pa = odd_faces(a)
    pd = odd_faces(d)
    rho_set: Set[Edge] = set()
    tie_set: Set[Edge] = set()
    for e in cand:
        f1, f2 = edge_faces(e)
        a_e = 1 if e in a else 0
        d_e = 1 if e in d else 0
        a_f1 = a_e ^ (1 if f1 in pa else 0)
        a_f2 = a_e ^ (1 if f2 in pa else 0)
        d_f1 = d_e ^ (1 if f1 in pd else 0)
        d_f2 = d_e ^ (1 if f2 in pd else 0)
        votes = a_e + a_f1 + a_f2 + d_e + d_f1 + d_f2
        if votes >= 4:
            rho_set.add(e)
        elif votes == 3:
            tie_set.add(e)
    return rho_set, tie_set


def step_v8c(state: State) -> Tuple[State, Set[Edge], Set[Edge]]:
    a, b, c = state["a"], state["b"], state["c"]
    d = xor_sets(b, c)
    rho_set, tie_set = v8c_rho_and_ties(a, d)
    g = compute_G_from_r(rho_set)
    next_state = {
        "a": xor_sets(g, b),
        "b": set(a),
        "c": xor_sets(c, g),
    }
    return next_state, rho_set, tie_set


def inv_v8c(state: State) -> State:
    a_p, b_p, c_p = state["a"], state["b"], state["c"]
    d_p = xor_sets(a_p, c_p)
    rho_set, _ = v8c_rho_and_ties(b_p, d_p)
    g = compute_G_from_r(rho_set)
    return {
        "a": set(b_p),
        "b": xor_sets(a_p, g),
        "c": xor_sets(c_p, g),
    }


def serialize_frame(model: str, state: State) -> bytes:
    layers = ("a", "b") if model == "v8" else ("a", "b", "c")
    lines: List[str] = []
    for layer in layers:
        for x, y, d in sorted(state[layer], key=edge_key):
            lines.append(f"{layer},{x},{y},{d}\n")
    return "".join(lines).encode("utf-8")


def frame_sha256(model: str, state: State) -> str:
    return hashlib.sha256(serialize_frame(model, state)).hexdigest()


def state_equal(model: str, s1: State, s2: State) -> bool:
    layers = ("a", "b") if model == "v8" else ("a", "b", "c")
    return all(s1[l] == s2[l] for l in layers)


def hamming_distance(model: str, s1: State, s2: State) -> Tuple[int, Dict[str, int]]:
    layers = ("a", "b") if model == "v8" else ("a", "b", "c")
    per_layer = {l: len(s1[l] ^ s2[l]) for l in layers}
    return sum(per_layer.values()), per_layer


def parse_edges(items: List[List]) -> Set[Edge]:
    out: Set[Edge] = set()
    for item in items:
        x, y, d = int(item[0]), int(item[1]), str(item[2])
        if d not in ("h", "n"):
            raise ValueError(f"Invalid edge direction: {item}")
        e = (x, y, d)
        if e in out:
            raise ValueError(f"Duplicate edge in initial layer: {item}")
        out.add(e)
    return out


def cross_check_frame(
    model: str,
    state: State,
    r_or_rho: Set[Edge],
    tie_set: Set[Edge] | None,
    probes_at_t: List[Tuple[int, int, str]],
) -> List[str]:
    """Independent cross-check using direct face-walk 3-vote tuples."""
    errors: List[str] = []
    a = state["a"]
    d = xor_sets(state["b"], state["c"]) if model == "v8c" else None

    # 1. Check all probes directly via vote3_direct
    for e in probes_at_t:
        va = vote3_direct(a, e)
        if model == "v8":
            expected_r = 1 if sum(va) >= 2 else 0
            actual_r = 1 if e in r_or_rho else 0
            if expected_r != actual_r:
                errors.append(f"probe v8 maj3 mismatch at {e}: {expected_r} vs {actual_r}")
        else:
            assert d is not None
            vd = vote3_direct(d, e)
            votes = sum(va) + sum(vd)
            expected_rho = 1 if votes >= 4 else 0
            actual_rho = 1 if e in r_or_rho else 0
            if expected_rho != actual_rho:
                errors.append(f"probe v8c vote6 mismatch at {e}: {expected_rho} vs {actual_rho}")
            if tie_set is not None:
                expected_tie = (votes == 3)
                actual_tie = (e in tie_set)
                if expected_tie != actual_tie:
                    errors.append(f"probe v8c tie mismatch at {e}: {expected_tie} vs {actual_tie}")

    # 2. Check all candidate edges in r_or_rho and (if v8c) tie_set
    if model == "v8":
        for e in r_or_rho:
            if sum(vote3_direct(a, e)) < 2:
                errors.append(f"v8 r_set false positive at {e}")
    else:
        assert d is not None and tie_set is not None
        for e in r_or_rho:
            if sum(vote3_direct(a, e)) + sum(vote3_direct(d, e)) < 4:
                errors.append(f"v8c rho_set false positive at {e}")
        for e in tie_set:
            if sum(vote3_direct(a, e)) + sum(vote3_direct(d, e)) != 3:
                errors.append(f"v8c tie_set false positive at {e}")
        if r_or_rho & tie_set:
            errors.append("v8c rho_set and tie_set overlap")

    return errors


def main() -> None:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    input_dir = os.path.join(base_dir, "input")
    cases_path = os.path.join(input_dir, "cases.csv")
    inputs_path = os.path.join(input_dir, "inputs.json")
    design_path = os.path.join(input_dir, "DESIGN.md")

    with open(cases_path, "r", encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))
    with open(inputs_path, "r", encoding="utf-8") as f:
        raw_inputs = json.load(f)

    inputs_by_id: Dict[str, dict] = {}
    for rec in raw_inputs:
        rid = rec["id"]
        if rid in inputs_by_id:
            raise ValueError(f"Duplicate input id: {rid}")
        inputs_by_id[rid] = rec

    if len(cases) != len(inputs_by_id):
        raise ValueError(f"Count mismatch: cases={len(cases)}, inputs={len(inputs_by_id)}")

    # Validate consistency between cases.csv and inputs.json
    input_validation = {
        "cases_count": len(cases),
        "inputs_count": len(inputs_by_id),
        "sha256": {
            "DESIGN.md": sha256_file(design_path),
            "cases.csv": sha256_file(cases_path),
            "inputs.json": sha256_file(inputs_path),
        },
        "duplicate_events_same_frame_same_edge": 0,
        "events_outside_tmax": 0,
        "probes_outside_tmax": 0,
        "model_mismatches": 0,
        "control_mismatches": 0,
    }

    # First pass: run all trajectories and store raw states for d_H computation
    frame_hash_lines: List[str] = []
    trajectories_summary: List[dict] = []
    stored_states: Dict[str, List[State]] = {}

    total_frames = 0
    roundtrip_failures = 0
    odd_face_swap_failures = 0
    cross_check_failures = 0
    total_tie_edge_frames = 0

    cases_by_id = {row["id"]: row for row in cases}

    for row in cases:
        cid = row["id"]
        model = row["model"]
        suite = row["suite"]
        group = row["group"]
        control = row["control"]
        t_max = int(row["t_max"])
        rec = inputs_by_id[cid]

        if rec["model"] != model:
            input_validation["model_mismatches"] += 1
        if control and control not in cases_by_id:
            input_validation["control_mismatches"] += 1
        elif control and cases_by_id[control]["model"] != model:
            input_validation["control_mismatches"] += 1

        if model == "v8":
            state: State = {
                "a": parse_edges(rec["initial"]["a"]),
                "b": parse_edges(rec["initial"]["b"]),
            }
        elif model == "v8c":
            state = {
                "a": parse_edges(rec["initial"]["a"]),
                "b": parse_edges(rec["initial"]["b"]),
                "c": parse_edges(rec["initial"]["c"]),
            }
        else:
            raise ValueError(f"Unknown model: {model}")

        events_by_t: Dict[int, List[Tuple[str, Edge]]] = defaultdict(list)
        seen_events_in_t: Dict[int, Set[Tuple[str, Edge]]] = defaultdict(set)
        for ev in rec["events"]:
            et, elayer, ex, ey, edir = int(ev[0]), str(ev[1]), int(ev[2]), int(ev[3]), str(ev[4])
            if et < 0 or et > t_max:
                input_validation["events_outside_tmax"] += 1
            key = (elayer, (ex, ey, edir))
            if key in seen_events_in_t[et]:
                input_validation["duplicate_events_same_frame_same_edge"] += 1
            seen_events_in_t[et].add(key)
            events_by_t[et].append(key)

        probes_by_t: Dict[int, List[Edge]] = defaultdict(list)
        for pr in rec["probes"]:
            pt, px, py, pd = int(pr[0]), int(pr[1]), int(pr[2]), str(pr[3])
            if pt < 0 or pt > t_max:
                input_validation["probes_outside_tmax"] += 1
            probes_by_t[pt].append((px, py, pd))

        traj_states: List[State] = []
        counts_per_frame: List[Dict[str, int]] = []
        odd_counts_per_frame: List[Dict[str, int]] = []
        odd_coords_sample_max = 0
        non_empty_odd_frames: List[dict] = []
        tie_counts_per_frame: List[int] = []
        tie_edges_by_frame: List[List[List]] = []
        probes_out: List[dict] = []
        rt_fail_t: List[int] = []
        swap_fail_t: List[int] = []
        cc_errors: List[str] = []

        for t in range(t_max + 1):
            # 1. Inject all events at frame t together via XOR
            for elayer, edge in events_by_t.get(t, []):
                if edge in state[elayer]:
                    state[elayer].remove(edge)
                else:
                    state[elayer].add(edge)

            # Save snapshot for d_H
            layers = ("a", "b") if model == "v8" else ("a", "b", "c")
            snapshot = {l: set(state[l]) for l in layers}
            traj_states.append(snapshot)

            # 2. Frame hash
            digest = frame_sha256(model, state)
            frame_hash_lines.append(f"{digest}  {cid}/{t}\n")
            total_frames += 1

            # 3. Odd faces before step
            pa_before = odd_faces(state["a"])
            pb_before = odd_faces(state["b"])
            odd_entry: Dict[str, int] = {
                "a": len(pa_before),
                "b": len(pb_before),
            }
            if model == "v8c":
                pc_before = odd_faces(state["c"])
                odd_entry["c"] = len(pc_before)
            odd_counts_per_frame.append(odd_entry)
            if pa_before or pb_before:
                non_empty_odd_frames.append({
                    "t": t,
                    "a": sorted([list(f) for f in pa_before]),
                    "b": sorted([list(f) for f in pb_before]),
                })
                odd_coords_sample_max = max(odd_coords_sample_max, len(pa_before), len(pb_before))

            counts_per_frame.append({l: len(state[l]) for l in layers})

            # 4. One event-free forward step + inverse step
            tie_set: Set[Edge] | None = None
            if model == "v8":
                next_state, r_or_rho = step_v8(state)
                back_state = inv_v8(next_state)
            else:
                next_state, r_or_rho, tie_set = step_v8c(state)
                back_state = inv_v8c(next_state)
                tie_counts_per_frame.append(len(tie_set))
                total_tie_edge_frames += len(tie_set)
                tie_edges_by_frame.append(
                    [[x, y, d] for x, y, d in sorted(tie_set, key=edge_key)]
                )

            if not state_equal(model, state, back_state):
                roundtrip_failures += 1
                rt_fail_t.append(t)

            # 5. Odd-face swap check between before and after (a, b)
            pa_after = odd_faces(next_state["a"])
            pb_after = odd_faces(next_state["b"])
            if not (pa_after == pb_before and pb_after == pa_before):
                odd_face_swap_failures += 1
                swap_fail_t.append(t)

            # 6. Probes at frame t
            probes_at_t = probes_by_t.get(t, [])
            for e in probes_at_t:
                raw_a = 1 if e in state["a"] else 0
                rev = 1 if e in r_or_rho else 0
                probes_out.append({
                    "t": t,
                    "x": e[0],
                    "y": e[1],
                    "dir": e[2],
                    "raw_a": raw_a,
                    "r" if model == "v8" else "rho": rev,
                })

            # 7. Cross-check
            errs = cross_check_frame(model, state, r_or_rho, tie_set, probes_at_t)
            if errs:
                cross_check_failures += len(errs)
                cc_errors.extend([f"t={t}: {msg}" for msg in errs])

            # 8. Advance if not last frame
            if t < t_max:
                state = next_state

        stored_states[cid] = traj_states
        traj_dict = {
            "id": cid,
            "model": model,
            "suite": suite,
            "group": group,
            "control": control,
            "t_max": t_max,
            "counts": counts_per_frame,
            "odd_counts": odd_counts_per_frame,
            "odd_coords_ab_frames": non_empty_odd_frames,
            "probes": probes_out,
            "roundtrip_fail_t": rt_fail_t,
            "odd_face_swap_fail_t": swap_fail_t,
            "cross_check_errors": cc_errors,
            "d_H": None,
            "d_H_by_layer": None,
        }
        if model == "v8c":
            traj_dict["tie_counts"] = tie_counts_per_frame
            traj_dict["tie_edges_by_frame"] = tie_edges_by_frame
            traj_dict["tie_total_edge_frames"] = sum(tie_counts_per_frame)
            traj_dict["tie_max_in_frame"] = max(tie_counts_per_frame) if tie_counts_per_frame else 0
        trajectories_summary.append(traj_dict)

    # Second pass: compute d_H against control
    for traj in trajectories_summary:
        ctrl = traj["control"]
        if not ctrl:
            continue
        model = traj["model"]
        t_max = traj["t_max"]
        own_states = stored_states[traj["id"]]
        ctrl_states = stored_states[ctrl]
        if len(ctrl_states) < t_max + 1:
            raise ValueError(
                f"Control {ctrl} shorter than {traj['id']} (t_max={t_max})"
            )
        dh_seq: List[int] = []
        dh_layers_seq: List[Dict[str, int]] = []
        for t in range(t_max + 1):
            dh, per_layer = hamming_distance(model, own_states[t], ctrl_states[t])
            dh_seq.append(dh)
            dh_layers_seq.append(per_layer)
        traj["d_H"] = dh_seq
        traj["d_H_by_layer"] = dh_layers_seq

    # Write blind_frames.sha256
    frames_path = os.path.join(base_dir, "blind_frames.sha256")
    with open(frames_path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(frame_hash_lines)

    # Write blind_summary.json
    summary = {
        "environment": {
            "python_version": sys.version,
            "platform": platform.platform(),
        },
        "input_validation": input_validation,
        "totals": {
            "trajectories": len(trajectories_summary),
            "frames": total_frames,
            "roundtrip_failures": roundtrip_failures,
            "odd_face_swap_failures": odd_face_swap_failures,
            "cross_check_failures": cross_check_failures,
            "v8c_tie_total_edge_frames": total_tie_edge_frames,
        },
        "trajectories": trajectories_summary,
    }
    summary_path = os.path.join(base_dir, "blind_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(
        f"DONE trajectories={len(trajectories_summary)} frames={total_frames} "
        f"rt_fail={roundtrip_failures} swap_fail={odd_face_swap_failures} "
        f"cc_fail={cross_check_failures} v8c_tie_total={total_tie_edge_frames}"
    )


if __name__ == "__main__":
    main()
