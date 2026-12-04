"""E017 (WTA): lower starting rating for debutants in the weighted Elo (roadmap W8).

Weakness (E000 segments): WTA matches where the less experienced player has 5-49 prior matches are worse predicted
(0.630-0.646) than 100+ (0.623). Every newcomer enters at 1500 (the average of established tour players), but players
reaching the WTA main draw for the first time (qualifiers, juniors) are weaker than average, so their early ratings
are too high and established opponents gain too few points from beating them.
Arms (k = 3, pre-registered): init ∈ {1450, 1400, 1350} for overall and surface WElo. Parameter-neutral.
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E017_wta_elo_init"

if __name__ == "__main__":
    base = comparator(EXP, "wta")
    p0 = base.get("params") or {}
    ch = {f"init{v}": {**base, "params": {**p0, "init": float(v)}} for v in (1450, 1400, 1350)}
    r = run_cycle(EXP, "wta", "A lower starting Elo for debutants (below the established-player average) improves "
                  "the WElo champion", ch, adds_complexity=False)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
