# WTA backtest: point-in-time walk-forward simulation

> **Evidence class: HIST-untimed.** Historical prices with no observation time (tennis-data.co.uk, ESPN open/close). CLV here is mechanical and is **not** independent CLV evidence; ROI is a hypothesis test, not a validated edge. No strategy is approved for deployment (CLAUDE.md).

Monthly refits on the previous 24 months. Development = up to Dec 2025; **holdout = Jan 2026 onward, scored once** for the designated strategies only. Staking: 1/4-Kelly units (1u = 1% of a $1,000 starting bankroll, 0.25u steps, cap 2u, WARN scale-down), unchanged from production.

## Reading

- Same data regime as ATP: Pinnacle anchor until Jan 2026, then Betfair.
- The model is Elo plus schedule and form only: ESPN has no serve stats.
- Development looked mildly positive for some configs, but **every designated strategy lost in the 2026 holdout**.
  Production lost −10.8u, and its 90% CI excludes zero on the negative side.
- **Timing caveat (possible look-ahead):** tennis-data gives Bet365 and the sharp price (PS/BFE) without timestamps.
  The flag rule needs Bet365 to beat the devigged sharp price, which is only a real-time test if both prices
  existed at the same moment. If the sharp price was recorded later (e.g. a sharp close against an earlier Bet365
  quote), these results contain look-ahead. That cannot be ruled out with this data.

## Strategies

```json
{
 "production": [
  "wta|b365|resid|w=0.35|thr=0.02|stale=on"
 ],
 "dev_best_compliant": "wta|b365|resid|w=0.25|thr=0.03|stale=on",
 "dev_best_experimental": "wta|b365|resid|w=0.25|thr=0.03|stale=off"
}
```

Production = `{'model': 'resid', 'w': 0.35, 'thr': 0.02, 'stale_test': True}` (markets/edge.py MODEL_WEIGHT, MIN_EV).

## Performance (settled bets; ROI CI = 90% bootstrap)

| strategy              | period       |   bets |   settled | win_rate   |   avg_odds |   avg_stake_u |   units_staked |   net_units | roi    | roi_ci90_lo   | roi_ci90_hi   |   max_drawdown_u |   worst_dd_pct_bankroll |   longest_losing_streak | mean_clv   |   start_bankroll |   end_bankroll |
|:----------------------|:-------------|-------:|----------:|:-----------|-----------:|--------------:|---------------:|------------:|:-------|:--------------|:--------------|-----------------:|------------------------:|------------------------:|:-----------|-----------------:|---------------:|
| production            | development  |    160 |       158 | 55.1%      |      2.343 |         0.639 |         101    |       11.2  | +11.1% | -2.6%         | +24.0%        |            -5.43 |                    5.43 |                       7 |            |             1000 |         1112   |
| production            | full         |    240 |       238 | 50.4%      |      2.308 |         0.655 |         156    |        0.37 | +0.2%  | -10.4%        | +11.1%        |           -18.92 |                   18.92 |                       7 |            |             1000 |         1003.7 |
| production            | holdout_2026 |     80 |        80 | 41.2%      |      2.239 |         0.688 |          55    |      -10.83 | -19.7% | -37.1%        | -1.2%         |           -16.46 |                   16.46 |                       6 |            |             1000 |          891.7 |
| dev_best_compliant    | development  |    113 |       111 | 54.0%      |      2.455 |         0.637 |          70.75 |       11.31 | +16.0% | -1.4%         | +32.6%        |            -4.1  |                    4.1  |                       6 |            |             1000 |         1113.1 |
| dev_best_compliant    | full         |    172 |       170 | 49.4%      |      2.434 |         0.651 |         110.75 |        5.2  | +4.7%  | -9.4%         | +18.4%        |           -13.35 |                   13.35 |                       6 |            |             1000 |         1052   |
| dev_best_compliant    | holdout_2026 |     59 |        59 | 40.7%      |      2.395 |         0.678 |          40    |       -6.11 | -15.3% | -37.7%        | +6.2%         |           -10.38 |                   10.38 |                       5 |            |             1000 |          938.9 |
| dev_best_experimental | development  |    127 |       123 | 54.5%      |      2.459 |         0.608 |          74.75 |       13.51 | +18.1% | +1.7%         | +33.5%        |            -3.62 |                    3.62 |                       5 |            |             1000 |         1135.1 |
| dev_best_experimental | full         |    192 |       188 | 49.5%      |      2.443 |         0.621 |         116.75 |        7.32 | +6.3%  | -6.7%         | +19.7%        |           -13.47 |                   13.47 |                       5 |            |             1000 |         1073.2 |
| dev_best_experimental | holdout_2026 |     65 |        65 | 40.0%      |      2.414 |         0.646 |          42    |       -6.18 | -14.7% | -36.4%        | +6.0%         |           -11.01 |                   11.01 |                       5 |            |             1000 |          938.2 |
| nested                | development  |     84 |        83 | 54.2%      |      2.371 |         0.599 |          49.75 |        7.39 | +14.8% | -4.6%         | +33.9%        |            -3    |                    3    |                       4 |            |             1000 |         1073.9 |
| nested                | full         |    134 |       133 | 45.1%      |      2.398 |         0.617 |          82    |       -1.94 | -2.4%  | -16.9%        | +11.9%        |           -13.64 |                   13.64 |                      11 |            |             1000 |          980.6 |
| nested                | holdout_2026 |     50 |        50 | 30.0%      |      2.442 |         0.645 |          32.25 |       -9.32 | -28.9% | -53.4%        | -5.6%         |           -10.93 |                   10.93 |                      11 |            |             1000 |          906.8 |

