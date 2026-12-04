"""E007 (WTA): the WElo champion built on de-duplicated history (roadmap W4).

E002 showed a small, consistent gain from removing the 481 duplicated 2022 matches (−0.00035, 3/3 years, CI spans 0).
Duplicates also inflate the weighted Elo updates. Hypothesis: the champion's builder with dedupe=True is better.
k = 1; no added complexity; declared row change = dedupe (3 dev rows change cold-start eligibility).
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E007_wta_welo_dedupe"

if __name__ == "__main__":
    base = comparator(EXP, "wta")
    ch = {"welo_dedupe": {**base, "params": {**(base.get("params") or {}), "dedupe": True}}}
    r = run_cycle(EXP, "wta", "WElo champion on de-duplicated WTA history beats WElo on the raw file", ch,
                  adds_complexity=False, declared_row_change="dedupe")
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
