# Sports Edge Lab — Tennis (ATP/WTA) + NBA

Multi-agent **research** system that produces **calibrated win probabilities** and compares them with **devigged
sharp prices** to look for **candidate mispricings at retail books**, then tests those candidates prospectively
(paper only). Markets: moneyline first, then spreads/handicaps and totals. Data runs through the **live 2026 season**
(NBA 2025-26 + 2026-27, the 2026 ATP/WTA calendar).

## Current status (Dec 2026) — read before making any claim

- **No strategy is approved for deployment.** Every flag is a *candidate signal*, logged as a paper decision only.
- The market beats every model on out-of-sample log loss (NBA close 0.5831 vs residual 0.5883 vs stats 0.6113;
  ATP 0.5963/0.5983/0.6226; WTA 0.5880/0.5889/0.6236).
- The combined 2026 holdout of the production rules lost **−8.4u over 151 bets** (ROI −8.4%, CI90 −21.8/+5.5%).
- NBA historical odds are **single-book after June 2024**; tennis historical odds have **unknown timing** (Bet365 vs
  sharp may be look-ahead). Historical CLV/ROI is therefore `HIST-untimed` evidence (see below).
- SofaScore collection from this cloud environment is **blocked (HTTP 403)**. User-reported: a local SofaScore archive
  on the user's machine holds 8 odds snapshots across 2 NBA events (not present in the cloud container; too few to use).
- The prospective collector (`scripts/collect_odds.py`) exists; its latest report shows **0 paper decisions** and
  too few usable snapshots. All prospective evidence is **INSUFFICIENT**.
