#!/usr/bin/env python3
"""Stage 1 blind structural analysis (reads ONLY cases.csv and blind_results.csv)."""

from __future__ import annotations

import csv
import os
from collections import Counter, defaultdict

from blind_sim import OSC_1, parse_coords


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    cases_path = os.path.normpath(os.path.join(here, "..", "..", "stage2", "round1", "cases.csv"))
    res_path = os.path.join(here, "blind_results.csv")

    cases = {r["id"]: r for r in csv.DictReader(open(cases_path, encoding="utf-8"))}
    results = list(csv.DictReader(open(res_path, encoding="utf-8")))

    print("=== 1. k=1 Detailed Breakdown (c00000..c00449) ===")
    k1 = [r for r in results if len(parse_coords(r["centers"])) == 1]
    k1_disagree = []
    for r in k1:
        rv, sv = r["read_vote"], r["saved_vote"]
        if rv != sv or rv == "?" or sv == "?":
            k1_disagree.append((r["id"], cases[r["id"]]["start"], r["occ_pairs"], rv, sv))
    print(f"  k=1 total={len(k1)}, non-clean (rv!=sv or '?')={len(k1_disagree)}")
    for item in k1_disagree:
        if item[3] in ("0", "1") and item[4] in ("0", "1") and item[3] != item[4]:
            print("  BIT-FLIP in k=1:", item)
    # Count by (occ_pairs, rv, sv) for k=1
    c_k1 = Counter((r["occ_pairs"], r["read_vote"], r["saved_vote"]) for r in k1)
    print("  k=1 distribution of (occ_pair, read_vote, saved_vote):", sorted(c_k1.items()))

    # Separate k=1 probe shifts (n0 == 1 or 5) vs stray particle on perimeter (n0 == 2 or 6)
    k1_shift = [r for r in k1 if int(r["n0"]) in (1, 5)]
    k1_stray = [r for r in k1 if int(r["n0"]) in (2, 6)]
    print(f"  k=1 probe-shift/baseline (n0 in {{1,5}}): n={len(k1_shift)}, counts={Counter((r['read_vote'], r['saved_vote']) for r in k1_shift)}")
    print(f"  k=1 single-stray (n0 in {{2,6}}):         n={len(k1_stray)}, counts={Counter((r['read_vote'], r['saved_vote']) for r in k1_stray)}")
    # Check if any stray particle corrupts saved_vote in k=1
    stray_saved_q = [r for r in k1_stray if r["saved_vote"] == "?"]
    stray_read_err = [r for r in k1_stray if r["read_vote"] != r["saved_vote"]]
    print(f"    stray saved=='?': {len(stray_saved_q)}, stray read!=saved: {len(stray_read_err)}")
    # Check the exact single-stray cases where read != saved
    for r in stray_read_err[:20]:
        print(f"      stray err: {r['id']} n0={r['n0']} start={cases[r['id']]['start']} occ={r['occ_pairs']} r={r['read_vote']} s={r['saved_vote']}")
    if len(stray_read_err) > 20:
        print(f"      ... ({len(stray_read_err) - 20} more)")

    print("\n=== 2. Small-D k=3 cases (D in {16, 24, 32, 48}) ===")
    for r in results:
        cs = parse_coords(r["centers"])
        if len(cs) == 3 and cs[1][0] < 64:
            print(
                f"  {r['id']} D={cs[1][0]:2d} n0={r['n0']} occ={r['occ_pairs']} "
                f"read={r['read_chars']}->{r['read_vote']} saved={r['saved_chars']}->{r['saved_vote']} "
                f"| start={cases[r['id']]['start']}"
            )

    print("\n=== 3. Large-D k=3 cases (D=64 vs D=200) ===")
    for D in (64, 200):
        sub = [r for r in results if len(parse_coords(r["centers"])) == 3 and parse_coords(r["centers"])[1][0] == D]
        print(f"\n  --- D = {D} (total={len(sub)}) ---")
        # Classify by (read_chars_pattern_sorted, saved_chars_pattern_sorted, read_vote, saved_vote)
        by_n0 = Counter(int(r["n0"]) for r in sub)
        print(f"    n0 counts: {sorted(by_n0.items())}")
        pat_cnt = Counter((r["read_chars"], r["saved_chars"], r["read_vote"], r["saved_vote"]) for r in sub)
        for k, v in sorted(pat_cnt.items()):
            print(f"    read={k[0]} saved={k[1]} => rv={k[2]} sv={k[3]} : {v}")
        # Inspect the 16 failing cases at the end of D
        fails = [r for r in sub if r["read_vote"] != r["saved_vote"] or r["read_vote"] == "?" or r["saved_vote"] == "?"]
        print(f"    Failing vote cases (n={len(fails)}):")
        for r in fails:
            print(f"      {r['id']} n0={r['n0']} occ={r['occ_pairs']} read={r['read_chars']} saved={r['saved_chars']} | start={cases[r['id']]['start']}")
        # Check if ANY single-stray case (1 extra point beyond 3 or 15) has >= 2 centers corrupted!
        stray_2plus = []
        stray_1 = []
        for r in sub:
            if int(r["n0"]) in (4, 16):  # 3 probes + 1 stray, or 3*(4+1) + 1 stray
                rc = r["read_chars"]
                sc = r["saved_chars"]
                # Expected true bit from n0: 4 -> '0', 16 -> '1'
                truth = "0" if int(r["n0"]) == 4 else "1"
                bad_r = sum(1 for c in rc if c != truth)
                bad_s = sum(1 for c in sc if c != truth)
                if bad_r >= 2 or bad_s >= 2:
                    stray_2plus.append((r["id"], bad_r, bad_s, rc, sc, cases[r["id"]]["start"]))
                elif bad_r == 1 or bad_s == 1:
                    stray_1.append((r["id"], bad_r, bad_s, rc, sc))
        print(f"    Single-stray (n0 in {{4,16}}): 1-center-damaged={len(stray_1)}, >=2-center-damaged={len(stray_2plus)}")
        for item in stray_2plus[:10]:
            print("      >=2 damaged:", item)


if __name__ == "__main__":
    main()
