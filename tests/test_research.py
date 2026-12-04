"""Research harness statistics (synthetic inputs only; no data files needed)."""
import numpy as np
import pandas as pd

from research.lib import evaluate as ev


def _frame(n=4000, seed=0, better=0.0):
    rng = np.random.default_rng(seed)
    p_true = rng.uniform(.2, .8, n)
    y = (rng.uniform(size=n) < p_true).astype(int)
    noise = rng.normal(0, .08, n)
    b = np.clip(p_true + noise, .02, .98)
    a = np.clip(p_true + noise * (1 - better), .02, .98)
    months = pd.date_range("2020-01-01", periods=40, freq="MS").strftime("%Y-%m")
    m = np.sort(rng.choice(months, n))
    return pd.DataFrame({"y": y, "a": a, "b": b, "month": m, "year": [x[:4] for x in m]})


def test_identical_arms_give_zero_delta_and_no_promotion():
    d = _frame()
    c = ev.paired(d, "a", "b")
    assert abs(c["d_logloss"]) < 1e-12 and c["d_logloss_ci"][1] >= 0
    assert not ev.promotion(c, False, "PASS")["promote"]


def test_clearly_better_arm_is_promoted_and_audit_fail_blocks():
    c = ev.paired(_frame(better=0.9), "a", "b")
    assert c["d_logloss"] < 0 and c["d_logloss_ci"][1] < 0
    assert ev.promotion(c, False, "PASS")["promote"]
    assert not ev.promotion(c, False, "FAIL")["promote"]


def test_bonferroni_widens_interval():
    d = _frame(better=0.3)
    c1, c8 = ev.paired(d, "a", "b", k_configs=1), ev.paired(d, "a", "b", k_configs=8)
    assert c8["d_logloss_ci"][0] <= c1["d_logloss_ci"][0] and c8["d_logloss_ci"][1] >= c1["d_logloss_ci"][1]


def test_parsimony_blocks_tiny_gain_with_added_complexity():
    c = {"d_logloss": -0.0003, "d_logloss_ci": [-0.0005, -0.0001], "share_periods_better": 1.0, "last_period_d": -1e-4,
         "d_brier": -1e-5, "a": {"ece": .01}, "b": {"ece": .01}}
    assert not ev.promotion(c, True, "PASS")["promote"]
    assert ev.promotion(c, False, "PASS")["promote"]