- Production model logic, `MODEL_WEIGHT`, `MIN_EV`, gates and staking are **frozen** (see "Evidence and claims
  protocol"). Source: `reports/final_model_recommendation.md`.

## Non-negotiable rules (every agent, every script)

1. **Zero leakage.** A feature, rating, injury row or price is usable only if its timestamp is strictly
   before the event start. Ratings are computed in one chronological pass: *read state -> emit features
   -> update with result*. Guards in `shared/leakage.py` must stop a run, not just warn.
2. **Walk-forward only.** Fit on periods `< P` and score period `P`. Never random K-fold on time series.
3. **Tennis orientation is randomised.** Raw data is winner/loser ordered. `p1/p2` is assigned by a hash,
   and the label rate must stay near 50% (`assert_label_balance`).
4. **Proper scoring rules.** Score with Brier + log loss + ECE/reliability on out-of-sample predictions,
   not accuracy alone. Profitability claims need **CLV** evidence, not a P&L anecdote.
5. **No sharp anchor, no candidate.** A flag is logged (paper) only if the best retail price also beats the
   devigged Pinnacle/Betfair fair price, our model agrees in direction, and the audit gate does not BLOCK.
6. **Synthetic data never becomes a recommendation.** Mock-mode odds are tagged `synthetic`. They are
   always blocked and never written to snapshots or the bets log.
7. **Secrets** live only in `.env` (gitignored). Never print, log, commit or cache `ODDS_API_KEY`
   (`data_connectors/http.py` redacts it from cache keys).
8. **Live slate first.** Every scan starts with `python -m scripts.live_slate` (0 credits). It queries ESPN for the
   US-Eastern AND Australia/Sydney dates (late US tip-offs fall on the next AEDT day) and stops on a dead feed.
9. **Odds API budget.** Default `regions=au,eu`, `markets=h2h` = **2 credits per /odds call**. Widen regions/markets
   only when the user asks. `/sports` and `/events` are free. `ODDS_API_MODE=cache` stops a slate being fetched twice,
   **but a cached response has no expiry**: `scripts/find_edges` prints the snapshot time and age on every report and a
   STALE banner above 15 min (`shared/evidence.py`); such a snapshot is never presented as current prices (the
   collector uses live mode with a 240 s TTL). Manual scans must leave at least `reserve_credits`
   (`config/collection.json`) for the collector; prefer re-pricing archived snapshots
   (`find_edges.run_nba/run_tennis(long=...)`) over a new paid call. Fresh manual `/odds` calls are logged to the
   archive's `fetch_log` as `manual`; they lower the remaining credits the collector's reserve sees (read fresh from the
   free `/sports` call each pass) but do not count toward the collector's own `daily_credit_cap`.
10. **Evidence is labelled.** Every number an agent reports carries its evidence class (`HIST-timed`,
   `HIST-untimed`, `LIVE`, `ASSUMPTION`, `SYNTHETIC`, `USER-REPORTED`). Mixing classes in one metric is not allowed.
11. **No claim above the evidence.** Words such as "edge", "+EV", "value" or "profitable" follow the claim ladder
   below. Nothing has reached "confirmed".

## Session hygiene (token budget)

- Sub-agents return **compact tables or one JSON object**, never prose walkthroughs. Max ~15 lines of
  commentary per hand-off; numbers go in tables. Prefer `--json` flags where a script offers one.
- Do not paste whole reports into chat. Cite the file path plus the 3-5 rows that matter.
- Read only the module you are changing. This file plus the agent brief is the context.

## Evidence and claims protocol (all agents)

**Evidence classes**

| Class | What it is | Examples | May support |
|---|---|---|---|
| `HIST-timed` | Historical data with trustworthy pre-event timestamps | results, box scores, ESPN game start times | model fit / calibration |
| `HIST-untimed` | Historical prices with no observation time | tennis-data.co.uk (B365/PS/BFE), ESPN NBA open/close, `sim/` ledgers | hypotheses only; never CLV evidence |
| `LIVE` | Prices we observed ourselves, timestamped, before the start | `data/odds_archive.db` (`price_type='observed'`), prospective predictions | CLV and paper ROI |
| `ASSUMPTION` | Heuristics, defaults or inferred values never validated | `nba/roster.py`, `tennis/fitness.py`, unverified settlement rules, calendar-inferred surface, `source_labelled_open` | context and WARN reasons only |
| `SYNTHETIC` | Mock odds and test fixtures | `--mode mock`, `data_connectors/fixtures/`, `tests/fixtures/` | plumbing tests only; never reported as a result |
| `USER-REPORTED` | Stated by the user, not verified in this environment | the local SofaScore archive | context; verify before use |

**Claim ladder** (counts = prospective paper bets with an independent near close, defined below)

| Level | Requirement | Allowed wording |
|---|---|---|
| Signal | any model-vs-market disagreement | "model–market disagreement", "candidate flag" |
| INSUFFICIENT | < 50 | "candidate (paper), unvalidated" |
| EXPLORATORY | 50–199 | "exploratory CLV estimate", always with its CI90 |
| PRELIMINARY | ≥ 200 | "preliminary positive/negative CLV", with CI90 |
| CONFIRMED | ≥ 1,000; a rule frozen before collection began; CI90 of mean `clv_logodds` > 0; ROI CI90 not below 0; same sign in two non-overlapping periods | "edge" — and only the **user** can approve deployment |

- "+EV" in a scan output always means "**model-implied** EV vs the blended price (unvalidated)".
- Historical P&L, `HIST-untimed` CLV and short samples never move a claim up the ladder.
- **Frozen production.** `MODEL_WEIGHT`, `MIN_EV`, `audit/gates.py`, `config/staking.json` and the live models do not
  change unless the user asks. A change proposal goes to `reports/proposals/<date>_<topic>.md` with a pre-stated
  hypothesis, and is judged **only on data collected after that date** (no re-optimising history).
  **Enforced by detection:** `config/frozen_manifest.json` holds hashes of the frozen files (`scripts/frozen_manifest.py`
  lists them) and `tests/test_frozen.py` fails on any change. Only after the user approves a change:
  `python -m scripts.frozen_manifest --write --reason "<what the user approved, date>"`. Agent tool lists cannot stop
  an edit (any agent with Bash can write files), so the test is the guard.
- Generated reports carry an evidence banner from `shared/evidence.py` (`HIST-untimed` for backtests and simulations;
  "candidates only — paper, unvalidated" for scans).

**CLV definition (canonical: `markets/prospective.py`)**

- *Decision snapshot* D: the first `odds_api` snapshot of the event taken ≥ 30 min before the start, priced only
  if it is ≤ 15 min old at decision time. The prediction row is written then, before any close exists.
- *Latest known start* = the commence time on the event's most recently fetched snapshot (starts move: tennis
  order-of-play estimates, NBA reschedules). All "before the start" tests use it.
