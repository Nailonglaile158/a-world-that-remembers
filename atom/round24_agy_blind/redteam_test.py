#!/usr/bin/env python3
"""
Round 24 Independent Red-Team Stress Test Suite (redteam_test.py)
Fixed seed: 20261224
20 adversarial / stress test cases calling blind_sim.py directly.
Pure Python 3 standard library.
"""

import json
import os
import random

import blind_sim as bs

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SEED = 20261224


def cross_edges(x, y):
    """4 edges incident to vertex (x, y) — a valid p=0 vertex coboundary."""
    return {
        (x - 1, y, "h"),
        (x, y, "h"),
        (x, y - 1, "n"),
        (x, y, "n"),
    }


def make_star(x, y, kind):
    """
    Create a valid C-state star motif (a, b):
      - 'right': right-moving single star
      - 'left': left-moving single star
      - 'osc': stationary 2-vertex double-cross oscillator
    """
    if kind == "right":
        return cross_edges(x, y), cross_edges(x - 1, y)
    elif kind == "left":
        return cross_edges(x, y), cross_edges(x + 1, y)
    elif kind == "osc":
        return cross_edges(x, y) ^ cross_edges(x + 1, y), set()
    else:
        raise ValueError(f"Unknown star kind: {kind}")


def random_edge_in_box(rng, xmin, xmax, ymin, ymax):
    x = rng.randint(xmin, xmax)
    y = rng.randint(ymin, ymax)
    d = rng.choice(("h", "n"))
    return (x, y, d)


def random_multi_star_state(rng, n_stars, model):
    """
    Randomly place 3-5 stars near the origin so they interact/collide,
    producing a strictly legal C (for v9) or C+ (for v9c) state.
    """
    a, b = set(), set()
    placements = []
    # Mix of right-movers (left side), left-movers (right side), and oscillators (center)
    kinds_pool = ["right", "left", "osc"]
    for i in range(n_stars):
        kind = kinds_pool[i % 3] if i < 3 else rng.choice(kinds_pool)
        if kind == "right":
            x = rng.randint(-6, -1)
            y = rng.randint(-2, 2)
        elif kind == "left":
            x = rng.randint(1, 6)
            y = rng.randint(-2, 2)
        else:
            x = rng.randint(-2, 2)
            y = rng.randint(-2, 2)
        sa, sb = make_star(x, y, kind)
        a ^= sa
        b ^= sb
        placements.append({"kind": kind, "x": x, "y": y})
    if model == "v9":
        return (a, b), placements
    else:
        c = a ^ b
        return (a, b, c), placements


def pick_nearby_edge(rng, state):
    """Pick a random edge either in the active support or within 1 step of it."""
    active = set()
    for s in state:
        active |= s
    if not active or rng.random() < 0.35:
        return random_edge_in_box(rng, -5, 5, -3, 3)
    base = rng.choice(sorted(active))
    if rng.random() < 0.6:
        return base
    # Pick an edge sharing a face with base
    f1, f2 = bs.edge_faces(base)
    f = rng.choice((f1, f2))
    return rng.choice(bs.face_edges(f))


