# Sports Edge Lab — Tennis (ATP/WTA) + NBA

Multi-agent system that produces **calibrated win probabilities** and compares them with **devigged sharp
prices** to find **+EV mispricings at retail books**. Markets: moneyline first, then spreads/handicaps and
totals. Data runs through the **live 2026 season** (NBA 2025-26 + 2026-27, the 2026 ATP/WTA calendar).

## Non-negotiable rules (every agent, every script)

1. **Zero leakage.** A feature, rating, injury row or price is usable only if its timestamp is strictly
   before the event start. Ratings are computed in one chronological pass: *read state -> emit features
   -> update with result*. Guards in `shared/leakage.py` must stop a run, not just warn.
2. **Walk-forward only.** Fit on periods `< P` and score period `P`. Never random K-fold on time series.
3. **Tennis orientation is randomised.** Raw data is winner/loser ordered. `p1/p2` is assigned by a hash,
   and the label rate must stay near 50% (`assert_label_balance`).
4. **Proper scoring rules.** Score with Brier + log loss + ECE/reliability on out-of-sample predictions,
   not accuracy alone. Profitability claims need **CLV** evidence, not a P&L anecdote.
5. **No sharp anchor, no bet.** An edge is published only if the best retail price also beats the
   devigged Pinnacle/Betfair fair price, our model agrees in direction, and the audit gate does not BLOCK.
6. **Synthetic data never becomes a recommendation.** Mock-mode odds are tagged `synthetic`. They are
   always blocked and never written to snapshots or the bets log.
7. **Secrets** live only in `.env` (gitignored). Never print, log, commit or cache `ODDS_API_KEY`
   (`data_connectors/http.py` redacts it from cache keys).

## Folder tree

```
.
├── CLAUDE.md                      <- this file (the root brief every agent reads)
├── .env.example                   <- copy to .env, add ODDS_API_KEY
├── requirements.txt
├── .claude/agents/
│   ├── data-scout.md              <- ingest, clean, validate, timestamp cutoff
│   ├── modeler.md                 <- features + baseline models + calibration
│   ├── market-analyst.md          <- devig (Shin/power/multiplicative), EV, bps, Kelly
│   └── auditor.md                 <- scoring, leakage, CLV, pre-bet gates
├── config/settlement_rules.json   <- tennis retirement rules per book (VERIFY, then set verified=true)
├── data_connectors/
│   ├── http.py                    <- cached JSON GET, TTL, snapshot timestamps, key redaction
│   ├── espn_client.py             <- ESPN NBA scoreboard/summary/injuries/teams/standings, ATP/WTA scoreboards
│   ├── odds_api_client.py         <- The Odds API v4: decimal odds, regions au,eu,us, h2h/spreads/totals
│   ├── stats_loader.py            <- backfill + rolling 2026 (TML ATP, ESPN ATP/WTA, ESPN NBA box, nba_api)
│   └── fixtures/                  <- SYNTHETIC odds for mock mode (plumbing tests only)
├── shared/                        <- paths, downloads, metrics, leakage guards, Elo math, walk-forward, reports
├── tennis/
│   ├── ingest.py                  <- merge TML (≤ Jan 2026, with serve stats) + ESPN (2026, WTA) by player name
│   ├── features.py                <- surface-blended decayed Elo, serve/return, BP rates, fatigue, lefty matchups
│   ├── markov.py                  <- point→game→set→match, exact set-score / total-games / game-margin distributions
│   ├── backtest.py                <- walk-forward by year
│   └── predict.py                 <- live slate from Odds API events, Markov re-centred on model prob
├── nba/
│   ├── ingest.py                  <- 2020-21..2025-26 play-by-play → game box totals
│   ├── data.py                    <- pbp games + ESPN games (2026 playoffs, 2026-27, scheduled)
│   ├── features.py                <- Elo+HCA+rest, rolling ORtg/DRtg/pace, B2B, 3-in-4, travel/tz/altitude
│   ├── availability.py            <- LIVE-ONLY injury adjustment from ESPN injuries + box-score on/off
│   ├── travel.py, teams.py
│   ├── backtest.py                <- walk-forward by season: logistic (ML) + ridge margin/total
│   └── predict.py                 <- live slate + spread/total pricing at every offered line
├── markets/
│   ├── devig.py                   <- multiplicative, additive, power, Shin
│   ├── edge.py                    <- fair price, blend, EV%, edge bps, best book, fractional Kelly, flags
│   └── clv.py                     <- odds snapshots, closing fair line, CLV per logged bet
├── audit/gates.py                 <- PASS / WARN / BLOCK per candidate edge
├── scripts/
│   ├── run_backtest.py            <- all out-of-sample backtests
│   └── find_edges.py              <- live +EV scan
├── tests/                         <- pytest: devig, Kelly, Markov, leakage guards
├── data/{raw,processed,cache,external,odds_snapshots}/   (gitignored)
└── reports/{nba,tennis_atp,tennis_wta,edges}/            (generated)
```

