# Combined performance (NBA + ATP + WTA)

> **Evidence class: HIST-untimed.** Historical prices with no observation time (tennis-data.co.uk, ESPN open/close). CLV here is mechanical and is **not** independent CLV evidence; ROI is a hypothesis test, not a validated edge. No strategy is approved for deployment (CLAUDE.md).

Bets from all three sports in date order, same staking. "production" = NBA at the opening line + ATP/WTA market-residual at Bet365, all at production settings.

## Combined

| strategy                    | period       |   bets |   settled | win_rate   |   avg_odds |   avg_stake_u |   units_staked |   net_units | roi    | roi_ci90_lo   | roi_ci90_hi   |   max_drawdown_u |   worst_dd_pct_bankroll |   longest_losing_streak | mean_clv   |   start_bankroll |   end_bankroll |
|:----------------------------|:-------------|-------:|----------:|:-----------|-----------:|--------------:|---------------:|------------:|:-------|:--------------|:--------------|-----------------:|------------------------:|------------------------:|:-----------|-----------------:|---------------:|
| production                  | development  |    601 |       599 | 50.7%      |      2.545 |         0.796 |         477    |       36.45 | +7.6%  | +0.3%         | +15.1%        |            -9.66 |                    9.66 |                       7 | +7.2%      |             1000 |         1364.5 |
| production                  | full         |    752 |       750 | 50.9%      |      2.465 |         0.77  |         577.25 |       28.02 | +4.9%  | -1.8%         | +11.0%        |           -23.28 |                   23.28 |                       6 | +7.2%      |             1000 |         1280.2 |
| production                  | holdout_2026 |    151 |       151 | 51.7%      |      2.149 |         0.664 |         100.25 |       -8.43 | -8.4%  | -21.8%        | +5.5%         |           -21.01 |                   21.01 |                       7 |            |             1000 |          915.7 |
| production_variant_at_close | development  |    100 |       100 | 41.0%      |      2.6   |         0.905 |          90.5  |       -9.86 | -10.9% | -29.1%        | +8.4%         |           -19.55 |                   19.55 |                       6 |            |             1000 |          901.4 |
| production_variant_at_close | full         |    100 |       100 | 41.0%      |      2.6   |         0.905 |          90.5  |       -9.86 | -10.9% | -29.1%        | +8.4%         |           -19.55 |                   19.55 |                       6 |            |             1000 |          901.4 |
| production_variant_at_close | holdout_2026 |      0 |         0 |            |            |               |           0    |        0    |        |               |               |                  |                         |                         |            |             1000 |         1000   |
| dev_best_compliant          | development  |    335 |       333 | 49.2%      |      2.79  |         0.582 |         193.75 |       37.53 | +19.4% | +7.8%         | +30.7%        |            -5.06 |                    5.06 |                       9 | +17.2%     |             1000 |         1375.3 |
| dev_best_compliant          | full         |    456 |       454 | 50.0%      |      2.648 |         0.613 |         278.5  |       37.17 | +13.4% | +4.2%         | +22.3%        |           -17.17 |                   17.17 |                       8 | +17.2%     |             1000 |         1371.7 |
| dev_best_compliant          | holdout_2026 |    121 |       121 | 52.1%      |      2.257 |         0.7   |          84.75 |       -0.36 | -0.4%  | -15.5%        | +14.7%        |           -13.67 |                   13.67 |                       6 |            |             1000 |          996.4 |
| dev_best_experimental       | development  |    359 |       355 | 49.9%      |      2.816 |         0.563 |         199.75 |       42.01 | +21.0% | +10.3%        | +32.4%        |            -5.24 |                    5.24 |                       8 | +17.7%     |             1000 |         1420.1 |
| dev_best_experimental       | full         |    495 |       491 | 50.1%      |      2.695 |         0.589 |         289.25 |       44.87 | +15.5% | +6.6%         | +24.5%        |           -18.38 |                   18.38 |                       9 | +20.8%     |             1000 |         1448.7 |
| dev_best_experimental       | holdout_2026 |    136 |       136 | 50.7%      |      2.378 |         0.658 |          89.5  |        2.85 | +3.2%  | -12.0%        | +19.5%        |           -13.14 |                   13.14 |                       7 | +60.2%     |             1000 |         1028.5 |
| nested                      | development  |    159 |       158 | 52.5%      |      2.442 |         0.6   |          94.75 |       15.23 | +16.1% | +2.1%         | +31.3%        |            -4.78 |                    4.78 |                       5 | -4.3%      |             1000 |         1152.3 |
| nested                      | full         |    290 |       289 | 52.2%      |      2.329 |         0.631 |         182.25 |       13.76 | +7.5%  | -3.2%         | +17.8%        |           -17.09 |                   17.09 |                       8 | -4.3%      |             1000 |         1137.6 |
| nested                      | holdout_2026 |    131 |       131 | 51.9%      |      2.194 |         0.668 |          87.5  |       -1.47 | -1.7%  | -16.3%        | +11.9%        |           -13.61 |                   13.61 |                       7 |            |             1000 |          985.3 |

## By sport (full period and 2026 holdout)

