#!/usr/bin/env python3
"""Independent Phase-2 comparator for Round 14 blind review.

Does NOT modify any sealed files in atom/round14_agy_blind/ or any files in atom/round14/.
"""
import csv
import json
import os
from collections import Counter

BLIND_DIR = "/Users/wang/Documents/ai语言推进/atom/round14_agy_blind"
REF_DIR = "/Users/wang/Documents/ai语言推进/atom/round14"
RULES = ["S1b", "P-M2", "P-M3", "B-2B"]


def load_json(base, name):
    with open(os.path.join(base, name), "r", encoding="utf-8") as f:
        return json.load(f)


def compare_readings():
    with open(os.path.join(BLIND_DIR, "readings.csv"), "r", encoding="utf-8") as f:
        b_rows = list(csv.DictReader(f))
    with open(os.path.join(REF_DIR, "readings.csv"), "r", encoding="utf-8") as f:
        r_rows = list(csv.DictReader(f))
    cols = list(b_rows[0].keys()) if b_rows else []
    r_cols = list(r_rows[0].keys()) if r_rows else []
    diffs = []
    if len(b_rows) != len(r_rows):
        diffs.append(("len", len(b_rows), len(r_rows)))
    for i, (b, r) in enumerate(zip(b_rows, r_rows)):
        if b != r:
            for k in sorted(set(cols) | set(r_cols)):
                if b.get(k) != r.get(k):
                    diffs.append((i, b.get("rule"), b.get("queue"), b.get("input_id"), b.get("variant"), b.get("history"), k, b.get(k), r.get(k)))
    return {
        "blind_rows": len(b_rows),
        "ref_rows": len(r_rows),
        "header_match": cols == r_cols,
        "diff_count": len(diffs),
        "first_diffs": diffs[:20],
    }


def compare_events(b_diag, r_diag):
    def key(e):
        return (e["rule"], e["queue"], e["input_id"], e["variant"], e["history"], e["route"], e["time"], e["N"], e["K"], e.get("reason", "runaway_explosion"))
    b_evs = Counter(key(e) for e in b_diag["events"])
    r_evs = Counter(key(e) for e in r_diag["events"])
    only_b = list((b_evs - r_evs).elements())
    only_r = list((r_evs - b_evs).elements())
    return {
        "blind_count": len(b_diag["events"]),
        "ref_count": len(r_diag["events"]),
        "exact_match": b_evs == r_evs,
        "only_blind_count": len(only_b),
        "only_ref_count": len(only_r),
        "only_blind_sample": only_b[:10],
        "only_ref_sample": only_r[:10],
    }


def compare_trajectories(b_traj, r_traj):
    diffs = []
    cutoff_diffs = []
    witness_diffs = []
    total_runs = 0
    total_cutoffs = 0
    for rule in RULES:
        # A
        for iid, r in r_traj[rule]["A"].items():
            total_runs += 1
            b = b_traj[rule]["A"][iid]
            for fld in ["stop", "exploded", "repeat", "N_init", "N_min", "N_max", "N_end", "K_init", "K_min", "K_max", "K_end", "K_threshold", "prefix_sha256", "N_series", "K_series"]:
                if b.get(fld) != r.get(fld):
                    diffs.append((rule, "A", iid, "base", fld, b.get(fld) if fld not in ("N_series", "K_series") else f"len={len(b.get(fld,[]))}", r.get(fld) if fld not in ("N_series", "K_series") else f"len={len(r.get(fld,[]))}"))
            for h, rc in r["checkpoints"].items():
                total_cutoffs += 1
                bc = b["checkpoints"][h]
                if bc["classification"] != rc["classification"]:
                    cutoff_diffs.append((rule, "A", iid, h, bc["classification"], rc["classification"]))
                if rc.get("halves") and bc.get("halves"):
                    for i in range(min(len(rc["halves"]), len(bc["halves"]))):
                        if bc["halves"][i].get("witness") != rc["halves"][i].get("witness"):
                            witness_diffs.append((rule, "A", iid, h, f"half{i}", bc["halves"][i].get("witness"), rc["halves"][i].get("witness")))
        # B
        for iid, hmap in r_traj[rule]["B"].items():
            for h, r in hmap.items():
                total_runs += 1
                b = b_traj[rule]["B"][iid][h]
                for fld in ["stop", "exploded", "repeat", "N_init", "N_min", "N_max", "N_end", "K_init", "K_min", "K_max", "K_end", "prefix_sha256"]:
                    if b.get(fld) != r.get(fld):
                        diffs.append((rule, "B", iid, h, fld, b.get(fld), r.get(fld)))
        # D
        for iid, vmap in r_traj[rule]["D"].items():
            for var, r in vmap.items():
                total_runs += 1
                b = b_traj[rule]["D"][iid][var]
                for fld in ["stop", "exploded", "repeat", "N_init", "N_min", "N_max", "N_end", "K_init", "K_min", "K_max", "K_end", "prefix_sha256", "N_series", "K_series"]:
                    if b.get(fld) != r.get(fld):
                        diffs.append((rule, f"D:{var}", iid, "000", fld, b.get(fld) if fld not in ("N_series", "K_series") else f"len={len(b.get(fld,[]))}", r.get(fld) if fld not in ("N_series", "K_series") else f"len={len(r.get(fld,[]))}"))
    return {
        "total_runs": total_runs,
        "total_A_cutoffs": total_cutoffs,
        "field_diff_count": len(diffs),
        "cutoff_diff_count": len(cutoff_diffs),
        "witness_diff_count": len(witness_diffs),
        "first_field_diffs": diffs[:15],
        "first_cutoff_diffs": cutoff_diffs[:15],
        "first_witness_diffs": witness_diffs[:10],
    }


