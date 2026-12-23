#!/usr/bin/env python3
"""Independent blind-room implementation for Round 16 (Stage 4 D + E Scout).

Strictly derived from blind_input/{DESIGN.md, REVIEW.md, cases.csv, inputs.json}
using only Python 3 standard library.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "blind_input"
MELTDOWN_LEN = 128

# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def levenshtein_seq(a: List, b: List) -> int:
    m, n = len(a), len(b)
    if m == 0:
        return n
    if n == 0:
        return m
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        ai = a[i - 1]
        cur = [i] + [0] * n
        for j in range(1, n + 1):
            cost = 0 if ai == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[n]


def hamming(a: Optional[str], b: Optional[str]) -> Optional[int]:
    if a is None or b is None:
        return None
    assert len(a) == len(b)
    return sum(1 for x, y in zip(a, b) if x != y)


def xor_bits(*strs: Optional[str]) -> Optional[str]:
    if any(s is None for s in strs):
        return None
    n = len(strs[0])  # type: ignore[arg-type]
    return "".join(
        "1" if (sum(1 for s in strs if s[i] == "1") & 1) else "0"  # type: ignore[index]
        for i in range(n)
    )


def first_repeat(keys: List[str]) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    seen: Dict[str, int] = {}
    for t, k in enumerate(keys):
        if k in seen:
            s = seen[k]
            return s, t, t - s
        seen[k] = t
    return None, None, None


def frames_sha256(keys: List[str]) -> str:
    h = hashlib.sha256()
    for k in keys:
        h.update((k + "\n").encode("ascii"))
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Line D: Two-carrier triangle split/contract on 3-regular port-paired graph
# ---------------------------------------------------------------------------

class DState:
    __slots__ = ("bits", "adj", "P", "Q", "node_ids", "next_uid")

    def __init__(
        self,
        bits: List[int],
        adj: List[List[Tuple[int, int]]],
        P: Tuple[int, int],
        Q: Tuple[int, int],
        node_ids: Optional[List[int]] = None,
        next_uid: Optional[int] = None,
    ) -> None:
        self.bits = bits
        self.adj = adj
        self.P = P
        self.Q = Q
        if node_ids is None:
            self.node_ids = list(range(len(bits)))
            self.next_uid = len(bits)
        else:
            self.node_ids = node_ids
            self.next_uid = next_uid if next_uid is not None else (max(node_ids, default=-1) + 1)

    @classmethod
    def from_spec(cls, spec: Dict) -> "DState":
        bits = [int(ch) for ch in spec["bits"]]
        n = len(bits)
        adj: List[List[Optional[Tuple[int, int]]]] = [[None, None, None] for _ in range(n)]
        for u, p, v, q in spec["edges"]:
            assert adj[u][p] is None and adj[v][q] is None
            adj[u][p] = (v, q)
            adj[v][q] = (u, p)
        adj_f: List[List[Tuple[int, int]]] = []
        for u in range(n):
            row = adj[u]
            assert all(x is not None for x in row)
            adj_f.append(row)  # type: ignore[arg-type]
        st = cls(bits, adj_f, (spec["P"][0], spec["P"][1]), (spec["Q"][0], spec["Q"][1]))
        st.validate()
        return st

    def clone(self) -> "DState":
        return DState(
            self.bits.copy(),
            [row.copy() for row in self.adj],
            self.P,
            self.Q,
            self.node_ids.copy(),
            self.next_uid,
        )

    @property
    def n(self) -> int:
        return len(self.bits)

    def validate(self) -> None:
        n = len(self.bits)
        assert n > 0
        assert len(self.adj) == n
        assert self.P != self.Q
        assert 0 <= self.P[0] < n and 0 <= self.P[1] < 3
        assert 0 <= self.Q[0] < n and 0 <= self.Q[1] < 3
        edges_doubled = 0
        for u in range(n):
            assert self.bits[u] in (0, 1)
            for p in range(3):
                v, q = self.adj[u][p]
                assert 0 <= v < n and 0 <= q < 3
                assert (v, q) != (u, p)
                assert self.adj[v][q] == (u, p)
                edges_doubled += 1
        assert edges_doubled == 3 * n
        assert edges_doubled % 2 == 0
        # Connectivity from P
        seen = {self.P[0]}
        dq = deque([self.P[0]])
        while dq:
            u = dq.popleft()
            for v, _ in self.adj[u]:
                if v not in seen:
                    seen.add(v)
                    dq.append(v)
        assert len(seen) == n, f"D graph disconnected: {len(seen)}/{n}"

    def is_sticky(self) -> bool:
        return (
            self.P[0] == self.Q[0]
            and self.bits[self.P[0]] == 1
            and self.P[1] == 2
            and self.Q[1] == 1
        )

    def bfs_records(self) -> List[List[int]]:
        p_node, p_port = self.P
        q_node, q_port = self.Q
        order: List[int] = [p_node]
        id_map: Dict[int, int] = {p_node: 0}
        dq = deque([p_node])
        while dq:
            u = dq.popleft()
            for p in range(3):
                v, _ = self.adj[u][p]
                if v not in id_map:
                    id_map[v] = len(order)
                    order.append(v)
                    dq.append(v)
        recs: List[List[int]] = []
        for u in order:
            rec = [
                self.bits[u],
                p_port if u == p_node else -1,
                q_port if u == q_node else -1,
            ]
            for p in range(3):
                v, q = self.adj[u][p]
                rec.append(id_map[v])
                rec.append(q)
            recs.append(rec)
        return recs

    def key(self) -> str:
        return json.dumps(self.bfs_records(), separators=(",", ":"))

    def read_frame(self) -> str:
        pn, pp = self.P
        opp, _ = self.adj[pn][pp]
        return f"{self.bits[pn]}{self.bits[opp]}"

    def shortest_dist(self, src: int, dst: int) -> int:
        if src == dst:
            return 0
        seen = {src}
        dq = deque([(src, 0)])
        while dq:
            u, d = dq.popleft()
            for v, _ in self.adj[u]:
                if v == dst:
                    return d + 1
                if v not in seen:
                    seen.add(v)
                    dq.append((v, d + 1))
        raise RuntimeError("Disconnected graph")

    def legal_triangle_from_x0(self, x0: int) -> Optional[Tuple[int, int, int]]:
        x1, q1 = self.adj[x0][1]
        if q1 != 2 or x1 == x0:
            return None
        x2, q2 = self.adj[x1][1]
        if q2 != 2 or x2 == x0 or x2 == x1:
            return None
        x0_back, q0_back = self.adj[x2][1]
        if x0_back != x0 or q0_back != 2:
            return None
        return (x0, x1, x2)

    def step(self) -> Tuple["DState", int, int, Set[int]]:
        """Return (next_state, G_splits, H_contracts, visited_uids_on_next)."""
        n = self.n
        pn, pp = self.P
        qn, qp = self.Q

        # Occupancy per node
        occ: Dict[int, List[Tuple[str, int]]] = {}
        occ.setdefault(pn, []).append(("P", pp))
        occ.setdefault(qn, []).append(("Q", qp))

        splits: List[int] = []
        contracts: List[Tuple[int, int, int]] = []
        in_block: Set[int] = set()

        # Rule 1: Split
        if pn == qn:
            splits.append(pn)
            in_block.add(pn)
        else:
            # Rule 2: Contract (only single-occupied nodes at port 0)
            for cname, u, p in (("P", pn, pp), ("Q", qn, qp)):
                if u in in_block:
                    continue
                if p == 0:
                    tri = self.legal_triangle_from_x0(u)
                    if tri is not None:
                        other = qn if cname == "P" else pn
                        if other not in tri:
                            contracts.append(tri)
                            in_block.update(tri)

        # Build new nodes and old-port -> new-port mapping
        new_bits: List[int] = []
        new_uids: List[int] = []
        next_uid = self.next_uid
        port_map: Dict[Tuple[int, int], Tuple[int, int]] = {}
        new_adj: List[List[Optional[Tuple[int, int]]]] = []
        internal_edges: Set[Tuple[Tuple[int, int], Tuple[int, int]]] = set()

        def alloc(bit: int, uid: int) -> int:
            idx = len(new_bits)
            new_bits.append(bit)
            new_uids.append(uid)
            new_adj.append([None, None, None])
            return idx

        def connect_internal(u: int, p: int, v: int, q: int) -> None:
            new_adj[u][p] = (v, q)
            new_adj[v][q] = (u, p)

        # Split blocks
        new_P: Optional[Tuple[int, int]] = None
        new_Q: Optional[Tuple[int, int]] = None

        for u in splits:
            b = self.bits[u]
            i, j = pp, qp
            xs = [alloc(1 if k == j else b, next_uid + k) for k in range(3)]
            next_uid += 3
            connect_internal(xs[0], 1, xs[1], 2)
            connect_internal(xs[1], 1, xs[2], 2)
            connect_internal(xs[2], 1, xs[0], 2)
            for k in range(3):
                port_map[(u, k)] = (xs[k], 0)
            new_P = (xs[i], 0)
            new_Q = (xs[j], 0)

        # Contract blocks
        contract_x0s: Dict[int, int] = {}
        for x0, x1, x2 in contracts:
            b = self.bits[x0] ^ self.bits[x1] ^ self.bits[x2]
            z = alloc(b, next_uid)
            next_uid += 1
            for k, xk in enumerate((x0, x1, x2)):
                port_map[(xk, 0)] = (z, k)
            # Mark 3 internal edges
            internal_edges.add(((x0, 1), (x1, 2)))
            internal_edges.add(((x1, 2), (x0, 1)))
            internal_edges.add(((x1, 1), (x2, 2)))
            internal_edges.add(((x2, 2), (x1, 1)))
            internal_edges.add(((x2, 1), (x0, 2)))
            internal_edges.add(((x0, 2), (x2, 1)))
            contract_x0s[x0] = z

        # Ordinary single-occupied and empty nodes
        kept_nodes: Dict[int, int] = {}
        for u in range(n):
            if u in in_block:
                continue
            b = self.bits[u]
            if u in occ:
                # Single-occupied ordinary walk flips bit
                nu = alloc(1 - b, self.node_ids[u])
            else:
                nu = alloc(b, self.node_ids[u])
            kept_nodes[u] = nu
            for k in range(3):
                port_map[(u, k)] = (nu, k)

        # Transfer all surviving old edges
        for u in range(n):
            for p in range(3):
                v, q = self.adj[u][p]
                if ((u, p), (v, q)) in internal_edges:
                    continue
                nu, np_ = port_map[(u, p)]
                nv, nq = port_map[(v, q)]
                new_adj[nu][np_] = (nv, nq)

        adj_f: List[List[Tuple[int, int]]] = []
        for row in new_adj:
            assert all(x is not None for x in row)
            adj_f.append(row)  # type: ignore[arg-type]

        # Move carriers (if not split)
        if not splits:
            def move_carrier(cname: str, u: int, port: int) -> Tuple[int, int]:
                if u in contract_x0s:
                    z = contract_x0s[u]
                    return adj_f[z][0]
                old_b = self.bits[u]
                sigma = 1 if old_b == 1 else -1
                exit_p = (port + (sigma if cname == "P" else -sigma)) % 3
                nu = kept_nodes[u]
                return adj_f[nu][exit_p]

            new_P = move_carrier("P", pn, pp)
            new_Q = move_carrier("Q", qn, qp)

        assert new_P is not None and new_Q is not None
        nxt = DState(new_bits, adj_f, new_P, new_Q, new_uids, next_uid)
        g_cnt = len(splits)
        h_cnt = len(contracts)
        assert nxt.n - self.n == 2 * (g_cnt - h_cnt), "D size ledger mismatch"
        nxt.validate()
        visited_now = {new_uids[new_P[0]], new_uids[new_Q[0]]}
        return nxt, g_cnt, h_cnt, visited_now


def d_evolve(init: DState, steps: int) -> Dict[str, object]:
    cur = init.clone()
    keys = [cur.key()]
    lengths = [cur.n]
    states = [cur]
    first_sticky: Optional[int] = 0 if cur.is_sticky() else None
    first_md: Optional[int] = 0 if cur.n >= MELTDOWN_LEN else None
    meetings = 1 if cur.P[0] == cur.Q[0] else 0
    total_g = 0
    total_h = 0
    ever_uids: Set[int] = set(cur.node_ids)
    visited_uids: Set[int] = {cur.node_ids[cur.P[0]], cur.node_ids[cur.Q[0]]}
    init_uids = set(cur.node_ids)

    if first_md is None:
        for t in range(1, steps + 1):
            nxt, g, h, vis = cur.step()
            total_g += g
            total_h += h
            states.append(nxt)
            keys.append(nxt.key())
            lengths.append(nxt.n)
            ever_uids.update(nxt.node_ids)
            visited_uids.update(vis)
            if nxt.P[0] == nxt.Q[0]:
                meetings += 1
            if first_sticky is None and nxt.is_sticky():
                first_sticky = t
            if nxt.n >= MELTDOWN_LEN:
                first_md = t
                break
            cur = nxt

    surviving_unvisited = len(set(states[-1].node_ids) - visited_uids)
    return {
        "states": states,
        "keys": keys,
        "lengths": lengths,
        "steps_run": len(states) - 1,
        "completed": (first_md is None) and (len(states) == steps + 1),
        "first_sticky": first_sticky,
        "first_meltdown": first_md,
        "meltdown_len": states[first_md].n if first_md is not None else None,
        "peak": max(lengths),
        "meetings": meetings,
        "splits": total_g,
        "contracts": total_h,
        "ever_nodes": len(ever_uids),
        "never_visited": len(ever_uids - visited_uids),
        "surviving_unvisited": surviving_unvisited,
        "init_unvisited": len(init_uids - visited_uids),
        "sha256": frames_sha256(keys),
    }


def d_probe(st: DState, which: str) -> DState:
    c = st.clone()
    pn, pp = c.P
    exit_p = (pp - 1) % 3 if which == "P0" else (pp + 1) % 3
    tgt, _ = c.adj[pn][exit_p]
    c.bits[tgt] ^= 1
    return c


def d_read_bundle(st: Optional[DState]) -> Dict[str, object]:
    if st is None or st.n >= MELTDOWN_LEN:
        return {
            "N": None, "P0": None, "P1": None, "J": None,
            "sticky_hits": [], "md_hits": [],
        }
    sticky_hits = []
    md_hits = []

    n_ev = d_evolve(st, 31)
    if n_ev["first_sticky"] is not None:
        sticky_hits.append(("N", n_ev["first_sticky"]))
    if n_ev["first_meltdown"] is not None:
        md_hits.append(("N", n_ev["first_meltdown"]))
    n_str = None if (n_ev["first_meltdown"] is not None or n_ev["steps_run"] < 31) else "".join(s.read_frame() for s in n_ev["states"])  # type: ignore[union-attr]

    p0_ev = d_evolve(d_probe(st, "P0"), 15)
    if p0_ev["first_sticky"] is not None:
        sticky_hits.append(("P0", p0_ev["first_sticky"]))
    if p0_ev["first_meltdown"] is not None:
        md_hits.append(("P0", p0_ev["first_meltdown"]))
    p0_str = None if (p0_ev["first_meltdown"] is not None or p0_ev["steps_run"] < 15) else "".join(s.read_frame() for s in p0_ev["states"])  # type: ignore[union-attr]

    p1_ev = d_evolve(d_probe(st, "P1"), 15)
    if p1_ev["first_sticky"] is not None:
        sticky_hits.append(("P1", p1_ev["first_sticky"]))
    if p1_ev["first_meltdown"] is not None:
        md_hits.append(("P1", p1_ev["first_meltdown"]))
    p1_str = None if (p1_ev["first_meltdown"] is not None or p1_ev["steps_run"] < 15) else "".join(s.read_frame() for s in p1_ev["states"])  # type: ignore[union-attr]

    j_str = None if (p0_str is None or p1_str is None) else (p0_str + p1_str)
    return {
        "N": n_str, "P0": p0_str, "P1": p1_str, "J": j_str,
        "sticky_hits": sticky_hits, "md_hits": md_hits,
    }


# ---------------------------------------------------------------------------
# Line E: Two coupled rings with unconditional starvation brake
# ---------------------------------------------------------------------------

def e_parse_ring(s: str) -> List[str]:
    return [tok for tok in s.split(",") if tok]


def e_key(a: List[str], b: List[str]) -> str:
    return ",".join(a) + "/" + ",".join(b)


def e_is_ant(tok: str) -> bool:
    return len(tok) == 3 and tok[0] in ("R", "F")


def e_cell_bit(tok: str) -> str:
    return tok[2] if e_is_ant(tok) else tok


def e_flip_cell(tok: str) -> str:
    if e_is_ant(tok):
        return tok[0] + tok[1] + ("1" if tok[2] == "0" else "0")
    return "1" if tok == "0" else "0"


def e_motion_proj(ring: List[str]) -> Tuple[str, ...]:
    return tuple((tok[0] + tok[1]) if e_is_ant(tok) else "_" for tok in ring)


def e_validate_ring(ring: List[str]) -> Tuple[int, int]:
    r_idxs = [i for i, t in enumerate(ring) if t.startswith("R")]
    f_idxs = [i for i, t in enumerate(ring) if t.startswith("F")]
    assert len(r_idxs) == 1 and len(f_idxs) == 1, f"E ant conservation violated: {ring}"
    for tok in ring:
        if e_is_ant(tok):
            assert tok[1] in "0123" and tok[2] in "01"
        else:
            assert tok in ("0", "1")
    return r_idxs[0], f_idxs[0]


def e_step_ring(ring: List[str], r_idx: int, f_idx: int) -> Tuple[List[str], int, int]:
    """Advance single ring using post-swap ant data bits.

    Returns (new_ring, born_indicator, dels).
    """
    L = len(ring)
    d = (f_idx - r_idx - 1) % L
    if d >= 2:
        r_tok = ring[r_idx]
        f_tok = ring[f_idx]
        r_c, r_b = int(r_tok[1]), int(r_tok[2])
        f_c, f_b = int(f_tok[1]), int(f_tok[2])
        r_tgt = (r_idx + 1) % L
        f_tgt = (f_idx - 1) % L
        assert len({r_idx, f_idx, r_tgt, f_tgt}) == 4
        x = int(ring[r_tgt])
        y = int(ring[f_tgt])
        surv: List[Optional[str]] = list(ring)
        dels = 0
        if r_c < 3:
            surv[r_tgt] = f"R{r_c + 1}{r_b}"
            surv[r_idx] = str(1 - x)
        else:
            surv[r_tgt] = f"R0{r_b ^ x}"
            surv[r_idx] = None
            dels += 1
        if f_c < 3:
            surv[f_tgt] = f"F{f_c + 1}{f_b}"
            surv[f_idx] = str(1 - y)
        else:
            surv[f_tgt] = f"F0{f_b ^ y}"
            surv[f_idx] = None
            dels += 1
        nxt = [tok for tok in surv if tok is not None]
        assert len(nxt) - L == -dels
        e_validate_ring(nxt)
        return nxt, 0, dels
    else:
        r_tok = ring[r_idx]
        f_tok = ring[f_idx]
        r_c, r_b = int(r_tok[1]), int(r_tok[2])
        f_c, f_b = int(f_tok[1]), int(f_tok[2])
        m = r_b & f_b
        s_r = (str(r_b), str(m))
        s_f_rev = (str(m), str(f_b))
        surv2 = list(ring)
        surv2[r_idx] = f"F{f_c}{f_b}"
        surv2[f_idx] = f"R{r_c}{r_b}"
        if d == 1:
            c_idx = (r_idx + 1) % L
            surv2[c_idx] = str(1 - int(ring[c_idx]))
        nxt2: List[str] = []
        for i in range(L):
            if i > 0 and i == r_idx:
                nxt2.extend(s_f_rev)
            nxt2.append(surv2[i])
            if i == f_idx:
                nxt2.extend(s_r)
        if r_idx == 0:
            nxt2.extend(s_f_rev)
        assert len(nxt2) - L == 4
        e_validate_ring(nxt2)
        return nxt2, 1, 0


def e_step(a: List[str], b: List[str]) -> Tuple[List[str], List[str], str, int, int, int, int]:
    """Advance coupled E rings one step.

    Returns (a_next, b_next, swap_kind, born_a, del_a, born_b, del_b).
    swap_kind in ('none', 'same', 'diff').
    """
    ra, fa = e_validate_ring(a)
    rb, fb = e_validate_ring(b)
    a_work = list(a)
    b_work = list(b)
    swap_kind = "none"
    if e_is_ant(a[0]) and e_is_ant(b[0]):
        ba = a[0][2]
        bb = b[0][2]
        swap_kind = "same" if ba == bb else "diff"
        a_work[0] = a[0][:2] + bb
        b_work[0] = b[0][:2] + ba
    na, borna, dela = e_step_ring(a_work, ra, fa)
    nb, bornb, delb = e_step_ring(b_work, rb, fb)
    return na, nb, swap_kind, borna, dela, bornb, delb


def e_evolve(a0: List[str], b0: List[str], steps: int) -> Dict[str, object]:
    e_validate_ring(a0)
    e_validate_ring(b0)
    a_states = [list(a0)]
    b_states = [list(b0)]
    keys = [e_key(a0, b0)]
    swaps: List[str] = []
    borns_a: List[int] = []
    dels_a: List[int] = []
    borns_b: List[int] = []
    dels_b: List[int] = []
    first_md: Optional[int] = 0 if (len(a0) + len(b0) >= MELTDOWN_LEN) else None
    ca, cb = list(a0), list(b0)
    if first_md is None:
        for t in range(1, steps + 1):
            na, nb, sk, ba, da, bb, db = e_step(ca, cb)
            a_states.append(na)
            b_states.append(nb)
            keys.append(e_key(na, nb))
            swaps.append(sk)
            borns_a.append(ba)
            dels_a.append(da)
            borns_b.append(bb)
            dels_b.append(db)
            if len(na) + len(nb) >= MELTDOWN_LEN:
                first_md = t
                break
            ca, cb = na, nb
    return {
        "a_states": a_states,
        "b_states": b_states,
        "keys": keys,
        "swaps": swaps,
        "borns_a": borns_a,
        "dels_a": dels_a,
        "borns_b": borns_b,
        "dels_b": dels_b,
        "steps_run": len(keys) - 1,
        "completed": (first_md is None) and (len(keys) == steps + 1),
        "first_meltdown": first_md,
        "peak": max(len(x) + len(y) for x, y in zip(a_states, b_states)),
        "peak_a": max(len(x) for x in a_states),
        "peak_b": max(len(y) for y in b_states),
        "sha256": frames_sha256(keys),
    }


def e_read_frame(a: List[str], b: List[str]) -> str:
    return e_cell_bit(a[0]) + e_cell_bit(b[0])


def e_read_bundle(a0: Optional[List[str]], b0: Optional[List[str]]) -> Dict[str, object]:
    if a0 is None or b0 is None or len(a0) + len(b0) >= MELTDOWN_LEN:
        return {"N": None, "P0": None, "P1": None, "J": None, "md_hits": []}
    md_hits = []
    n_ev = e_evolve(a0, b0, 31)
    if n_ev["first_meltdown"] is not None:
        md_hits.append(("N", n_ev["first_meltdown"]))
    n_str = None if (n_ev["first_meltdown"] is not None or n_ev["steps_run"] < 31) else "".join(
        e_read_frame(x, y) for x, y in zip(n_ev["a_states"], n_ev["b_states"])  # type: ignore[arg-type]
    )

    p0_a = list(a0)
    p0_a[0] = e_flip_cell(p0_a[0])
    p0_ev = e_evolve(p0_a, b0, 15)
    # Check motion isolation vs N[0..15]
    for t in range(min(16, len(p0_ev["a_states"]))):  # type: ignore[arg-type]
        assert e_motion_proj(p0_ev["a_states"][t]) == e_motion_proj(n_ev["a_states"][t])  # type: ignore[index]
        assert e_motion_proj(p0_ev["b_states"][t]) == e_motion_proj(n_ev["b_states"][t])  # type: ignore[index]
    if p0_ev["first_meltdown"] is not None:
        md_hits.append(("P0", p0_ev["first_meltdown"]))
    p0_str = None if (p0_ev["first_meltdown"] is not None or p0_ev["steps_run"] < 15) else "".join(
        e_read_frame(x, y) for x, y in zip(p0_ev["a_states"], p0_ev["b_states"])  # type: ignore[arg-type]
    )

    p1_b = list(b0)
    p1_b[0] = e_flip_cell(p1_b[0])
    p1_ev = e_evolve(a0, p1_b, 15)
    for t in range(min(16, len(p1_ev["a_states"]))):  # type: ignore[arg-type]
        assert e_motion_proj(p1_ev["a_states"][t]) == e_motion_proj(n_ev["a_states"][t])  # type: ignore[index]
        assert e_motion_proj(p1_ev["b_states"][t]) == e_motion_proj(n_ev["b_states"][t])  # type: ignore[index]
    if p1_ev["first_meltdown"] is not None:
        md_hits.append(("P1", p1_ev["first_meltdown"]))
    p1_str = None if (p1_ev["first_meltdown"] is not None or p1_ev["steps_run"] < 15) else "".join(
        e_read_frame(x, y) for x, y in zip(p1_ev["a_states"], p1_ev["b_states"])  # type: ignore[arg-type]
    )

    j_str = None if (p0_str is None or p1_str is None) else (p0_str + p1_str)
    return {"N": n_str, "P0": p0_str, "P1": p1_str, "J": j_str, "md_hits": md_hits}


def e_ring_data_seq(ring: List[str]) -> Tuple[str, ...]:
    return tuple(e_cell_bit(tok) for tok in ring)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    inputs = json.loads((INPUT_DIR / "inputs.json").read_text(encoding="utf-8"))
    with (INPUT_DIR / "cases.csv").open("r", encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    # 1. Paper checks (independent)
    kd_init = DState.from_spec(inputs["KD"])
    kd_ev = d_evolve(kd_init, 125)
    kd_ok = (
        kd_ev["first_sticky"] == 4
        and kd_ev["lengths"][124] == 126  # type: ignore[index]
        and kd_ev["first_meltdown"] == 125
        and kd_ev["meltdown_len"] == 128
    )

    kb_init = DState.from_spec(inputs["KB"])
    kb_ev = d_evolve(kb_init, 2048)
    kb_ok = (
        kb_ev["splits"] == 0
        and kb_ev["contracts"] == 0
        and kb_ev["first_sticky"] is None
        and kb_ev["first_meltdown"] is None
        and kb_ev["meetings"] == 0
    )

    ke_a0, ke_b0 = e_parse_ring(inputs["KE"][0]), e_parse_ring(inputs["KE"][1])
    ke_ev = e_evolve(ke_a0, ke_b0, 8)
    ke_expected = [
        "R01,F00,0,0/R00,F00,1,1",
        "F00,R00,0,0,0,0,0,0/F00,R01,1,0,1,1,0,0",
        "1,1,R10,0,0,0,0,F10/1,0,R11,0,1,1,0,F10",
        "1,1,1,R20,0,0,F20,1/1,0,1,R21,1,1,F20,1",
        "1,1,1,1,R30,F30,1,1/1,0,1,0,R31,F30,0,1",
        "1,1,1,1,0,0,F30,R30,0,0,1,1/1,0,1,0,0,0,F30,R31,1,0,0,1",
        "1,1,1,1,0,F00,R00,0,1,1/1,0,1,0,0,F00,R00,0,0,1",
        "1,1,1,1,F10,1,1,R10,1,1/1,0,1,0,F10,1,1,R10,0,1",
        "1,1,1,F20,0,1,1,0,R20,1/1,0,1,F20,1,1,1,1,R20,1",
    ]
    ke_ok = (
        ke_ev["keys"] == ke_expected
        and ke_ev["swaps"] == ["diff", "same", "none", "none", "none", "none", "none", "none"]
        and ke_ev["dels_a"][5] == 2
        and ke_ev["dels_b"][5] == 2
    )

    paper_checks = {
        "KD": {
            "pass": kd_ok,
            "first_sticky": kd_ev["first_sticky"],
            "len_124": kd_ev["lengths"][124],  # type: ignore[index]
            "first_meltdown": kd_ev["first_meltdown"],
            "meltdown_len": kd_ev["meltdown_len"],
            "sha256": kd_ev["sha256"],
        },
        "KB": {
            "pass": kb_ok,
            "steps_run": kb_ev["steps_run"],
            "meetings": kb_ev["meetings"],
            "splits": kb_ev["splits"],
            "contracts": kb_ev["contracts"],
            "sha256": kb_ev["sha256"],
        },
        "KE": {
            "pass": ke_ok,
            "swaps": ke_ev["swaps"],
            "dels_a_step5": ke_ev["dels_a"][5],
            "dels_b_step5": ke_ev["dels_b"][5],
            "sha256": ke_ev["sha256"],
        },
    }

    # 2. Natural trajectories
    d_trajs: Dict[str, Dict[str, object]] = {}
    e_trajs: Dict[str, Dict[str, object]] = {}
    trajs_summary: List[Dict[str, object]] = []
    d_nat_sticky: List[str] = []
    d_nat_md: List[str] = []
    e_nat_md: List[str] = []

    for row in cases:
        if row["task"] != "natural":
            continue
        sid = row["id"]
        line = row["line"]
        steps = int(row["t"])

        if line == "D":
            ev = d_evolve(DState.from_spec(inputs[sid]), steps)
            d_trajs[sid] = ev
            s_rep, t_rep, period = first_repeat(ev["keys"])  # type: ignore[arg-type]
            short_p = period is not None and 1 <= period <= 16
            lens: List[int] = ev["lengths"]  # type: ignore[assignment]
            completed = bool(ev["completed"])
            w0_max = max(lens[: min(257, len(lens))])
            if completed:
                w1_pos = any(lens[t + 1] > lens[t] for t in range(1024, 1536))
                w1_neg = any(lens[t + 1] < lens[t] for t in range(1024, 1536))
                w1_band = sum(1 for t in range(1024, 1536) if 16 <= lens[t] <= 64)
                w1_sum = sum(lens[t] for t in range(1024, 1536))
                w2_pos = any(lens[t + 1] > lens[t] for t in range(1536, 2048))
                w2_neg = any(lens[t + 1] < lens[t] for t in range(1536, 2048))
                w2_band = sum(1 for t in range(1536, 2048) if 16 <= lens[t] <= 64)
                w2_sum = sum(lens[t] for t in range(1536, 2048))
                g2_pass = (
                    w0_max >= 16 and w1_pos and w1_neg and w2_pos and w2_neg
                    and w1_band >= 256 and w2_band >= 256
                    and abs(w1_sum - w2_sum) <= 2048
                    and (not short_p)
                )
            else:
                w1_pos = w1_neg = w1_band = w1_sum = None
                w2_pos = w2_neg = w2_band = w2_sum = None
                g2_pass = False

            if ev["first_sticky"] is not None:
                d_nat_sticky.append(sid)
            if ev["first_meltdown"] is not None:
                d_nat_md.append(sid)

            trajs_summary.append({
                "line": "D", "id": sid, "end": ev["steps_run"],
                "completed": completed, "peak": ev["peak"],
                "last": ev["keys"][-1],  # type: ignore[index]
                "repeat": [s_rep, t_rep] if s_rep is not None else None,
                "period": period, "short_period": short_p,
                "first_sticky": ev["first_sticky"],
                "first_meltdown": ev["first_meltdown"],
                "meltdown_len": ev["meltdown_len"],
                "meetings": ev["meetings"],
                "splits": ev["splits"], "contracts": ev["contracts"],
                "ever_nodes": ev["ever_nodes"],
                "never_visited": ev["never_visited"],
                "surviving_unvisited": ev["surviving_unvisited"],
                "init_unvisited": ev["init_unvisited"],
                "w0_max": w0_max,
                "w1": {"pos": w1_pos, "neg": w1_neg, "band": w1_band, "total": w1_sum},
                "w2": {"pos": w2_pos, "neg": w2_neg, "band": w2_band, "total": w2_sum},
                "gate2_pass": g2_pass,
                "sha256": ev["sha256"],
            })

        elif line == "E":
            a0, b0 = e_parse_ring(inputs[sid][0]), e_parse_ring(inputs[sid][1])
            ev = e_evolve(a0, b0, steps)
            e_trajs[sid] = ev
            s_rep, t_rep, period = first_repeat(ev["keys"])  # type: ignore[arg-type]
            short_p = period is not None and 1 <= period <= 16
            la = [len(x) for x in ev["a_states"]]  # type: ignore[union-attr]
            lb = [len(y) for y in ev["b_states"]]  # type: ignore[union-attr]
            completed = bool(ev["completed"])
            w0_both16 = any(la[t] >= 16 and lb[t] >= 16 for t in range(min(257, len(la))))
            if completed:
                def win_stats(ls: List[int], lo: int, hi: int) -> Dict[str, object]:
                    return {
                        "pos": any(ls[t + 1] > ls[t] for t in range(lo, hi)),
                        "neg": any(ls[t + 1] < ls[t] for t in range(lo, hi)),
                        "band": sum(1 for t in range(lo, hi) if 16 <= ls[t] <= 64),
                        "total": sum(ls[t] for t in range(lo, hi)),
                    }
                wa1, wa2 = win_stats(la, 1024, 1536), win_stats(la, 1536, 2048)
                wb1, wb2 = win_stats(lb, 1024, 1536), win_stats(lb, 1536, 2048)
                g2_pass = (
                    w0_both16
                    and all(w["pos"] and w["neg"] and w["band"] >= 256 for w in (wa1, wa2, wb1, wb2))  # type: ignore[operator]
                    and abs(wa1["total"] - wa2["total"]) <= 2048  # type: ignore[operator]
                    and abs(wb1["total"] - wb2["total"]) <= 2048  # type: ignore[operator]
                    and (not short_p)
                )
            else:
                wa1 = wa2 = wb1 = wb2 = None
                g2_pass = False

            if ev["first_meltdown"] is not None:
                e_nat_md.append(sid)

            swaps: List[str] = ev["swaps"]  # type: ignore[assignment]
            trajs_summary.append({
                "line": "E", "id": sid, "end": ev["steps_run"],
                "completed": completed, "peak": ev["peak"],
                "peak_a": ev["peak_a"], "peak_b": ev["peak_b"],
                "last": ev["keys"][-1],  # type: ignore[index]
                "repeat": [s_rep, t_rep] if s_rep is not None else None,
                "period": period, "short_period": short_p,
                "first_meltdown": ev["first_meltdown"],
                "swaps_same": swaps.count("same"),
                "swaps_diff": swaps.count("diff"),
                "swaps_total": swaps.count("same") + swaps.count("diff"),
                "w0_both16": w0_both16,
                "wa1": wa1, "wa2": wa2, "wb1": wb1, "wb2": wb2,
                "gate2_pass": g2_pass,
                "sha256": ev["sha256"],
            })

    # 3. Read tasks (clean, flip, delete for E)
    d_der_sticky: List[Dict[str, object]] = []
    d_der_md: List[Dict[str, object]] = []
    e_der_md: List[Dict[str, object]] = []

    groups_order: Dict[str, List[str]] = {"D": [], "E": []}
    group_seeds: Dict[Tuple[str, str, int], str] = {}
    bundles: Dict[Tuple[str, str, int, int, str], Dict[str, object]] = {}
    arm_meta: Dict[Tuple[str, str, int, int, str], Dict[str, object]] = {}
    readings_rows: List[Dict[str, object]] = []

    for row in cases:
        if row["task"] != "read":
            continue
        sid = row["id"]
        line = row["line"]
        group = row["group"]
        h = int(row["history"])
        t_read = int(row["t"])
        if group not in groups_order[line]:
            groups_order[line].append(group)
        group_seeds[(line, group, h)] = sid

        if line == "D":
            ev = d_trajs[sid]
            states: List[DState] = ev["states"]  # type: ignore[assignment]
            clean_st = states[t_read] if t_read < len(states) else None
            cb = d_read_bundle(clean_st)
            for tag, fr in cb["sticky_hits"]:  # type: ignore[union-attr]
                d_der_sticky.append({"group": group, "T": t_read, "history": h, "branch": f"clean_{tag}", "frame": fr})
            for tag, fr in cb["md_hits"]:  # type: ignore[union-attr]
                d_der_md.append({"group": group, "T": t_read, "history": h, "branch": f"clean_{tag}", "frame": fr})
            bundles[(line, group, t_read, h, "clean")] = cb
            readings_rows.append({
                "line": "D", "group": group, "T": t_read, "history": h, "arm": "clean", "seed": sid,
                "state": clean_st.key() if clean_st is not None else "",
                "N": cb["N"] or "", "P0": cb["P0"] or "", "P1": cb["P1"] or "", "J": cb["J"] or "",
                "target": "", "missing_reason": "" if cb["N"] is not None and cb["J"] is not None else "meltdown",
                "edit16_num": "", "edit16_den": "", "edit64_num": "", "edit64_den": "",
            })

            # Damage branch (flip) from T-64
            src_idx = t_read - 64
            src = states[src_idx] if src_idx < len(states) else None
            if src is None or src.n >= MELTDOWN_LEN:
                bundles[(line, group, t_read, h, "flip")] = {"N": None, "P0": None, "P1": None, "J": None}
                arm_meta[(line, group, t_read, h, "flip")] = {
                    "target_ok": False, "reason": "no_source",
                    "edit16": None, "edit64": None, "edit_ok": False,
                }
                readings_rows.append({
                    "line": "D", "group": group, "T": t_read, "history": h, "arm": "flip", "seed": sid,
                    "state": "", "N": "", "P0": "", "P1": "", "J": "",
                    "target": "", "missing_reason": "no_source",
                    "edit16_num": "", "edit16_den": "", "edit64_num": "", "edit64_den": "",
                })
                continue

            pn, pp = src.P
            v1, q1 = src.adj[pn][(pp + 1) % 3]
            v2, _ = src.adj[v1][(q1 + 1) % 3]
            dist = src.shortest_dist(pn, v2)
            if dist != 2:
                bundles[(line, group, t_read, h, "flip")] = {"N": None, "P0": None, "P1": None, "J": None}
                arm_meta[(line, group, t_read, h, "flip")] = {
                    "target_ok": False, "reason": f"dist_{dist}",
                    "edit16": None, "edit64": None, "edit_ok": False,
                }
                readings_rows.append({
                    "line": "D", "group": group, "T": t_read, "history": h, "arm": "flip", "seed": sid,
                    "state": "", "N": "", "P0": "", "P1": "", "J": "",
                    "target": "", "missing_reason": f"no_target_dist_{dist}",
                    "edit16_num": "", "edit16_den": "", "edit64_num": "", "edit64_den": "",
                })
                continue

            d_init = src.clone()
            d_init.bits[v2] ^= 1
            d_ev = d_evolve(d_init, 64)
            if d_ev["first_sticky"] is not None:
                d_der_sticky.append({"group": group, "T": t_read, "history": h, "branch": "flip_0_64", "frame": d_ev["first_sticky"]})
            if d_ev["first_meltdown"] is not None:
                d_der_md.append({"group": group, "T": t_read, "history": h, "branch": "flip_0_64", "frame": d_ev["first_meltdown"]})

            d_states: List[DState] = d_ev["states"]  # type: ignore[assignment]
            def d_edit(rel: int) -> Optional[List[int]]:
                ni = src_idx + rel
                if rel >= len(d_states) or ni >= len(states):
                    return None
                ds, ns = d_states[rel], states[ni]
                if ds.n >= MELTDOWN_LEN or ns.n >= MELTDOWN_LEN:
                    return None
                return [levenshtein_seq(ds.bfs_records(), ns.bfs_records()), max(ds.n, ns.n)]

            e16 = d_edit(16)
            e64 = d_edit(64)
            edit_ok = (e16 is not None and e64 is not None and 2 * e16[0] <= e16[1] and 2 * e64[0] <= e64[1])
            dmg_at_t = d_states[64] if 64 < len(d_states) else None
            db = d_read_bundle(dmg_at_t)
            for tag, fr in db["sticky_hits"]:  # type: ignore[union-attr]
                d_der_sticky.append({"group": group, "T": t_read, "history": h, "branch": f"flip_{tag}", "frame": fr})
            for tag, fr in db["md_hits"]:  # type: ignore[union-attr]
                d_der_md.append({"group": group, "T": t_read, "history": h, "branch": f"flip_{tag}", "frame": fr})
            bundles[(line, group, t_read, h, "flip")] = db
            arm_meta[(line, group, t_read, h, "flip")] = {
                "target_ok": True, "target": v2, "reason": "ok",
                "edit16": e16, "edit64": e64, "edit_ok": edit_ok,
                "first_sticky": d_ev["first_sticky"], "first_meltdown": d_ev["first_meltdown"],
            }
            readings_rows.append({
                "line": "D", "group": group, "T": t_read, "history": h, "arm": "flip", "seed": sid,
                "state": dmg_at_t.key() if dmg_at_t is not None else "",
                "N": db["N"] or "", "P0": db["P0"] or "", "P1": db["P1"] or "", "J": db["J"] or "",
                "target": v2,
                "missing_reason": "" if db["N"] is not None and db["J"] is not None else "meltdown",
                "edit16_num": e16[0] if e16 else "", "edit16_den": e16[1] if e16 else "",
                "edit64_num": e64[0] if e64 else "", "edit64_den": e64[1] if e64 else "",
            })

        elif line == "E":
            ev = e_trajs[sid]
            a_list: List[List[str]] = ev["a_states"]  # type: ignore[assignment]
            b_list: List[List[str]] = ev["b_states"]  # type: ignore[assignment]
            ca = a_list[t_read] if t_read < len(a_list) else None
            cb_s = b_list[t_read] if t_read < len(b_list) else None
            cb = e_read_bundle(ca, cb_s)
            for tag, fr in cb["md_hits"]:  # type: ignore[union-attr]
                e_der_md.append({"group": group, "T": t_read, "history": h, "branch": f"clean_{tag}", "frame": fr})
            bundles[(line, group, t_read, h, "clean")] = cb
            readings_rows.append({
                "line": "E", "group": group, "T": t_read, "history": h, "arm": "clean", "seed": sid,
                "state": e_key(ca, cb_s) if ca is not None and cb_s is not None else "",
                "N": cb["N"] or "", "P0": cb["P0"] or "", "P1": cb["P1"] or "", "J": cb["J"] or "",
                "target": "", "missing_reason": "" if cb["N"] is not None and cb["J"] is not None else "meltdown",
                "edit16_num": "", "edit16_den": "", "edit64_num": "", "edit64_den": "",
            })

            src_idx = t_read - 64
            sa = a_list[src_idx]
            sb = b_list[src_idx]
            L = len(sa)
            j = 4 % L
            tgt_ok = (min(j, L - j) == 4) and (not e_is_ant(sa[j]))
            for arm_name in ("flip", "delete"):
                if not tgt_ok:
                    bundles[(line, group, t_read, h, arm_name)] = {"N": None, "P0": None, "P1": None, "J": None}
                    arm_meta[(line, group, t_read, h, arm_name)] = {
                        "target_ok": False, "reason": "no_target",
                        "edit16": None, "edit64": None, "edit_ok": False,
                        "first_b_motion_diff": None, "first_b_data_diff": None, "first_b_read_diff": None,
                    }
                    readings_rows.append({
                        "line": "E", "group": group, "T": t_read, "history": h, "arm": arm_name, "seed": sid,
                        "state": "", "N": "", "P0": "", "P1": "", "J": "",
                        "target": "", "missing_reason": "no_target",
                        "edit16_num": "", "edit16_den": "", "edit64_num": "", "edit64_den": "",
                    })
                    continue

                da = list(sa)
                if arm_name == "flip":
                    da[j] = e_flip_cell(da[j])
                else:
                    del da[j]
                db_init = list(sb)
                d_ev = e_evolve(da, db_init, 64)
                if d_ev["first_meltdown"] is not None:
                    e_der_md.append({"group": group, "T": t_read, "history": h, "branch": f"{arm_name}_0_64", "frame": d_ev["first_meltdown"]})

                # Motion isolation invariant checks
                da_states: List[List[str]] = d_ev["a_states"]  # type: ignore[assignment]
                db_states: List[List[str]] = d_ev["b_states"]  # type: ignore[assignment]
                first_b_motion_diff = None
                first_b_data_diff = None
                first_b_read_diff = None
                for rel in range(len(db_states)):
                    ni = src_idx + rel
                    assert e_motion_proj(db_states[rel]) == e_motion_proj(b_list[ni]), (
                        f"E ring B motion isolation violated: {group} T={t_read} h={h} arm={arm_name} rel={rel}"
                    )
                    if arm_name == "flip":
                        assert e_motion_proj(da_states[rel]) == e_motion_proj(a_list[ni]), (
                            f"E ring A motion isolation violated on flip: {group} T={t_read} h={h} rel={rel}"
                        )
                    if first_b_data_diff is None and e_ring_data_seq(db_states[rel]) != e_ring_data_seq(b_list[ni]):
                        first_b_data_diff = rel
                    if first_b_read_diff is None and e_cell_bit(db_states[rel][0]) != e_cell_bit(b_list[ni][0]):
                        first_b_read_diff = rel

                def e_edit(rel: int) -> Optional[List[int]]:
                    ni = src_idx + rel
                    if rel >= len(da_states) or ni >= len(a_list):
                        return None
                    if len(da_states[rel]) + len(db_states[rel]) >= MELTDOWN_LEN:
                        return None
                    num = levenshtein_seq(da_states[rel], a_list[ni]) + levenshtein_seq(db_states[rel], b_list[ni])
                    den = max(len(da_states[rel]), len(a_list[ni])) + max(len(db_states[rel]), len(b_list[ni]))
                    return [num, den]

                e16 = e_edit(16)
                e64 = e_edit(64)
                edit_ok = (e16 is not None and e64 is not None and 2 * e16[0] <= e16[1] and 2 * e64[0] <= e64[1])
                da_t = da_states[64] if 64 < len(da_states) else None
                db_t = db_states[64] if 64 < len(db_states) else None
                rb = e_read_bundle(da_t, db_t)
                for tag, fr in rb["md_hits"]:  # type: ignore[union-attr]
                    e_der_md.append({"group": group, "T": t_read, "history": h, "branch": f"{arm_name}_{tag}", "frame": fr})
                bundles[(line, group, t_read, h, arm_name)] = rb
                arm_meta[(line, group, t_read, h, arm_name)] = {
                    "target_ok": True, "target": j, "reason": "ok",
                    "edit16": e16, "edit64": e64, "edit_ok": edit_ok,
                    "first_b_motion_diff": first_b_motion_diff,
                    "first_b_data_diff": first_b_data_diff,
                    "first_b_read_diff": first_b_read_diff,
                }
                readings_rows.append({
                    "line": "E", "group": group, "T": t_read, "history": h, "arm": arm_name, "seed": sid,
                    "state": e_key(da_t, db_t) if da_t is not None and db_t is not None else "",
                    "N": rb["N"] or "", "P0": rb["P0"] or "", "P1": rb["P1"] or "", "J": rb["J"] or "",
                    "target": j,
                    "missing_reason": "" if rb["N"] is not None and rb["J"] is not None else "meltdown",
                    "edit16_num": e16[0] if e16 else "", "edit16_den": e16[1] if e16 else "",
                    "edit64_num": e64[0] if e64 else "", "edit64_den": e64[1] if e64 else "",
                })

    # 4. Gate evaluation
    traj_by_id = {r["id"]: r for r in trajs_summary}

    def eval_line(line: str) -> Tuple[Dict[str, object], Dict[str, object]]:
        g2_s, g3_s, g4_s = [], [], []
        g2_c, g3_c, g4_c = [], [], []
        groups_diag: Dict[str, object] = {}
        for g in groups_order[line]:
            s0, s1 = group_seeds[(line, g, 0)], group_seeds[(line, g, 1)]
            g2 = bool(traj_by_id[s0]["gate2_pass"] and traj_by_id[s1]["gate2_pass"])
            g3_t = {}
            g4_t = {}
            for t_read in (256, 1024):
                c0 = bundles[(line, g, t_read, 0, "clean")]
                c1 = bundles[(line, g, t_read, 1, "clean")]
                if line == "D":
                    st0 = d_trajs[s0]["states"][t_read].key() if t_read < len(d_trajs[s0]["states"]) else None  # type: ignore[index]
                    st1 = d_trajs[s1]["states"][t_read].key() if t_read < len(d_trajs[s1]["states"]) else None  # type: ignore[index]
                else:
                    st0 = e_trajs[s0]["keys"][t_read] if t_read < len(e_trajs[s0]["keys"]) else None  # type: ignore[index]
                    st1 = e_trajs[s1]["keys"][t_read] if t_read < len(e_trajs[s1]["keys"]) else None  # type: ignore[index]
                st_diff = (st0 is not None and st1 is not None and st0 != st1)
                n_diff = (c0["N"] is not None and c1["N"] is not None and c0["N"] != c1["N"])
                j_diff = (c0["J"] is not None and c1["J"] is not None and c0["J"] != c1["J"])
                ix = xor_bits(c0["P0"], c0["P1"], c1["P0"], c1["P1"])  # type: ignore[arg-type]
                ix_pos = (ix is not None and "1" in ix)
                g3_t[str(t_read)] = {
                    "pass": st_diff and n_diff and j_diff and ix_pos,
                    "state_diff": st_diff, "N_diff": n_diff, "J_diff": j_diff, "interaction": ix_pos,
                }

                h_res = {}
                for h in (0, 1):
                    arms = ("flip",) if line == "D" else ("flip", "delete")
                    h_arms = {}
                    for arm_name in arms:
                        ab = bundles[(line, g, t_read, h, arm_name)]
                        own = c0 if h == 0 else c1
                        oth = c1 if h == 0 else c0
                        dn0, dn1 = hamming(ab["N"], own["N"]), hamming(ab["N"], oth["N"])  # type: ignore[arg-type]
                        dj0, dj1 = hamming(ab["J"], own["J"]), hamming(ab["J"], oth["J"])  # type: ignore[arg-type]
                        n_ok = (dn0 is not None and dn1 is not None and dn0 <= 16 and dn0 < dn1)
                        j_ok = (dj0 is not None and dj1 is not None and dj0 <= 16 and dj0 < dj1)
                        meta = arm_meta[(line, g, t_read, h, arm_name)]
                        h_arms[arm_name] = {
                            "scores": {"N": [dn0, dn1], "J": [dj0, dj1]},
                            "N_ok": n_ok, "J_ok": j_ok,
                            **meta,
                            "pass_damage": bool(n_ok and j_ok and meta["edit_ok"]),
                        }
                    h_res[str(h)] = h_arms
                g4_t[str(t_read)] = {
                    "pass": bool(h_res["0"]["flip"]["pass_damage"] and h_res["1"]["flip"]["pass_damage"]),
                    "histories": h_res,
                }
            g3 = g3_t["256"]["pass"] and g3_t["1024"]["pass"]
            g4 = g4_t["256"]["pass"] and g4_t["1024"]["pass"]
            if g2:
                g2_s.append(g)
                g2_c.append(g)
            if g3:
                g3_s.append(g)
                if g2:
                    g3_c.append(g)
            if g4:
                g4_s.append(g)
                if g2 and g3:
                    g4_c.append(g)
            groups_diag[g] = {"gate2": g2, "gate3": g3, "gate3_by_t": g3_t, "gate4": g4, "gate4_by_t": g4_t}
        res_sum = {
            "single": {"dynamics": g2_s, "reading": g3_s, "damage": g4_s},
            "cumulative": {"dynamics": g2_c, "reading": g3_c, "damage": g4_c},
        }
        return res_sum, groups_diag

    d_sum, d_diag = eval_line("D")
    e_sum, e_diag = eval_line("E")

    d_veto = bool(d_nat_sticky or d_nat_md or d_der_sticky or d_der_md)
    e_veto = bool(e_nat_md or e_der_md)
    d_pass = (not d_veto) and len(d_sum["cumulative"]["dynamics"]) >= 2 and len(d_sum["cumulative"]["reading"]) >= 2 and len(d_sum["cumulative"]["damage"]) >= 2  # type: ignore[index]
    e_pass = (not e_veto) and len(e_sum["cumulative"]["dynamics"]) >= 2 and len(e_sum["cumulative"]["reading"]) >= 2 and len(e_sum["cumulative"]["damage"]) >= 2  # type: ignore[index]

    summary = {
        "D": {
            "decision": "PASS" if d_pass else "FAIL",
            "natural": len(d_trajs),
            "gate1": not d_veto,
            "natural_safety": {"sticky": d_nat_sticky, "limit": d_nat_md, "either": sorted(set(d_nat_sticky) | set(d_nat_md))},
            "derived_safety": {"sticky": d_der_sticky, "limit": d_der_md},
            **d_sum,
        },
        "E": {
            "decision": "PASS" if e_pass else "FAIL",
            "natural": len(e_trajs),
            "gate1": not e_veto,
            "natural_safety": {"limit": e_nat_md},
            "derived_safety": {"limit": e_der_md},
            **e_sum,
        },
        "papers": paper_checks,
    }

    (BASE_DIR / "blind_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (BASE_DIR / "blind_diagnostics.json").write_text(json.dumps({"D": d_diag, "E": e_diag}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (BASE_DIR / "blind_trajectories_summary.json").write_text(json.dumps(trajs_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    fieldnames = [
        "line", "group", "T", "history", "arm", "seed", "state",
        "N", "P0", "P1", "J", "target", "missing_reason",
        "edit16_num", "edit16_den", "edit64_num", "edit64_den",
    ]
    with (BASE_DIR / "blind_readings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in readings_rows:
            w.writerow(r)

    print(f"Papers: KD={kd_ok} KB={kb_ok} KE={ke_ok}")
    print(f"D: {summary['D']['decision']} | gate1={summary['D']['gate1']} (sticky={len(d_nat_sticky)}, limit={len(d_nat_md)}, der_sticky={len(d_der_sticky)}, der_limit={len(d_der_md)}) | cum={d_sum['cumulative']}")
    print(f"E: {summary['E']['decision']} | gate1={summary['E']['gate1']} (limit={len(e_nat_md)}, der_limit={len(e_der_md)}) | cum={e_sum['cumulative']}")
    print(f"Trajectories: {len(trajs_summary)} | Readings: {len(readings_rows)}")


if __name__ == "__main__":
    main()
