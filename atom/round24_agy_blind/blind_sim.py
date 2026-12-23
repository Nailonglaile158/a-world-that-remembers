#!/usr/bin/env python3
"""
Round 24 Independent Blind Simulation Engine (blind_sim.py)
Pure Python 3 standard library implementation strictly following input/DESIGN.md.
"""

import csv
import hashlib
import json
import os
from collections import defaultdict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(BASE_DIR, "input")


def to_edge(x, y, d):
    if d not in ("h", "n"):
        raise ValueError(f"Invalid direction: {d!r}")
    return (int(x), int(y), d)


def edge_faces(e):
    """Return the two adjacent faces (F1, F2) for edge e."""
    x, y, d = e
    if d == "h":
        return ((x, y), (x, y - 1))
    else:
        return ((x, y), (x - 1, y))


def face_edges(f):
    """Return the 4 boundary edges of face F(x, y)."""
    x, y = f
    return (
        (x, y, "h"),
        (x + 1, y, "n"),
        (x, y + 1, "h"),
        (x, y, "n"),
    )


def face_parities(s):
    """Compute set of faces F(v) where p_s(v) == 1."""
    counts = defaultdict(int)
    for e in s:
        f1, f2 = edge_faces(e)
        counts[f1] += 1
        counts[f2] += 1
    return {f for f, c in counts.items() if c & 1}


def candidate_edges_for_review(*layers):
    """
    Return the exact finite superset of edges on the infinite plane that can
    possibly have a non-zero vote in V_f(s) for any s in layers.
    """
    faces = set()
    cands = set()
    for s in layers:
        for e in s:
            cands.add(e)
            f1, f2 = edge_faces(e)
            faces.add(f1)
            faces.add(f2)
    for f in faces:
        for e in face_edges(f):
            cands.add(e)
    return cands


def review_r_formula(a):
    """
    Compute r_f(a) using parity shortcut formula from DESIGN.md:
      r_h(w) = a[h(w)] ^ (p_a(w) & p_a(w-N))
      r_n(w) = a[n(w)] ^ (p_a(w) & p_a(w-E))
    """
    pa = face_parities(a)
    r = set(a)
    # Edges where p_a(F1) & p_a(F2) == 1 can flip a[f].
    # Such edges must lie on at least one odd face in pa.
    seen = set()
    for f in pa:
        for e in face_edges(f):
            if e in seen:
                continue
            seen.add(e)
            f1, f2 = edge_faces(e)
            if f1 in pa and f2 in pa:
                if e in r:
                    r.remove(e)
                else:
                    r.add(e)
    return r


def review_r_edge_direct(a, e):
    """Direct 3-vote tuple V_f(a) traversal without parity shortcut."""
    f1, f2 = edge_faces(e)
    v0 = 1 if e in a else 0
    v1 = 0
    for other in face_edges(f1):
        if other != e and other in a:
            v1 ^= 1
    v2 = 0
    for other in face_edges(f2):
        if other != e and other in a:
            v2 ^= 1
    return 1 if (v0 + v1 + v2) >= 2 else 0


def review_r_direct(a):
    """Compute entire r_f(a) set via direct face traversal."""
    cands = candidate_edges_for_review(a)
    return {e for e in cands if review_r_edge_direct(a, e) == 1}


def review_rho_formula(a, d):
    """
    Compute rho_f(a, d) using face parities:
      V_f(s) = (s[f], s[f]^p_s(F1), s[f]^p_s(F2))
    Returns (q_set, tie_set).
    """
    pa = face_parities(a)
    pd = face_parities(d)
    cands = candidate_edges_for_review(a, d)
    q = set()
    ties = set()
    for e in cands:
        f1, f2 = edge_faces(e)
        af = 1 if e in a else 0
        df = 1 if e in d else 0
        votes = (
            af
            + (af ^ (1 if f1 in pa else 0))
            + (af ^ (1 if f2 in pa else 0))
            + df
            + (df ^ (1 if f1 in pd else 0))
            + (df ^ (1 if f2 in pd else 0))
        )
        if votes >= 4:
            q.add(e)
        elif votes == 3:
            ties.add(e)
    return q, ties


