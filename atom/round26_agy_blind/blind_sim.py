#!/usr/bin/env python3
"""
Stage 5C · Round 26 Independent Blind Replay & Async Red-Team Stress Suite
Pure Python 3 standard library implementation strictly following input/DESIGN.md.

Includes:
  - Task 1: All 5 protocols (edge_flag, bare_phase, phase5_full, phase5_zero_prev, phase5_perm)
            x 2 models (v9, v9c) replaying all 46 cases in input/inputs.json.
            Outputs: blind_frames.sha256, blind_summary.json
  - Task 2: 20 independent adversarial async red-team tests (RT01-RT20, seed 20261226).
            Outputs: redteam_results.json
"""

import csv
import hashlib
import json
import os
import random
from collections import defaultdict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(BASE_DIR, "input")

# ---------------------------------------------------------------------------
# Constants & Encoding Helpers
# ---------------------------------------------------------------------------

PROTO_EDGE_FLAG = "edge_flag"
PROTO_BARE_PHASE = "bare_phase"
PROTO_PHASE5_FULL = "phase5_full"
PROTO_PHASE5_ZERO_PREV = "phase5_zero_prev"
PROTO_PHASE5_PERM = "phase5_perm"

PHASE5_CODES = (0b00000, 0b11100, 0b10011)  # E(0), E(1), E(2)
BARE_CODES = (0b00, 0b01, 0b10)            # 0, 1, 2
LAYER_BIT_POS_V9 = {"a": 0, "b": 1}
LAYER_BIT_POS_V9C = {"a": 0, "b": 1, "c": 2}


def popcount(x):
    return bin(x).count("1")


def canonical_pair(p1, p2):
    """Return (X, Y) ordered by (x, y, dir) ascending (h=0 < n=1)."""
    return (p1, p2) if p1 < p2 else (p2, p1)


def decode_bare_phase(raw):
    if raw in (0, 1, 2):
        return raw
    return None


def decode_phase5(raw):
    """Decode 5-bit codeword if Hamming distance <= 1 from E(0), E(1), E(2)."""
    for phase, cw in enumerate(PHASE5_CODES):
        if popcount(raw ^ cw) <= 1:
            return phase
    return None


# ---------------------------------------------------------------------------
# Relative Port Neighborhood Tables (strictly relative offsets, no abs coords)
# ---------------------------------------------------------------------------

def _build_relative_offsets():
    # Direct Data(i) offsets (input_start - output_start)
    # h -> h: [-2,2]x[-1,1], h -> n: [-2,3]x[-1,0]
    # n -> h: [-2,1]x[-1,2], n -> n: [-2,2]x[-1,1]
    data_h = (
        [(dx, dy, "h") for dx in range(-2, 3) for dy in range(-1, 2)]
        + [(dx, dy, "n") for dx in range(-2, 4) for dy in range(-1, 1)]
    )
    data_n = (
        [(dx, dy, "h") for dx in range(-2, 2) for dy in range(-1, 3)]
        + [(dx, dy, "n") for dx in range(-2, 3) for dy in range(-1, 2)]
    )
    # Gamma(i) = direct U reverse, excluding self (0,0,dir)
    gamma_h = set(data_h)
    for dx, dy, d in data_n:
        if d == "h":
            gamma_h.add((-dx, -dy, "n"))
    gamma_h.discard((0, 0, "h"))

    gamma_n = set(data_n)
    for dx, dy, d in data_h:
        if d == "n":
            gamma_n.add((-dx, -dy, "h"))
    gamma_n.discard((0, 0, "n"))

    # Sanity assertions matching DESIGN.md
    assert len(gamma_h) == 34, f"Expected 34 gamma_h, got {len(gamma_h)}"
    assert len(gamma_n) == 34, f"Expected 34 gamma_n, got {len(gamma_n)}"
    return {
        "h": {"data": tuple(sorted(data_h)), "gamma": tuple(sorted(gamma_h))},
        "n": {"data": tuple(sorted(data_n)), "gamma": tuple(sorted(gamma_n))},
    }


REL_PORTS = _build_relative_offsets()


def neighbor_pos(node, offset):
    return (node[0] + offset[0], node[1] + offset[1], offset[2])


def gamma_neighbors(node):
    return [neighbor_pos(node, off) for off in REL_PORTS[node[2]]["gamma"]]


def data_neighbors(node):
    return [neighbor_pos(node, off) for off in REL_PORTS[node[2]]["data"]]


# ---------------------------------------------------------------------------
# Pure Local Update Rule (reads ONLY relative ports of local sample dict)
# ---------------------------------------------------------------------------

def _review_q_local(node, local_a, local_d, model):
    """
    Evaluate reviewed q for edge f=(x,y,d) from locally gathered relative samples.
    F(w) has boundary: h(w), n(w+E), h(w+N), n(w).
    """
    x, y, d = node
    if d == "h":
        f1_others = ((x + 1, y, "n"), (x, y + 1, "h"), (x, y, "n"))
        f2_others = ((x, y - 1, "h"), (x + 1, y - 1, "n"), (x, y - 1, "n"))
    else:
        f1_others = ((x, y, "h"), (x + 1, y, "n"), (x, y + 1, "h"))
        f2_others = ((x - 1, y, "h"), (x - 1, y + 1, "h"), (x - 1, y, "n"))

    v0a = local_a.get(node, 0)
    v1a = 0
    for e in f1_others:
        v1a ^= local_a.get(e, 0)
    v2a = 0
    for e in f2_others:
        v2a ^= local_a.get(e, 0)
    votes = v0a + v1a + v2a
    if model == "v9":
        return 1 if votes >= 2 else 0

    v0d = local_d.get(node, 0)
    v1d = 0
    for e in f1_others:
        v1d ^= local_d.get(e, 0)
    v2d = 0
    for e in f2_others:
        v2d ^= local_d.get(e, 0)
    votes += v0d + v1d + v2d
    return 1 if votes >= 4 else 0


def compute_new_word(node, self_curr, local_a, local_d, model):
    """Compute new raw word for node using strictly local_a / local_d readings."""
    x, y, d = node
    v = (x, y)
    w = (x + 1, y) if d == "h" else (x, y + 1)

    q_cache = {}

    def q_h(vx, vy):
        key = (vx, vy, "h")
        val = q_cache.get(key)
        if val is None:
            val = _review_q_local(key, local_a, local_d, model)
            q_cache[key] = val
        return val

    def q_n(vx, vy):
        key = (vx, vy, "n")
        val = q_cache.get(key)
        if val is None:
            val = _review_q_local(key, local_a, local_d, model)
            q_cache[key] = val
        return val

    def psi(vx, vy):
        L2 = q_h(vx - 2, vy)
        L = q_h(vx - 1, vy)
        R = q_h(vx, vy)
        R2 = q_h(vx + 1, vy)
        D = q_n(vx, vy - 1)
        U = q_n(vx, vy)
        Dm = q_n(vx - 1, vy - 1)
        Um = q_n(vx - 1, vy)
        c0_v = D & U & (1 ^ L) & (1 ^ R)
        c0_vm = Dm & Um & (1 ^ L2) & (1 ^ L)
        return (L2 & L & (1 ^ D)) ^ (R & R2) ^ c0_v ^ c0_vm

    g = psi(v[0], v[1]) ^ psi(w[0], w[1])

    if model == "v9":
        # curr = (a << 1) | b
        a_i = (self_curr >> 1) & 1
        b_i = self_curr & 1
        new_a = g ^ b_i
        new_b = a_i
        return (new_a << 1) | new_b
    else:
        # curr = (a << 2) | (b << 1) | c
        a_i = (self_curr >> 2) & 1
        b_i = (self_curr >> 1) & 1
        c_i = self_curr & 1
        new_a = g ^ b_i
        new_b = a_i
        new_c = c_i ^ g
        return (new_a << 2) | (new_b << 1) | new_c


