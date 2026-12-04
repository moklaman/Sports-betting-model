# Project progress

## 2026-12-04: verification of the workflow audit, and fixes

- A code-level verification of `bf6a33b` found 3 CLV defects, 2 coordination gaps and 5 inaccurate statements in the
  audit report. All are fixed; see `reports/agent_workflow_audit.md` § "Post-implementation verification".
- **CLV** (`markets/prospective.py`):
  - the close is the latest snapshot whose sharp quote is valid after the devig;
  - same sharp rule as the decision (Pinnacle, else the Betfair mean);
  - lead time is measured from the latest known start, and a near close needs 0 < lead ≤ 30;
  - void bets are excluded from `ladder_n`.
- **Credits:**
  - fresh `/sports` quota every pass;
  - manual `find_edges` calls are logged as `manual`; they count against the reserve, not the daily cap;
  - `COLLECTOR_SETUP` credit maths corrected (350, not 500, sit above the reserve).
- **Coordination:**
  - `run_backtest --out` lets the auditor re-score without overwriting the modeler's report;
  - the weekly report has a single writer (the scheduled job);
  - frozen production files are hash-checked (`config/frozen_manifest.json`, `tests/test_frozen.py`).
- **Claims:**
  - scan reports say "candidate scan, paper only", with snapshot age and a STALE banner;
  - backtest, simulation and market reports carry a HIST-untimed banner (`shared/evidence.py`).
- **Tests:** 68 pass (9 new CLV/credit tests, extended doc-consistency checks, frozen-file test).
- **Unchanged:** production models, `MODEL_WEIGHT`, `MIN_EV`, gates, staking and all data.
  - The manifest confirms the frozen files match `05a10a8`.
  - Only exception: `shared/backtest.py` gained a report-directory override, default behaviour unchanged.

## 2026-12-04: multi-agent workflow audit

- Full findings: `reports/agent_workflow_audit.md`. It lists 11 contradictions, 6 hand-off issues, the evidence
  classes, the claim ladder and the CLV definition.
- **`CLAUDE.md`** changes:
  - a "Current status" block (no approved strategy; market beats the models; holdout −8.4u over 151 bets);
  - rule 9 (cache staleness and the credit reserve);
  - rules 10–11 (evidence classes and claim ladder);
  - an "Evidence and claims protocol" section (classes, ladder, frozen production with dated proposals, canonical
    CLV);
  - an agent workflow table with one owner per output file.
- **Agent briefs:** all four were rewritten or edited to match.
  - auditor: verdicts are now LOG AS PAPER / LOG WITH WARNINGS / BLOCK; it gains `Write` and owns
    `reports/audit/latest.md` and CLV; it has a claim veto.
  - market-analyst: outputs are candidates only, it follows the credit reserve, and it makes no CLV/ROI claims.
  - data-scout: owns collection health.
  - modeler: corrected the NBA residual fact; production is frozen; no re-optimising history.
- **CLV evaluation** (`markets/prospective.py`, evaluation only):
  - no close is read before the event starts;
  - the fair close is the last later snapshot that has a sharp quote;
  - one devig per decision;
  - a `near_close` flag (≤ 30 min); the weekly report's label counts near closes.
- **Tests:** 3 new prospective tests plus `tests/test_agent_briefs.py` (doc ↔ code consistency). 50 pass.
- **Unchanged:** production models, `MODEL_WEIGHT`, `MIN_EV`, gates, staking and all data.

## 2026-12-03: prospective odds collection and CLV paper trading

### Phase 1 audit (against commit 05a10a8)
- Local HEAD matched the remote branch, and the working tree was clean before this phase.
- `ODDS_API_MODE=cache` with no TTL reuses an /odds response indefinitely, so a repeated scan prices stale odds. The
  snapshot time stays honest. The collector uses live mode with TTL = `min_interval_seconds_same_key` instead.
- `markets/clv.py` takes the last sharp snapshot before the start as the "close", which can be the bet's own snapshot
  (CLV = 0, not independent). The new `markets/prospective.py` requires a strictly later pre-match snapshot and
  records its lead time.
- `reports/edges/bets_log.csv` holds 1 paper bet (POR, sportsbet 1.28). It is preserved as is and not migrated.
- The Odds API (au,eu) has no Bet365. Pinnacle priced only 3 of 7 NBA games. Betfair AU, Sportsbet, TAB and
  Ladbrokes AU are on every event.
- ESPN core odds (DraftKings, free) give genuine observed NBA snapshots. ESPN's "open" has no time and is stored as
  `source_labelled_open`.

### Built
- `config/collection.json`: offsets, tolerances, credit cap (12/day) and reserve (150). Odds API at T-360 and T-5;
  ESPN NBA at T-360/60/30/15/5.
