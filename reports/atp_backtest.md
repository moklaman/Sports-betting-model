# ATP backtest: point-in-time walk-forward simulation

> **Evidence class: HIST-untimed.** Historical prices with no observation time (tennis-data.co.uk, ESPN open/close). CLV here is mechanical and is **not** independent CLV evidence; ROI is a hypothesis test, not a validated edge. No strategy is approved for deployment (CLAUDE.md).

Monthly refits on the previous 24 months. Development = up to Dec 2025; **holdout = Jan 2026 onward, scored once** for the designated strategies only. Staking: 1/4-Kelly units (1u = 1% of a $1,000 starting bankroll, 0.25u steps, cap 2u, WARN scale-down), unchanged from production.

## Reading

- The sharp anchor is Pinnacle (devigged) through Jan 2026, then Betfair Exchange net of commission, so the 2026
  holdout uses a different anchor.
- Prices are Bet365 pre-match with an unknown time: CLV is not measurable.
- The market (sharp anchor) beats every model on log loss in both development and holdout.
- Profit, where shown, rests on a few hundred bets with 90% bootstrap intervals that include zero.
- **Timing caveat (possible look-ahead):** tennis-data gives Bet365 and the sharp price (PS/BFE) without timestamps.
  The flag rule needs Bet365 to beat the devigged sharp price, which is only a real-time test if both prices
  existed at the same moment. If the sharp price was recorded later (e.g. a sharp close against an earlier Bet365
  quote), these results contain look-ahead. That cannot be ruled out with this data.

## Strategies

```json
{
 "production": [
  "atp|b365|resid|w=0.35|thr=0.02|stale=on"
 ],
 "dev_best_compliant": "atp|b365|resid|w=0.5|thr=0.03|stale=on",
 "dev_best_experimental": "atp|b365|resid|w=0.5|thr=0.03|stale=on"
}
```

Production = `{'model': 'resid', 'w': 0.35, 'thr': 0.02, 'stale_test': True}` (markets/edge.py MODEL_WEIGHT, MIN_EV).

## Performance (settled bets; ROI CI = 90% bootstrap)

| strategy              | period       |   bets |   settled | win_rate   |   avg_odds |   avg_stake_u |   units_staked |   net_units | roi    | roi_ci90_lo   | roi_ci90_hi   |   max_drawdown_u |   worst_dd_pct_bankroll |   longest_losing_streak | mean_clv   |   start_bankroll |   end_bankroll |
|:----------------------|:-------------|-------:|----------:|:-----------|-----------:|--------------:|---------------:|------------:|:-------|:--------------|:--------------|-----------------:|------------------------:|------------------------:|:-----------|-----------------:|---------------:|
| production            | development  |    132 |       132 | 53.0%      |      2.419 |         0.631 |          83.25 |        7.29 | +8.8%  | -5.8%         | +23.5%        |            -3.5  |                    3.5  |                       7 |            |             1000 |         1072.9 |
| production            | full         |    203 |       203 | 56.6%      |      2.289 |         0.633 |         128.5  |        9.69 | +7.5%  | -4.9%         | +19.4%        |            -9.97 |                    9.97 |                       8 |            |             1000 |         1096.9 |
| production            | holdout_2026 |     71 |        71 | 63.4%      |      2.048 |         0.637 |          45.25 |        2.4  | +5.3%  | -13.9%        | +26.1%        |            -6.74 |                    6.74 |                       5 |            |             1000 |         1024   |
| dev_best_compliant    | development  |    117 |       117 | 49.6%      |      2.49  |         0.688 |          80.5  |       10.46 | +13.0% | -4.0%         | +29.3%        |            -4.7  |                    4.7  |                       6 |            |             1000 |         1104.6 |
| dev_best_compliant    | full         |    179 |       179 | 54.2%      |      2.364 |         0.7   |         125.25 |       16.21 | +12.9% | -0.4%         | +26.0%        |            -6.38 |                    6.38 |                       6 |            |             1000 |         1162.1 |
| dev_best_compliant    | holdout_2026 |     62 |        62 | 62.9%      |      2.125 |         0.722 |          44.75 |        5.74 | +12.8% | -9.2%         | +35.4%        |            -5.81 |                    5.81 |                       6 |            |             1000 |         1057.4 |
| dev_best_experimental | development  |    117 |       117 | 49.6%      |      2.49  |         0.688 |          80.5  |       10.46 | +13.0% | -4.0%         | +29.3%        |            -4.7  |                    4.7  |                       6 |            |             1000 |         1104.6 |
| dev_best_experimental | full         |    179 |       179 | 54.2%      |      2.364 |         0.7   |         125.25 |       16.21 | +12.9% | -0.4%         | +26.0%        |            -6.38 |                    6.38 |                       6 |            |             1000 |         1162.1 |
| dev_best_experimental | holdout_2026 |     62 |        62 | 62.9%      |      2.125 |         0.722 |          44.75 |        5.74 | +12.8% | -9.2%         | +35.4%        |            -5.81 |                    5.81 |                       6 |            |             1000 |         1057.4 |
| nested                | development  |     72 |        72 | 51.4%      |      2.486 |         0.601 |          43.25 |        7.82 | +18.1% | -4.8%         | +39.9%        |            -3.54 |                    3.54 |                       5 |            |             1000 |         1078.2 |
| nested                | full         |    153 |       153 | 58.8%      |      2.25  |         0.644 |          98.5  |       15.68 | +15.9% | +0.9%         | +29.8%        |            -6.92 |                    6.92 |                       5 |            |             1000 |         1156.8 |
| nested                | holdout_2026 |     81 |        81 | 65.4%      |      2.04  |         0.682 |          55.25 |        7.86 | +14.2% | -2.5%         | +32.6%        |            -6.09 |                    6.09 |                       6 |            |             1000 |         1078.6 |

