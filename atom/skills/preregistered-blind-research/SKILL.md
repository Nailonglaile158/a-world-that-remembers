---
name: preregistered-blind-research
description: End-to-end methodology for high-rigor, multi-agent computational and theoretical research using preregistered contracts, multi-gate execution, non-asymptotic statistics, red-team boundary discovery, and physically isolated zero-diff blind audits. Distilled from 54 rounds and 39 consecutive zero-diff blind audits in A World That Remembers.
---

# Preregistered & Blind-Audited Multi-Agent Research

Use this skill when running original simulation, algorithmic, or computational-physics research where results must withstand hostile peer review and independent reproduction—eliminating p-hacking, silent goalpost-moving, implementation bugs, and self-grading bias.

## 1. Core Architecture: Separation of Powers

Never let one agent design the hypothesis, write the simulator, tune the thresholds, and grade the final pass/fail verdict. Split responsibilities cleanly:

| Role | Responsibility | Hard Boundary |
| --- | --- | --- |
| **Project Lead (Human)** | Sets non-negotiable axioms, approves gate transitions, owns go/no-go and git/release authority. | Never bypassed on irreversible actions, budget overruns, or scope changes. |
| **Coordinator** | Synthesizes cross-round strategy, audits disk receipts independently, writes unambiguous handoff prompts, blocks premature claims. | Never trusts prose summaries without running read-only verification scripts on disk. |
| **Contract & Statistics Architect** | Writes frozen preregistration contracts (`DESIGN_AND_PREREG_FINAL.md`) and static verification scripts (`plan.py`) with exact power, seed-band isolation, and budgets. | Never runs formal RNG streams or edits contracts after signing. |
| **Builder & Executor** | Implements production & independent slow-reference (`oracle`) engines, runs Gate 1–3 matrices, produces read-only `verify.sh`, and stages clean blind packages. | Stops strictly at every gate; never runs external audits or alters signed contracts. |
| **Isolated Blind Auditor** | Operates inside a physically separate sandbox directory (`*_blind_sandbox/`) with zero access to the main repository, production code, or internal scores. | Reimplements the specification from scratch and seals independent outputs before host-side comparison. |

## 2. Lock Non-Negotiable Axioms First

Before any optimization or candidate search, write down the project's **inviolable axioms** (e.g., zero absolute coordinates, zero global clock, fixed local state/radius, strictly open boundaries, uniform noise).
- Any candidate that improves metrics by weakening an axiom is immediately disqualified.
- Always pair every positive experiment with **negative controls** (stripped mechanisms that should fail) and **red-team boundary searches** (explicit adversarial cases where the system *does* fail). Publish failure boundaries alongside victories.

## 3. Three-Gate Execution Pipeline

Never jump straight to a massive confirmatory run. Progress strictly through three signed gates:

1. **Gate 1 — Mechanism, Determinism, Regression & Boundaries**
   - Run full deterministic unit checks, invariant checks, historical baseline regression (zero-diff against frozen v1.0 receipts), and exact replay of all known red-team failure boundaries using the actual competition binary and an independent slow reference (`oracle`).
   - Do not consume formal confirmatory seed bands during Gate 1.
2. **Gate 2 — Small-Sample Screening & Budget Calibration (Stage 1)**
   - Run a small-sample slice on a dedicated Stage 1 seed band (`t=1`).
   - Verify structural integrity (zero missing trajectories, zero truncation, zero safety-cap hits, conservation laws), negative-control hard gates, screening floors, and real hardware throughput to project Stage 2 wall time against hard stop limits (e.g., 100/115/120 min).
   - **Hard Stop**: Executor must pause at Gate 2 until Coordinator runs `verify.sh` and Project Lead gives written authorization for Stage 2.
3. **Gate 3 — Full Confirmatory Run + Isolated Blind Audit (Stage 2)**
   - Run the full preregistered matrix on a fresh, non-overlapping Stage 2 seed band (`t=2`).
   - Even if all internal confirmatory gates pass (e.g., `47/47`), status remains **"Internal PASS, Pending External Blind Audit"** until the Isolated Blind Auditor achieves **0 diffs** across all frozen audit cases.

## 4. Preregistration, Statistics & Honoring Non-Promotion

