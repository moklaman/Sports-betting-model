# Experimental champions

These are **research** champions, chosen on development data (t < 2026-01-01) under `PROTOCOL.md` §5. They are not
production models. Production is frozen (`config/frozen_manifest.json`) and changes only with the user's approval of a
proposal in `reports/proposals/`. Machine-readable state: `research/champions.json`.

All numbers are development walk-forward (monthly refits, 24-month window) on `HIST-timed` results. Market columns
are `HIST-untimed` (no observation time) and cover a subset of rows.

| Sport | Champion | Since | Dev rows | Log loss | Brier | ECE | Cal. slope | Production replica (E000) | Market close on market rows (model / market) | Adds information to the market? |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | **availability proxy** (`E009_nba_availability` / `miss1`) | S1 | 4,431 (2022-10 → 2025-12) | 0.6222 | 0.2167 | 0.0109 | 0.949 | 0.6250 (Δ −0.0028, CI97.5 [−0.0054, −0.0001], 3/4 years) | 0.6089 / **0.5888** (n 3,116) | No: stacking Δ +0.0009 [−0.0003, +0.0025] |
| ATP | **WElo + newcomer offset δ 150** (`E020_atp_newcomer` / `welo_new150`) | S2 | 23,947 (2016 → 2025) | 0.6118 | 0.2124 | 0.0128 | 0.908 | 0.6123 (Δ −0.00049, CI98.3 [−0.00099, −0.000007], 9/10 years) | 0.6179 / **0.5945** (n 4,558) | No: Δ −0.0006 [−0.0019, +0.0007] |
| WTA | **WElo + newcomer offset δ 150** (`E018_wta_newcomer_rating` / `delta150`) | S2 | 9,955 (2023 → 2025) | 0.6314 | 0.2208 | 0.0130 | 0.915 | 0.6352 (vs E003 WElo: Δ −0.00149, CI98.3 [−0.0022, −0.0007], 3/3 years) | 0.6262 / **0.5995** (n 4,493) | No: Δ +0.0001 [−0.0007, +0.0009] |

## Champion definitions

- **NBA**: `nba.features.FEATURES` (14) plus `avail_loss_diff`: logistic C = 1.0, 24-month window, monthly refit.
  - `avail_loss_diff` is the away minus home loss of top-8 rotation strength (rolling Game Score, built from the
    play-by-play) due to players absent from the team's previous game.
  - It is 0 at season start and at game-type switches.
  - Builder `research.lib.xbuild:nba_avail`, table `research.lib.nba_players`.
  - From May 2026 the same input comes from the cached ESPN box (`source="ext"`, `research/lib/espn_box.py`;
    E022: agreement r 0.997 on overlap games; holdout on ESPN-only games Δ −0.0062, consistent, not confirmed).
    Production use is proposal P3, not done.
- **ATP**: production features with `elo_diff`/`selo_diff` replaced by WElo (as WTA), plus the newcomer offset
  below. Builder `research.lib.xbuild:tennis_welo` with `newcomer_delta=150`; logistic C = 0.5, 24-month window.
  **Holdout 2026 not consistent** (Δ +0.00013, CI95 [−0.0014, +0.0017]); not proposed for production.
- **WTA**: production features with `elo_diff`/`selo_diff` replaced by `welo_diff`/`swelo_diff`. These are the same
  overall and surface Elo, but each update is multiplied by the winner's share of games won (WElo; Angelini, Candila &
  De Angelis 2022). In addition, a player first seen after a 180-day burn-in starts at 1500 − 150 (overall, and on each
  surface the first time she plays it). Builder `research.lib.xbuild:tennis_welo` with `newcomer_delta=150`;
  logistic C = 0.5, 24-month window.
  Previous champion: `E003_wta_welo/welo_replace` (S1).

## Status against "research breakthrough" (PROTOCOL §5)

None. All champion gains are **predictive** gains on development data.
- None beats the market or adds information to the untimed close.
- Holdout 2026 (single logged reads):

  | Candidate | Δ vs production replica | Verdict |
  |---|---|---|
  | WTA E003 WElo | −0.0034, CI95 [−0.0043, −0.0025] | confirmed |
  | WTA E018 WElo + newcomer | −0.0042, CI95 [−0.0058, −0.0024] | confirmed |
  | NBA E009 availability | −0.0027, CI95 [−0.0087, +0.0058] | consistent, not confirmed |
  | ATP E020 WElo + newcomer | +0.0001, CI95 [−0.0014, +0.0017] | not consistent |

- Recalibration was tested (E006) and does not help, despite slopes below 1.
- Production tennis also applies the live fitness layer after the model. E024 validated it on development data: it
  helps WTA (−0.0013, CI95 [−0.0018, −0.0008]) and is neutral for ATP. Since amendment A1, fitness-type challengers
  are compared with champion + layer (E025 passed model-only but was not adopted).
