#!/usr/bin/env python3
"""Stage 2 comparison, README audit, and adversarial counterexample search for Stage 2 Round 1."""

from __future__ import annotations

import csv
import os
from collections import Counter
from typing import Dict, List, Set, Tuple

from blind_sim import OSC_1, STEPS, fmt_coords, parse_coords, step, vote

Coord = Tuple[int, int]
State = Set[Coord]


def eval_at_64(st: State, centers: List[Coord]) -> Tuple[List[str], List[str], str, str]:
    rc, sc = [], []
    for cx, cy in centers:
        b0 = "1" if (cx + 32, cy + 32) in st else "0"
        b1 = "1" if (cx - 35, cy - 35) in st else "0"
        pair = b0 + b1
        rc.append("0" if pair == "10" else ("1" if pair == "01" else "?"))
        box = frozenset(
            (x - cx, y - cy) for (x, y) in st if cx - 7 <= x <= cx + 7 and cy - 7 <= y <= cy + 7
        )
        sc.append("0" if not box else ("1" if box == OSC_1 else "?"))
    return rc, sc, vote(rc), vote(sc)


def build_clean(D: int, bit: int) -> Tuple[List[Coord], State]:
    centers = [(0, 0), (D, 0), (0, D)]
    st: State = set()
    for cx, cy in centers:
        st.add((cx - 32, cy - 32))
        if bit == 1:
            for ox, oy in OSC_1:
                st.add((cx + ox, cy + oy))
    return centers, st


def compare_outputs() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    ref_dir = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round1"))

    print("=== 1. Comparing blind_results.csv vs h1/stage2/round1/results.csv ===")
    mine_res = list(csv.DictReader(open(os.path.join(here, "blind_results.csv"), encoding="utf-8")))
    ref_res = list(csv.DictReader(open(os.path.join(ref_dir, "results.csv"), encoding="utf-8")))
    assert len(mine_res) == len(ref_res) == 3820

    res_diffs = []
    for m, r in zip(mine_res, ref_res):
        assert m["id"] == r["id"]
        ref_ports_norm = r["ports"].replace(";", " ").strip()
        m_ports_norm = m["occ_pairs"].replace(";", " ").strip()
        ref_reads_norm = r["reads"].replace(";", "").replace(" ", "")
        ref_cores_norm = r["cores"].replace(";", "").replace(" ", "")

        checks = [
            ("n0", m["n0"], r["n0"]),
            ("ports", m_ports_norm, ref_ports_norm),
            ("reads", m["read_chars"], ref_reads_norm),
            ("cores", m["saved_chars"], ref_cores_norm),
            ("decoded", m["read_vote"], r["decoded"]),
            ("saved", m["saved_vote"], r["saved"]),
            ("read_ok", "1" if m["read_vote"] == r["bit"] else "0", r["read_ok"]),
            ("save_ok", "1" if m["saved_vote"] == r["bit"] else "0", r["save_ok"]),
        ]
        bad = [c for c in checks if c[1] != c[2]]
        if bad:
            res_diffs.append((m["id"], bad))

    print(f"Checked {len(mine_res)} rows across 8 fields. Mismatches: {len(res_diffs)}")
    for d in res_diffs[:10]:
        print("  MISMATCH:", d)

    print("\n=== 2. Comparing blind_frames.csv vs h1/stage2/round1/frames.csv ===")
    mine_frm = csv.DictReader(open(os.path.join(here, "blind_frames.csv"), encoding="utf-8"))
    ref_frm = csv.DictReader(open(os.path.join(ref_dir, "frames.csv"), encoding="utf-8"))
    frm_checked = 0
    frm_diffs = []
    for m, r in zip(mine_frm, ref_frm):
        assert m["id"] == r["id"] and int(r["t"]) == 64
        frm_checked += 1
        ms = set(parse_coords(m["occupied"]))
        rs = set(parse_coords(r["occupied"]))
        if ms != rs:
            frm_diffs.append((m["id"], sorted(ms ^ rs)))
    print(f"Checked {frm_checked} full-plane frame-64 snapshots. Mismatches: {len(frm_diffs)}")
    for d in frm_diffs[:10]:
        print("  FRAME MISMATCH:", d)


