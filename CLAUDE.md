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
8. **Live slate first.** Every scan starts with `python -m scripts.live_slate` (0 credits). It queries ESPN for the
   US-Eastern AND Australia/Sydney dates (late US tip-offs fall on the next AEDT day) and stops on a dead feed.
9. **Odds API budget.** Default `regions=au,eu`, `markets=h2h` = **2 credits per /odds call**. Use
   `ODDS_API_MODE=cache` so a slate is never fetched twice. Widen regions/markets only when the user asks.
   `/sports` and `/events` are free.

## Session hygiene (token budget)

- Sub-agents return **compact tables or one JSON object**, never prose walkthroughs. Max ~15 lines of
  commentary per hand-off; numbers go in tables. Prefer `--json` flags where a script offers one.
- Do not paste whole reports into chat. Cite the file path plus the 3-5 rows that matter.
- Read only the module you are changing. This file plus the agent brief is the context.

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
├── config/staking.json            <- bankroll, unit size, cap, WARN scale factors
├── data_connectors/
│   ├── http.py                    <- cached JSON GET, TTL, snapshot timestamps, key redaction
│   ├── espn_client.py             <- ESPN NBA scoreboard/summary/injuries/teams/standings, ATP/WTA scoreboards
│   ├── odds_api_client.py         <- The Odds API v4: decimal odds; default au,eu x h2h (2 credits); free /events
│   ├── slate.py                   <- today's board across ET + AEDT dates (ESPN NBA/ATP/WTA, Odds API events)
│   ├── tennis_data_odds.py        <- tennis-data.co.uk xlsx (B365/PS/BFE/Max/Avg) -> data/external/odds/tennis_<tour>.csv
│   ├── stats_loader.py            <- backfill + rolling 2026 (TML ATP, ESPN ATP/WTA, ESPN NBA box, nba_api)
│   └── fixtures/                  <- SYNTHETIC odds for mock mode (plumbing tests only)
├── shared/                        <- paths, downloads, metrics, leakage guards, Elo math, walk-forward, reports
│   └── recency.py                 <- 24-month window, decay weights, TRAIN_HALF_LIFE switch
├── tennis/
│   ├── ingest.py                  <- merge TML (≤ Jan 2026, with serve stats) + ESPN (2026, WTA) by player name
│   ├── features.py                <- surface-blended decayed Elo, serve/return, BP rates, fatigue, lefty matchups
│   ├── markov.py                  <- point→game→set→match, exact set-score / total-games / game-margin distributions
│   ├── backtest.py                <- walk-forward by year
│   ├── market_backtest.py         <- market-residual walk-forward vs sharp close + paper-bet audit (2024-26)
│   ├── fitness.py                 <- LIVE layoff (>21d) / recent-retirement rust penalty
│   └── predict.py                 <- live slate (24-mo fit) + market-residual layer + Markov re-centred
├── nba/
│   ├── ingest.py                  <- 2020-21..2025-26 play-by-play → game box totals
│   ├── data.py                    <- pbp games + ESPN games (2026 playoffs, 2026-27, scheduled)
│   ├── features.py                <- Elo+HCA+rest, rolling ORtg/DRtg/pace, B2B, 3-in-4, travel/tz/altitude
│   ├── availability.py            <- player impact (box-score on/off, shrunk) + injury status weights
│   ├── roster.py                  <- LIVE trade/roster/injury engine: Out/Doubtful, traded in/out, chemistry, returning
│   ├── travel.py, teams.py
│   ├── backtest.py                <- walk-forward by season: logistic (ML) + ridge margin/total
│   └── predict.py                 <- live slate + spread/total pricing at every offered line
├── markets/
│   ├── devig.py                   <- multiplicative, additive, power, Shin
│   ├── edge.py                    <- fair price, blend, EV%, edge bps, best book, fractional Kelly, flags
│   ├── residual.py                <- market-residual logit (anchor = devigged sharp) + line-move head
│   ├── staking.py                 <- 1/4-Kelly -> units (0.25u steps, cap 2u) + $ stake; WARN scales down
│   ├── clv.py                     <- odds snapshots, closing fair line, CLV per logged bet (legacy; close may = bet snapshot)
│   └── prospective.py             <- paper decisions from archived snapshots, ESPN settlement, CLV vs strictly-later close
├── audit/gates.py                 <- PASS / WARN / BLOCK per candidate edge
├── scripts/
│   ├── live_slate.py              <- STEP 0: today's board + feed health (0 credits)
│   ├── run_backtest.py            <- all out-of-sample backtests (season/year folds)
│   ├── validate_2y.py             <- 2024-26 monthly walk-forward: window/decay ablation + market-residual
│   ├── find_edges.py              <- live +EV scan (units + $ stake per edge)
│   ├── collect_odds.py            <- scheduled timestamped odds collection (credit-guarded) + paper trading
│   └── prospective_report.py      <- weekly CLV / paper-trading report -> reports/prospective/
├── data_connectors/odds_archive.py  <- data/odds_archive.db: append-only snapshots (UTC + Sydney), events, fetch_log
├── config/collection.json         <- collection offsets, tolerances, daily credit cap, reserve
├── docs/COLLECTOR_SETUP.md        <- run the collector on your own machine (cron / launchd / Task Scheduler)
├── sim/                           <- historical simulation: history_db (SQLite), predict_oos, strategy (ledger), experiments,
│                                     report (CSVs + charts), write_reports (markdown). Dev <= 2025-12, holdout 2026.
├── data_connectors/espn_nba_history.py  <- ESPN NBA games + free per-book open/close moneylines (no timestamps)
├── data_connectors/sofascore/     <- import-only layer for the external SofaScore Scraper (README, config, importer)
├── scripts/sofascore/             <- run_collection (small, rate 1, stops on 403) + import_exports
├── tests/                         <- pytest: devig, Kelly, Markov, leakage, staking, ET/AEDT board, residual, injury ids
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
| Odds (live) | The Odds API v4 (`api.the-odds-api.com`) | Cost = markets × regions per call (default au,eu × h2h = 2). `/sports`, `/events` free. |
| Odds (history, tennis) | tennis-data.co.uk xlsx, user-supplied in `data/raw/odds_hist/` (ATP `YYYY.xlsx`, WTA `YYYY_1.xlsx`) | 2024-26. **No opening line, no timestamps.** Pinnacle (PS) only through Jan 2026; Betfair (BFE) after. `www.tennis-data.co.uk` is on the allowlist, but automated download needs the user's permission; Dec 2026 files were supplied by hand. Import: `python -m data_connectors.tennis_data_odds --tour atp` |
| Odds (history, NBA) | ESPN core API `sports.core.api.espn.com/.../events/{id}/competitions/{id}/odds` (free) | Per-book moneyline **open + close, no timestamps**, 2023-10 → now, 4,286/4,292 games. ~11 US books in 2023-24, then ONE book (ESPN BET, then DraftKings). No Pinnacle. `python -m data_connectors.espn_nba_history` |
| SofaScore | `data_connectors/sofascore/` (import-only layer for the external SofaScore Scraper) | Returns 403 from this cloud environment; no data collected. See its README for price classes (`opening` / `snapshot` / `prematch_unknown_time` / `live`; never `closing`). |
| On/off splits | `nba_api` (stats.nba.com) | **Times out from this cloud environment**; the ESPN ± fallback is used. |

