# Tennis historical data audit (ATP, WTA: 2024 → Nov 2026)

## Results / features

| Tour | Source | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| ATP | TML-Database (with serve stats) | 3,159 | 2,861 | 137 (to mid-Jan) |
| ATP | ESPN scoreboard (no serve stats / ranks / surface) | – | – | 2,499 |
| WTA | ESPN scoreboard | 3,678 | 4,034 | 4,564 |

**Bug found and fixed in this audit (`tennis/ingest.py`):**
- The old rule cut TML rows at 2026-01-15 and took ESPN rows only from that date.
- The 2026 Australian Open has an ESPN tourney_date of 2026-01-11, and TML never carried it.
- So all **127 ATP AO 2026 matches were missing** from training, as were the last days of Adelaide and Auckland.
- The fix keeps both sources and drops an ESPN row only when TML has the same player pair within ±21 days. That removed 102 genuine duplicates.
- Match keys of other tournaments are unchanged, so existing joins are stable.

## Odds (tennis-data.co.uk, user-supplied xlsx)

| | ATP | WTA |
|---|---|---|
| tennis-data rows (2024 → 2026-11) | 7,948 | 7,529 |
| joined to our matches (name key, ±5 days, orientation checked) | **7,199 (90.6%)**, was 88.9% before the AO fix | **7,100 (94.3%)** |
| unmatched | 749. Largest: Shanghai 2025 (106; TML carries 63 of its matches); then Slams and Masters spread across rounds (name-format and qualifier differences) | 429, spread evenly (~15/month) |
| retirements / walkovers in the odds rows | 244 / 60 | 231 / 57 |
| Pinnacle (PS) prices | 2024-01 → **2026-01 only** | same |
| Betfair Exchange (BFE) prices | 2025-09 → 2026-11 | same |

**Sharp anchor used:**
- Pinnacle (Shin devig) where available, else Betfair Exchange after 5% commission (Shin).
- From Feb 2026 the anchor is **Betfair only**. That is a regime change, noted in the backtests.

## Price timing

All tennis-data prices are stored as `prematch_unknown_time`: no timestamps, and no opening line.
- The B365 price is described by tennis-data as the pre-match price at the time of collection, close to the start.
- It is **not** treated as an opening price.
- CLV cannot be measured for tennis (there is no earlier price to compare).
- Max/Avg are Oddsportal aggregates (`aggregate_max/avg`), not single books, and are never used as a bettable price.

## Settlement

- `config/settlement_rules.json` (Bet365 `one_set_completed`) is **still unverified**.
- The simulation applies it as written:
  - walkover → void;
  - retirement before one full set → void;
  - retirement after that → stands.
- Every tennis bet carries a WARN for the unverified rule.

## Other checks

| Check | Result |
|---|---|
| ATP duplicate match keys | 7 of 80,447 (team events with repeated pairings) |
| tennis-data rows joined more than 2 days from our estimated date | ATP 662 (TML dates are tournament-start estimates); WTA 0 |
| ATP and WTA kept separate | yes, everywhere: separate files, tables and models |
