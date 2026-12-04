"""Model factories. An arm's model is a dict spec, e.g. {"type": "logistic", "features": [...], "C": 1.0}, so the
experiment, the champion registry and the auditor can rebuild it. Custom types: {"type": "module:factory", ...}."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .builders import resolve


def _X(df, feats, fill=0.0):
    return df[feats].astype(float).fillna(fill).values


def logistic(features, C=1.0, weight_half_life=None, **_):
    def fp(train, test, cutoff):
        m = make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=2000))
        kw = {}
        if weight_half_life:
            age = (cutoff - train.t).dt.total_seconds().values / 86400
            w = np.maximum(0.5 ** (age / weight_half_life), 0.05)
            kw["logisticregression__sample_weight"] = w * len(w) / w.sum()
        m.fit(_X(train, features), train.y.values, **kw)
        return m.predict_proba(_X(test, features))[:, 1]
    return fp


def hgb(features, max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=80, l2=1.0, **_):
    def fp(train, test, cutoff):
        m = HistGradientBoostingClassifier(max_iter=max_iter, learning_rate=learning_rate, max_leaf_nodes=max_leaf_nodes,
                                           min_samples_leaf=min_samples_leaf, l2_regularization=l2, random_state=0)
        m.fit(train[features].astype(float).values, train.y.values)          # native NaN handling
        return np.clip(m.predict_proba(test[features].astype(float).values)[:, 1], 1e-6, 1 - 1e-6)
    return fp


def column(col, **_):
    """Use an existing probability column (e.g. p_elo) as the prediction - a no-fit baseline."""
    def fp(train, test, cutoff):
        return np.clip(test[col].astype(float).fillna(.5).values, 1e-6, 1 - 1e-6)
    return fp


TYPES = {"logistic": logistic, "hgb": hgb, "column": column}


def make(spec: dict):
    spec = dict(spec)
    t = spec.pop("type")
    return (TYPES[t] if t in TYPES else resolve(t))(**spec)


def n_params(spec: dict) -> int:
    """Rough complexity measure used by the parsimony rule."""
    if spec["type"] in ("logistic", "logistic_offset"):
        return len(spec["features"]) + 1
    if spec["type"] == "logistic_tempered":
        return len(spec["features"]) + 3
    if spec["type"] == "column":
        return 0
    return 10_000


def _sig(z):
    return 1 / (1 + np.exp(-z))


def _logit(p):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return np.log(p / (1 - p))


def logistic_tempered(features, C=1.0, inner_months=6, intercept=True, min_inner=200, **_):
    """Production-style logistic + walk-forward recalibration. Inside each fold, fit on the training window minus its
    last `inner_months`, predict those months, and fit y ~ a + b·logit(p) on them (b only if intercept=False: tennis
    orientation is random, so the true intercept is 0). Then refit on the full window and apply (a, b) to the test
    predictions. Every step uses only rows before the cutoff."""
    base = logistic(features, C)

    def fp(train, test, cutoff):
        inner = cutoff - pd.DateOffset(months=inner_months)
        tr, va = train[train.t < inner], train[train.t >= inner]
        p = base(train, test, cutoff)
        if len(tr) < 3 * min_inner or len(va) < min_inner:
            return p
        z = _logit(base(tr, va, inner)).reshape(-1, 1)
        cal = LogisticRegression(C=1e6, fit_intercept=intercept, max_iter=1000).fit(z, va.y.values)
        a = cal.intercept_[0] if intercept else 0.0
        return np.clip(_sig(a + cal.coef_[0, 0] * _logit(p)), 1e-6, 1 - 1e-6)
    return fp


def logistic_offset(features, offset_col="p_elo", lam=1.0, **_):
    """Logistic with a fixed offset logit(offset_col): the model learns only a correction to the Elo probability, and
    the L2 penalty (lam per standardised coefficient, scaled by n) pulls it back to pure Elo when data are scarce."""
    from scipy.optimize import minimize

    def fp(train, test, cutoff):
        X = train[features].astype(float).fillna(0).values
        mu, sd = X.mean(0), X.std(0) + 1e-9
        Xs = (X - mu) / sd
        off = _logit(train[offset_col].astype(float).values)
        y = train.y.values.astype(float)
        n, k = Xs.shape

        def f(w):
            z = off + w[0] + Xs @ w[1:]
            p = _sig(z)
            ll = -np.mean(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1)))
            g = np.r_[np.mean(p - y), Xs.T @ (p - y) / n]
            return ll + lam / n * w[1:] @ w[1:], g + np.r_[0, 2 * lam / n * w[1:]]
        w = minimize(f, np.zeros(k + 1), jac=True, method="L-BFGS-B").x
        Xt = (test[features].astype(float).fillna(0).values - mu) / sd
        return np.clip(_sig(_logit(test[offset_col].astype(float).values) + w[0] + Xt @ w[1:]), 1e-6, 1 - 1e-6)
    return fp


TYPES.update({"logistic_tempered": logistic_tempered, "logistic_offset": logistic_offset})
