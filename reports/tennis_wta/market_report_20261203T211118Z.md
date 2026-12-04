# WTA market-residual backtest (20261203T211118Z)

> **Evidence class: HIST-untimed.** Historical prices with no observation time (tennis-data.co.uk, ESPN open/close). CLV here is mechanical and is **not** independent CLV evidence; ROI is a hypothesis test, not a validated edge. No strategy is approved for deployment (CLAUDE.md).

Taken odds = Bet365 (proxy; tennis-data has no opening line). Close = Pinnacle (Shin devig), else Betfair Exchange net of 5% commission (Shin) - tennis-data has no Pinnacle after Jan 2026. CLV is near-mechanical here (both prices are near-close) - judge by net units.

## Probability scores (OOS, matches with a sharp close)

| segment         | model    |    n |   brier |   log_loss |   accuracy |    ece |
|:----------------|:---------|-----:|--------:|-----------:|-----------:|-------:|
| ALL             | p_market | 5528 |  0.2021 |     0.5880 |     0.6796 | 0.0096 |
| ALL             | p_stats  | 5528 |  0.2174 |     0.6236 |     0.6496 | 0.0123 |
| ALL             | p_blend  | 5528 |  0.2049 |     0.5943 |     0.6728 | 0.0114 |
| ALL             | p_resid  | 5528 |  0.2025 |     0.5889 |     0.6747 | 0.0183 |
| 2024            | p_market | 1065 |  0.1992 |     0.5790 |     0.6732 | 0.0399 |
| 2024            | p_stats  | 1065 |  0.2225 |     0.6337 |     0.6357 | 0.0482 |
| 2024            | p_blend  | 1065 |  0.2044 |     0.5910 |     0.6638 | 0.0407 |
| 2024            | p_resid  | 1065 |  0.2004 |     0.5812 |     0.6742 | 0.0358 |
| 2025            | p_market | 2238 |  0.2069 |     0.6002 |     0.6761 | 0.0151 |
| 2025            | p_stats  | 2238 |  0.2198 |     0.6296 |     0.6416 | 0.0159 |
| 2025            | p_blend  | 2238 |  0.2091 |     0.6048 |     0.6689 | 0.0149 |
| 2025            | p_resid  | 2238 |  0.2065 |     0.5998 |     0.6729 | 0.0287 |
| 2026            | p_market | 2225 |  0.1988 |     0.5800 |     0.6863 | 0.0239 |
| 2026            | p_stats  | 2225 |  0.2126 |     0.6126 |     0.6643 | 0.0292 |
| 2026            | p_blend  | 2225 |  0.2009 |     0.5852 |     0.6809 | 0.0198 |
| 2026            | p_resid  | 2225 |  0.1995 |     0.5815 |     0.6769 | 0.0274 |
| anchor=ALL      | p_market | 5528 |  0.2021 |     0.5880 |     0.6796 | 0.0096 |
| anchor=ALL      | p_stats  | 5528 |  0.2174 |     0.6236 |     0.6496 | 0.0123 |
| anchor=ALL      | p_blend  | 5528 |  0.2049 |     0.5943 |     0.6728 | 0.0114 |
| anchor=ALL      | p_resid  | 5528 |  0.2025 |     0.5889 |     0.6747 | 0.0183 |
| anchor=betfair  | p_market | 2209 |  0.1992 |     0.5811 |     0.6840 | 0.0260 |
| anchor=betfair  | p_stats  | 2209 |  0.2123 |     0.6123 |     0.6632 | 0.0302 |
| anchor=betfair  | p_blend  | 2209 |  0.2011 |     0.5859 |     0.6781 | 0.0229 |
| anchor=betfair  | p_resid  | 2209 |  0.2001 |     0.5832 |     0.6754 | 0.0293 |
| anchor=pinnacle | p_market | 3319 |  0.2041 |     0.5925 |     0.6767 | 0.0093 |
| anchor=pinnacle | p_stats  | 3319 |  0.2208 |     0.6311 |     0.6406 | 0.0161 |
| anchor=pinnacle | p_blend  | 3319 |  0.2074 |     0.5998 |     0.6692 | 0.0157 |
| anchor=pinnacle | p_resid  | 3319 |  0.2041 |     0.5927 |     0.6743 | 0.0166 |
| completed only  | p_market | 5360 |  0.1997 |     0.5823 |     0.6853 | 0.0092 |
| completed only  | p_stats  | 5360 |  0.2150 |     0.6181 |     0.6558 | 0.0115 |
| completed only  | p_blend  | 5360 |  0.2024 |     0.5887 |     0.6785 | 0.0127 |
| completed only  | p_resid  | 5360 |  0.2001 |     0.5833 |     0.6799 | 0.0175 |

## Paper betting (1/4-Kelly -> units, 1u = 1% bankroll, cap 2u)

