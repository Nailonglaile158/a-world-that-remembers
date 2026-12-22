# Round 15 Blind Observations & Conclusions (Stage 1 — Pre-Comparison)

Recorded strictly from `h1/fifteenth/REVIEW.md` and `h1/fifteenth/cases.csv` using independent scripts `blind_sim.py` and `blind_trace.py`, BEFORE opening `action.py`, `results.csv`, `frames.csv`, or `README.md`.

## 1. Mechanical Verification
- 16-pattern unit test of the Margolus 2×2 reversible update rule (both phases 0/1, positive & negative block coords): **PASS**.
- All 24 cases in `cases.csv` simulated independently to frame 264 (3 `main` cases first, then all 21 controls):
  - Particle count conservation: **PASS** at every single step `0..263` across all 24 cases (checked prior to scheduled edits at frames 64 and 144).
  - Same-phase single-step reversibility: **PASS** at every single step `0..263` across all 24 cases.
  - Edit preconditions at frame 144 (`(35,-34)` for `cut_return`, `(48,-34)` for `cut_away`): **VERIFIED PRESENT** before deletion.
- Raw tables saved to `blind_results.csv` and `blind_frames.csv`.

## 2. Four Required Observations

### (1) Center states (`d <= 12`) at frames 64, 128, 208, 264
Every single one of the 24 cases at all 4 checkpoints (`96/96`) is an exact subset combination of `A` and `B` (`01`, `10`, or `11`; never `00` or `OTHER`):
- `0/main`, `0/no_trigger`, `0/no_turn`, `0/no_test`, `1/replace_01`, `missing/replace_01`: `01 -> 01 -> 01 -> 01`
- `1/main`, `1/no_trigger`, `1/no_turn`, `1/no_test`, `0/replace_10`, `missing/replace_10`, `both/invalid`: `10 -> 10 -> 10 -> 10`
- `missing/main`, `missing/no_test`, `missing/cut_away`, `0/replace_11`, `1/replace_11`: `11 -> 11 -> 01 -> 01`
- `missing/no_trigger`, `missing/no_turn`, `missing/no_P`, `missing/no_Q`, `missing/shift_turn`, `missing/cut_return`: `11 -> 11 -> 11 -> 11`

