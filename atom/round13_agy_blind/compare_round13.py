#!/usr/bin/env python3
"""Independent Phase-2 comparator for Round 13 blind review.

Does NOT modify any sealed files in atom/round13_agy_blind/ or any files in atom/round13/.
"""
import csv
import json
import os
from collections import Counter

BLIND_DIR = "/Users/wang/Documents/ai语言推进/atom/round13_agy_blind"
REF_DIR = "/Users/wang/Documents/ai语言推进/atom/round13"
RULES = ["S1b", "S1f", "S1h", "S1g"]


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
        "blind_cols": cols,
        "ref_cols": r_cols,
        "diff_count": len(diffs),
        "first_diffs": diffs[:20],
    }


def compare_events(b_diag, r_diag):
    def norm_route(rt):
        return rt.split("@")[0] if isinstance(rt, str) else rt
    b_evs = Counter(
        (e["rule"], e["queue"], e["input_id"], e["variant"], e["history"], norm_route(e["phase"]), e["t"], e["N"], e["K"])
        for e in b_diag["explosions"]
    )
    r_evs = Counter(
        (e["rule"], e["queue"], e["input_id"], e["variant"], e["history"], norm_route(e["route"]), e["time"], e["N"], e["K"])
        for e in r_diag["events"]
    )
    only_blind = list((b_evs - r_evs).elements())
    only_ref = list((r_evs - b_evs).elements())
    return {
        "blind_count": len(b_diag["explosions"]),
        "ref_count": len(r_diag["events"]),
        "exact_match": b_evs == r_evs,
        "only_blind_count": len(only_blind),
        "only_ref_count": len(only_ref),
        "only_blind_sample": only_blind[:10],
        "only_ref_sample": only_ref[:10],
    }


def compare_trajectories(b_traj_list, r_traj):
    b_map = {}
    for item in b_traj_list:
        b_map[(item["rule"], item["queue"], item["input_id"], item["variant"], item["history"])] = item

    diffs = []
    cutoff_diffs = []
    witness_diffs = []
    total_runs = 0
    total_cutoffs = 0

    for rule in RULES:
        # Queue A
        for iid, r in r_traj[rule]["A"].items():
            total_runs += 1
            b = b_map[(rule, "A", iid, "main", "base")]
            _cmp_traj_fields(rule, "A", iid, "main", "base", b, r, diffs)
            for h, rc in r["checkpoints"].items():
                total_cutoffs += 1
                bc = b["cutoffs"][h]
                if bc["classification"] != rc["classification"]:
                    cutoff_diffs.append((rule, "A", iid, h, "classification", bc["classification"], rc["classification"]))
                if rc.get("halves") and bc.get("witness"):
                    for i in range(min(2, len(rc["halves"]))):
                        rw = rc["halves"][i].get("witness")
                        bw = bc["witness"][i]
                        if bw != rw:
                            witness_diffs.append((rule, "A", iid, h, f"half{i}", bw, rw))

        # Queue B
        for iid, hist_map in r_traj[rule]["B"].items():
            for hist, r in hist_map.items():
                total_runs += 1
                b = b_map[(rule, "B", iid, "main", hist)]
                _cmp_traj_fields(rule, "B", iid, "main", hist, b, r, diffs)
            for h, rc in r.get("checkpoints", {}).items():
                if h in b.get("cutoffs", {}) and b["cutoffs"][h]["classification"] != rc["classification"]:
                    cutoff_diffs.append((rule, "B", iid, f"{hist}@{h}", "classification", b["cutoffs"][h]["classification"], rc["classification"]))

        # Queue D (ref stores {iid: {variant: {history: ...}}} or {variant: {...}})
        for iid, var_map in r_traj[rule]["D"].items():
            for var, r_or_h in var_map.items():
                if isinstance(r_or_h, dict) and "stop" in r_or_h:
                    total_runs += 1
                    b = b_map[(rule, "D", iid, var, "000")]
                    _cmp_traj_fields(rule, "D", iid, var, "000", b, r_or_h, diffs)
                elif isinstance(r_or_h, dict):
                    for hist, r in r_or_h.items():
                        total_runs += 1
                        b = b_map[(rule, "D", iid, var, hist)]
                        _cmp_traj_fields(rule, "D", iid, var, hist, b, r, diffs)

    return {
        "blind_runs": len(b_traj_list),
        "ref_runs": total_runs,
        "total_A_cutoffs": total_cutoffs,
        "field_diff_count": len(diffs),
        "cutoff_diff_count": len(cutoff_diffs),
        "witness_diff_count": len(witness_diffs),
        "first_field_diffs": diffs[:20],
        "first_cutoff_diffs": cutoff_diffs[:20],
        "first_witness_diffs": witness_diffs[:10],
    }


