#!/usr/bin/env python3
"""Independent full comparison of round11_agy_blind against atom/round11/."""

from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path

ORIG = Path("/Users/wang/Documents/ai语言推进/atom/round11")
BLIND = Path("/Users/wang/Documents/ai语言推进/atom/round11_agy_blind")


def main() -> None:
    chk = subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS.txt"], cwd=str(BLIND), capture_output=True, text=True)
    print(f"=== 0. SHA256SUMS CHECK (rc={chk.returncode}) ===")
    print(chk.stdout.strip())

    # 1. readings.csv (2,280 x 12)
    with (ORIG / "readings.csv").open(encoding="utf-8") as f:
        o_rows = list(csv.DictReader(f))
    with (BLIND / "readings.csv").open(encoding="utf-8") as f:
        b_rows = list(csv.DictReader(f))
    assert len(o_rows) == len(b_rows) == 2280
    cols = ["rule", "queue", "input_id", "variant", "history", "delay", "duration", "status", "state", "N", "P0", "P1"]
    o_map = {(r["rule"], r["queue"], r["input_id"], r["variant"], r["history"], r["delay"]): r for r in o_rows}
    b_map = {(r["rule"], r["queue"], r["input_id"], r["variant"], r["history"], r["delay"]): r for r in b_rows}
    r_diffs = [(k, col, o_map[k][col][:60], b_map[k][col][:60]) for k in sorted(o_map) for col in cols if o_map[k][col] != b_map[k][col]]
    print(f"\n=== 1. READINGS.CSV (2,280 rows x 12 cols) ===")
    print(f"Total field diffs: {len(r_diffs)}")
    if r_diffs: print("First 5:", r_diffs[:5])

    # 2. Explosion events
    o_diag = json.loads((ORIG / "diagnostics.json").read_text(encoding="utf-8"))
    b_diag = json.loads((BLIND / "diagnostics.json").read_text(encoding="utf-8"))
    o_ev = sorted((e["rule"], e["queue"], e["input_id"], e["variant"], e["history"], e["route"].split("@")[0], e["time"], e["N"], e["K"]) for e in o_diag["events"])
    b_ev = sorted((e["rule"], e["queue"], e["input_id"], e["variant"], e["history"], e["phase"], e["t"], e["N"], e["K"]) for e in b_diag["explosions"])
    print(f"\n=== 2. EXPLOSION EVENTS ===")
    print(f"orig={len(o_ev)}, blind={len(b_ev)}, exact_equal={o_ev == b_ev}")
    if o_ev != b_ev:
        print("  Only orig:", sorted(set(o_ev) - set(b_ev))[:5])
        print("  Only blind:", sorted(set(b_ev) - set(o_ev))[:5])

    # 3. 864 trajectories + 624 ledgers
    o_traj = json.loads((ORIG / "trajectories_summary.json").read_text(encoding="utf-8"))
    b_traj = {(t["rule"], t["queue"], t["input_id"], t["variant"], t["history"]): t for t in json.loads((BLIND / "trajectories_summary.json").read_text(encoding="utf-8"))}
    t_diffs = []
    for rule in ("G2b", "G4b", "S1a", "S1b"):
        for iid, o in o_traj[rule]["A"].items():
            b = b_traj[(rule, "A", iid, "main", "base")]
            checks = [
                ("stop", o["stop"], b["term_t"]), ("exploded", o["exploded"], b["exploded_at"] is not None),
                ("repeat", o["repeat"], b["repeat"]),
                ("N_init", o["N_init"], b["N_init"]), ("N_min", o["N_min"], b["N_min"]),
                ("N_max", o["N_max"], b["N_max"]), ("N_end", o["N_end"], b["N_end"]),
                ("K_init", o["K_init"], b["K_init"]), ("K_min", o["K_min"], b["K_min"]),
                ("K_max", o["K_max"], b["K_max"]), ("K_end", o["K_end"], b["K_end"]),
            ]
            for h in ("384", "512", "1024", "2048"):
                oc, bc = o["checkpoints"][h], b["cutoffs"][h]
                checks.append((f"cp.{h}.class", oc["classification"], bc["classification"]))
                ow = [hh["witness"] for hh in oc["halves"]] if oc.get("halves") else [None, None]
                checks.append((f"cp.{h}.witness", ow, bc["witness"]))
            for name, ov, bv in checks:
                if ov != bv: t_diffs.append(((rule, "A", iid), name, ov, bv))
        for iid, hdict in o_traj[rule]["B"].items():
            for hk, o in hdict.items():
                b = b_traj[(rule, "B", iid, "main", hk)]
                for name, ov, bv in [
                    ("stop", o["stop"], b["term_t"]), ("exploded", o["exploded"], b["exploded_at"] is not None),
                    ("repeat", o["repeat"], b["repeat"]), ("N_max", o["N_max"], b["N_max"]),
                    ("N_end", o["N_end"], b["N_end"]), ("K_max", o["K_max"], b["K_max"]), ("K_end", o["K_end"], b["K_end"]),
                ]:
                    if ov != bv: t_diffs.append(((rule, "B", iid, hk), name, ov, bv))
        for iid, vdict in o_traj[rule]["D"].items():
            for var, hdict in vdict.items():
                for hk, o in hdict.items():
                    b = b_traj[(rule, "D", iid, var, hk)]
                    for name, ov, bv in [
                        ("stop", o["stop"], b["term_t"]), ("exploded", o["exploded"], b["exploded_at"] is not None),
                        ("repeat", o["repeat"], b["repeat"]), ("N_max", o["N_max"], b["N_max"]),
                        ("N_end", o["N_end"], b["N_end"]), ("K_max", o["K_max"], b["K_max"]), ("K_end", o["K_end"], b["K_end"]),
                    ]:
                        if ov != bv: t_diffs.append(((rule, "D", iid, var, hk), name, ov, bv))
    print(f"\n=== 3. TRAJECTORIES (864 runs incl. 576 A witnesses) ===")
    print(f"Total diffs: {len(t_diffs)}")
    if t_diffs: print("First 5:", t_diffs[:5])

    # 624 ledgers (3,744 ints)
    b_led = {(x["rule"], x["queue"], x["input_id"], x["history"]): x for x in b_diag["ledgers"]}
    keymap = [("expand", "expand"), ("absorb", "absorb"), ("bud", "sprout"), ("death", "apoptosis"), ("new_parent_K", "new_parent_K"), ("fold_delta_K", "phase1_dK")]
    l_checked = 0; l_diffs = []
    for rule in ("G2b", "G4b", "S1a", "S1b"):
        for q in ("A", "B"):
            for key, oe in o_diag["edits"][rule][q].items():
                iid, hk = key.split("/")
                be = b_led[(rule, q, iid, hk)]
                l_checked += 1
                for ok, bk in keymap:
                    if oe[ok] != be[bk]: l_diffs.append(((rule, q, iid, hk), ok, oe[ok], be[bk]))
    print(f"\n=== 4. ACTION LEDGERS ({l_checked} x 6 = {l_checked*6} ints) ===")
    print(f"Total diffs: {len(l_diffs)}")
    if l_diffs: print("First 5:", l_diffs[:5])

    # 5. Damage curves (A + C)
    b_admg = {(d["rule"], d["input_id"]): d for d in b_diag["base_damage"] if d["queue"] == "A"}
    b_cdmg = {(d["rule"], d["input_id"], d["history"]): d for d in b_diag["injured_damage"]}
    dmg_diffs = []
    dmg_status_fmt = []
    for rule in ("G2b", "G4b", "S1a", "S1b"):
        for iid, o in o_diag["details"][rule]["A_damage"].items():
            b = b_admg[(rule, iid)]
            if o["status"] != b["status"]:
                if o["status"] == "runaway_explosion" and b["status"] == "ok" and b.get("exploded_at") is not None:
                    dmg_status_fmt.append((rule, "A", iid, o["explosion_delta"], b["exploded_at"]))
                else:
                    dmg_diffs.append(((rule, "A", iid), "status", o["status"], b["status"])); continue
            if b["status"] == "ok":
                if o["target"][:3] != b["target"][:3] or [x + 1 for x in o["endpoints"]] != b["exclude"]:
                    dmg_diffs.append(((rule, "A", iid), "target/endpoints", (o["target"], o["endpoints"]), (b["target"], b["exclude"])))
                for k1, k2 in [("repeat", "repeat"), ("explosion_delta", "exploded_at"), ("first_equal", "first_equal"), ("peak_16", "peak_16"), ("spread_16", "spread_16"), ("spread_64", "spread_64"), ("spread_128", "spread_128"), ("spread_256", "spread_256"), ("outside_affected_64", "outside_64"), ("outside_affected_128", "outside_128"), ("outside_affected_256", "outside_256")]:
                    if o[k1] != b[k2]: dmg_diffs.append(((rule, "A", iid), k1, o[k1], b[k2]))
                for h in ("64", "128", "256"):
                    if o[f"class_{h}"] != b["classes"][h]: dmg_diffs.append(((rule, "A", iid), f"class_{h}", o[f"class_{h}"], b["classes"][h]))
        for iid, g in o_diag["details"][rule]["groups"].items():
            for hk, o in g["damage"].items():
                b = b_cdmg[(rule, iid, hk)]
                if o["status"] != b["status"]:
                    if o["status"] == "runaway_explosion" and b["status"] == "ok" and b.get("exploded_at") is not None:
                        dmg_status_fmt.append((rule, "C", iid, hk, o["explosion_delta"], b["exploded_at"]))
                    else:
                        dmg_diffs.append(((rule, "C", iid, hk), "status", o["status"], b["status"])); continue
                if b["status"] == "ok":
                    if o["target"][:3] != b["target"][:3] or [x + 1 for x in o["endpoints"]] != b["exclude"]:
                        dmg_diffs.append(((rule, "C", iid, hk), "target/endpoints", (o["target"], o["endpoints"]), (b["target"], b["exclude"])))
                    for k1, k2 in [("repeat", "repeat"), ("explosion_delta", "exploded_at"), ("first_equal", "first_equal"), ("peak_16", "peak_16"), ("spread_128", "spread_128"), ("outside_affected_128", "outside_128")]:
                        if o[k1] != b[k2]: dmg_diffs.append(((rule, "C", iid, hk), k1, o[k1], b[k2]))
                    if o["class_128"] != b["classes"]["128"]: dmg_diffs.append(((rule, "C", iid, hk), "class_128", o["class_128"], b["classes"]["128"]))
    print(f"\n=== 5. DAMAGE CURVES (A + C) ===")
    print(f"Substantive diffs: {len(dmg_diffs)}, format-only explosion status diffs: {len(dmg_status_fmt)}")
    if dmg_diffs: print("First 5:", dmg_diffs[:5])
    if dmg_status_fmt: print("Format-only status:", dmg_status_fmt[:5])

    # 6. 16 verdicts & identity
    o_sum = json.loads((ORIG / "summary.json").read_text(encoding="utf-8"))
    b_sum = json.loads((BLIND / "summary.json").read_text(encoding="utf-8"))
    v_map = {"seed": "minimal", "stability": "long_safety", "memory": "memory", "ablation": "ablation"}
    v_diffs = [(rule, ok, o_sum["candidates"][rule]["verdicts"][ok], b_sum["verdicts"][rule][bk])
               for rule in ("G2b", "G4b", "S1a", "S1b") for ok, bk in v_map.items()
               if o_sum["candidates"][rule]["verdicts"][ok] != b_sum["verdicts"][rule][bk]]
    print(f"\n=== 6. VERDICTS (16) ===")
    print(f"Total diffs: {len(v_diffs)}")
    if v_diffs: print("Diffs:", v_diffs)

    b_grp = {(g["rule"], g["input_id"]): g for g in b_diag["groups"]}
    id_diffs = []
    for rule in ("G2b", "G4b", "S1a", "S1b"):
        for iid, g in o_diag["details"][rule]["groups"].items():
            bg = b_grp[(rule, iid)]
            for ch in ("N", "P0", "P1", "J"):
                oi, bi = g["identity"][ch], bg["C"]["channels"][ch]
                if oi.get("strict_hits") is not None and oi["strict_hits"] != bi["strict_hits"]:
                    id_diffs.append(((rule, iid, ch), "strict_hits", oi["strict_hits"], bi["strict_hits"]))
                if oi.get("shared_hits") is not None and abs(oi["shared_hits"] - bi["shared_hits"]) > 1e-9:
                    id_diffs.append(((rule, iid, ch), "shared_hits", oi["shared_hits"], bi["shared_hits"]))
                if oi.get("nearest") is not None and oi["nearest"] != bi["nearest_neighbors"]:
                    id_diffs.append(((rule, iid, ch), "nearest", oi["nearest"], bi["nearest_neighbors"]))
    print(f"\n=== 7. IDENTITY MATCHING (60 groups x 4 channels) ===")
    print(f"Total diffs: {len(id_diffs)}")
    if id_diffs: print("First 5:", id_diffs[:5])

    # 8. Ablation counts & diffs
    abl_diffs = []
    for rule in ("G2b", "G4b", "S1a", "S1b"):
        ob = o_sum["candidates"][rule]["D"]
        bb = b_sum["rules"][rule]["ablation"]
        for var in ("main", "freeze_inner", "no_growth"):
            for ok, bk in (("C", "C_hit"), ("living_512", "living_512"), ("localized_64", "loc_64")):
                if var in ob and ok in ob[var] and ob[var][ok] != bb[var][bk]:
                    abl_diffs.append((rule, var, ok, ob[var][ok], bb[var][bk]))
    print(f"\n=== 8. ABLATION COUNTS ===")
    print(f"Total diffs: {len(abl_diffs)}")
    if abl_diffs: print("Diffs:", abl_diffs)


if __name__ == "__main__":
    main()