def extract_ad_from_word(word, model, use_prev_via_curr=False):
    """
    Extract (a, d) pair from a raw node word.
      - Standard (curr or prev): v9 -> (a, 0); v9c -> (a, b^c)
      - phase5_zero_prev leading neighbor (use_prev_via_curr=True):
          v9 -> (b, 0); v9c -> (b, a^c)
    """
    if model == "v9":
        if use_prev_via_curr:
            return (word & 1), 0
        return ((word >> 1) & 1), 0
    else:
        a = (word >> 2) & 1
        b = (word >> 1) & 1
        c = word & 1
        if use_prev_via_curr:
            return b, (a ^ c)
        return a, (b ^ c)


# ---------------------------------------------------------------------------
# Synchronous Uncorrupted Reference Oracle (Observer Only, NEVER used in commit)
# ---------------------------------------------------------------------------

def sync_step_full(state_dict, model):
    """
    Compute one exact synchronous global step on an infinite plane
    from a sparse dict node -> raw word (only nonzero words need to be stored).
    Returns new sparse dict node -> raw word.
    """
    # Collect all nodes whose output can possibly change (Data reverse = Γ U {self})
    active = set(state_dict.keys())
    cands = set(active)
    for node in active:
        for nb in gamma_neighbors(node):
            cands.add(nb)

    # Pre-extract (a, d) for active nodes
    a_map = {}
    d_map = {}
    for node, w in state_dict.items():
        if w:
            a, d = extract_ad_from_word(w, model, use_prev_via_curr=False)
            if a:
                a_map[node] = 1
            if d:
                d_map[node] = 1

    new_state = {}
    for node in cands:
        self_curr = state_dict.get(node, 0)
        nw = compute_new_word(node, self_curr, a_map, d_map, model)
        if nw:
            new_state[node] = nw
    return new_state


def build_sync_oracle(initial_words, model, max_k):
    """Return list oracle[k] = dict(node -> raw_word) for k=0..max_k."""
    cur = {n: w for n, w in initial_words.items() if w}
    hist = [cur]
    for _ in range(max_k):
        cur = sync_step_full(cur, model)
        hist.append(cur)
    return hist


# ---------------------------------------------------------------------------
# Asynchronous Local Machine (all 5 protocols)
# ---------------------------------------------------------------------------

