# NBA historical data audit (ESPN, 2023-10 → 2026-12)

Source: `data_connectors/espn_nba_history.py`.
- Cached raw responses live under `data/cache/`.
- Outputs are `data/processed/nba/espn_hist_games.csv` and `espn_hist_odds.csv`, loaded into `data/historical.db` (`sim/history_db.py`).

## Games

| | count |
|---|---|
| ESPN events fetched (Oct 2023 → 3 Dec 2026, season months) | 4,589 (regular 4,037 · preseason 283 · playoffs 251 · play-in 18) |
| completed regular / playoff / play-in | 4,292 |
| with ESPN moneyline odds | **4,286 (99.86%)** |
| without odds | 6. All are All-Star exhibitions (2024-02-18, 2025-02-16, 4 × 2026-02-15 Stars/Stripes/World), not real games. |
| matched to the model's game table (date ET + home + away; winner cross-checked, 0 conflicts) | 3,794 predicted rows from 2024-01-01 (the first 3 months seed the ratings) |
| duplicate game ids / duplicate odds rows | 0 / 0 |

## Odds coverage per season (completed games / with odds; median books per game)

| Season | Regular | Playoffs | Play-in | Books |
|---|---|---|---|---|
| 2023-24 | 1,232 / 1,231 | 82 / 82 | 6 / 6 | regular season median **11**. Books: ESPN BET, DraftKings, MGM, Unibet, BetfairSportsbook, Titanbets, Caesars (NJ/TN/CO), SugarHouse, PointsBet. Playoffs: 1 book. |
| 2024-25 | 1,234 / 1,233 | 84 / 84 | 6 / 6 | **1** (ESPN BET) |
| 2025-26 | 1,235 / 1,231 | 85 / 85 | 6 / 6 | **1** (DraftKings) |
| 2026-27 to date | 322 / 322 | – | – | **1** (DraftKings) |

- Excluded from ESPN's provider list:
  - accuscore and betegy, which are prediction services, not books (4,964 rows);
  - "Live Odds" providers, which are in-play.
- Price checks:
  - Decimal prices range from 1.01 to 26.0, none ≤ 1.
  - Two-way overround: median 4.3%, 1st–99th percentile 1.75%–6.4%.
  - 2 book-games fall outside [-2%, 15%] and are dropped from devig.

## Price timing (as stored)

| price_type | meaning | timestamp |
|---|---|---|
| `open` | the book's opening moneyline | **unknown** (`timestamp_quality = unknown`) |
| `close` | the book's closing moneyline | **unknown** |

- Open and close are never mixed.
- The simulation's "open" scenario assumes a bet at the opening line. That line existed at some unknown time before tip. CLV is measured against the consensus close, which is later by construction.
- No intraday snapshots exist.

## What this does and does not support

| | |
|---|---|
| **Supports** | out-of-sample market log loss / Brier; a market-residual NBA model (now trainable); line-movement CLV (open → close) per game |
| **Does not support** | a sharp anchor (no Pinnacle/Betfair); multi-book "best price beats the sharp fair" tests after June 2024 (one book only); historical injury/lineup gates (no historical injury snapshots) |