- **Deterministic Seed-Band Isolation**: Encode `(round, stage, task_group, width, env_index)` into non-overlapping integer seed bands with static zero-carry and zero-overlap verification against every historical band. Exploration data and Stage 1 data are **never** merged into Stage 2 inference.
- **Avoid Degenerate Bootstrap Traps**: When strong systems hit ceiling caps (`K = KCAP`), variance collapses to zero and naive bootstraps produce fake certainty. Prefer exact finite-sample, non-asymptotic bounds (e.g., fixed-betting mixed-product bounds for bounded means, exact Clopper–Pearson binomial tails, exact Fisher one-sided tails) evaluated in exact rational arithmetic.
- **Honor Misses Without Moving Goalposts**: Under an intersection-union test (IUT), failing even `1` of `47` preregistered gates means **non-promotion** (retain the frozen baseline). Never substitute a secondary sensitivity metric (like bootstrap) to override a failed primary gate. If a miss is caused by low statistical power on a narrow slice, close the round honestly, seal its audit, and launch a **brand-new independent preregistered round** on a fresh seed band with adequate sample size—without lowering thresholds.

## 5. Blind Tables & Single-Shot Unblinding

- Generate per-stage independent random salts and anonymous task-ID mappings **before** drawing formal events; write the SHA-256 commitment (`custody/s{1,2}.commit`) to disk first.
- Compute both comparison directions and all auxiliary controls anonymously.
- **Ban Labeled Caching**: Construct every blind table row independently; never cache labeled tail/result dictionaries across rows (which can cause duplicate anonymous IDs on constant rows). Run an automated pre-unblind bijection audit verifying `1-to-1` uniqueness, exact row count, fixed order, and cache-free recomputation before unblinding.
- Lock raw shards (`raw.sha256`), structural checks, exception tables, and blind tables (`blind.sha256`) **before** verifying the commitment and executing a single atomic unblind (`opened.json`). Disclose honestly if custody is same-machine process-isolated rather than third-party.

## 6. Physically Isolated Zero-Diff Blind Audits

To prove that results reflect the written mathematical specification—not hidden code artifacts—run an independent blind audit on a deterministic, pre-selected subset of formal cases (e.g., 68 cases covering every task, width, and arm):

1. **Streaming Host Truth**: During the formal run, stream-compute per-event compact ASCII JSON + LF SHA-256 trajectory digests, every edge hash, final board raw bytes, and stop metadata into a host-only directory (`agy*_host/`). Never copy this into the sandbox.
2. **Minimal 5-File Blind Package**: Stage only five self-contained files into a physically separate sandbox directory:
   - `SPEC.md`: Complete, self-contained mathematical rules, wiring, RNG, floating-point rules, and scoring.
   - `FORMAT.md`: Exact byte-level and JSON serialization schema.
   - `cases.json`: Frozen deterministic case inputs (no answers, no expected stop points).
   - `verify_blind.py`: Format-only structural validator (cannot probe answers).
   - `BLIND_MANIFEST.sha256`: Input checksums.
3. **Leakage Scan**: Automatically scan the sandbox for main-repo paths, source code, internal reports, hidden files, symlinks, comments, or truth-hash overlap before handoff.
4. **Independent Reimplementation & Comparison**: The blind auditor implements the simulator from scratch (e.g., C99 with `-fno-fast-math -ffp-contract=off`), seals `return.json` + `RETURN_MANIFEST.sha256`, and only then does the Coordinator compare every event count, trajectory SHA-256, edge hash, stop counter, and final board byte array offline. **Any single-bit difference blocks acceptance.**

## 7. Disk-First Handover & Reproducible Archival

- **No Screenshot Reliance**: Every agent writes a structured handover file (`NEXT_FOR_GEMINI.md` or `HANDOVER.md`) on disk with exact tables, failure disclosures, SHA-256 hashes, and a one-line read-only verification command (`/bin/sh verify.sh`).
- **One-Command Read-Only Verification**: Maintain a `verify.sh` that never spawns compute pools or re-opens keys, and checks the full tree `SHA256SUMS.txt`, structural integrity, exact statistics, negative controls, budgets, and isolation receipts with exit code `0`.
- **Clean Git Archival**: Track contracts, source code, analysis/verification scripts, CSV/JSON summaries, reports, `SHA256SUMS.txt`, and blind-audit receipts in Git; exclude massive raw binary shards (`*.bin` > 50 MiB), compiled binaries, and private custody keys via `.gitignore` (preserving their cryptographic hashes in committed manifests).
