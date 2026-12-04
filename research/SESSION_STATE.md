# Session state (checkpoint; read this first on restart)

Updated: 2026-12-04, session S1.

| Field | Value |
|---|---|
| Last completed experiment | E003 (WElo; WTA promoted, ATP rejected) |
| Current experiment | none running |
| Champions | NBA `E000_nba/champion` · ATP `E000_atp/champion` · WTA `E003_wta_welo/welo_replace` (`champions.json`) |
| Best validated result | WTA WElo: dev Δlogloss −0.0023 vs the production replica (CI97.5 [−0.0034, −0.0013]); not market-beating |
| Holdout accesses | 0 (`HOLDOUT_LOG.md`) |
| Outstanding hypotheses | `RESEARCH_ROADMAP.md` (next: A2 ATP 2026-regime, calibration A3/W3/N3, N2 Elo-offset) |
| Proposals for the user | WTA duplicate-row data fix (E002); WTA WElo (research champion, not yet holdout-checked) |

## Resume instructions

1. Read `PROTOCOL.md` (rules), then this file.
2. An experiment is reproducible with `python -m research.experiments.<folder>.run [sport]`. Its spec pins its
   comparator, and finished years are cached in `research/derived/preds/arms/<hash>/`, so a re-run skips them.
3. Derived matrices (`research/derived/frames/*.pkl`) can be deleted and regenerated; each one has a manifest of input
   hashes. `research/derived/` is gitignored.
4. Audit any experiment again with `python -m research.lib.audit <exp_id>`. Regenerate the register table with
   `python -c "from research.lib import registry; registry.regenerate()"`.