| model   |   bets |   settled |   units_staked |   net_units |     roi | roi_ci90        |   mean_clv |   beat_close |   win_rate |   avg_odds |
|:--------|-------:|----------:|---------------:|------------:|--------:|:----------------|-----------:|-------------:|-----------:|-----------:|
| p_resid |    137 |       137 |          169.5 |      -16.99 | -0.1003 | [-0.269, 0.083] |     0.0372 |            1 |      0.394 |       2.86 |
| p_blend |    279 |       279 |          359.5 |      -26.61 | -0.074  | [-0.240, 0.095] |     0.0301 |            1 |      0.355 |       3.29 |
| p_stats |    285 |       285 |          502.5 |      -24.85 | -0.0495 | [-0.215, 0.135] |     0.0293 |            1 |      0.351 |       3.32 |

## Audit table: Taken odds -> Model prob -> Close odds -> Result -> CLV & net units (last 25 bets, p_resid)

| date       | match                                     | pick              |   taken_odds_b365 |   model_prob |   close_odds | close_src   |   fair_close_prob | result   |   clv_pct |   units |   net_units |
|:-----------|:------------------------------------------|:------------------|------------------:|-------------:|-------------:|:------------|------------------:|:---------|----------:|--------:|------------:|
| 2026-05-06 | Eva Lys v Katie Boulter                   | Eva Lys           |             2.300 |        0.470 |        2.200 | betfair     |             0.454 | W        |     0.044 |   1.500 |       1.950 |
| 2026-05-08 | Ann Li v Liudmila Samsonova               | Ann Li            |             2.200 |        0.516 |        2.040 | betfair     |             0.489 | L        |     0.075 |   2.000 |      -2.000 |
| 2026-05-09 | Elise Mertens v Jasmine Paolini           | Jasmine Paolini   |             2.100 |        0.501 |        2.040 | betfair     |             0.490 | L        |     0.029 |   1.000 |      -1.000 |
| 2026-05-24 | Sorana Cirstea v Ksenia Efremova          | Ksenia Efremova   |            15.000 |        0.088 |       14.500 | betfair     |             0.067 | L        |     0.010 |   0.500 |      -0.500 |
| 2026-06-15 | Jessica Bouzas Maneiro v Himeno Sakatsume | Himeno Sakatsume  |             2.630 |        0.421 |        2.600 | betfair     |             0.382 | L        |     0.004 |   1.500 |      -1.500 |
| 2026-06-15 | Janice Tjen v Tatjana Maria               | Janice Tjen       |             2.500 |        0.498 |        2.420 | betfair     |             0.414 | L        |     0.036 |   2.000 |      -2.000 |
| 2026-07-13 | Martha Matoula v Elena Micic              | Martha Matoula    |             2.300 |        0.461 |        2.260 | betfair     |             0.440 | L        |     0.013 |   1.000 |      -1.000 |
| 2026-07-21 | Maya Joint v Laura Samson                 | Laura Samson      |             2.500 |        0.450 |        2.380 | betfair     |             0.418 | L        |     0.044 |   2.000 |      -2.000 |
| 2026-07-21 | Lilli Tagger v Gao Xinyu                  | Gao Xinyu         |             2.630 |        0.427 |        2.480 | betfair     |             0.393 | L        |     0.034 |   1.750 |      -1.750 |
| 2026-07-29 | Ashlyn Krueger v Naomi Osaka              | Ashlyn Krueger    |             3.500 |        0.347 |        3.250 | betfair     |             0.304 | L        |     0.065 |   2.000 |      -2.000 |
| 2026-08-01 | Katie Volynets v Darja Vidmanova          | Darja Vidmanova   |             2.750 |        0.389 |        2.720 | betfair     |             0.365 | W        |     0.005 |   1.000 |       1.750 |
| 2026-08-03 | Anna Bondar v Anhelina Kalinina           | Anna Bondar       |             2.630 |        0.390 |        2.600 | betfair     |             0.384 | W        |     0.009 |   0.250 |       0.407 |
| 2026-08-04 | Zhang Shuai v Jelena Ostapenko            | Zhang Shuai       |             3.000 |        0.394 |        2.920 | betfair     |             0.342 | W        |     0.027 |   2.000 |       4.000 |
| 2026-09-15 | Elsa Jacquemot v Liudmila Samsonova       | Elsa Jacquemot    |             4.500 |        0.261 |        4.400 | betfair     |             0.226 | L        |     0.018 |   1.250 |      -1.250 |
| 2026-09-16 | Jazmin Ortenzi v Chloe Paquet             | Jazmin Ortenzi    |             2.380 |        0.472 |        2.280 | betfair     |             0.437 | W        |     0.040 |   2.000 |       2.760 |
| 2026-09-17 | Alina Charaeva v Elina Avanesyan          | Alina Charaeva    |             2.100 |        0.500 |        2.060 | betfair     |             0.482 | W        |     0.013 |   1.000 |       1.100 |
| 2026-09-17 | Paula Badosa v Jazmin Ortenzi             | Jazmin Ortenzi    |            13.000 |        0.088 |       11.500 | betfair     |             0.085 | L        |     0.104 |   0.250 |      -0.250 |
| 2026-09-21 | Rebecca Sramkova v Maja Chwalinska        | Rebecca Sramkova  |             2.750 |        0.376 |        2.740 | betfair     |             0.364 | L        |     0.001 |   0.250 |      -0.250 |
| 2026-10-01 | Daria Kasatkina v Paula Badosa            | Daria Kasatkina   |             3.000 |        0.342 |        2.940 | betfair     |             0.337 | L        |     0.011 |   0.250 |      -0.250 |
| 2026-10-03 | Jelena Ostapenko v Paula Badosa           | Jelena Ostapenko  |             2.500 |        0.413 |        2.400 | betfair     |             0.413 | W        |     0.031 |   0.500 |       0.750 |
| 2026-10-14 | Sonay Kartal v Belinda Bencic             | Sonay Kartal      |             3.000 |        0.354 |        2.960 | betfair     |             0.336 | W        |     0.007 |   0.750 |       1.500 |
| 2026-10-14 | Iva Jovic v Dayana Yastremska             | Dayana Yastremska |             4.000 |        0.266 |        3.600 | betfair     |             0.277 | L        |     0.107 |   0.500 |      -0.500 |
| 2026-10-26 | Alexandra Eala v Mika Stojsavljevic       | Alexandra Eala    |             1.130 |        0.908 |        1.110 | betfair     |             0.895 | W        |     0.011 |   2.000 |       0.260 |
| 2026-11-03 | Sorana Cirstea v Maria Timofeeva          | Maria Timofeeva   |             3.000 |        0.357 |        2.740 | betfair     |             0.360 | L        |     0.080 |   0.750 |      -0.750 |
| 2026-11-04 | Talia Gibson v Aliaksandra Sasnovich      | Talia Gibson      |             2.630 |        0.405 |        2.560 | betfair     |             0.391 | L        |     0.027 |   0.750 |      -0.750 |

