# ATP market-residual backtest (20261203T211110Z)

> **Evidence class: HIST-untimed.** Historical prices with no observation time (tennis-data.co.uk, ESPN open/close). CLV here is mechanical and is **not** independent CLV evidence; ROI is a hypothesis test, not a validated edge. No strategy is approved for deployment (CLAUDE.md).

Taken odds = Bet365 (proxy; tennis-data has no opening line). Close = Pinnacle (Shin devig), else Betfair Exchange net of 5% commission (Shin) - tennis-data has no Pinnacle after Jan 2026. CLV is near-mechanical here (both prices are near-close) - judge by net units.

## Probability scores (OOS, matches with a sharp close)

| segment         | model    |    n |   brier |   log_loss |   accuracy |    ece |
|:----------------|:---------|-----:|--------:|-----------:|-----------:|-------:|
| ALL             | p_market | 5427 |  0.2065 |     0.5984 |     0.6739 | 0.0076 |
| ALL             | p_stats  | 5427 |  0.2176 |     0.6239 |     0.6484 | 0.0136 |
| ALL             | p_blend  | 5427 |  0.2081 |     0.6018 |     0.6726 | 0.0148 |
| ALL             | p_resid  | 5427 |  0.2071 |     0.6003 |     0.6735 | 0.0165 |
| 2024            | p_market | 1082 |  0.2040 |     0.5925 |     0.6793 | 0.0132 |
| 2024            | p_stats  | 1082 |  0.2150 |     0.6159 |     0.6433 | 0.0445 |
| 2024            | p_blend  | 1082 |  0.2061 |     0.5969 |     0.6719 | 0.0207 |
| 2024            | p_resid  | 1082 |  0.2053 |     0.5971 |     0.6765 | 0.0251 |
| 2025            | p_market | 2267 |  0.2055 |     0.5958 |     0.6802 | 0.0178 |
| 2025            | p_stats  | 2267 |  0.2170 |     0.6226 |     0.6551 | 0.0249 |
| 2025            | p_blend  | 2267 |  0.2075 |     0.6003 |     0.6798 | 0.0285 |
| 2025            | p_resid  | 2267 |  0.2060 |     0.5973 |     0.6784 | 0.0255 |
| 2026            | p_market | 2078 |  0.2089 |     0.6043 |     0.6641 | 0.0191 |
| 2026            | p_stats  | 2078 |  0.2197 |     0.6294 |     0.6439 | 0.0291 |
| 2026            | p_blend  | 2078 |  0.2098 |     0.6061 |     0.6651 | 0.0221 |
| 2026            | p_resid  | 2078 |  0.2091 |     0.6053 |     0.6665 | 0.0222 |
| anchor=ALL      | p_market | 5427 |  0.2065 |     0.5984 |     0.6739 | 0.0076 |
| anchor=ALL      | p_stats  | 5427 |  0.2176 |     0.6239 |     0.6484 | 0.0136 |
| anchor=ALL      | p_blend  | 5427 |  0.2081 |     0.6018 |     0.6726 | 0.0148 |
| anchor=ALL      | p_resid  | 5427 |  0.2071 |     0.6003 |     0.6735 | 0.0165 |
| anchor=betfair  | p_market | 2084 |  0.2081 |     0.6025 |     0.6651 | 0.0216 |
| anchor=betfair  | p_stats  | 2084 |  0.2185 |     0.6267 |     0.6488 | 0.0300 |
| anchor=betfair  | p_blend  | 2084 |  0.2088 |     0.6040 |     0.6675 | 0.0192 |
| anchor=betfair  | p_resid  | 2084 |  0.2084 |     0.6038 |     0.6660 | 0.0242 |
| anchor=pinnacle | p_market | 3343 |  0.2055 |     0.5958 |     0.6793 | 0.0161 |
| anchor=pinnacle | p_stats  | 3343 |  0.2171 |     0.6221 |     0.6482 | 0.0237 |
| anchor=pinnacle | p_blend  | 3343 |  0.2077 |     0.6005 |     0.6757 | 0.0227 |
| anchor=pinnacle | p_resid  | 3343 |  0.2062 |     0.5982 |     0.6781 | 0.0187 |
| completed only  | p_market | 5258 |  0.2047 |     0.5942 |     0.6795 | 0.0085 |
| completed only  | p_stats  | 5258 |  0.2161 |     0.6202 |     0.6529 | 0.0123 |
| completed only  | p_blend  | 5258 |  0.2064 |     0.5978 |     0.6773 | 0.0130 |
| completed only  | p_resid  | 5258 |  0.2054 |     0.5964 |     0.6784 | 0.0140 |

## Paper betting (1/4-Kelly -> units, 1u = 1% bankroll, cap 2u)

