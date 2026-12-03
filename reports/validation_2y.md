# 2024-2026 out-of-sample validation

Monthly walk-forward refits. NBA test 2024-01 -> today, tennis 2024-07 -> today (stats models only; lower Brier / log loss = better).

## Recency / window ablation

| sport      | features                                | variant                      |    n |   brier |   log_loss |   accuracy |    ece |
|:-----------|:----------------------------------------|:-----------------------------|-----:|--------:|-----------:|-----------:|-------:|
| nba        | legacy features (per-game EWM, no form) | all-history, unweighted      | 3794 |  0.2112 |     0.6099 |     0.6663 | 0.0151 |
| nba        | legacy features (per-game EWM, no form) | 24mo window, unweighted      | 3794 |  0.2117 |     0.6108 |     0.6621 | 0.0137 |
| nba        | legacy features (per-game EWM, no form) | 24mo + decay (sport default) | 3794 |  0.2140 |     0.6170 |     0.6618 | 0.0196 |
| nba        | legacy features (per-game EWM, no form) | 24mo + decay 180d            | 3794 |  0.2127 |     0.6136 |     0.6600 | 0.0180 |
| nba        | recency features (28d EWM + form_diff)  | all-history, unweighted      | 3794 |  0.2114 |     0.6104 |     0.6632 | 0.0164 |
| nba        | recency features (28d EWM + form_diff)  | 24mo window, unweighted      | 3794 |  0.2119 |     0.6112 |     0.6613 | 0.0126 |
| nba        | recency features (28d EWM + form_diff)  | 24mo + decay (sport default) | 3794 |  0.2143 |     0.6175 |     0.6566 | 0.0219 |
| nba        | recency features (28d EWM + form_diff)  | 24mo + decay 180d            | 3794 |  0.2129 |     0.6140 |     0.6581 | 0.0174 |
| tennis_atp | legacy features                         | all-history, unweighted      | 5973 |  0.2180 |     0.6243 |     0.6457 | 0.0125 |
| tennis_atp | legacy features                         | 24mo window, unweighted      | 5973 |  0.2182 |     0.6248 |     0.6449 | 0.0114 |
| tennis_atp | legacy features                         | 24mo + decay (sport default) | 5973 |  0.2201 |     0.6291 |     0.6344 | 0.0194 |
| tennis_atp | legacy features                         | 24mo + decay 180d            | 5973 |  0.2189 |     0.6263 |     0.6437 | 0.0104 |
| tennis_atp | + form_diff (45d/15) + layoff_diff      | all-history, unweighted      | 5973 |  0.2181 |     0.6245 |     0.6439 | 0.0137 |
| tennis_atp | + form_diff (45d/15) + layoff_diff      | 24mo window, unweighted      | 5973 |  0.2183 |     0.6250 |     0.6503 | 0.0164 |
| tennis_atp | + form_diff (45d/15) + layoff_diff      | 24mo + decay (sport default) | 5973 |  0.2203 |     0.6298 |     0.6385 | 0.0173 |
| tennis_atp | + form_diff (45d/15) + layoff_diff      | 24mo + decay 180d            | 5973 |  0.2190 |     0.6266 |     0.6419 | 0.0103 |
| tennis_wta | legacy features                         | all-history, unweighted      | 9201 |  0.2209 |     0.6309 |     0.6374 | 0.0093 |
| tennis_wta | legacy features                         | 24mo window, unweighted      | 9201 |  0.2209 |     0.6309 |     0.6351 | 0.0130 |
| tennis_wta | legacy features                         | 24mo + decay (sport default) | 9201 |  0.2214 |     0.6320 |     0.6371 | 0.0135 |
| tennis_wta | legacy features                         | 24mo + decay 180d            | 9201 |  0.2209 |     0.6309 |     0.6354 | 0.0144 |
| tennis_wta | + form_diff (45d/15) + layoff_diff      | all-history, unweighted      | 9201 |  0.2210 |     0.6312 |     0.6374 | 0.0102 |
| tennis_wta | + form_diff (45d/15) + layoff_diff      | 24mo window, unweighted      | 9201 |  0.2210 |     0.6312 |     0.6385 | 0.0116 |
| tennis_wta | + form_diff (45d/15) + layoff_diff      | 24mo + decay (sport default) | 9201 |  0.2216 |     0.6327 |     0.6353 | 0.0163 |
| tennis_wta | + form_diff (45d/15) + layoff_diff      | 24mo + decay 180d            | 9201 |  0.2210 |     0.6312 |     0.6383 | 0.0137 |

## Tennis ATP market-residual (vs sharp close: Pinnacle, else Betfair)

| segment   | model    |    n |   brier |   log_loss |   accuracy |    ece |
|:----------|:---------|-----:|--------:|-----------:|-----------:|-------:|
| ALL       | p_market | 5427 |  0.2065 |     0.5984 |     0.6739 | 0.0076 |
| ALL       | p_stats  | 5427 |  0.2176 |     0.6239 |     0.6484 | 0.0136 |
| ALL       | p_blend  | 5427 |  0.2081 |     0.6018 |     0.6726 | 0.0148 |
| ALL       | p_resid  | 5427 |  0.2071 |     0.6003 |     0.6735 | 0.0165 |

| model   |   bets |   settled |   units_staked |   net_units |     roi | roi_ci90         |   mean_clv |   beat_close |   win_rate |   avg_odds |
|:--------|-------:|----------:|---------------:|------------:|--------:|:-----------------|-----------:|-------------:|-----------:|-----------:|
| p_resid |     98 |        98 |         121.75 |      -10.55 | -0.0867 | [-0.284, 0.126]  |     0.0632 |            1 |      0.418 |       3.01 |
| p_blend |    230 |       228 |         273.5  |      -42    | -0.1536 | [-0.308, 0.000]  |     0.0425 |            1 |      0.329 |       3.71 |
| p_stats |    236 |       234 |         392.5  |      -64.31 | -0.1638 | [-0.313, -0.022] |     0.0408 |            1 |      0.329 |       3.67 |

Audit table: reports/tennis_atp/market_latest.md

## Tennis WTA market-residual (vs sharp close: Pinnacle, else Betfair)

| segment   | model    |    n |   brier |   log_loss |   accuracy |    ece |
|:----------|:---------|-----:|--------:|-----------:|-----------:|-------:|
| ALL       | p_market | 5528 |  0.2021 |     0.5880 |     0.6796 | 0.0096 |
| ALL       | p_stats  | 5528 |  0.2174 |     0.6236 |     0.6496 | 0.0123 |
| ALL       | p_blend  | 5528 |  0.2049 |     0.5943 |     0.6728 | 0.0114 |
| ALL       | p_resid  | 5528 |  0.2025 |     0.5889 |     0.6747 | 0.0183 |

| model   |   bets |   settled |   units_staked |   net_units |     roi | roi_ci90        |   mean_clv |   beat_close |   win_rate |   avg_odds |
|:--------|-------:|----------:|---------------:|------------:|--------:|:----------------|-----------:|-------------:|-----------:|-----------:|
| p_resid |    137 |       137 |          169.5 |      -16.99 | -0.1003 | [-0.269, 0.083] |     0.0372 |            1 |      0.394 |       2.86 |
| p_blend |    279 |       279 |          359.5 |      -26.61 | -0.074  | [-0.240, 0.095] |     0.0301 |            1 |      0.355 |       3.29 |
| p_stats |    285 |       285 |          502.5 |      -24.85 | -0.0495 | [-0.215, 0.135] |     0.0293 |            1 |      0.351 |       3.32 |

Audit table: reports/tennis_wta/market_latest.md
