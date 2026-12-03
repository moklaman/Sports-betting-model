# TENNIS_ATP out-of-sample backtest (20261203T203454Z)

## Scores (lower Brier / log loss is better)

| segment           | model   |     n |   brier |   log_loss |   accuracy |    ece |
|:------------------|:--------|------:|--------:|-----------:|-----------:|-------:|
| ALL               | p_model | 12541 |  0.2154 |     0.6182 |     0.6501 | 0.0129 |
| ALL               | p_elo   | 12541 |  0.2227 |     0.6376 |     0.6368 | 0.0549 |
| ALL               | p_sr    | 12541 |  0.2228 |     0.6348 |     0.6284 | 0.0108 |
| ALL               | p_rank  | 12541 |  0.2281 |     0.6473 |     0.6119 | 0.0194 |
| ALL               | p_coin  | 12541 |  0.2500 |     0.6931 |     0.5044 | 0.0044 |
| 2022              | p_model |  2518 |  0.2107 |     0.6075 |     0.6608 | 0.0231 |
| 2022              | p_elo   |  2518 |  0.2156 |     0.6201 |     0.6505 | 0.0442 |
| 2022              | p_sr    |  2518 |  0.2184 |     0.6252 |     0.6461 | 0.0278 |
| 2022              | p_rank  |  2518 |  0.2229 |     0.6370 |     0.6346 | 0.0242 |
| 2022              | p_coin  |  2518 |  0.2500 |     0.6931 |     0.5191 | 0.0191 |
| 2023              | p_model |  2548 |  0.2166 |     0.6209 |     0.6460 | 0.0283 |
| 2023              | p_elo   |  2548 |  0.2255 |     0.6446 |     0.6330 | 0.0607 |
| 2023              | p_sr    |  2548 |  0.2225 |     0.6331 |     0.6264 | 0.0206 |
| 2023              | p_rank  |  2548 |  0.2244 |     0.6400 |     0.6287 | 0.0324 |
| 2023              | p_coin  |  2548 |  0.2500 |     0.6931 |     0.5035 | 0.0035 |
| 2024              | p_model |  2723 |  0.2122 |     0.6103 |     0.6522 | 0.0229 |
| 2024              | p_elo   |  2723 |  0.2210 |     0.6325 |     0.6375 | 0.0557 |
| 2024              | p_sr    |  2723 |  0.2209 |     0.6306 |     0.6317 | 0.0131 |
| 2024              | p_rank  |  2723 |  0.2229 |     0.6352 |     0.6372 | 0.0342 |
| 2024              | p_coin  |  2723 |  0.2500 |     0.6931 |     0.4976 | 0.0024 |
| 2025              | p_model |  2468 |  0.2183 |     0.6251 |     0.6442 | 0.0287 |
| 2025              | p_elo   |  2468 |  0.2258 |     0.6448 |     0.6305 | 0.0625 |
| 2025              | p_sr    |  2468 |  0.2260 |     0.6415 |     0.6159 | 0.0270 |
| 2025              | p_rank  |  2468 |  0.2222 |     0.6348 |     0.6455 | 0.0225 |
| 2025              | p_coin  |  2468 |  0.2500 |     0.6931 |     0.5012 | 0.0012 |
| 2026              | p_model |  2284 |  0.2197 |     0.6292 |     0.6467 | 0.0224 |
| 2026              | p_elo   |  2284 |  0.2260 |     0.6474 |     0.6318 | 0.0554 |
| 2026              | p_sr    |  2284 |  0.2270 |     0.6451 |     0.6208 | 0.0236 |
| 2026              | p_rank  |  2284 |  0.2505 |     0.6946 |     0.5018 | 0.0120 |
| 2026              | p_coin  |  2284 |  0.2500 |     0.6931 |     0.5009 | 0.0009 |
| surface=ALL       | p_model | 12541 |  0.2154 |     0.6182 |     0.6501 | 0.0129 |
| surface=Clay      | p_model |  3805 |  0.2178 |     0.6235 |     0.6418 | 0.0257 |
| surface=Grass     | p_model |  1444 |  0.2095 |     0.6028 |     0.6551 | 0.0190 |
| surface=Hard      | p_model |  7292 |  0.2153 |     0.6185 |     0.6535 | 0.0183 |
| outcome=ALL       | p_model | 12541 |  0.2154 |     0.6182 |     0.6501 | 0.0129 |
| outcome=completed | p_model | 12162 |  0.2138 |     0.6145 |     0.6539 | 0.0109 |
| outcome=default   | p_model |     3 |  0.3688 |     0.9623 |     0.3333 | 0.2970 |
| outcome=retired   | p_model |   376 |  0.2654 |     0.7364 |     0.5293 | 0.1217 |

