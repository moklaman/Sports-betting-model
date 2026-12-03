# NBA out-of-sample backtest (20261203T203544Z)

## Scores (lower Brier / log loss is better)

| segment            | model       |    n |   brier |   log_loss |   accuracy |    ece |
|:-------------------|:------------|-----:|--------:|-----------:|-----------:|-------:|
| ALL                | p_model     | 4269 |  0.2106 |     0.6085 |     0.6655 | 0.0146 |
| ALL                | p_elo       | 4269 |  0.2120 |     0.6118 |     0.6653 | 0.0398 |
| ALL                | p_home_rate | 4269 |  0.2480 |     0.6892 |     0.5463 | 0.0126 |
| 2023               | p_model     | 1312 |  0.2105 |     0.6085 |     0.6585 | 0.0395 |
| 2023               | p_elo       | 1312 |  0.2126 |     0.6125 |     0.6608 | 0.0405 |
| 2023               | p_home_rate | 1312 |  0.2483 |     0.6897 |     0.5457 | 0.0187 |
| 2024               | p_model     | 1314 |  0.2112 |     0.6089 |     0.6621 | 0.0214 |
| 2024               | p_elo       | 1314 |  0.2123 |     0.6115 |     0.6568 | 0.0417 |
| 2024               | p_home_rate | 1314 |  0.2481 |     0.6893 |     0.5457 | 0.0125 |
| 2025               | p_model     | 1321 |  0.2069 |     0.6008 |     0.6798 | 0.0272 |
| 2025               | p_elo       | 1321 |  0.2078 |     0.6036 |     0.6858 | 0.0422 |
| 2025               | p_home_rate | 1321 |  0.2470 |     0.6871 |     0.5549 | 0.0002 |
| 2026               | p_model     |  322 |  0.2237 |     0.6382 |     0.6491 | 0.0650 |
| 2026               | p_elo       |  322 |  0.2259 |     0.6436 |     0.6335 | 0.0953 |
| 2026               | p_home_rate |  322 |  0.2513 |     0.6958 |     0.5155 | 0.0395 |
| type=ALL           | p_model     | 4269 |  0.2106 |     0.6085 |     0.6655 | 0.0146 |
| type=playin        | p_model     |    6 |  0.2690 |     0.7319 |     0.5000 | 0.3355 |
| type=playoffs      | p_model     |  251 |  0.2260 |     0.6446 |     0.6215 | 0.0714 |
| type=regular       | p_model     | 4012 |  0.2095 |     0.6060 |     0.6685 | 0.0151 |
| phase=ALL          | p_model     | 4269 |  0.2106 |     0.6085 |     0.6655 | 0.0146 |
| phase=early(<10gp) | p_model     |  622 |  0.2138 |     0.6142 |     0.6495 | 0.0462 |
| phase=settled      | p_model     | 3647 |  0.2100 |     0.6075 |     0.6682 | 0.0146 |
| sched=ALL          | p_model     | 4269 |  0.2106 |     0.6085 |     0.6655 | 0.0146 |
| sched=b2b_involved | p_model     | 1207 |  0.2101 |     0.6080 |     0.6769 | 0.0225 |
| sched=no_b2b       | p_model     | 3062 |  0.2108 |     0.6087 |     0.6610 | 0.0222 |

## Reliability (primary model)

| bin     |   n |   mean_pred |   observed |
|:--------|----:|------------:|-----------:|
| 0.0-0.1 |  10 |       0.084 |      0.100 |
| 0.1-0.2 | 106 |       0.165 |      0.142 |
| 0.2-0.3 | 331 |       0.256 |      0.215 |
| 0.3-0.4 | 485 |       0.353 |      0.336 |
| 0.4-0.5 | 687 |       0.451 |      0.444 |
| 0.5-0.6 | 833 |       0.551 |      0.550 |
| 0.6-0.7 | 771 |       0.651 |      0.632 |
| 0.7-0.8 | 649 |       0.747 |      0.767 |
| 0.8-0.9 | 345 |       0.840 |      0.829 |
| 0.9-1.0 |  52 |       0.917 |      0.923 |

## Run details

