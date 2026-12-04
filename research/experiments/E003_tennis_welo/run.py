"""E003 (WTA, ATP): weighted Elo (WElo; Angelini, Candila & De Angelis 2022, EJOR 297(1)).

Weakness (E000): WTA has only Elo + fatigue inputs, and it trails the untimed close by ~0.035 log loss (2024).
Raw Elo is the dominant input in both tours. Standard Elo ignores the score: a 7-6 7-6 win moves ratings as much as
6-0 6-0. Hypothesis: scaling each update by the winner's share of games won makes the rating more informative.
Arms (k = 2 per tour, pre-registered):
  replace: elo_diff/selo_diff -> welo_diff/swelo_diff (same parameter count)
  add:     welo_diff + swelo_diff added to the production features (adds complexity)

    python -m research.experiments.E003_tennis_welo.run <wta|atp>
"""
import sys

from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

if __name__ == "__main__":
    tour = sys.argv[1]
    base = comparator(f"E003_{tour}_welo", tour)
    feats = base["model"]["features"]
    rep = [{"elo_diff": "welo_diff", "selo_diff": "swelo_diff"}.get(f, f) for f in feats]
    b = "research.lib.xbuild:tennis_welo"
    ch = {"welo_replace": {**base, "builder": b, "model": {**base["model"], "features": rep}},
          "welo_add": {**base, "builder": b, "model": {**base["model"], "features": feats + ["welo_diff", "swelo_diff"]}}}
    # replace is parameter-neutral; add is not (parsimony applies to the add arm only)
    r = run_cycle(f"E003_{tour}_welo", tour, "Weighted Elo (update scaled by the winner's game share) is a better "
                  "rating than standard Elo", ch,
                  adds_complexity={"welo_replace": False, "welo_add": True})
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
