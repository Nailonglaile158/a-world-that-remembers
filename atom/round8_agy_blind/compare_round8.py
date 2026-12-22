#!/usr/bin/env python3
"""Independent full comparison of blind_sim8 outputs against atom/round8/."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ORIG = Path("/Users/wang/Documents/ai语言推进/atom/round8")
BLIND = Path("/Users/wang/Documents/ai语言推进/atom/round8_agy_blind")


def main() -> None:
    report = {}

    # 1. readings.csv (2,280 rows x 12 cols)
    with (ORIG / "readings.csv").open(encoding="utf-8") as f:
        o_rows = list(csv.DictReader(f))
    with (BLIND / "readings.csv").open(encoding="utf-8") as f:
        b_rows = list(csv.DictReader(f))
    assert len(o_rows) == len(b_rows) == 2280
    cols = ["rule", "queue", "input_id", "variant", "history", "delay", "duration", "status", "state", "N", "P0", "P1"]
    o_map = {(r["rule"], r["queue"], r["input_id"], r["variant"], r["history"], r["delay"]): r for r in o_rows}
    b_map = {(r["rule"], r["queue"], r["input_id"], r["variant"], r["history"], r["delay"]): r for r in b_rows}
    assert set(o_map) == set(b_map)
    r_diffs = []
    for k in sorted(o_map):
        o, b = o_map[k], b_map[k]
        for col in cols:
            if o[col] != b[col]:
                r_diffs.append((k, col, o[col][:40], b[col][:40]))
    report["readings_diffs"] = len(r_diffs)
    print(f"=== 1. READINGS.CSV (2,280 rows x 12 cols) ===")
    print(f"Total field diffs: {len(r_diffs)}")
    if r_diffs:
        print("First 5 diffs:", r_diffs[:5])

    # 2. All explosion events (319)
    o_diag = json.loads((ORIG / "diagnostics.json").read_text(encoding="utf-8"))
    b_diag = json.loads((BLIND / "blind_diagnostics.json").read_text(encoding="utf-8"))

    o_ev = sorted(
        (e["rule"], e["queue"], e["input_id"], e["variant"], e["history"], e["route"], e["time"], e["N"], e["K"])
        for e in o_diag["events"]
    )
    phase_map = {
        "natural": "natural",
        "damage": "damage",
        "probe_N": "N",
        "probe_P0": "P0",
        "probe_P1": "P1",
    }
    b_ev = sorted(
        (e["rule"], e["queue"], e["input_id"], e["variant"], e["history"],
         phase_map.get(e["phase"], e["phase"]), e["t"], e["N"], e["K"])
        for e in b_diag["explosions"]
    )
    ev_same = (o_ev == b_ev)
    report["events_match"] = ev_same
    print(f"\n=== 2. EXPLOSION EVENTS ===")
    print(f"orig={len(o_ev)}, blind={len(b_ev)}, exact_equal={ev_same}")
    if not ev_same:
        oset, bset = set(o_ev), set(b_ev)
        print("  Only in orig (first 5):", sorted(oset - bset)[:5])
        print("  Only in blind (first 5):", sorted(bset - oset)[:5])

    # 3. 864 trajectories (A=144, B=480, D=240)
    o_traj = json.loads((ORIG / "trajectories_summary.json").read_text(encoding="utf-8"))
    b_traj_list = json.loads((BLIND / "blind_trajectories.json").read_text(encoding="utf-8"))
    b_traj = {(t["rule"], t["queue"], t["input_id"], t["variant"], t["history"]): t for t in b_traj_list}
    assert len(b_traj) == 864

    t_diffs = []
    for rule in ("G2b", "G2c", "G2d", "G2e"):
        # A (36)
        for iid, o in o_traj[rule]["A"].items():
            b = b_traj[(rule, "A", iid, "main", "base")]
            checks = [
                ("stop", o["stop"], b["term_t"]),
                ("exploded", o["exploded"], b["exploded_at"] is not None),
                ("repeat", o["repeat"], b["repeat"]),
                ("N_init", o["N_init"], b["N_init"]),
                ("N_min", o["N_min"], b["N_min"]),
                ("N_max", o["N_max"], b["N_max"]),
                ("N_end", o["N_end"], b["N_end"]),
                ("K_init", o["K_init"], b["K_init"]),
                ("K_min", o["K_min"], b["K_min"]),
                ("K_max", o["K_max"], b["K_max"]),
                ("K_end", o["K_end"], b["K_end"]),
            ]
            for h in ("384", "512", "1024", "2048"):
                oc = o["checkpoints"][h]
                bc = b["cutoffs"][h]
                checks.append((f"cp.{h}.class", oc["classification"], bc["classification"]))
                if oc.get("witness") is not None or bc.get("witness") != [None, None]:
                    checks.append((f"cp.{h}.witness", oc.get("witness"), bc.get("witness")))
            for name, ov, bv in checks:
                if ov != bv:
                    t_diffs.append(((rule, "A", iid), name, ov, bv))
        # B (15 x 8 = 120)
        for iid, hdict in o_traj[rule]["B"].items():
            for hk, o in hdict.items():
                b = b_traj[(rule, "B", iid, "main", hk)]
                for name, ov, bv in [
                    ("stop", o["stop"], b["term_t"]),
                    ("exploded", o["exploded"], b["exploded_at"] is not None),
                    ("repeat", o["repeat"], b["repeat"]),
                    ("N_max", o["N_max"], b["N_max"]),
                    ("N_end", o["N_end"], b["N_end"]),
                    ("K_max", o["K_max"], b["K_max"]),
                    ("K_end", o["K_end"], b["K_end"]),
                ]:
                    if ov != bv:
                        t_diffs.append(((rule, "B", iid, hk), name, ov, bv))
        # D (15 x 2 x 2 = 60)
        for iid, vdict in o_traj[rule]["D"].items():
            for var, hdict in vdict.items():
                for hk, o in hdict.items():
                    b = b_traj[(rule, "D", iid, var, hk)]
                    for name, ov, bv in [
                        ("stop", o["stop"], b["term_t"]),
                        ("exploded", o["exploded"], b["exploded_at"] is not None),
                        ("repeat", o["repeat"], b["repeat"]),
                        ("N_max", o["N_max"], b["N_max"]),
                        ("N_end", o["N_end"], b["N_end"]),
                        ("K_max", o["K_max"], b["K_max"]),
                        ("K_end", o["K_end"], b["K_end"]),
                    ]:
                        if ov != bv:
                            t_diffs.append(((rule, "D", iid, var, hk), name, ov, bv))
    print(f"\n=== 3. TRAJECTORIES (864 runs) ===")
    print(f"Total diffs: {len(t_diffs)}")
    if t_diffs:
        print("First 10 diffs:", t_diffs[:10])

    # 4. Damage curves (A base + C injured)
    b_admg = {(d["rule"], d["input_id"]): d for d in b_diag["base_damage"] if d["queue"] == "A"}
    b_cdmg = {(d["rule"], d["input_id"], d["history"]): d for d in b_diag["injured_damage"]}
    dmg_diffs = []
    for rule in ("G2b", "G2c", "G2d", "G2e"):
        for iid, o in o_diag["details"][rule]["A_damage"].items():
            b = b_admg[(rule, iid)]
            if o["status"] != b["status"]:
                dmg_diffs.append(((rule, "A", iid), "status", o["status"], b["status"]))
                continue
            if o["status"] == "ok":
                for name, ov, bv in [
                    ("target", o["target"], b["target"]),
                    ("endpoints", o["endpoints"], b["exclude"]),
                    ("repeat", o["repeat"], b["repeat"]),
                    ("explosion_delta", o["explosion_delta"], b["exploded_at"]),
                    ("first_equal", o["first_equal"], b["first_equal"]),
                    ("peak_16", o["peak_16"], b["peak_16"]),
                    ("spread_16", o["spread_16"], b["spread_16"]),
                    ("spread_64", o["spread_64"], b["spread_64"]),
                    ("spread_128", o["spread_128"], b["spread_128"]),
                    ("spread_256", o["spread_256"], b["spread_256"]),
                    ("outside_64", o["outside_affected_64"], b["outside_64"]),
                    ("outside_128", o["outside_affected_128"], b["outside_128"]),
                    ("outside_256", o["outside_affected_256"], b["outside_256"]),
                    ("class_64", o["class_64"], b["classes"]["64"]),
                    ("class_128", o["class_128"], b["classes"]["128"]),
                    ("class_256", o["class_256"], b["classes"]["256"]),
                ]:
                    if ov != bv:
                        dmg_diffs.append(((rule, "A", iid), name, ov, bv))
        for iid, g in o_diag["details"][rule]["groups"].items():
            for hk, o in g["damage"].items():
                b = b_cdmg[(rule, iid, hk)]
                if o["status"] != b["status"]:
                    dmg_diffs.append(((rule, "C", iid, hk), "status", o["status"], b["status"]))
                    continue
                if o["status"] == "ok":
                    for name, ov, bv in [
                        ("target", o["target"][:3], b["target"][:3]),
                        ("endpoints", o["endpoints"], b["exclude"]),
                        ("repeat", o["repeat"], b["repeat"]),
                        ("explosion_delta", o["explosion_delta"], b["exploded_at"]),
                        ("first_equal", o["first_equal"], b["first_equal"]),
                        ("peak_16", o["peak_16"], b["peak_16"]),
                        ("spread_128", o["spread_128"], b["spread_128"]),
                        ("outside_128", o["outside_affected_128"], b["outside_128"]),
                        ("class_128", o["class_128"], b["classes"]["128"]),
                    ]:
                        if ov != bv:
                            dmg_diffs.append(((rule, "C", iid, hk), name, ov, bv))
    print(f"\n=== 4. DAMAGE CURVES (A + C) ===")
    print(f"Total diffs: {len(dmg_diffs)}")
    if dmg_diffs:
        print("First 10 diffs:", dmg_diffs[:10])

    # 5. Group identity & 16 verdicts
    o_sum = json.loads((ORIG / "summary.json").read_text(encoding="utf-8"))
    b_sum = json.loads((BLIND / "blind_summary.json").read_text(encoding="utf-8"))
    v_diffs = []
    v_map = {"seed": "minimal", "stability": "long_safety", "memory": "memory", "ablation": "ablation"}
    for rule in ("G2b", "G2c", "G2d", "G2e"):
        for ok, bk in v_map.items():
            ov = o_sum["candidates"][rule]["verdicts"][ok]
            bv = b_sum["verdicts"][rule][bk]
            if ov != bv:
                v_diffs.append((rule, ok, ov, bv))
    print(f"\n=== 5. VERDICTS (4 candidates x 4 gates = 16) ===")
    print(f"Total diffs: {len(v_diffs)}")
    if v_diffs:
        print("Diffs:", v_diffs)

    # Check identity strict/shared hits & ablation counts
    id_diffs = []
    b_grp = {(g["rule"], g["input_id"]): g for g in b_diag["groups"]}
    for rule in ("G2b", "G2c", "G2d", "G2e"):
        for iid, g in o_diag["details"][rule]["groups"].items():
            bg = b_grp[(rule, iid)]
            for ch in ("N", "P0", "P1", "J"):
                oi = g["identity"][ch]
                bi = bg["C"]["channels"][ch]
                if oi.get("strict_hits") is not None and oi["strict_hits"] != bi["strict_hits"]:
                    id_diffs.append(((rule, iid, ch), "strict_hits", oi["strict_hits"], bi["strict_hits"]))
                if oi.get("shared_hits") is not None and abs(oi["shared_hits"] - bi["shared_hits"]) > 1e-9:
                    id_diffs.append(((rule, iid, ch), "shared_hits", oi["shared_hits"], bi["shared_hits"]))
                if oi.get("nearest") is not None and oi["nearest"] != bi["nearest_neighbors"]:
                    id_diffs.append(((rule, iid, ch), "nearest", oi["nearest"], bi["nearest_neighbors"]))
    print(f"\n=== 6. IDENTITY MATCHING (60 groups x 4 channels) ===")
    print(f"Total diffs: {len(id_diffs)}")
    if id_diffs:
        print("First 10:", id_diffs[:10])


if __name__ == "__main__":
    main()