```json
{
  "sport": "nba",
  "markets": "moneyline (scored), spread/total (MAE/RMSE; no historical lines to score cover%)",
  "train_start": 2021,
  "test_seasons": [
    2023,
    2024,
    2025,
    2026
  ],
  "features": [
    "elo_diff",
    "net_diff",
    "rest_diff",
    "home_b2b",
    "away_b2b",
    "home_3in4",
    "away_3in4",
    "early_season",
    "is_playoffs",
    "travel_diff_1000km",
    "away_tz_shift",
    "altitude_home",
    "altitude_x_away_b2b"
  ],
  "coefficients_per_sd_by_fold": {
    "2023": {
      "elo_diff": 0.6437,
      "net_diff": -0.0103,
      "rest_diff": 0.1046,
      "home_b2b": -0.0914,
      "away_b2b": 0.0795,
      "home_3in4": 0.0195,
      "away_3in4": 0.0148,
      "early_season": 0.0288,
      "is_playoffs": 0.0466,
      "travel_diff_1000km": 0.0886,
      "away_tz_shift": -0.0535,
      "altitude_home": 0.0668,
      "altitude_x_away_b2b": -0.0301,
      "intercept(home edge)": 0.2846
    },
    "2024": {
      "elo_diff": 0.696,
      "net_diff": 0.03,
      "rest_diff": 0.0685,
      "home_b2b": -0.1081,
      "away_b2b": 0.0972,
      "home_3in4": -0.0035,
      "away_3in4": 0.0275,
      "early_season": 0.0353,
      "is_playoffs": 0.0449,
      "travel_diff_1000km": 0.0999,
      "away_tz_shift": -0.0475,
      "altitude_home": 0.0748,
      "altitude_x_away_b2b": -0.0247,
      "intercept(home edge)": 0.2624
    },
    "2025": {
      "elo_diff": 0.677,
      "net_diff": 0.1079,
      "rest_diff": 0.0645,
      "home_b2b": -0.1253,
      "away_b2b": 0.1086,
      "home_3in4": 0.0118,
      "away_3in4": 0.0013,
      "early_season": 0.0323,
      "is_playoffs": 0.0403,
      "travel_diff_1000km": 0.0703,
      "away_tz_shift": -0.0291,
      "altitude_home": 0.0423,
      "altitude_x_away_b2b": -0.0098,
      "intercept(home edge)": 0.251
    },
    "2026": {
      "elo_diff": 0.6593,
      "net_diff": 0.1673,
      "rest_diff": 0.0524,
      "home_b2b": -0.1148,
      "away_b2b": 0.0883,
      "home_3in4": -0.0045,
      "away_3in4": 0.0104,
      "early_season": 0.0376,
      "is_playoffs": 0.0319,
      "travel_diff_1000km": 0.0698,
      "away_tz_shift": -0.0162,
      "altitude_home": 0.0427,
      "altitude_x_away_b2b": -0.0243,
      "intercept(home edge)": 0.2535
    }
  },
  "residual_sd_by_fold": {
    "2023": {
      "margin_sd": 13.62,
      "total_sd": 18.64
    },
    "2024": {
      "margin_sd": 13.8,
      "total_sd": 18.48
    },
    "2025": {
      "margin_sd": 13.89,
      "total_sd": 18.47
    },
    "2026": {
      "margin_sd": 14.04,
      "total_sd": 18.56
    }
  },
  "margin_total_errors_by_season": [
    {
      "season": 2023,
      "n": 1312,
      "margin_mae": 11.04,
      "margin_rmse": 14.18,
      "total_mae": 14.6,
      "total_rmse": 18.19
    },
    {
      "season": 2024,
      "n": 1314,
      "margin_mae": 11.07,
      "margin_rmse": 14.17,
      "total_mae": 14.81,
      "total_rmse": 18.52
    },
    {
      "season": 2025,
      "n": 1321,
      "margin_mae": 11.44,
      "margin_rmse": 14.64,
      "total_mae": 15.1,
      "total_rmse": 18.94
    },
    {
      "season": 2026,
      "n": 322,
      "margin_mae": 11.27,
      "margin_rmse": 14.47,
      "total_mae": 15.4,
      "total_rmse": 19.34
    }
  ],
  "unmodeled_in_backtest": [
    "player availability (live-only heuristic, see nba/availability.py)",
    "referees",
    "on/off lineup ratings",
    "shot-profile mismatch",
    "closing odds (no historical odds file)"
  ],
  "b2b_games_in_test": 1207
}
```