def _cmp_traj_fields(rule, q, iid, var, hist, b, r, diffs):
    pairs = [
        ("term_t", "stop"),
        ("exploded_at", "exploded"),
        ("repeat", "repeat"),
        ("N_init", "N_init"),
        ("N_min", "N_min"),
        ("N_max", "N_max"),
        ("N_end", "N_end"),
        ("K_init", "K_init"),
        ("K_min", "K_min"),
        ("K_max", "K_max"),
        ("K_end", "K_end"),
    ]
    for bf, rf in pairs:
        bv = b.get(bf)
        rv = r.get(rf)
        if bv != rv:
            # exploded: ref might be bool or int
            if bf == "exploded_at" and isinstance(rv, bool) and (bv is not None) == rv:
                continue
            diffs.append((rule, q, iid, var, hist, f"{bf}/{rf}", bv, rv))
    if "late_128_K_mean" in b and "late_128_K_mean" in r and b["late_128_K_mean"] != r["late_128_K_mean"]:
        diffs.append((rule, q, iid, var, hist, "late_128_K_mean", b["late_128_K_mean"], r["late_128_K_mean"]))


def compare_edits(b_diag, r_diag):
    field_map = [
        ("expand", "expand"),
        ("absorb", "absorb"),
        ("sprout", "bud"),
        ("apoptosis", "death"),
        ("new_parent_K", "new_parent_K"),
        ("phase1_dK", "fold_delta_K"),
    ]
    b_map = {(e["rule"], e["queue"], f"{e['input_id']}/{e['history']}"): e for e in b_diag["ledgers"]}
    diffs = []
    total_ledgers = 0
    total_ints = 0
    for rule in RULES:
        for q in ["A", "B"]:
            r_dict = r_diag["edits"][rule][q]
            for k, rl in r_dict.items():
                total_ledgers += 1
                bl = b_map.get((rule, q, k))
                if bl is None:
                    diffs.append((rule, q, k, "missing_in_blind", None, rl))
                    continue
                for bf, rf in field_map:
                    total_ints += 1
                    bv = bl[bf]
                    rv = rl[rf]
                    if bv != rv:
                        diffs.append((rule, q, k, f"{bf}/{rf}", bv, rv))
    return {
        "blind_ledgers": len(b_diag["ledgers"]),
        "ref_ledgers": total_ledgers,
        "total_ints": total_ints,
        "diff_count": len(diffs),
        "first_diffs": diffs[:20],
    }


def compare_apoptosis(b_sum, b_diag, r_diag):
    b_map = {(e["rule"], e["queue"], f"{e['input_id']}/{e['history']}"): e for e in b_diag["apoptosis_ledgers"]}
    summary_diffs = []
    entry_diffs = []
    total_entries = 0
    for rule in RULES:
        for q in ["A", "B"]:
            bs = b_sum["rules"][rule]["apoptosis_stats"][q]
            rs = r_diag["death_rates"][rule][q]
            if (bs["opportunities"], bs["apoptosis"], bs["rate"]) != (rs["eligible"], rs["deaths"], rs["rate"]):
                summary_diffs.append((rule, q, bs, rs))
            for k, re in r_diag["exposure"][rule][q].items():
                total_entries += 1
                be = b_map.get((rule, q, k))
                if be is None:
                    entry_diffs.append((rule, q, k, "missing_in_blind", None, re))
                elif be["opportunities"] != re["eligible"] or be["apoptosis"] != re["deaths"]:
                    entry_diffs.append((rule, q, k, be, re))
    return {
        "total_entries": total_entries,
        "summary_diff_count": len(summary_diffs),
        "summary_diffs": summary_diffs,
        "entry_diff_count": len(entry_diffs),
        "first_entry_diffs": entry_diffs[:20],
    }


