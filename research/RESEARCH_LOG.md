# Research log

Newest entries at the bottom. Each entry: what was tested, why, the result and the decision. Numbers are development
walk-forward unless marked; evidence classes as in CLAUDE.md.

## S1 (2026-12-04): set-up, baselines and first cycles

**Set-up.**
- Data inventory: `DATA_INVENTORY.md`.
- Pre-registered protocol: `PROTOCOL.md`, written before any result.
- Harness in `research/lib/`: frames with input-hash manifests, monthly walk-forward with per-year checkpoints,
  paired month-block bootstrap, promotion rule, market-value stacking test, and a programmatic auditor.
- The auditor runs a prefix-invariance leakage test: it rebuilds features on truncated history and requires earlier
  rows to be identical. The `auditor` sub-agent type is not available in this environment, so the audit is a separate
  program that reads only saved artifacts.

**Data finding.** `data/processed/tennis/wta_matches.csv` holds 481 matches twice, with p1/p2 swapped and a different
`order_key`. They are concentrated in Jan–Mar 2022 (AO, Indian Wells, Dubai, Doha, Guadalajara, Monterrey, Adelaide),
with 3 more later. Production Elo, fatigue and form count these matches twice. ATP has 7 repeated keys, mostly
legitimate Davis Cup repeats. The file was not changed.

**E000 baselines.** The production replica on the development folds is the initial champion in every sport. Audit:
PASS for all three, including prefix invariance.

| Sport | Dev log loss | Weakest areas found |
|---|---|---|
| NBA | 0.6250 | 2022-23 (one season of training data): raw Elo 0.6568 beats the model at 0.6710. Raw Elo is also better early in the season. Playoffs 0.655. The gap to the untimed close is 0.025 on market rows. |
| ATP | 0.6123 | 250-level events (0.651) and qualifier-heavy R128/R64 rows. Retirements 0.72 (unavoidable). Calibration slope 0.91 (over-confident). Gap to the close 0.024. |
| WTA | 0.6352 | Only Elo and fatigue inputs. Non-Slam events (`E`) 0.645. Players with 20–49 prior matches. Calibration slope 0.92. Gap to the close 0.031. |

No sport's stats model adds information to the untimed close (stacking test, CIs span 0).

**E001 NBA regularisation** (C ∈ {0.3, 0.1, 0.03, 0.01}, k = 4).
- Best was C = 0.03: Δ −0.00067, CI98.75 [−0.0019, +0.0005]. It was better in 3 of 4 years, with the gain almost
  entirely in 2022-23.
- **Rejected** (CI spans 0). The direction is consistent with the small-sample diagnosis. The real fix is probably a
  longer window or a prior, not C alone.

**E002 WTA dedupe** (in memory).
- Δ −0.00035, CI95 [−0.0013, +0.0007]. Better in 3 of 3 years.
- **Rejected as a model change** (CI spans 0). It remains a **data-correctness fix** that needs the user's approval,
  because research may not edit datasets.
- Auditor note: the dedupe changes 3 players' prior-match counts, which moves 3 rows out of the ≥ 5 filter. The
  auditor now accepts a declared dedupe only when each unmatched row is shown to be a removed copy or a row that is no
  longer eval-eligible.

**E003 weighted Elo (WElo).** The K update is scaled by the winner's game share; k = 2 per tour (replace, add).
- **WTA: promoted.** `welo_replace` Δ −0.00230, CI97.5 [−0.00336, −0.00126]. Better in 3/3 years (−0.0029, −0.0023,
  −0.0017). Brier −0.0010; ECE 0.0127 against 0.0102, within the +0.005 allowance. Audit PASS.
  - `welo_add` was only 0.0001 better and adds 2 parameters, so the parameter-neutral arm was promoted (§5.5; now
    codified in `cycle.py`).
  - No information added to the market (stacking Δ ≈ 0).
- **ATP: rejected, borderline.** Δ −0.00044, CI97.5 [−0.00089, +0.00001], better in 9 of 10 years. ATP already has
  serve, return and break-point inputs that carry part of the margin signal.
- Candidate for later: a WElo variant with a tuned weight exponent. It would be a new experiment counted against the
  same hypothesis family.