## Reliability (primary model)

| bin     |    n |   mean_pred |   observed |
|:--------|-----:|------------:|-----------:|
| 0.0-0.1 |  258 |       0.064 |      0.097 |
| 0.1-0.2 |  687 |       0.156 |      0.179 |
| 0.2-0.3 | 1279 |       0.253 |      0.260 |
| 0.3-0.4 | 1893 |       0.351 |      0.387 |
| 0.4-0.5 | 2369 |       0.450 |      0.448 |
| 0.5-0.6 | 2244 |       0.548 |      0.539 |
| 0.6-0.7 | 1775 |       0.647 |      0.645 |
| 0.7-0.8 | 1204 |       0.745 |      0.721 |
| 0.8-0.9 |  607 |       0.843 |      0.837 |
| 0.9-1.0 |  225 |       0.939 |      0.933 |

## Run details

```json
{
  "sport": "tennis",
  "tour": "atp",
  "train_start": 2010,
  "test_years": [
    2022,
    2023,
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
    "2022": {
      "elo_diff": 0.3424,
      "selo_diff": 0.2237,
      "logit_p_sr": 0.3242,
      "log_rank_ratio": 0.2771,
      "rest_diff": -0.0788,
      "matches14_diff": 0.2303,
      "minutes7_diff": -0.059,
      "sets14_diff": -0.1326,
      "surface_switch_diff": -0.0187,
      "exp_surface_diff": -0.0257,
      "elo_x_bo5": 0.1349,
      "bp_save_diff": -0.0224,
      "bp_conv_diff": -0.0536,
      "lefty_matchup": -0.0044
    },
    "2023": {
      "elo_diff": 0.3391,
      "selo_diff": 0.2191,
      "logit_p_sr": 0.3272,
      "log_rank_ratio": 0.2732,
      "rest_diff": -0.0719,
      "matches14_diff": 0.2209,
      "minutes7_diff": -0.0508,
      "sets14_diff": -0.131,
      "surface_switch_diff": -0.0189,
      "exp_surface_diff": -0.0286,
      "elo_x_bo5": 0.1411,
      "bp_save_diff": -0.0228,
      "bp_conv_diff": -0.0488,
      "lefty_matchup": -0.0038
    },
    "2024": {
      "elo_diff": 0.3291,
      "selo_diff": 0.1955,
      "logit_p_sr": 0.3406,
      "log_rank_ratio": 0.2759,
      "rest_diff": -0.0707,
      "matches14_diff": 0.2119,
      "minutes7_diff": -0.0551,
      "sets14_diff": -0.1252,
      "surface_switch_diff": -0.0229,
      "exp_surface_diff": -0.0266,
      "elo_x_bo5": 0.142,
      "bp_save_diff": -0.0202,
      "bp_conv_diff": -0.0491,
      "lefty_matchup": -0.0074
    },
    "2025": {
      "elo_diff": 0.3347,
      "selo_diff": 0.1807,
      "logit_p_sr": 0.3473,
      "log_rank_ratio": 0.2775,
      "rest_diff": -0.0719,
      "matches14_diff": 0.1988,
      "minutes7_diff": -0.0623,
      "sets14_diff": -0.1091,
      "surface_switch_diff": -0.0259,
      "exp_surface_diff": -0.0295,
      "elo_x_bo5": 0.1408,
      "bp_save_diff": -0.0224,
      "bp_conv_diff": -0.0557,
      "lefty_matchup": -0.003
    },
    "2026": {
      "elo_diff": 0.3338,
      "selo_diff": 0.1758,
      "logit_p_sr": 0.3421,
      "log_rank_ratio": 0.2804,
      "rest_diff": -0.0697,
      "matches14_diff": 0.1772,
      "minutes7_diff": -0.0534,
      "sets14_diff": -0.0937,
      "surface_switch_diff": -0.0295,
      "exp_surface_diff": -0.0332,
      "elo_x_bo5": 0.1377,
      "bp_save_diff": -0.0213,
      "bp_conv_diff": -0.0516,
      "lefty_matchup": -0.0004
    }
  },
  "retirements_in_test": 376,
  "surface_switch_rows_in_test": 2123,
  "market_benchmark": "absent (no odds file)"
}
```