def run_group1_reversibility(rng):
    """5 random arbitrary non-legal 3-layer states (v9c), high tie density."""
    results = []
    configs = [
        ("RT01", -2, 2, -2, 2, 0.38, 16),
        ("RT02", -3, 3, -2, 2, 0.45, 16),
        ("RT03", -3, 3, -3, 3, 0.35, 15),
        ("RT04", -2, 2, -2, 2, 0.50, 20),
        ("RT05", -4, 4, -2, 2, 0.40, 15),
    ]
    for cid, xmin, xmax, ymin, ymax, density, steps in configs:
        all_edges = [
            (x, y, d)
            for x in range(xmin, xmax + 1)
            for y in range(ymin, ymax + 1)
            for d in ("h", "n")
        ]
        a = {e for e in all_edges if rng.random() < density}
        b = {e for e in all_edges if rng.random() < density}
        c = {e for e in all_edges if rng.random() < density}
        state = (a, b, c)

        init_odd = [len(bs.face_parities(a)), len(bs.face_parities(b))]
        init_c_diff = len(c ^ (a ^ b))
        rt_fail = 0
        swap_fail = 0
        xc_fail = 0
        ties_seq = []
        weights_seq = []
        counterexamples = []

        for t in range(steps + 1):
            pa = bs.face_parities(state[0])
            pb = bs.face_parities(state[1])
            d_layer = state[1] ^ state[2]
            a1, b1, c1, q, ties, _g = bs.step_v9c(state[0], state[1], state[2], return_meta=True)
            ra, rb, rc = bs.inv_v9c(a1, b1, c1)
            if ra != state[0] or rb != state[1] or rc != state[1] ^ d_layer:
                # Explicit raw comparison
                if ra != state[0] or rb != state[1] or rc != state[2]:
                    rt_fail += 1
                    if len(counterexamples) < 5:
                        counterexamples.append({"t": t, "type": "roundtrip"})
            elif ra != state[0] or rb != state[1] or rc != state[2]:
                rt_fail += 1
                if len(counterexamples) < 5:
                    counterexamples.append({"t": t, "type": "roundtrip"})

            pa1 = bs.face_parities(a1)
            pb1 = bs.face_parities(b1)
            if pa1 != pb or pb1 != pa:
                swap_fail += 1
                if len(counterexamples) < 5:
                    counterexamples.append({"t": t, "type": "parity_swap"})

            # Cross-check direct 6-vote traversal
            q_dir, t_dir = bs.review_rho_direct(state[0], d_layer)
            if q_dir != q or t_dir != ties:
                xc_fail += 1
                if len(counterexamples) < 5:
                    counterexamples.append({"t": t, "type": "cross_check"})

            ties_seq.append(len(ties))
            weights_seq.append([len(state[0]), len(state[1]), len(state[2])])
            if t < steps:
                state = (a1, b1, c1)

        passed = (rt_fail == 0 and swap_fail == 0 and xc_fail == 0)
        results.append(
            {
                "id": cid,
                "category": "reversibility_v9c_nonlegal",
                "model": "v9c",
                "steps": steps,
                "passed": passed,
                "init_odd_faces_ab": init_odd,
                "init_c_xor_ab_diff": init_c_diff,
                "roundtrip_failures": rt_fail,
                "swap_failures": swap_fail,
                "cross_check_failures": xc_fail,
                "ties_total": sum(ties_seq),
                "ties_max": max(ties_seq),
                "ties_min": min(ties_seq),
                "ties_seq": ties_seq,
                "init_weights": weights_seq[0],
                "final_weights": weights_seq[-1],
                "counterexamples": counterexamples,
            }
        )
    return results


