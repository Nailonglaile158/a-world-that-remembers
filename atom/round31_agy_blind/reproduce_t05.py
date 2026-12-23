#!/usr/bin/env python3
"""Exact sparse-dirty + active-frontier + lazy-ring replay engine for Round 31 tape T05.

100% mathematically equivalent (byte-for-byte identical snapshots) to naive replay.
Pure Python 3 standard library only.
"""

from __future__ import annotations

import array
import hashlib
import heapq
import json
import os
import struct
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import reproduce_r31 as r31

T5_BULK_OFF = 286678
T5_CORE = (413170, 413172, 413175, 413176)
T5_CK_AFTER_ROUND = {31: 20341632, 127: 35728896, 128: 35729130}


class T05Index:
    """Immutable geometry and clean-round metadata shared across all T05 cases."""

    def __init__(self, t5_meta: dict, att_all: array.array):
        self.box = t5_meta["box"]
        self.w_box = self.box[1] - self.box[0] + 1
        self.h_box = self.box[3] - self.box[2] + 1
        self.n_sites = 2 * self.w_box * self.h_box
        self.spans = t5_meta["spans"]
        self.bulk_lens = [n for off, n in self.spans if off == T5_BULK_OFF]
        self.num_rounds = len(self.bulk_lens)  # 129 (r = 0..128)
        self.b0 = att_all[T5_BULK_OFF : T5_BULK_OFF + self.bulk_lens[0]]

        self.pre = []
        self.pst = []
        self.round_end_j = []
        cum = 0
        for r in range(self.num_rounds):
            p_off, p_n = self.spans[3 * r]
            b_off, b_n = self.spans[3 * r + 1]
            q_off, q_n = self.spans[3 * r + 2]
            self.pre.append(tuple(int(x) for x in att_all[p_off : p_off + p_n]))
            self.pst.append(tuple(int(x) for x in att_all[q_off : q_off + q_n]))
            cum += p_n + b_n + q_n
            self.round_end_j.append(cum)
        self.j_to_round = {j: r for r, j in enumerate(self.round_end_j)}

        mr = bytearray([255]) * self.n_sites
        rk = array.array("i", [-1]) * self.n_sites
        prev_l = 0
        for r in range(self.num_rounds - 1, -1, -1):
            cur_l = self.bulk_lens[r]
            for pos in range(prev_l, cur_l):
                s = self.b0[pos]
                mr[s] = r
                rk[s] = pos
            prev_l = cur_l
        self.max_round = mr
        self.rank = rk
        self.geom = r31.build_geometry(self.w_box)

    def build_clean_template(self, wire: str, bpc: int, after_round: int) -> bytearray:
        is_full = wire == "full"
        stride = 7 if is_full else 6
        pcodes = r31.PHASE_CODES_BY_BPC[bpc]
        buf = bytearray(self.n_sites * stride)
        mr = self.max_round
        for pos in range(self.bulk_lens[0]):
            s = self.b0[pos]
            m = mr[s]
            kk = (m if m < after_round else after_round) + 1
            off = s * stride
            buf[off] = pcodes[kk % 3]
            buf[off + 1] = kk
        return buf


