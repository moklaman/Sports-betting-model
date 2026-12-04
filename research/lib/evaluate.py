"""Metrics, paired comparison with month-block bootstrap, the pre-registered promotion rule (PROTOCOL §4-5), and
the market-value stacking test."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

EPS = 1e-12
B = 2000


def _clip(p):
    return np.clip(np.asarray(p, float), EPS, 1 - EPS)


def logit(p):
    p = _clip(p)
    return np.log(p / (1 - p))


def ll_vec(y, p):
    p = _clip(p)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece(y, p, bins=10):
    y, p = np.asarray(y, float), np.asarray(p, float)
    idx = np.minimum((p * bins).astype(int), bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            tot += m.sum() * abs(y[m].mean() - p[m].mean())
    return tot / len(y)


def calib(y, p):
    """Calibration slope and intercept: logistic regression of y on logit(p) (slope 1, intercept 0 = calibrated)."""
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(logit(p).reshape(-1, 1), np.asarray(y, int))
    return float(lr.coef_[0, 0]), float(lr.intercept_[0])


def metrics(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    s, i = calib(y, p)
    return {"n": int(len(y)), "logloss": float(ll_vec(y, p).mean()), "brier": float(((p - y) ** 2).mean()),
            "ece": float(ece(y, p)), "acc": float(((p > .5) == (y == 1)).mean()), "cal_slope": s, "cal_int": i}


def _block_boot(diff: np.ndarray, groups: np.ndarray, b=B, seed=0) -> np.ndarray:
    """Bootstrap the pooled mean of diff by resampling whole groups (months)."""
    rng = np.random.default_rng(seed)
    ug, inv = np.unique(groups, return_inverse=True)
    s = np.bincount(inv, weights=diff)
    n = np.bincount(inv)
    draws = rng.integers(0, len(ug), size=(b, len(ug)))
    return s[draws].sum(1) / n[draws].sum(1)


def paired(df: pd.DataFrame, a: str, b: str, period: str = "year", k_configs: int = 1) -> dict:
    """Compare challenger column a with champion column b on identical rows. Δ = a − b (negative = a better)."""
    y = df.y.values
    la, lb = ll_vec(y, df[a]), ll_vec(y, df[b])
    d = la - lb
    bd = (df[a] - y) ** 2 - (df[b] - y) ** 2
    boot = _block_boot(d, df.month.values)
    alpha = 0.05 / max(k_configs, 1)
    lo, hi = np.quantile(boot, [alpha / 2, 1 - alpha / 2])
    bboot = _block_boot(bd.values, df.month.values, seed=1)
    per = (df.assign(_d=d, _bd=bd).groupby(period).agg(n=("_d", "size"), d_logloss=("_d", "mean"),
                                                         d_brier=("_bd", "mean")))
    ma, mb = metrics(y, df[a]), metrics(y, df[b])
    return {"n": int(len(df)), "months": int(df.month.nunique()), "k_configs": k_configs,
            "a": ma, "b": mb, "d_logloss": float(d.mean()), "ci_level": 1 - alpha,
            "d_logloss_ci": [float(lo), float(hi)], "d_brier": float(bd.mean()),
            "d_brier_ci95": [float(x) for x in np.quantile(bboot, [.025, .975])],
            "periods": per.reset_index().to_dict(orient="records"),
            "share_periods_better": float((per.d_logloss < 0).mean()),
            "last_period": str(per.index[-1]), "last_period_d": float(per.d_logloss.iloc[-1])}


def promotion(cmp: dict, adds_complexity: bool, audit_verdict: str) -> dict:
    """PROTOCOL §5. Returns each criterion and the overall decision."""
    c = {
        "1_pooled_ci_below_0": cmp["d_logloss"] < 0 and cmp["d_logloss_ci"][1] < 0,
        "2a_60pct_periods_better": cmp["share_periods_better"] >= 0.6,
        "2b_last_period_not_worse": cmp["last_period_d"] <= 0.0005,
        "3a_brier_not_worse": cmp["d_brier"] <= 0,
        "3b_ece_ok": cmp["a"]["ece"] <= cmp["b"]["ece"] + 0.005,
        "4_audit_pass": audit_verdict == "PASS",
        "5_parsimony": not (adds_complexity and cmp["d_logloss"] > -0.0005),
    }
    return {"criteria": c, "promote": all(c.values())}


def market_value(df: pd.DataFrame, model_col: str, mkt_col: str = "p_mkt", min_train: int = 300) -> dict:
    """Walk-forward stacking on market rows: month m is scored by a fit on all earlier market rows.
    Base: logit(y) ~ logit(p_mkt). Stack: ~ logit(p_mkt) + logit(p_model). Δ = stack − base (negative = the model
    adds information to the (HIST-untimed) market)."""
    d = df[df[mkt_col].notna()].sort_values("t")
    months = sorted(d.month.unique())
    rows = []
    for m in months:
        tr, te = d[d.month < m], d[d.month == m]
        if len(tr) < min_train:
            continue
        Xb, Xs = logit(tr[mkt_col]).reshape(-1, 1), np.c_[logit(tr[mkt_col]), logit(tr[model_col])]
        base = LogisticRegression(C=1e6, max_iter=1000).fit(Xb, tr.y)
        stack = LogisticRegression(C=1e6, max_iter=1000).fit(Xs, tr.y)
        pb = base.predict_proba(logit(te[mkt_col]).reshape(-1, 1))[:, 1]
        ps = stack.predict_proba(np.c_[logit(te[mkt_col]), logit(te[model_col])])[:, 1]
        rows.append(te[["rid", "month", "year", "y"]].assign(p_base=pb, p_stack=ps, p_raw_mkt=te[mkt_col].values,
                                                              w_model=stack.coef_[0, 1]))
    if not rows:
        return {"n": 0}
    s = pd.concat(rows, ignore_index=True)
    out = paired(s, "p_stack", "p_base")
    out["raw_market_logloss"] = float(ll_vec(s.y, s.p_raw_mkt).mean())
    out["model_weight_last"] = float(s.w_model.iloc[-1])
    out["scored_from"] = s.month.min()
    return out