def compare_tail_K(b_sum, r_sum):
    diffs = []
    for rule in RULES:
        br = b_sum["rules"][rule]
        rt = r_sum["tail_K"][rule]
        if br["random_finishers"] != rt["count"]:
            diffs.append((rule, "count", br["random_finishers"], rt["count"]))
        if abs(br["random_late_128_K_mean"] - rt["mean"]) > 1e-12:
            diffs.append((rule, "mean", br["random_late_128_K_mean"], rt["mean"]))
    return {"diff_count": len(diffs), "diffs": diffs}


def compare_damage(b_diag, r_diag):
    b_A = {(x["rule"], x["input_id"]): x for x in b_diag["base_damage"] if x.get("queue") == "A" and x.get("variant") == "main"}
    b_C = {(x["rule"], x["input_id"], x["history"]): x for x in b_diag["injured_damage"]}

    scalar_diffs = []
    frame_diffs = []
    status_label_diffs = []
    total_trials = 0
    total_frames_ref = 0
    total_frames_blind = 0
    total_frames_compared = 0

    for rule in RULES:
        for iid, rd in sorted(r_diag["details"][rule]["A_damage"].items()):
            total_trials += 1
            bd = b_A.get((rule, iid))
            if bd is None:
                scalar_diffs.append((rule, "A", iid, "missing_in_blind", None, None))
                continue
            total_frames_ref += len(rd.get("curve", []))
            total_frames_blind += len(bd.get("diffs", []))
            total_frames_compared += min(len(rd.get("curve", [])), len(bd.get("diffs", [])))
            _cmp_one_dmg(rule, "A", iid, bd, rd, [64, 128, 256], scalar_diffs, frame_diffs, status_label_diffs)

        for iid, grp in sorted(r_diag["details"][rule]["groups"].items()):
            for h, rd in sorted(grp["damage"].items()):
                total_trials += 1
                bd = b_C.get((rule, iid, h))
                if bd is None:
                    scalar_diffs.append((rule, f"C:{iid}", h, "missing_in_blind", None, None))
                    continue
                total_frames_ref += len(rd.get("curve", []))
                total_frames_blind += len(bd.get("diffs", []))
                total_frames_compared += min(len(rd.get("curve", [])), len(bd.get("diffs", [])))
                _cmp_one_dmg(rule, f"C:{iid}", h, bd, rd, [64, 128], scalar_diffs, frame_diffs, status_label_diffs)

    return {
        "total_trials": total_trials,
        "total_frames_ref": total_frames_ref,
        "total_frames_blind": total_frames_blind,
        "total_frames_compared": total_frames_compared,
        "scalar_diff_count": len(scalar_diffs),
        "first_scalar_diffs": scalar_diffs[:20],
        "frame_diff_count": len(frame_diffs),
        "first_frame_diffs": frame_diffs[:20],
        "status_label_diff_count": len(status_label_diffs),
        "status_label_diffs": status_label_diffs[:10],
    }