Full table: `market_audit_20261203T211118Z.csv`

## Reliability (p_resid)

| bin     |   n |   mean_pred |   observed |
|:--------|----:|------------:|-----------:|
| 0.0-0.1 | 179 |       0.066 |      0.067 |
| 0.1-0.2 | 430 |       0.155 |      0.184 |
| 0.2-0.3 | 648 |       0.253 |      0.259 |
| 0.3-0.4 | 750 |       0.351 |      0.368 |
| 0.4-0.5 | 778 |       0.450 |      0.481 |
| 0.5-0.6 | 848 |       0.553 |      0.525 |
| 0.6-0.7 | 775 |       0.648 |      0.655 |
| 0.7-0.8 | 577 |       0.749 |      0.733 |
| 0.8-0.9 | 384 |       0.846 |      0.865 |
| 0.9-1.0 | 159 |       0.933 |      0.918 |

## Run details

```json
{
 "tour": "wta",
 "n_test_with_odds": 5528,
 "test_window": "2024-07-01 -> 2026-12-04",
 "train_window_days": 730,
 "half_life_days": null,
 "residual_l2": 30.0,
 "residual_coefs_last_fold": {
  "b_mkt": 1.1231,
  "b0": 0.0404,
  "elo_diff": -0.0857,
  "selo_diff": 0.0134,
  "logit_p_sr": 0.0,
  "log_rank_ratio": 0.0,
  "rest_diff": -0.0643,
  "matches14_diff": -0.0445,
  "minutes7_diff": 0.0,
  "sets14_diff": 0.0975,
  "surface_switch_diff": -0.0483,
  "exp_surface_diff": -0.0916,
  "elo_x_bo5": 0.0,
  "bp_save_diff": 0.0,
  "bp_conv_diff": 0.0,
  "lefty_matchup": 0.0,
  "form_diff": -0.0393,
  "layoff_diff": 0.0656
 },
 "b_mkt_by_fold": {
  "2024-07": 1.0209,
  "2024-08": 1.0816,
  "2024-09": 1.1656,
  "2024-10": 1.1796,
  "2024-11": 1.1716,
  "2024-12": 1.1732,
  "2025-01": 1.1665,
  "2025-02": 1.1704,
  "2025-03": 1.1955,
  "2025-04": 1.1815,
  "2025-05": 1.1975,
  "2025-06": 1.2057,
  "2025-07": 1.1989,
  "2025-08": 1.1643,
  "2025-09": 1.1719,
  "2025-10": 1.1612,
  "2025-11": 1.1463,
  "2025-12": 1.1498,
  "2026-01": 1.1487,
  "2026-02": 1.1785,
  "2026-03": 1.1616,
  "2026-04": 1.1788,
  "2026-05": 1.1842,
  "2026-06": 1.1564,
  "2026-07": 1.1722,
  "2026-08": 1.1515,
  "2026-09": 1.1292,
  "2026-10": 1.1105,
  "2026-11": 1.1119,
  "2026-12": 1.1231
 }
}
```