def run_group2_single_injury_v9(rng):
    """5 random legal multi-star collisions (v9) + random 1-bit injury."""
    results = []
    for idx in range(5):
        cid = f"RT{6 + idx:02d}"
        n_stars = rng.randint(3, 5)
        steps = rng.randint(15, 20)
        t_inj = rng.randint(0, steps - 5)
        init_state, placements = random_multi_star_state(rng, n_stars, "v9")

        # Verify initial state is strictly in C
        assert not bs.face_parities(init_state[0]) and not bs.face_parities(init_state[1])

        # First evolve control to t_inj so we can pick a realistic active/nearby edge
        ctrl_state = tuple(set(s) for s in init_state)
        ctrl_hist = []
        for t in range(steps + 1):
            ctrl_hist.append(tuple(set(s) for s in ctrl_state))
            if t < steps:
                ctrl_state = bs.step_v9(ctrl_state[0], ctrl_state[1])

        inj_layer = rng.choice(("a", "b"))
        inj_edge = pick_nearby_edge(rng, ctrl_hist[t_inj])

        # Now run perturbed trajectory
        state = tuple(set(s) for s in init_state)
        rt_fail = 0
        swap_fail = 0
        dh_fail = 0
        dh_seq = []
        counterexamples = []

        for t in range(steps + 1):
            if t == t_inj:
                la, lb = set(state[0]), set(state[1])
                if inj_layer == "a":
                    la ^= {inj_edge}
                else:
                    lb ^= {inj_edge}
                state = (la, lb)

            dh = bs.d_h_distance(state, ctrl_hist[t])
            dh_seq.append(dh)
            expected_dh = 0 if t < t_inj else 1
            if dh != expected_dh:
                dh_fail += 1
                if len(counterexamples) < 5:
                    counterexamples.append({"t": t, "expected_d_H": expected_dh, "actual_d_H": dh})

            pa, pb = bs.face_parities(state[0]), bs.face_parities(state[1])
            a1, b1 = bs.step_v9(state[0], state[1])
            ra, rb = bs.inv_v9(a1, b1)
            if ra != state[0] or rb != state[1]:
                rt_fail += 1
            if bs.face_parities(a1) != pb or bs.face_parities(b1) != pa:
                swap_fail += 1

            if t < steps:
                state = (a1, b1)

        passed = (dh_fail == 0 and rt_fail == 0 and swap_fail == 0)
        results.append(
            {
                "id": cid,
                "category": "single_injury_multistar_v9",
                "model": "v9",
                "steps": steps,
                "n_stars": n_stars,
                "placements": placements,
                "injection": {"t": t_inj, "layer": inj_layer, "edge": list(inj_edge)},
                "passed": passed,
                "d_H_failures": dh_fail,
                "roundtrip_failures": rt_fail,
                "swap_failures": swap_fail,
                "d_H_seq": dh_seq,
                "ctrl_final_weights": [len(ctrl_hist[-1][0]), len(ctrl_hist[-1][1])],
                "counterexamples": counterexamples,
            }
        )
    return results


