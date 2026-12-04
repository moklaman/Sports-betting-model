"""E002 (WTA): remove duplicated ESPN matches before building features.

Data finding (S1): wta_matches.csv holds 481 matches twice (Jan-Mar 2022: AO, Indian Wells, Dubai, Doha, ...), with
p1/p2 swapped and different order_key. Production Elo, fatigue and form count each one twice, and both copies are
training rows. Hypothesis: dropping the second copy (in memory; the file is untouched) improves dev log loss.
k = 1. Same model, so complexity is not added. Dev test rows (2023-2025) are identical in both arms.
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

if __name__ == "__main__":
    base = comparator("E002_wta_dedupe", "wta")
    ch = {"dedupe": {**base, "builder": "research.lib.xbuild:tennis_dedupe"}}
    r = run_cycle("E002_wta_dedupe", "wta", "Dropping 481 duplicated 2022 WTA matches (double-counted in Elo/fatigue) "
                  "improves predictions", ch, adds_complexity=False,
                  declared_row_change="dedupe")
    print(r["per_year"].to_string(index=False))
    b = r["best"]["dev"]
    print(r["best"]["pair"], b["d_logloss"], b["d_logloss_ci"], b["share_periods_better"], r["audit"], r["decision"])