def _cmp_one_dmg(rule, ctx, key, bd, rd, horizons, scalar_diffs, frame_diffs, status_label_diffs):
    bs = bd.get("status")
    rs = rd.get("status")
    if bs != rs:
        if {bs, rs} == {"runaway_explosion", "ok"}:
            status_label_diffs.append((rule, ctx, key, bs, rs))
        else:
            scalar_diffs.append((rule, ctx, key, "status", bs, rs))

    # target prefix3 (A has 3 elems in blind, C has 4 elems in both)
    if rd.get("target") is not None and bd.get("target") is not None:
        bt = list(bd["target"])
        rt = list(rd["target"])
        if bt[:3] != rt[:3]:
            scalar_diffs.append((rule, ctx, key, "target_prefix3", bt[:3], rt[:3]))

    # endpoints: blind exclude is 1-based, ref endpoints is 0-based
    if rd.get("endpoints") is not None and bd.get("exclude") is not None:
        r_ep_1 = [x + 1 for x in rd["endpoints"]]
        if list(bd["exclude"]) != r_ep_1:
            scalar_diffs.append((rule, ctx, key, "endpoints_1based", bd["exclude"], r_ep_1))

    # repeat, collapse, explosion_delta, natural_explosion_delta, first_equal, peak_16, surface_steps
    for bf, rf in [
        ("repeat", "repeat"),
        ("exploded_at", "explosion_delta"),
        ("nat_exp_at", "natural_explosion_delta"),
        ("first_equal", "first_equal"),
        ("peak_16", "peak_16"),
        ("sig_dev_steps", "surface_steps"),
        ("spread_16", "spread_16"),
        ("spread_64", "spread_64"),
        ("spread_128", "spread_128"),
        ("spread_256", "spread_256"),
        ("outside_64", "outside_affected_64"),
        ("outside_128", "outside_affected_128"),
        ("outside_256", "outside_affected_256"),
    ]:
        if rf in rd and bf in bd:
            bv = bd[bf]
            rv = rd[rf]
            if isinstance(bv, float) and isinstance(rv, float):
                if abs(bv - rv) > 1e-12:
                    scalar_diffs.append((rule, ctx, key, bf, bv, rv))
            elif bv != rv:
                scalar_diffs.append((rule, ctx, key, bf, bv, rv))

    for h in horizons:
        bc = bd["classes"].get(str(h))
        rc = rd.get(f"class_{h}")
        if bc != rc:
            scalar_diffs.append((rule, ctx, key, f"class_{h}", bc, rc))

    # Frame-by-frame curve check
    rc = rd.get("curve", [])
    b_diffs = bd.get("diffs", [])
    b_denoms = bd.get("denoms", [])
    b_outs = bd.get("outsides", [])
    b_sigs = bd.get("sig_devs", [])
    if len(rc) != len(b_diffs):
        scalar_diffs.append((rule, ctx, key, "curve_len", len(b_diffs), len(rc)))
    for i in range(min(len(rc), len(b_diffs))):
        rfr = rc[i]
        # Ref curve entry format may be dict or list
        if isinstance(rfr, dict):
            rd_val = rfr.get("diff")
            rn_val = rfr.get("denom")
            ro_val = rfr.get("outside")
            rs_val = rfr.get("sig_dev", rfr.get("surface_dev"))
            if (b_diffs[i], b_denoms[i], b_outs[i]) != (rd_val, rn_val, ro_val):
                frame_diffs.append((rule, ctx, key, f"delta={i}", (b_diffs[i], b_denoms[i], b_outs[i]), (rd_val, rn_val, ro_val)))
            elif rs_val is not None and b_sigs[i] != rs_val:
                frame_diffs.append((rule, ctx, key, f"delta={i}:sig", b_sigs[i], rs_val))
        else:
            bsig = b_sigs[i] if i < len(b_sigs) else None
            if list(rfr[:4]) != [b_diffs[i], b_denoms[i], b_outs[i], bsig]:
                frame_diffs.append((rule, ctx, key, f"delta={i}", [b_diffs[i], b_denoms[i], b_outs[i], bsig], rfr))


