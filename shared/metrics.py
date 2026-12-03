"""Proper scoring rules and calibration diagnostics for binary win probabilities."""
from __future__ import annotations

import numpy as np
import pandas as pd

EPS = 1e-12


def brier(y, p) -> float:
    y, p = np.asarray(y, float), np.asarray(p, float)
    return float(np.mean((p - y) ** 2))


def log_loss(y, p) -> float:
    y, p = np.asarray(y, float), np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def accuracy(y, p) -> float:
    y, p = np.asarray(y, float), np.asarray(p, float)
    return float(np.mean((p > 0.5) == (y == 1)))


def reliability_table(y, p, bins: int = 10) -> pd.DataFrame:
    """Equal-width probability bins: mean forecast vs observed frequency."""
    y, p = np.asarray(y, float), np.asarray(p, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    rows = []
    for b in range(bins):
        m = idx == b
        if m.sum() == 0:
            continue
        rows.append({"bin": f"{edges[b]:.1f}-{edges[b+1]:.1f}", "n": int(m.sum()),
                     "mean_pred": p[m].mean(), "observed": y[m].mean()})
    return pd.DataFrame(rows)


def ece(y, p, bins: int = 10) -> float:
    """Expected calibration error (count-weighted |pred - observed|)."""
    t = reliability_table(y, p, bins)
    if t.empty:
        return float("nan")
    return float((t.n * (t.mean_pred - t.observed).abs()).sum() / t.n.sum())


def score(y, p) -> dict:
    return {"n": int(len(y)), "brier": brier(y, p), "log_loss": log_loss(y, p),
            "accuracy": accuracy(y, p), "ece": ece(y, p)}
