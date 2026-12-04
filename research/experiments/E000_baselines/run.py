"""E000: production replica per sport = initial experimental champion; reference arms; error analysis.

    python -m research.experiments.E000_baselines.run <nba|atp|wta>
"""
from __future__ import annotations

import sys

import pandas as pd

from research.lib import analysis, evaluate, frames
from research.lib.experiment import Experiment


def arms(sport):
    if sport == "nba":
        from nba.features import FEATURES
        C = 1.0
    else:
        from tennis.features import FEATURES
        C = 0.5
    return {
        "champion": {"model": {"type": "logistic", "features": FEATURES, "C": C}},             # production replica
        "elo_only": {"model": {"type": "column", "col": "p_elo"}},                               # no-fit reference
        "all_history": {"model": {"type": "logistic", "features": FEATURES, "C": C}, "window_days": None},
    }


def main(sport):
    e = Experiment(f"E000_{sport}", sport,
                   "Baseline: the production model (features, C, 24-month window, monthly refits) replicated on the "
                   "development folds. Reference arms: raw Elo probability; all-history training window.",
                   arms(sport), k_configs=1, notes="Initial champion. Not a challenger test.")
    e.run_all()
    names = list(e.arms)
    comps = [e.compare("all_history", "champion"), e.compare("elo_only", "champion", market=False)]
    f = frames.get(sport)
    d = e.joined(names).merge(f[["rid", "p_mkt"]], on="rid", how="left")
    seg = analysis.add_segments(sport, d, f)
    seg_cols = (["season", "game_type", "phase", "b2b", "books", "elo_gap"] if sport == "nba"
                else ["year", "tourney_level", "surface", "best_of", "round", "outcome_type", "min_hist", "elo_gap",
                      "anchor"])
    table = analysis.by_segment(seg, names, seg_cols)
    table.to_csv(e.dir / "segments.csv", index=False)
    per = d.groupby("year").apply(lambda g: pd.Series({n: evaluate.metrics(g.y, g[n])["logloss"] for n in names}
                                                      | {"n": len(g)}), include_groups=False).reset_index()
    cold = None
    if sport != "nba":                                   # cold-start rows are outside eval; score the champion fit
        cold = "see E000 cold-start note: scored in a later experiment"
    e.save_results({"comparisons": comps, "overall": {n: evaluate.metrics(d.y, d[n]) for n in names},
                    "cold_start": cold}, per)
    print(per.to_string(index=False))
    print(table.to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1])
