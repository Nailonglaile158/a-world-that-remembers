#!/usr/bin/env python3
"""Read-only cross-check between blind Round 17 outputs and atom/round17/."""

from __future__ import annotations

import csv
import json
from pathlib import Path

BLIND_DIR = Path(__file__).resolve().parent
REF_DIR = BLIND_DIR.parent / "round17"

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
        r_reads = {row["path"]: row["bits"] for row in csv.DictReader(f)}

    diffs = []
    # 1. All 32 natural trajectories
    assert len(b_trajs) == 32
    r_nat = r_trajs["natural"]
    r_paths = r_trajs.get("paths", {})
    for b in b_trajs:
        key = f"{b['variant']}/{b['seed']}"
        rn = r_nat[key]
        rp = r_paths[key]
        checks = [
            ("G2", b["gate2_pass"], rn["G2"]),
            ("loop", b["repeat"], rn["loop"]),
            ("peak", b["peak"], rp["peak"]),
            ("end", b["end"], rp["last"]),
            ("sha256", b["sha256"], rp["sha256"]),
            ("wa1_total", b["wa1"]["total"], rn["rings"][0]["windows"][0][0]),
            ("wa1_band", b["wa1"]["band"], rn["rings"][0]["windows"][0][1]),
            ("wa2_total", b["wa2"]["total"], rn["rings"][0]["windows"][1][0]),
            ("wa2_band", b["wa2"]["band"], rn["rings"][0]["windows"][1][1]),
            ("wb1_total", b["wb1"]["total"], rn["rings"][1]["windows"][0][0]),
            ("wb1_band", b["wb1"]["band"], rn["rings"][1]["windows"][0][1]),
            ("wb2_total", b["wb2"]["total"], rn["rings"][1]["windows"][1][0]),
            ("wb2_band", b["wb2"]["band"], rn["rings"][1]["windows"][1][1]),
        ]
        for field, bv, rv in checks:
            if bv != rv:
                diffs.append(("traj", key, field, bv, rv))

    # 2. All 640 reading strings
    b_flat = {}
    for row in b_reads:
        for road in ("N", "P0", "P1", "J"):
            if row[road]:
                path = f"{row['variant']}/{row['seed']}/{row['T']}/{row['arm']}/{road}"
                b_flat[path] = row[road]
    if set(b_flat.keys()) != set(r_reads.keys()):
        diffs.append(("readings_keys", len(b_flat), len(r_reads)))
    for k in sorted(set(b_flat.keys()) & set(r_reads.keys())):
        if b_flat[k] != r_reads[k]:
            diffs.append(("reading_bits", k, b_flat[k][:20], r_reads[k][:20]))

    # 3. Paper checks
    rc = r_ver["checks"]
    bp = b_sum["paper"]
    if bp["K8"]["E2"]["diffs"] != rc["E2/check/K8"]["differences"]:
        diffs.append(("paper_K8_diffs", bp["K8"]["E2"]["diffs"], rc["E2/check/K8"]["differences"]))
    for v in ("E2", "E2-M"):
        if "".join(str(x) for x in bp["KX"][v]["bits"]) != rc[f"{v}/check/KX"]["bits"]:
            diffs.append(("paper_KX", v))
        if bp["KF"][v]["b_diffs_at_8"] != rc[f"{v}/check/KF"]["Bdiff"]:
            diffs.append(("paper_KF", v))
        if bp["KS"][v]["N_64_95_hamming"] != rc[f"{v}/check/KS"]["N"]:
            diffs.append(("paper_KS", v))

    # 4. Summary verdicts & gates
    for v in ("E2", "E2-M"):
        for field, bv, rv in [
            ("result", b_sum[v]["decision"], r_sum[v]["result"]),
            ("G1", b_sum[v]["safe"], r_sum[v]["G1"]),
            ("s_G2", b_sum[v]["single"]["G2"], r_sum[v]["single"]["G2"]),
            ("s_G3", b_sum[v]["single"]["G3"], r_sum[v]["single"]["G3"]),
            ("s_G4", b_sum[v]["single"]["G4"], r_sum[v]["single"]["G4"]),
            ("s_cut", b_sum[v]["single"]["cut_G4"], r_sum[v]["single"]["cut"]),
            ("c_G2", b_sum[v]["cumulative"]["G2"], r_sum[v]["cumulative"]["G2"]),
            ("c_G3", b_sum[v]["cumulative"]["G3"], r_sum[v]["cumulative"]["G3"]),
            ("c_G4", b_sum[v]["cumulative"]["G4"], r_sum[v]["cumulative"]["G4"]),
        ]:
            if bv != rv:
                diffs.append(("summary", v, field, bv, rv))

    print(f"Trajectories checked: {len(b_trajs)}")
    print(f"Reading strings checked: {len(b_flat)} (ref={len(r_reads)})")
    print(f"Total diffs: {len(diffs)}")
    for d in diffs:
        print("DIFF:", d)
    print("r_diag top keys:", list(r_diag.keys()))

if __name__ == "__main__":
    main()
