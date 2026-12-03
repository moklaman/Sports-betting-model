import pandas as pd
import pytest

from shared import leakage


def test_walk_forward_rejects_overlap():
    with pytest.raises(leakage.LeakageError):
        leakage.assert_walk_forward(pd.Series([1, 2, 5]), pd.Series([4, 6]))


def test_forbidden_features():
    with pytest.raises(leakage.LeakageError):
        leakage.assert_no_forbidden_features(["elo_diff", "p1_svpt"], ["_svpt"])
    leakage.assert_no_forbidden_features(["minutes7_diff"], ["minutes"])  # exact-name rule


def test_cutoff():
    with pytest.raises(leakage.LeakageError):
        leakage.assert_cutoff(pd.Series(["2026-01-02T00:00Z"]), pd.Series(["2026-01-01T23:00Z"]))


def test_label_balance_catches_orientation_leak():
    with pytest.raises(leakage.LeakageError):
        leakage.assert_label_balance(pd.Series([1] * 90 + [0] * 10))
