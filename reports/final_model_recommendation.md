# Final model recommendation (2026-12-03)

## Decision: keep production unchanged. Deploy nothing new.

No alternative passed validation:
- the market beats every model on log loss;
- no strategy is robustly profitable in the untouched 2026 holdout;
- the one sport with a positive holdout (ATP) has too few bets and an untestable timing assumption.

## Evidence

| Question | Answer | Where |
|---|---|---|
| Best probability model out of sample | **The market itself.** Devigged sharp/consensus prices have the lowest log loss in every sport and period. The market-residual model is second, and the stats model is a distant third. | `*_backtest.md` § Probability quality |
| | NBA (close): market 0.5831 · residual 0.5883 · stats 0.6113 | |
| | ATP: market 0.5963 · residual 0.5983 · stats 0.6226 | |
| | WTA: market 0.5880 · residual 0.5889 · stats 0.6236 | |
| Best model variant (development log loss) | Residual L2 = 100 (stronger shrinkage toward the market) is marginally best in all three sports. It is still worse than the market. C, form, travel and Markov ablations and rolling Platt change log loss by < 0.002. | `optimization_experiments.csv` |
| Best blend weight | Development grids favour w = 0.20–0.25 (NBA, WTA) and 0.50 (ATP). These are noisy optima over 224–448 configs, and none has a development 90% CI above zero for ATP. | grid tables |
| Production, combined | 752 bets, **+28.0u, ROI +4.9% [90% CI −1.8%, +11.0%]**, max drawdown −23.3u | `combined_performance.md` |
| ↳ 2026 holdout | 151 bets, **−8.4u, ROI −8.4% [−21.8%, +5.5%]** | |
| Nested walk-forward selection, combined holdout | 131 bets, −1.5u, ROI −1.7% [−16.3%, +11.9%] | |
| Dev-best compliant, combined holdout | 121 bets, −0.4u, ROI −0.4% | |

## By sport

| Sport | Result |
|---|---|
| NBA | **The production rule cannot be tested after June 2024**: ESPN shows one book from then on. All production profit (+18.0u) comes from Jan–Jun 2024 multi-book **opening** lines, where line-shopping stale openers produced high CLV. The same rules at the close lost −9.9u. The opener's posting time is unknown and limits at the open are small. **Not a deployable model edge.** |
| ATP | Production +9.7u over 203 bets (ROI +7.5%, CI includes 0). Holdout +2.4u over 71 bets. Nested selection holdout +7.9u over 81 bets (ROI +14.2%, CI −2.5% to +32.6%). This is the only consistently non-negative sport. But the sample is small, the anchor switches from Pinnacle to Betfair in 2026, and Bet365 vs sharp **timing is unknown** (possible look-ahead). |
| WTA | Production +0.4u full, **−10.8u in the holdout** (ROI −19.7%, CI excludes 0 on the negative side). The development optimum also lost in the holdout. |

## What would change this recommendation

1. **Timestamped pre-match odds** (sharp + retail at the same moment), so the "retail beats sharp" test is real-time.
   The free path: run the prospective collector (`scripts/collect_odds.py` → `data/odds_archive.db`, CLV in
   `markets/prospective.py`) for months, and/or the SofaScore scraper from a machine where it is not blocked
   (forward snapshots only). The legacy `markets/clv.py` close is not independent and does not count.
2. **The CLAUDE.md claim ladder:** EXPLORATORY from 50 and PRELIMINARY from 200 non-void paper bets with an independent
   near close; CONFIRMED needs ≥ 1,000 (ideally 2,000) with CI90 of CLV > 0 and the other conditions there. Only the
   user can approve deployment.
3. For NBA, a multi-book feed after 2024. Options: DunkAPI free tier (needs your key), or Odds API h2h snapshots of the live slate (already budgeted).
4. Candidates to re-test then, without deploying until they pass:
   - ATP: residual with L2 = 100 and w = 0.5, thr 3%.
   - NBA: residual at the open, if multi-book data exists.

## Not changed

| Item | Value |
|---|---|
| `markets/edge.py` | `MODEL_WEIGHT` (nba 0.25 / tennis 0.35), `MIN_EV` 2% |
| Staking | `config/staking.json` |
| Gates | `audit/gates.py` |
| Live models | `nba/predict.py`, `tennis/predict.py` |

The only production-path change is a **data fix**: the 2026 Australian Open was restored to ATP training (`tennis/ingest.py`).
