# Training audit (2026-12-03)

## How models are "trained" in this system

- No fitted model is saved to disk. Production refits on the fly at prediction time:
  - `nba/predict.slate` and `tennis/predict.slate`: last 24 months (`shared.recency.WINDOW_DAYS = 730`), unweighted.
  - `tennis/predict.residual_live`: the market-residual model.
- There are therefore no model files to version. A model's identity is code + data + date.
- The simulation records `model_version = <sport>-oos-<run date>|<model>`.
- Every historical prediction below comes from a **monthly walk-forward refit**:
  - fit on the 24 months before the month starts;
  - predict that month;
  - checked by `shared.leakage.assert_walk_forward` on every fold.

## Status by sport

| | NBA | ATP | WTA |
|---|---|---|---|
| Training complete? | **Yes** (stats logistic; market-residual now trainable on ESPN odds) | **Yes** (stats logistic + market-residual on the sharp close) | **Yes** (stats logistic + market-residual) |
| Results data | play-by-play box totals 2020-21 → 2025-26 + ESPN 2026 | TML 2000 → Jan 2026 + ESPN 2026 (AO 2026 restored) | ESPN 2021 → Nov 2026 |
| OOS prediction window | 2024-01 → 2026-12 | 2024-07 → 2026-11 | 2024-07 → 2026-12 |
| OOS rows (with market) | 3,794 (3,792) | 6,346 + AO fix (rerun) | 10,391 (5,528 with odds) |
| Features | 14: Elo diff, net rating diff, rest, B2B, 3-in-4, early season, playoffs, travel, timezone, altitude (+ × B2B), form | 16: overall + surface Elo, Markov serve/return p, rank ratio (TML era), rest, matches/minutes/sets in 14d/7d, surface switch/experience, Elo × Bo5, BP save/convert, lefty, form, layoff | the same pipeline. Serve/BP features are 0 (ESPN has no serve stats), so the model is effectively Elo + schedule + form. |
| Calibration | logistic; rolling Platt tested (see optimization_experiments.csv) | logistic | logistic |
| Leakage guards | sorted-by-time, forbidden post-game features, walk-forward, ESPN winner == model winner on every joined game (0 conflicts) | sorted, walk-forward, label balance (randomised p1/p2), tennis-data join integrity | same as ATP |
| Known limits | injury/roster engine never backtested (no historical injury snapshots); no sharp NBA odds | no 2026 ranks; ESPN-era rows lack serve stats | no serve stats at all; surface inferred from calendar for ESPN rows (flagged) |

## Configuration consistency

| Item | Value | Consistent across live + simulation? |
|---|---|---|
| Window | 730 days | yes |
| Training decay (`TRAIN_HALF_LIFE`) | off (ablation showed it hurts) | yes |
| Stats C | NBA 1.0, tennis 0.5 | yes |
| Residual L2 | 30 | yes |
| Blend weight `MODEL_WEIGHT` | NBA 0.25, tennis 0.35 | yes; **unchanged** by this work |
| `MIN_EV` | 2% | yes; **unchanged** |
| Staking | 1/4-Kelly → units (0.25u steps, cap 2u), WARN scale-down | yes; **unchanged** |

## Issues found

1. **ATP AO 2026 missing from training.** Fixed in `tennis/ingest.py`; see `tennis_historical_data_audit.md`.
2. **NBA production model never sees a market input.** No NBA odds history existed before this work. The ESPN odds now make an NBA residual model possible. It is evaluated in the simulation but **not deployed** (see `final_model_recommendation.md`).
3. **Single-book NBA periods make the production stale-line rule impossible.** A book's price cannot beat its own devigged probability, so production can only flag NBA bets in multi-book periods (Jan–Jun 2024 in this data).