def review_rho_edge_direct(a, d, e):
    """Direct 6-vote tuple (V_f(a), V_f(d)) traversal without parity shortcut."""
    f1, f2 = edge_faces(e)
    e1 = [x for x in face_edges(f1) if x != e]
    e2 = [x for x in face_edges(f2) if x != e]

    def v_tuple(s):
        v0 = 1 if e in s else 0
        v1 = 0
        for x in e1:
            if x in s:
                v1 ^= 1
        v2 = 0
        for x in e2:
            if x in s:
                v2 ^= 1
        return v0 + v1 + v2

    votes = v_tuple(a) + v_tuple(d)
    return (1 if votes >= 4 else 0), (votes == 3)


def review_rho_direct(a, d):
    """Compute entire rho_f(a, d) and tie set via direct face traversal."""
    cands = candidate_edges_for_review(a, d)
    q = set()
    ties = set()
    for e in cands:
        val, is_tie = review_rho_edge_direct(a, d, e)
        if val == 1:
            q.add(e)
        elif is_tie:
            ties.add(e)
    return q, ties


def psi_vertices(q):
    """
    Compute the exact set of vertices v where psi(v) == 1 under reviewed field q.
      L2=q_h(v-2E), L=q_h(v-E), R=q_h(v), R2=q_h(v+E)
      D=q_n(v-N), U=q_n(v), Dm=q_n(v-E-N), Um=q_n(v-E)
      C0(v) = D & U & (1^L) & (1^R)
      C0(v-E) = Dm & Um & (1^L2) & (1^L)
      psi(v) = (L2 & L & (1^D)) ^ (R & R2) ^ C0(v) ^ C0(v-E)
    """
    cands = set()
    for x, y, d in q:
        if d == "h":
            # q_h(w) can be L2, L, R, or R2 for vertices:
            cands.add((x + 2, y))
            cands.add((x + 1, y))
            cands.add((x, y))
            cands.add((x - 1, y))
        else:
            # q_n(w) can be D, U, Dm, or Um for vertices:
            cands.add((x, y + 1))
            cands.add((x, y))
            cands.add((x + 1, y + 1))
            cands.add((x + 1, y))

    active = set()
    for x, y in cands:
        L2 = 1 if (x - 2, y, "h") in q else 0
        L = 1 if (x - 1, y, "h") in q else 0
        R = 1 if (x, y, "h") in q else 0
        R2 = 1 if (x + 1, y, "h") in q else 0
        D = 1 if (x, y - 1, "n") in q else 0
        U = 1 if (x, y, "n") in q else 0
        Dm = 1 if (x - 1, y - 1, "n") in q else 0
        Um = 1 if (x - 1, y, "n") in q else 0
        c0_v = D & U & (1 ^ L) & (1 ^ R)
        c0_vm = Dm & Um & (1 ^ L2) & (1 ^ L)
        val = (L2 & L & (1 ^ D)) ^ (R & R2) ^ c0_v ^ c0_vm
        if val:
            active.add((x, y))
    return active


def operator_g(q):
    """Compute g[vw] = psi(v) ^ psi(w) for all edges on the infinite plane."""
    active = psi_vertices(q)
    g = set()
    for x, y in active:
        for e in (
            (x, y, "h"),
            (x - 1, y, "h"),
            (x, y, "n"),
            (x, y - 1, "n"),
        ):
            if e in g:
                g.remove(e)
            else:
                g.add(e)
    return g


def step_v9(a, b, return_meta=False):
    """H(a, b) = (G(a) ^ b, a)."""
    q = review_r_formula(a)
    g = operator_g(q)
    a_next = g ^ b
    b_next = set(a)
    if return_meta:
        return a_next, b_next, q, g
    return a_next, b_next


