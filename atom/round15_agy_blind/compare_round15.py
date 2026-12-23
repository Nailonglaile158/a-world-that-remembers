#!/usr/bin/env python3
"""Read-only cross-check between blind Phase 1 outputs and atom/round15/."""

from __future__ import annotations

import csv
import json
from pathlib import Path

BLIND_DIR = Path(__file__).resolve().parent
REF_DIR = BLIND_DIR.parent / "round15"

def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))

def main() -> None:
    b_sum = load_json(BLIND_DIR / "blind_summary.json")
    r_sum = load_json(REF_DIR / "summary.json")
    b_trajs = load_json(BLIND_DIR / "blind_trajectories_summary.json")
    r_trajs = load_json(REF_DIR / "trajectories_summary.json")
    r_ver = load_json(REF_DIR / "verification.json")
    r_diag = load_json(REF_DIR / "diagnostics.json")
    b_diag = load_json(BLIND_DIR / "blind_diagnostics.json")

    with (BLIND_DIR / "blind_readings.csv").open("r", encoding="utf-8", newline="") as f:
        b_reads = list(csv.DictReader(f))
    with (REF_DIR / "readings.csv").open("r", encoding="utf-8", newline="") as f:
        r_reads = list(csv.DictReader(f))

    diffs = []
    # 1. All 145 natural trajectories
    assert len(b_trajs) == 145
    b_by_seed = {row["seed"]: row for row in b_trajs}
    traj_checked = 0
    for seed, b in b_by_seed.items():
        if seed not in r_trajs:
            diffs.append(("traj_missing", seed))
            continue
        r = r_trajs[seed]
        traj_checked += 1
        checks = [
            ("line", b["line"], r["line"]),
            ("end", b["steps_run"], r["end"]),
            ("peak", b["peak_len"], r["peak"]),
            ("period", b["period"], r["period"]),
            ("repeat", [b["repeat_s"], b["repeat_t"]] if b["repeat_s"] is not None else None, r["repeat"]),
            ("highway", b["first_highway"], r["highway"]),
            ("limit", b["first_meltdown"], r["limit"]),
            ("sha256", b["frames_sha256"], r["sha256"]),
            ("gate_pass", b["gate_pass"], r["dynamics"]["passed"]),
        ]
        for field, bv, rv in checks:
            if bv != rv:
                diffs.append(("traj_field", seed, field, bv, rv))
        if b["line"] == "C" and b["completed"]:
            rw = r["dynamics"]["windows"]
            for field, bv, rv in [
                ("w1_band", b["w1_in_band_1024_1535"], rw[0]["band"]),
                ("w1_up", b["w1_born_1024_1535"], rw[0]["up"]),
                ("w1_down", b["w1_del_1024_1535"], rw[0]["down"]),
                ("w1_total", b["w1_len_sum_1024_1535"], rw[0]["total"]),
                ("w2_band", b["w2_in_band_1536_2047"], rw[1]["band"]),
                ("w2_up", b["w2_born_1536_2047"], rw[1]["up"]),
                ("w2_down", b["w2_del_1536_2047"], rw[1]["down"]),
                ("w2_total", b["w2_len_sum_1536_2047"], rw[1]["total"]),
            ]:
                if bv != rv:
                    diffs.append(("traj_window", seed, field, bv, rv))

    # 2. All 96 readings
    assert len(b_reads) == 96 and len(r_reads) == 96
    b_rmap = {}
    for row in b_reads:
        arm = "clean" if row["kind"] == "clean" else "hurt"
        key = (row["group"], int(row["history"]), int(row["t"]), arm)
        b_rmap[key] = row
    r_rmap = {}
    for row in r_reads:
        key = (row["group"], int(row["history"]), int(row["T"]), row["arm"])
        r_rmap[key] = row
    assert set(b_rmap.keys()) == set(r_rmap.keys())

    read_checked = 0
    for key in sorted(b_rmap.keys()):
        b = b_rmap[key]
        r = r_rmap[key]
        read_checked += 1
        b_n0 = "" if b["P0_noop"] == "" else ("1" if b["P0_noop"] == "True" else "0")
        b_n1 = "" if b["P1_noop"] == "" else ("1" if b["P1_noop"] == "True" else "0")
        for field, bv, rv in [
            ("state", b["start_state"], r["state"]),
            ("N", b["N"], r["N"]),
            ("P0", b["P0"], r["P0"]),
            ("P1", b["P1"], r["P1"]),
            ("J", b["J"], r["J"]),
            ("noop0", b_n0, r["noop0"]),
            ("noop1", b_n1, r["noop1"]),
        ]:
            if bv != rv:
                diffs.append(("reading", key, field, bv, rv))

    # 3. Paper checks
    p = b_sum["paper_checks"]
    rp = r_ver["papers"]
    for field, bv, rv in [
        ("K9_frames", [p["K9"]["repeat_s"], p["K9"]["repeat_t"]], rp["K9"]["frames"]),
        ("K9_period", p["K9"]["period"], rp["K9"]["period"]),
        ("K10_limit", p["K10"]["first_meltdown"], rp["K10"]["limit"]),
        ("K10_lengths", [p["K10"]["len_1019"], p["K10"]["len_1020"]], rp["K10"]["lengths"]),
        ("K98_N", [p["K98"]["N_orig"], p["K98"]["N_dmg"]], rp["K98"]["N"]),
        ("K98_hamming", p["K98"]["N_64_95_hamming"], rp["K98"]["hamming"]),
    ]:
        if bv != rv:
            diffs.append(("paper", field, bv, rv))

    # 4. C meltdown seeds
    b_md_seeds = [(x["seed"], x["first_meltdown"], x["meltdown_len"]) for x in b_sum["line_C"]["gate1_natural_meltdown_seeds"]]
    r_md_seeds = [(s, r_trajs[s]["limit"], len(r_trajs[s]["last"])) for s in r_sum["C"]["natural_safety"]["limit"]]
    if sorted(b_md_seeds) != sorted(r_md_seeds):
        diffs.append(("c_md_seeds", b_md_seeds, r_md_seeds))

    # 5. Summary verdicts & gates
    for field, bv, rv in [
        ("A_decision", b_sum["line_A"]["verdict"], r_sum["A"]["decision"]),
        ("A_g1_single", b_sum["line_A"]["gate1_single"], r_sum["A"]["single"]["dynamics"]),
        ("A_g1_cum", b_sum["line_A"]["gate1_cum"], r_sum["A"]["cumulative"]["dynamics"]),
        ("A_g2_single", b_sum["line_A"]["gate2_single"], r_sum["A"]["single"]["reading"]),
        ("A_g2_cum", b_sum["line_A"]["gate2_cum"], r_sum["A"]["cumulative"]["reading"]),
        ("A_g3_single", b_sum["line_A"]["gate3_single"], r_sum["A"]["single"]["damage"]),
        ("A_g3_cum", b_sum["line_A"]["gate3_cum"], r_sum["A"]["cumulative"]["damage"]),
        ("C_decision", b_sum["line_C"]["verdict"], r_sum["C"]["decision"]),
        ("C_gate1_pass", not b_sum["line_C"]["gate1_veto"], r_sum["C"]["gate1"]),
        ("C_g2_single", b_sum["line_C"]["gate2_single"], r_sum["C"]["single"]["dynamics"]),
        ("C_g2_cum", b_sum["line_C"]["gate2_cum"], r_sum["C"]["cumulative"]["dynamics"]),
        ("C_g3_single", b_sum["line_C"]["gate3_single"], r_sum["C"]["single"]["reading"]),
        ("C_g3_cum", b_sum["line_C"]["gate3_cum"], r_sum["C"]["cumulative"]["reading"]),
        ("C_g4_single", b_sum["line_C"]["gate4_single"], r_sum["C"]["single"]["damage"]),
        ("C_g4_cum", b_sum["line_C"]["gate4_cum"], r_sum["C"]["cumulative"]["damage"]),
    ]:
        if bv != rv:
            diffs.append(("summary", field, bv, rv))

    print(f"Trajectories checked: {traj_checked}")
    print(f"Readings checked: {read_checked}")
    print(f"Substantive diffs count: {len(diffs)}")
    for d in diffs:
        print("DIFF:", d)

    print("r_diag keys:", list(r_diag.keys()))
    print("b_sum K9 repeat:", [p["K9"]["repeat_s"], p["K9"]["repeat_t"]], "| r_ver K9 frames:", rp["K9"]["frames"])
    print("b_sum K9 sha256:", p["K9"]["frames_sha256"])
    if "K9" in r_trajs:
        print("r_trajs K9 sha256:", r_trajs["K9"]["sha256"], "repeat:", r_trajs["K9"]["repeat"])
    if "K10" in r_trajs:
        print("r_trajs K10 sha256:", r_trajs["K10"]["sha256"], "match:", r_trajs["K10"]["sha256"] == p["K10"]["frames_sha256"])
    if "K980" in r_trajs:
        print("r_trajs K980 sha256 match:", r_trajs["K980"]["sha256"] == p["K98"]["frames_sha256_orig"])
    if "K981" in r_trajs:
        print("r_trajs K981 sha256 match:", r_trajs["K981"]["sha256"] == p["K98"]["frames_sha256_dmg"])

if __name__ == "__main__":
    main()
