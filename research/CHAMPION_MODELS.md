# Experimental champions

These are **research** champions, chosen on development data (t < 2026-01-01) under `PROTOCOL.md` §5. They are not
production models. Production is frozen (`config/frozen_manifest.json`) and changes only with the user's approval of a
proposal in `reports/proposals/`. Machine-readable state: `research/champions.json`.

All numbers are development walk-forward (monthly refits, 24-month window) on `HIST-timed` results. Market columns
are `HIST-untimed` (no observation time) and cover a subset of rows.

| Sport | Champion | Since | Dev rows | Log loss | Brier | ECE | Cal. slope | Production replica (E000) | Market close on market rows (model / market) | Adds information to the market? |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | **availability proxy** (`E009_nba_availability` / `miss1`) | S1 | 4,431 (2022-10 → 2025-12) | 0.6222 | 0.2167 | 0.0109 | 0.949 | 0.6250 (Δ −0.0028, CI97.5 [−0.0054, −0.0001], 3/4 years) | 0.6089 / **0.5888** (n 3,116) | No: stacking Δ +0.0009 [−0.0003, +0.0025] |
| ATP | production replica (`E000_atp`) | S1 | 23,947 (2016 → 2025) | 0.6123 | 0.2127 | 0.0125 | 0.912 | same | 0.6184 / **0.5945** (n 4,558) | No: Δ −0.0007 [−0.0020, +0.0006] |
| WTA | **weighted Elo, parameter-neutral** (`E003_wta_welo` / `welo_replace`) | S1 | 9,955 (2023 → 2025) | 0.6329 | 0.2214 | 0.0127 | 0.904 | 0.6352 (Δ −0.0023, CI97.5 [−0.0034, −0.0013], 3/3 years) | 0.6282 / **0.5995** (n 4,493) | No: Δ +0.00001 [−0.0008, +0.0009] |

## Champion definitions

- **NBA**: `nba.features.FEATURES` (14) plus `avail_loss_diff`: logistic C = 1.0, 24-month window, monthly refit.
  - `avail_loss_diff` is the away minus home loss of top-8 rotation strength (rolling Game Score, built from the
    play-by-play) due to players absent from the team's previous game.
  - It is 0 at season start and at game-type switches.
  - Builder `research.lib.xbuild:nba_avail`, table `research.lib.nba_players`.
  - Live use would need the same participation data for 2026-27 (ESPN player box exists from 2026-04). That is a
    production proposal, not done.
- **ATP**: `tennis.features.FEATURES` (16), logistic C = 0.5, 24-month window (identical to production).
- **WTA**: production features with `elo_diff`/`selo_diff` replaced by `welo_diff`/`swelo_diff`. These are the same
  overall and surface Elo, but each update is multiplied by the winner's share of games won (WElo; Angelini, Candila &
  De Angelis 2022). Builder `research.lib.xbuild:tennis_welo`; logistic C = 0.5, 24-month window.

## Status against "research breakthrough" (PROTOCOL §5)

None. The WTA (WElo) and NBA (availability) improvements are **predictive** gains over the previous champions on
development data only.
- Neither beats the market or adds information to the untimed close.
- Holdout 2026 (single logged reads): WTA **confirmed** (Δ −0.0034, CI95 [−0.0043, −0.0025]); NBA **consistent, not
  confirmed** (Δ −0.0027, CI95 [−0.0087, +0.0058]).
- Recalibration was tested (E006) and does not help, despite slopes below 1.
