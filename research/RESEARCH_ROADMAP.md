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
| N6 | **Availability v2**: returning players (gain, not just loss); impact from on-court plus-minus (stints from substitutions) instead of Game Score; home and away loss as separate inputs | E009 is a crude first version and gains 0.005 in recent years | next |
| N7 | Playoff-specific handling | Playoff log loss 0.655 | queued (n = 250, low power) |
| N8 | Longer training window for early folds (window = max(730 d, 2 seasons)) | 2022-23 trains on one season | queued |

## ATP (champion: production replica)

| # | Hypothesis | Why | Status |
|---|---|---|---|
| A1 | Weighted Elo | Margin signal | done (E003, borderline reject: −0.00044, upper CI +0.00001, 9/10 years) |
| A2 | ESPN regime robustness | 2026 has no rank/serve/BP | done (E004, rejected; arm D −0.0020 [−0.0043, +0.0003], 2/2 years) |
| A2b | **D + WElo under the regime, and more simulated years (2022, 2023)** | E004 D, E003 ATP both near the bar | next |
| A3 | Recalibration | Slope 0.91 | done (E006, rejected) |
| A4 | Level-specific terms (250 vs Slam), qualifier/cold-start handling | 250-level 0.651; cold start excluded from eval | queued |
| A5 | Gradient boosting | Interactions | done (E010, rejected: +0.005) |

## WTA (champion: E003 WElo)

| # | Hypothesis | Why | Status |
|---|---|---|---|
| W1 | Dedupe 2022 rows | Data defect | done (E002, E007: −0.0004 both times, CI spans 0; **data-fix proposal for the user**) |
| W2 | Weighted Elo | Margin signal | done (E003, **promoted**) |
| W3 | Recalibration | Slope 0.90 | done (E006, rejected) |
| W5 | Level-aware K (125/`E` vs `G`), WElo exponent on the game share | `E` level 0.645 | next |
| W6 | Gradient boosting | — | deprioritised (ATP result E010) |

## Cross-sport / infrastructure

- The prospective archive (`data/odds_archive.db`) is the only clean confirmation set. Nothing can be confirmed
  against the market until it holds ≥ 200 settled paper bets with near closes.
- **Holdout plan:** read each promoted champion (WTA WElo, NBA availability) once on 2026, in a single logged access,
  once the follow-ups (W5, N6) settle. Every read is logged in `HOLDOUT_LOG.md`.
- **Proposals for the user** (production stays frozen until approved):
  1. WTA duplicate-row data fix.
  2. NBA availability input (needs live participation data: ESPN player box from 2026-04).
  3. WTA WElo.
  4. An ATP regime-aware model for ESPN rows (after A2b).
