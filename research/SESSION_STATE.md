# Session state (checkpoint; read this first on restart)

Updated: 2026-12-04, end of the S2 write-up (S3 starting).

| Field | Value |
|---|---|
| Last completed experiment | E021. S1: E000–E013 plus 2 holdout reads; S2: E014–E021 plus 2 holdout reads |
| Current experiment | S3: none running |
| Champions | NBA `E009_nba_availability/miss1` · ATP `E020_atp_newcomer/welo_new150` (holdout not consistent) · WTA `E018_wta_newcomer_rating/delta150` (`champions.json`) |
| Best validated results | WTA WElo + newcomer: holdout **confirmed** Δ −0.0042 [−0.0058, −0.0024] vs production. NBA availability: holdout consistent Δ −0.0027 (CI spans 0). None adds information to the market |
| Holdout accesses | 4 (E009 NBA, E003 WTA, E018 WTA, E020 ATP). Those arms may not be read again (`HOLDOUT_LOG.md`) |
| Next experiments | 1. N9b: per-player box stats from cached ESPN summaries (live path for P3). 2. A2d: ATP regime model trained on masked rows. 3. W9: WTA level-weighted K. See `RESEARCH_ROADMAP.md` |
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
