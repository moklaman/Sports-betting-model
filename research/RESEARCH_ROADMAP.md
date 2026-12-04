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
| N6b | **Availability v2**: impact from on/off plus-minus (stints from substitutions) instead of Game Score | Game Score ignores defence | next |
| N9 | Live path for availability from the ESPN player box (needed for any production use) | Proposal P3 blocker | queued (infrastructure) |
| N7 | Playoff-specific handling | Playoff log loss 0.655 | queued (n = 250, low power) |
| N8 | Longer training window for early folds (window = max(730 d, 2 seasons)) | 2022-23 trains on one season | queued |

## ATP (champion: production replica)

| # | Hypothesis | Why | Status |
|---|---|---|---|
| A1 | Weighted Elo | Margin signal | done (E003, borderline reject: −0.00044, upper CI +0.00001, 9/10 years) |
| A2 | ESPN regime robustness | 2026 has no rank/serve/BP | done (E004, rejected; arm D −0.0020 [−0.0043, +0.0003], 2/2 years) |
| A2b | D + WElo under the regime, 4 simulated years | E004 D, E003 ATP both near the bar | done (E011, rejected on ECE only: −0.0025 [−0.0047, −0.0005]) |
| A2c | Regime model with a calibration-neutral fit: train on masked training rows too (simulate the regime inside the training window), so the coefficients match ESPN inputs | E011 D/DW over-confident (0.93) | next |
| A3 | Recalibration | Slope 0.91 | done (E006, rejected) |
| A4 | Level-specific terms (250 vs Slam), qualifier/cold-start handling | 250-level 0.651; cold start excluded from eval | queued |
| A5 | Gradient boosting | Interactions | done (E010, rejected: +0.005) |

## WTA (champion: E003 WElo)

| # | Hypothesis | Why | Status |
|---|---|---|---|
| W1 | Dedupe 2022 rows | Data defect | done (E002, E007: −0.0004 both times, CI spans 0; **data-fix proposal for the user**) |
| W2 | Weighted Elo | Margin signal | done (E003, **promoted**) |
| W3 | Recalibration | Slope 0.90 | done (E006, rejected) |
| W5 | WElo exponent / K scale; K-only control | `E` level 0.645 | done (E012, rejected; the control confirms margin, not K) |
| W7 | Serve/return proxy from set scores (games won on serve are unobservable; use tiebreak and set-margin patterns) | WTA has no serve stats | queued |
| W6 | Gradient boosting | — | deprioritised (ATP result E010) |

## Cross-sport / infrastructure

- The prospective archive (`data/odds_archive.db`) is the only clean confirmation set. Nothing can be confirmed
  against the market until it holds ≥ 200 settled paper bets with near closes.
- **Holdout:** WTA WElo confirmed; NBA availability consistent, not confirmed (`HOLDOUT_LOG.md`). Neither may be
  read again. A new candidate gets its own single read.
- **Proposals for the user:** `reports/proposals/2026-12-04_research_s1_model_inputs.md` (P1 WTA WElo; P2 WTA data
  fix; P3 NBA availability, blocked on a live data path; P4 ATP regime, did not pass). Production stays frozen until
  the user approves.