class AsyncMachine:
    """
    Local asynchronous machine strictly obeying DESIGN.md.
    Execution methods (try_commit, flip_*) NEVER read absolute coordinates for rules,
    action indices, global clock, or observer k.
    """

    def __init__(self, model, protocol, domain, initial_dict):
        self.model = model
        self.protocol = protocol
        self.domain = sorted({(int(x), int(y), d) for x, y, d in domain})
        self.domain_set = set(self.domain)
        self.word_width = 2 if model == "v9" else 3
        self.has_prev = (protocol != PROTO_PHASE5_ZERO_PREV)
        self.has_phase = (protocol != PROTO_EDGE_FLAG)
        self.phase_width = 0 if protocol == PROTO_EDGE_FLAG else (2 if protocol == PROTO_BARE_PHASE else 5)

        # Build initial raw words
        init_words = {}
        for layer, edges in initial_dict.items():
            pos = LAYER_BIT_POS_V9[layer] if model == "v9" else LAYER_BIT_POS_V9C[layer]
            bit = 1 << (self.word_width - 1 - pos)
            for x, y, d in edges:
                n = (int(x), int(y), d)
                init_words[n] = init_words.get(n, 0) | bit

        # Physical registers (only domain nodes stored; out-of-domain is fixed read-only 0)
        self.curr = {n: init_words.get(n, 0) for n in self.domain}
        self.prev = ({n: init_words.get(n, 0) for n in self.domain} if self.has_prev else None)
        self.phase = ({n: 0 for n in self.domain} if self.has_phase else None)

        # Shared edge flags for edge_flag protocol (all unordered Γ edges touching domain)
        self.flags = None
        self.domain_gamma_edges = []
        if protocol == PROTO_EDGE_FLAG:
            self.flags = {}
            dom_edges = set()
            for n in self.domain:
                for nb in gamma_neighbors(n):
                    pair = canonical_pair(n, nb)
                    self.flags[pair] = 0
                    if nb in self.domain_set:
                        dom_edges.add(pair)
            self.domain_gamma_edges = sorted(dom_edges)

        # Observer-only counter (NEVER read by commit/flip logic)
        self.obs_k = {n: 0 for n in self.domain}
        self.init_words = dict(init_words)

    def _decode_phase(self, raw):
        if self.protocol == PROTO_BARE_PHASE:
            return decode_bare_phase(raw)
        return decode_phase5(raw)

    def _next_phase_raw(self, raw, decoded):
        new_p = (decoded + 1) % 3
        if self.protocol == PROTO_BARE_PHASE:
            return BARE_CODES[new_p]
        old_std = PHASE5_CODES[decoded]
        new_std = PHASE5_CODES[new_p]
        if self.protocol == PROTO_PHASE5_PERM:
            return new_std ^ (raw ^ old_std)
        return new_std

    def try_commit(self, node):
        """
        Single-node atomic commit attempt.
        Returns dict with:
          - status: 'ok' or 'blocked'
          - reasons: list of blocking reason dicts (empty if ok)
          - slot_reads: dict nb -> slot ('curr', 'prev', 'zero_prev_curr_b')
          - new_word / old_phase_raw / new_phase_raw (if ok)
        """
        nbs_gamma = gamma_neighbors(node)
        reasons = []
        slot_by_nb = {}

        if self.protocol == PROTO_EDGE_FLAG:
            for j in nbs_gamma:
                pair = canonical_pair(node, j)
                is_x = (node == pair[0])
                flag = self.flags.get(pair, 0)
                if flag == 0b11:
                    reasons.append({"nb": list(j), "kind": "flag_illegal_11", "flag": "11"})
                elif (is_x and flag == 0b01) or ((not is_x) and flag == 0b10):
                    reasons.append({"nb": list(j), "kind": "self_leads", "flag": f"{flag:02b}"})
                elif flag == 0b00:
                    slot_by_nb[j] = "curr"
                else:
                    slot_by_nb[j] = "prev"
            if reasons:
                return {"status": "blocked", "reasons": reasons, "slot_reads": {}}
        else:
            raw_i = self.phase.get(node, 0)
            p_i = self._decode_phase(raw_i)
            if p_i is None:
                reasons.append({
                    "nb": list(node),
                    "kind": "self_phase_illegal",
                    "raw": format(raw_i, f"0{self.phase_width}b"),
                })
            for j in nbs_gamma:
                raw_j = self.phase.get(j, 0)
                p_j = self._decode_phase(raw_j)
                if p_j is None:
                    reasons.append({
                        "nb": list(j),
                        "kind": "nb_phase_illegal",
                        "raw": format(raw_j, f"0{self.phase_width}b"),
                    })
                elif p_i is not None:
                    delta = (p_j - p_i) % 3
                    if delta == 2:
                        reasons.append({
                            "nb": list(j),
                            "kind": "delta_eq_2",
                            "p_i": p_i,
                            "p_j": p_j,
                        })
                    elif delta == 0:
                        slot_by_nb[j] = "curr"
                    else:
                        slot_by_nb[j] = (
                            "zero_prev_curr_b"
                            if self.protocol == PROTO_PHASE5_ZERO_PREV
                            else "prev"
                        )
            if reasons:
                return {"status": "blocked", "reasons": reasons, "slot_reads": {}}

        # Gather Data(i) reads from the single old snapshot
        self_curr = self.curr.get(node, 0)
        local_a = {}
        local_d = {}
        data_slots = {}
        for j in data_neighbors(node):
            if j == node:
                w = self_curr
                a, d = extract_ad_from_word(w, self.model, use_prev_via_curr=False)
                data_slots[j] = "self_curr"
            else:
                slot = slot_by_nb[j]
                data_slots[j] = slot
                if slot == "curr":
                    w = self.curr.get(j, 0)
                    a, d = extract_ad_from_word(w, self.model, use_prev_via_curr=False)
                elif slot == "prev":
                    w = self.prev.get(j, 0)
                    a, d = extract_ad_from_word(w, self.model, use_prev_via_curr=False)
                else:  # zero_prev_curr_b
                    w = self.curr.get(j, 0)
                    a, d = extract_ad_from_word(w, self.model, use_prev_via_curr=True)
            if a:
                local_a[j] = 1
            if d:
                local_d[j] = 1

        new_word = compute_new_word(node, self_curr, local_a, local_d, self.model)

        # Atomic commit to local registers
        if self.has_prev:
            self.prev[node] = self_curr
        self.curr[node] = new_word

        if self.protocol == PROTO_EDGE_FLAG:
            for j in nbs_gamma:
                pair = canonical_pair(node, j)
                is_x = (node == pair[0])
                flag = self.flags.get(pair, 0)
                if flag == 0b00:
                    self.flags[pair] = 0b01 if is_x else 0b10
                else:
                    # neighbor led -> tied (00)
                    self.flags[pair] = 0b00
            old_phase_raw = None
            new_phase_raw = None
        else:
            old_phase_raw = self.phase.get(node, 0)
            new_phase_raw = self._next_phase_raw(old_phase_raw, p_i)
            self.phase[node] = new_phase_raw

        # Observer update (never read by execution rules)
        self.obs_k[node] += 1

        return {
            "status": "ok",
            "reasons": [],
            "slot_reads": data_slots,
            "new_word": new_word,
            "old_phase_raw": old_phase_raw,
            "new_phase_raw": new_phase_raw,
        }

    def flip_flag(self, p1, p2, bit):
        pair = canonical_pair(p1, p2)
        mask = 1 << (1 - bit)
        self.flags[pair] = self.flags.get(pair, 0) ^ mask

    def flip_phase(self, node, bit):
        mask = 1 << (self.phase_width - 1 - bit)
        self.phase[node] = self.phase.get(node, 0) ^ mask

    def flip_prev(self, node, layer):
        pos = LAYER_BIT_POS_V9[layer] if self.model == "v9" else LAYER_BIT_POS_V9C[layer]
        mask = 1 << (self.word_width - 1 - pos)
        self.prev[node] = self.prev.get(node, 0) ^ mask

    def flip_curr(self, node, layer):
        pos = LAYER_BIT_POS_V9[layer] if self.model == "v9" else LAYER_BIT_POS_V9C[layer]
        mask = 1 << (self.word_width - 1 - pos)
        self.curr[node] = self.curr.get(node, 0) ^ mask

    def serialize_snapshot(self):
        """Serialize snapshot strictly following DESIGN.md."""
        lines = []
        ww = self.word_width
        pw = self.phase_width
        for n in self.domain:
            x, y, d = n
            c_str = format(self.curr[n], f"0{ww}b")
            p_str = format(self.prev[n], f"0{ww}b") if self.has_prev else "-"
            ph_str = format(self.phase[n], f"0{pw}b") if self.has_phase else "-"
            k = self.obs_k[n]
            lines.append(f"N,{x},{y},{d},{c_str},{p_str},{ph_str},{k}\n")
        if self.protocol == PROTO_EDGE_FLAG:
            for (x1, y1, d1), (x2, y2, d2) in self.domain_gamma_edges:
                fl = format(self.flags[((x1, y1, d1), (x2, y2, d2))], "02b")
                lines.append(f"F,{x1},{y1},{d1},{x2},{y2},{d2},{fl}\n")
        return "".join(lines).encode("utf-8")

    def snapshot_sha256(self):
        return hashlib.sha256(self.serialize_snapshot()).hexdigest()

    def distances_vs_oracle(self, oracle):
        """
        Compute 4 distances against uncorrupted synchronous oracle aligned by each node's true k:
          - curr_bits_diff (and curr_nodes_diff)
          - prev_bits_diff
          - phase_flag_bits_diff
          - total_phys_diff = curr_bits_diff + prev_bits_diff + phase_flag_bits_diff
        """
        curr_bits = 0
        curr_nodes = 0
        prev_bits = 0
        pf_bits = 0
        for n in self.domain:
            k = self.obs_k[n]
            ref_c = oracle[k].get(n, 0)
            dc = popcount(self.curr[n] ^ ref_c)
            if dc:
                curr_bits += dc
                curr_nodes += 1
            if self.has_prev:
                ref_p = oracle[max(k - 1, 0)].get(n, 0)
                prev_bits += popcount(self.prev[n] ^ ref_p)
            if self.has_phase:
                if self.protocol == PROTO_BARE_PHASE:
                    ref_ph = BARE_CODES[k % 3]
                else:
                    ref_ph = PHASE5_CODES[k % 3]
                pf_bits += popcount(self.phase[n] ^ ref_ph)

        if self.protocol == PROTO_EDGE_FLAG:
            for pair in self.domain_gamma_edges:
                kx = self.obs_k[pair[0]]
                ky = self.obs_k[pair[1]]
                if kx == ky:
                    ref_fl = 0b00
                elif kx > ky:
                    ref_fl = 0b01
                else:
                    ref_fl = 0b10
                pf_bits += popcount(self.flags[pair] ^ ref_fl)

        return {
            "curr_bits_diff": curr_bits,
            "curr_nodes_diff": curr_nodes,
            "prev_bits_diff": prev_bits,
            "phase_flag_bits_diff": pf_bits,
            "total_phys_diff": curr_bits + prev_bits + pf_bits,
        }


