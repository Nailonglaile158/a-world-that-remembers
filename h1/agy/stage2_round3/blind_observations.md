# Stage 2 Round 3 — Blind Observations & Conclusions (Stage 1 — Pre-Comparison)

Recorded strictly from `h1/stage2/round3/REVIEW.md` and `h1/stage2/round3/cases.csv` using independent script `blind_sim.py`, BEFORE opening `gates.py`, `experiment.py`, `results.csv`, `probes.csv`, `frames.csv`, `DESIGN.md`, or `README.md`.

## 1. Mechanical Verification
- Exhaustive 16-pattern unit test across both phases (`p = 0, 1`) and positive/negative block coordinates: **PASS (288/288 block-cases)**.
- Full blind simulation of all **237** cases (`132,720` steps, `4,029` snapshots):
  - Particle count conservation at every step (`0..559`): **PASS (100%)**.
  - Same-phase single-step reversibility at every step (`0..559`): **PASS (100%)**.
- Saved outputs:
  - `h1/agy/stage2_round3/blind_results.csv` (`id,n0,nend,code,actual`, reading `port=(-43,-99)` strictly in `t0=548, t1=544` column order)
  - `h1/agy/stage2_round3/blind_probes.csv` (`id,b436,p437,b460`)
  - `h1/agy/stage2_round3/blind_frames.csv` (17 snapshots per case = 4,029 rows)

## 2. Blind Structural Findings

### A. Truth Table & Missing-Input Semantics (`c0000..c0026`, 27 cases = `{0, 1, missing}^3`)
- All 27 cases share a 36-point fixed core structure. Three input lanes encode `1` by inserting a 2-particle active packet:
  - Lane A (`1`): `{(34,163), (159,419)}`
  - Lane B (`1`): `{(-158,-418), (52,62)}`
  - Lane C (`1`): `{(-140,131), (141,-130)}`
  - Encoding `0` inserts NO active particles into the gate; instead it parks 2 passive points at `x ∈ {400, 404, 408, 412, 416, 420}, y=0` to equalize `n0 = 42` across the 8 binary inputs.
  - Encoding `missing` omits both active and parked points (`n0 ∈ {40, 38, 36}`).
- **Binary majority (`{0, 1}^3`, 8 cases)**:
  - `000 (c0000), 001 (c0001), 010 (c0003), 100 (c0009)` -> `code=10`, `actual=0` (`b436="0,1 1,0"`, `p437=1`, `b460="-24,-24 -23,-23"`).
  - `011 (c0004), 101 (c0010), 110 (c0012), 111 (c0013)` -> `code=01`, `actual=1` (`b436` missing at least one of `0,1`/`1,0`, `p437=0`, `b460="-24,-24"`).
  - Exact 8/8 binary majority truth table!
- **Missing-lane semantic confounding (19 non-binary cases)**:
  - Because `0` and `missing` inject identical zero active particles into the circuit, every `missing` lane behaves identically to `0`:
    - `??? (c0026)` outputs `actual=0` (valid `0`, not `?`);
    - All 6 `0+1+?` ties (`c0005, c0007, c0011, c0015, c0019, c0021`) output `actual=0` (not `?`);
    - All 3 `1+?+?` cases (`c0017, c0023, c0025`) output `actual=0`.

### B. Single-Particle Removal Controls (`c0027..c0082`, 8 binary bases × 7 removals = 56 cases)
- Across all 8 binary bases, removing `(-488,-544)` yields `code=00, actual=?` (proving `(-488,-544)` is the output carrier particle!).
- On `011 (c0004), 101 (c0010), 110 (c0012)`: 2 of the 6 other removals flip `actual` from `1` to `0`, while 4 preserve `1` (and 1 gives `?`).
- On `000, 001, 010, 100`: all 6 other removals still give `0`. On `111`: all 6 other removals still give `1`.

### C. Single-Stray-Particle Perturbations (`c0083..c0236`, 77 cases on `000` + 77 cases on `111`)
- **Stark asymmetry**:
  - On `000` (`c0000` + 1 stray, 77 cases): **60/77** read `0`, **16/77** suffer **silent bit-flip `0 -> 1` (`code=01`)**, and **1/77** reads `?` (`code=00`) — **17/77 (22.1%) failure rate**!
  - On `111` (`c0013` + 1 stray, 77 cases): **77/77 (100%)** read `1` (`0/77` failures)!
- **Physical reason for asymmetry**: Output `0` relies on an active AND-coincidence (`b436="0,1 1,0"` -> `p437=1` -> `b460="-24,-24 -23,-23"` collision delaying the carrier from `t1=544` to `t0=548`), so any stray particle disrupting either internal beam or the `t=437..460` transfer defaults the carrier straight to `t1=544` (silent `0 -> 1` flip!). Conversely, `1` is the default no-collision path of the carrier, and in `111` both internal beams are already cleared (`b436=""`), so stray disruption near the convergence zone cannot spuriously create a synchronized `0,1 + 1,0` coincidence.
