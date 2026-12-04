"""E005 (NBA): learn a correction to the Elo probability instead of a free logistic (roadmap N2).

Weakness (E000/E001): raw Elo (no fitted parameters) beats the fitted model in 2022-23 (0.6568 vs 0.6710) and early
in seasons; smaller C helped only a little because shrinking coefficients toward 0 also shrinks the Elo signal.
Hypothesis: with logit(p_elo) as a fixed offset, L2 shrinkage pulls the model toward Elo (not toward a coin flip),
so it keeps the Elo signal when data are scarce and adds the other inputs when they help.
Pre-registered grid lam ∈ {1, 10, 100, 1000} (k = 4). Same inputs and parameter count as the champion.
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E005_nba_elo_offset"

if __name__ == "__main__":
    base = comparator(EXP, "nba")
    feats = base["model"]["features"]
    ch = {f"lam{l}": {**base, "model": {"type": "logistic_offset", "features": feats, "offset_col": "p_elo", "lam": l}}
          for l in (1, 10, 100, 1000)}
    r = run_cycle(EXP, "nba", "A logistic correction on top of the Elo probability (offset), shrunk toward Elo, beats "
                  "the free logistic", ch, adds_complexity=False)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