| model   |   bets |   settled |   units_staked |   net_units |     roi | roi_ci90         |   mean_clv |   beat_close |   win_rate |   avg_odds |
|:--------|-------:|----------:|---------------:|------------:|--------:|:-----------------|-----------:|-------------:|-----------:|-----------:|
| p_resid |     98 |        98 |         121.75 |      -10.55 | -0.0867 | [-0.284, 0.126]  |     0.0632 |            1 |      0.418 |       3.01 |
| p_blend |    230 |       228 |         273.5  |      -42    | -0.1536 | [-0.308, 0.000]  |     0.0425 |            1 |      0.329 |       3.71 |
| p_stats |    236 |       234 |         392.5  |      -64.31 | -0.1638 | [-0.313, -0.022] |     0.0408 |            1 |      0.329 |       3.67 |

## Audit table: Taken odds -> Model prob -> Close odds -> Result -> CLV & net units (last 25 bets, p_resid)

| date       | match                                           | pick                    |   taken_odds_b365 |   model_prob |   close_odds | close_src   |   fair_close_prob | result   |   clv_pct |   units |   net_units |
|:-----------|:------------------------------------------------|:------------------------|------------------:|-------------:|-------------:|:------------|------------------:|:---------|----------:|--------:|------------:|
| 2026-03-31 | Dusan Lajovic v Rafael Jodar                    | Dusan Lajovic           |             2.380 |        0.453 |        2.340 | betfair     |             0.426 | L        |     0.015 |   1.250 |      -1.250 |
| 2026-03-31 | Henrique Rocha v Marco Trungelliti              | Henrique Rocha          |             1.730 |        0.660 |        1.620 | betfair     |             0.615 | L        |     0.064 |   2.000 |      -2.000 |
| 2026-04-02 | Roman Andres Burruchaga v Brandon Nakashima     | Roman Andres Burruchaga |             2.630 |        0.392 |        2.380 | betfair     |             0.418 | W        |     0.099 |   0.250 |       0.407 |
| 2026-04-05 | Tallon Griekspoor v Gael Monfils                | Tallon Griekspoor       |             1.570 |        0.693 |        1.510 | betfair     |             0.660 | L        |     0.036 |   2.000 |      -2.000 |
| 2026-04-14 | Tallon Griekspoor v Denis Shapovalov            | Tallon Griekspoor       |             2.000 |        0.515 |        1.900 | betfair     |             0.523 | L        |     0.045 |   0.750 |      -0.750 |
| 2026-04-15 | Flavio Cobolli v Zizou Bergs                    | Zizou Bergs             |             2.380 |        0.457 |        2.240 | betfair     |             0.446 | L        |     0.060 |   1.500 |      -1.500 |
| 2026-04-15 | Alex de Minaur v Hamad Medjedovic               | Hamad Medjedovic        |             3.500 |        0.302 |        3.400 | betfair     |             0.290 | W        |     0.015 |   0.500 |       1.250 |
| 2026-05-06 | Nuno Borges v Jesper de Jong                    | Jesper de Jong          |             2.300 |        0.466 |        2.080 | betfair     |             0.477 | L        |     0.098 |   1.250 |      -1.250 |
| 2026-05-07 | Roman Andres Burruchaga v Mattia Bellucci       | Mattia Bellucci         |             3.500 |        0.351 |        3.200 | betfair     |             0.307 | W        |     0.074 |   2.000 |       5.000 |
| 2026-05-12 | Karen Khachanov v Dino Prizmic                  | Karen Khachanov         |             2.630 |        0.405 |        2.520 | betfair     |             0.396 | W        |     0.040 |   0.750 |       1.222 |
| 2026-05-20 | Taylor Fritz v Alexei Popyrin                   | Alexei Popyrin          |             2.100 |        0.531 |        2.020 | betfair     |             0.494 | W        |     0.037 |   2.000 |       2.200 |
| 2026-05-22 | Alexander Bublik v Learner Tien                 | Learner Tien            |             2.300 |        0.450 |        2.260 | betfair     |             0.437 | W        |     0.006 |   0.500 |       0.650 |
| 2026-05-28 | Vit Kopriva v Martin Landaluce                  | Vit Kopriva             |             1.730 |        0.601 |        1.700 | betfair     |             0.584 | L        |     0.010 |   1.250 |      -1.250 |
| 2026-06-08 | Terence Atmane v Nuno Borges                    | Terence Atmane          |             2.200 |        0.508 |        2.140 | betfair     |             0.466 | L        |     0.026 |   2.000 |      -2.000 |
| 2026-06-09 | Jenson Brooksby v Zhang Zhizhen                 | Jenson Brooksby         |             1.730 |        0.620 |        1.640 | betfair     |             0.606 | L        |     0.049 |   2.000 |      -2.000 |
| 2026-06-10 | Hubert Hurkacz v Marton Fucsovics               | Marton Fucsovics        |             3.200 |        0.323 |        3.000 | betfair     |             0.329 | W        |     0.053 |   0.250 |       0.550 |
| 2026-06-21 | Taylor Fritz v Frances Tiafoe                   | Frances Tiafoe          |             3.000 |        0.342 |        2.920 | betfair     |             0.340 | W        |     0.021 |   0.250 |       0.500 |
| 2026-06-24 | Felix Gill v Jan Choinski                       | Felix Gill              |             2.630 |        0.463 |        2.320 | betfair     |             0.428 | L        |     0.126 |   2.000 |      -2.000 |
| 2026-07-15 | Alejandro Davidovich Fokina v Marco Trungelliti | Marco Trungelliti       |             3.500 |        0.355 |        3.300 | betfair     |             0.302 | L        |     0.057 |   2.000 |      -2.000 |
| 2026-07-17 | Alexander Bublik v Quentin Halys                | Quentin Halys           |             3.200 |        0.336 |        3.100 | betfair     |             0.317 | W        |     0.013 |   0.750 |       1.650 |
| 2026-07-28 | Gabriel Diallo v Tristan Boyer                  | Tristan Boyer           |             2.750 |        0.397 |        2.620 | betfair     |             0.379 | W        |     0.041 |   1.250 |       2.188 |
| 2026-08-24 | Pierre-Hugues Herbert v Lorenzo Sonego          | Pierre-Hugues Herbert   |             3.750 |        0.456 |        2.000 | betfair     |             0.497 | L        |     0.866 |   2.000 |      -2.000 |
| 2026-09-02 | Jesper de Jong v Francesco Passaro              | Jesper de Jong          |             1.730 |        0.615 |        1.710 | betfair     |             0.580 | W        |     0.004 |   2.000 |       1.460 |
| 2026-10-10 | Camilo Ugo Carabelli v Felix Auger-Aliassime    | Camilo Ugo Carabelli    |            10.000 |        0.125 |        7.600 | betfair     |             0.128 | L        |     0.275 |   0.500 |      -0.500 |
| 2026-10-19 | Marin Cilic v Nikoloz Basilashvili              | Marin Cilic             |             2.300 |        0.468 |        2.220 | betfair     |             0.448 | L        |     0.029 |   1.250 |      -1.250 |