## Probability quality (log loss by period; lower = better)

| model           |   development |   full |   holdout_2026 |    n |   brier |    ece |
|:----------------|--------------:|-------:|---------------:|-----:|--------:|-------:|
| market (b365)   |        0.5933 | 0.588  |         0.58   | 5528 |  0.2021 | 0.0096 |
| residual (b365) |        0.5938 | 0.5889 |         0.5815 | 5528 |  0.2025 | 0.0183 |
| stats           |        0.631  | 0.6236 |         0.6126 | 5528 |  0.2174 | 0.0123 |

## Strategy grid (development only)

224 configs (model × weight × EV threshold × stale-line test). 106 had ≥ 100 development bets; 42 of those had positive ROI; 1 had a 90% CI above zero. With this many configs, about 5% would clear that bar by chance. Top 5 by development ROI:

| variant                                  |   dev_bets |   dev_net_units |   dev_roi |   dev_roi_ci90_lo |   dev_roi_ci90_hi |   dev_max_drawdown_u |
|:-----------------------------------------|-----------:|----------------:|----------:|------------------:|------------------:|---------------------:|
| wta|b365|resid|w=0.25|thr=0.03|stale=off |        127 |           13.51 |    0.1807 |            0.0327 |            0.3434 |                -3.62 |
| wta|b365|resid|w=0.25|thr=0.03|stale=on  |        113 |           11.31 |    0.1598 |           -0.0086 |            0.3083 |                -4.1  |
| wta|b365|resid|w=0.35|thr=0.04|stale=off |        120 |           10.76 |    0.143  |           -0.0383 |            0.298  |                -4.62 |
| wta|b365|resid|w=0.2|thr=0.03|stale=off  |        109 |            9.18 |    0.1401 |           -0.0206 |            0.2964 |                -4.22 |
| wta|b365|resid|w=0.35|thr=0.03|stale=on  |        126 |           11.26 |    0.1386 |           -0.0296 |            0.2919 |                -5.16 |

## Model variants (development log loss)

| variant            | scenario   | model         |   dev_logloss |   dev_brier |
|:-------------------|:-----------|:--------------|--------------:|------------:|
| base               | b365       | p_stats       |       0.63095 |     0.22068 |
| base               | b365       | p_resid_b365  |       0.59384 |     0.20452 |
| base               | b365       | p_mkt_b365    |       0.59334 |     0.20439 |
| C=0.1              | b365       | p_stats       |       0.63089 |     0.22066 |
| C=0.1              | b365       | p_resid_b365  |       0.59384 |     0.20452 |
| C=0.1              | b365       | p_mkt_b365    |       0.59334 |     0.20439 |
| C=2.0              | b365       | p_stats       |       0.63096 |     0.22068 |
| C=2.0              | b365       | p_resid_b365  |       0.59384 |     0.20452 |
| C=2.0              | b365       | p_mkt_b365    |       0.59334 |     0.20439 |
| L2=10.0            | b365       | p_stats       |       0.63095 |     0.22068 |
| L2=10.0            | b365       | p_resid_b365  |       0.59416 |     0.20466 |
| L2=10.0            | b365       | p_mkt_b365    |       0.59334 |     0.20439 |
| L2=100.0           | b365       | p_stats       |       0.63095 |     0.22068 |
| L2=100.0           | b365       | p_resid_b365  |       0.59336 |     0.20433 |
| L2=100.0           | b365       | p_mkt_b365    |       0.59334 |     0.20439 |
| no_markov_psr      | b365       | p_stats       |       0.63095 |     0.22068 |
| no_markov_psr      | b365       | p_resid_b365  |       0.59384 |     0.20452 |
| no_markov_psr      | b365       | p_mkt_b365    |       0.59334 |     0.20439 |
| no_recency         | b365       | p_stats       |       0.63165 |     0.22103 |
| no_recency         | b365       | p_resid_b365  |       0.59418 |     0.20471 |
| no_recency         | b365       | p_mkt_b365    |       0.59334 |     0.20439 |
| base+rolling_platt | b365       | p_stats_platt |       0.6307  |     0.22059 |

