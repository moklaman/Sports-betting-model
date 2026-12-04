"""E001 (NBA): stronger L2 regularisation.

Weakness (E000): in 2022-23 the champion, trained on one season, is worse than raw Elo (0.6710 vs 0.6568), and raw
Elo also beats it early in the season. That looks like variance from 14 coefficients fitted on ~1,300 games.
Hypothesis: a smaller C (stronger shrinkage toward 0) lowers out-of-sample log loss. Pre-registered grid
C ∈ {0.3, 0.1, 0.03, 0.01} (k = 4). Same features, same window, so complexity is not added.
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

if __name__ == "__main__":
    base = comparator("E001_nba_regularisation", "nba")
    ch = {f"C{c}": {**base, "model": {**base["model"], "C": c}} for c in (0.3, 0.1, 0.03, 0.01)}
    r = run_cycle("E001_nba_regularisation", "nba", "Stronger L2 (smaller C) on the production NBA logistic reduces "
                  "small-sample variance", ch, adds_complexity=False)
    print(r["per_year"].to_string(index=False))
    b = r["best"]["dev"]
    print(r["best"]["pair"], b["d_logloss"], b["d_logloss_ci"], b["share_periods_better"], r["audit"], r["decision"])