- *Closing snapshot* C must be: (1) a **different, strictly later** fetch than D; (2) **pre-match** against the latest
  known start; (3) the latest such snapshot whose **sharp quote is valid after the devig** (a later one-sided or
  out-of-range quote is skipped, not allowed to erase the close); (4) read **only after the latest known start**, so
  it can never feed the prediction; (5) reported with its lead time. Never in-play, never `source_labelled_open`,
  never imputed from D.
- *Sharp rule* (same on both sides): Pinnacle (Shin) if it has a valid quote, else the **mean** of the valid Betfair
  exchange quotes (commission removed). Decision side = `markets/edge.find_edges` (frozen); close side =
  `markets/prospective.sharp_fair`, books from `config/collection.json` `paper_trading.sharp_books` (must list every
  `betfair_ex_*`; a test checks this, and another checks both sides give the same probability).
- *Near close* = C with 0 < lead ≤ 30 min before the latest known start. Only **non-void** bets with a near close
  count toward the claim ladder (`ladder_n` in the weekly report); earlier closes are reported separately as proxies.
  No C → CLV missing (counted, never filled).
- `clv_pct = taken · p_close − 1`; `clv_logodds = logit(p_close) − logit(1/taken)`; `beat_close_fair = clv_pct > 0`;
  `beat_book_close = taken > the same book's price at its last later snapshot`.
- **Legacy `markets/clv.py`** (`clv_logratio = ln(taken · p_close)`, close = last sharp snapshot before the start) can
  return the bet's own snapshot as its close. It is not independent and never counts toward the ladder.
- **Backtest CLV** (`sim/`, `tennis/market_backtest.py`) is `HIST-untimed` and mechanical; judge backtests by net units.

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
│   └── auditor.md                 <- scoring, leakage, CLV, pre-bet gates, claim veto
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
├── shared/                        <- paths, downloads, metrics, leakage guards, Elo math, walk-forward, reports,
│                                     evidence.py (evidence-class banners for generated reports)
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
│   ├── find_edges.py              <- live candidate scan (model-implied EV, paper units; snapshot age + STALE banner)
│   ├── collect_odds.py            <- scheduled timestamped odds collection (credit-guarded) + paper trading
│   ├── frozen_manifest.py         <- hash check of frozen production files (tests/test_frozen.py)
│   └── prospective_report.py      <- weekly CLV / paper-trading report -> reports/prospective/
├── data_connectors/odds_archive.py  <- data/odds_archive.db: append-only snapshots (UTC + Sydney), events, fetch_log
├── config/collection.json         <- collection offsets, tolerances, daily credit cap, reserve, sharp books
├── config/frozen_manifest.json    <- hashes of frozen production files (update only with user approval)
├── docs/COLLECTOR_SETUP.md        <- run the collector on your own machine (cron / launchd / Task Scheduler)
├── sim/                           <- historical simulation: history_db (SQLite), predict_oos, strategy (ledger), experiments,
│                                     report (CSVs + charts), write_reports (markdown). Dev <= 2025-12, holdout 2026.
├── data_connectors/espn_nba_history.py  <- ESPN NBA games + free per-book open/close moneylines (no timestamps)
├── data_connectors/sofascore/     <- import-only layer for the external SofaScore Scraper (README, config, importer)
├── scripts/sofascore/             <- run_collection (small, rate 1, stops on 403) + import_exports
├── tests/                         <- pytest: devig, Kelly, Markov, leakage, staking, ET/AEDT board, residual, injury ids,
│                                     prospective CLV, agent-brief consistency (test_agent_briefs.py), frozen files
├── data/{raw,processed,cache,external,odds_snapshots}/   (gitignored)
└── reports/{nba,tennis_atp,tennis_wta,edges,audit,proposals}/  (generated; reports/prospective/ is gitignored)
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
| SofaScore | `data_connectors/sofascore/` (import-only layer for the external SofaScore Scraper) | Returns 403 from this cloud environment; nothing collected here. User-reported local archive: 8 snapshots, 2 NBA events. See its README for price classes (`opening` / `snapshot` / `prematch_unknown_time` / `live`; never `closing`). |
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

