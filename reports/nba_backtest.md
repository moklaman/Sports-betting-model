# NBA backtest: point-in-time walk-forward simulation

> **Evidence class: HIST-untimed.** Historical prices with no observation time (tennis-data.co.uk, ESPN open/close). CLV here is mechanical and is **not** independent CLV evidence; ROI is a hypothesis test, not a validated edge. No strategy is approved for deployment (CLAUDE.md).

Monthly refits on the previous 24 months. Development = up to Dec 2025; **holdout = Jan 2026 onward, scored once** for the designated strategies only. Staking: 1/4-Kelly units (1u = 1% of a $1,000 starting bankroll, 0.25u steps, cap 2u, WARN scale-down), unchanged from production.

## Reading

**Data regime decides everything.**
- ESPN lists ~11 US books for Jan–Jun 2024, then ONE book (ESPN BET 2024-25, DraftKings from 2025-26).
- The production rule ("the retail price must beat the devigged market") can only fire when several books exist. So
  **production NBA bets exist only in Jan–Jun 2024, and the 2026 holdout has 0 production bets.**
- The NBA "open" scenario bets the best OPENING line across books; its time is unknown. The `production_variant_at_close`
  row applies the same rules to closing lines in the same period, and it lost money.
- The positive opening-line result therefore comes from **line-shopping stale openers**, not from model skill:
  - the market beats the model at both open and close (log loss table);
  - selected opening prices show large mean CLV against the consensus close.
- Opening lines carry low limits and an unknown posting time, so this result is **not evidence of a deployable edge**.
- The dev-best experimental config drops the stale-line test. It was chosen from 448 configs, so its development
  ROI is inflated by selection, and it has only 9 holdout bets.

## Strategies

```json
{
 "production": [
  "nba|close|stats|w=0.25|thr=0.02|stale=on",
  "nba|open|stats|w=0.25|thr=0.02|stale=on"
 ],
 "dev_best_compliant": "nba|open|stats|w=0.25|thr=0.1|stale=on",
 "dev_best_experimental": "nba|open|stats|w=0.2|thr=0.1|stale=off"
}
```

Production = `{'model': 'stats', 'w': 0.25, 'thr': 0.02, 'stale_test': True}` (markets/edge.py MODEL_WEIGHT, MIN_EV).

## Performance (settled bets; ROI CI = 90% bootstrap)

| strategy                    | period       |   bets |   settled | win_rate   |   avg_odds |   avg_stake_u |   units_staked |   net_units | roi     | roi_ci90_lo   | roi_ci90_hi   |   max_drawdown_u |   worst_dd_pct_bankroll |   longest_losing_streak | mean_clv   |   start_bankroll |   end_bankroll |
|:----------------------------|:-------------|-------:|----------:|:-----------|-----------:|--------------:|---------------:|------------:|:--------|:--------------|:--------------|-----------------:|------------------------:|------------------------:|:-----------|-----------------:|---------------:|
| production                  | development  |    309 |       309 | 47.6%      |      2.702 |         0.947 |         292.75 |       17.96 | +6.1%   | -3.8%         | +15.7%        |           -10.47 |                   10.47 |                       6 | +7.2%      |             1000 |         1179.6 |
| production                  | full         |    309 |       309 | 47.6%      |      2.702 |         0.947 |         292.75 |       17.96 | +6.1%   | -3.8%         | +15.7%        |           -10.47 |                   10.47 |                       6 | +7.2%      |             1000 |         1179.6 |
| production                  | holdout_2026 |      0 |         0 |            |            |               |           0    |        0    |         |               |               |                  |                         |                         |            |             1000 |         1000   |
| production_variant_at_close | development  |    100 |       100 | 41.0%      |      2.6   |         0.905 |          90.5  |       -9.86 | -10.9%  | -29.1%        | +8.4%         |           -19.55 |                   19.55 |                       6 |            |             1000 |          901.4 |
| production_variant_at_close | full         |    100 |       100 | 41.0%      |      2.6   |         0.905 |          90.5  |       -9.86 | -10.9%  | -29.1%        | +8.4%         |           -19.55 |                   19.55 |                       6 |            |             1000 |          901.4 |
| production_variant_at_close | holdout_2026 |      0 |         0 |            |            |               |           0    |        0    |         |               |               |                  |                         |                         |            |             1000 |         1000   |
| dev_best_compliant          | development  |    105 |       105 | 43.8%      |      3.48  |         0.405 |          42.5  |       15.77 | +37.1%  | +9.8%         | +67.1%        |            -3.25 |                    3.25 |                       9 | +17.2%     |             1000 |         1157.7 |
| dev_best_compliant          | full         |    105 |       105 | 43.8%      |      3.48  |         0.405 |          42.5  |       15.77 | +37.1%  | +9.8%         | +67.1%        |            -3.25 |                    3.25 |                       9 | +17.2%     |             1000 |         1157.7 |
| dev_best_compliant          | holdout_2026 |      0 |         0 |            |            |               |           0    |        0    |         |               |               |                  |                         |                         |            |             1000 |         1000   |
| dev_best_experimental       | development  |    115 |       115 | 45.2%      |      3.529 |         0.387 |          44.5  |       18.04 | +40.5%  | +13.1%        | +68.3%        |            -3.75 |                    3.75 |                      10 | +17.7%     |             1000 |         1180.4 |
| dev_best_experimental       | full         |    124 |       124 | 45.2%      |      3.554 |         0.381 |          47.25 |       21.34 | +45.2%  | +17.2%        | +72.5%        |            -3.2  |                    3.2  |                       8 | +20.8%     |             1000 |         1213.4 |
| dev_best_experimental       | holdout_2026 |      9 |         9 | 44.4%      |      3.864 |         0.306 |           2.75 |        3.3  | +119.8% | -23.8%        | +249.2%       |            -0.5  |                    0.5  |                       2 | +60.2%     |             1000 |         1033   |
| nested                      | development  |      3 |         3 | 33.3%      |      3.337 |         0.583 |           1.75 |        0.02 | +1.1%   | -100.0%       | +77.0%        |            -1    |                    1    |                       2 | -4.3%      |             1000 |         1000.2 |
| nested                      | full         |      3 |         3 | 33.3%      |      3.337 |         0.583 |           1.75 |        0.02 | +1.1%   | -100.0%       | +77.0%        |            -1    |                    1    |                       2 | -4.3%      |             1000 |         1000.2 |
| nested                      | holdout_2026 |      0 |         0 |            |            |               |           0    |        0    |         |               |               |                  |                         |                         |            |             1000 |         1000   |

