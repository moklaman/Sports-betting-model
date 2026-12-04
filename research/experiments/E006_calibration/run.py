"""E006 (NBA, ATP, WTA): walk-forward recalibration of the champion (roadmap N3/A3/W3).

Weakness (E000/E003): calibration slopes below 1 on development predictions (NBA 0.95, ATP 0.91, WTA champion 0.90),
i.e. the models are over-confident out of sample. Hypothesis: a recalibration map fitted on an inner walk-forward split
(last 6 months of each training window, scored by a model fitted on the earlier part) reduces log loss.
NBA fits intercept + slope; tennis fits slope only (random orientation makes the true intercept 0).
k = 1 per sport. Adds 1-2 parameters (parsimony threshold applies).

    python -m research.experiments.E006_calibration.run <nba|atp|wta>
"""
import sys

from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

if __name__ == "__main__":
    sport = sys.argv[1]
    exp = f"E006_{sport}_calibration"
    base = comparator(exp, sport)
    m = {**base["model"], "type": "logistic_tempered", "inner_months": 6, "intercept": sport == "nba"}
    ch = {"tempered": {**base, "model": m}}
    r = run_cycle(exp, sport, "Walk-forward recalibration (inner 6-month split) of the champion reduces log loss",
                  ch, adds_complexity=True)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], d["a"]["cal_slope"],
          d["b"]["cal_slope"], r["audit"], r["decision"])
