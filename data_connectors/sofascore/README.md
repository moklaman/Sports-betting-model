# SofaScore Scraper integration (external source, import-only)

The scraper ([tunjayoff/sofascore_scraper](https://github.com/tunjayoff/sofascore_scraper), v3.2.0, AGPL-3.0) is a
**separate tool** in its own checkout and virtualenv. None of its code is in this repository. This package only reads
its exports.

| Path | Role |
|---|---|
| `config/sofascore.toml` | scraper config: rate 1 req/s, `slices = ["core","odds"]` (odds is OFF by default in the scraper), provider 1 (bet365), NBA = tournament 132. ATP = category 3, WTA = category 6: each ATP/WTA event is its own tournament, so add `[[follow]]` blocks per event. |
| `exports/` | `ssc export` output (gitignored) |
| `normalizer.py` | export rows → long odds rows with a price class |
| `validator.py` | pre-import checks + coverage table |
| `importer.py` | writes `sofascore_events` / `sofascore_odds` in `data/historical.db` (INSERT OR IGNORE, separate tables). Also provides point-in-time access. |
| `scripts/sofascore/run_collection.py` | `ssc doctor --live` → dry run → (`--go`) small fetch → export. Stops on 403 / exit 4. |
| `scripts/sofascore/import_exports.py` | validate + import + `reports/sofascore_coverage.md` (`--dry-run` writes nothing) |

## What the export actually contains (from the scraper's schema, `OddsLine`)

One row = one outcome × one market × **one snapshot read** × **one provider**:
- `decimal`: the price at the moment of the read (`fetched_at_utc`).
- `initial_decimal`: the price SofaScore labels as the provider's opening price (`initialFractionalValue`). It has **no time**.

The scraper reads pre-match odds only inside a 7-day window before the start, at most every 30 min (`max_age`), plus
once after the end. So:
- **Future matches** collected while the scraper runs give genuine timestamped pre-match snapshots.
- **Past matches** (a backfill) give one post-event read only: an untimed opening price and a final pre-match price
  of unknown time. **No historical timestamped series** comes from a backfill.

## Price classes (never inferred from row order)

| price_type | rule |
|---|---|
| `live` | market `is_live` = true |
| `opening` | `initial_decimal` of a pre-match market. The opening is source-labelled, with time unknown (`timestamp_quality = source_labelled_opening_time_unknown`). |
| `snapshot` | `decimal` read **before** the scheduled start: timestamped, usable point-in-time |
| `prematch_unknown_time` | `decimal` of a pre-match market read at or after the start, or with no read time. It is **never** called closing. |
| `unknown` | `is_live` missing and the time does not settle it |

There is no `closing` class: nothing in the export proves when a market was suspended. Providers are never merged.
A missing `provider_name` stays NULL, and the `provider_id` is kept.

Point-in-time use: `importer.prices_known_before(t)` returns only `snapshot` rows read before both `t` and the start.
Untimed classes need `importer.prices(("opening",))`, an explicit opt-in, and must be labelled as such in any backtest.
Each provider is one retail book (bet365 by default). SofaScore odds are **not** a sharp anchor.

## Status (2026-12-03)

- Installed in `/home/user/ext/sofascore_scraper/.venv` (session-local). `ssc config validate` passes on `config/sofascore.toml`.
- `ssc doctor --live` (one request, rate 1): **SofaScore refused with HTTP 403**. The scraper's next step would be
  its headless-browser challenge handling (patchright Chromium). That browser could not be downloaded here, and
  running the challenge step from this cloud session was denied by the session's permission policy.
- **No NBA/ATP/WTA sample was collected**, so nothing was validated or imported, and no coverage numbers exist.
- The importer is tested only on a **synthetic** fixture (`tests/fixtures/sofascore_synthetic`, `tests/test_sofascore_import.py`).

To collect, run the scraper on a machine where SofaScore answers, e.g. your own computer:

```bash
SSC=/path/to/sofascore_scraper/.venv/bin/ssc python -m scripts.sofascore.run_collection --tournament 132 --season <id>
```

Read the dry-run cost, then add `--go`. Then run:

```bash
python -m scripts.sofascore.import_exports --odds <odds.jsonl> --events <events.jsonl> --dry-run
```

Import for real only after the validation table passes.