## Probability quality (log loss by period; lower = better)

| model            |   development |   full |   holdout_2026 |    n |   brier |    ece |
|:-----------------|--------------:|-------:|---------------:|-----:|--------:|-------:|
| market (close)   |        0.5906 | 0.5831 |         0.566  | 3793 |  0.2    | 0.0173 |
| market (open)    |        0.6011 | 0.5938 |         0.577  | 3793 |  0.2042 | 0.0171 |
| residual (close) |        0.5968 | 0.5883 |         0.5687 | 3793 |  0.2019 | 0.023  |
| residual (open)  |        0.6068 | 0.5989 |         0.5809 | 3793 |  0.2059 | 0.015  |
| stats            |        0.6152 | 0.6113 |         0.6023 | 3793 |  0.2119 | 0.0126 |

## Strategy grid (development only)

448 configs (model × weight × EV threshold × stale-line test × open/close). 262 had ≥ 100 development bets; 202 of those had positive ROI; 83 had a 90% CI above zero. With this many configs, about 5% would clear that bar by chance. Top 5 by development ROI:

| variant                                 |   dev_bets |   dev_net_units |   dev_roi |   dev_roi_ci90_lo |   dev_roi_ci90_hi |   dev_max_drawdown_u |
|:----------------------------------------|-----------:|----------------:|----------:|------------------:|------------------:|---------------------:|
| nba|open|stats|w=0.2|thr=0.1|stale=off  |        115 |           18.04 |    0.4054 |            0.1244 |            0.6572 |                -3.75 |
| nba|open|stats|w=0.25|thr=0.1|stale=on  |        105 |           15.77 |    0.371  |            0.104  |            0.7021 |                -3.25 |
| nba|open|resid|w=0.2|thr=0.07|stale=on  |        113 |           34.42 |    0.3382 |            0.1644 |            0.4958 |                -7.58 |
| nba|open|resid|w=0.2|thr=0.07|stale=off |        118 |           33.55 |    0.3218 |            0.1504 |            0.4876 |                -7.07 |
| nba|open|resid|w=0.25|thr=0.07|stale=on |        119 |           34.55 |    0.3071 |            0.1354 |            0.4606 |                -6.25 |

## Model variants (development log loss)

