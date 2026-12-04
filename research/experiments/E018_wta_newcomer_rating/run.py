"""E018 (WTA): newcomers start below established players in the weighted Elo (roadmap W8; corrects E017).

E017 shifted every player's starting rating, which cannot change any rating difference (a no-op). The intended
hypothesis: players who first appear after the rating has burned in (after the first 180 days of data) are, on
average, weaker than the established field, so they should start at 1500 − δ (overall and per surface), while
everyone present during the burn-in starts at 1500 as before. Weak segment (E000): matches where one player has 5-49
prior matches. Arms (k = 3, pre-registered): δ ∈ {50, 100, 150}. Parameter-neutral.
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E018_wta_newcomer_rating"

if __name__ == "__main__":
    base = comparator(EXP, "wta")
    p0 = base.get("params") or {}
    ch = {f"delta{v}": {**base, "params": {**p0, "newcomer_delta": float(v)}} for v in (50, 100, 150)}
    r = run_cycle(EXP, "wta", "Newcomers (first seen after a 180-day burn-in) start 50-150 Elo below the established "
                  "average in WElo", ch, adds_complexity=False)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
