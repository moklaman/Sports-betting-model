# Research log

Newest entries at the bottom. Each entry: what was tested, why, the result and the decision. Numbers are development
walk-forward unless marked; evidence classes as in CLAUDE.md.

## S1 (2026-12-04): set-up, baselines and first cycles

**Set-up.**
- Data inventory: `DATA_INVENTORY.md`.
- Pre-registered protocol: `PROTOCOL.md`, written before any result.
- Harness in `research/lib/`: frames with input-hash manifests, monthly walk-forward with per-year checkpoints,
  paired month-block bootstrap, promotion rule, market-value stacking test, and a programmatic auditor.
- The auditor runs a prefix-invariance leakage test: it rebuilds features on truncated history and requires earlier
  rows to be identical. The `auditor` sub-agent type is not available in this environment, so the audit is a separate
  program that reads only saved artifacts.

**Data finding.** `data/processed/tennis/wta_matches.csv` holds 481 matches twice, with p1/p2 swapped and a different
`order_key`. They are concentrated in Jan–Mar 2022 (AO, Indian Wells, Dubai, Doha, Guadalajara, Monterrey, Adelaide),
with 3 more later. Production Elo, fatigue and form count these matches twice. ATP has 7 repeated keys, mostly
legitimate Davis Cup repeats. The file was not changed.

**E000 baselines.** The production replica on the development folds is the initial champion in every sport. Audit:
PASS for all three, including prefix invariance.

| Sport | Dev log loss | Weakest areas found |
|---|---|---|
| NBA | 0.6250 | 2022-23 (one season of training data): raw Elo 0.6568 beats the model at 0.6710. Raw Elo is also better early in the season. Playoffs 0.655. The gap to the untimed close is 0.025 on market rows. |
| ATP | 0.6123 | 250-level events (0.651) and qualifier-heavy R128/R64 rows. Retirements 0.72 (unavoidable). Calibration slope 0.91 (over-confident). Gap to the close 0.024. |
| WTA | 0.6352 | Only Elo and fatigue inputs. Non-Slam events (`E`) 0.645. Players with 20–49 prior matches. Calibration slope 0.92. Gap to the close 0.031. |

No sport's stats model adds information to the untimed close (stacking test, CIs span 0).

**E001 NBA regularisation** (C ∈ {0.3, 0.1, 0.03, 0.01}, k = 4).
- Best was C = 0.03: Δ −0.00067, CI98.75 [−0.0019, +0.0005]. It was better in 3 of 4 years, with the gain almost
  entirely in 2022-23.
- **Rejected** (CI spans 0). The direction is consistent with the small-sample diagnosis. The real fix is probably a
  longer window or a prior, not C alone.

**E002 WTA dedupe** (in memory).
- Δ −0.00035, CI95 [−0.0013, +0.0007]. Better in 3 of 3 years.
- **Rejected as a model change** (CI spans 0). It remains a **data-correctness fix** that needs the user's approval,
  because research may not edit datasets.
- Auditor note: the dedupe changes 3 players' prior-match counts, which moves 3 rows out of the ≥ 5 filter. The
  auditor now accepts a declared dedupe only when each unmatched row is shown to be a removed copy or a row that is no
  longer eval-eligible.

**E003 weighted Elo (WElo).** The K update is scaled by the winner's game share; k = 2 per tour (replace, add).
- **WTA: promoted.** `welo_replace` Δ −0.00230, CI97.5 [−0.00336, −0.00126]. Better in 3/3 years (−0.0029, −0.0023,
  −0.0017). Brier −0.0010; ECE 0.0127 against 0.0102, within the +0.005 allowance. Audit PASS.
  - `welo_add` was only 0.0001 better and adds 2 parameters, so the parameter-neutral arm was promoted (§5.5; now
    codified in `cycle.py`).
  - No information added to the market (stacking Δ ≈ 0).
- **ATP: rejected, borderline.** Δ −0.00044, CI97.5 [−0.00089, +0.00001], better in 9 of 10 years. ATP already has
  serve, return and break-point inputs that carry part of the margin signal.
- Candidate for later: a WElo variant with a tuned weight exponent. It would be a new experiment counted against the
  same hypothesis family.

**Harness defects found and fixed during S1.** All were caught before any decision was recorded.
- A re-run of an experiment after a promotion compared it against the new champion. Comparators are now pinned in
  `spec.json` (`experiment.comparator`), and the affected run was restored and re-executed.
- The parsimony criterion was applied to a parameter-neutral arm. Complexity is now set per arm.
- Duplicate WTA `match_key`s broke the row ids. Ids are now `match_key|order_key`.