| variant            | scenario   | model         |   dev_logloss |   dev_brier |
|:-------------------|:-----------|:--------------|--------------:|------------:|
| base               | open       | p_stats       |       0.61524 |     0.21387 |
| base               | open       | p_resid_open  |       0.60683 |     0.20893 |
| base               | open       | p_mkt_open    |       0.60106 |     0.2071  |
| base               | close      | p_stats       |       0.61532 |     0.21389 |
| base               | close      | p_resid_close |       0.5968  |     0.20529 |
| base               | close      | p_mkt_close   |       0.59059 |     0.20312 |
| C=0.1              | open       | p_stats       |       0.61496 |     0.21376 |
| C=0.1              | open       | p_resid_open  |       0.60683 |     0.20893 |
| C=0.1              | open       | p_mkt_open    |       0.60106 |     0.2071  |
| C=0.1              | close      | p_stats       |       0.61505 |     0.21379 |
| C=0.1              | close      | p_resid_close |       0.5968  |     0.20529 |
| C=0.1              | close      | p_mkt_close   |       0.59059 |     0.20312 |
| C=10.0             | open       | p_stats       |       0.61527 |     0.21388 |
| C=10.0             | open       | p_resid_open  |       0.60683 |     0.20893 |
| C=10.0             | open       | p_mkt_open    |       0.60106 |     0.2071  |
| C=10.0             | close      | p_stats       |       0.61536 |     0.21391 |
| C=10.0             | close      | p_resid_close |       0.5968  |     0.20529 |
| C=10.0             | close      | p_mkt_close   |       0.59059 |     0.20312 |
| L2=10.0            | open       | p_stats       |       0.61524 |     0.21387 |
| L2=10.0            | open       | p_resid_open  |       0.60862 |     0.20941 |
| L2=10.0            | open       | p_mkt_open    |       0.60106 |     0.2071  |
| L2=10.0            | close      | p_stats       |       0.61532 |     0.21389 |
| L2=10.0            | close      | p_resid_close |       0.59858 |     0.20575 |
| L2=10.0            | close      | p_mkt_close   |       0.59059 |     0.20312 |
| L2=100.0           | open       | p_stats       |       0.61524 |     0.21387 |
| L2=100.0           | open       | p_resid_open  |       0.60495 |     0.20831 |
| L2=100.0           | open       | p_mkt_open    |       0.60106 |     0.2071  |
| L2=100.0           | close      | p_stats       |       0.61532 |     0.21389 |
| L2=100.0           | close      | p_resid_close |       0.59489 |     0.20467 |
| L2=100.0           | close      | p_mkt_close   |       0.59059 |     0.20312 |
| no_form            | open       | p_stats       |       0.61524 |     0.21387 |
| no_form            | open       | p_resid_open  |       0.60683 |     0.20893 |
| no_form            | open       | p_mkt_open    |       0.60106 |     0.2071  |
| no_form            | close      | p_stats       |       0.61532 |     0.21389 |
| no_form            | close      | p_resid_close |       0.5968  |     0.20529 |
| no_form            | close      | p_mkt_close   |       0.59059 |     0.20312 |
| no_travel          | open       | p_stats       |       0.61523 |     0.21383 |
| no_travel          | open       | p_resid_open  |       0.60646 |     0.20871 |
| no_travel          | open       | p_mkt_open    |       0.60106 |     0.2071  |
| no_travel          | close      | p_stats       |       0.6153  |     0.21386 |
| no_travel          | close      | p_resid_close |       0.59637 |     0.20505 |
| no_travel          | close      | p_mkt_close   |       0.59059 |     0.20312 |
| base+rolling_platt | open       | p_stats_platt |       0.61587 |     0.21413 |

## Nested walk-forward selection (config chosen each month from earlier months only)

| sport   | month   | chosen_config                          |   bets |   staked |   pnl |
|:--------|:--------|:---------------------------------------|-------:|---------:|------:|
| nba     | 2025-01 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2025-02 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2025-03 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2025-04 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2025-05 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2025-06 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2025-10 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2025-11 | nba|open|resid|w=0.2|thr=0.04|stale=on |      3 |     1.75 |  0.02 |
| nba     | 2025-12 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2026-01 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2026-02 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2026-03 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2026-04 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2026-05 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2026-06 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2026-10 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2026-11 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |
| nba     | 2026-12 | nba|open|resid|w=0.2|thr=0.04|stale=on |      0 |     0    |  0    |

Charts: `charts/equity_production.png`, `charts/equity_nested.png`, `charts/monthly_pnl_*.png`, `charts/drawdown_nested.png`, `charts/model_comparison.png`, `charts/calibration.png`, `charts/roi_by_odds.png`, `charts/roi_by_ev.png`.
