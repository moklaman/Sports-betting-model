"""Walk-forward out-of-sample backtest for tennis match-winner probabilities.

For each test year Y: fit the logistic stack on matches from TRAIN_START..Y-1, predict year Y.
Ratings (Elo, serve/return) are sequential and pre-match by construction, so they are valid
for every row; only the logistic weights are refit per fold.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from shared import backtest as bt
from shared import leakage, metrics, odds
from shared.paths import PROCESSED
from .features import FEATURES, POST_MATCH, build_features
from .ingest import build

EVAL_LEVELS = {"G", "M", "A", "250", "500", "F", "O", "E"}   # E = ESPN tour-level; excludes Davis Cup (D)


def run(tour: str = "atp", test_years=(2022, 2023, 2024, 2025, 2026), train_start: int = 2010,
        rebuild: bool = False) -> dict:
    path = PROCESSED / "tennis" / f"{tour}_matches.csv"
    raw = build(tour, range(2000, max(test_years) + 1)) if (rebuild or not path.exists()) \
        else pd.read_csv(path, parse_dates=["tourney_date", "est_date"])
    feats = build_features(raw)

    leakage.assert_sorted_by_time(feats, ["order_key"])
    leakage.assert_no_forbidden_features(FEATURES, POST_MATCH)

    data = feats[(feats.outcome_type != "walkover") & feats.tourney_level.astype(str).isin(EVAL_LEVELS)]
    data = data[(data.p1_n_matches >= 5) & (data.p2_n_matches >= 5)].copy()  # documented filter
    leakage.assert_label_balance(data.y, label=f"{tour} eval set")

    coefs = {}

    def fit_predict(train, test):
        train = train[train.outcome_type == "completed"]
        leakage.assert_walk_forward(train.order_key, test.order_key, label=f"year {test.year.iloc[0]}")
        m = bt.fit_logistic(train[FEATURES], train.y, C=0.5)
        rank = bt.fit_logistic(train[["log_rank_ratio"]], train.y)
        coefs[int(test.year.iloc[0])] = bt.coefficients(m, FEATURES)
        return {"p_model": m.predict_proba(test[FEATURES].values)[:, 1],
                "p_rank": rank.predict_proba(test[["log_rank_ratio"]].values)[:, 1]}

    pred = bt.walk_forward(data, "year", list(test_years), train_start, fit_predict)
    pred["p_coin"] = 0.5
    prob_cols = ["p_model", "p_elo", "p_sr", "p_rank", "p_coin"]

    o = odds.load("tennis")
    if o is not None:
        pred = pred.merge(o, left_on="match_key", right_on="event_key", how="left")
        leakage.assert_cutoff(pred.odds_timestamp_utc.dropna(), pred.loc[pred.odds_timestamp_utc.notna(), "est_date"], "odds")
        prob_cols.append("p_market")

    summary = pd.concat([
        bt.summarise(pred, "y", prob_cols, by="year"),
        bt.summarise(pred, "y", ["p_model"], by="surface").assign(segment=lambda d: "surface=" + d.segment.astype(str)),
        bt.summarise(pred, "y", ["p_model"], by="outcome_type").assign(segment=lambda d: "outcome=" + d.segment.astype(str)),
    ], ignore_index=True)
    summary = summary[~summary.duplicated(["segment", "model"])]
    rel = metrics.reliability_table(pred.y, pred.p_model)
    extra = {
        "sport": "tennis", "tour": tour, "train_start": train_start, "test_years": list(test_years),
        "eval_filter": "no walkovers, tour-level only, both players >= 5 prior completed matches",
        "features": FEATURES, "coefficients_per_sd_by_fold": coefs,
        "retirements_in_test": int((pred.outcome_type == "retired").sum()),
        "surface_switch_rows_in_test": int(((pred.p1_surface_switch + pred.p2_surface_switch) > 0).sum()),
        "market_benchmark": "loaded" if o is not None else "absent (no odds file)",
    }
    keep = ["match_key", "est_date", "year", "tourney_name", "surface", "round", "p1_name", "p2_name",
            "outcome_type", "y"] + prob_cols
    info = bt.write_report(f"tennis_{tour}", summary, rel, extra, pred[keep])
    print(summary[summary.segment == "ALL"].to_string(index=False))
    print(f"\nReport: {info['dir']}/latest.md")
    return {"summary": summary, "pred": pred, "info": info}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tour", default="atp")
    ap.add_argument("--test-years", default="2022,2023,2024,2025,2026")
    ap.add_argument("--train-start", type=int, default=2010)
    ap.add_argument("--rebuild", action="store_true", help="re-download/re-clean raw data")
    a = ap.parse_args()
    run(a.tour, [int(x) for x in a.test_years.split(",")], a.train_start, a.rebuild)
