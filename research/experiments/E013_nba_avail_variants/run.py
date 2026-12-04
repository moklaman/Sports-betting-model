"""E013 (NBA): variants of the E009 availability proxy (roadmap N6, cheap part).

Hypothesis family: the E009 feature (top-8 rolling Game Score lost to players absent from the last game) is a first
version; a different rotation depth or separate home/away inputs may capture absences better.
Arms (k = 3, pre-registered): top5 (stars only), top10 (deeper rotation), split (home_avail_loss and away_avail_loss as
two inputs instead of their difference; adds one parameter).
Note: this is the second experiment on the same feature family, on the same development data (forking-paths risk);
the register keeps both, and the holdout read is the check.
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E013_nba_avail_variants"

if __name__ == "__main__":
    base = comparator(EXP, "nba")
    p0 = base.get("params") or {}
    f = base["model"]["features"]
    split = [x for x in f if x != "avail_loss_diff"] + ["home_avail_loss", "away_avail_loss"]
    ch = {"top5": {**base, "params": {**p0, "top_k": 5}},
          "top10": {**base, "params": {**p0, "top_k": 10}},
          "split": {**base, "model": {**base["model"], "features": split}}}
    r = run_cycle(EXP, "nba", "Rotation depth (top-5 / top-10) or separate home/away inputs improve the availability "
                  "proxy", ch, adds_complexity={"top5": False, "top10": False, "split": True})
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
