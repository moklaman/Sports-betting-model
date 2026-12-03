# Data acquisition audit (2026-12-03)

Rules followed:
- Only free endpoints were used, and nothing paid.
- Odds API credits were not used for history.
- Every response is cached under `data/cache/` and never re-downloaded.
- No access control was bypassed by this session.

| Source | What it gives | Free? | Status here | Used |
|---|---|---|---|---|
| ESPN site API: NBA scoreboard/summary | NBA games, scores, tip times (2023-10 → 2026-12) | yes, public, no key | OK | **yes**: 4,589 games |
| ESPN core API: `/events/{id}/competitions/{id}/odds` | per-book moneyline **open + close** (US books, no timestamps) | yes, public, no key | OK | **yes**: 4,286 of 4,292 completed reg/PO/play-in games. The 6 missing are All-Star exhibitions. |
| ESPN tennis scoreboards | ATP 2026 / WTA 2021-26 results + start times | yes | OK | yes (results). ESPN tennis odds: **0 items** |
| TML-Database (GitHub) | ATP 2000 → Jan 2026 with serve stats | yes | OK | yes |
| tennis-data.co.uk xlsx | ATP/WTA 2024-26 pre-match B365 / PS / BFE / Max / Avg, no timestamps | yes (site) | files **supplied by user**. Automated download of 2020-23 returned Cloudflare 403 stubs, which were deleted and not bypassed. | yes |
| The Odds API v4 | live odds only | free tier for /odds, /sports, /events. The historical endpoint is **paid** and was not used. | 489 credits left at last pull. **0 credits used in this phase.** | live only |
| SofaScore (www/api.sofascore.com) direct | odds per provider | public site; no official API terms reachable | **HTTP 403** to automated requests | no |
| SofaScore Scraper 3.2.0 (tunjayoff, AGPL) | normalized odds exports: snapshot price + source-labelled opening price; one provider per read; bet365 default | free, self-hosted | installed. `ssc doctor --live` returned **HTTP 403**. Its browser-challenge fallback could not run here: the browser download was blocked and the challenge step was denied by the session permission policy. **No data.** See `data_connectors/sofascore/README.md`. | importer built, synthetic-tested only |
| DunkAPI (dunkapi.com) | NBA data incl. `get_odds` ("backtest NBA closing lines") | free tier 500 credits/month, no card (verified on its pricing page) | reachable. **Needs a user-created account + key**; not created. | no |
| HoopsAPI (www.hoopsapi.com) | NBA API | unknown | DNS does not resolve (502 connect_unreachable) | no |
| Kaggle / Hugging Face datasets | historical odds dumps | free with an account | hosts not on the allowlist; downloads need accounts and licence review | no |
| Oddize, MoviOdds | odds APIs | not verified free | not reachable / not tested; no free historical tier confirmed | no |
| stats.nba.com (`nba_api`) | on/off splits | free | times out from this environment | no (ESPN ± fallback) |

## Paid services

None were used, and no subscriptions or credits were purchased.

## Gaps that remain

| Gap | Detail |
|---|---|
| Sharp NBA prices | No Pinnacle/Betfair NBA history. ESPN's books are US retail books. From the 2024 playoffs, ESPN carries ONE book (ESPN BET, then DraftKings from 2025-26). |
| Odds timestamps | No timestamped pre-match odds history for any sport. ESPN open/close and tennis-data prices have unknown times. |
| Pinnacle tennis after Jan 2026 | tennis-data has no PS after Jan 2026. The Betfair Exchange (BFE) price is used as the anchor instead. |
| Tennis odds 2020-23 | Not obtained (Cloudflare). |
| SofaScore snapshots | Would only accumulate going forward, from a machine SofaScore answers. A backfill gives untimed prices only (see the SofaScore README). |