## Nested walk-forward selection (config chosen each month from earlier months only)

| sport   | month   | chosen_config                           |   bets |   staked |     pnl |
|:--------|:--------|:----------------------------------------|-------:|---------:|--------:|
| wta     | 2025-01 | wta|b365|resid|w=0.2|thr=0.01|stale=on  |     19 |     9    |  2.0175 |
| wta     | 2025-02 | wta|b365|resid|w=0.1|thr=0.01|stale=on  |     10 |     8.25 |  0.6525 |
| wta     | 2025-03 | wta|b365|resid|w=0|thr=0.01|stale=on    |     10 |     4    | -0.9725 |
| wta     | 2025-04 | wta|b365|resid|w=0|thr=0.02|stale=on    |      5 |     2.25 |  0.88   |
| wta     | 2025-05 | wta|b365|resid|w=0.25|thr=0.03|stale=on |     13 |     5.5  |  2.795  |
| wta     | 2025-06 | wta|b365|resid|w=0.25|thr=0.03|stale=on |      2 |     1    |  1.0275 |
| wta     | 2025-07 | wta|b365|resid|w=0.25|thr=0.03|stale=on |      3 |     2.25 | -0.3375 |
| wta     | 2025-08 | wta|b365|resid|w=0.35|thr=0.03|stale=on |      7 |     6.75 | -0.1825 |
| wta     | 2025-09 | wta|b365|resid|w=0.35|thr=0.03|stale=on |      6 |     4    |  1.16   |
| wta     | 2025-10 | wta|b365|resid|w=0.25|thr=0.03|stale=on |      8 |     6.75 |  0.345  |
| wta     | 2025-11 | wta|b365|resid|w=0.25|thr=0.03|stale=on |      0 |     0    |  0      |
| wta     | 2026-01 | wta|b365|resid|w=0.25|thr=0.03|stale=on |     12 |     8.5  | -3.475  |
| wta     | 2026-02 | wta|b365|resid|w=0.25|thr=0.03|stale=on |      3 |     2.75 | -0.65   |
| wta     | 2026-03 | wta|b365|resid|w=0.25|thr=0.03|stale=on |      6 |     4.5  | -2.7    |
| wta     | 2026-04 | wta|b365|resid|w=0.05|thr=0.03|stale=on |      9 |     6.5  |  0.535  |
| wta     | 2026-05 | wta|b365|resid|w=0.05|thr=0.03|stale=on |      4 |     2.5  | -1.35   |
| wta     | 2026-06 | wta|b365|resid|w=0.05|thr=0.03|stale=on |      3 |     1.5  | -1.5    |
| wta     | 2026-07 | wta|b365|resid|w=0.05|thr=0.03|stale=on |      3 |     1    | -1      |
| wta     | 2026-08 | wta|b365|resid|w=0.05|thr=0.03|stale=on |      1 |     0.25 | -0.25   |
| wta     | 2026-09 | wta|b365|resid|w=0.35|thr=0.04|stale=on |      4 |     1.75 |  1.56   |
| wta     | 2026-10 | wta|b365|resid|w=0.35|thr=0.04|stale=on |      2 |     0.75 | -0.75   |
| wta     | 2026-11 | wta|b365|resid|w=0.25|thr=0.03|stale=on |      3 |     2.25 |  0.255  |

Charts: `charts/equity_production.png`, `charts/equity_nested.png`, `charts/monthly_pnl_*.png`, `charts/drawdown_nested.png`, `charts/model_comparison.png`, `charts/calibration.png`, `charts/roi_by_odds.png`, `charts/roi_by_ev.png`.