**Harness defects found and fixed during S1.** All were caught before any decision was recorded.
- A re-run of an experiment after a promotion compared it against the new champion. Comparators are now pinned in
  `spec.json` (`experiment.comparator`), and the affected run was restored and re-executed.
- The parsimony criterion was applied to a parameter-neutral arm. Complexity is now set per arm.
- Duplicate WTA `match_key`s broke the row ids. Ids are now `match_key|order_key`.

## S1 (continued): cycles E004–E010

**E004 ATP: simulated 2026 ESPN regime** (roadmap A2). Inputs ESPN cannot supply were blanked from 1 Jan of 2024 and
of 2025, and each year was predicted with monthly refits as production would.
- **The regime costs production 0.0109 log loss (2024) and 0.0036 (2025)**, and makes it under-confident (calibration
  slope 1.17 / 1.06). The cause: `log_rank_ratio` is filled as 0 (equal ranks), while the coefficients were learned
  with rank carrying signal.
- Challengers (k = 3):

  | Arm | What it does | Δ |
  |---|---|---|
  | B | drops all stats inputs | +0.0014: worse, because the stale serve/BP ratios still help |
  | C | B plus WElo | −0.0008 |
  | D | drops only rank and minutes | −0.0020, CI98.3 [−0.0043, +0.0003]; better in both years; slope back to 0.99 / 0.88 |

- **Rejected** (CI touches 0, only 2 simulated years). D is the leading candidate for a regime-aware production
  proposal. Next: D + WElo, and more simulated years.

**E005 NBA Elo-offset logistic** (λ ∈ {1, 10, 100, 1000}).
- Best was λ = 1000 (almost pure Elo plus intercept): Δ −0.0017 [−0.0046, +0.0007].
- It helps in 2022–24 and is worse in 2025 (+0.0017). **Rejected.**
- The other inputs matter more as the training window fills.

**E006 walk-forward recalibration** (all sports, k = 1 each).
- **Rejected everywhere:** NBA +0.0031, WTA +0.0004, ATP −0.0002 (4/10 years).
- Development slopes of 0.90–0.95 move toward 1 (WTA 0.96, ATP 0.97), yet log loss does not improve. The measured
  over-confidence is largely estimation noise in the slope. Do not retry simple temperature scaling.

**E007 WTA WElo + dedupe.** Δ −0.00038 [−0.0013, +0.0006], 3/3 years. **Rejected.**
- This is the same small, consistent effect as E002 (two independent confirmations of direction). It remains a
  data-correctness proposal.

**E008 NBA Elo constants** (K 15/25, carry-over 0.6/0.9). Best was carry-over 0.6: Δ −0.0004 [−0.0010, +0.0002].
**Rejected.** The production constants sit on a flat optimum.

**E009 NBA player availability: PROMOTED.**
- New derived table `research/lib/nba_players.py`: 165,481 player-games with participation and Game Score, from the
  raw play-by-play (read-only).
- Feature (`xbuild.nba_avail`), one chronological pass:
  - each team's top-8 rolling Game Score of its recent rotation, minus the same sum over players who appeared in its
    last game;
  - set to 0 at season start and at a regular → play-in/playoff switch, because teams rest starters in game 82
    (found in a pre-run diagnostic, fixed before any comparison).
- `miss1`: Δ −0.00282, CI97.5 [−0.00539, −0.00012]. Better in 3 of 4 years (2022 +0.0020; 2023 −0.0002;
  2024 −0.0050; 2025 −0.0050). Brier −0.0014; ECE 0.0109 against 0.0147. Audit PASS, including prefix invariance.
  `miss2` was nearly identical (−0.00267).
- On the untimed market rows the gap to the close narrows from 0.0245 to 0.0201. There is **no information beyond
  the market** (stacking Δ +0.0009): the close already prices availability.
- Before the run, a correlation of the feature with the Elo residual was checked on all seasons, including 2026, as
  a sanity check. It was not used to choose between the two pre-registered arms. This is recorded for transparency.

