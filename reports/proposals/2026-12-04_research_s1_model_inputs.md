# Proposal (2026-12-04): model-input changes from research session S1

Status: **proposal only. Nothing is deployed.** Production files, `MODEL_WEIGHT`, `MIN_EV`, gates and staking are
unchanged and hash-checked (`tests/test_frozen.py`). Only the user can approve. Per CLAUDE.md, an approved change is
judged **only on data collected after this date**.

All evidence is in `research/`: protocol, register and holdout log. Development numbers are walk-forward on
`HIST-timed` results; market numbers are `HIST-untimed`. None of these changes beats the market or adds information to
the untimed close, so **none is evidence of a betting edge**. They are probability-quality improvements.

## P1. WTA: weighted Elo inputs with a newcomer starting rating (recommended)

*Updated in session S2 (same day): P1 now includes the newcomer offset, which was confirmed on the holdout.*

- **Change:** in the WTA model:
  - replace `elo_diff`/`selo_diff` with weighted-Elo equivalents, where each update is multiplied by the winner's
    share of games (Angelini, Candila & De Angelis 2022);
  - start a player first seen after a 180-day burn-in at 1500 − 150 instead of 1500 (overall, and on each new surface).
  The parameter count is unchanged. Reference implementation: `research/lib/xbuild.py:tennis_welo`
  (`newcomer_delta=150`).
- **Evidence:**

  | Test | Result |
  |---|---|
  | Development, WElo (E003) | Δlogloss −0.0023, CI97.5 [−0.0034, −0.0013], better in 3/3 years |
  | Development, + newcomer offset vs WElo (E018) | Δ −0.0015, CI98.3 [−0.0022, −0.0007], better in 3/3 years |
  | Holdout 2026, WElo, single pre-registered read | Δ −0.0034 vs production, CI95 [−0.0043, −0.0025], better in 11/12 months |
  | Holdout 2026, WElo + newcomer, single pre-registered read | Δ −0.0042 vs production, CI95 [−0.0058, −0.0024], better in 11/12 months |
  | K-only control (E012) | No gain: the effect is margin information, not a smaller K |
  | δ grid (E019) | 200 ≈ 150; 250 and 300 worse. δ = 150 kept (chosen first) |

- **Prospective test:** on WTA matches settled after approval, the paired log-loss difference (new − current) has its
  CI90 below 0 after ≥ 1,000 matches.
- **Not proposed for ATP:** the same change passed on ATP development data (E020, −0.0005) but was not consistent on
  the 2026 holdout (+0.0001).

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
- **Live data path (S3, E022):** the minutes-only signal was not enough (E021), but the cached ESPN summaries already
  hold the full per-player box line. Game Score built from them agrees with the play-by-play table on the 90 games
  both sources cover (r 0.9999; feature r 0.997). ESPN athletes are mapped to NBA ids by stat line, then by name
  (`research/lib/espn_box.py`).
- **Holdout with the ESPN path** (2026 games without play-by-play, n 353, single read): Δ −0.0062, CI95
  [−0.0117, +0.0075]. Consistent with development, not confirmed.
- **What approval would change:** the production ESPN summary parser would keep the full box line, and `nba/features`
  would gain `avail_loss_diff` (one extra input to the NBA logistic). Prospective test: paired log-loss difference on
  NBA games settled after approval, CI90 below 0 after ≥ 1,000 games (about one season), plus the claim ladder for
  anything market-related. The market stays far ahead (0.566 vs 0.599 on 2026 rows).

## P4. ATP: inputs for ESPN rows that lack rank, serve and BP data (for discussion, did not pass)

- **Finding:** all 2026 ATP rows come from ESPN. When production fills the missing rank neutrally, the simulated cost
  is 0.004–0.011 log loss per year, and the model becomes under-confident (slope 1.06–1.17).
- **Evidence for a fix:** a model without `log_rank_ratio`/`minutes7_diff`, with weighted Elo, recovers −0.0025
  (CI97.5 [−0.0047, −0.0005]) over 4 simulated years (E011).
- **Why it did not pass:** the pre-registered ECE criterion failed narrowly (0.0158 against 0.0153). **Not
  recommended as is.** It is listed because the regime cost itself is a production risk worth knowing.
- **S2 replication (E014):** the frozen E011 specification on untouched years 2018–21 gave Δ −0.0015, CI95
  [−0.0034, +0.0002], better in 3/4 years, and ECE passed. Not replicated under the rule. Over all 8 simulated years
  it is better in 6/8. The direction is consistent, but no single pre-registered test passes. Still for discussion only.
- **Data-path option (S3, needs approval):** rank is the strongest ATP input (standardised coefficient +0.37,
  above Elo's +0.31). The ESPN rankings endpoint is not wired, and calling it on a schedule would be a new external
  collection, so it is not attempted. If approved, weekly ranking snapshots would let 2026+ rows carry a real rank
  instead of a neutral fill. That probably addresses the regime cost more directly than any model change.
