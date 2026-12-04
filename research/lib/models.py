"""Model factories. An arm's model is a dict spec, e.g. {"type": "logistic", "features": [...], "C": 1.0}, so the
experiment, the champion registry and the auditor can rebuild it. Custom types: {"type": "module:factory", ...}."""
from __future__ import annotations

import numpy as np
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
    if spec["type"] == "logistic":
        return len(spec["features"]) + 1
    if spec["type"] == "column":
        return 0
    return 10_000