**E010 ATP gradient boosting.** Default +0.0110 and conservative +0.0054 (1/10 years better). **Rejected.**
HistGradientBoosting on 24-month windows (~5k rows) is far worse than the logistic. WTA (smaller data) is
deprioritised.

## S1 (continued): E012, E013 and the first holdout reads

**E012 WTA WElo variants and K control** (k = 4).
- No variant beats the champion. Best was share²: Δ −0.0004 [−0.0015, +0.0008]. **Rejected.**
- **Control result:** standard Elo with K × 0.6 (the average effective K of WElo) is about 0.002 *worse* than WElo, and
  matches the production replica. E003's gain is therefore margin information, not a smaller K.

**E013 NBA availability variants** (top-5, top-10, home/away split; k = 3).
- None beats top-8. Best was top-10: Δ +0.0001. **Rejected.**
- The promoted setting is not a knife-edge optimum. This was the second experiment on this feature family; forking
  paths are noted, and the holdout read is the check.

**Holdout reads** (`HOLDOUT_LOG.md`; one read per candidate; primary metric logged before predicting).
- **WTA WElo: confirmed.** All 2026 (n 4,049): Δ −0.0034, CI95 [−0.0043, −0.0025], better in 11/12 months.
- **NBA availability: consistent, not confirmed.** On play-by-play-covered Jan–Jun 2026 (n 799): Δ −0.0027,
  CI95 [−0.0087, +0.0058].
- Both models remain far behind the 2026 market: WTA 0.608 vs 0.581; NBA 0.601 vs 0.566 (single-book close).
- **Neither is a research breakthrough** (PROTOCOL §5): neither shows value against the market.
- Proposals for production are in `reports/proposals/2026-12-04_research_s1_model_inputs.md` (user approval
  required).

**E011 ATP ESPN-regime follow-up** (4 simulated years; k = 2).

| Arm | Pooled Δ | CI97.5 | By year |
|---|---|---|---|
| DW (D + WElo) | −0.00246 | [−0.0047, −0.0005] | 2022 −0.0057, 2023 +0.0003, 2024 −0.0027, 2025 −0.0019 |
| D | −0.00211 | [−0.0043, −0.0002] | — |

- DW's ΔBrier is −0.0010. **Rejected** on criterion 3b: ECE 0.0158 against an allowed 0.0153 (production 0.0103 +
  0.005).
- In the regime, production is *under*-confident (slope 1.12) and D/DW are *over*-confident (0.93), so log loss and
  ECE disagree.
- On the fresh years alone (2022–23), DW gives −0.0027 [−0.0067, +0.0004].
- The rule is applied as written. The finding is still useful for production. Neutral fills of the missing rank cost
  0.004–0.011 log loss, and a model without rank recovers about 0.002–0.0025 of that.

## S2 (2026-12-04): E014–E021