def compare_edits(b_diag, r_diag):
    diffs = []
    total_ledgers = 0
    total_ints = 0
    fields = ["expand", "absorb", "bud", "death", "new_parent_K", "fold_delta_K"]
    for rule in RULES:
        for q in ("A", "B"):
            for k, rl in r_diag["edits"][rule][q].items():
                total_ledgers += 1
                bl = b_diag["edits"][rule][q].get(k)
                if bl is None:
                    diffs.append((rule, q, k, "missing"))
                    continue
                for fld in fields:
                    total_ints += 1
                    if bl[fld] != rl[fld]:
                        diffs.append((rule, q, k, fld, bl[fld], rl[fld]))
    return {"total_ledgers": total_ledgers, "total_ints": total_ints, "diff_count": len(diffs), "first_diffs": diffs[:15]}


def compare_damage(b_diag, r_diag):
    scalar_diffs = []
    frame_diffs = []
    status_label_diffs = []
    total_trials = 0
    total_frames = 0
    total_frames_ref = 0
    for rule in RULES:
        for iid, rd in sorted(r_diag["details"][rule]["A_damage"].items()):
            total_trials += 1
            bd = b_diag["details"][rule]["A_damage"].get(iid)
            total_frames_ref += len(rd.get("curve", []))
            total_frames += len(bd.get("curve", [])) if bd else 0
            _cmp_dmg(rule, "A", iid, bd, rd, [64, 128, 256], scalar_diffs, frame_diffs, status_label_diffs)
        for iid, grp in sorted(r_diag["details"][rule]["groups"].items()):
            for h, rd in sorted(grp["damage"].items()):
                total_trials += 1
                bd = b_diag["details"][rule]["groups"][iid]["damage"].get(h)
                total_frames_ref += len(rd.get("curve", []))
                total_frames += len(bd.get("curve", [])) if bd else 0
                _cmp_dmg(rule, f"C:{iid}", h, bd, rd, [64, 128], scalar_diffs, frame_diffs, status_label_diffs)
    return {
        "total_trials": total_trials,
        "total_frames_blind": total_frames,
        "total_frames_ref": total_frames_ref,
        "scalar_diff_count": len(scalar_diffs),
        "first_scalar_diffs": scalar_diffs[:15],
        "frame_diff_count": len(frame_diffs),
        "first_frame_diffs": frame_diffs[:15],
        "status_label_diff_count": len(status_label_diffs),
        "status_label_diffs": status_label_diffs[:10],
    }


def _cmp_dmg(rule, ctx, key, bd, rd, horizons, scalar_diffs, frame_diffs, status_label_diffs):
    if bd is None:
        scalar_diffs.append((rule, ctx, key, "missing_in_blind"))
        return
    if bd.get("status") != rd.get("status"):
        if {bd.get("status"), rd.get("status")} == {"ok", "runaway_explosion"}:
            status_label_diffs.append((rule, ctx, key, bd.get("status"), rd.get("status")))
        else:
            scalar_diffs.append((rule, ctx, key, "status", bd.get("status"), rd.get("status")))
    for fld in ["target", "endpoints", "repeat", "collapse", "explosion_delta", "natural_explosion_delta", "first_equal", "peak_16", "surface_steps", "spread_16", "outside_affected_16", "spread_64", "outside_affected_64", "class_64", "spread_128", "outside_affected_128", "class_128", "spread_256", "outside_affected_256", "class_256"]:
        if fld in rd or fld in bd:
            bv, rv = bd.get(fld), rd.get(fld)
            if isinstance(bv, float) and isinstance(rv, float):
                if abs(bv - rv) > 1e-12:
                    scalar_diffs.append((rule, ctx, key, fld, bv, rv))
            elif bv != rv:
                scalar_diffs.append((rule, ctx, key, fld, bv, rv))
    bc = bd.get("curve", [])
    rc = rd.get("curve", [])
    if len(bc) != len(rc):
        scalar_diffs.append((rule, ctx, key, "curve_len", len(bc), len(rc)))
    for i in range(min(len(bc), len(rc))):
        if bc[i] != rc[i]:
            frame_diffs.append((rule, ctx, key, f"delta={i}", bc[i], rc[i]))


