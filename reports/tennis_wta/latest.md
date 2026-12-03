# TENNIS_WTA out-of-sample backtest (20261203T203459Z)

## Scores (lower Brier / log loss is better)

| segment           | model   |     n |   brier |   log_loss |   accuracy |    ece |
|:------------------|:--------|------:|--------:|-----------:|-----------:|-------:|
| ALL               | p_model | 10897 |  0.2212 |     0.6316 |     0.6347 | 0.0109 |
| ALL               | p_elo   | 10897 |  0.2245 |     0.6389 |     0.6274 | 0.0358 |
| ALL               | p_sr    | 10897 |  0.2500 |     0.6931 |     0.5066 | 0.0066 |
| ALL               | p_rank  | 10897 |  0.2500 |     0.6931 |     0.5066 | 0.0002 |
| ALL               | p_coin  | 10897 |  0.2500 |     0.6931 |     0.5066 | 0.0066 |
| 2024              | p_model |  3310 |  0.2236 |     0.6365 |     0.6269 | 0.0285 |
| 2024              | p_elo   |  3310 |  0.2261 |     0.6426 |     0.6263 | 0.0450 |
| 2024              | p_sr    |  3310 |  0.2500 |     0.6931 |     0.5163 | 0.0163 |
| 2024              | p_rank  |  3310 |  0.2499 |     0.6929 |     0.5163 | 0.0129 |
| 2024              | p_coin  |  3310 |  0.2500 |     0.6931 |     0.5163 | 0.0163 |
| 2025              | p_model |  3539 |  0.2207 |     0.6311 |     0.6375 | 0.0153 |
| 2025              | p_elo   |  3539 |  0.2243 |     0.6390 |     0.6318 | 0.0341 |
| 2025              | p_sr    |  3539 |  0.2500 |     0.6931 |     0.5052 | 0.0052 |
| 2025              | p_rank  |  3539 |  0.2500 |     0.6931 |     0.5052 | 0.0028 |
| 2025              | p_coin  |  3539 |  0.2500 |     0.6931 |     0.5052 | 0.0052 |
| 2026              | p_model |  4048 |  0.2197 |     0.6280 |     0.6386 | 0.0220 |
| 2026              | p_elo   |  4048 |  0.2233 |     0.6358 |     0.6245 | 0.0372 |
| 2026              | p_sr    |  4048 |  0.2500 |     0.6931 |     0.4998 | 0.0002 |
| 2026              | p_rank  |  4048 |  0.2501 |     0.6933 |     0.4998 | 0.0076 |
| 2026              | p_coin  |  4048 |  0.2500 |     0.6931 |     0.4998 | 0.0002 |
| surface=ALL       | p_model | 10897 |  0.2212 |     0.6316 |     0.6347 | 0.0109 |
| surface=Clay      | p_model |  2466 |  0.2136 |     0.6150 |     0.6484 | 0.0262 |
| surface=Grass     | p_model |  1413 |  0.2222 |     0.6343 |     0.6405 | 0.0321 |
| surface=Hard      | p_model |  7018 |  0.2236 |     0.6369 |     0.6287 | 0.0179 |
| outcome=ALL       | p_model | 10897 |  0.2212 |     0.6316 |     0.6347 | 0.0109 |
| outcome=completed | p_model | 10548 |  0.2186 |     0.6257 |     0.6407 | 0.0087 |
| outcome=retired   | p_model |   349 |  0.3009 |     0.8094 |     0.4527 | 0.2148 |

## Reliability (primary model)

| bin     |    n |   mean_pred |   observed |
|:--------|-----:|------------:|-----------:|
| 0.0-0.1 |   46 |       0.079 |      0.000 |
| 0.1-0.2 |  446 |       0.161 |      0.161 |
| 0.2-0.3 | 1104 |       0.254 |      0.266 |
| 0.3-0.4 | 1799 |       0.353 |      0.364 |
| 0.4-0.5 | 2152 |       0.451 |      0.457 |
| 0.5-0.6 | 2245 |       0.550 |      0.540 |
| 0.6-0.7 | 1663 |       0.646 |      0.624 |
| 0.7-0.8 | 1022 |       0.742 |      0.751 |
| 0.8-0.9 |  383 |       0.837 |      0.836 |
| 0.9-1.0 |   37 |       0.922 |      0.946 |

## Run details

```json
{
  "sport": "tennis",
  "tour": "wta",
  "train_start": 2022,
  "test_years": [
    2024,
    2025,
    2026
  ],
  "eval_filter": "no walkovers, tour-level only, both players >= 5 prior completed matches",
  "features": [
    "elo_diff",
    "selo_diff",
    "logit_p_sr",
    "log_rank_ratio",
    "rest_diff",
    "matches14_diff",
    "minutes7_diff",
    "sets14_diff",
    "surface_switch_diff",
    "exp_surface_diff",
    "elo_x_bo5",
    "bp_save_diff",
    "bp_conv_diff",
    "lefty_matchup"
  ],
  "coefficients_per_sd_by_fold": {
    "2024": {
      "elo_diff": 0.6504,
      "selo_diff": 0.0734,
      "logit_p_sr": 0.0,
      "log_rank_ratio": 0.0,
      "rest_diff": 0.0234,
      "matches14_diff": 0.0324,
      "minutes7_diff": 0.0,
      "sets14_diff": 0.0355,
      "surface_switch_diff": -0.0155,
      "exp_surface_diff": 0.1719,
      "elo_x_bo5": 0.0,
      "bp_save_diff": 0.0,
      "bp_conv_diff": 0.0,
      "lefty_matchup": 0.0
    },
    "2025": {
      "elo_diff": 0.6486,
      "selo_diff": 0.0984,
      "logit_p_sr": 0.0,
      "log_rank_ratio": 0.0,
      "rest_diff": -0.0164,
      "matches14_diff": 0.1217,
      "minutes7_diff": 0.0,
      "sets14_diff": -0.0534,
      "surface_switch_diff": -0.017,
      "exp_surface_diff": 0.1172,
      "elo_x_bo5": 0.0,
      "bp_save_diff": 0.0,
      "bp_conv_diff": 0.0,
      "lefty_matchup": 0.0
    },
    "2026": {
      "elo_diff": 0.662,
      "selo_diff": 0.0936,
      "logit_p_sr": 0.0,
      "log_rank_ratio": 0.0,
      "rest_diff": -0.0403,
      "matches14_diff": 0.0875,
      "minutes7_diff": 0.0,
      "sets14_diff": -0.0181,
      "surface_switch_diff": -0.0248,
      "exp_surface_diff": 0.0979,
      "elo_x_bo5": 0.0,
      "bp_save_diff": 0.0,
      "bp_conv_diff": 0.0,
      "lefty_matchup": 0.0
    }
  },
  "retirements_in_test": 349,
  "surface_switch_rows_in_test": 2186,
  "market_benchmark": "absent (no odds file)"
}
```