| strategy                    | sport   | period       |   bets |   net_units | roi     | roi_ci90_lo   | roi_ci90_hi   |   max_drawdown_u |
|:----------------------------|:--------|:-------------|-------:|------------:|:--------|:--------------|:--------------|-----------------:|
| dev_best_compliant          | atp     | holdout_2026 |     62 |        5.74 | +12.8%  | -9.2%         | +35.4%        |            -5.81 |
| dev_best_compliant          | atp     | full         |    179 |       16.21 | +12.9%  | -0.4%         | +26.0%        |            -6.38 |
| dev_best_compliant          | nba     | holdout_2026 |      0 |        0    |         |               |               |                  |
| dev_best_compliant          | nba     | full         |    105 |       15.77 | +37.1%  | +9.8%         | +67.1%        |            -3.25 |
| dev_best_compliant          | wta     | holdout_2026 |     59 |       -6.11 | -15.3%  | -37.7%        | +6.2%         |           -10.38 |
| dev_best_compliant          | wta     | full         |    172 |        5.2  | +4.7%   | -9.4%         | +18.4%        |           -13.35 |
| dev_best_experimental       | atp     | holdout_2026 |     62 |        5.74 | +12.8%  | -9.2%         | +35.4%        |            -5.81 |
| dev_best_experimental       | atp     | full         |    179 |       16.21 | +12.9%  | -0.4%         | +26.0%        |            -6.38 |
| dev_best_experimental       | nba     | holdout_2026 |      9 |        3.3  | +119.8% | -23.8%        | +249.2%       |            -0.5  |
| dev_best_experimental       | nba     | full         |    124 |       21.34 | +45.2%  | +17.2%        | +72.5%        |            -3.2  |
| dev_best_experimental       | wta     | holdout_2026 |     65 |       -6.18 | -14.7%  | -36.4%        | +6.0%         |           -11.01 |
| dev_best_experimental       | wta     | full         |    192 |        7.32 | +6.3%   | -6.7%         | +19.7%        |           -13.47 |
| nested                      | atp     | holdout_2026 |     81 |        7.86 | +14.2%  | -2.5%         | +32.6%        |            -6.09 |
| nested                      | atp     | full         |    153 |       15.68 | +15.9%  | +0.9%         | +29.8%        |            -6.92 |
| nested                      | nba     | holdout_2026 |      0 |        0    |         |               |               |                  |
| nested                      | nba     | full         |      3 |        0.02 | +1.1%   | -100.0%       | +77.0%        |            -1    |
| nested                      | wta     | holdout_2026 |     50 |       -9.32 | -28.9%  | -53.4%        | -5.6%         |           -10.93 |
| nested                      | wta     | full         |    134 |       -1.94 | -2.4%   | -16.9%        | +11.9%        |           -13.64 |
| production                  | atp     | holdout_2026 |     71 |        2.4  | +5.3%   | -13.9%        | +26.1%        |            -6.74 |
| production                  | atp     | full         |    203 |        9.69 | +7.5%   | -4.9%         | +19.4%        |            -9.97 |
| production                  | nba     | holdout_2026 |      0 |        0    |         |               |               |                  |
| production                  | nba     | full         |    309 |       17.96 | +6.1%   | -3.8%         | +15.7%        |           -10.47 |
| production                  | wta     | holdout_2026 |     80 |      -10.83 | -19.7%  | -37.1%        | -1.2%         |           -16.46 |
| production                  | wta     | full         |    240 |        0.37 | +0.2%   | -10.4%        | +11.1%        |           -18.92 |
| production_variant_at_close | nba     | holdout_2026 |      0 |        0    |         |               |               |                  |
| production_variant_at_close | nba     | full         |    100 |       -9.86 | -10.9%  | -29.1%        | +8.4%         |           -19.55 |

## ROI by odds range (nested selection)

| sport   | bucket   |   bets |   staked |     pnl |     roi |
|:--------|:---------|-------:|---------:|--------:|--------:|
| atp     | <1.5     |     20 |    24    |  5.05   |  0.2104 |
| atp     | 1.5-2    |     49 |    35.25 | -2.5525 | -0.0724 |
| atp     | 2-2.5    |     49 |    26    |  6.6125 |  0.2543 |
| atp     | 2.5-3.5  |     30 |    11.25 |  6.0675 |  0.5393 |
| atp     | 3.5+     |      5 |     2    |  0.5    |  0.25   |
| nba     | 2-2.5    |      1 |     0.75 |  1.02   |  1.36   |
| nba     | 3.5+     |      2 |     1    | -1      | -1      |
| wta     | <1.5     |     11 |    15.25 | -1.825  | -0.1197 |
| wta     | 1.5-2    |     46 |    37.75 |  1.91   |  0.0506 |
| wta     | 2-2.5    |     33 |    17    |  0.435  |  0.0256 |
| wta     | 2.5-3.5  |     34 |     9.5  |  0.04   |  0.0042 |
| wta     | 3.5+     |      9 |     2.5  | -2.5    | -1      |

## ROI by EV range (nested selection)

| sport   | bucket   |   bets |   staked |     pnl |     roi |
|:--------|:---------|-------:|---------:|--------:|--------:|
| atp     | 2-4%     |     72 |    38.75 |  6.8975 |  0.178  |
| atp     | 4-7%     |     41 |    32.75 | -0.0225 | -0.0007 |
| atp     | 7-10%    |     19 |    19.25 |  6.8875 |  0.3578 |
| atp     | 10%+     |     21 |     7.75 |  1.915  |  0.2471 |
| nba     | 4-7%     |      3 |     1.75 |  0.02   |  0.0114 |
| wta     | 0-2%     |      1 |     0.25 | -0.25   | -1      |
| wta     | 2-4%     |     44 |    23    | -2.49   | -0.1083 |
| wta     | 4-7%     |     64 |    46.5  |  5.025  |  0.1081 |
| wta     | 7-10%    |     15 |     9.75 | -2.725  | -0.2795 |
| wta     | 10%+     |      9 |     2.5  | -1.5    | -0.6    |

## Sample size

- A 90% CI on ROI of roughly ±10–25 points is typical at 100–300 bets with these odds.
- Distinguishing a true +3% ROI from zero needs on the order of **5,000+ bets**.
- No strategy here comes close, so **every result is statistically inconclusive or negative**.