def run_group3_double_injury_v9c(rng):
    """6 random legal multi-star collisions (v9c, C+) + random 2-bit injury."""
    results = []
    # Mix of injury geometries to stress every corner case
    modes = [
        "same_edge_diff_layers",
        "same_face_adj_edges",
        "diff_layers_diff_edges",
        "same_layer_diff_edges",
        "arbitrary_active",
        "same_edge_diff_layers_ac",
    ]
    for idx, mode in enumerate(modes):
        cid = f"RT{11 + idx:02d}"
        n_stars = rng.randint(3, 5)
        steps = rng.randint(15, 20)
        t_inj = rng.randint(0, steps - 5)
        init_state, placements = random_multi_star_state(rng, n_stars, "v9c")

        # Verify strictly in C+
        assert not bs.face_parities(init_state[0]) and not bs.face_parities(init_state[1])
        assert init_state[2] == (init_state[0] ^ init_state[1])

        ctrl_state = tuple(set(s) for s in init_state)
        ctrl_hist = []
        for t in range(steps + 1):
            ctrl_hist.append(tuple(set(s) for s in ctrl_state))
            if t < steps:
                ctrl_state = bs.step_v9c(ctrl_state[0], ctrl_state[1], ctrl_state[2])

        # Select 2 distinct (layer, edge) flips
        e1 = pick_nearby_edge(rng, ctrl_hist[t_inj])
        if mode == "same_edge_diff_layers":
            l1, l2 = rng.sample(["a", "b", "c"], 2)
            flips = [(l1, e1), (l2, e1)]
        elif mode == "same_edge_diff_layers_ac":
            flips = [("a", e1), ("c", e1)]
        elif mode == "same_face_adj_edges":
            f1, f2 = bs.edge_faces(e1)
            f = rng.choice((f1, f2))
            others = [e for e in bs.face_edges(f) if e != e1]
            e2 = rng.choice(others)
            l1, l2 = rng.choice(["a", "b", "c"]), rng.choice(["a", "b", "c"])
            flips = [(l1, e1), (l2, e2)]
        elif mode == "same_layer_diff_edges":
            l1 = rng.choice(["a", "b", "c"])
            e2 = pick_nearby_edge(rng, ctrl_hist[t_inj])
            while e2 == e1:
                e2 = pick_nearby_edge(rng, ctrl_hist[t_inj])
            flips = [(l1, e1), (l1, e2)]
        else:
            l1, l2 = rng.choice(["a", "b", "c"]), rng.choice(["a", "b", "c"])
            e2 = pick_nearby_edge(rng, ctrl_hist[t_inj])
            while (l1, e1) == (l2, e2):
                e2 = pick_nearby_edge(rng, ctrl_hist[t_inj])
            flips = [(l1, e1), (l2, e2)]

        state = tuple(set(s) for s in init_state)
        rt_fail = 0
        swap_fail = 0
        dh_fail = 0
        dh_seq = []
        ties_seq = []
        counterexamples = []

        for t in range(steps + 1):
            if t == t_inj:
                la, lb, lc = set(state[0]), set(state[1]), set(state[2])
                for fl, fe in flips:
                    if fl == "a":
                        la ^= {fe}
                    elif fl == "b":
                        lb ^= {fe}
                    else:
                        lc ^= {fe}
                state = (la, lb, lc)

            dh = bs.d_h_distance(state, ctrl_hist[t])
            dh_seq.append(dh)
            expected_dh = 0 if t < t_inj else 2
            if dh != expected_dh:
                dh_fail += 1
                if len(counterexamples) < 5:
                    counterexamples.append({"t": t, "expected_d_H": expected_dh, "actual_d_H": dh})

            pa, pb = bs.face_parities(state[0]), bs.face_parities(state[1])
            a1, b1, c1, _q, ties, _g = bs.step_v9c(state[0], state[1], state[2], return_meta=True)
            ties_seq.append(len(ties))
            ra, rb, rc = bs.inv_v9c(a1, b1, c1)
            if ra != state[0] or rb != state[1] or rc != state[2]:
                rt_fail += 1
            if bs.face_parities(a1) != pb or bs.face_parities(b1) != pa:
                swap_fail += 1

            if t < steps:
                state = (a1, b1, c1)

        passed = (dh_fail == 0 and rt_fail == 0 and swap_fail == 0)
        results.append(
            {
                "id": cid,
                "category": "double_injury_multistar_v9c",
                "mode": mode,
                "model": "v9c",
                "steps": steps,
                "n_stars": n_stars,
                "placements": placements,
                "injection": {
                    "t": t_inj,
                    "flips": [[fl, fe[0], fe[1], fe[2]] for fl, fe in flips],
                },
                "passed": passed,
                "d_H_failures": dh_fail,
                "roundtrip_failures": rt_fail,
                "swap_failures": swap_fail,
                "ties_total": sum(ties_seq),
                "d_H_seq": dh_seq,
                "counterexamples": counterexamples,
            }
        )
    return results


