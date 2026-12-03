"""Market-residual model: learn WHERE the sharp market misprices, not team/player strength from scratch.

    logit p = b_mkt * logit(p_anchor) + b0 + sum_j b_j * z_j          (z = standardised stats features)

p_anchor is the devigged sharp price at decision time (historically the Pinnacle close from tennis-data;
live, the current Pinnacle/Betfair Shin-devigged price = `p_sharp`). b_mkt starts at 1 and is NOT
penalised, b_j are L2-penalised toward 0, so with no real signal the model collapses to the market.
b_mkt < 1 means the market is over-confident (fav-longshot bias left after devig), > 1 under-confident.
Fit by weighted maximum likelihood (L-BFGS) with exponential recency weights (shared.recency).

Optional line-move head (`fit_move`): ridge on  logit(p_close) - logit(p_open)  for markets where an
opening line exists (live snapshots; tennis-data has none). Predicts CLV before the market moves.

Leakage: p_anchor must be stamped strictly before the event start (assert_cutoff in the callers).
A closing price is a valid anchor only for a bet placed at/near the close - never pair a close anchor with
an earlier "taken" timestamp in live use.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize

EPS = 1e-6


def logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + np.exp(-np.asarray(x, float)))


@dataclass
class ResidualModel:
    features: list
    mu: np.ndarray
    sd: np.ndarray
    b_mkt: float
    b0: float
    beta: np.ndarray
    l2: float

    def predict(self, X, p_anchor) -> np.ndarray:
        Z = (np.nan_to_num(np.asarray(X, float)) - self.mu) / self.sd
        return sigmoid(self.b_mkt * logit(p_anchor) + self.b0 + Z @ self.beta)

    def coefficients(self) -> dict:
        return {"b_mkt": round(self.b_mkt, 4), "b0": round(self.b0, 4),
                **{f: round(float(b), 4) for f, b in zip(self.features, self.beta)}}


def fit(X, p_anchor, y, features: list, weight=None, l2: float = 20.0) -> ResidualModel:
    """l2 is in units of 'effective observations' (scaled by mean weight) - larger = stay closer to the market."""
    X = np.nan_to_num(np.asarray(X, float))
    y = np.asarray(y, float)
    w = np.ones(len(y)) if weight is None else np.asarray(weight, float)
    w = w / w.mean()
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd
    a = logit(p_anchor)
    k = Z.shape[1]

    def nll(theta):
        bm, b0, beta = theta[0], theta[1], theta[2:]
        eta = bm * a + b0 + Z @ beta
        p = sigmoid(eta)
        loss = -np.sum(w * (y * np.log(np.clip(p, EPS, 1)) + (1 - y) * np.log(np.clip(1 - p, EPS, 1))))
        loss += 0.5 * l2 * np.sum(beta ** 2)
        r = w * (p - y)
        grad = np.concatenate([[r @ a, r.sum()], Z.T @ r + l2 * beta])
        return loss, grad

    th0 = np.concatenate([[1.0, 0.0], np.zeros(k)])
    res = minimize(nll, th0, jac=True, method="L-BFGS-B")
    th = res.x
    return ResidualModel(list(features), mu, sd, float(th[0]), float(th[1]), th[2:], l2)


def fit_move(X, p_open, p_close, weight=None, alpha: float = 50.0):
    """Ridge on the logit line move (close - open). Returns (coef, intercept, mu, sd)."""
    X = np.nan_to_num(np.asarray(X, float))
    d = logit(p_close) - logit(p_open)
    w = np.ones(len(d)) if weight is None else np.asarray(weight, float)
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1.0
    Z = np.column_stack([np.ones(len(d)), (X - mu) / sd])
    ZW = Z.T * (w / w.mean())
    reg = alpha * np.eye(Z.shape[1])
    reg[0, 0] = 0
    coef = np.linalg.solve(ZW @ Z + reg, ZW @ d)
    return coef[1:], coef[0], mu, sd