Network: the environment allowlist includes `site.api.espn.com`, `site.web.api.espn.com`,
`sports.core.api.espn.com`, `api.the-odds-api.com`, `stats.nba.com`, `cdn.nba.com`, `www.tennis-data.co.uk` (plus GitHub raw).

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

# 0) live board check (ET + AEDT dates, injuries, Odds API events) - 0 credits
python -m scripts.live_slate                 # --json for agents

# 2024-26 validation (24-mo window, recency ablation, tennis market-residual + audit table)
python -m data_connectors.tennis_data_odds --tour atp && python -m data_connectors.tennis_data_odds --tour wta
python -m scripts.validate_2y                # -> reports/validation_2y.md, reports/tennis_<tour>/market_latest.md

# live +EV scans -> reports/edges/latest_<sport>.md   (--mode mock = zero quota, synthetic)
python -m scripts.find_edges --sport nba
python -m scripts.find_edges --sport tennis --tour atp
python -m pytest -q tests

# prospective collection (run every 5 min on an always-on machine; see docs/COLLECTOR_SETUP.md)
python -m scripts.collect_odds --dry-run     # free requests only: what is due, what it would cost
python -m scripts.collect_odds               # collect due slots + paper decisions + settle + CLV
python -m scripts.prospective_report         # -> reports/prospective/weekly_<week>.md

# historical simulation (local, 0 credits): unified DB -> OOS predictions + grid -> ledgers/charts -> markdown
python -m sim.history_db && python -m sim.experiments && python -m sim.report && python -m sim.write_reports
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

### 2024-2026 validation (`scripts/validate_2y.py`, monthly refits, Dec 2026)

Stats models, log loss (lower = better), n = NBA 3,794 / ATP 5,973 / WTA 9,201:

