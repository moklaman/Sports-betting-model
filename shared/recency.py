"""Exponential recency weighting + rolling training window (one place for every sport).

  weight(row) = 0.5 ** (age_days / half_life_days),  age measured from the fold's cutoff (or "now" live)
  window: only rows with  cutoff - WINDOW_DAYS <= t < cutoff  are used for fitting.

Defaults (override per call):
  NBA     rating EWM half-life 28 days (time-based), form half-life 28 days / last 20 games
  Tennis  form half-life 45 days over the last 15 matches
  Both    WINDOW_DAYS = 730 (rolling 24 months) for fitting
  Training-sample decay: TRAIN_HALF_LIFE (off by default - measured to hurt; HALF_LIFE holds 28d/45d to test)
A training weight floor (MIN_WEIGHT) keeps old-but-in-window rows from vanishing entirely; with a 28-day
half-life an unfloored 2-year window would put ~all mass on the last ~3 months.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WINDOW_DAYS = 730
# Requested/tested training half-lives. 2024-26 OOS ablation (reports/validation_2y.md): these HURT log loss in
# NBA (+0.0066), ATP (+0.0048) and WTA (+0.0011) vs unweighted, so production training uses TRAIN_HALF_LIFE.
HALF_LIFE = {"nba": 28.0, "tennis": 45.0}
# Production switch: set to HALF_LIFE[...] (or a float) to turn training-sample decay on. None = off.
TRAIN_HALF_LIFE = {"nba": None, "tennis": None}
FORM_HALF_LIFE = {"nba": 28.0, "tennis": 45.0}
FORM_LAST_N = {"nba": 20, "tennis": 15}
MIN_WEIGHT = 0.05


def decay_weights(times: pd.Series, cutoff, half_life_days: float | None, floor: float = MIN_WEIGHT) -> np.ndarray:
    if not half_life_days:
        return np.ones(len(times))
    t = pd.to_datetime(times, utc=True)
    c = pd.Timestamp(cutoff)
    c = c.tz_localize("UTC") if c.tzinfo is None else c.tz_convert("UTC")
    age = ((c - t).dt.total_seconds() / 86400).clip(lower=0).to_numpy()
    return np.maximum(0.5 ** (age / half_life_days), floor)


def in_window(times: pd.Series, cutoff, window_days: int | None = WINDOW_DAYS) -> np.ndarray:
    t = pd.to_datetime(times, utc=True)
    c = pd.Timestamp(cutoff)
    c = c.tz_localize("UTC") if c.tzinfo is None else c.tz_convert("UTC")
    m = (t < c).to_numpy().copy()
    if window_days:
        m &= (t >= c - pd.Timedelta(days=window_days)).to_numpy()
    return m


def ewm_alpha(days_since_last: float, half_life_days: float) -> float:
    """Time-based EWM step: weight on the NEW observation given the gap since the previous one."""
    return 1.0 - 0.5 ** (max(days_since_last, 0.5) / half_life_days)