def run_group4_boundary_exploration():
    """4 custom boundary & interference cases (v9)."""
    cases = []

    # RT17: Two adjacent double-cross oscillators on layer a (gap=1)
    a17 = (
        (cross_edges(-2, 0) ^ cross_edges(-1, 0))
        ^ (cross_edges(1, 0) ^ cross_edges(2, 0))
    )
    cases.append(("RT17", "adjacent_double_crosses_gap1", (a17, set()), 20))

    # RT18: Colinear head-on collision of right-mover and left-mover (dy=0)
    ra, rb = make_star(-4, 0, "right")
    la, lb = make_star(4, 0, "left")
    cases.append(("RT18", "headon_collision_dy0", (ra ^ la, rb ^ lb), 20))

    # RT19: Off-axis grazing head-on collision (dy=1)
    ra, rb = make_star(-4, 0, "right")
    la, lb = make_star(4, 1, "left")
    cases.append(("RT19", "grazing_collision_dy1", (ra ^ la, rb ^ lb), 20))

    # RT20: Symmetric 2x2 ring of 4 crosses hit by 2 opposite-moving stars
    ring_a = cross_edges(-1, -1) ^ cross_edges(1, -1) ^ cross_edges(-1, 1) ^ cross_edges(1, 1)
    r2a, r2b = make_star(-5, 0, "right")
    l2a, l2b = make_star(5, 0, "left")
    cases.append(("RT20", "ring_4cross_plus_headon_stars", (ring_a ^ r2a ^ l2a, r2b ^ l2b), 20))

    results = []
    for cid, name, init_state, steps in cases:
        state = (set(init_state[0]), set(init_state[1]))
        rt_fail = 0
        swap_fail = 0
        weights_seq = []
        odd_seq = []
        for t in range(steps + 1):
            pa, pb = bs.face_parities(state[0]), bs.face_parities(state[1])
            weights_seq.append([len(state[0]), len(state[1])])
            odd_seq.append([len(pa), len(pb)])
            a1, b1 = bs.step_v9(state[0], state[1])
            ra, rb = bs.inv_v9(a1, b1)
            if ra != state[0] or rb != state[1]:
                rt_fail += 1
            if bs.face_parities(a1) != pb or bs.face_parities(b1) != pa:
                swap_fail += 1
            if t < steps:
                state = (a1, b1)

        total_weights = [w[0] + w[1] for w in weights_seq]
        results.append(
            {
                "id": cid,
                "category": "boundary_interference_v9",
                "name": name,
                "model": "v9",
                "steps": steps,
                "passed": (rt_fail == 0 and swap_fail == 0),
                "roundtrip_failures": rt_fail,
                "swap_failures": swap_fail,
                "init_weights": weights_seq[0],
                "final_weights": weights_seq[-1],
                "max_total_weight": max(total_weights),
                "min_total_weight": min(total_weights),
                "weights_seq": weights_seq,
                "odd_faces_seq": odd_seq,
            }
        )
    return results


def main():
    rng = random.Random(SEED)
    g1 = run_group1_reversibility(rng)
    g2 = run_group2_single_injury_v9(rng)
    g3 = run_group3_double_injury_v9c(rng)
    g4 = run_group4_boundary_exploration()

    all_cases = g1 + g2 + g3 + g4
    passed_count = sum(1 for c in all_cases if c["passed"])
    failed_count = len(all_cases) - passed_count

    summary = {
        "seed": SEED,
        "total_cases": len(all_cases),
        "passed": passed_count,
        "failed": failed_count,
        "by_category": {
            "reversibility_v9c_nonlegal": {
                "total": len(g1),
                "passed": sum(1 for c in g1 if c["passed"]),
                "failed": sum(1 for c in g1 if not c["passed"]),
            },
            "single_injury_multistar_v9": {
                "total": len(g2),
                "passed": sum(1 for c in g2 if c["passed"]),
                "failed": sum(1 for c in g2 if not c["passed"]),
            },
            "double_injury_multistar_v9c": {
                "total": len(g3),
                "passed": sum(1 for c in g3 if c["passed"]),
                "failed": sum(1 for c in g3 if not c["passed"]),
            },
            "boundary_interference_v9": {
                "total": len(g4),
                "passed": sum(1 for c in g4 if c["passed"]),
                "failed": sum(1 for c in g4 if not c["passed"]),
            },
        },
        "cases": all_cases,
    }

    out_path = os.path.join(BASE_DIR, "redteam_summary.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"Red-team test suite complete: {passed_count}/{len(all_cases)} passed, {failed_count} failed.")
    for cat, stats in summary["by_category"].items():
        print(f"  {cat}: {stats['passed']}/{stats['total']} passed")
    print("Group 1 tie counts:", [(c["id"], c["ties_total"], c["ties_max"]) for c in g1])
    print("Group 4 total weight ranges:", [(c["id"], c["name"], c["min_total_weight"], c["max_total_weight"], sum(c["final_weights"])) for c in g4])
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
