# Session state (checkpoint; read this first on restart)

Updated: 2026-12-04, session S3 in progress.

| Field | Value |
|---|---|
| Last completed experiment | E025. S1: E000–E013; S2: E014–E021; S3: E022–E025 |
| Current experiment | none running |
| Champions | NBA `E009_nba_availability/miss1` · ATP `E020_atp_newcomer/welo_new150` (holdout not consistent) · WTA `E018_wta_newcomer_rating/delta150` (`champions.json`) |
| Best validated results | WTA WElo + newcomer: holdout **confirmed** Δ −0.0042 vs production. NBA availability: holdout consistent on pbp games (−0.0027) and, via the ESPN box path, on 2026-27 games (−0.0062); CIs span 0. Live WTA fitness layer validated on dev (E024). None adds information to the market |
| Holdout accesses | 5 (E009 NBA, E003 WTA, E018 WTA, E020 ATP, E022 NBA ESPN path). Those arms may not be read again (`HOLDOUT_LOG.md`) |
| Next experiments | 1. Proposal follow-ups for the user (P1 WTA, P3 NBA now unblocked, A7 ATP rankings needs approval). 2. N7 NBA playoffs (low power). 3. W7 WTA set-score serve proxy. Most cheap dev-only levers are now tested; see `RESEARCH_ROADMAP.md` |
| Proposals for the user | `reports/proposals/2026-12-04_research_s1_model_inputs.md` (P1 updated to WElo + newcomer); production unchanged |
| Research breakthroughs | none (no candidate shows value against the market) |

## Resume instructions

1. Read `PROTOCOL.md` (rules), then this file.
2. An experiment is reproducible with `python -m research.experiments.<folder>.run [sport]`. Its spec pins its
   comparator, and finished years are cached in `research/derived/preds/arms/<hash>/`, so a re-run skips them.
3. Derived data (`research/derived/`: frames, `nba_player_games.pkl`, `nba_player_stints.pkl`, predictions) is
   gitignored and regenerable; manifests record the input hashes. A fresh container rebuilds it on first use (ATP frame
   ≈ 70 s; NBA player table ≈ 45 s).
4. Audit any experiment again with `python -m research.lib.audit <exp_id>`. Regenerate the register table with
   `python -c "from research.lib import registry; registry.regenerate()"`.
5. Holdout reads go only through `research/lib/holdout.py` (one read per arm, primary metric logged first).
6. A full cycle is `research.lib.cycle.run_cycle(...)` (run, compare, audit, promotion rule, register).