## Probability quality (log loss by period; lower = better)

| model           |   development |   full |   holdout_2026 |    n |   brier |    ece |
|:----------------|--------------:|-------:|---------------:|-----:|--------:|-------:|
| market (b365)   |        0.5947 | 0.5963 |         0.5987 | 5550 |  0.2056 | 0.0079 |
| residual (b365) |        0.5973 | 0.5983 |         0.5998 | 5550 |  0.2061 | 0.0162 |
| stats           |        0.6204 | 0.6226 |         0.626  | 5550 |  0.2171 | 0.0128 |

## Strategy grid (development only)

224 configs (model × weight × EV threshold × stale-line test). 82 had ≥ 100 development bets; 29 of those had positive ROI; 0 had a 90% CI above zero. With this many configs, about 5% would clear that bar by chance. Top 5 by development ROI:

| variant                                  |   dev_bets |   dev_net_units |   dev_roi |   dev_roi_ci90_lo |   dev_roi_ci90_hi |   dev_max_drawdown_u |
|:-----------------------------------------|-----------:|----------------:|----------:|------------------:|------------------:|---------------------:|
| atp|b365|resid|w=0.5|thr=0.03|stale=on   |        117 |           10.46 |    0.13   |           -0.0523 |            0.2931 |                -4.7  |
| atp|b365|resid|w=0.5|thr=0.02|stale=on   |        146 |           12.55 |    0.1271 |           -0.0093 |            0.2619 |                -3.75 |
| atp|b365|resid|w=0.5|thr=0.03|stale=off  |        226 |           15.87 |    0.111  |           -0.0104 |            0.2201 |                -3.98 |
| atp|b365|resid|w=0.5|thr=0.04|stale=off  |        168 |           11.33 |    0.1054 |           -0.0396 |            0.2496 |                -4.77 |
| atp|b365|resid|w=0.35|thr=0.04|stale=off |        106 |            5.66 |    0.0927 |           -0.0868 |            0.31   |                -3.75 |

## Model variants (development log loss)

