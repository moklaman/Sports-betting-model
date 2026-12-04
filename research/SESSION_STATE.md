# Session state (checkpoint; read this first on restart)

Updated: 2026-12-04, end of session S1.

| Field | Value |
|---|---|
| Last completed experiment | E013 (and E011). Completed in S1: E000–E013 plus two holdout reads |
| Current experiment | none running |
| Champions | NBA `E009_nba_availability/miss1` · ATP `E000_atp/champion` (production replica) · WTA `E003_wta_welo/welo_replace` (`champions.json`) |
| Best validated results | WTA WElo: dev Δ −0.0023, **holdout confirmed** Δ −0.0034 [−0.0043, −0.0025]. NBA availability: dev Δ −0.0028, holdout consistent Δ −0.0027 (CI spans 0). Neither adds information to the market |
| Holdout accesses | 2 (WTA WElo, NBA availability). Those arms may not be read again (`HOLDOUT_LOG.md`) |
| Next experiments | 1. A2c: ATP regime model trained on masked rows. 2. N6b: NBA on/off impact from substitution stints. 3. W7: WTA set-score serve proxy. See `RESEARCH_ROADMAP.md` |
| Proposals for the user | `reports/proposals/2026-12-04_research_s1_model_inputs.md` (P1–P4); production unchanged |
| Research breakthroughs | none (no candidate shows value against the market) |

## Resume instructions

1. Read `PROTOCOL.md` (rules), then this file.
2. An experiment is reproducible with `python -m research.experiments.<folder>.run [sport]`. Its spec pins its
   comparator, and finished years are cached in `research/derived/preds/arms/<hash>/`, so a re-run skips them.
3. Derived data (`research/derived/`: frames, `nba_player_games.pkl`, predictions) is gitignored and regenerable;
   manifests record the input hashes. A fresh container rebuilds it on first use (ATP frame ≈ 70 s; NBA player table
   ≈ 45 s).
4. Audit any experiment again with `python -m research.lib.audit <exp_id>`. Regenerate the register table with
   `python -c "from research.lib import registry; registry.regenerate()"`.
5. Holdout reads go only through `research/lib/holdout.py` (one read per arm, primary metric logged first).
