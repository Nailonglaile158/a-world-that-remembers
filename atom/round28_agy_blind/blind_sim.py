#!/usr/bin/env python3
"""Independent black-box implementation of R28 edge-field dynamics (SPEC.md).

Pure Python 3 standard library only.
No absolute coordinate dependence, no global clock/parity, no boundary wrapping.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Set, Tuple

Edge = Tuple[int, int, str]  # (x, y, 'h' | 'n')
Vertex = Tuple[int, int]
FieldState = Dict[str, Set[Edge]]  # layer -> set of active edges
State = Dict[str, FieldState]  # field ('H' | 'V') -> FieldState


def face_boundary(wx: int, wy: int) -> Tuple[Edge, Edge, Edge, Edge]:
    """Return the 4 boundary edges of face F(w) with SW corner w=(wx, wy)."""
    return (
        (wx, wy, "h"),
        (wx + 1, wy, "n"),
        (wx, wy + 1, "h"),
        (wx, wy, "n"),
    )


def adjacent_faces(edge: Edge) -> Tuple[Vertex, Vertex]:
    """Return the two SW corners of faces adjacent to edge f."""
    x, y, d = edge
    if d == "h":
        return (x, y), (x, y - 1)
    if d == "n":
        return (x, y), (x - 1, y)
    raise ValueError(f"Unknown edge direction: {d!r}")


def face_parity_set(layer: Set[Edge]) -> Set[Vertex]:
    """Return the set of faces (SW corners) with odd boundary parity in `layer`."""
    counts: Dict[Vertex, int] = defaultdict(int)
    for e in layer:
        for f in adjacent_faces(e):
            counts[f] ^= 1
    return {f for f, p in counts.items() if p}


def edge_votes(edge: Edge, layer: Set[Edge], odd_faces: Set[Vertex]) -> Tuple[int, int, int]:
    """Compute V_f(s) = (s[f], other3_XOR_face1, other3_XOR_face2).

    Note: for any adjacent face F, (xor of all 4 edges) == odd_faces indicator.
    So (xor of the other 3 edges) == (odd_faces indicator) ^ s[f].
    We compute it directly from the other 3 edges to stay faithful to SPEC.md.
    """
    sf = 1 if edge in layer else 0
    f1, f2 = adjacent_faces(edge)
    v1 = 0
    for e in face_boundary(f1[0], f1[1]):
        if e != edge and e in layer:
            v1 ^= 1
    v2 = 0
    for e in face_boundary(f2[0], f2[1]):
        if e != edge and e in layer:
            v2 ^= 1
    return sf, v1, v2


def reconcile_layer_single(a: Set[Edge]) -> Set[Edge]:
    """v9 / v10: q[f] = majority of 3 votes V_f(a) (>= 2 ones)."""
    if not a:
        return set()
    candidates: Set[Edge] = set()
    for e in a:
        candidates.add(e)
        for fw, fy in adjacent_faces(e):
            for be in face_boundary(fw, fy):
                candidates.add(be)
    q: Set[Edge] = set()
    for e in candidates:
        s0, s1, s2 = edge_votes(e, a, set())
        if s0 + s1 + s2 >= 2:
            q.add(e)
    return q


def reconcile_layer_dual(a: Set[Edge], d: Set[Edge]) -> Set[Edge]:
    """v9c / v10c: q[f] = 1 iff sum(V_f(a)) + sum(V_f(d)) >= 4 (3-3 tie -> 0)."""
    if not a and not d:
        return set()
    candidates: Set[Edge] = set()
    for layer in (a, d):
        for e in layer:
            candidates.add(e)
            for fw, fy in adjacent_faces(e):
                for be in face_boundary(fw, fy):
                    candidates.add(be)
    q: Set[Edge] = set()
    for e in candidates:
        a0, a1, a2 = edge_votes(e, a, set())
        d0, d1, d2 = edge_votes(e, d, set())
        if a0 + a1 + a2 + d0 + d1 + d2 >= 4:
            q.add(e)
    return q


def compute_q(field_state: FieldState, has_c: bool) -> Set[Edge]:
    """Compute reconciled q edge set for a single field."""
    a = field_state["a"]
    if has_c:
        d = field_state["b"] ^ field_state["c"]
        return reconcile_layer_dual(a, d)
    return reconcile_layer_single(a)


def _basis(field: str) -> Tuple[Tuple[int, int], Tuple[int, int], str, str]:
    """Return (e_vec, u_vec, e_dir, u_dir) for field H or V."""
    if field == "H":
        return (1, 0), (0, 1), "h", "n"
    if field == "V":
        return (0, 1), (1, 0), "n", "h"
    raise ValueError(f"Unknown field: {field!r}")


def _q_at(q: Set[Edge], vx: int, vy: int, d: str) -> int:
    return 1 if (vx, vy, d) in q else 0


def compute_psi(q: Set[Edge], field: str) -> Set[Vertex]:
    """Compute vertex set where psi(v) == 1 for the given field.

    C(v) = D U (1 + L)(1 + R)
    psi(v) = L2 L (1 + D) + R R2 + C(v) + C(v - e)
    """
    if not q:
        return set()
    (ex, ey), (ux, uy), ed, ud = _basis(field)

    # Candidate vertices where any quadratic/quartic term can be 1:
    #   L2 & L: q_e(v-2e)=1 and q_e(v-e)=1 -> v = p + 2e or p + e
    #   R & R2: q_e(v)=1 and q_e(v+e)=1    -> v = p or p - e
    #   C(v):   q_u(v)=1 and q_u(v-u)=1    -> v = p or p + u
    #   C(v-e): C(w)=1 with w = v - e      -> v = w + e
    c_verts: Set[Vertex] = set()
    cand_c: Set[Vertex] = set()
    cand_psi: Set[Vertex] = set()
    for px, py, pd in q:
        if pd == ud:
            cand_c.add((px, py))
            cand_c.add((px + ux, py + uy))
        elif pd == ed:
            cand_psi.add((px + ex, py + ey))
            cand_psi.add((px + 2 * ex, py + 2 * ey))
            cand_psi.add((px, py))
            cand_psi.add((px - ex, py - ey))

    for vx, vy in cand_c:
        d_bit = _q_at(q, vx - ux, vy - uy, ud)
        u_bit = _q_at(q, vx, vy, ud)
        l_bit = _q_at(q, vx - ex, vy - ey, ed)
        r_bit = _q_at(q, vx, vy, ed)
        if d_bit and u_bit and (not l_bit) and (not r_bit):
            c_verts.add((vx, vy))
            cand_psi.add((vx, vy))
            cand_psi.add((vx + ex, vy + ey))

    psi: Set[Vertex] = set()
    for vx, vy in cand_psi:
        l2 = _q_at(q, vx - 2 * ex, vy - 2 * ey, ed)
        l = _q_at(q, vx - ex, vy - ey, ed)
        r = _q_at(q, vx, vy, ed)
        r2 = _q_at(q, vx + ex, vy + ey, ed)
        d_bit = _q_at(q, vx - ux, vy - uy, ud)
        c0 = 1 if (vx, vy) in c_verts else 0
        cm = 1 if (vx - ex, vy - ey) in c_verts else 0
        val = (l2 & l & (1 ^ d_bit)) ^ (r & r2) ^ c0 ^ cm
        if val:
            psi.add((vx, vy))
    return psi


def compute_phi(
    q_by_field: Dict[str, Set[Edge]], is_v10: bool
) -> Dict[str, Set[Vertex]]:
    """Compute phi_H (and phi_V for v10/v10c) vertex sets."""
    phi_h = compute_psi(q_by_field["H"], "H")
    if not is_v10:
        return {"H": phi_h}

    q_h = q_by_field["H"]
    q_v = q_by_field["V"]
    phi_v = compute_psi(q_v, "V")

    # Cross-field coupling:
    # m(v)   = q_V,n(v + E - N)
    # I_H(v) = m(v) q_H,h(v - E) q_H,h(v)
    # I_V(v) = m(v) q_V,n(v - N) q_V,n(v)
    # phi_H(v) = psi_H(v) ^ I_H(v - E) ^ I_V(v)
    # phi_V(v) = psi_V(v) ^ I_H(v) ^ I_V(v + N)
    i_h: Set[Vertex] = set()
    i_v: Set[Vertex] = set()
    for px, py, pd in q_v:
        if pd == "n":
            # v + (1, -1) = (px, py) => v = (px - 1, py + 1)
            vx, vy = px - 1, py + 1
            if (vx - 1, vy, "h") in q_h and (vx, vy, "h") in q_h:
                i_h.add((vx, vy))
            if (vx, vy - 1, "n") in q_v and (vx, vy, "n") in q_v:
                i_v.add((vx, vy))

    phi_h_out = set(phi_h)
    for vx, vy in i_h:
        phi_h_out ^= {(vx + 1, vy)}  # I_H(v - E) = 1 at w = v + E
    for vx, vy in i_v:
        phi_h_out ^= {(vx, vy)}  # I_V(v)

    phi_v_out = set(phi_v)
    for vx, vy in i_h:
        phi_v_out ^= {(vx, vy)}  # I_H(v)
    for vx, vy in i_v:
        phi_v_out ^= {(vx, vy - 1)}  # I_V(v + N) = 1 at w = v - N

    return {"H": phi_h_out, "V": phi_v_out}


def compute_g(phi: Set[Vertex]) -> Set[Edge]:
    """Compute g[f] = phi(v) ^ phi(w) for every edge f={v, w}."""
    g: Set[Edge] = set()
    for vx, vy in phi:
        # Incident edges to vertex (vx, vy):
        #   (vx, vy, 'h'), (vx - 1, vy, 'h'), (vx, vy, 'n'), (vx, vy - 1, 'n')
        for e in ((vx, vy, "h"), (vx - 1, vy, "h"), (vx, vy, "n"), (vx, vy - 1, "n")):
            if e in g:
                g.remove(e)
            else:
                g.add(e)
    return g


def step_state(state: State, model: str) -> State:
    """Advance `state` by one logical step according to `model`."""
    is_v10 = model in ("v10", "v10c")
    has_c = model in ("v9c", "v10c")
    fields = ("H", "V") if is_v10 else ("H",)

    q_by_field = {f: compute_q(state[f], has_c) for f in fields}
    phi_by_field = compute_phi(q_by_field, is_v10)

    new_state: State = {}
    for f in fields:
        g = compute_g(phi_by_field[f])
        old = state[f]
        if has_c:
            new_state[f] = {
                "a": g ^ old["b"],
                "b": set(old["a"]),
                "c": old["c"] ^ g,
            }
        else:
            new_state[f] = {
                "a": g ^ old["b"],
                "b": set(old["a"]),
            }
    return new_state


def inverse_step_state(state: State, model: str) -> State:
    """Exact inverse step assuming clean algebra (d=b^c preserved).

    For v9/v10:  a = b', compute g from a, then b = a' ^ g.
    For v9c/v10c: a = b', d = b^c = a'^c', compute g from (a, d),
                  then b = a'^g, c = c'^g.
    """
    is_v10 = model in ("v10", "v10c")
    has_c = model in ("v9c", "v10c")
    fields = ("H", "V") if is_v10 else ("H",)

    q_by_field: Dict[str, Set[Edge]] = {}
    for f in fields:
        cur = state[f]
        a_old = cur["b"]
        if has_c:
            d_old = cur["a"] ^ cur["c"]
            q_by_field[f] = reconcile_layer_dual(a_old, d_old)
        else:
            q_by_field[f] = reconcile_layer_single(a_old)

    phi_by_field = compute_phi(q_by_field, is_v10)
    prev_state: State = {}
    for f in fields:
        g = compute_g(phi_by_field[f])
        cur = state[f]
        if has_c:
            prev_state[f] = {
                "a": set(cur["b"]),
                "b": cur["a"] ^ g,
                "c": cur["c"] ^ g,
            }
        else:
            prev_state[f] = {
                "a": set(cur["b"]),
                "b": cur["a"] ^ g,
            }
    return prev_state


def parse_initial(initial_json: str, model: str) -> State:
    """Parse initial JSON string from cases_blind.csv into State."""
    raw = json.loads(initial_json)
    is_v10 = model in ("v10", "v10c")
    has_c = model in ("v9c", "v10c")
    expected_fields = ("H", "V") if is_v10 else ("H",)
    expected_layers = ("a", "b", "c") if has_c else ("a", "b")

    if tuple(sorted(raw.keys())) != tuple(sorted(expected_fields)):
        raise ValueError(f"Model {model}: expected fields {expected_fields}, got {list(raw.keys())}")

    state: State = {}
    for f in expected_fields:
        fraw = raw[f]
        if tuple(sorted(fraw.keys())) != tuple(sorted(expected_layers)):
            raise ValueError(
                f"Model {model} field {f}: expected layers {expected_layers}, got {list(fraw.keys())}"
            )
        fstate: FieldState = {}
        for lyr in expected_layers:
            edges: Set[Edge] = set()
            for item in fraw[lyr]:
                if len(item) != 3 or item[2] not in ("h", "n"):
                    raise ValueError(f"Invalid edge {item!r}")
                e = (int(item[0]), int(item[1]), item[2])
                if e in edges:
                    raise ValueError(f"Duplicate edge {e!r} in {f}.{lyr}")
                edges.add(e)
            fstate[lyr] = edges
        state[f] = fstate
    return state


def encode_frame(state: State, model: str) -> bytes:
    """Encode raw active edges to canonical UTF-8 bytes per SPEC.md."""
    is_v10 = model in ("v10", "v10c")
    has_c = model in ("v9c", "v10c")
    fields = ("H", "V") if is_v10 else ("H",)
    layers = ("a", "b", "c") if has_c else ("a", "b")

    lines: List[str] = []
    for f in fields:
        fstate = state[f]
        for lyr in layers:
            for x, y, d in sorted(fstate[lyr]):
                lines.append(f"{f},{lyr},{x},{y},{d}\n")
    return "".join(lines).encode("utf-8")


def frame_sha256(state: State, model: str) -> str:
    return hashlib.sha256(encode_frame(state, model)).hexdigest()


def run_blind(csv_path: Path, out_sha_path: Path) -> dict:
    """Run all cases from cases_blind.csv, write blind_frames.sha256, and check invariants."""
    stats = {
        "cases": 0,
        "frames": 0,
        "by_model": defaultdict(int),
        "frames_by_model": defaultdict(int),
        "empty_frames": 0,
        "parity_odd_initial_cases": [],
        "parity_change_events": [],
        "roundtrip_failures": [],
        "abc_invariant_initial_violations": [],
        "abc_invariant_changes": [],
        "v9_v9c_projection_checks": 0,
        "v9_v9c_projection_mismatches": [],
        "v10_v10c_projection_checks": 0,
        "v10_v10c_projection_mismatches": [],
        "q_differs_from_a_cases": [],
        "tie_votes_observed": 0,
    }

    # Track orbits keyed by (base_model, t_max, initial_ab_signature) to cross-check v9 vs v9c, v10 vs v10c
    ab_orbits: Dict[Tuple[str, str, str], List[Tuple[str, str]]] = defaultdict(list)

    out_lines: List[str] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cid = row["id"]
            model = row["model"]
            t_max = int(row["t_max"])
            state = parse_initial(row["initial"], model)

            stats["cases"] += 1
            stats["by_model"][model] += 1
            is_v10 = model in ("v10", "v10c")
            has_c = model in ("v9c", "v10c")
            fields = ("H", "V") if is_v10 else ("H",)
            layers = ("a", "b", "c") if has_c else ("a", "b")

            # Record initial properties
            init_parities = {
                (fl, lyr): face_parity_set(state[fl][lyr])
                for fl in fields
                for lyr in layers
            }
            if any(init_parities.values()):
                stats["parity_odd_initial_cases"].append(
                    {"id": cid, "model": model, "odd_counts": {f"{k[0]}.{k[1]}": len(v) for k, v in init_parities.items() if v}}
                )

            init_abc_diff = {}
            if has_c:
                for fl in fields:
                    diff = state[fl]["a"] ^ state[fl]["b"] ^ state[fl]["c"]
                    init_abc_diff[fl] = diff
                    if diff:
                        stats["abc_invariant_initial_violations"].append(
                            {"id": cid, "model": model, "field": fl, "size": len(diff)}
                        )

            ab_sig_obj = {
                fl: {
                    "a": sorted(state[fl]["a"]),
                    "b": sorted(state[fl]["b"]),
                }
                for fl in fields
            }
            base_model = model[:-1] if has_c else model
            ab_frames: List[str] = []

            for t in range(t_max + 1):
                raw_bytes = encode_frame(state, model)
                if not raw_bytes:
                    stats["empty_frames"] += 1
                digest = hashlib.sha256(raw_bytes).hexdigest()
                out_lines.append(f"{digest}  {cid}/{t}\n")
                stats["frames"] += 1
                stats["frames_by_model"][model] += 1

                # Capture (a, b) projection hash for v9/v9c and v10/v10c comparison
                proj_lines = []
                for fl in fields:
                    for lyr in ("a", "b"):
                        for x, y, d in sorted(state[fl][lyr]):
                            proj_lines.append(f"{fl},{lyr},{x},{y},{d}\n")
                ab_frames.append(hashlib.sha256("".join(proj_lines).encode("utf-8")).hexdigest())

                if t < t_max:
                    # Check q vs a
                    for fl in fields:
                        q = compute_q(state[fl], has_c)
                        if q != state[fl]["a"]:
                            stats["q_differs_from_a_cases"].append(
                                {"id": cid, "model": model, "t": t, "field": fl, "diff": len(q ^ state[fl]["a"])}
                            )

                    # Check parity evolution and c-invariant
                    prev_parities = {
                        (fl, lyr): face_parity_set(state[fl][lyr])
                        for fl in fields
                        for lyr in layers
                    }
                    next_state = step_state(state, model)

                    # Roundtrip reversibility check
                    back = inverse_step_state(next_state, model)
                    if back != state:
                        stats["roundtrip_failures"].append({"id": cid, "model": model, "t": t})

                    # Face parity conservation check (note a and b swap, so p(a')==p(b), p(b')==p(a), p(c')==p(c))
                    for fl in fields:
                        if face_parity_set(next_state[fl]["a"]) != prev_parities[(fl, "b")]:
                            stats["parity_change_events"].append(
                                {"id": cid, "model": model, "t": t, "field": fl, "layer": "a'!=b"}
                            )
                        if face_parity_set(next_state[fl]["b"]) != prev_parities[(fl, "a")]:
                            stats["parity_change_events"].append(
                                {"id": cid, "model": model, "t": t, "field": fl, "layer": "b'!=a"}
                            )
                        if has_c:
                            if face_parity_set(next_state[fl]["c"]) != prev_parities[(fl, "c")]:
                                stats["parity_change_events"].append(
                                    {"id": cid, "model": model, "t": t, "field": fl, "layer": "c'!=c"}
                                )
                            # Check (a ^ b ^ c) conservation (actually a'^b'^c' = (g^b)^a^(c^g) = a^b^c)
                            new_diff = next_state[fl]["a"] ^ next_state[fl]["b"] ^ next_state[fl]["c"]
                            if new_diff != init_abc_diff[fl]:
                                stats["abc_invariant_changes"].append(
                                    {"id": cid, "model": model, "t": t, "field": fl}
                                )

                    state = next_state

            # Compare projection with matching base/c case if initial a == b^c
            if not has_c or all(len(v) == 0 for v in init_abc_diff.values()):
                key = (base_model, str(t_max), json.dumps(ab_sig_obj, separators=(",", ":")))
                ab_orbits[key].append((cid, model, ab_frames))

    # Cross-check v9 vs v9c and v10 vs v10c projections
    for (base_model, t_max_s, _), entries in ab_orbits.items():
        by_m: Dict[str, List[Tuple[str, List[str]]]] = defaultdict(list)
        for cid, m, frames in entries:
            by_m[m].append((cid, frames))
        c_model = base_model + "c"
        if base_model in by_m and c_model in by_m:
            ref_cid, ref_frames = by_m[base_model][0]
            for c_cid, c_frames in by_m[c_model]:
                if base_model == "v9":
                    stats["v9_v9c_projection_checks"] += 1
                    if ref_frames != c_frames:
                        stats["v9_v9c_projection_mismatches"].append(
                            {"base_id": ref_cid, "c_id": c_cid}
                        )
                else:
                    stats["v10_v10c_projection_checks"] += 1
                    if ref_frames != c_frames:
                        stats["v10_v10c_projection_mismatches"].append(
                            {"base_id": ref_cid, "c_id": c_cid}
                        )

    out_sha_path.write_bytes("".join(out_lines).encode("utf-8"))
    # Convert defaultdicts for JSON serialization
    stats["by_model"] = dict(stats["by_model"])
    stats["frames_by_model"] = dict(stats["frames_by_model"])
    return stats


def main() -> None:
    root = Path(__file__).resolve().parent
    csv_path = root / "blind_input" / "cases_blind.csv"
    out_sha_path = root / "blind_frames.sha256"
    stats = run_blind(csv_path, out_sha_path)
    summary_path = root / "blind_work" / "selfcheck_stats.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_bytes(
        (json.dumps(stats, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    )
    print(f"Cases: {stats['cases']}, Frames: {stats['frames']}")
    print(f"By model: {stats['by_model']}")
    print(f"Empty frames: {stats['empty_frames']}")
    print(f"Initial odd-parity cases: {len(stats['parity_odd_initial_cases'])}")
    print(f"Parity change events (a'!=b, b'!=a, c'!=c): {len(stats['parity_change_events'])}")
    print(f"Roundtrip failures: {len(stats['roundtrip_failures'])}")
    print(f"abc!=0 initial violations: {len(stats['abc_invariant_initial_violations'])}")
    print(f"abc!=0 change events: {len(stats['abc_invariant_changes'])}")
    print(f"q!=a events: {len(stats['q_differs_from_a_cases'])}")
    print(f"v9 vs v9c projection checks: {stats['v9_v9c_projection_checks']}, mismatches: {len(stats['v9_v9c_projection_mismatches'])}")
    print(f"v10 vs v10c projection checks: {stats['v10_v10c_projection_checks']}, mismatches: {len(stats['v10_v10c_projection_mismatches'])}")
    print(f"Wrote: {out_sha_path}")


if __name__ == "__main__":
    main()