def make_t05_runner(idx: T05Index, wire: str, bpc: int):
    is_full = wire == "full"
    stride = 7 if is_full else 6
    pcodes = r31.PHASE_CODES_BY_BPC[bpc]
    geom_w = idx.geom[wire]
    g0 = geom_w[0]["gamma_offs"]
    g1 = geom_w[1]["gamma_offs"]
    mr = idx.max_round
    rk = idx.rank
    n_sites = idx.n_sites

    phase = bytearray(n_sites)
    k = array.array("I", [0]) * n_sites
    curr = bytearray(n_sites)
    prev = bytearray(n_sites) if is_full else None
    in_dirty = bytearray(n_sites)
    is_active = bytearray(n_sites)  # 1 = must be evaluated next time it's in bulk_r

    templates = {r: idx.build_clean_template(wire, bpc, r) for r in (31, 127, 128)}
    tmpl0 = bytearray(n_sites * stride)

    # Cache step closures by (w, mode)
    step_cache: Dict[Tuple[int, int], callable] = {}

    def run_case(w: int, mode: int, initial: list, fbj: Dict[int, Dict[int, int]]) -> Tuple[Dict[int, str], int]:
        step = step_cache.get((w, mode))
        if step is None:
            step = r31.make_step_fn(geom_w, w, wire, mode, bpc)
            step_cache[(w, mode)] = step

        dirty_list: List[int] = []
        active_next: List[int] = []  # sites in bulk_0 that need evaluation in next round

        def ensure_dirty(s: int, cur_r: int, already_ran_in_r: bool) -> None:
            if in_dirty[s]:
                return
            in_dirty[s] = 1
            dirty_list.append(s)
            m = mr[s]
            if m == 255:
                phase[s] = 0
                k[s] = 0
                curr[s] = 0
                if is_full:
                    prev[s] = 0
                return
            if cur_r == 0 and not already_ran_in_r:
                kk = 0
            elif m < cur_r:
                kk = m + 1
            else:
                kk = cur_r + (1 if already_ran_in_r else 0)
            phase[s] = pcodes[kk % 3]
            k[s] = kk
            curr[s] = 0
            if is_full:
                prev[s] = 0

        def wake_active(s: int) -> None:
            if mr[s] != 255 and not is_active[s]:
                is_active[s] = 1
                active_next.append(s)

        def mark_nbrs_dirty_and_wake(s: int, cur_r: int, ran_flag: bool) -> None:
            goffs = g1 if (s & 1) else g0
            for o in goffs:
                ni = s + o
                if 0 <= ni < n_sites:
                    if not in_dirty[ni]:
                        ensure_dirty(ni, cur_r, ran_flag)
                    wake_active(ni)

        def patch_and_hash(tmpl: bytearray) -> str:
            saved = []
            for s in dirty_list:
                off = s * stride
                saved.append((off, bytes(tmpl[off : off + stride])))
                tmpl[off] = phase[s]
                kv = k[s]
                tmpl[off + 1] = kv & 0xFF
                tmpl[off + 2] = (kv >> 8) & 0xFF
                tmpl[off + 3] = (kv >> 16) & 0xFF
                tmpl[off + 4] = (kv >> 24) & 0xFF
                tmpl[off + 5] = curr[s]
                if is_full:
                    tmpl[off + 6] = prev[s]
            dig = hashlib.sha256(tmpl).hexdigest()
            for off, orig in saved:
                tmpl[off : off + stride] = orig
            return dig

        digests: Dict[int, str] = {}
        try:
            for s in T5_CORE:
                ensure_dirty(s, 0, False)
            for s, val in initial:
                ensure_dirty(s, 0, False)
                curr[s] = val
                if is_full:
                    prev[s] = val
                mark_nbrs_dirty_and_wake(s, 0, False)
            for s in T5_CORE:
                mark_nbrs_dirty_and_wake(s, 0, False)

            if 0 in fbj:
                for s, mask in fbj[0].items():
                    ensure_dirty(s, 0, False)
                    r31.apply_fault_mask(phase, curr, prev, s, mask, w, is_full, bpc)
                    mark_nbrs_dirty_and_wake(s, 0, False)
            digests[0] = patch_and_hash(tmpl0)

            for r in range(idx.num_rounds):
                # 1. Pre-bulk core attempts
                for s in idx.pre[r]:
                    if not in_dirty[s]:
                        ensure_dirty(s, r, False)
                    rc = step(phase, k, curr, prev, s)
                    if rc == 0:
                        # s committed -> its Gamma neighbors may become unblocked
                        mark_nbrs_dirty_and_wake(s, r, False)
                    elif curr[s] != 0 or (is_full and prev[s] != 0):
                        mark_nbrs_dirty_and_wake(s, r, False)

                # 2. Bulk_r: evaluate only active_next sites in bulk_r, ordered by rank
                cur_blen = idx.bulk_lens[r]
                clean_p_after = pcodes[(r + 1) % 3]
                prev_active = active_next
                active_next = []
                heap: List[Tuple[int, int]] = []
                in_heap: Set[int] = set()
                for s in prev_active:
                    is_active[s] = 0
                    if mr[s] >= r:
                        srk = rk[s]
                        if srk < cur_blen:
                            heap.append((srk, s))
                            in_heap.add(s)
                heapq.heapify(heap)

                while heap:
                    srk, s = heapq.heappop(heap)
                    goffs = g1 if (s & 1) else g0
                    temp_nbrs = []
                    for o in goffs:
                        ni = s + o
                        if 0 <= ni < n_sites and not in_dirty[ni]:
                            m = mr[ni]
                            if m != 255:
                                nrk = rk[ni]
                                if r == 0 and not (nrk >= 0 and nrk < srk):
                                    kk = 0
                                elif m < r:
                                    kk = m + 1
                                else:
                                    kk = r + (1 if (nrk >= 0 and nrk < srk) else 0)
                                phase[ni] = pcodes[kk % 3]
                                k[ni] = kk
                                temp_nbrs.append(ni)

                    rc = step(phase, k, curr, prev, s)

                    if rc == 0 and curr[s] == 0 and (not is_full or prev[s] == 0) and phase[s] == clean_p_after:
                        # Clean commit! Reset temp clean neighbors.
                        for ni in temp_nbrs:
                            phase[ni] = 0
                            k[ni] = 0
                        # s committed -> wake any already-dirty Gamma neighbor:
                        # if it hasn't run yet in round r (nrk > srk), push into CURRENT round's heap!
                        for o in goffs:
                            ni = s + o
                            if 0 <= ni < n_sites and in_dirty[ni] and mr[ni] >= r:
                                nrk = rk[ni]
                                if nrk > srk and ni not in in_heap:
                                    in_heap.add(ni)
                                    heapq.heappush(heap, (nrk, ni))
                                elif mr[ni] >= r + 1:
                                    wake_active(ni)
                        wake_active(s)
                    elif rc == 0:
                        # Committed with non-clean state (nonzero curr/prev or phase != clean_p_after)
                        for ni in temp_nbrs:
                            if not in_dirty[ni]:
                                in_dirty[ni] = 1
                                dirty_list.append(ni)
                            nrk = rk[ni]
                            if nrk > srk and mr[ni] >= r and ni not in in_heap:
                                in_heap.add(ni)
                                heapq.heappush(heap, (nrk, ni))
                            else:
                                wake_active(ni)
                        for o in goffs:
                            ni = s + o
                            if 0 <= ni < n_sites and in_dirty[ni] and mr[ni] >= r:
                                nrk = rk[ni]
                                if nrk > srk and ni not in in_heap:
                                    in_heap.add(ni)
                                    heapq.heappush(heap, (nrk, ni))
                                else:
                                    wake_active(ni)
                        wake_active(s)
                    else:
                        # Blocked! Promote temp neighbors that haven't run yet so they see blocked s
                        for ni in temp_nbrs:
                            if not in_dirty[ni]:
                                in_dirty[ni] = 1
                                dirty_list.append(ni)
                            nrk = rk[ni]
                            if nrk > srk and mr[ni] >= r and ni not in in_heap:
                                in_heap.add(ni)
                                heapq.heappush(heap, (nrk, ni))
                            else:
                                wake_active(ni)
                        # Note: blocked s does NOT change state, so it does NOT wake already-frozen nbrs;
                        # s itself stays asleep unless a neighbor commits or faults!
                        # However, its unmaterialized neighbors with nrk > srk ARE pushed above.

                # 3. Post-bulk core attempts
                for s in idx.pst[r]:
                    if not in_dirty[s]:
                        ensure_dirty(s, r, True)
                    rc = step(phase, k, curr, prev, s)
                    if rc == 0:
                        mark_nbrs_dirty_and_wake(s, r, True)

                # 4. Faults at end of round r
                ej = idx.round_end_j[r]
                if ej in fbj:
                    for s, mask in fbj[ej].items():
                        ensure_dirty(s, r, True)
                        r31.apply_fault_mask(phase, curr, prev, s, mask, w, is_full, bpc)
                        mark_nbrs_dirty_and_wake(s, r, True)

                if r in T5_CK_AFTER_ROUND:
                    digests[ej] = patch_and_hash(templates[r])

            return digests, len(dirty_list)
        finally:
            for s in active_next:
                is_active[s] = 0
            for s in dirty_list:
                in_dirty[s] = 0
                is_active[s] = 0
                phase[s] = 0
                k[s] = 0
                curr[s] = 0
                if is_full:
                    prev[s] = 0

    return run_case


