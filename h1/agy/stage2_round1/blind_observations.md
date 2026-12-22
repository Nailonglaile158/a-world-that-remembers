# Stage 2 Round 1 — Blind Observations & Conclusions (Stage 1 — Pre-Comparison)

Recorded strictly from `h1/stage2/round1/REVIEW.md` and `h1/stage2/round1/cases.csv` using independent scripts `blind_sim.py` and `blind_analyze.py`, BEFORE opening `experiment.py`, `results.csv`, `frames.csv`, `summary.csv`, `DESIGN.md`, or `README.md`.

## 1. Mechanical Verification
- Exhaustive 16-pattern unit test across both phases (`p = 0, 1`) and positive/negative block coordinates: **PASS (288/288 block-cases)**.
- Full blind simulation of all **3,820** cases in `cases.csv` through frame 64 (`244,480` total steps):
  - Particle count conservation (`n0 == n64` at every step `0..63`): **PASS (100%)**.
  - Same-phase single-step reversibility at every step `0..63`: **PASS (100%)**.
- Saved outputs:
  - `h1/agy/stage2_round1/blind_results.csv` (all 3,820 cases: `id, centers, n0, n64, occ_pairs, read_chars, saved_chars, read_vote, saved_vote`)
  - `h1/agy/stage2_round1/blind_frames.csv` (all 3,820 cases: full-plane frame-64 occupied sets)

## 2. Structural Summary by Layout (Observed Blindly)

| Layout (`centers`) | Total | `(read_vote, saved_vote)` counts | Key Blind Findings |
|---|---:|---|---|
| `k=1`: `(0,0)` | 450 | `(0,0):194, (1,1):189, (?,0):40, (?,1):26, (1,0):1` | 66 baseline/probe-shift cases + 384 single-stray perimeter cases. Every non-nominal probe shift fails; `c00255` (`-30,-32` on `1`) gives silent mismatch `read=1, saved=0`; `c00399` (stray `(23,-24)` on `1`) shatters `OSC_1` before probe arrives, causing a silent `1 -> 0` bit-flip (`read=0, saved=0`)! |
| `k=3`, `D=16` | 2 | `(1,0):1, (?,1):1` | `c00450`, `c00451`: single stray breaks ≥2 centers simultaneously (vote fails). |
| `k=3`, `D=24` | 2 | `(1,0):1, (?,0):1` | `c00452`, `c00453`: single stray breaks ≥2 centers simultaneously (vote fails). |
| `k=3`, `D=32` | 1 | `(1,?):1` | `c00454`: single stray damages 2 centers (`read=11?`, `saved=1?0`). |
| `k=3`, `D=48` | 1 | `(1,?):1` | `c00455`: single stray damages 2 centers (`read=11?`, `saved=1?0`). |
| `k=3`, `D=64` | 1,682 | `(0,0):833, (1,1):833, (?,0):10, (?,1):6` | 2 clean baselines + 1,664 single-stray cases (19 with 1 center damaged, **0** with ≥2 centers damaged -> 100% majority recovery!) + 16 global probe-shift cases (all 16 fail `read_vote='?'`; 4 of 8 on truth `1` shatter all 3 centers to `saved='000'`). |
| `k=3`, `D=200` | 1,682 | `(0,0):833, (1,1):833, (?,0):10, (?,1):6` | Identical vote summary to `D=64`: 2 clean baselines + 1,664 single-stray cases (22 with 1 center damaged, **0** with ≥2 centers damaged -> 100% majority recovery!) + 16 global probe-shift cases (all 16 fail `read_vote='?'`; 4 of 8 on truth `1` shatter all 3 centers to `saved='000'`). |

## 3. Preliminary Blind Analytical Notes (Pre-Comparison)
1. **Light-cone bound for `D = 200` at `T = 64`**:
   - Per center `(cx, cy)`, observed cells at `t = 64` lie in `[cx-35, cx+32] × [cy-35, cy+32]`.
   - Under speed-of-light `1` cell/step in $L_\infty$, the backward light cone at `t = 0` lies inside `[cx-99, cx+96] × [cy-99, cy+96]`.
   - Two centers separated by `(D, 0)` or `(0, D)` have strictly disjoint backward light cones at `t = 0` iff `D - 99 > 96`, i.e., `D >= 196`. Hence `D = 200` mathematically guarantees that **no single stray particle anywhere in $\mathbb{Z}^2$ at `t = 0`** can affect more than one center's frame-64 observation.
   - At `D = 64`, backward light cones DO overlap (`[-35, 96]` along the axis), so `1664/1664` passing at `D = 64` only proves immunity for the 832 tested perimeter positions — NOT for all single-stray positions in $\mathbb{Z}^2$! (We will test whether a single stray particle at `D = 64` outside the tested 832 positions can break 2 centers!)
2. **Horizon & Cost Limitations**:
   - The light-cone separation `D >= 2T + 68` grows linearly with observation horizon `T` (so `D = 200` only protects up to `T = 64`; at longer `T`, debris from a shattered center can still travel into neighboring centers!).
   - Repetition factor `k = 3` multiplies particle count (`3×` probes + `3×` oscillators), spatial footprint (`D^2`), and does not protect against common-mode / global probe timing errors (all 16 global shifts fail at both `D=64` and `D=200`), nor against 2 simultaneous stray particles hitting 2 distinct centers.
   - Majority voting is strictly an external observer readout rule, not an in-CA error-correcting mechanism.
