"""Leakage guards. Every model input must be computable strictly before the event starts.

Call these in every backtest; a failure must stop the run, not just warn.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


class LeakageError(AssertionError):
    pass


def assert_sorted_by_time(df: pd.DataFrame, cols: list[str]) -> None:
    if not df[cols].apply(tuple, axis=1).is_monotonic_increasing:
        raise LeakageError(f"Frame is not chronologically sorted by {cols}")


def assert_walk_forward(train_keys: pd.Series, test_keys: pd.Series, label: str = "") -> None:
    """Training data must end strictly before the first test event."""
    if len(train_keys) and len(test_keys) and train_keys.max() >= test_keys.min():
        raise LeakageError(f"{label}: train max {train_keys.max()} >= test min {test_keys.min()}")


def assert_no_forbidden_features(features: list[str], forbidden_substrings: list[str]) -> None:
    """Post-event columns (scores, minutes, in-match stats) must never be model inputs.
    Plain names match exactly; names starting with '_' match as substrings (e.g. '_svpt')."""
    bad = [f for f in features for s in forbidden_substrings
           if f == s or (s.startswith("_") and s in f)]
    if bad:
        raise LeakageError(f"Post-event columns used as features: {bad}")


def assert_label_balance(y: pd.Series, lo: float = 0.4, hi: float = 0.6, label: str = "") -> None:
    """For orientation-randomised data (tennis p1/p2) the target must be near 50/50.
    A skewed rate means the winner is leaking through column order."""
    rate = float(np.mean(y))
    if not lo <= rate <= hi:
        raise LeakageError(f"{label}: label rate {rate:.3f} outside [{lo},{hi}] - orientation leak?")


def assert_cutoff(feature_time: pd.Series, event_time: pd.Series, label: str = "") -> None:
    """Every feature/odds/availability snapshot timestamp must be < event start."""
    bad = (pd.to_datetime(feature_time) >= pd.to_datetime(event_time))
    if bad.any():
        raise LeakageError(f"{label}: {int(bad.sum())} rows have data stamped at/after event start")
