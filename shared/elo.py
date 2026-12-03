"""Elo primitives shared by both sports."""
from __future__ import annotations

import math


def expected(r_a: float, r_b: float, scale: float = 400.0) -> float:
    """P(A beats B) under the logistic Elo curve."""
    return 1.0 / (1.0 + 10 ** ((r_b - r_a) / scale))


def k_decay(n_matches: int, base: float = 250.0, offset: float = 5.0, shape: float = 0.4) -> float:
    """FiveThirtyEight-style tennis K: large for new players, shrinking with experience."""
    return base / (n_matches + offset) ** shape


def mov_multiplier(margin: float, elo_diff_winner: float) -> float:
    """538 NBA margin-of-victory multiplier with autocorrelation correction."""
    return ((abs(margin) + 3) ** 0.8) / (7.5 + 0.006 * elo_diff_winner)


def logit(p: float) -> float:
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))