### (2) Frame 128 ring (`16 <= d <= 48`), displacement sum `128 -> 129`, and diff vs `no_trigger`
Every point in `16 <= d <= 48` at frame 128 is isolated in its phase-0 2×2 block, so `128 -> 129` displacement is unambiguous:
- Center `01` with full trigger (`0/main`, `0/no_turn`, `0/no_test`, `1/replace_01`, `missing/replace_01`): 2 pts `(-31,32)->(-1,+1)` & `(-27,-35)->(-1,-1)`, sum = **`(-2, 0)`**.
- Center `10` with full trigger (`1/main`, `1/no_turn`, `1/no_test`, `0/replace_10`, `missing/replace_10`, `both/invalid`): 2 pts `(36,-35)->(+1,-1)` & `(44,36)->(+1,+1)`, sum = **`(+2, 0)`**.
- Center `11` with full trigger (`missing/main`, `missing/no_turn`, `missing/no_test`, `missing/shift_turn`, `missing/cut_return`, `missing/cut_away`, `0/replace_11`, `1/replace_11`): 2 pts `(-19,-27)->(-1,-1)` & `(32,-31)->(+1,-1)`, sum = **`(0, -2)`**.
- `no_trigger` (`0`, `1`, `missing`): **0 pts** in ring.
- `missing/no_P` (only `Q`): **1 pt** `(36,-35)->(+1,-1)` (identical to `1/main`'s NE ray).
- `missing/no_Q` (only `P`): **1 pt** `(-27,-35)->(-1,-1)` (identical to `0/main`'s NW ray).
- Full-plane diff vs `no_trigger` at frame 128: for all main/invalid/no_P/no_Q cases, `state(case, 128) - state(no_trigger, 128)` is **exact equality** to `ring128` (and `no_trigger - case` is empty), confirming zero reception-debris contamination of the ring (reception debris has already escaped past `d >= 87`).

### (3) Frame 264 occupancy of `(40, 40)` and `(-43, -43)` & earliest causal collisions
- `no_test` (`0`, `1`, `missing`): `(40,40)=0, (-43,-43)=0` (test particle absent).
- All cases with `c208 = 01` and test present (`0/main`, `0/no_trigger`, `0/no_turn`, `1/replace_01`, `missing/main`, `missing/replace_01`, `missing/cut_away`, `0/replace_11`, `1/replace_11`): **`(40,40)=1, (-43,-43)=0`** (test particle passes freely through empty `A` site).
- All cases with `c208 in {10, 11}` and test present (`1/main`, `1/no_trigger`, `1/no_turn`, `0/replace_10`, `missing/replace_10`, `missing/no_trigger`, `missing/no_turn`, `missing/no_P`, `missing/no_Q`, `missing/shift_turn`, `missing/cut_return`, `both/invalid`): **`(40,40)=0, (-43,-43)=1`** (test particle reflects off `A` at `t=222`, block `[(-2,-2),(-1,-2),(-1,-1)]`).

Causal collision chain:
- `0/main`: signal `(31,29)` destroys `A` at `t=29..34`; `P` bounces off `B` at `t=92`; `Q` flies SW freely; test passes freely to `(40,40)`.
- `1/main`: signal `(31,25)` destroys `B` at `t=21..22`; `Q` bounces off `A` at `t=94` to NE `(36,-35)` at `t=128` (4 steps ahead of `turn`, so misses `turn`!); `P` flies SE freely; test bounces off `A` at `t=222` to `(-43,-43)`.
- `missing/main`: no reception hit; `P` hits `B` (`t=92`) and `Q` hits `A` (`t=94`) AND their reflections collide with each other (`t=92..100`, 5 block-hits), delaying the NE ray onto `(32,-31)` at `t=128`; that delayed NE ray collides with `turn` `(51,-31)` at `t=137` (`[(41,-40),(42,-40)]`), generating `return=(35,-34)` and `away=(48,-34)` at `t=144`; `return` flies SW and destroys `A` at `t=177..182` (`11 -> 01`), allowing `test` to pass to `(40,40)`.
- `missing/shift_turn`: `turn` at `(177,97)` still collides with the NE ray 1 step earlier (`t=136` at `[(40,-39),(41,-39)]`), sending a shifted return particle that hits `A` at `t=174` (`[(2,-2),(2,-1),(3,-2)]`) and merely reflects off `A` without destroying it -> center stays `11`.

### (4) Input Confounding & Alternative Explanations
1. **Severe confounding of `both/invalid` with `signal = 1`**: `(31,25)` dissolves `B` first (`t=21..22`), and debris from `B` collides with `(31,29)` at `t=23..24`, deflecting it so it bounces harmlessly off `A` at `t=30`. Result: `both/invalid` produces `10` at frame 64, `(+2,0)` at frame 128, `10` at 208/264, and `(-43,-43)=1` at frame 264 — **100% indistinguishable from `1/main` on every local/ring/test observable**.
2. **Confounding of `missing` failure modes with `signal = 1` at frame 264**: Because `test` only probes `A`, any failure of the `11 -> 01` pathway (`no_trigger`, `no_P`, `no_Q`, `no_turn`, `shift_turn`, `cut_return`) leaves center `11` and yields `(-43,-43)=1`, identical to `1/main` at frame 264 (though distinguishable from `1/main` at frame 128 via ring count / displacement sum / center `B`).
3. **Collapse of `missing/main` into `0/main` at frames 208 & 264**: By design (fallback/action), `missing/main` converts `11 -> 01` and outputs `(40,40)=1`, identical to `0/main` on both center and test readout (only distinguishable in the far field or at frame 128).
4. **Alternative interpretation**: Mechanistically, this is a pre-scheduled, timing-critical ballistic AND-gated eraser (`P` + `Q` + `A` + `B` + `turn` exact to `< 2` cells). Global reversibility means `A` is not erased from the world; its particles scatter into the far field at `t=177..182` (distinct from `0/main`'s `t=29..34` scattering).
