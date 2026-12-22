# Stage 2 Round 2 — Blind Observations & Conclusions (Stage 1 — Pre-Comparison)

Recorded strictly from `h1/stage2/round2/REVIEW.md` and `h1/stage2/round2/cases.csv` using independent script `blind_sim.py`, BEFORE opening `experiment.py`, `results.csv`, `events.csv`, `frames.csv`, `DESIGN.md`, or `README.md`.

## 1. Mechanical Verification
- Exhaustive 16-pattern unit test across both phases (`p = 0, 1`) and positive/negative block coordinates: **PASS (288/288 block-cases)**.
- Full blind simulation of all **562** cases (`1,352` slots, `219,120` steps, `20,114` full-plane snapshots):
  - Particle count conservation at every step: **PASS (100%)**.
  - Same-phase single-step reversibility at every step: **PASS (100%)**.
- Saved outputs:
  - `h1/agy/stage2_round2/blind_slots.csv` (all 1,352 slots)
  - `h1/agy/stage2_round2/blind_frames.csv` (all 20,114 required full-plane snapshots)

## 2. Blind Findings by Group

### A. Single-Slot Timing/Phase Sweep on Stationary 2×2 Square `M = {(0,1),(0,2),(1,1),(1,2)}` vs Oscillator `S = {(0,-3),(1,-3),(0,0),(1,0)}`
- **Preservation of `M` vs `S`**:
  - On `M` (`c0061..c0121` + no-probe `c0245`, `n = 62`): **`62/62` (`100%`) preserve `M` intact** at frames 112, 116, 120 (`local112 == local116 == local120 == M`). Because `M` is a period-1 still life (`0011`/`1100` in phase 0; `0101`/`1010` in phase 1), it never shatters under any of the 61 tested diagonal offsets!
  - On `S` (`c0183..c0243`, `n = 61`): **`27/61` (`44.3%`) destroy `S` completely** (`end_loc = empty`), because `S` is a period-4 oscillator that shatters on misaligned phase hits.
- **Even-offset read window (`x` even, SE-moving probes)**:
  - On `M` (`31` even probes `-18,-16 .. -78,-76`): **`26/31`** read `1` (covering a 50-step contiguous even arrival span `-24,-22 .. -74,-72`, double the valid even-phase span of `S`'s `13/31`!), `5/31` fall outside the `[64, 112]` window (`?`), `0` inverted reads.
  - On `empty` with `M`-ports (`31` even probes): **`26/31`** read `0`, `5/31` give `?`, `0` inverted reads.
- **Odd-offset silent inverted misreads (`x` odd, NW-moving probes!)**:
  - Odd `(x, y)` at `t = 0` moves **NW `(-1, -1)`** (reversed direction!).
  - On `empty` (`M`-ports): `12` odd-offset cases (`c0037..c0059`, starts `(23,25)..(45,47)`) fly NW straight into `ports1`, producing **silent inverted misreads `0 -> 1`**!
  - On `M`: `11` odd-offset cases (`c0100..c0120`, starts `(25,27)..(45,47)`) hit the back of `M` and reflect SE into `ports0`, producing **silent inverted misreads `1 -> 0`** (while leaving `M` intact)!
  - Similarly on `S`-ports: `13` inverted `0 -> 1` reads on `empty` (`c0157..c0181`), and `6` inverted `1 -> 0` reads on `S` (`c0222..c0242`, while the other odd hits shatter `S`).

### B. Multi-Slot Continuous Reads (`slots = 2, 3, 16`, `gap = 192`, `M`-ports)
- On `empty`:
  - `slots = 2` (`n = 25`): `25/25` read `00`, `end_loc = empty`.
  - `slots = 3` (`n = 125`): `125/125` read `000`, `end_loc = empty`.
  - `slots = 16` (`n = 8`): `8/8` read `0000000000000000`, `end_loc = empty`.
- **On `M` (CRITICAL FAILURE ON EVERY ODD SLOT `j = 1, 3, 5, ...`!)**:
  - `slots = 2` (`n = 25`): **`25/25` read `1?`** (every slot 1 fails!), `end_loc = M`.
  - `slots = 3` (`n = 125`): **`125/125` read `1?1`** (every slot 1 fails, slot 2 recovers!), `end_loc = M`.
  - `slots = 16` (`n = 8`): **`8/8` read `1?1?1?1?1?1?1?1?`** (every odd slot fails, every even slot succeeds!), `end_loc = M`.
- **Mechanism (traced on `c0247`)**: Because `M` reflects an incoming SE probe (`x - y = -2`) straight back NW along the **exact same incoming diagonal `x - y = -2`**, the reflected slot-0 probe collides head-on with the incoming slot-1 probe at **`t = 139`, phase 1, block `(-97, -95)`, pts `[(-97,-95), (-96,-94)]`** (`1001 -> 0110`), scattering BOTH particles 90° out of the diagonal into NE/SW! Slot 1 never reaches `M` (`?`), AND because slot 0's reflected particle was also scattered out of the way, the lane is cleared for slot 2 to succeed (`1`), which then annihilates slot 3 (`?`), etc.
