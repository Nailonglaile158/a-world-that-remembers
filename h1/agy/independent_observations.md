# Independent Observations (Pre-Comparison)

Recorded strictly from independent runs of `sim.py`, `analyze_physics.py`, and `verify_generalization.py` before reading any files in `../seventh/`.

1. **Rule & Conservation**: All 16 2×2 Margolus BBM patterns passed unit tests in both phases (0 and 1) on positive and negative coordinates. Across all 69 runs (64 six-round trajectories + 5 controls), total particle count is conserved at every step and same-phase single-step reversal restores the exact prior state at every step.
2. **64 Six-Round Trajectories (`((A|B) X Y R)^6`, interval=128)**:
   - 1,536/1,536 inputs arrive intact at `t = 128j` with 0 missing points and 0 unexpected particles in `[-24,-6]×[-30,-4]`.
   - 768/768 reads at `t = 128j + 48` on `(34, -39)` match exact deterministic decoding:
     - After `A`: `X -> 1`, `Y -> 0` (192/192 each).
     - After `B`: `X -> 0`, `Y -> 1` (192/192 each).
   - Three unique period-4 local states appear in `[-7,7]^2`:
     - `S = {(0,-3),(1,-3),(0,0),(1,0)}`
     - `S_A = {(1,-4),(1,-3),(4,-4),(4,-3)}`
     - `S_B = {(-3,0),(-3,1),(0,0),(0,1)}`
   - `X` and `Y` leave the local state unchanged; `R` restores `S_A -> S` and `S_B -> S`.
3. **Controls**:
   - `XY` on `S`: reads `(0, 0)`, local stays `S`.
   - `AYX`: reads `(Y=0, X=1)`, local stays `S_A`.
   - `BYX`: reads `(Y=1, X=0)`, local stays `S_B`.
   - `AAA`: `j=0, 1` arrive intact (`S -> S_A -> S_A`), `j=2` fails (first collision at `t=209`, 3/4 points missing at `t=256`, local core destroyed to empty at `t=384`).
   - `BBB`: `j=0, 1` arrive intact (`S -> S_B -> S_B`), `j=2` fails (first collision at `t=203`, 3/4 points missing at `t=256`, local core destroyed to empty at `t=384`).
4. **Physical Mechanism & Extra Counterexamples**:
   - The 10 valid-protocol transitions `(S,A), (S,B), (S,X), (S,Y), (S_A,X), (S_A,Y), (S_A,R), (S_B,X), (S_B,Y), (S_B,R)` emit ONLY ballistic particles with velocities in `{(+1,+1), (+1,-1), (-1,+1)}` (zero `(-1,-1)` backscatter). Minimum clearance to future incoming packets is `>= 9` cells; inter-input ray separation is `>= 93`; intra-transition ray separation is `>= 2` for all `t >= 128`.
   - Three out-of-protocol transitions emit NW `(-1,-1)` backscatter into the incoming lane: `(S_A, A)`, `(S_B, B)`, and `(S, R)`.
   - Consequently, `AAX` (`t=209`), `AAR` (`t=208`), `BBY` (`t=203`), `BBR` (`t=203`), `RA` (`t=80`), `RB` (`t=78`), `RR` (`t=77`), `ARRA` (`t=336`), `BRRB` (`t=334`) all break incoming packets.
   - `(S_A, B) -> S_A` and `(S_B, A) -> S_B` emit only SE `(+1,+1)` particles (non-overwriting without reset).