| Variant | NBA | ATP | WTA |
|---|---|---|---|
| all-history, unweighted (legacy features) | 0.6099 | 0.6243 | 0.6309 |
| 24-mo window, unweighted (**production**) | 0.6112* | 0.6250* | 0.6312* |
| 24-mo + decay 28d NBA / 45d tennis | 0.6175* | 0.6298* | 0.6327* |
| 24-mo + decay 180d | 0.6140* | 0.6266* | 0.6312* |

\* with the new recency features (NBA 28d time-based rating EWM + `form_diff`; tennis 45d/15-match `form_diff` +
`layoff_diff`), which are neutral within noise. **Short-half-life training decay hurts in every sport**, so
`shared/recency.TRAIN_HALF_LIFE` is off by default (switch it on to test again).

Tennis market-residual vs the devigged sharp close (Pinnacle, else Betfair), 2024-07 to 2026-11:

| Tour | n | market | residual | stats | prod. blend | paper ROI residual / blend / stats (Bet365, 1/4-Kelly units) |
|---|---|---|---|---|---|---|
| ATP | 5,427 | **0.5984** | 0.6003 | 0.6239 | 0.6018 | -8.7% / -15.4% / -16.4% (stats CI90 excludes 0) |
| WTA | 5,528 | **0.5880** | 0.5889 | 0.6236 | 0.5943 | -10.0% / -7.4% / -5.0% |

Dec 2026 point-in-time simulation (`sim/`, production rules incl. blend + gates + staking; dev ≤ 2025-12, holdout 2026):
production combined 752 bets +28.0u (ROI +4.9%, CI90 −1.8/+11.0%), **holdout 151 bets −8.4u**. Market log loss is best
in every sport (NBA close 0.5831, ATP 0.5963, WTA 0.5880). NBA profit is only Jan–Jun 2024 multi-book OPENING lines
(single-book afterwards, so the production rule cannot fire). Tennis Bet365-vs-sharp timing is unknown (possible
look-ahead). Decision: production unchanged (`reports/final_model_recommendation.md`). The older paper ROI above
bet the raw residual probability; production blends it with the sharp price.

Reading: the sharp close is not beaten. Model-vs-sharp disagreements at Bet365 prices have lost money, so treat
live tennis flags as low-confidence until live CLV (`markets/clv.py`, >= 200 bets) says otherwise. CLV in the
backtest is mechanical (Bet365 and the close are both near-close prices); net units is the test.

## Agent workflow

0. **data-scout**: `scripts.live_slate` (board + feeds, 0 credits). Abort the scan on a feed error.
1. **data-scout**: refresh data, then validate schema, timestamps, dedupes and coverage. Writes a data-health note.
2. **modeler**: rebuild features and refit, then run the backtest and report deltas against the table above.
3. **market-analyst**: pull odds (au,eu × h2h unless told otherwise), devig, blend, rank edges, size in units.
4. **auditor**: run the gates and leakage checks, and track CLV on `reports/edges/bets_log.csv`. Has veto power.

Hand-offs are files in `data/processed/` and `reports/`, never prose-only claims.

## Known gaps / roadmap (do not claim these as implemented)

- **Not yet modeled:** referee tendencies (crews are captured from ESPN), true lineup on/off (nba_api
  blocked), shot-profile mismatch (rim/3PT vs scheme), tennis travel/timezone (no venue location for TML
  rows), one-handed backhand and serve/return style tags (no data source; add
  `data/external/tennis_player_tags.csv`), 2026 ATP/WTA rankings (ESPN rankings endpoint not wired yet).
- **No timestamped historical odds:** ESPN NBA open/close and tennis-data prices have no times. The Odds API
  historical endpoint needs a paid plan. Timestamped snapshots start accumulating from live pulls.
- **Injury/trade/returning-player engine (`nba/roster.py`) and tennis fitness (`tennis/fitness.py`) are live
  heuristics that have never been backtested** (no historical injury or roster snapshots). Until Dec 2026 the
  ESPN injury parser keyed on the injury-record id instead of the athlete id, so no injured player ever matched
  (fixed: `espn_client._athlete_id`).
- **NBA odds after June 2024 are single-book** (ESPN). The NBA residual model is trainable but NOT deployed (the
  market beats it); no sharp NBA anchor exists historically.
- **No timestamped opening lines** (ESPN NBA opens have no time; tennis-data has pre-match prices only), so the line-move head
  (`residual.fit_move`) waits for live T-24h/T-3h/T-30m snapshots.
- **Retirement rules** in `config/settlement_rules.json` are unverified defaults.
