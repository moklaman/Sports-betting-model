# Research programme

Autonomous champion/challenger research on the NBA, ATP and WTA win-probability models. Production is frozen and
untouched (`tests/test_frozen.py`). Start here:

| File | What |
|---|---|
| `SESSION_STATE.md` | Checkpoint: read first on restart |
| `PROTOCOL.md` | Pre-registered validation, promotion and audit rules |
| `DATA_INVENTORY.md` | Every dataset, its coverage, missing data, timestamp reliability and limits |
| `EXPERIMENT_REGISTER.md` | Every experiment and its outcome (table generated from `experiments/`) |
| `CHAMPION_MODELS.md` | Current experimental champions per sport (`champions.json` is the machine state) |
| `RESEARCH_LOG.md` | Narrative: what was tested, why, and what was decided |
| `RESEARCH_ROADMAP.md` | Prioritised hypotheses per sport |
| `HOLDOUT_LOG.md` | Every read of the 2026 holdout (none so far) |
| `lib/` | Harness: `frames`, `run` (walk-forward + checkpoints), `evaluate`, `audit`, `cycle`, `xbuild` (experimental features) |
| `experiments/<id>/` | `run.py`, `spec.json`, `status.json`, `results.json`, `by_period.csv`, `audit.json` |
| `derived/` | Gitignored: cached frames and predictions (regenerable) |
