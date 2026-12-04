# Session state (checkpoint; read this first on restart)

Updated: 2026-12-04, session S1.

| Field | Value |
|---|---|
| Last completed experiment | E010 (ATP GBM, rejected). Completed this session: E000–E010 |
| Current experiment | none running |
| Champions | NBA `E009_nba_availability/miss1` · ATP `E000_atp/champion` (production replica) · WTA `E003_wta_welo/welo_replace` (`champions.json`) |
| Best validated results | NBA availability Δ −0.0028 (CI97.5 [−0.0054, −0.0001]); WTA WElo Δ −0.0023 (CI97.5 [−0.0034, −0.0013]). Development only; neither adds information to the untimed market |
| Holdout accesses | 0 (`HOLDOUT_LOG.md`) |
| Next experiments | A2b (ATP regime D + WElo, more simulated years), N6 (availability v2), W5 (WTA level-aware K) — see `RESEARCH_ROADMAP.md` |
| Proposals for the user | WTA duplicate-row data fix; NBA availability input; WTA WElo; ATP regime-aware model (pending A2b) |

## Resume instructions

1. Read `PROTOCOL.md` (rules), then this file.
2. An experiment is reproducible with `python -m research.experiments.<folder>.run [sport]`. Its spec pins its
   comparator, and finished years are cached in `research/derived/preds/arms/<hash>/`, so a re-run skips them.
3. Derived matrices (`research/derived/frames/*.pkl`, `nba_player_games.pkl`) can be deleted and regenerated; each
   one has a manifest of input hashes. `research/derived/` is gitignored.
4. Audit any experiment again with `python -m research.lib.audit <exp_id>`. Regenerate the register table with
   `python -c "from research.lib import registry; registry.regenerate()"`.
