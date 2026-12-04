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

## S1 (continued): cycles E004–E010

**E004 ATP: simulated 2026 ESPN regime** (roadmap A2). Inputs ESPN cannot supply were blanked from 1 Jan of 2024 and
of 2025, and each year was predicted with monthly refits as production would.
- **The regime costs production 0.0109 log loss (2024) and 0.0036 (2025)**, and makes it under-confident (calibration
  slope 1.17 / 1.06). The cause: `log_rank_ratio` is filled as 0 (equal ranks), while the coefficients were learned
  with rank carrying signal.
- Challengers (k = 3):

  | Arm | What it does | Δ |
  |---|---|---|
  | B | drops all stats inputs | +0.0014: worse, because the stale serve/BP ratios still help |
  | C | B plus WElo | −0.0008 |
  | D | drops only rank and minutes | −0.0020, CI98.3 [−0.0043, +0.0003]; better in both years; slope back to 0.99 / 0.88 |

- **Rejected** (CI touches 0, only 2 simulated years). D is the leading candidate for a regime-aware production
  proposal. Next: D + WElo, and more simulated years.

**E005 NBA Elo-offset logistic** (λ ∈ {1, 10, 100, 1000}).
- Best was λ = 1000 (almost pure Elo plus intercept): Δ −0.0017 [−0.0046, +0.0007].
- It helps in 2022–24 and is worse in 2025 (+0.0017). **Rejected.**
- The other inputs matter more as the training window fills.

**E006 walk-forward recalibration** (all sports, k = 1 each).
- **Rejected everywhere:** NBA +0.0031, WTA +0.0004, ATP −0.0002 (4/10 years).
- Development slopes of 0.90–0.95 move toward 1 (WTA 0.96, ATP 0.97), yet log loss does not improve. The measured
  over-confidence is largely estimation noise in the slope. Do not retry simple temperature scaling.

**E007 WTA WElo + dedupe.** Δ −0.00038 [−0.0013, +0.0006], 3/3 years. **Rejected.**
- This is the same small, consistent effect as E002 (two independent confirmations of direction). It remains a
  data-correctness proposal.

**E008 NBA Elo constants** (K 15/25, carry-over 0.6/0.9). Best was carry-over 0.6: Δ −0.0004 [−0.0010, +0.0002].
**Rejected.** The production constants sit on a flat optimum.

**E009 NBA player availability: PROMOTED.**
- New derived table `research/lib/nba_players.py`: 165,481 player-games with participation and Game Score, from the
  raw play-by-play (read-only).
- Feature (`xbuild.nba_avail`), one chronological pass:
  - each team's top-8 rolling Game Score of its recent rotation, minus the same sum over players who appeared in its
    last game;
  - set to 0 at season start and at a regular → play-in/playoff switch, because teams rest starters in game 82
    (found in a pre-run diagnostic, fixed before any comparison).
- `miss1`: Δ −0.00282, CI97.5 [−0.00539, −0.00012]. Better in 3 of 4 years (2022 +0.0020; 2023 −0.0002;
  2024 −0.0050; 2025 −0.0050). Brier −0.0014; ECE 0.0109 against 0.0147. Audit PASS, including prefix invariance.
  `miss2` was nearly identical (−0.00267).
- On the untimed market rows the gap to the close narrows from 0.0245 to 0.0201. There is **no information beyond
  the market** (stacking Δ +0.0009): the close already prices availability.
- Before the run, a correlation of the feature with the Elo residual was checked on all seasons, including 2026, as
  a sanity check. It was not used to choose between the two pre-registered arms. This is recorded for transparency.

**E010 ATP gradient boosting.** Default +0.0110 and conservative +0.0054 (1/10 years better). **Rejected.**
HistGradientBoosting on 24-month windows (~5k rows) is far worse than the logistic. WTA (smaller data) is
deprioritised.

## S1 (continued): E012, E013 and the first holdout reads

**E012 WTA WElo variants and K control** (k = 4).
- No variant beats the champion. Best was share²: Δ −0.0004 [−0.0015, +0.0008]. **Rejected.**
- **Control result:** standard Elo with K × 0.6 (the average effective K of WElo) is about 0.002 *worse* than WElo, and
  matches the production replica. E003's gain is therefore margin information, not a smaller K.

**E013 NBA availability variants** (top-5, top-10, home/away split; k = 3).
- None beats top-8. Best was top-10: Δ +0.0001. **Rejected.**
- The promoted setting is not a knife-edge optimum. This was the second experiment on this feature family; forking
  paths are noted, and the holdout read is the check.

**Holdout reads** (`HOLDOUT_LOG.md`; one read per candidate; primary metric logged before predicting).
- **WTA WElo: confirmed.** All 2026 (n 4,049): Δ −0.0034, CI95 [−0.0043, −0.0025], better in 11/12 months.
- **NBA availability: consistent, not confirmed.** On play-by-play-covered Jan–Jun 2026 (n 799): Δ −0.0027,
  CI95 [−0.0087, +0.0058].
- Both models remain far behind the 2026 market: WTA 0.608 vs 0.581; NBA 0.601 vs 0.566 (single-book close).
- **Neither is a research breakthrough** (PROTOCOL §5): neither shows value against the market.
- Proposals for production are in `reports/proposals/2026-12-04_research_s1_model_inputs.md` (user approval
  required).

**E011 ATP ESPN-regime follow-up** (4 simulated years; k = 2).

| Arm | Pooled Δ | CI97.5 | By year |
|---|---|---|---|
| DW (D + WElo) | −0.00246 | [−0.0047, −0.0005] | 2022 −0.0057, 2023 +0.0003, 2024 −0.0027, 2025 −0.0019 |
| D | −0.00211 | [−0.0043, −0.0002] | — |

- DW's ΔBrier is −0.0010. **Rejected** on criterion 3b: ECE 0.0158 against an allowed 0.0153 (production 0.0103 +
  0.005).
- In the regime, production is *under*-confident (slope 1.12) and D/DW are *over*-confident (0.93), so log loss and
  ECE disagree.
- On the fresh years alone (2022–23), DW gives −0.0027 [−0.0067, +0.0004].
- The rule is applied as written. The finding is still useful for production. Neutral fills of the missing rank cost
  0.004–0.011 log loss, and a model without rank recovers about 0.002–0.0025 of that.
