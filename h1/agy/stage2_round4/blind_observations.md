# Stage 2 Round 4 — Blind Observations & Conclusions (Stage 1 — Pre-Comparison)

Recorded strictly from `h1/stage2/round4/REVIEW.md` and `h1/stage2/round4/cases.csv` using independent script `blind_sim.py`, BEFORE opening `pilot.py`, `route.py`, `voter.py`, `experiment.py`, `results.csv`, `forks.csv`, `frames.csv`, `layout.json`, `DESIGN.md`, or `README.md`.

## 1. Mechanical Verification
- Exhaustive 16-pattern unit test across both phases (`p = 0, 1`) and positive/negative block coordinates: **PASS (288/288 block-cases)**.
- Full blind simulation of all **44** cases (`c0000`–`c0043`) on one unified infinite plane through `end = 2608` (`114,752` total steps, `1,320` snapshots):
  - Particle count conservation at every step (`0..2607`): **PASS (100%)**.
  - Same-phase single-step reversibility at every step (`0..2607`): **PASS (100%)**.
- Saved outputs:
  - `h1/agy/stage2_round4/blind_results.csv` (all 44 cases: `code, actual` in `t0=2596, t1=2592` order; `t=64` & `t=2608` center reads/locals; `t=2048` active/bypass/lanes)
  - `h1/agy/stage2_round4/blind_forks.csv` (all 44 × 6 = 264 fork-block `t -> t+1` 4-bit patterns)
  - `h1/agy/stage2_round4/blind_frames.csv` (all 44 × 30 = 1,320 required full-plane snapshots)

## 2. Key Blind Findings

### A. Initial-State Cleanliness (`c0000`–`c0007`)
- Pairwise initial-state diff proves all 8 clean cases (`c0000..c0007`) share the **exact same 66-particle apparatus**; they differ ONLY in the presence/absence of the three 4-particle `S` markers at `C0=(-672,-272)`, `C1=(-144,-544)`, `C2=(-616,784)` (`n0 = 66, 70, 74, 78`). No hidden pre-encoded voter input packets exist at `t = 0`.
- All 8 clean binary cases pass end-to-end: `r64 == s64 == sEnd == l2048` matches the 3-bit memory state, and unique single-cell port `(-43,-99)` at `(t0=2596, t1=2592)` outputs exact `majority(C0, C1, C2)` (`0, 0, 0, 1, 0, 1, 1, 1`).

### B. Physical 1-to-2 Fork & Routing Causal Proof
- On `c0000..c0007`, the three active-rail fork blocks (`(-900,-500)@256`, `(-500,-900)@384`, `(-1100,300)@512`) execute `1001->0110` iff the corresponding `Ci == 1` (and `1000->0001` when `Ci == 0`), while the three bypass fork blocks (`@1920`) execute `1001->0110` iff `Ci == 0` (and `0001->1000` when `Ci == 1`).
- Ablating 1, 2, or 3 active-fork auxiliary points (`c0014..c0020` on `111`) keeps `r64 = 111` unchanged, suppresses `1001->0110` at the ablated fork(s) (`0001->1000`), zeroes those lane pairs in `active2048`, and flips final `out` from `1` to `0` once `≥2` forks are ablated.

### C. Source-End Single-Stray Faults (`c0008..c0013`) & Cross-Replica Isolation
- All 6 single-stray source-end faults on `111` (`c0008..c0013`: 3 erasure `?` faults + 3 silent `1->0` flip faults across `C0, C1, C2`) genuinely shatter the targeted marker (`s64` and `sEnd` = `011, 101, 110`), preserve the other 2 markers completely intact through `t = 2608` (non-45° layout avoids diagonal cascade), zero the damaged lane in `active2048`, and recover final `out = 1`.
- Notably, in the 3 silent-flip cases (`c0009, c0011, c0013`), `r64` flips `1 -> 0` yet `bypass2048` stays `00` (the bypass fork shows `1000->0001` instead of `1001->0110`, meaning the bypass-fork partner did not meet the straight-through probe — irrelevant to the voter since the voter ignores bypass particles!).

### D. Failure Boundaries Observed Blindly
- 2-stray source-end faults (`c0022..c0030`, 9 cases): all flip `111 -> out=0`.
- Voter convergence/router single-stray faults (`c0031, c0032` on `000`): both silently flip `000 -> out=1` (`code=01`).
- Fork-zone single-stray faults (`c0035..c0038`): tolerated on `111` (`c0035..c0037` stay `out=1`), but `c0038` on `101` silently flips `101 -> out=0`.
- Removing output carrier `(-2536,-2592)` (`c0039, c0040`): gives `code=00 -> out=?`.
- Removing 1 of 3 memory probe particles (`c0041..c0043` on `111`): `r64` drops 1 lane to `?` (markers stay `111`), final `out = 1`.
