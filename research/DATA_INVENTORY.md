# Historical data inventory

Inspected record by record on 2026-12-04 (session S1). All originals are **read-only** for research. Derived matrices
live in `research/derived/`, which is gitignored and regenerable, and each one carries a manifest of input hashes.

Evidence classes follow CLAUDE.md: `HIST-timed`, `HIST-untimed`, `LIVE`, `ASSUMPTION`, `SYNTHETIC`.

## Results and statistics

| Dataset | Location / format | Coverage (inspected) | Records | Features | Missing data | Timestamps | Suitability |
|---|---|---|---|---|---|---|---|
| ATP matches (TML, Sackmann schema) | `data/processed/tennis/atp_matches.csv` (`source=tml`); raw `data/raw/tennis/atp/<year>.csv` | 2000-01 → Jan 2026 | 77,948 | ranks and points (1% null), serve/return stats `svpt/1stIn/1stWon/2ndWon/SvGms/bp*` (8% null), hand, height, age, seed, entry, score, minutes | entry 84%, seed 69%, minutes 12% | `tourney_date` = tournament **start**; `est_date` = start + round offset (estimate) | **Primary ATP training data**: full features through Jan 2026 |
| ATP 2026 (ESPN) | same file (`source=espn_atp`) | 2026 | 2,499 | results, score, round; hand 95% | **rank 100% null, serve stats 100% null, height 100% null**; surface inferred (`surface_method` calendar/keyword) | ESPN match dates | Different data regime from TML: every 2026 ATP row has no ranks or serve stats. **All of it is in the 2026 holdout.** |
| WTA matches (ESPN only) | `data/processed/tennis/wta_matches.csv` | 2021-01 → 2026-11 | 22,679 (2021: 3,152 … 2026: 4,564) | results, score, round, surface | **rank, serve stats, hand, height, minutes, indoor all 100% null**; surface inferred for every row (calendar 68%, keyword 32%) | `est_date` estimate | Elo and fatigue only. Short history (Elo burn-in 2021). Levels: `E` 19,336, `G` 3,343, including 125-level events. |
| ESPN ATP/WTA scoreboard caches | `data/cache/espn_{atp,wta}_sb/` (112 / 723 JSON) | 2026 / 2021-26 | — | raw source of the above | — | fetch-time | Raw only |
| NBA games, play-by-play derived | `data/processed/nba/games.csv`; raw `data/raw/nba/cdnnba_*.tar.xz` | 2020-21 → 2025-26 (incl. playoffs to May 2026) | 7,712 (regular 7,230, playoffs 482) | score, periods, FGA, FTA, OREB, TOV, possessions | none | `tip_utc` = first play-by-play event time (≈ actual tip). **Two string formats mixed** (25 and 32 chars); parse with `format="ISO8601"`. | Primary NBA training data. Raw play-by-play also holds player-level events (not yet used). |
| NBA ESPN games | `data/processed/nba/espn_games.csv` | 2026-04 → now (2026 playoffs, 2026-27) | 461 (443 final) | box totals, 3PA, paint points, officials, venue | 3.9% (unplayed rows) | scheduled `tip_utc` | **Refreshed by the live pipeline**: `find_edges` and `live_slate` with refresh append to it (it changed during a mock scan on 2026-12-04). Treat as live-updated, not frozen history. |
| NBA ESPN history | `data/processed/nba/espn_hist_games.csv` | 2023-10 → 2026-12 | 4,589 | results only | — | scheduled tip | Odds join key |
| NBA ESPN player box | `data/processed/nba/espn_player_box.csv` | 2026-04 → now | 11,789 player-games | minutes, ±, starter | — | — | Too short for training; no earlier player data in processed form |
| NBA ESPN summaries | `data/cache/espn_nba_summary/` (510 JSON) | 2026 | — | box score, officials, injuries at fetch | — | fetch-time | Raw only |
| Historical injuries / availability | `data/external/availability/` | — | **0 (empty)** | — | — | — | **None exists.** Injury effects cannot be trained or backtested. |
| Rankings 2026 / WTA | — | — | none | — | — | — | Not available (ESPN rankings not wired) |

## Market data

| Dataset | Location | Coverage | Records | Timestamp reliability | Class | Use |
|---|---|---|---|---|---|---|
| NBA ESPN core odds | `data/historical.db` `odds` (`source=espn_core_odds`), `data/processed/nba/espn_hist_odds.csv` | 2023-10 → 2026-12 | open 31,200 / close 31,681 rows; 4,285 games | `price_timestamp_utc` **null on 100%**. "open"/"close" are ESPN labels, time unknown. | HIST-untimed | **Books per month: 10–12 until Apr 2024, then 1** (ESPN BET, then DraftKings; 2 in Nov–Dec 2025). Market comparison only; consensus close is a single-book close after mid-2024. |
| Tennis-data.co.uk odds | `data/historical.db` (`source=tennis-data.co.uk`) and `data/external/odds/tennis_{atp,wta}.csv` (from user-supplied `data/raw/odds_hist/*.xlsx`) | 2023-12-31 → 2026-11 | ATP 7,199 / WTA 7,100 matched matches | **None.** `odds_timestamp_utc` is a **placeholder** (match date at 00:00 UTC on 100% of rows), so the odds cutoff check in `tennis/backtest.py:55` passes trivially. | HIST-untimed | Pinnacle on 67/66%, Betfair 38/40%, Bet365 99%. Market log-loss comparison only. |
| Prospective archive | `data/odds_archive.db` | 2026-12-03 → | 492 snapshots, 7 NBA events, 0 predictions | real fetch times | LIVE | Too small for anything yet |
| Legacy live snapshots | `data/odds_snapshots/nba.csv` | 2026-12-03 | one fetch | real | LIVE | Imported into the archive |
| SofaScore | — | — | 0 here (user-reported: 8 snapshots, 2 NBA events, on the user's machine) | — | USER-REPORTED | None |
| Mock fixtures | `data_connectors/fixtures/`, `tests/fixtures/` | — | — | — | SYNTHETIC | Never used for research |

## Existing derived outputs (read-only reference)

`data/processed/sim/{nba,atp,wta}_pred.pkl` hold the Dec-3 point-in-time simulation's OOS predictions: NBA 3,794 rows
from 2024-01; ATP 6,497 and WTA 10,391 from 2024-07. They include 2026, so they touch the holdout and are not used for
selection.

## Regime changes that matter for validation

1. **ATP 2026 = new data regime** (no ranks or serve stats), and it lies entirely in the holdout. Dev folds (TML) never
   see that regime. A model selected on TML years may degrade in 2026; `R-ATP-2` tests this by masking.
2. **WTA**: surface is inferred on every row; rank-based features are impossible; history is 5 years.
3. **NBA**: 2020-21 was a COVID season (Elo burn-in, excluded from training as in production). The NBA odds history
   changes from multi-book to single-book in mid-2024.
4. **Tennis odds**: Pinnacle disappears after Jan 2026 (Betfair only), which changes the market anchor inside the
   holdout.
