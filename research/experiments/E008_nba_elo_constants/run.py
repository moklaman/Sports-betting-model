"""E008 (NBA): Elo update constants (roadmap N5).

`nba.features` uses K = 20 and season carry-over 0.75 (538-style defaults), never validated walk-forward here. Elo is
the dominant input (E000: raw Elo alone is within 0.0001 of the full model). Hypothesis: a different K or carry-over
gives a better rating. One-at-a-time pre-registered grid (k = 4): K ∈ {15, 25}, CARRY ∈ {0.6, 0.9}. Constants are
set in memory for the research build only (production file untouched). Same model and parameter count.
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E008_nba_elo_constants"

if __name__ == "__main__":
    base = comparator(EXP, "nba")
    grid = {"K15": {"K": 15.0}, "K25": {"K": 25.0}, "carry0.6": {"CARRY": 0.6}, "carry0.9": {"CARRY": 0.9}}
    ch = {k: {**base, "builder": "research.lib.builders:nba_prod", "params": v} for k, v in grid.items()}
    r = run_cycle(EXP, "nba", "Different Elo K or season carry-over improves the NBA rating", ch, adds_complexity=False)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