# live candidate scans (paper only) -> reports/edges/latest_<sport>.md   (--mode mock = zero quota, synthetic)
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
live tennis flags as low-confidence until prospective CLV (`markets/prospective.py`, ladder above) says otherwise. CLV in the
backtest is mechanical (Bet365 and the close are both near-close prices); net units is the test.

## Agent workflow

One owner per output file; the other agents only read it. Every hand-off is a file, never a prose-only claim, and
states its evidence class.

| Step | Owner | Runs | Writes (only this owner writes these) | Stops the chain when |
|---|---|---|---|---|
| 0 | data-scout | `scripts.live_slate --json` (0 credits) | `reports/data_health.md` § feeds | `errors` non-empty or ESPN/Odds API unmatched |
| 1 | data-scout | refresh + validate data (`stats_loader`, `tennis.ingest`, `--rebuild`); collector health | `reports/data_health.md`, `data/processed/` | duplicates, cutoff violations, dead feed |
| 2 | modeler | only on a requested model change: refit + `scripts.run_backtest` | `reports/<sport>/latest.md`, the `CLAUDE.md` baseline table | leakage guard fires; log loss worse than baseline |
| 3 | market-analyst | `scripts.find_edges` (manual) | `reports/edges/latest_<sport>.md`, `reports/edges/bets_log.csv` (legacy paper log) | no sharp anchor; STALE snapshot (> 15 min) |
| 4 | auditor | gates review, leakage audit, re-score with `scripts.run_backtest --out reports/audit/backtest` | `reports/audit/` (incl. `latest.md`, `backtest/`) | any BLOCK; veto on any claim above the ladder |
| — | scheduled collector (owned by the auditor) | `scripts.collect_odds` every 5 min; `scripts.prospective_report` weekly | `data/odds_archive.db`, `reports/prospective/weekly_<wk>.md` | — |

- **Odds API calls:** the collector (`config/collection.json`) owns the scheduled budget. A manual scan by the
  market-analyst checks `x-requests-remaining` first and never goes below `reserve_credits`. Only one agent calls
  `/odds` per slate. Fresh manual calls are logged (`fetch_log` status `manual`).
- **Leakage:** data-scout enforces cutoffs at ingest; auditor verifies independently. Neither edits model code.
- **Backtests:** the modeler writes `reports/<sport>/latest.md`; the auditor re-scores into `reports/audit/backtest/`
  (never the modeler's file) and never passes `--rebuild` (it rewrites `data/processed/`).
- **Weekly report:** written only by the scheduled `scripts.prospective_report` job (the auditor runs it by hand only
  when no scheduled job exists). Everyone else reads it or queries the archive read-only.
- **CLV evidence:** only the auditor reports it, only from `markets/prospective.py`. The market-analyst never
  reports CLV or ROI as evidence.
- **Paper ledgers:** `data/odds_archive.db` `predictions` (canonical, written by the collector) and
  `reports/edges/bets_log.csv` (legacy manual scans, kept, not counted toward the ladder).
- **Frozen files:** no agent edits them; `tests/test_frozen.py` detects any edit (see "Frozen production").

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
  (`residual.fit_move`) waits for live snapshots on the `config/collection.json` schedule (Odds API T-360 and T-5;
  ESPN NBA T-360/60/30/15/5).
- **Retirement rules** in `config/settlement_rules.json` are unverified defaults.