Full table: `market_audit_20261203T211110Z.csv`

## Reliability (p_resid)

| bin     |   n |   mean_pred |   observed |
|:--------|----:|------------:|-----------:|
| 0.0-0.1 | 171 |       0.058 |      0.111 |
| 0.1-0.2 | 383 |       0.155 |      0.191 |
| 0.2-0.3 | 597 |       0.255 |      0.270 |
| 0.3-0.4 | 788 |       0.353 |      0.355 |
| 0.4-0.5 | 755 |       0.447 |      0.456 |
| 0.5-0.6 | 742 |       0.552 |      0.550 |
| 0.6-0.7 | 853 |       0.646 |      0.628 |
| 0.7-0.8 | 593 |       0.748 |      0.700 |
| 0.8-0.9 | 353 |       0.845 |      0.853 |
| 0.9-1.0 | 192 |       0.940 |      0.927 |

## Run details

```json
{
 "tour": "atp",
 "n_test_with_odds": 5427,
 "test_window": "2024-07-01 -> 2026-11-23",
 "train_window_days": 730,
 "half_life_days": null,
 "residual_l2": 30.0,
 "residual_coefs_last_fold": {
  "b_mkt": 1.0513,
  "b0": -0.0297,
  "elo_diff": -0.0132,
  "selo_diff": -0.0565,
  "logit_p_sr": 0.0201,
  "log_rank_ratio": -0.0327,
  "rest_diff": -0.0411,
  "matches14_diff": -0.055,
  "minutes7_diff": 0.0434,
  "sets14_diff": 0.0516,
  "surface_switch_diff": -0.042,
  "exp_surface_diff": -0.0183,
  "elo_x_bo5": -0.0368,
  "bp_save_diff": 0.0043,
  "bp_conv_diff": 0.0102,
  "lefty_matchup": 0.0087,
  "form_diff": -0.0804,
  "layoff_diff": 0.0088
 },
 "b_mkt_by_fold": {
  "2024-07": 1.3486,
  "2024-08": 1.3386,
  "2024-09": 1.2394,
  "2024-10": 1.2471,
  "2024-11": 1.2768,
  "2024-12": 1.2928,
  "2025-01": 1.2789,
  "2025-02": 1.2892,
  "2025-03": 1.3159,
  "2025-04": 1.2572,
  "2025-05": 1.2471,
  "2025-06": 1.2281,
  "2025-07": 1.2224,
  "2025-08": 1.2088,
  "2025-09": 1.213,
  "2025-10": 1.2348,
  "2025-11": 1.2134,
  "2025-12": 1.2119,
  "2026-01": 1.2071,
  "2026-02": 1.2199,
  "2026-03": 1.2374,
  "2026-04": 1.2031,
  "2026-05": 1.2132,
  "2026-06": 1.1606,
  "2026-07": 1.1548,
  "2026-08": 1.0715,
  "2026-09": 1.0868,
  "2026-10": 1.0976,
  "2026-11": 1.0513
 }
}
```