def compare_identity_and_verdicts(b_sum, r_sum, b_diag, r_diag):
    vmap = [("minimal", "seed"), ("long_safety", "stability"), ("memory", "memory"), ("ablation", "ablation")]
    v_diffs = []
    verdict_table = {}
    for rule in RULES:
        bv = b_sum["verdicts"][rule]
        rv = r_sum["candidates"][rule]["verdicts"]
        verdict_table[rule] = {"blind": bv, "ref": rv}
        for bf, rf in vmap:
            if bv[bf] != rv[rf]:
                v_diffs.append((rule, f"{bf}/{rf}", bv[bf], rv[rf]))

    # Compare 60 groups' multi-bit & injured identity
    b_grp_map = {(g["rule"], g["input_id"]): g for g in b_diag["groups"]}
    id_diffs = []
    id_groups = 0
    for rule in RULES:
        for iid, rgrp in sorted(r_diag["details"][rule]["groups"].items()):
            id_groups += 1
            bgrp = b_grp_map.get((rule, iid))
            if bgrp is None:
                id_diffs.append((rule, iid, "missing_in_blind", None, None))
                continue
            # Check injured strict/shared hits per channel
            for ch in ["N", "P0", "P1", "J"]:
                ri = rgrp["identity"][ch]
                bi = bgrp["C"]["channels"][ch]
                if not bi:
                    continue
                if ri is None:
                    id_diffs.append((rule, iid, f"injured:{ch}", bi, None))
                    continue
                if bi.get("strict_hits") != ri["strict"] or abs(bi.get("shared_hits", 0) - ri["fractional"]) > 1e-12:
                    id_diffs.append((rule, iid, f"injured:{ch}", (bi.get("strict_hits"), bi.get("shared_hits")), (ri["strict"], ri["fractional"])))

    # Compare rule-level injured totals
    inj_sum_diffs = []
    for rule in RULES:
        for ch in ["N", "P0", "P1", "J"]:
            if ch not in b_sum["rules"][rule]["injured"]:
                continue
            bi = b_sum["rules"][rule]["injured"][ch]
            ri = r_sum["candidates"][rule]["C"]["identity"][ch]
            if bi["strict_hits"] != ri["strict"] or abs(bi["shared_hits"] / 120.0 - ri["fractional_rate"]) > 1e-12:
                inj_sum_diffs.append((rule, ch, (bi["strict_hits"], bi["shared_hits"] / 120.0), (ri["strict"], ri["fractional_rate"])))

    # Compare D ablation diffs
    d_diffs = []
    for rule in RULES:
        bd = b_sum["rules"][rule]["ablation_diffs"]
        rd = r_sum["candidates"][rule]["D"]
        r_margins = {
            "C_hit": rd["C_hit"]["margin"],
            "living_512": rd["living"]["margin"],
            "loc_64": rd["live_local"]["margin"],
        }
        if bd != r_margins:
            d_diffs.append((rule, bd, r_margins))

    return {
        "verdict_table": verdict_table,
        "verdict_diff_count": len(v_diffs),
        "verdict_diffs": v_diffs,
        "identity_groups": id_groups,
        "identity_diff_count": len(id_diffs),
        "identity_diffs": id_diffs[:15],
        "injured_summary_diff_count": len(inj_sum_diffs),
        "injured_summary_diffs": inj_sum_diffs[:10],
        "D_ablation_diff_count": len(d_diffs),
        "D_ablation_diffs": d_diffs,
    }


def main():
    b_sum = load_json(BLIND_DIR, "summary.json")
    r_sum = load_json(REF_DIR, "summary.json")
    b_traj = load_json(BLIND_DIR, "trajectories_summary.json")
    r_traj = load_json(REF_DIR, "trajectories_summary.json")
    b_diag = load_json(BLIND_DIR, "diagnostics.json")
    r_diag = load_json(REF_DIR, "diagnostics.json")
    r_ver = load_json(REF_DIR, "verification.json")

    res = {
        "ref_verification": {
            k: r_ver.get(k) for k in ["cases", "events", "natural_edit_ledgers", "traces", "damage_frames", "readings", "design_sha256"]
        },
        "readings": compare_readings(),
        "events": compare_events(b_diag, r_diag),
        "trajectories": compare_trajectories(b_traj, r_traj),
        "edits": compare_edits(b_diag, r_diag),
        "apoptosis": compare_apoptosis(b_sum, b_diag, r_diag),
        "tail_K": compare_tail_K(b_sum, r_sum),
        "damage": compare_damage(b_diag, r_diag),
        "identity_and_verdicts": compare_identity_and_verdicts(b_sum, r_sum, b_diag, r_diag),
    }

    with open(os.path.join(BLIND_DIR, "compare_result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    print("=== COMPARISON SUMMARY ===")
    for k in ["readings", "events", "trajectories", "edits", "apoptosis", "tail_K", "damage", "identity_and_verdicts"]:
        print(f"\n[{k}]")
        for sk, sv in res[k].items():
            if sk == "verdict_table":
                continue
            print(f"  {sk}: {sv}")


if __name__ == "__main__":
    main()
