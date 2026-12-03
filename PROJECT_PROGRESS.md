# Project progress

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
