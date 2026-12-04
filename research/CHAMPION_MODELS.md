# Experimental champions

These are **research** champions, chosen on development data (t < 2026-01-01) under `PROTOCOL.md` §5. They are not
production models. Production is frozen (`config/frozen_manifest.json`) and changes only with the user's approval of a
proposal in `reports/proposals/`. Machine-readable state: `research/champions.json`.

All numbers are development walk-forward (monthly refits, 24-month window) on `HIST-timed` results. Market columns
are `HIST-untimed` (no observation time) and cover a subset of rows.

| Sport | Champion | Since | Dev rows | Log loss | Brier | ECE | Cal. slope | Production replica (E000) | Market close on market rows (model / market) | Adds information to the market? |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | production replica (`E000_nba`) | S1 | 4,431 (2022-10 → 2025-12) | 0.6250 | 0.2181 | 0.0147 | 0.948 | same | 0.6133 / **0.5888** (n 3,116) | No: stacking Δ +0.0009 [−0.0007, +0.0030] |
| ATP | production replica (`E000_atp`) | S1 | 23,947 (2016 → 2025) | 0.6123 | 0.2127 | 0.0125 | 0.912 | same | 0.6184 / **0.5945** (n 4,558) | No: Δ −0.0007 [−0.0020, +0.0006] |
| WTA | **weighted Elo, parameter-neutral** (`E003_wta_welo` / `welo_replace`) | S1 | 9,955 (2023 → 2025) | 0.6329 | 0.2214 | 0.0127 | 0.904 | 0.6352 (Δ −0.0023, CI97.5 [−0.0034, −0.0013], 3/3 years) | 0.6282 / **0.5995** (n 4,493) | No: Δ +0.00001 [−0.0008, +0.0009] |

## Champion definitions

- **NBA**: `nba.features.FEATURES` (14), logistic C = 1.0, 24-month window, monthly refit (identical to production).
- **ATP**: `tennis.features.FEATURES` (16), logistic C = 0.5, 24-month window (identical to production).
- **WTA**: production features with `elo_diff`/`selo_diff` replaced by `welo_diff`/`swelo_diff`. These are the same
  overall and surface Elo, but each update is multiplied by the winner's share of games won (WElo; Angelini, Candila &
  De Angelis 2022). Builder `research.lib.xbuild:tennis_welo`; logistic C = 0.5, 24-month window.

## Status against "research breakthrough" (PROTOCOL §5)

None. The WTA improvement is a **predictive** gain over the previous champion on development data only. It does not
beat the market and adds no information to it on the untimed close. It has not been read on the holdout. Its
calibration slope (0.90) shows remaining over-confidence.