## Data sources (verified reachable Dec 2026)

| Need | Source | Notes |
|---|---|---|
| ATP history 2000 to Jan 2026, with serve stats | `Tennismylife/TML-Database` (Sackmann schema) | **Jeff Sackmann's `tennis_atp`/`tennis_wta` repos return 404** as of late 2026. TML stops in mid-Jan 2026. |
| ATP 2026, WTA 2021-2026 | ESPN `site.api.espn.com/.../tennis/{atp,wta}/scoreboard?dates=` | Results, set scores, rounds, and real start times. **No serve stats, ranks or surface** (surface is inferred and flagged). WTA includes 125-level events. |
| NBA 2020-21..2025-26 | `shufinskiy/nba_data` cdn.nba.com play-by-play | Possessions = FGA + 0.44·FTA − OREB + TOV |
| NBA 2026 playoffs, 2026-27 live | ESPN scoreboard + summary + injuries | Box score, player ± (crude on/off), referees, venue |
| Odds | The Odds API v4 (`api.the-odds-api.com`) | Cost = markets × regions per call (default 9). `/sports` is free. |
| On/off splits | `nba_api` (stats.nba.com) | **Times out from this cloud environment**; the ESPN ± fallback is used. |

Network: the environment allowlist includes `site.api.espn.com`, `site.web.api.espn.com`,
`sports.core.api.espn.com`, `api.the-odds-api.com`, `stats.nba.com`, `cdn.nba.com` (plus GitHub raw).

## Commands

```bash
pip install -r requirements.txt
cp .env.example .env            # then put your key in .env (never in chat or git)

# backfill / refresh (cached; safe to re-run)
python -m data_connectors.stats_loader tennis --tour atp --start 2026-01-10
python -m data_connectors.stats_loader tennis --tour wta --start 2021-01-01
python -m data_connectors.stats_loader nba --start 2026-04-10

# out-of-sample backtests -> reports/<sport>/latest.md
python -m scripts.run_backtest --rebuild

# live +EV scans -> reports/edges/latest_<sport>.md   (--mode mock = zero quota, synthetic)
python -m scripts.find_edges --sport nba
python -m scripts.find_edges --sport tennis --tour atp
python -m pytest -q tests
```

## Current baseline (walk-forward, out-of-sample)

| Model | Test window | n | Brier | Log loss | Acc | ECE |
|---|---|---|---|---|---|---|
| NBA moneyline logistic (Elo+HCA+rest+travel+ratings) | 2023-24 → 2026-27 (to date) | 4,269 | 0.2106 | 0.609 | 66.6% | 0.015 |
| ↳ live 2026-27 slice (early season, small n) | Oct–Dec 2026 | 322 | 0.2237 | 0.638 | 64.9% | 0.065 |
| ATP match winner (surface Elo + serve/return + fatigue + BP + lefty) | 2022 → 2026 | 12,541 | 0.2154 | 0.618 | 65.0% | 0.013 |
| ↳ 2026 slice (ESPN data: no serve stats/ranks) | 2026 | 2,284 | 0.2197 | 0.629 | 64.7% | 0.022 |
| WTA match winner (Elo + fatigue only) | 2024 → 2026 | 10,897 | 0.2212 | 0.632 | 63.5% | 0.011 |

NBA margin RMSE ≈ 14.2–14.6 pts and total RMSE ≈ 18.2–19.3 pts by season. Sharp closing lines are roughly 12.5–13 and
17–18, so **the spread/total models are not yet market-competitive.** Treat them as context, and weight
the sharp line heavily (`markets/edge.py: MODEL_WEIGHT`).
Re-run `scripts.run_backtest` after any change and update this table.

## Agent workflow

1. **data-scout**: refresh data, then validate schema, timestamps, dedupes and coverage. Writes a data-health note.
2. **modeler**: rebuild features and refit, then run the backtest and report deltas against the table above.
3. **market-analyst**: pull odds, devig, blend, rank edges, size with fractional Kelly.
4. **auditor**: run the gates and leakage checks, and track CLV on `reports/edges/bets_log.csv`. Has veto power.

Hand-offs are files in `data/processed/` and `reports/`, never prose-only claims.

## Known gaps / roadmap (do not claim these as implemented)

- **Not yet modeled:** referee tendencies (crews are captured from ESPN), true lineup on/off (nba_api
  blocked), shot-profile mismatch (rim/3PT vs scheme), tennis travel/timezone (no venue location for TML
  rows), one-handed backhand and serve/return style tags (no data source; add
  `data/external/tennis_player_tags.csv`), 2026 ATP/WTA rankings (ESPN rankings endpoint not wired yet).
- **No historical odds:** CLV and market Brier start accumulating from the first live pull.
  The Odds API historical endpoint needs a paid plan.
- **Injury adjustment is a heuristic that has never been backtested** (no historical injury snapshots).
- **Retirement rules** in `config/settlement_rules.json` are unverified defaults.