**E014 ATP regime replication** (E011's DW specification frozen; untouched years 2018–21; k = 1).
- Pooled Δ −0.00152, CI95 [−0.0034, +0.0002]. Better in 3/4 years: 2018 +0.0017, 2019 −0.0028, 2020 −0.0044,
  2021 −0.0020. ECE passed this time (0.0121 against 0.0126). **Not replicated** under the rule.
- Descriptive over all 8 simulated years (E011 + E014): DW is better in 6/8, with a mean yearly Δ of about −0.0022.
  Production in the regime is under-confident in 7/8 years (slope 1.06–1.17).
- Conclusion: the direction is consistent, but no single pre-registered test passes. ATP stays on production.
  Proposal P4 is unchanged (for discussion only).

**E015 NBA on/off availability.**
- New derived table `player_stints`: minutes and on-court plus-minus per player-game, rebuilt from substitutions.
  Median team total is 240 player-minutes, and plus-minus sums to 5 × margin in 94% of games.
- On/off-valued availability `onoff` is worse than Game Score in 3/4 years. `combo` gives +0.0002. **Rejected.**
  Per-game on/off is too noisy, even shrunk.

**E016 NBA open vs close** (analysis, `HIST-untimed`).
- The model adds no log-loss information to ESPN's untimed open (stacking Δ ≈ 0) or to the close.
- **But the line moves toward the model between open and close.** Mean signed move is +0.042 to +0.059 logit for the
  production replica and +0.051 to +0.070 for the availability champion (thresholds 0.1–0.3); the month-block CI95
  excludes 0 in every case. 55–58% of games move toward the model, and the effect is stronger in the single-book era
  (r = 0.24 vs 0.11).
- This is a hypothesis for the prospective collector (early snapshot → near close), never CLV evidence: ESPN's
  "open" has no time.

**E017 WTA starting rating: INVALID.** A uniform starting rating cannot change any rating difference; all arms were
identical to 1e-17. This was my design error. It is recorded rather than deleted and superseded by E018.

**E018 WTA newcomer rating: PROMOTED.** Players first seen after a 180-day burn-in start 1500 − δ (overall and per
surface).
- δ = 150: Δ −0.00149, CI98.3 [−0.0022, −0.0007]. Better in 3/3 years; ECE 0.0130 against 0.0127; audit PASS.
- No information added to the market (stacking +0.0001). On market rows: model 0.6262 vs market 0.5995.
- A confound was caught before the run: an early draft also changed the surface start for established players. Only
  true newcomers get the offset.

**E019 WTA newcomer grid extension** (δ 200/250/300 against δ = 150). Best was δ = 200 at +0.00003; 250 and 300 are
worse. **Rejected.** The optimum is bracketed at about 150–200, and the champion stays at 150.

**E020 ATP newcomer rating + WElo: PROMOTED on development.** The E018 mechanism transferred to ATP (k = 2 arms).
- `welo_new150` (WElo + newcomer δ = 150): Δ −0.00049, CI98.3 [−0.00099, −0.000007], better in 9/10 years; ECE 0.0128
  against 0.0125; audit PASS. `std_new150` (standard Elo + δ) ≈ −0.0001, so most of the gain is WElo plus the
  newcomer offset together, and the effect is small.
- No information added to the market: stacking Δ −0.00063 [−0.0019, +0.0007]; on market rows model 0.6179 vs market
  0.5945.

**E021 NBA availability from minutes only** (non-inferiority test; minutes and ± are what the live ESPN player box
carries, Game Score needs full box stats).
- `minutes` against the E009 champion: Δ +0.0006, upper CI +0.0017, worse in most years. **Not non-inferior.** Against
  the production replica it is still −0.0022 [−0.0046, +0.00007], so minutes carry most, but not all, of the signal.
- Conclusion: a live availability input needs per-player box stats (points, rebounds, assists, FG/FT, turnovers), not
  just minutes. That is the concrete blocker for proposal P3. `promote=False` was set before the run.

**S2 holdout reads** (`HOLDOUT_LOG.md`, one read per arm, primary metric logged first).
- WTA `E018/delta150`: Δ −0.00415, CI95 [−0.0058, −0.0024], 92% of months. **Confirmed**, and ≈ −0.0008 beyond WElo
  alone, matching development.
- ATP `E020/welo_new150`: Δ +0.00013, CI95 [−0.0014, +0.0017]. **Not consistent.** 2026 ATP is entirely the ESPN
  regime (no rank, serve or BP data), so a −0.0005 development gain is lost in the regime cost. It stays the ATP
  experimental champion on development rules, but it is **not proposed** for production.

**S2 summary.** WTA moves to WElo + newcomer offset (holdout confirmed twice in sequence). ATP's champion is a small
development gain that the holdout does not support. NBA is unchanged; its production path is blocked on live box
stats. No candidate adds information to the market, so no research breakthrough.

## S3 (2026-12-04): E022–

**E022 NBA ESPN box path (infrastructure validation, roadmap N9b).** The cached ESPN summaries
(`data/cache/espn_nba_summary`, 2026-04-10 → now, all final) hold full per-player box lines (MIN, PTS, FG, FT, REB,
AST, TO, STL, BLK, OREB, DREB, PF). The production parser keeps only minutes, ± and starter, so the P3 blocker was the
parser, not the data. New research module `research/lib/espn_box.py` (read-only on the cache).
- ID mapping: ESPN athlete → NBA personId by exact stat line on the 90 games both sources cover (418 athletes, 0
  conflicts). A name fallback (first initial + surname, one-to-one, rookies excluded via ESPN `experience = 0`) agrees
  with the stat-line map on 407/407 checked athletes and adds 106. A first draft of the fallback mapped rookies onto
  veterans with the same key (e.g. Baba Miller → Brandon Miller); this was caught by inspecting the team mismatches
  and fixed before any outcome was used. 92.5% of 2026-27 minutes map; nearly all the rest are rookies, who correctly
  start without history.
- Pre-registered agreement checks, all passed: participation Jaccard 0.993 (≥ 0.98), Game Score r 0.9999 (≥ 0.97),
  feature r 0.997 with mean absolute difference 3% (≥ 0.95, ≤ 25%), development predictions identical to E009.
- **Holdout read** (`miss1_ext`, one read, primary logged first), 2026 games with no play-by-play (n 353): Δ −0.0062
  vs production replica, CI95 [−0.0117, +0.0075]. **Consistent, not confirmed.** All 2026: −0.0038 (E009 without the
  path: −0.0016). Market rows: market 0.5660, candidate 0.5985.
- Consequence: proposal P3 is no longer blocked on data. It needs the production ESPN parser to keep the full box line,
  plus this ID mapping. Still a proposal; production unchanged.

**E024 tennis fitness layer (analysis of a production component).** `tennis/fitness.py` (layoff and retirement logit
penalties, shrink after a layoff) is applied after the model in production and had never been backtested. Applied with
its fixed constants to development predictions:
- **WTA: it helps.** Δ −0.0013, CI95 [−0.0018, −0.0008] for both the production replica and the E018 champion;
  layoff rows −0.0041, recent-retirement rows −0.0093. A learned walk-forward layer agrees in direction (retirement
  −0.37 logit; stronger shrink after a layoff than the fixed 0.90).
- **ATP: neutral.** Δ −0.0001 [−0.0005, +0.0002]; retirement rows −0.003 (CI spans 0); the learned retirement shift
  (−0.145) matches the fixed 0.15.
- **Market close (`HIST-untimed`): neutral** for both tours (ATP +0.0004, WTA −0.0003, CIs span 0). The market already
  prices fitness.
- This is the first validation of a live heuristic. It supports keeping the layer for WTA. Nothing changes in
  production.

**E025 WTA fitness inside the model: passed the rule, NOT adopted.** Arms (k = 2): `retired` (+ retired_diff) and
`fitness` (+ retired_diff + logit(p_welo) × layoff).
- `fitness` vs the model-only champion: Δ −0.00087, CI97.5 [−0.0016, −0.0001], 3/3 years, audit PASS, so the rule
  promoted it.
- But production applies the fixed layer after the model, and champion + layer is as good or better: `fitness` vs
  champion + layer +0.0004 [−0.0003, +0.0012]; `retired` +0.0009 [+0.0004, +0.0016]. Adopting E025 would
  double-count the fitness effect.
- The promotion was reverted (WTA champion stays E018), and **protocol amendment A1** was added: fitness-type
  challengers are compared with champion + layer. The amendment only makes promotion harder.

**E023 ATP regime without serve inputs (roadmap A2d): rejected** (audit PASS). Hypothesis: under the simulated ESPN regime the
serve-derived inputs (`logit_p_sr`, `bp_save_diff`, `bp_conv_diff`) freeze at pre-regime values and cause DW's
over-confidence. DWS = DW without them; 8 simulated years (2018–25); k = 4 (the fourth regime hypothesis on these
years).
- DWS vs production in the regime: Δ −0.0011, CI98.75 [−0.0029, +0.0009]. Fails criterion 1.
- DWS vs DW: +0.0010, CI95 [+0.00001, +0.0019], worse in 7/8 years. Calibration slope unchanged (0.932 vs 0.930).
  The stale serve inputs still carry information, and they are not the source of the over-confidence.
- Descriptive only (not a pre-registered test): DW vs production over all 8 simulated years is −0.0020, CI95
  [−0.0033, −0.0008], 6/8 years. P4 stays "for discussion". The better lever is a real rank for 2026+ rows (A7, needs
  approval).
