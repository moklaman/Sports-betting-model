"""Walk-forward out-of-sample backtest for NBA moneyline + margin (spread) + total models.

For each test season S: fit on seasons TRAIN_START..S-1, predict season S. Season 2020 (2020-21) is
Elo burn-in only. Season 2026 (2026-27) is the live season, scored on completed games to date.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from shared import backtest as bt
from shared import leakage, metrics, odds
from shared.paths import PROCESSED
from .data import load_games
from .features import FEATURES, MARGIN_FEATURES, POST_GAME, TOTAL_FEATURES, build_features
from .ingest import build


def fit_ridge(X, y, alpha=10.0):
    m = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    m.fit(X.values, y.values)
    resid_sd = float(np.std(y.values - m.predict(X.values), ddof=len(X.columns) + 1))
    return m, resid_sd


def fit_all(train: pd.DataFrame, features: list[str], sample_weight=None):
    clf = bt.fit_logistic(train[features], train.y.astype(int), C=1.0, sample_weight=sample_weight)
    mar, mar_sd = fit_ridge(train[MARGIN_FEATURES], train.margin)
    tot, tot_sd = fit_ridge(train[TOTAL_FEATURES], train.total)
    return {"clf": clf, "margin": mar, "margin_sd": mar_sd, "total": tot, "total_sd": tot_sd}


def predict_all(models: dict, df: pd.DataFrame, features: list[str]) -> dict:
    return {"p_model": models["clf"].predict_proba(df[features].values)[:, 1],
            "pred_margin": models["margin"].predict(df[MARGIN_FEATURES].values),
            "pred_total": models["total"].predict(df[TOTAL_FEATURES].values),
            "margin_sd": models["margin_sd"], "total_sd": models["total_sd"]}


def run(test_seasons=(2023, 2024, 2025, 2026), train_start: int = 2021, rebuild: bool = False) -> dict:
    if rebuild or not (PROCESSED / "nba" / "games.csv").exists():
        build(range(2020, 2026))
    feats = build_features(load_games(include_scheduled=False))
    features = FEATURES + (["avail_diff"] if "avail_diff" in feats else [])
    leakage.assert_sorted_by_time(feats, ["tip_utc"])
    leakage.assert_no_forbidden_features(features + TOTAL_FEATURES, POST_GAME)
    feats["order"] = range(len(feats))
    feats = feats[feats.y.notna()]
    coefs, sds = {}, {}

    def fit_predict(train, test):
        leakage.assert_walk_forward(train.order, test.order, label=f"season {test.season.iloc[0]}")
        m = fit_all(train, features)
        s = int(test.season.iloc[0])
        coefs[s] = {**bt.coefficients(m["clf"], features), "intercept(home edge)": round(float(m["clf"][-1].intercept_[0]), 4)}
        sds[s] = {"margin_sd": round(m["margin_sd"], 2), "total_sd": round(m["total_sd"], 2)}
        return {**predict_all(m, test, features), "p_home_rate": train.y.mean()}

    pred = bt.walk_forward(feats, "season", list(test_seasons), train_start, fit_predict)
    pred["y"] = pred.y.astype(int)
    prob_cols = ["p_model", "p_elo", "p_home_rate"]

    o = odds.load("nba")
    if o is not None:
        pred = pred.merge(o, left_on="game_id", right_on="event_key", how="left")
        k = pred.odds_timestamp_utc.notna()
        leakage.assert_cutoff(pred.loc[k, "odds_timestamp_utc"], pred.loc[k, "tip_utc"], "odds")
        prob_cols.append("p_market")

    pred["phase"] = pred.early_season.map({1: "early(<10gp)", 0: "settled"})
    pred["sched"] = ((pred.home_b2b + pred.away_b2b) > 0).map({True: "b2b_involved", False: "no_b2b"})
    summary = pd.concat([
        bt.summarise(pred, "y", prob_cols, by="season"),
        bt.summarise(pred, "y", ["p_model"], by="game_type").assign(segment=lambda d: "type=" + d.segment.astype(str)),
        bt.summarise(pred, "y", ["p_model"], by="phase").assign(segment=lambda d: "phase=" + d.segment.astype(str)),
        bt.summarise(pred, "y", ["p_model"], by="sched").assign(segment=lambda d: "sched=" + d.segment.astype(str)),
    ], ignore_index=True)
    summary = summary[~summary.duplicated(["segment", "model"])]
    reg = (pred.assign(err_m=pred.pred_margin - pred.margin, err_t=pred.pred_total - pred.total)
           .groupby("season").agg(n=("err_m", "size"), margin_mae=("err_m", lambda e: e.abs().mean()),
                                   margin_rmse=("err_m", lambda e: np.sqrt((e ** 2).mean())),
                                   total_mae=("err_t", lambda e: e.abs().mean()),
                                   total_rmse=("err_t", lambda e: np.sqrt((e ** 2).mean()))).round(2))
    rel = metrics.reliability_table(pred.y, pred.p_model)
    extra = {
        "sport": "nba", "markets": "moneyline (scored), spread/total (MAE/RMSE; no historical lines to score cover%)",
        "train_start": train_start, "test_seasons": list(test_seasons), "features": features,
        "coefficients_per_sd_by_fold": coefs, "residual_sd_by_fold": sds,
        "margin_total_errors_by_season": reg.reset_index().to_dict(orient="records"),
        "unmodeled_in_backtest": ["player availability (live-only heuristic, see nba/availability.py)",
                                  "referees", "on/off lineup ratings", "shot-profile mismatch"]
                                 + ([] if o is not None else ["closing odds (no historical odds file)"]),
        "b2b_games_in_test": int(((pred.home_b2b + pred.away_b2b) > 0).sum()),
    }
    keep = ["game_id", "tip_utc", "season", "game_type", "home", "away", "home_pts", "away_pts", "y",
            "rest_home", "rest_away", "home_b2b", "away_b2b", "pred_margin", "pred_total"] + prob_cols
    info = bt.write_report("nba", summary, rel, extra, pred[keep])
    print(summary[summary.segment == "ALL"].to_string(index=False))
    print("\nMargin / total errors by season:\n" + reg.to_string())
    print(f"\nReport: {info['dir']}/latest.md")
    return {"summary": summary, "pred": pred, "info": info}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-seasons", default="2023,2024,2025,2026")
    ap.add_argument("--train-start", type=int, default=2021)
    ap.add_argument("--rebuild", action="store_true")
    a = ap.parse_args()
    run([int(x) for x in a.test_seasons.split(",")], a.train_start, a.rebuild)