def inv_v9(a1, b1):
    """H_inv(c, d) = (d, c ^ G(d))."""
    q = review_r_formula(b1)
    g = operator_g(q)
    return set(b1), a1 ^ g


def step_v9c(a, b, c, return_meta=False):
    """
    d = b ^ c, q = rho(a, d), G6(a, d)
    H6(a, b, c) = (G6 ^ b, a, c ^ G6)
    """
    d = b ^ c
    q, ties = review_rho_formula(a, d)
    g = operator_g(q)
    a_next = g ^ b
    b_next = set(a)
    c_next = c ^ g
    if return_meta:
        return a_next, b_next, c_next, q, ties, g
    return a_next, b_next, c_next


def inv_v9c(a1, b1, c1):
    """
    H6_inv(a', b', c') = (b', a' ^ G6(b', a' ^ c'), c' ^ G6(b', a' ^ c'))
    """
    d = a1 ^ c1
    q, _ties = review_rho_formula(b1, d)
    g = operator_g(q)
    return set(b1), a1 ^ g, c1 ^ g


def serialize_frame(model, state):
    """Serialize raw edge sets per DESIGN.md specification."""
    layers = ("a", "b") if model == "v9" else ("a", "b", "c")
    parts = []
    for lname, s in zip(layers, state):
        for x, y, d in sorted(s, key=lambda e: (e[0], e[1], e[2])):
            parts.append(f"{lname},{x},{y},{d}\n")
    return "".join(parts).encode("utf-8")


def frame_sha256(model, state):
    return hashlib.sha256(serialize_frame(model, state)).hexdigest()


