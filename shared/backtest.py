"""Walk-forward helpers and report writing shared by both sports."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import metrics
from .paths import REPORTS, ensure


def fit_logistic(X: pd.DataFrame, y: pd.Series, C: float = 1.0, intercept: bool = True, sample_weight=None):
    model = make_pipeline(StandardScaler(), LogisticRegression(C=C, fit_intercept=intercept, max_iter=2000))
    if sample_weight is None:
        model.fit(X.values, y.values)
    else:
        sw = np.asarray(sample_weight, float)
        model.fit(X.values, y.values, logisticregression__sample_weight=sw * len(sw) / sw.sum())
    return model


def coefficients(model, features: list[str]) -> dict:
    """Coefficients per standard deviation of each feature (comparable importance)."""
    lr = model[-1]
    return {f: round(float(c), 4) for f, c in zip(features, lr.coef_[0])}


def walk_forward(df: pd.DataFrame, period_col: str, test_periods: list, min_train_period,
                 fit_predict) -> pd.DataFrame:
    """For each test period P: train on min_train_period <= period < P, predict period == P.

    fit_predict(train_df, test_df) -> np.ndarray of probabilities for test_df rows.
    """
    out = []
    for p in test_periods:
        train = df[(df[period_col] >= min_train_period) & (df[period_col] < p)]
        test = df[df[period_col] == p]
        if test.empty or train.empty:
            continue
        preds = fit_predict(train, test)
        out.append(test.assign(**{k: v for k, v in preds.items()}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def walk_forward_rolling(df: pd.DataFrame, time_col: str, test_start, test_end, fit_predict,
                         freq: str = "MS", window_days: int | None = 730) -> pd.DataFrame:
    """Calendar walk-forward: for each period [c, next) (monthly by default) between test_start and test_end,
    train on rows with  c - window_days <= t < c  and predict rows in [c, next).
    fit_predict(train_df, test_df, cutoff) -> dict of arrays/scalars for test_df rows."""
    from .recency import in_window
    t = pd.to_datetime(df[time_col], utc=True)
    s, e = pd.Timestamp(test_start, tz="UTC"), pd.Timestamp(test_end, tz="UTC")
    cuts = list(pd.date_range(s, e, freq=freq, tz="UTC"))
    if not cuts or cuts[0] > s:
        cuts = [s] + cuts
    cuts.append(e)
    out = []
    for c, nxt in zip(cuts[:-1], cuts[1:]):
        test = df[((t >= c) & (t < nxt)).to_numpy()]
        train = df[in_window(df[time_col], c, window_days)]
        if test.empty or train.empty:
            continue
        preds = fit_predict(train, test, c)
        out.append(test.assign(**{k: v for k, v in preds.items()}, fold=c.strftime("%Y-%m")))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def summarise(pred: pd.DataFrame, y_col: str, prob_cols: list[str], by: str | None = None) -> pd.DataFrame:
    rows = []
    groups = [("ALL", pred)] + (list(pred.groupby(by)) if by else [])
    for g, d in groups:
        for c in prob_cols:
            rows.append({"segment": g, "model": c, **metrics.score(d[y_col], d[c])})
    return pd.DataFrame(rows)


def write_report(sport: str, summary: pd.DataFrame, reliability: pd.DataFrame, extra: dict,
                 predictions: pd.DataFrame) -> dict:
    # BACKTEST_REPORT_DIR (scripts/run_backtest --out) redirects the report so a re-score by another agent never
    # overwrites the owner's reports/<sport>/latest.md (one writer per file, CLAUDE.md "Agent workflow")
    base = Path(os.environ["BACKTEST_REPORT_DIR"]) if os.environ.get("BACKTEST_REPORT_DIR") else REPORTS
    out = ensure(base / sport)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    summary.to_csv(out / f"summary_{stamp}.csv", index=False)
    predictions.to_csv(out / f"predictions_{stamp}.csv", index=False)
    md = [f"# {sport.upper()} out-of-sample backtest ({stamp})", "",
          "## Scores (lower Brier / log loss is better)", "",
          summary.to_markdown(index=False, floatfmt=".4f"), "",
          "## Reliability (primary model)", "",
          reliability.to_markdown(index=False, floatfmt=".3f"), "",
          "## Run details", "", "```json", json.dumps(extra, indent=2, default=str), "```", ""]
    (out / f"report_{stamp}.md").write_text("\n".join(md))
    (out / "latest.md").write_text("\n".join(md))
    return {"dir": str(out), "stamp": stamp}
