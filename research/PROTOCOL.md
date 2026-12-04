# Research protocol (pre-registered 2026-12-04, before any experiment ran)

These rules were written before any result existed, so they cannot drift toward results. A change to this file needs
a dated entry in "Amendments" with its reason, and the change applies only to experiments registered after that date.

## 1. Scope and separation from production

- Research code lives only in `research/`. It **imports** production modules read-only and never edits them. Variants
  of production constants (e.g. an Elo K) are set on a module object **inside a research process only**, and the
  original value is restored afterwards. `tests/test_frozen.py` must pass after every session.
- Research never changes production weights, models, `MODEL_WEIGHT`, `MIN_EV`, gates, staking or datasets. It never
  places bets, spends Odds API credits or starts external collection.
- A champion here is an **experimental champion**. Moving one into production is a written proposal in
  `reports/proposals/`, and only the user can approve it.

## 2. Data periods

| Period | Rows | Use |
|---|---|---|
| Development | events with `t < 2026-01-01` | every fit, every comparison, every selection |
| Final holdout | events with `t ≥ 2026-01-01` | **never used for selection.** Read only for a candidate that has already passed every development criterion, at most once per candidate, logged in `HOLDOUT_LOG.md` |
| Prospective | odds archive, collected from 2026-12-03 | confirmation of market value (paper only; CLAUDE.md claim ladder) |

The 2026 holdout was already scored once by the Dec-3 simulation (`sim/`). It is therefore "lightly used", not
pristine. Prospective data is the only clean confirmation set.

Development rows are taken **after** features are built on all history. The features are point-in-time, so a row's
features do not depend on later rows. The auditor checks this directly (prefix invariance, §6).

## 3. Walk-forward design (all sports)

- Monthly refits, as in production: train on rows with `cutoff − window ≤ t < cutoff`, then predict the month
  `[cutoff, next month)`. The production window is 730 days (`shared.recency.WINDOW_DAYS`). A challenger may change
  the window, and the window is then part of the challenger.
- Training rows also need their result known before the cutoff. `t` is the start time (NBA: first play-by-play event;
  tennis: estimated date). A same-day boundary carries a residual risk, which is noted.

| Sport | Development test months | Training rows from | Evaluation rows | Training rows |
|---|---|---|---|---|
| NBA | 2022-10 → 2025-12 (seasons 2023–2026 partial) | season ≥ 2021 (2020 = Elo burn-in, as production) | all completed games | same |
| ATP | 2016-01 → 2025-12 | 2010 | no walkovers, levels `EVAL_LEVELS`, both players ≥ 5 prior matches (production backtest filter) | completed, `EVAL_LEVELS`, in window (production live filter) |
| WTA | 2023-01 → 2025-12 | 2022 (2021 = Elo burn-in) | as ATP | as ATP |

Cold-start rows (a player with < 5 prior matches) are scored separately as a weakness segment and do not enter the
promotion test.

## 4. Metrics

- Primary: **log loss** on paired rows (the challenger and the champion score exactly the same rows).
- Secondary: Brier, ECE (10 bins), calibration slope/intercept (logistic recalibration of the out-of-sample
  predictions), accuracy (reported only).
- Uncertainty: **month-block bootstrap** (2,000 resamples of whole test months) for Δlogloss and ΔBrier. The
  95% interval is the percentile interval.
- Breakdowns: by calendar year, by season / level / surface / best-of / playoff / early season, and by market
  availability.
- Market baseline (`HIST-untimed`): devigged sharp or consensus close where it exists (NBA 2023-10 → 2025-12; tennis
  2024 → 2025, Pinnacle else Betfair). A model is compared with the market on the same rows only.
- **Market-value test** (does the model add information beyond the market?): walk-forward stacking
  `logit(p_mkt) + logit(p_model)` against `logit(p_mkt)` alone, fitted on earlier months and scored on the next month.
  A negative Δlogloss with a CI excluding 0 means "adds information to an untimed close". That is a **predictive**
  statement, never a profitability claim.

## 5. Promotion rule (challenger replaces the experimental champion)

All of these must hold, judged on development data only:

1. Pooled paired Δlogloss (challenger − champion) < 0, and the 95% month-block bootstrap upper bound < 0.
2. The challenger is better in at least 60% of development calendar years, and not worse in the most recent
   development year (Δ ≤ +0.0005).
3. Brier not worse (pooled Δ ≤ 0). ECE ≤ champion ECE + 0.005.
4. The programmatic audit (§6) passes.
5. Parsimony: if pooled Δlogloss > −0.0005, a challenger that adds complexity (more features, more parameters or a
   more complex model class) is not promoted. A simpler model with Δ ≤ 0 within the CI may replace a more complex
   one.
6. Configurations tried per hypothesis are counted and recorded in the register. When more than one configuration
   was tried, the winner must clear criterion 1 **after** a Bonferroni-style widening: the CI level becomes
   `1 − 0.05/k` for k configurations.

A **research breakthrough** additionally needs:

- one logged holdout evaluation that agrees in sign with development;
- a positive market-value test on development market rows (and on the holdout, read in the same single access);
- auditor PASS.

Even then it is a breakthrough in **prediction**. Profitability needs the CLAUDE.md claim ladder on prospective
paper bets.

## 6. Independent audit (programmatic)

The `auditor` sub-agent type cannot be started in this environment. So the audit is a separate program
(`research/lib/audit.py`) that reads only the saved artifacts, never the experiment's objects in memory. It recomputes
everything itself:

1. **Metrics:** recomputed from the saved predictions; they must match the reported numbers to 1e-9.
2. **Folds:** for every fold, the maximum training `t` is below the cutoff, which is ≤ the minimum test `t`.
3. **Holdout:** no development prediction has `t ≥ 2026-01-01`.
4. **Pairing:** the challenger and champion predictions cover identical row ids.
5. **Features:** no forbidden post-event column (production `POST_GAME` / `POST_MATCH` lists plus `y`, scores,
   margins) is in the feature list.
6. **Labels:** tennis label rate within 0.47–0.53 on every evaluated year.
7. **Prefix invariance (leakage test):** rebuild the challenger's features on data truncated at 3 random cutoffs.
   Every row before a cutoff must have identical features to the full build. This catches any feature that looks
   at the future.
8. **Inputs:** the input-file hashes in the derived-data manifest match the current files.

Verdicts are PASS, WARN or FAIL. FAIL blocks promotion.

## 7. Book-keeping

- Every experiment, including failures and abandoned ones, gets a row in `EXPERIMENT_REGISTER.md` and a folder
  `research/experiments/<id>/`. The folder holds `spec.json` (hypothesis, configuration, number of configurations
  tried), `status.json` (checkpoint), `results.json`, `by_period.csv` and `audit.json`.
- Predictions and derived matrices go in `research/derived/` (gitignored, regenerable from the code at the recorded
  commit).
- `SESSION_STATE.md` is updated before and after every substantial run.

## Amendments

- **A1 (2026-12-04, after E025).** Production tennis applies a fixed fitness layer (`tennis/fitness.py`) after the
  model. A tennis challenger whose new inputs target what that layer already adjusts (layoffs, recent retirements) is
  compared with **the champion plus the layer**, not with the model-only champion, before it may become champion.
  Reason: E025 passed the model-only comparison but was no better than champion + layer, so adopting it would have
  double-counted. The change only makes promotion harder; it applies to E025 onward (E025 was reverted under it).