def d_h_distance(state1, state2):
    """Sum of layer-wise symmetric differences."""
    return sum(len(s1 ^ s2) for s1, s2 in zip(state1, state2))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_blind_reproduction():
    cases_path = os.path.join(INPUT_DIR, "cases.csv")
    inputs_path = os.path.join(INPUT_DIR, "inputs.json")
    design_path = os.path.join(INPUT_DIR, "DESIGN.md")
    zip_path = os.path.join(BASE_DIR, "AGY-blind.zip")

    with open(cases_path, "r", encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))
    with open(inputs_path, "r", encoding="utf-8") as f:
        inputs_list = json.load(f)
    inputs_by_id = {rec["id"]: rec for rec in inputs_list}

    frames_lines = []
    track_states = {}  # id -> list of raw states per t (for control d_H)

    totals = {
        "tracks": len(cases),
        "frames": 0,
        "v9_tracks": 0,
        "v9c_tracks": 0,
        "roundtrip_failures": 0,
        "swap_failures": 0,
        "cross_check_failures": 0,
        "v9c_tie_frames": 0,
        "v9c_tie_edge_instances": 0,
    }

    roundtrip_failure_details = []
    swap_failure_details = []
    cross_check_failure_details = []
    tracks_summary = []

    for row in cases:
        tid = row["id"]
        model = row["model"]
        suite = row["suite"]
        group = row["group"]
        control = row["control"].strip()
        t_max = int(row["t_max"])
        rec = inputs_by_id[tid]
        assert rec["model"] == model, f"Model mismatch for {tid}"

        if model == "v9":
            totals["v9_tracks"] += 1
            a = {to_edge(*e) for e in rec["initial"]["a"]}
            b = {to_edge(*e) for e in rec["initial"]["b"]}
            state = (a, b)
        elif model == "v9c":
            totals["v9c_tracks"] += 1
            a = {to_edge(*e) for e in rec["initial"]["a"]}
            b = {to_edge(*e) for e in rec["initial"]["b"]}
            c = {to_edge(*e) for e in rec["initial"]["c"]}
            state = (a, b, c)
        else:
            raise ValueError(f"Unknown model: {model}")

        events_by_t = defaultdict(list)
        for ev in rec["events"]:
            t_ev, layer, x, y, d = ev
            events_by_t[int(t_ev)].append((layer, to_edge(x, y, d)))

        probes_by_t = defaultdict(list)
        for pr in rec["probes"]:
            t_pr, x, y, d = pr
            probes_by_t[int(t_pr)].append(to_edge(x, y, d))

        history = []
        frame_records = []
        d_h_seq = []
        probe_records = []
        tie_counts_seq = []
        total_track_ties = 0
        track_rt_fail = 0
        track_swap_fail = 0
        track_xc_fail = 0

        for t in range(t_max + 1):
            totals["frames"] += 1

            # 1. Inject all events at frame t simultaneously via XOR
            if t in events_by_t:
                if model == "v9":
                    la, lb = set(state[0]), set(state[1])
                    for layer, edge in events_by_t[t]:
                        if layer == "a":
                            la ^= {edge}
                        elif layer == "b":
                            lb ^= {edge}
                        else:
                            raise ValueError(f"Bad layer {layer} for v9")
                    state = (la, lb)
                else:
                    la, lb, lc = set(state[0]), set(state[1]), set(state[2])
                    for layer, edge in events_by_t[t]:
                        if layer == "a":
                            la ^= {edge}
                        elif layer == "b":
                            lb ^= {edge}
                        elif layer == "c":
                            lc ^= {edge}
                        else:
                            raise ValueError(f"Bad layer {layer} for v9c")
                    state = (la, lb, lc)

            # Save snapshot (after events, before forward step)
            history.append(tuple(set(s) for s in state))

            # 2. Forward step, round-trip check, parity swap check, cross-check
            pa = face_parities(state[0])
            pb = face_parities(state[1])

            if model == "v9":
                a_next, b_next, q_set, _g = step_v9(state[0], state[1], return_meta=True)
                rt_a, rt_b = inv_v9(a_next, b_next)
                if rt_a != state[0] or rt_b != state[1]:
                    totals["roundtrip_failures"] += 1
                    track_rt_fail += 1
                    roundtrip_failure_details.append({"id": tid, "t": t, "model": model})

                pa_next = face_parities(a_next)
                pb_next = face_parities(b_next)
                if pa_next != pb or pb_next != pa:
                    totals["swap_failures"] += 1
                    track_swap_fail += 1
                    swap_failure_details.append({"id": tid, "t": t, "model": model})

                q_direct = review_r_direct(state[0])
                if q_direct != q_set:
                    totals["cross_check_failures"] += 1
                    track_xc_fail += 1
                    cross_check_failure_details.append({"id": tid, "t": t, "model": model, "diff": len(q_direct ^ q_set)})

                ties = set()
                next_state = (a_next, b_next)
            else:
                d_layer = state[1] ^ state[2]
                a_next, b_next, c_next, q_set, ties, _g = step_v9c(
                    state[0], state[1], state[2], return_meta=True
                )
                rt_a, rt_b, rt_c = inv_v9c(a_next, b_next, c_next)
                if rt_a != state[0] or rt_b != state[1] or rt_c != state[2]:
                    totals["roundtrip_failures"] += 1
                    track_rt_fail += 1
                    roundtrip_failure_details.append({"id": tid, "t": t, "model": model})

                pa_next = face_parities(a_next)
                pb_next = face_parities(b_next)
                if pa_next != pb or pb_next != pa:
                    totals["swap_failures"] += 1
                    track_swap_fail += 1
                    swap_failure_details.append({"id": tid, "t": t, "model": model})

                q_direct, ties_direct = review_rho_direct(state[0], d_layer)
                if q_direct != q_set or ties_direct != ties:
                    totals["cross_check_failures"] += 1
                    track_xc_fail += 1
                    cross_check_failure_details.append(
                        {
                            "id": tid,
                            "t": t,
                            "model": model,
                            "q_diff": len(q_direct ^ q_set),
                            "tie_diff": len(ties_direct ^ ties),
                        }
                    )

                if ties:
                    totals["v9c_tie_frames"] += 1
                    totals["v9c_tie_edge_instances"] += len(ties)
                total_track_ties += len(ties)
                tie_counts_seq.append(len(ties))
                next_state = (a_next, b_next, c_next)

            # 3. Frame SHA-256
            digest = frame_sha256(model, state)
            frames_lines.append(f"{digest}  {tid}/{t}\n")

            # 4. Probes (raw a and reviewed r / rho)
            if t in probes_by_t:
                for pe in probes_by_t[t]:
                    raw_a = 1 if pe in state[0] else 0
                    rev_q = 1 if pe in q_set else 0
                    probe_records.append(
                        {
                            "t": t,
                            "edge": [pe[0], pe[1], pe[2]],
                            "a": raw_a,
                            "q": rev_q,
                        }
                    )

            # 5. d_H vs control (if specified)
            dh = None
            if control:
                dh = d_h_distance(state, track_states[control][t])
                d_h_seq.append(dh)

            frame_info = {
                "t": t,
                "sha256": digest,
                "weights": [len(s) for s in state],
                "odd_faces_a": len(pa),
                "odd_faces_b": len(pb),
            }
            if model == "v9c":
                frame_info["ties_count"] = len(ties)
                if ties:
                    frame_info["ties_edges"] = [
                        [e[0], e[1], e[2]] for e in sorted(ties, key=lambda e: (e[0], e[1], e[2]))
                    ]
            if dh is not None:
                frame_info["d_H"] = dh
            frame_records.append(frame_info)

            # Advance to next frame (except after t_max)
            if t < t_max:
                state = next_state

        track_states[tid] = history

        tracks_summary.append(
            {
                "id": tid,
                "model": model,
                "suite": suite,
                "group": group,
                "control": control,
                "t_max": t_max,
                "events": rec["events"],
                "roundtrip_failures": track_rt_fail,
                "swap_failures": track_swap_fail,
                "cross_check_failures": track_xc_fail,
                "d_H_seq": d_h_seq if control else None,
                "d_H_min": min(d_h_seq) if d_h_seq else None,
                "d_H_max": max(d_h_seq) if d_h_seq else None,
                "d_H_unique": sorted(set(d_h_seq)) if d_h_seq else None,
                "ties_total": total_track_ties if model == "v9c" else None,
                "ties_seq": tie_counts_seq if model == "v9c" else None,
                "probes_count": len(probe_records),
                "probes_a_eq_q": sum(1 for p in probe_records if p["a"] == p["q"]),
                "probes_a_ne_q": sum(1 for p in probe_records if p["a"] != p["q"]),
                "probes_diff": [p for p in probe_records if p["a"] != p["q"]],
                "final_weights": frame_records[-1]["weights"],
                "init_weights": frame_records[0]["weights"],
                "init_odd_faces": [frame_records[0]["odd_faces_a"], frame_records[0]["odd_faces_b"]],
                "final_odd_faces": [frame_records[-1]["odd_faces_a"], frame_records[-1]["odd_faces_b"]],
            }
        )

    # Write blind_frames.sha256
    frames_path = os.path.join(BASE_DIR, "blind_frames.sha256")
    with open(frames_path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(frames_lines)

    # Build summary
    summary = {
        "input_sha256": {
            "AGY-blind.zip": sha256_file(zip_path),
            "input/DESIGN.md": sha256_file(design_path),
            "input/cases.csv": sha256_file(cases_path),
            "input/inputs.json": sha256_file(inputs_path),
        },
        "totals": totals,
        "roundtrip_failure_details": roundtrip_failure_details,
        "swap_failure_details": swap_failure_details,
        "cross_check_failure_details": cross_check_failure_details,
        "tracks": tracks_summary,
    }

    summary_path = os.path.join(BASE_DIR, "blind_summary.json")
    with open(summary_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("Blind reproduction complete.")
    print(json.dumps(totals, indent=2))
    print(f"Wrote {len(frames_lines)} lines to {frames_path}")
    print(f"Wrote summary to {summary_path}")


if __name__ == "__main__":
    run_blind_reproduction()