| variant            | scenario   | model         |   dev_logloss |   dev_brier |
|:-------------------|:-----------|:--------------|--------------:|------------:|
| base               | b365       | p_stats       |       0.62043 |     0.21634 |
| base               | b365       | p_resid_b365  |       0.59726 |     0.20577 |
| base               | b365       | p_mkt_b365    |       0.59471 |     0.20502 |
| C=0.1              | b365       | p_stats       |       0.6202  |     0.21626 |
| C=0.1              | b365       | p_resid_b365  |       0.59726 |     0.20577 |
| C=0.1              | b365       | p_mkt_b365    |       0.59471 |     0.20502 |
| C=2.0              | b365       | p_stats       |       0.62048 |     0.21636 |
| C=2.0              | b365       | p_resid_b365  |       0.59726 |     0.20577 |
| C=2.0              | b365       | p_mkt_b365    |       0.59471 |     0.20502 |
| L2=10.0            | b365       | p_stats       |       0.62043 |     0.21634 |
| L2=10.0            | b365       | p_resid_b365  |       0.59772 |     0.20596 |
| L2=10.0            | b365       | p_mkt_b365    |       0.59471 |     0.20502 |
| L2=100.0           | b365       | p_stats       |       0.62043 |     0.21634 |
| L2=100.0           | b365       | p_resid_b365  |       0.59657 |     0.20551 |
| L2=100.0           | b365       | p_mkt_b365    |       0.59471 |     0.20502 |
| no_markov_psr      | b365       | p_stats       |       0.62256 |     0.21741 |
| no_markov_psr      | b365       | p_resid_b365  |       0.59711 |     0.20572 |
| no_markov_psr      | b365       | p_mkt_b365    |       0.59471 |     0.20502 |
| no_recency         | b365       | p_stats       |       0.62039 |     0.21631 |
| no_recency         | b365       | p_resid_b365  |       0.59715 |     0.20572 |
| no_recency         | b365       | p_mkt_b365    |       0.59471 |     0.20502 |
| base+rolling_platt | b365       | p_stats_platt |       0.62028 |     0.2164  |

## Nested walk-forward selection (config chosen each month from earlier months only)

| sport   | month   | chosen_config                           |   bets |   staked |     pnl |
|:--------|:--------|:----------------------------------------|-------:|---------:|--------:|
| atp     | 2025-01 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      6 |     4    |  0.3125 |
| atp     | 2025-02 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      9 |     5.75 |  0.725  |
| atp     | 2025-03 | atp|b365|resid|w=0.15|thr=0.01|stale=on |      1 |     0.5  |  0.685  |
| atp     | 2025-04 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |     15 |     9.25 |  3.5875 |
| atp     | 2025-05 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      6 |     3.5  |  1.04   |
| atp     | 2025-06 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      2 |     1.25 |  0.6225 |
| atp     | 2025-07 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      7 |     3    | -0.5625 |
| atp     | 2025-08 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      8 |     5    | -2.395  |
| atp     | 2025-09 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      8 |     6.5  |  5.7825 |
| atp     | 2025-10 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |     10 |     4.5  | -1.9775 |
| atp     | 2025-11 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      0 |     0    |  0      |
| atp     | 2026-01 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      9 |     6.5  | -1.35   |
| atp     | 2026-02 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      5 |     4.75 |  1.695  |
| atp     | 2026-03 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      7 |     3.75 | -0.0775 |
| atp     | 2026-04 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      6 |     4.5  | -2.5275 |
| atp     | 2026-05 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |     13 |     7.5  | -0.18   |
| atp     | 2026-06 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |     13 |    12.5  |  3.875  |
| atp     | 2026-07 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |     11 |     4.75 |  3.2125 |
| atp     | 2026-08 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      5 |     3.75 |  0.45   |
| atp     | 2026-09 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      3 |     2    |  1.16   |
| atp     | 2026-10 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      6 |     2.75 |  0.895  |
| atp     | 2026-11 | atp|b365|resid|w=0.5|thr=0.02|stale=on  |      3 |     2.5  |  0.705  |

Charts: `charts/equity_production.png`, `charts/equity_nested.png`, `charts/monthly_pnl_*.png`, `charts/drawdown_nested.png`, `charts/model_comparison.png`, `charts/calibration.png`, `charts/roi_by_odds.png`, `charts/roi_by_ev.png`.