- `data_connectors/odds_archive.py`: `data/odds_archive.db` (snapshots, events, fetch_log). Append-only; UTC and
  Sydney fetch timestamps; pre-match/in-play flag; refuses synthetic data. Legacy `data/odds_snapshots/*.csv` were
  imported without modification (492 rows).
- `scripts/collect_odds.py`: one pass that collects only due slots for upcoming events, then runs paper trading.
  Supports `--dry-run` and `--loop`.
- `markets/prospective.py`: decisions use the first snapshot at least 30 minutes before the start, only if it is no
  more than 15 minutes old. The production pipeline is unchanged. Also: ESPN settlement, and CLV against the
  independent later close (% and log-odds, fair and same-book).
- `scripts/prospective_report.py`: writes `reports/prospective/weekly_<week>.md` with evidence labels.
- `docs/COLLECTOR_SETUP.md`: cron, launchd and Task Scheduler setup for your own machine.
- `tests/test_prospective.py`: 7 tests.
- Credits used this phase: 0.

### Status
- 0 paper decisions so far. The only snapshot was 67 minutes old, so the decision was `skipped_stale`.
- Every metric is INSUFFICIENT until 50 settled bets. Nothing should be read as an edge before 200.

### Next
1. Run the collector every 5 minutes on an always-on machine (docs/COLLECTOR_SETUP.md).
2. Read the weekly report; check slot completion and failures first, CLV second, and ROI last.
3. Optional: Betfair Exchange API (free with an account and app key) for a second sharp source; SofaScore from a
   home connection for Bet365.

## 2026-12-03: historical audit, simulation and SofaScore integration

### Done

**Git**
- `feature/market-edge-upgrade` was pushed (7b73d56) without a force push.
- Note: the GitHub repository is **public**. For that reason, ledger CSVs and all data stay out of git.

**Data**
- ESPN NBA history: 4,589 games and per-book open/close moneylines for 4,286 of 4,292 real games (2023-10 → 2026-12). Free, cached.
  - Source: `data_connectors/espn_nba_history.py`.
  - Audit: `reports/nba_historical_data_audit.md`.
- Unified local SQLite DB `data/historical.db` (`sim/history_db.py`) holds events, results and odds.
  - Price types are kept separate: `open`, `close`, `prematch_unknown_time`, `aggregate_*`.
- **Bug fix:** the 2026 Australian Open (127 ATP matches) was missing from training. Fixed in `tennis/ingest.py`; see `reports/tennis_historical_data_audit.md`.

**Simulation (`sim/`)**
- Point-in-time walk-forward predictions for NBA, ATP and WTA.
- The full ledger follows production rules: blend, gates, staking, settlement.
- 896 strategy configs and 22 model variants were tried, all on the development period only (see `reports/optimization_experiments.csv`).
- Nested monthly selection was run, then a single 2026 holdout evaluation.
- Reports: `reports/{nba,atp,wta}_backtest.md`, `combined_performance.md`, `final_model_recommendation.md`, `training_audit.md`, `data_acquisition_audit.md` and `charts/`.

**Decision**
- **Production unchanged.** The market beats every model on log loss.
- The production holdout lost 8.4u over 151 bets.
- No robust positive result was found.

**SofaScore**
- The SofaScore Scraper 3.2.0 was installed as a separate tool (`/home/user/ext/sofascore_scraper`, session-local).
- Its config validates (`data_connectors/sofascore/config/sofascore.toml`).
- Import/normalise/validate layer: `data_connectors/sofascore/`, `scripts/sofascore/`.
  - It is tested on a **synthetic** fixture only.
  - Testing found and fixed a text-vs-time comparison bug that would have leaked post-start snapshots.
- **No SofaScore data was collected.** `ssc doctor --live` got HTTP 403. The scraper's browser-challenge fallback could not run here: the Chromium download was blocked, and the challenge step was denied by this session's permission policy.
- Historical (backfill) SofaScore odds would only be untimed (a source-labelled opening plus a post-event read). Timestamped snapshots exist only for matches collected before they start.

**Credits**
- Odds API: 0 credits used in this phase (489 remained at the last pull). No paid services.

### Next

1. Run the SofaScore collection on your own machine:
   ```bash
   python -m scripts.sofascore.run_collection --tournament 132 --season <id>
   ```
   Check the dry-run cost, then add `--go`. Import with `--dry-run` first.
2. Accumulate live timestamped snapshots (Odds API au,eu h2h, already cached) for ≥ 200 bets of CLV.
3. Optionally create a free DunkAPI key for a second NBA odds source.
4. Verify Bet365 retirement rules (`config/settlement_rules.json`).