def compare_identity_D_verdicts(b_sum, r_sum, b_diag, r_diag):
    v_diffs = []
    for rule in RULES:
        if b_sum["candidates"][rule]["verdicts"] != r_sum["candidates"][rule]["verdicts"]:
            v_diffs.append((rule, b_sum["candidates"][rule]["verdicts"], r_sum["candidates"][rule]["verdicts"]))

    id_diffs = []
    id_groups = 0
    for rule in RULES:
        for iid, rgrp in sorted(r_diag["details"][rule]["groups"].items()):
            id_groups += 1
            bgrp = b_diag["details"][rule]["groups"][iid]
            for ch in ("N", "P0", "P1", "J"):
                ri = rgrp["identity"][ch]
                bi = bgrp["identity"][ch]
                if bi["strict"] != ri["strict"] or abs(bi["fractional"] - ri["fractional"]) > 1e-12 or bi["same"] != ri["same"]:
                    id_diffs.append((rule, iid, ch, (bi["strict"], bi["fractional"], bi["same"]), (ri["strict"], ri["fractional"], ri["same"])))

    d_diffs = []
    for rule in RULES:
        for m in ("C_hit", "living", "live_local"):
            bm = b_sum["candidates"][rule]["D"][m]
            rm = r_sum["candidates"][rule]["D"][m]
            if bm["counts"] != rm["counts"] or bm["margin"] != rm["margin"]:
                d_diffs.append((rule, m, bm, rm))
        for iid, vv in r_diag["details"][rule]["D_pairs"].items():
            for var, robj in vv.items():
                bobj = b_diag["details"][rule]["D_pairs"][iid][var]
                if bobj != robj:
                    d_diffs.append((rule, f"D_pairs:{iid}/{var}", bobj, robj))

    # Compare cycles_2048 & B@512 split against mechanisms
    cyc_diffs = []
    b512_diffs = []
    for rule in RULES:
        bcyc = b_sum["cycles_2048"][rule]
        rmech = r_sum["mechanisms"][rule]
        b_list = sorted((c["sha256"], c["period"], sorted(c["members"])) for c in bcyc["cycles"])
        r_list = sorted((c["sha256"], c["period"], sorted(c["members"])) for c in rmech["cycles"])
        if b_list != r_list or sorted(bcyc["unrepeated_living"]) != sorted(rmech["open"]):
            cyc_diffs.append((rule, b_list, r_list, bcyc["unrepeated_living"], rmech["open"]))
        # B@512 split
        rb = rmech.get("B512") or rmech.get("b512") or rmech.get("split_512") or rmech.get("collision_split")
        if rb is not None:
            for ch in ("N", "J"):
                if ch in rb:
                    # Compare counts dict
                    bs = b_sum["b512_split"][rule][ch]
                    rs = rb[ch].get("counts", rb[ch]) if isinstance(rb[ch], dict) else rb[ch]
                    if bs != rs:
                        b512_diffs.append((rule, ch, bs, rs))

    return {
        "verdict_diff_count": len(v_diffs),
        "verdict_diffs": v_diffs,
        "identity_groups": id_groups,
        "identity_diff_count": len(id_diffs),
        "identity_diffs": id_diffs[:15],
        "D_diff_count": len(d_diffs),
        "D_diffs": d_diffs[:10],
        "cycles_2048_diff_count": len(cyc_diffs),
        "cycles_2048_diffs": cyc_diffs[:5],
        "b512_split_diff_count": len(b512_diffs),
        "b512_split_diffs": b512_diffs[:10],
        "ref_mechanisms_keys": list(r_sum["mechanisms"]["S1b"].keys()),
    }


def main():
    b_sum = load_json(BLIND_DIR, "summary.json")
    r_sum = load_json(REF_DIR, "summary.json")
    b_traj = load_json(BLIND_DIR, "trajectories_summary.json")
    r_traj = load_json(REF_DIR, "trajectories_summary.json")
    b_diag = load_json(BLIND_DIR, "diagnostics.json")
    r_diag = load_json(REF_DIR, "diagnostics.json")

    res = {
        "readings": compare_readings(),
        "events": compare_events(b_diag, r_diag),
        "trajectories": compare_trajectories(b_traj, r_traj),
        "edits": compare_edits(b_diag, r_diag),
        "damage": compare_damage(b_diag, r_diag),
        "identity_D_verdicts": compare_identity_D_verdicts(b_sum, r_sum, b_diag, r_diag),
    }

    with open(os.path.join(BLIND_DIR, "compare_result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    print("=== ROUND 14 COMPARISON SUMMARY ===")
    for k, v in res.items():
        print(f"\n[{k}]")
        for sk, sv in v.items():
            print(f"  {sk}: {sv}")


if __name__ == "__main__":
    main()
