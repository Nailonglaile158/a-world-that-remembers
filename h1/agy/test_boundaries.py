#!/usr/bin/env python3
"""Test boundary cases, delayed NW collisions (RXA, RYB, AAYX, BBXY), phase shifts (gap=126/130),
minimum safe gap D, and cross-stimulus landing comparison."""

from __future__ import annotations

from typing import List, Set, Tuple

from sim import INIT_S, PATTERNS, READ_COORD, READ_OFFSET, build_initial_state, local_window, step

Coord = Tuple[int, int]
State = Set[Coord]

S_0 = frozenset([(0, -3), (1, -3), (0, 0), (1, 0)])
S_A = frozenset([(1, -4), (1, -3), (4, -4), (4, -3)])
S_B = frozenset([(-3, 0), (-3, 1), (0, 0), (0, 1)])
NAMED = {"S": S_0, "A": S_A, "B": S_B}


def label(st: State) -> str:
    fs = frozenset(local_window(st))
    for k, v in NAMED.items():
        if fs == v:
            return k
    return f"-({len(fs)})"


def run_probe(word: str, gap: int = 128) -> None:
    seq = list(word)
    n = len(seq)
    try:
        st, _ = build_initial_state(seq, interval=gap)
    except ValueError as e:
        print(f"  {word:14s} gap={gap:3d}: OVERLAP ({e})")
        return

    intact = []
    cores48 = []
    reads = []
    first_dev = None
    max_t = (n - 1) * gap + 48
    for t in range(max_t + 1):
        for j in range(n):
            if t <= j * gap:
                shift = j * gap - t
                exp = {(x - shift, y - shift) for (x, y) in PATTERNS[seq[j]]}
                if not exp.issubset(st) and first_dev is None:
                    first_dev = (t, j, seq[j])
        if t % gap == 0 and t // gap < n:
            j = t // gap
            intact.append("+" if PATTERNS[seq[j]].issubset(st) else "-")
        if t >= 48 and (t - 48) % gap == 0 and (t - 48) // gap < n:
            j = (t - 48) // gap
            cores48.append(label(st))
            if seq[j] in ("X", "Y"):
                reads.append((j, seq[j], 1 if READ_COORD in st else 0))
        if t < max_t:
            st = step(st, t & 1)
    print(
        f"  {word:14s} gap={gap:3d}: ok={''.join(intact):12s} first_dev={str(first_dev):16s} "
        f"cores48={cores48} reads={reads}"
    )


def main() -> None:
    print("=== 1. Single-R-on-blank and delayed NW collision counterexamples (gap=128) ===")
    for w in ["RA", "RB", "RR", "RX", "RY", "RXA", "RYB", "RXYA", "RXYB", "ARRA", "BRRB"]:
        run_probe(w, 128)

    print("\n=== 2. Repeated-write delayed collision tests (gap=128) ===")
    for w in ["AAY", "AAYX", "AAYR", "AABX", "BBX", "BBXY", "BBXR", "BBAY"]:
        run_probe(w, 128)

    print("\n=== 3. Phase sensitivity tests (gap != 0 mod 4) ===")
    for g in (124, 126, 128, 130, 132):
        run_probe("AXYRBXYR", g)

    print("\n=== 4. Minimum gap sweep (multiples of 4) for AXYRBXYRAXYR ===")
    for g in (28, 32, 36, 40, 44, 48, 52, 56, 60, 64, 72, 96, 128):
        run_probe("AXYRBXYRAXYR", g)

    print("\n=== 5. Cross-stimulus (S_A, B) vs blank (S, B), and (S_B, A) vs blank (S, A) at t=48 ===")
    for blank_sym, cross_state in [("B", "A"), ("A", "B")]:
        s_blank = set(S_0) | set(PATTERNS[blank_sym])
        s_cross = set(NAMED[cross_state]) | set(PATTERNS[blank_sym])
        for t in range(48):
            s_blank = step(s_blank, t & 1)
            s_cross = step(s_cross, t & 1)
        e_blank = sorted(s_blank - set(local_window(s_blank)))
        e_cross = sorted(s_cross - set(local_window(s_cross)))
        free = sorted((x + 48, y + 48) for x, y in PATTERNS[blank_sym])
        common = set(e_blank) & set(e_cross)
        print(f"  Stimulus {blank_sym}:")
        print(f"    free flight @48: {free}")
        print(f"    on S (blank) @48: {e_blank}")
        print(f"    on S_{cross_state} (cross) @48: {e_cross}")
        print(f"    common between blank & cross: {len(common)}/4, differing: {4 - len(common)}/4")

    print("\n=== 6. Check AAA and BBB local window at t=304 (+48) vs t=384 (+128) ===")
    for w in ("AAA", "BBB"):
        st, _ = build_initial_state(list(w), interval=128)
        for t in range(385):
            if t in (256, 304, 384):
                print(f"  {w} at t={t}: local[-7,7]^2 = {local_window(st)}")
            if t < 384:
                st = step(st, t & 1)


if __name__ == "__main__":
    main()
