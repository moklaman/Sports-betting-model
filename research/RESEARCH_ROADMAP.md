# Research roadmap

Ordered by expected value (weakness size × feasibility with free, already-held data). Tracks are kept separate per
sport. Status: `next`, `queued`, `deprioritised (reason)`, `done (Exxx, outcome)`.

## NBA (champion: E009 availability proxy)

| # | Hypothesis | Why (evidence) | Status |
|---|---|---|---|
| N1 | Stronger L2 | 2022-23 small-sample variance | done (E001, rejected) |
| N2 | Elo-offset logistic | Raw Elo beats the fit early | done (E005, rejected: helps early years, hurts 2025) |
| N3 | Recalibration | Slope 0.95 | done (E006, rejected) |
| N4 | Availability from play-by-play participation | No historical injury data | done (E009, **promoted**) |
| N5 | Elo K / carry-over | Never validated | done (E008, rejected: flat optimum) |
| N6a | Availability variants (top-5/10, split) | — | done (E013, rejected) |
| N6b | Availability v2: impact from on/off plus-minus (stints from substitutions) | Game Score ignores defence | done (E015, rejected: on/off too noisy) |
| N9a | Minutes-only availability (what the live ESPN box has) | Proposal P3 blocker | done (E021, not non-inferior: box stats needed) |
| N9b | Live box stats from cached ESPN summaries (full box line exists) | Proposal P3 blocker | done (E022, accepted: agreement r 0.997; holdout on ESPN-only games Δ −0.0062, consistent, not confirmed) |
| N10 | Line-move hypothesis (E016): an early snapshot moves toward the model by the close | E016 `HIST-untimed` +0.04–0.07 logit | queued (prospective archive only) |
| N7 | Playoff-specific handling | Playoff log loss 0.655 | queued (n = 250, low power) |
| N8 | Longer training window for early folds (window = max(730 d, 2 seasons)) | 2022-23 trains on one season | deprioritised (changes only the 2022-23 fold, so it cannot meet the ≥ 60%-of-years criterion) |

## ATP (champion: E020 WElo + newcomer, holdout not consistent)

| # | Hypothesis | Why | Status |
|---|---|---|---|
| A1 | Weighted Elo | Margin signal | done (E003, borderline reject: −0.00044, upper CI +0.00001, 9/10 years) |
| A2 | ESPN regime robustness | 2026 has no rank/serve/BP | done (E004, rejected; arm D −0.0020 [−0.0043, +0.0003], 2/2 years) |
| A2b | D + WElo under the regime, 4 simulated years | E004 D, E003 ATP both near the bar | done (E011, rejected on ECE only: −0.0025 [−0.0047, −0.0005]) |
| A2c | Regime replication of E011 DW on untouched years 2018–21 | E011 failed on ECE only | done (E014, not replicated: −0.0015 [−0.0034, +0.0002], 3/4 years) |
| A2d | Regime model without the stale serve inputs (DWS) | E011/E014 DW over-confident | done (E023, rejected: worse than DW in 7/8 years; serve inputs still informative) |
| A6 | Newcomer offset + WElo | WTA E018 | done (E020, **promoted** on dev −0.0005; holdout not consistent) |
| A7 | Live ATP rankings for ESPN-regime rows (ESPN rankings endpoint; not wired) | `log_rank_ratio` is the strongest ATP input (standardised coef +0.37 vs Elo +0.31, 2021-22 fit); its absence costs 0.004–0.011 | **needs user approval** (new external collection); listed in proposal P4 |
| A3 | Recalibration | Slope 0.91 | done (E006, rejected) |
| A4 | Level-specific terms (250 vs Slam), qualifier/cold-start handling | 250-level 0.651; cold start excluded from eval | queued |
| A5 | Gradient boosting | Interactions | done (E010, rejected: +0.005) |

## WTA (champion: E018 WElo + newcomer offset)

| # | Hypothesis | Why | Status |
|---|---|---|---|
| W1 | Dedupe 2022 rows | Data defect | done (E002, E007: −0.0004 both times, CI spans 0; **data-fix proposal for the user**) |
| W2 | Weighted Elo | Margin signal | done (E003, **promoted**) |
| W3 | Recalibration | Slope 0.90 | done (E006, rejected) |
| W5 | WElo exponent / K scale; K-only control | `E` level 0.645 | done (E012, rejected; the control confirms margin, not K) |
| W7 | Serve/return proxy from set scores (games won on serve are unobservable; use tiebreak and set-margin patterns) | WTA has no serve stats | queued |
| W8 | Newcomer starting rating | Cold-start players are over-rated at 1500 | done (E017 invalid design; E018 **promoted**, holdout confirmed; E019 grid: optimum 150–200) |
| W9 | Tournament-level-weighted K (125/ITF-level results count less) | `E` level 0.645 | queued |
| W10 | Fitness inside the model (retirement; confidence after a layoff) | E024: the live layer helps WTA | done (E025: passed model-only, not adopted: no better than champion + live layer; amendment A1) |
| W11 | Games-played fatigue proxy (WTA has no minutes) | — | deprioritised: ATP `minutes7_diff` carries almost no weight (standardised coef −0.02) |
| W6 | Gradient boosting | — | deprioritised (ATP result E010) |

## Cross-sport / infrastructure

- **E024:** the live tennis fitness layer (`tennis/fitness.py`) is validated for WTA (−0.0013) and neutral for ATP; the market close already prices it.

- The prospective archive (`data/odds_archive.db`) is the only clean confirmation set. Nothing can be confirmed
  against the market until it holds ≥ 200 settled paper bets with near closes.
- **Holdout (4 reads):** WTA WElo confirmed; WTA WElo + newcomer confirmed; NBA availability consistent, not
  confirmed; ATP E020 not consistent (`HOLDOUT_LOG.md`). None may be read again. A new candidate gets its own single read.
- **Proposals for the user:** `reports/proposals/2026-12-04_research_s1_model_inputs.md` (P1 WTA WElo +
  newcomer offset; P2 WTA data fix; P3 NBA availability, live path validated (E022); P4 ATP regime, did not pass). Production stays frozen until
  the user approves.
