"""E010 (ATP, WTA): gradient boosting on the champion's inputs (roadmap A5).

Hypothesis: interactions the logistic cannot express (rating gap × best-of, surface × serve strength, fatigue × age
of rating) carry signal, so HistGradientBoosting beats the logistic champion on the same inputs and the same window.
Pre-registered configurations (k = 2): default (lr 0.05, 200 iter, 15 leaves, min leaf 80, l2 1) and conservative
(lr 0.03, 300 iter, 7 leaves, min leaf 200, l2 5). Far more parameters: parsimony threshold applies.

    python -m research.experiments.E010_gbm.run <atp|wta>
"""
import sys

from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

if __name__ == "__main__":
    sport = sys.argv[1]
    exp = f"E010_{sport}_gbm"
    base = comparator(exp, sport)
    f = base["model"]["features"]
    ch = {"hgb_default": {**base, "model": {"type": "hgb", "features": f}},
          "hgb_conservative": {**base, "model": {"type": "hgb", "features": f, "learning_rate": 0.03, "max_iter": 300,
                                                 "max_leaf_nodes": 7, "min_samples_leaf": 200, "l2": 5.0}}}
    r = run_cycle(exp, sport, "Gradient boosting on the champion's inputs beats the logistic champion", ch,
                  adds_complexity=True)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