def _worker_t05_shard(args: tuple) -> List[Tuple[str, Dict[int, str], int]]:
    wire, bpc, t5_meta, att_path, faults_path, shard_cases = args
    att_all = array.array("I")
    att_all.frombytes(Path(att_path).read_bytes())
    faults_raw = Path(faults_path).read_bytes()
    idx = T05Index(t5_meta, att_all)
    runner = make_t05_runner(idx, wire, bpc)
    out = []
    for cid, w, mode, initial, fs, fn in shard_cases:
        fbj = r31.parse_case_faults(faults_raw, fs, fn)
        digs, md = runner(w, mode, initial, fbj)
        out.append((cid, digs, md))
    return out


def main() -> None:
    root = Path(__file__).resolve().parent
    inp = root / "blind_input"
    data = json.loads((inp / "index.json").read_text(encoding="utf-8"))
    t5_meta = data["tapes"]["T05"]
    att_path = str(inp / "attempts.bin")
    faults_path = str(inp / "faults.bin")

    # Group T05 cases by (wire, bpc) and split large groups across workers
    by_wb: Dict[Tuple[str, int], list] = defaultdict(list)
    for c in data["cases"]:
        if c["tape"] == "T05":
            by_wb[(c["wire"], c["bpc"])].append((c["id"], c["w"], c["mode"], c["initial"], c["faults"][0], c["faults"][1]))

    shards = []
    chunk_size = 200
    for (wire, bpc), clist in sorted(by_wb.items()):
        for off in range(0, len(clist), chunk_size):
            shards.append((wire, bpc, t5_meta, att_path, faults_path, clist[off : off + chunk_size]))

    t0 = time.time()
    workers = min(os.cpu_count() or 4, 8, len(shards))
    out: Dict[str, Dict[int, str]] = {}
    max_dirty_seen = 0
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_worker_t05_shard, shards):
            for cid, digs, md in res:
                out[cid] = digs
                if md > max_dirty_seen:
                    max_dirty_seen = md
            done += len(res)
            print(f"T05 progress: {done}/3200 (max_dirty={max_dirty_seen}, {time.time()-t0:.1f}s)", flush=True)

    work = root / "blind_work"
    work.mkdir(parents=True, exist_ok=True)
    (work / "t05_digests.json").write_bytes((json.dumps(out) + "\n").encode("utf-8"))
    print(f"T05 ALL DONE: {len(out)} cases in {time.time()-t0:.2f}s (max_dirty={max_dirty_seen})")


if __name__ == "__main__":
    main()
