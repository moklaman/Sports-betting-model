# Proposal (2026-12-04): model-input changes from research session S1

Status: **proposal only. Nothing is deployed.** Production files, `MODEL_WEIGHT`, `MIN_EV`, gates and staking are
unchanged and hash-checked (`tests/test_frozen.py`). Only the user can approve. Per CLAUDE.md, an approved change is
judged **only on data collected after this date**.

All evidence is in `research/`: protocol, register and holdout log. Development numbers are walk-forward on
`HIST-timed` results; market numbers are `HIST-untimed`. None of these changes beats the market or adds information to
the untimed close, so **none is evidence of a betting edge**. They are probability-quality improvements.

## P1. WTA: weighted Elo inputs (recommended)

- **Change:** in the WTA model, replace `elo_diff`/`selo_diff` with weighted-Elo equivalents, where each update is
  multiplied by the winner's share of games (Angelini, Candila & De Angelis 2022). Same parameter count.
  Reference implementation: `research/lib/xbuild.py:tennis_welo`.
- **Evidence:**

  | Test | Result |
  |---|---|
  | Development (E003) | Δlogloss −0.0023, CI97.5 [−0.0034, −0.0013], better in 3/3 years |
  | Holdout 2026, single pre-registered read | Δ −0.0034, CI95 [−0.0043, −0.0025], better in 11/12 months |
  | K-only control (E012) | No gain: the effect is margin information, not a smaller K |
  | Variants (E012) | No further gain |

- **Prospective test:** on WTA matches settled after approval, the paired log-loss difference (new − current) has its
  CI90 below 0 after ≥ 1,000 matches.

## P2. WTA: remove duplicated 2022 matches (data fix)

- **Defect:** `data/processed/tennis/wta_matches.csv` holds 481 matches twice, with p1/p2 swapped and a new
  `order_key`, mostly from Jan–Mar 2022. Elo, fatigue and form count them twice.
- **Change:** de-duplicate by `match_key` in `tennis/ingest.py` (keep the first).
- **Evidence:** E002 / E007: −0.0004 with 3/3 years better, in each of two tests. The CI spans 0 because the
  duplicates are old. Recommended because the data are wrong, not because of the size of the gain.

## P3. NBA: player-availability input (needs a live data path first)

- **Change:** add `avail_loss_diff`, the top-8 rolling Game Score of each team's recent rotation lost to players absent
  from its previous game (`research/lib/xbuild.py:nba_avail`, `research/lib/nba_players.py`).
- **Evidence:**
  - Development (E009): Δ −0.0028, CI97.5 [−0.0054, −0.0001], 3/4 years.
  - Holdout Jan–Jun 2026: Δ −0.0027, CI95 [−0.0087, +0.0058]. Consistent, not confirmed.
  - Variants (E013) give no further gain.
- **Blocker:** the feature comes from cdn.nba.com play-by-play, which stops in May 2026. Live use needs the same
  participation signal from the ESPN player box (`data/processed/nba/espn_player_box.csv`, 2026-04 →). That path is
  neither built nor validated, so the input is 0 for 2026-27 games until it exists.

## P4. ATP: inputs for ESPN rows that lack rank, serve and BP data (for discussion, did not pass)

- **Finding:** all 2026 ATP rows come from ESPN. When production fills the missing rank neutrally, the simulated cost
  is 0.004–0.011 log loss per year, and the model becomes under-confident (slope 1.06–1.17).
- **Evidence for a fix:** a model without `log_rank_ratio`/`minutes7_diff`, with weighted Elo, recovers −0.0025
  (CI97.5 [−0.0047, −0.0005]) over 4 simulated years (E011).
- **Why it did not pass:** the pre-registered ECE criterion failed narrowly (0.0158 against 0.0153). **Not
  recommended as is.** It is listed because the regime cost itself is a production risk worth knowing.
