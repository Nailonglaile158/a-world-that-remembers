#!/usr/bin/env python3
"""Read-only cross-check between blind Round 16 outputs and atom/round16/."""

from __future__ import annotations

import csv
import json
from pathlib import Path

BLIND_DIR = Path(__file__).resolve().parent
REF_DIR = BLIND_DIR.parent / "round16"

def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))

def main() -> None:
    b_sum = load_json(BLIND_DIR / "blind_summary.json")
    r_sum = load_json(REF_DIR / "summary.json")
    b_trajs = load_json(BLIND_DIR / "blind_trajectories_summary.json")
    r_trajs = load_json(REF_DIR / "trajectories_summary.json")
    b_diag = load_json(BLIND_DIR / "blind_diagnostics.json")
    r_diag = load_json(REF_DIR / "diagnostics.json")
    r_ver = load_json(REF_DIR / "verification.json")

    with (BLIND_DIR / "blind_readings.csv").open("r", encoding="utf-8", newline="") as f:
        b_reads = list(csv.DictReader(f))
    with (REF_DIR / "readings.csv").open("r", encoding="utf-8", newline="") as f:
        r_reads = list(csv.DictReader(f))

    diffs = []
    # 1. All 32 natural trajectories
    assert len(b_trajs) == 32
    for b in b_trajs:
        sid = b["id"]
        r = r_trajs[sid]
        checks = [
            ("end", b["end"], r["end"]),
            ("peak", b["peak"], r["peak"]),
            ("repeat", b["repeat"], r["repeat"]),
            ("limit", b["first_meltdown"], r["limit"]),
            ("sha256", b["sha256"], r["sha256"]),
            ("gate2_pass", b["gate2_pass"], r["dynamics"]["passed"]),
        ]
        if b["line"] == "D":
            checks.extend([
                ("sticky", b["first_sticky"], r["sticky"]),
                ("meetings", b["meetings"], r["meets"]),
                ("splits", b["splits"], r["splits"]),
                ("contracts", b["contracts"], r["shrinks"]),
                ("ever", b["ever_nodes"], r["ever"]),
                ("unseen", b["never_visited"], r["unseen"]),
                ("unseen_final", b["surviving_unvisited"], r["unseen_final"]),
                ("unseen_initial", b["init_unvisited"], r["unseen_initial"]),
            ])
        else:
            checks.extend([
                ("swaps_total", b["swaps_total"], r["swaps"]),
                ("swaps_diff", b["swaps_diff"], r["unequal"]),
            ])
        for field, bv, rv in checks:
            if bv != rv:
                diffs.append(("traj", sid, field, bv, rv))

    # 2. All 160 readings
    assert len(b_reads) == 160 and len(r_reads) == 160
    arm_map_b = {"clean": "clean", "flip": "flip", "delete": "cut"}
    b_rmap = {(r["seed"], int(r["T"]), arm_map_b[r["arm"]]): r for r in b_reads}
    r_rmap = {(r["seed"], int(r["T"]), r["arm"]): r for r in r_reads}
    assert set(b_rmap.keys()) == set(r_rmap.keys())

    for key in sorted(b_rmap.keys()):
        b = b_rmap[key]
        r = r_rmap[key]
        for field in ("state", "N", "P0", "P1", "J"):
            if b[field] != r[field]:
                diffs.append(("reading", key, field, b[field][:20], r[field][:20]))

    # 3. Paper checks SHA256
    for pid in ("KD", "KB", "KE"):
        bp = b_sum["papers"][pid]["sha256"]
        rp = r_trajs[pid]["sha256"]
        if bp != rp:
            diffs.append(("paper_sha", pid, bp, rp))
        if not b_sum["papers"][pid]["pass"] or not r_ver["papers"][pid]:
            diffs.append(("paper_pass", pid, b_sum["papers"][pid]["pass"], r_ver["papers"][pid]))

    # 4. Summary verdicts & gates
    for line in ("D", "E"):
        if b_sum[line]["decision"] != r_sum[line]["decision"]:
            diffs.append(("summary", line, "decision", b_sum[line]["decision"], r_sum[line]["decision"]))
        if b_sum[line]["gate1"] != r_sum[line]["safe"]:
            diffs.append(("summary", line, "gate1", b_sum[line]["gate1"], r_sum[line]["safe"]))
        for scope in ("single", "cumulative"):
            for bk, rk in [("dynamics", "growth"), ("reading", "read"), ("damage", "injury")]:
                if b_sum[line][scope][bk] != r_sum[line][scope][rk]:
                    diffs.append(("summary", line, scope, bk, b_sum[line][scope][bk], r_sum[line][scope][rk]))

    # 5. D natural safety sticky & limit
    for k in ("sticky", "limit", "either"):
        if b_sum["D"]["natural_safety"][k] != r_sum["D"]["safety"]["natural"][k]:
            diffs.append(("D_safety", k, b_sum["D"]["natural_safety"][k], r_sum["D"]["safety"]["natural"][k]))

    # 6. Check diagnostics.json structure briefly
    print("r_diag keys:", list(r_diag.keys()))
    print("Trajectories checked:", len(b_trajs))
    print("Readings checked:", len(b_reads))
    print("Total diffs:", len(diffs))
    for d in diffs:
        print("DIFF:", d)

if __name__ == "__main__":
    main()
