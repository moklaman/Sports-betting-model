# Holdout access log

The final holdout is every event with `t ≥ 2026-01-01` (PROTOCOL §2). It is read only for a candidate that has
passed every development criterion, at most once per candidate (`research/lib/holdout.py` refuses a second read of
the same arm), and never to choose between candidates. Each read's primary metric is written here before predictions
exist.

Before this programme, the Dec-3 simulation (`sim/`) had scored 2026 once with the production models.

| When | Candidate (`arm hash`) | Pre-registered primary metric | Result | Verdict | Notes |
|---|---|---|---|---|---|
| pre-registered 2026-12-04T02:07:14Z | E009_nba_availability.miss1 (`b6c0306f9e09`) | primary: paired dlogloss vs production replica on 2026 games with play-by-play participation (Jan-Jun 2026); consistent if < 0, confirmed if CI95 upper < 0 | pbp-covered 2026 (n 799, 5 months): Δ −0.00266, CI95 [−0.0087, +0.0058], 60% of months better. All 2026 (n 1,152): Δ −0.00156 [−0.0063, +0.0051]. Market rows: market 0.5660, candidate 0.6007, reference 0.6023 | **Consistent** (same sign and size as dev −0.0028), **not confirmed** (CI spans 0) | 2026-27 rows have no play-by-play, so the feature is 0 there by construction |
| pre-registered 2026-12-04T02:07:15Z | E003_wta_welo.welo_replace (`8694ded28d9e`) | primary: paired dlogloss vs production replica on all 2026 eval rows; consistent if < 0, confirmed if CI95 upper < 0 | all 2026 (n 4,049, 12 months): Δ −0.00341, CI95 [−0.00428, −0.00245], 92% of months better, ΔBrier −0.0015. Market rows (Betfair-anchored, n 2,175): market 0.5806, candidate 0.6083, reference 0.6113 | **Confirmed** (same sign as dev −0.0023, CI below 0) | Predictive gain only; the market stays far ahead |
| pre-registered 2026-12-04T02:52:37Z | E020_atp_newcomer.welo_new150 (`e250abf98f70`) | primary: paired dlogloss vs production replica on all 2026 eval rows (ESPN regime); consistent if < 0, confirmed if CI95 upper < 0 | all 2026 (n 2,434, 11 months): Δ +0.00013, CI95 [−0.0014, +0.0017], 55% of months better; slope 1.12 vs 1.13. Market rows (n 2,055): market 0.5982, candidate 0.6254, reference 0.6252 | **Not consistent** (sign opposite to dev −0.00049; effect ≈ 0) | 2026 ATP is the ESPN regime (no rank/serve); both models under-confident there, as E004 predicted. Not proposed for production |
| pre-registered 2026-12-04T02:52:38Z | E018_wta_newcomer_rating.delta150 (`148d69063470`) | primary: paired dlogloss vs production replica on all 2026 eval rows; consistent if < 0, confirmed if CI95 upper < 0 | all 2026 (n 4,049, 12 months): Δ −0.00415, CI95 [−0.0058, −0.0024], 92% of months better, ΔBrier −0.0017. Market rows (n 2,175): market 0.5806, candidate 0.6081, reference 0.6113 | **Confirmed** (adds ≈ −0.0008 beyond WElo alone, as in dev) | Predictive gain only; the market stays far ahead |