def adversarial_probes() -> None:
    print("\n=== 3. Single-Stray Counterexamples at D=64, 96, 124, 128, 136 (within T=64) ===")
    for D in (64, 96, 124, 128, 136):
        for bit in (0, 1):
            centers, clean = build_clean(D, bit)
            # Test analytic SW-deflection ray: stray at (D-32, -32 + 2k + 1) for k=0..30
            # Plus nearby offsets around probe 1 (D-32, -32)
            hits = []
            for k in range(0, 32):
                for dx in (0, 1, -1):
                    pt = (D - 32 + dx, -32 + 2 * k + 1)
                    if pt in clean:
                        continue
                    st = clean | {pt}
                    for t in range(64):
                        st = step(st, t & 1)
                    rc, sc, rv, sv = eval_at_64(st, centers)
                    if rv != str(bit) or sv != str(bit):
                        hits.append((pt, "".join(rc), "".join(sc), rv, sv))
            print(f"  D={D:3d}, bit={bit}: {len(hits):3d} single-stray counterexamples found; sample={hits[:3]}")

    print("\n=== 4. Detailed Collision Trace of D=64 & D=96 Counterexamples ===")
    for D, bit, stray in [(64, 0, (32, -29)), (64, 1, (32, -29)), (96, 0, (64, -29)), (96, 1, (64, -29))]:
        centers, clean = build_clean(D, bit)
        st = clean | {stray}
        st_clean = set(clean)
        diff_by_center = {}
        for t in range(65):
            # Track which centers' probes/regions diverge
            if t == 64:
                rc, sc, rv, sv = eval_at_64(st, centers)
                print(
                    f"  D={D:2d} bit={bit} stray={stray}: t=64 reads={''.join(rc)}->{rv}, "
                    f"saved={''.join(sc)}->{sv}, |st^clean|={len(st^st_clean)}"
                )
            else:
                st = step(st, t & 1)
                st_clean = step(st_clean, t & 1)

    print("\n=== 5. D=200 Long-Horizon Cascade (T > 64): Shattering Center 1 (200,0) -> Hits Center 2 (0,200)! ===")
    centers200, clean200_1 = build_clean(200, 1)
    # Test all 192 perimeter strays around center 1 (200, 0), evolved to T=300
    perim = sorted(
        set(
            [(200 - 24, k) for k in range(-24, 25)]
            + [(200 + 24, k) for k in range(-24, 25)]
            + [(200 + k, -24) for k in range(-24, 25)]
            + [(200 + k, 24) for k in range(-24, 25)]
        )
    )
    cascades = []
    for stray in perim:
        if stray in clean200_1:
            continue
        st = clean200_1 | {stray}
        first_multi = None
        for t in range(301):
            if t % 4 == 0 and t >= 64:
                damaged = []
                for idx, (cx, cy) in enumerate(centers200):
                    box = frozenset(
                        (x - cx, y - cy) for (x, y) in st if cx - 7 <= x <= cx + 7 and cy - 7 <= y <= cy + 7
                    )
                    if box != OSC_1:
                        damaged.append(idx)
                if len(damaged) >= 2 and first_multi is None:
                    first_multi = (t, damaged)
                    break
            if t < 300:
                st = step(st, t & 1)
        if first_multi is not None:
            cascades.append((stray, first_multi))
    print(f"  D=200 (192 strays around center 1 (200,0), T<=300): {len(cascades)} cause >=2-center damage!")
    for item in cascades[:10]:
        print("    D=200 LONG-HORIZON CASCADE:", item)

    # Also check D=200 with 2 stray particles at T=64
    st2 = clean200_1 | {(23, -24), (223, -24)}
    for t in range(64):
        st2 = step(st2, t & 1)
    rc, sc, rv, sv = eval_at_64(st2, centers200)
    print(f"\n  D=200 2-stray {{(23,-24), (223,-24)}} on bit=1 at T=64: reads={''.join(rc)}->{rv}, saved={''.join(sc)}->{sv}")

    # Verify cost / bounding box numbers from README.md
    print("\n=== 6. Bounding Box & Area Cost Check ===")
    for name, D in [("single", None), ("D=64", 64), ("D=200", 200)]:
        if D is None:
            st = {(-32, -32)} | set(OSC_1)
        else:
            _, st = build_clean(D, 1)
        xs = [x for x, _ in st]
        ys = [y for _, y in st]
        w = max(xs) - min(xs) + 1
        h = max(ys) - min(ys) + 1
        print(f"  {name:6s} bit=1: n={len(st):2d}, x=[{min(xs)},{max(xs)}], y=[{min(ys)},{max(ys)}], bbox={w}x{h}={w*h}")


if __name__ == "__main__":
    compare_outputs()
    adversarial_probes()