# ---------------------------------------------------------------------------
# Task 1: Replay All 46 Blind Cases
# ---------------------------------------------------------------------------

def run_task1_blind_replay():
    with open(os.path.join(INPUT_DIR, "cases.csv"), "r", encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))
    with open(os.path.join(INPUT_DIR, "inputs.json"), "r", encoding="utf-8") as f:
        inputs_list = json.load(f)
    inputs_by_id = {rec["id"]: rec for rec in inputs_list}

    frames_lines = []
    case_summaries = []
    # For paired phase5_full vs phase5_zero_prev comparison
    action_traces = {}
    paired_checks = []

    totals = {
        "cases": len(cases),
        "checkpoints": 0,
        "actions": 0,
        "commits_ok": 0,
        "commits_blocked": 0,
        "flips": 0,
        "cross_frame_misreads": 0,
        "slot_curr_reads": 0,
        "slot_prev_reads": 0,
        "slot_zero_prev_reads": 0,
        "paired_mismatches": 0,
    }

    for row in cases:
        cid = row["id"]
        model = row["model"]
        protocol = row["protocol"]
        suite = row["suite"]
        group = row["group"]
        rec = inputs_by_id[cid]
        assert rec["model"] == model and rec["protocol"] == protocol

        mach = AsyncMachine(model, protocol, rec["domain"], rec["initial"])
        actions = rec["actions"]
        cp_set = set(rec["checkpoints"])

        # Precompute safe upper bound on max_k for oracle
        max_possible_k = sum(1 for a in actions if a[0] == "commit")
        # Build oracle lazily up to needed k
        oracle = [dict({n: w for n, w in mach.init_words.items() if w})]

        def ensure_oracle(target_k):
            while len(oracle) <= target_k:
                oracle.append(sync_step_full(oracle[-1], model))

        ok_count = 0
        blocked_count = 0
        flip_count = 0
        flip_kinds = defaultdict(int)
        block_reasons_count = defaultdict(int)
        block_samples = []
        cross_frame_misreads = 0
        slot_counts = defaultdict(int)
        checkpoints_out = []
        trace = []  # per-action tuple for paired equivalence comparison

        for idx, act in enumerate(actions):
            op = act[0]
            if op == "commit":
                node = (int(act[1]), int(act[2]), act[3])
                # Pre-commit observer snapshot for version check
                k_i_before = mach.obs_k[node]
                k_nb_before = {j: mach.obs_k.get(j, 0) for j in data_neighbors(node)}

                res = mach.try_commit(node)
                if res["status"] == "ok":
                    ok_count += 1
                    for j, slot in res["slot_reads"].items():
                        slot_counts[slot] += 1
                        if j != node:
                            k_j = k_nb_before[j]
                            if slot == "curr":
                                if k_j != k_i_before:
                                    cross_frame_misreads += 1
                            elif slot in ("prev", "zero_prev_curr_b"):
                                if (k_j - 1) != k_i_before:
                                    cross_frame_misreads += 1
                    dec_p = (
                        mach._decode_phase(res["new_phase_raw"])
                        if mach.has_phase
                        else None
                    )
                    trace.append(("ok", res["new_word"], dec_p, mach.obs_k[node]))
                else:
                    blocked_count += 1
                    for r in res["reasons"]:
                        block_reasons_count[r["kind"]] += 1
                    if len(block_samples) < 5:
                        block_samples.append({"step": idx, "node": list(node), "reasons": res["reasons"]})
                    trace.append(("blocked", None, None, mach.obs_k[node]))
            elif op == "flip_flag":
                flip_count += 1
                flip_kinds[op] += 1
                mach.flip_flag((int(act[1]), int(act[2]), act[3]), (int(act[4]), int(act[5]), act[6]), int(act[7]))
                trace.append(("flip", op))
            elif op == "flip_phase":
                flip_count += 1
                flip_kinds[op] += 1
                mach.flip_phase((int(act[1]), int(act[2]), act[3]), int(act[4]))
                trace.append(("flip", op))
            elif op == "flip_prev":
                flip_count += 1
                flip_kinds[op] += 1
                mach.flip_prev((int(act[1]), int(act[2]), act[3]), act[4])
                trace.append(("flip", op))
            elif op == "flip_curr":
                flip_count += 1
                flip_kinds[op] += 1
                mach.flip_curr((int(act[1]), int(act[2]), act[3]), act[4])
                trace.append(("flip", op))
            else:
                raise ValueError(f"Unknown action: {op}")

            if idx in cp_set:
                max_k_now = max(mach.obs_k.values()) if mach.obs_k else 0
                ensure_oracle(max_k_now)
                digest = mach.snapshot_sha256()
                frames_lines.append(f"{digest}  {cid}/{idx}\n")
                dists = mach.distances_vs_oracle(oracle)
                checkpoints_out.append({
                    "step": idx,
                    "sha256": digest,
                    "max_k": max_k_now,
                    "min_k": min(mach.obs_k.values()) if mach.obs_k else 0,
                    "distances": dists,
                })

        action_traces[cid] = (
            rec["model"],
            protocol,
            json.dumps(rec["initial"], sort_keys=True),
            json.dumps(rec["actions"]),
            trace,
        )

        totals["checkpoints"] += len(checkpoints_out)
        totals["actions"] += len(actions)
        totals["commits_ok"] += ok_count
        totals["commits_blocked"] += blocked_count
        totals["flips"] += flip_count
        totals["cross_frame_misreads"] += cross_frame_misreads
        totals["slot_curr_reads"] += slot_counts["curr"]
        totals["slot_prev_reads"] += slot_counts["prev"]
        totals["slot_zero_prev_reads"] += slot_counts["zero_prev_curr_b"]

        max_curr_bits = max((c["distances"]["curr_bits_diff"] for c in checkpoints_out), default=0)
        max_prev_bits = max((c["distances"]["prev_bits_diff"] for c in checkpoints_out), default=0)
        max_pf_bits = max((c["distances"]["phase_flag_bits_diff"] for c in checkpoints_out), default=0)
        max_total_bits = max((c["distances"]["total_phys_diff"] for c in checkpoints_out), default=0)

        case_summaries.append({
            "id": cid,
            "model": model,
            "protocol": protocol,
            "suite": suite,
            "group": group,
            "domain_size": len(mach.domain),
            "actions_total": len(actions),
            "commits_ok": ok_count,
            "commits_blocked": blocked_count,
            "flips": flip_count,
            "flip_kinds": dict(flip_kinds),
            "checkpoints_count": len(checkpoints_out),
            "cross_frame_misreads": cross_frame_misreads,
            "slot_reads": dict(slot_counts),
            "block_reasons_count": dict(block_reasons_count),
            "block_samples": block_samples,
            "max_distances": {
                "curr_bits_diff": max_curr_bits,
                "prev_bits_diff": max_prev_bits,
                "phase_flag_bits_diff": max_pf_bits,
                "total_phys_diff": max_total_bits,
            },
            "checkpoints": checkpoints_out,
        })

    # Verify exact phase5_full vs phase5_zero_prev pairs
    by_sig = {}
    for cid, (model, proto, init_s, act_s, trace) in action_traces.items():
        sig = (model, init_s, act_s)
        if sig in by_sig:
            other_id, other_proto, other_trace = by_sig[sig]
            diffs = 0
            first_diff = None
            for i, (t1, t2) in enumerate(zip(other_trace, trace)):
                if t1 != t2:
                    diffs += 1
                    if first_diff is None:
                        first_diff = {"step": i, other_id: list(t1), cid: list(t2)}
            totals["paired_mismatches"] += diffs
            paired_checks.append({
                "full_or_first": other_id,
                "full_or_first_proto": other_proto,
                "zero_or_second": cid,
                "zero_or_second_proto": proto,
                "actions_compared": len(trace),
                "mismatches": diffs,
                "first_diff": first_diff,
            })
        else:
            by_sig[sig] = (cid, proto, trace)

    frames_path = os.path.join(BASE_DIR, "blind_frames.sha256")
    with open(frames_path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(frames_lines)

    summary = {
        "input_sha256": {
            "AGY-blind.zip": sha256_file(os.path.join(BASE_DIR, "AGY-blind.zip")),
            "input/DESIGN.md": sha256_file(os.path.join(INPUT_DIR, "DESIGN.md")),
            "input/cases.csv": sha256_file(os.path.join(INPUT_DIR, "cases.csv")),
            "input/inputs.json": sha256_file(os.path.join(INPUT_DIR, "inputs.json")),
        },
        "totals": totals,
        "paired_full_vs_zero_prev_checks": paired_checks,
        "cases": case_summaries,
    }
    summary_path = os.path.join(BASE_DIR, "blind_summary.json")
    with open(summary_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("Task 1 blind replay complete:")
    print(json.dumps(totals, indent=2))
    print(f"Paired checks: {len(paired_checks)} pairs, mismatches={totals['paired_mismatches']}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Task 2: Independent Async Red-Team Stress Suite (RT01-RT20, seed 20261226)
# ---------------------------------------------------------------------------

def _cross(x, y):
    return {(x - 1, y, "h"), (x, y, "h"), (x, y - 1, "n"), (x, y, "n")}


def _build_domain_box(xmin, xmax, ymin, ymax):
    return sorted(
        {(x, y, d) for x in range(xmin, xmax + 1) for y in range(ymin, ymax + 1) for d in ("h", "n")}
    )


def _core_subset(xmin, xmax, ymin, ymax):
    return sorted(
        {(x, y, d) for x in range(xmin, xmax + 1) for y in range(ymin, ymax + 1) for d in ("h", "n")}
    )


def _pattern_osc_pair(model):
    """Non-trivial dynamic pattern 1: two interacting stationary double-crosses."""
    a = _cross(-2, 0) ^ _cross(-1, 0) ^ _cross(1, 0) ^ _cross(2, 0)
    b = set()
    if model == "v9":
        return {"a": [list(e) for e in sorted(a)], "b": []}
    c = a ^ b
    return {
        "a": [list(e) for e in sorted(a)],
        "b": [list(e) for e in sorted(b)],
        "c": [list(e) for e in sorted(c)],
    }


def _pattern_headon_stars(model):
    """Non-trivial dynamic pattern 2: head-on moving single stars colliding at origin."""
    a = _cross(-3, 0) ^ _cross(3, 0)
    b = _cross(-4, 0) ^ _cross(4, 0)
    if model == "v9":
        return {"a": [list(e) for e in sorted(a)], "b": [list(e) for e in sorted(b)]}
    c = a ^ b
    return {
        "a": [list(e) for e in sorted(a)],
        "b": [list(e) for e in sorted(b)],
        "c": [list(e) for e in sorted(c)],
    }


def _pattern_random_dense(rng, model, xmin=-2, xmax=2, ymin=-2, ymax=2, density=0.42):
    """High-density random edge field producing heavy tie/interaction activity."""
    box = _build_domain_box(xmin, xmax, ymin, ymax)
    a = {e for e in box if rng.random() < density}
    b = {e for e in box if rng.random() < density}
    if model == "v9":
        return {"a": [list(e) for e in sorted(a)], "b": [list(e) for e in sorted(b)]}
    c = {e for e in box if rng.random() < density}
    return {
        "a": [list(e) for e in sorted(a)],
        "b": [list(e) for e in sorted(b)],
        "c": [list(e) for e in sorted(c)],
    }


def _safe_domain_for_core(core_nodes):
    """Expand core_nodes by Γ neighborhood so all core commits stay strictly inside domain."""
    dom = set(core_nodes)
    for n in core_nodes:
        for nb in gamma_neighbors(n):
            dom.add(nb)
    return sorted(dom)


def _build_causal_cone(core_nodes, target_depth):
    """
    Build finite causal cone (domain, target_k_map) so every node in core_nodes
    can legally advance to target_depth without hitting the fixed-0 boundary.
      - L[target_depth] = core_nodes
      - L[d-1] = L[d] U Gamma(L[d])
    Nodes in L[0] \\ L[1] stay at target_k = 0 (read-only boundary buffer).
    """
    layers = {target_depth: set(core_nodes)}
    for d in range(target_depth, 0, -1):
        nxt = set(layers[d])
        for n in layers[d]:
            nxt.update(gamma_neighbors(n))
        layers[d - 1] = nxt
    target_k = {}
    for n in layers[0]:
        target_k[n] = 0
    for d in range(1, target_depth + 1):
        for n in layers[d]:
            target_k[n] = d
    return sorted(layers[0]), target_k


def _run_wild_cone_schedule(
    rng, mach, target_k_map, core_nodes, max_attempts=60000, injection=None
):
    """
    Wild random scheduling over all unfinished nodes in target_k_map (NO pre-filtering
    for permitted commits!), allowing massive blocking & retries until every node
    reaches its target_k.
    """
    oracle = [dict({n: w for n, w in mach.init_words.items() if w})]

    def ensure_oracle(k):
        while len(oracle) <= k:
            oracle.append(sync_step_full(oracle[-1], mach.model))

    pool = [n for n, tk in target_k_map.items() if tk > 0]
    ok = 0
    blocked = 0
    misreads = 0
    injected_info = None
    phase_recovered = None
    inj_target_node = None
    inj_done = False

    for attempt in range(max_attempts):
        if not pool:
            break
        if injection is not None and (not inj_done) and attempt == injection["at_attempt"]:
            kind = injection["kind"]
            inj_target_node = injection.get("node") or rng.choice(core_nodes)
            if kind == "flip_phase":
                bit = rng.randint(0, mach.phase_width - 1)
                mach.flip_phase(inj_target_node, bit)
                injected_info = {"attempt": attempt, "kind": kind, "node": list(inj_target_node), "bit": bit}
            elif kind == "flip_prev":
                layer = rng.choice(("a", "b") if mach.model == "v9" else ("a", "b", "c"))
                mach.flip_prev(inj_target_node, layer)
                injected_info = {"attempt": attempt, "kind": kind, "node": list(inj_target_node), "layer": layer}
            elif kind == "flip_curr":
                layer = rng.choice(("a", "b") if mach.model == "v9" else ("a", "b", "c"))
                mach.flip_curr(inj_target_node, layer)
                injected_info = {"attempt": attempt, "kind": kind, "node": list(inj_target_node), "layer": layer}
            inj_done = True

        idx_p = rng.randrange(len(pool))
        node = pool[idx_p]
        k_i_before = mach.obs_k[node]
        k_nb_before = {j: mach.obs_k.get(j, 0) for j in data_neighbors(node)}
        res = mach.try_commit(node)
        if res["status"] == "ok":
            ok += 1
            for j, slot in res["slot_reads"].items():
                if j != node:
                    kj = k_nb_before[j]
                    if slot == "curr" and kj != k_i_before:
                        misreads += 1
                    elif slot in ("prev", "zero_prev_curr_b") and (kj - 1) != k_i_before:
                        misreads += 1
            if inj_done and inj_target_node == node and injection["kind"] == "flip_phase" and phase_recovered is None:
                expected_std = PHASE5_CODES[mach.obs_k[node] % 3]
                phase_recovered = (mach.phase[node] == expected_std)
            if mach.obs_k[node] >= target_k_map[node]:
                pool[idx_p] = pool[-1]
                pool.pop()
        else:
            blocked += 1

    max_k = max(mach.obs_k.values()) if mach.obs_k else 0
    ensure_oracle(max_k)
    dists = mach.distances_vs_oracle(oracle)
    reached = all(mach.obs_k[n] >= tk for n, tk in target_k_map.items())
    return {
        "attempts": ok + blocked,
        "commits_ok": ok,
        "commits_blocked": blocked,
        "reached_target_depth": reached,
        "min_k_core": min(mach.obs_k[n] for n in core_nodes),
        "max_k_core": max(mach.obs_k[n] for n in core_nodes),
        "cross_frame_misreads": misreads,
        "distances": dists,
        "injected": injected_info,
        "phase_recovered_after_next_commit": phase_recovered,
    }


def run_task2_redteam():
    rng = random.Random(20261226)
    results = []

    # ------------------------------------------------------------------
    # RT01-RT08: Wild random scheduling + heavy blocking retries
    #   v9/v9c x phase5_full/phase5_zero_prev x 2 non-trivial patterns
    # ------------------------------------------------------------------
    core = [(0, 0, "h"), (1, 0, "h"), (0, 0, "n"), (1, 0, "n")]
    target_depth = 6
    domain, target_k_map = _build_causal_cone(core, target_depth)
    idx = 1
    for model in ("v9", "v9c"):
        for proto in (PROTO_PHASE5_FULL, PROTO_PHASE5_ZERO_PREV):
            for pat_name, pat_fn in (("osc_pair", _pattern_osc_pair), ("headon_stars", _pattern_headon_stars)):
                cid = f"RT{idx:02d}"
                idx += 1
                init = pat_fn(model)
                mach = AsyncMachine(model, proto, domain, init)
                r = _run_wild_cone_schedule(rng, mach, target_k_map, core, max_attempts=60000)
                passed = (
                    r["reached_target_depth"]
                    and r["cross_frame_misreads"] == 0
                    and r["distances"]["curr_bits_diff"] == 0
                    and r["distances"]["total_phys_diff"] == 0
                    and r["commits_blocked"] > 0
                )
                results.append({
                    "id": cid,
                    "group": "wild_random_schedule",
                    "model": model,
                    "protocol": proto,
                    "pattern": pat_name,
                    "target_depth": target_depth,
                    "domain_size": len(domain),
                    "passed": passed,
                    "counterexample": None if passed else r,
                    **r,
                })

    # ------------------------------------------------------------------
    # RT09-RT14: Wild random schedule + mid-run single-bit fault injection
    # ------------------------------------------------------------------
    for cid, model, proto in (
        ("RT09", "v9", PROTO_PHASE5_FULL),
        ("RT10", "v9c", PROTO_PHASE5_ZERO_PREV),
    ):
        init = _pattern_headon_stars(model)
        mach = AsyncMachine(model, proto, domain, init)
        r = _run_wild_cone_schedule(
            rng, mach, target_k_map, core, max_attempts=60000,
            injection={"kind": "flip_phase", "at_attempt": 180},
        )
        passed = (
            r["reached_target_depth"]
            and r["cross_frame_misreads"] == 0
            and r["phase_recovered_after_next_commit"] is True
            and r["distances"]["curr_bits_diff"] == 0
            and r["distances"]["total_phys_diff"] == 0
        )
        results.append({
            "id": cid,
            "group": "wild_fault_phase_1bit",
            "model": model,
            "protocol": proto,
            "passed": passed,
            "counterexample": None if passed else r,
            **r,
        })

    # RT11-RT12: phase5_full, prev 1-bit flip (v9 and v9c)
    for cid, model in (("RT11", "v9"), ("RT12", "v9c")):
        init = _pattern_osc_pair(model)
        mach = AsyncMachine(model, PROTO_PHASE5_FULL, domain, init)
        r = _run_wild_cone_schedule(
            rng, mach, target_k_map, core, max_attempts=60000,
            injection={"kind": "flip_prev", "at_attempt": 200},
        )
        passed = (
            r["reached_target_depth"]
            and r["cross_frame_misreads"] == 0
            and r["distances"]["curr_bits_diff"] == 0
            and r["distances"]["prev_bits_diff"] == 0
            and r["distances"]["total_phys_diff"] == 0
        )
        results.append({
            "id": cid,
            "group": "wild_fault_prev_1bit",
            "model": model,
            "protocol": PROTO_PHASE5_FULL,
            "passed": passed,
            "counterexample": None if passed else r,
            **r,
        })

    # RT13-RT14: curr 1-bit flip paired comparison (phase5_full vs phase5_zero_prev)
    for cid, model in (("RT13", "v9"), ("RT14", "v9c")):
        init = _pattern_headon_stars(model)
        m_full = AsyncMachine(model, PROTO_PHASE5_FULL, domain, init)
        m_zero = AsyncMachine(model, PROTO_PHASE5_ZERO_PREV, domain, init)
        inj_node = rng.choice(core)
        inj_layer = rng.choice(("a", "b") if model == "v9" else ("a", "b", "c"))
        inj_attempt = 150

        pool = [n for n, tk in target_k_map.items() if tk > 0]
        ok = 0
        blocked = 0
        mismatches = 0
        max_curr_bits = 0
        max_curr_nodes = 0
        oracle = [dict({n: w for n, w in m_full.init_words.items() if w})]

        def ensure_o(k):
            while len(oracle) <= k:
                oracle.append(sync_step_full(oracle[-1], model))

        for attempt in range(60000):
            if not pool:
                break
            if attempt == inj_attempt:
                m_full.flip_curr(inj_node, inj_layer)
                m_zero.flip_curr(inj_node, inj_layer)
            idx_p = rng.randrange(len(pool))
            node = pool[idx_p]
            rf = m_full.try_commit(node)
            rz = m_zero.try_commit(node)
            if (
                rf["status"] != rz["status"]
                or rf.get("new_word") != rz.get("new_word")
                or rf.get("new_phase_raw") != rz.get("new_phase_raw")
                or m_full.obs_k[node] != m_zero.obs_k[node]
            ):
                mismatches += 1
            if rf["status"] == "ok":
                ok += 1
                if m_full.obs_k[node] >= target_k_map[node]:
                    pool[idx_p] = pool[-1]
                    pool.pop()
            else:
                blocked += 1
            if attempt >= inj_attempt and attempt % 100 == 0:
                ensure_o(max(m_full.obs_k.values()))
                d = m_full.distances_vs_oracle(oracle)
                if d["curr_bits_diff"] > max_curr_bits:
                    max_curr_bits = d["curr_bits_diff"]
                if d["curr_nodes_diff"] > max_curr_nodes:
                    max_curr_nodes = d["curr_nodes_diff"]

        ensure_o(max(m_full.obs_k.values()))
        df = m_full.distances_vs_oracle(oracle)
        dz = m_zero.distances_vs_oracle(oracle)
        max_curr_bits = max(max_curr_bits, df["curr_bits_diff"], dz["curr_bits_diff"])
        max_curr_nodes = max(max_curr_nodes, df["curr_nodes_diff"], dz["curr_nodes_diff"])
        reached = all(m_full.obs_k[n] >= tk for n, tk in target_k_map.items())
        passed = (
            reached
            and mismatches == 0
            and max_curr_bits <= 1
            and max_curr_nodes <= 1
        )
        results.append({
            "id": cid,
            "group": "wild_fault_curr_1bit_paired",
            "model": model,
            "protocol": "phase5_full vs phase5_zero_prev",
            "passed": passed,
            "reached_target_depth": reached,
            "attempts": ok + blocked,
            "commits_ok": ok,
            "commits_blocked": blocked,
            "paired_mismatches": mismatches,
            "injected": {"attempt": inj_attempt, "node": list(inj_node), "layer": inj_layer},
            "max_curr_bits_diff": max_curr_bits,
            "max_curr_nodes_diff": max_curr_nodes,
            "final_distances_full": df,
            "final_distances_zero_prev": dz,
            "counterexample": None if passed else {"reached": reached, "mismatches": mismatches, "max_curr_bits": max_curr_bits},
        })

    # ------------------------------------------------------------------
    # RT15-RT18: Minimal boundary / mechanism probes
    # ------------------------------------------------------------------
    # RT15: edge_flag illegal 11 -> both endpoints permanently blocked
    n1 = (0, 0, "h")
    n2 = (1, 0, "h")
    dom15 = _safe_domain_for_core([n1, n2])
    m15 = AsyncMachine("v9", PROTO_EDGE_FLAG, dom15, {"a": [], "b": []})
    m15.flip_flag(n1, n2, 0)
    m15.flip_flag(n1, n2, 1)  # 00 -> 11
    b15 = 0
    for _ in range(10):
        if m15.try_commit(n1)["status"] == "blocked":
            b15 += 1
        if m15.try_commit(n2)["status"] == "blocked":
            b15 += 1
    p15 = (b15 == 20 and m15.obs_k[n1] == 0 and m15.obs_k[n2] == 0)
    results.append({
        "id": "RT15",
        "group": "boundary_mechanism",
        "protocol": PROTO_EDGE_FLAG,
        "description": "shared flag flipped to 11 permanently blocks both endpoints",
        "passed": p15,
        "attempts": 20,
        "commits_ok": 0,
        "commits_blocked": b15,
        "flag_after": format(m15.flags[canonical_pair(n1, n2)], "02b"),
        "counterexample": None if p15 else {"blocked": b15},
    })

    # RT16: bare_phase 1-bit flip -> 3-node cyclic wait deadlock while outside cone progresses
    a16, b16, c16 = (0, 0, "h"), (1, 0, "h"), (2, 0, "h")
    out16 = (20, 20, "h")
    out_dom16, out_tk16 = _build_causal_cone([out16], 3)
    dom16 = sorted(set(_safe_domain_for_core([a16, b16, c16])) | set(out_dom16))
    m16 = AsyncMachine("v9", PROTO_BARE_PHASE, dom16, {"a": [], "b": []})
    m16.flip_phase(b16, 1)  # 00 -> 01 (phase 1)
    m16.flip_phase(c16, 0)  # 00 -> 10 (phase 2)
    ring_ok = 0
    ring_blocked = 0
    for _ in range(10):
        for rn in (a16, b16, c16):
            if m16.try_commit(rn)["status"] == "ok":
                ring_ok += 1
            else:
                ring_blocked += 1
    out_res = _run_wild_cone_schedule(rng, m16, out_tk16, [out16], max_attempts=10000)
    p16 = (ring_ok == 0 and ring_blocked == 30 and m16.obs_k[out16] == 3)
    results.append({
        "id": "RT16",
        "group": "boundary_mechanism",
        "protocol": PROTO_BARE_PHASE,
        "description": "3-node cyclic wait (0,1,2) deadlocks ring while far-away outside node advances to k=3",
        "passed": p16,
        "attempts": 30 + out_res["attempts"],
        "commits_ok": out_res["commits_ok"],
        "commits_blocked": ring_blocked + out_res["commits_blocked"],
        "ring_ok": ring_ok,
        "ring_blocked": ring_blocked,
        "outside_k": m16.obs_k[out16],
        "counterexample": None if p16 else {"ring_ok": ring_ok, "outside_k": m16.obs_k[out16]},
    })

    # RT17: phase5_full 2-bit flip to codeword at Hamming distance 1 from another valid codeword
    a17, b17, c17 = (0, 0, "h"), (1, 0, "h"), (2, 0, "h")
    dom17 = _safe_domain_for_core([a17, b17, c17])
    m17 = AsyncMachine("v9", PROTO_PHASE5_FULL, dom17, {"a": [], "b": []})
    m17.flip_phase(b17, 0)
    m17.flip_phase(b17, 1)  # 00000 -> 11000 (decodes as 1)
    m17.flip_phase(c17, 0)
    m17.flip_phase(c17, 3)  # 00000 -> 10010 (decodes as 2)
    r17_ok = 0
    r17_blocked = 0
    for _ in range(10):
        for rn in (a17, b17, c17):
            if m17.try_commit(rn)["status"] == "ok":
                r17_ok += 1
            else:
                r17_blocked += 1
    p17 = (r17_ok == 0 and r17_blocked == 30)
    results.append({
        "id": "RT17",
        "group": "boundary_mechanism",
        "protocol": PROTO_PHASE5_FULL,
        "description": "2-bit phase flips mapping 0->1 (11000) and 0->2 (10010) create 3-node cyclic deadlock",
        "passed": p17,
        "attempts": 30,
        "commits_ok": r17_ok,
        "commits_blocked": r17_blocked,
        "counterexample": None if p17 else {"ok": r17_ok, "blocked": r17_blocked},
    })

    # RT18: phase5_perm single-bit phase error persists across multiple commits with 0 logic diff & 0 misreads
    t18 = (0, 0, "h")
    dom18, tk18 = _build_causal_cone([t18], 6)
    init18 = _pattern_osc_pair("v9c")
    m18 = AsyncMachine("v9c", PROTO_PHASE5_PERM, dom18, init18)
    oracle18 = build_sync_oracle(m18.init_words, "v9c", 6)
    flip_bit = 2
    expected_mask = 1 << (4 - flip_bit)
    m18.flip_phase(t18, flip_bit)
    pool18 = [n for n, tk in tk18.items() if tk > 0]
    ok18 = 0
    blk18 = 0
    t18_commits = 0
    mask_preserved = True
    curr_zero = True
    misreads18 = 0
    for _ in range(60000):
        if not pool18:
            break
        idx_p = rng.randrange(len(pool18))
        node = pool18[idx_p]
        k_i_b = m18.obs_k[node]
        k_nb_b = {j: m18.obs_k.get(j, 0) for j in data_neighbors(node)}
        res = m18.try_commit(node)
        if res["status"] == "ok":
            ok18 += 1
            for j, slot in res["slot_reads"].items():
                if j != node:
                    kj = k_nb_b[j]
                    if slot == "curr" and kj != k_i_b:
                        misreads18 += 1
                    elif slot in ("prev", "zero_prev_curr_b") and (kj - 1) != k_i_b:
                        misreads18 += 1
            if node == t18:
                t18_commits += 1
                raw_now = m18.phase[t18]
                std_now = PHASE5_CODES[m18.obs_k[t18] % 3]
                if (raw_now ^ std_now) != expected_mask:
                    mask_preserved = False
                if m18.curr[t18] != oracle18[m18.obs_k[t18]].get(t18, 0):
                    curr_zero = False
            if m18.obs_k[node] >= tk18[node]:
                pool18[idx_p] = pool18[-1]
                pool18.pop()
        else:
            blk18 += 1
    p18 = (t18_commits == 6 and misreads18 == 0 and mask_preserved and curr_zero)
    results.append({
        "id": "RT18",
        "group": "boundary_mechanism",
        "protocol": PROTO_PHASE5_PERM,
        "description": "single-bit phase error mask persists across 6 commits of target node under wild async cone",
        "passed": p18,
        "attempts": ok18 + blk18,
        "commits_ok": ok18,
        "commits_blocked": blk18,
        "target_commits": t18_commits,
        "cross_frame_misreads": misreads18,
        "expected_xor_mask": format(expected_mask, "05b"),
        "final_xor_mask": format(m18.phase[t18] ^ PHASE5_CODES[m18.obs_k[t18] % 3], "05b"),
        "mask_preserved": mask_preserved,
        "curr_zero_diff": curr_zero,
        "counterexample": None if p18 else {"t18_commits": t18_commits, "mask_preserved": mask_preserved, "curr_zero": curr_zero},
    })

    # ------------------------------------------------------------------
    # RT19-RT20: High-density random initial state + wild async equivalence
    #   phase5_full vs phase5_zero_prev (v9 and v9c)
    # ------------------------------------------------------------------
    core_d = [(0, 0, "h"), (1, 0, "h"), (0, 0, "n"), (1, 0, "n")]
    dom_d, tk_d = _build_causal_cone(core_d, 5)
    for cid, model in (("RT19", "v9"), ("RT20", "v9c")):
        init = _pattern_random_dense(rng, model, xmin=-3, xmax=3, ymin=-2, ymax=2, density=0.45)
        m_full = AsyncMachine(model, PROTO_PHASE5_FULL, dom_d, init)
        m_zero = AsyncMachine(model, PROTO_PHASE5_ZERO_PREV, dom_d, init)
        pool = [n for n, tk in tk_d.items() if tk > 0]
        ok = 0
        blocked = 0
        mismatches = 0
        for _ in range(60000):
            if not pool:
                break
            idx_p = rng.randrange(len(pool))
            node = pool[idx_p]
            rf = m_full.try_commit(node)
            rz = m_zero.try_commit(node)
            if (
                rf["status"] != rz["status"]
                or rf.get("new_word") != rz.get("new_word")
                or rf.get("new_phase_raw") != rz.get("new_phase_raw")
                or m_full.obs_k[node] != m_zero.obs_k[node]
            ):
                mismatches += 1
            if rf["status"] == "ok":
                ok += 1
                if m_full.obs_k[node] >= tk_d[node]:
                    pool[idx_p] = pool[-1]
                    pool.pop()
            else:
                blocked += 1
        reached = all(m_full.obs_k[n] >= tk for n, tk in tk_d.items())
        max_k = max(m_full.obs_k.values())
        oracle_d = build_sync_oracle(m_full.init_words, model, max_k)
        df = m_full.distances_vs_oracle(oracle_d)
        dz = m_zero.distances_vs_oracle(oracle_d)
        passed = (
            reached
            and mismatches == 0
            and df["curr_bits_diff"] == 0
            and dz["curr_bits_diff"] == 0
            and df["total_phys_diff"] == 0
            and dz["total_phys_diff"] == 0
            and blocked > 0
        )
        results.append({
            "id": cid,
            "group": "high_density_equivalence",
            "model": model,
            "protocol": "phase5_full vs phase5_zero_prev",
            "passed": passed,
            "reached_target_depth": reached,
            "attempts": ok + blocked,
            "commits_ok": ok,
            "commits_blocked": blocked,
            "paired_mismatches": mismatches,
            "final_distances_full": df,
            "final_distances_zero_prev": dz,
            "counterexample": None if passed else {"reached": reached, "mismatches": mismatches, "df": df, "dz": dz},
        })

    passed_n = sum(1 for r in results if r["passed"])
    failed_n = len(results) - passed_n
    out = {
        "seed": 20261226,
        "total": len(results),
        "passed": passed_n,
        "failed": failed_n,
        "results": results,
    }
    out_path = os.path.join(BASE_DIR, "redteam_results.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(f"Task 2 red-team suite complete: {passed_n}/{len(results)} passed, {failed_n} failed.")
    for r in results:
        print(f"  {r['id']} [{r['group']}] passed={r['passed']} ok={r.get('commits_ok')} blk={r.get('commits_blocked')}")


if __name__ == "__main__":
    run_task1_blind_replay()
    run_task2_redteam()
