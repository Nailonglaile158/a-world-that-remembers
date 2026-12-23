#!/usr/bin/env python3
"""Read-only cross-check between blind Round 18 outputs and atom/round18/."""

from __future__ import annotations

import csv
import json
from pathlib import Path

BLIND_DIR = Path(__file__).resolve().parent
REF_DIR = BLIND_DIR.parent / "round18"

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

    sub_diffs = []
    fmt_diffs = []

    # 1. All 16 natural trajectories
    assert len(b_trajs) == 16
    for b in b_trajs:
        key = f"E3/{b['seed']}"
        rn = r_trajs["natural"][key]
        rp = r_trajs["paths"][key]
        for field, bv, rv in [
            ("G2", b["gate2_pass"], rn["G2"]),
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
        ]:
            if bv != rv:
                sub_diffs.append(("traj", key, field, bv, rv))
        # Check loop/repeat: blind [s, t] vs ref [s, period]
        br = b["repeat"]
        rl = rn["loop"]
        if br is None and rl is None:
            pass
        elif br is not None and rl is not None:
            if br[0] == rl[0] and (br[1] - br[0]) == rl[1]:
                fmt_diffs.append(("traj_loop_repr", key, br, rl))
            else:
                sub_diffs.append(("traj_loop", key, br, rl))
        else:
            sub_diffs.append(("traj_loop", key, br, rl))

    # 2. All 320 reading bit strings
    b_flat = {}
    for row in b_reads:
        for road in ("N", "P0", "P1", "J"):
            if row[road]:
                path = f"E3/{row['seed']}/{row['T']}/{row['arm']}/{road}"
                b_flat[path] = row[road]
    if set(b_flat.keys()) != set(r_reads.keys()):
        sub_diffs.append(("readings_keys", len(b_flat), len(r_reads)))
    for k in sorted(set(b_flat.keys()) & set(r_reads.keys())):
        if b_flat[k] != r_reads[k]:
            sub_diffs.append(("reading_bits", k, b_flat[k][:20], r_reads[k][:20]))

    # 3. Paper checks (KT, KM)
    bkt = b_sum["paper"]["KT"]
    rkt = r_ver["checks"]["E3/check/KT"]
    if bkt["pass"] != rkt["exact"]:
        sub_diffs.append(("KT_pass", bkt["pass"], rkt["exact"]))
    if bkt["frame1_bit0_seq"] != rkt["first"]:
        sub_diffs.append(("KT_first", bkt["frame1_bit0_seq"], rkt["first"]))
    if "".join(bkt["xor_frames"]) != rkt["xor"]:
        sub_diffs.append(("KT_xor", bkt["xor_frames"], rkt["xor"]))

    bkm = b_sum["paper"]["KM"]
    rkm = r_ver["checks"]["E3/check/KM"]
    if (bkm["branches"], bkm["frames_checked"], bkm["mismatches"]) != (rkm["paths"], rkm["frames"], 0):
        sub_diffs.append(("KM", bkm, rkm))

    # 4. Summary verdicts & gates
    for field, bv, rv in [
        ("result", b_sum["E3"]["decision"], r_sum["E3"]["result"]),
        ("G1", b_sum["E3"]["safe"], r_sum["E3"]["G1"]),
        ("s_G2", b_sum["E3"]["single"]["G2"], r_sum["E3"]["single"]["G2"]),
        ("s_G3", b_sum["E3"]["single"]["G3"], r_sum["E3"]["single"]["G3"]),
        ("s_G4", b_sum["E3"]["single"]["G4"], r_sum["E3"]["single"]["G4"]),
        ("s_cut", b_sum["E3"]["single"]["cut"], r_sum["E3"]["single"]["cut"]),
        ("c_G2", b_sum["E3"]["cumulative"]["G2"], r_sum["E3"]["cumulative"]["G2"]),
        ("c_G3", b_sum["E3"]["cumulative"]["G3"], r_sum["E3"]["cumulative"]["G3"]),
        ("c_G4", b_sum["E3"]["cumulative"]["G4"], r_sum["E3"]["cumulative"]["G4"]),
    ]:
        if bv != rv:
            sub_diffs.append(("summary", field, bv, rv))

    # 5. Paired cross-ring history diffs
    ab_p = ab_d = ba_p = ba_d = 0
    for k, val in r_diag["paired"].items():
        ab_p += val["AB"][0]
        ab_d += val["AB"][1]
        ba_p += val["BA"][0]
        ba_d += val["BA"][1]
    b_pc = b_sum["E3"]["paired_cross_history"]
    r_pc = {"AB_pairs": ab_p, "AB_diff": ab_d, "BA_pairs": ba_p, "BA_diff": ba_d}
    if b_pc != r_pc:
        sub_diffs.append(("paired_cross", b_pc, r_pc))

    # 6. All 16 rescue strata cells
    strata_checked = 0
    for cell, bv in b_sum["E3"]["rescue_summary"].items():
        fam, arm, t_str, road = cell.split("|")
        rkey = f"E3/{fam}/{arm}/{t_str}/{road}"
        rv = r_diag["strata"][rkey]
        strata_checked += 1
        for k in ("fixed", "valid", "win", "rescue", "NNrescue", "exact", "tie", "far", "over"):
            if bv[k] != rv[k]:
                sub_diffs.append(("strata", rkey, k, bv[k], rv[k]))

    # 7. All 64 injury records (48 valid + 16 no_target)
    inj_valid = inj_notarget = 0
    for g, gd in b_diag.items():
        for t_str in ("256", "1024"):
            for h_str in ("0", "1"):
                sid = f"{g}-{h_str}"
                for arm in ("flip", "cut"):
                    ba = gd["gate4_by_t"][t_str]["histories"][h_str][arm]
                    rkey = f"E3/{sid}/{t_str}/{arm}"
                    if not ba["target_ok"]:
                        inj_notarget += 1
                        if rkey in r_diag["injury"]:
                            sub_diffs.append(("inj_unexpected", rkey))
                        continue
                    inj_valid += 1
                    ra = r_diag["injury"][rkey]
                    e16, e64 = ra["edits"][0], ra["edits"][1]
                    if ba["edit16"] != [e16[0] + e16[1], e16[2]] or int(ba["f_diff16"]) != e16[3]:
                        sub_diffs.append(("inj_edit16", rkey))
                    if ba["edit64"] != [e64[0] + e64[1], e64[2]] or int(ba["f_diff64"]) != e64[3]:
                        sub_diffs.append(("inj_edit64", rkey))
                    if ba["field_diff_frames"] != ra["field"]:
                        sub_diffs.append(("inj_field", rkey))
                    if [ba["first_field_diff"], ba["first_b_data_diff"], ba["first_b_read_diff"]] != ra["first"]:
                        sub_diffs.append(("inj_first", rkey))
                    if ba["edit_ok"] != ra["local"]:
                        sub_diffs.append(("inj_local", rkey))
                    for road in ("N", "J"):
                        bs, rs = ba["scores"][road], ra[road]
                        if bs["dist"] != [rs["own"], rs["other"]] or bs["left"] != [rs["Aown"], rs["Aother"]]:
                            sub_diffs.append(("inj_dist", rkey, road))
                        if bs["hit"] != rs["win"] or bs["rescue"] != rs["rescue"] or bs["rescue_nn"] != rs["NNrescue"]:
                            sub_diffs.append(("inj_flags", rkey, road))

    print(f"Trajectories checked: {len(b_trajs)}")
    print(f"Reading strings checked: {len(b_flat)} (ref={len(r_reads)})")
    print(f"Strata checked: {strata_checked}")
    print(f"Injury arms checked: valid={inj_valid}, no_target={inj_notarget}")
    print(f"Substantive diffs: {len(sub_diffs)}")
    print(f"Surface format diffs: {len(fmt_diffs)}")
    for d in sub_diffs:
        print("SUB DIFF:", d)
    for d in fmt_diffs:
        print("FMT DIFF:", d)

if __name__ == "__main__":
    main()
