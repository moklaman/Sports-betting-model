# Research roadmap

Ordered by expected value (weakness size × feasibility with free, already-held data). Tracks are kept separate per
sport. Status: `next`, `queued`, `blocked (reason)`, `done (Exxx)`.

## NBA

| # | Hypothesis | Why (evidence) | Status |
|---|---|---|---|
| N1 | Stronger L2 | 2022-23 small-sample variance | done (E001, rejected) |
| N2 | Shrink toward Elo: the model learns a residual over `logit(p_elo)` (offset) with strong L2 | Raw Elo beats the fit in 2022-23 and early season | next |
| N3 | Calibration: temperature fitted on an inner walk-forward split | Calibration slope 0.95 | queued |
| N4 | Player availability from play-by-play: who played in each team's previous game (pre-game knowable), weighted by player impact | The largest missing factor (no historical injury data); the raw play-by-play holds player events | queued (large; build a derived player table first) |
| N5 | Elo `CARRY` / `K` / `HCA` grid | Elo constants were never validated on walk-forward | queued |
| N6 | Playoff-specific handling | Playoff log loss 0.655 | queued (n = 250, low power) |

## ATP

| # | Hypothesis | Why | Status |
|---|---|---|---|
| A1 | Weighted Elo | Margin signal | done (E003, borderline reject) |
| A2 | **2026 regime robustness**: when rank/serve/BP are missing (all ESPN 2026 rows), use a model trained without those inputs rather than neutral fills | The holdout regime has none of these inputs; production fills them neutrally | next |
| A3 | Calibration (temperature, inner split) | Slope 0.91 | next |
| A4 | Level-specific terms (250 vs Slam), qualifiers/cold start | 250-level 0.651 | queued |
| A5 | GBM (HistGradientBoosting) on the same inputs | Interactions (best-of × gap, surface × style) | queued |

## WTA

| # | Hypothesis | Why | Status |
|---|---|---|---|
| W1 | Dedupe 2022 rows | Data defect | done (E002, rejected as a model change; **data-fix proposal for the user**) |
| W2 | Weighted Elo | Margin signal | done (E003, **promoted**) |
| W3 | Calibration (temperature) | Slope 0.90 after WElo | next |
| W4 | WElo + dedupe combined; WElo weight exponent | Follow-ups to W1/W2 | queued |
| W5 | Level-aware K (125/E vs G) | `E` level 0.645 | queued |

## Cross-sport / infrastructure

- The prospective archive (`data/odds_archive.db`) is the only clean confirmation set. Nothing can be confirmed
  against the market until it holds ≥ 200 settled paper bets with near closes.
- Holdout: no access yet. The first candidate to pass development (WTA WElo) may be read once after its calibration
  follow-up, so the holdout is not spent on a model about to change.
