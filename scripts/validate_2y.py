"""2024-2026 out-of-sample validation: rolling 24-month window + exponential recency weights (ablation),
plus the tennis market-residual backtests. Monthly walk-forward refits for every variant.

  python -m scripts.validate_2y            -> reports/validation_2y.md (+ compact JSON on stdout)
"""
from __future__ import annotations

import argparse
import json

import pandas as pd

from shared import backtest as bt
from shared import leakage
from shared.paths import REPORTS, ensure
from shared.recency import HALF_LIFE, WINDOW_DAYS, decay_weights

VARIANTS = [  # name, window_days, half_life_days
    ("all-history, unweighted", None, None),
    ("24mo window, unweighted", WINDOW_DAYS, None),
    ("24mo + decay (sport default)", WINDOW_DAYS, "default"),
    ("24mo + decay 180d", WINDOW_DAYS, 180.0),
]


def _eval(df, features, time_col, order_col, test_start, test_end, window, hl, C, train_filter):
    def fp(train, test, cutoff):
        tr = train[train_filter(train)]
        leakage.assert_walk_forward(tr[order_col], test[order_col], f"{cutoff:%Y-%m}")
        w = decay_weights(tr[time_col], cutoff, hl)
        m = bt.fit_logistic(tr[features].fillna(0), tr.y.astype(int), C=C, sample_weight=w)
        return {"p": m.predict_proba(test[features].fillna(0).values)[:, 1]}
    return bt.walk_forward_rolling(df, time_col, test_start, test_end, fp, "MS", window)


def nba(test_start="2024-01-01"):
    import nba.features as nf
    from nba.data import load_games
    rows = []
    for feat_label, rating_hl, feats_list in (("legacy features (per-game EWM, no form)", None,
                                               [f for f in nf.FEATURES if f != "form_diff"]),
                                              ("recency features (28d EWM + form_diff)", nf.HALF_LIFE["nba"], nf.FEATURES)):
        nf.RATING_HALF_LIFE_DAYS = rating_hl
        f = nf.build_features(load_games(include_scheduled=False))
        f = f[f.y.notna()].copy()
        f["order"] = range(len(f))
        start = f.tip_utc.min()
        f = f[f.tip_utc >= start + pd.Timedelta(days=365)]          # Elo burn-in season excluded from fitting
        end = (f.tip_utc.max() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        for name, win, hl in VARIANTS:
            hl = HALF_LIFE["nba"] if hl == "default" else hl
            p = _eval(f, feats_list, "tip_utc", "order", test_start, end, win, hl, 1.0, lambda d: d.y.notna())
            rows.append({"sport": "nba", "features": feat_label, "variant": name, **bt.metrics.score(p.y, p.p)})
    nf.RATING_HALF_LIFE_DAYS = nf.HALF_LIFE["nba"]
    return rows


def tennis(tour, test_start="2024-07-01"):
    from tennis.backtest import EVAL_LEVELS
    from tennis.features import FEATURES, build_features
    from shared.paths import PROCESSED
    raw = pd.read_csv(PROCESSED / "tennis" / f"{tour}_matches.csv", parse_dates=["tourney_date", "est_date"], low_memory=False)
    f = build_features(raw)
    f = f[(f.outcome_type != "walkover") & f.tourney_level.astype(str).isin(EVAL_LEVELS)
          & (f.p1_n_matches >= 5) & (f.p2_n_matches >= 5)].copy()
    f["t"] = pd.to_datetime(f.est_date).dt.tz_localize("UTC")
    f = f[f.t >= pd.Timestamp("2010-01-01", tz="UTC")]
    end = (f.t.max() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    rows = []
    legacy = [x for x in FEATURES if x not in ("form_diff", "layoff_diff")]
    for feat_label, fl in (("legacy features", legacy), ("+ form_diff (45d/15) + layoff_diff", FEATURES)):
        for name, win, hl in VARIANTS:
            hl = HALF_LIFE["tennis"] if hl == "default" else hl
            p = _eval(f, fl, "t", "order_key", test_start, end, win, hl, 0.5, lambda d: d.outcome_type == "completed")
            rows.append({"sport": f"tennis_{tour}", "features": feat_label, "variant": name, **bt.metrics.score(p.y, p.p)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-market", action="store_true")
    a = ap.parse_args()
    rows = nba() + tennis("atp") + tennis("wta")
    abl = pd.DataFrame(rows)
    md = ["# 2024-2026 out-of-sample validation", "",
          "Monthly walk-forward refits. NBA test 2024-01 -> today, tennis 2024-07 -> today (stats models only; "
          "lower Brier / log loss = better).", "", "## Recency / window ablation", "",
          abl.to_markdown(index=False, floatfmt=".4f"), ""]
    out = {"ablation": abl.round(4).to_dict(orient="records")}
    if not a.skip_market:
        from tennis.market_backtest import run as mrun
        for tour in ("atp", "wta"):
            r = mrun(tour)
            s = r["summary"]
            md += [f"## Tennis {tour.upper()} market-residual (vs sharp close: Pinnacle, else Betfair)", "",
                   s[s.segment == "ALL"].to_markdown(index=False, floatfmt=".4f"), "",
                   r["bet_summary"].to_markdown(index=False), "",
                   f"Audit table: reports/tennis_{tour}/market_latest.md", ""]
            out[f"market_{tour}"] = {"scores": s[s.segment == "ALL"].round(4).to_dict(orient="records"),
                                     "bets": r["bet_summary"].to_dict(orient="records")}
    ensure(REPORTS).joinpath("validation_2y.md").write_text("\n".join(md))
    print(json.dumps(out, default=str))


if __name__ == "__main__":
    main()
