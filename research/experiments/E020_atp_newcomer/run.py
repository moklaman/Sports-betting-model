"""E020 (ATP): newcomer rating offset (transferred from WTA E018) with standard or weighted Elo.

E018 (WTA): players first seen after a 180-day burn-in starting 150 Elo below the field improved log loss by 0.0015
(3/3 years); E019 bracketed the optimum (150-200). ATP weak segments include rows where one player has 5-49 prior
matches (0.627-0.636). E003: weighted Elo alone was borderline on ATP (−0.00044, upper CI +0.00001).
Arms (k = 3, pre-registered; each replaces elo_diff/selo_diff, parameter-neutral):
  std_new150   standard Elo (no margin weight) + newcomer δ = 150   — isolates the newcomer effect
  welo_new150  weighted Elo + δ = 150
  welo_new100  weighted Elo + δ = 100
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E020_atp_newcomer"

if __name__ == "__main__":
    base = comparator(EXP, "atp")
    rep = [{"elo_diff": "welo_diff", "selo_diff": "swelo_diff"}.get(f, f) for f in base["model"]["features"]]
    m = {**base["model"], "features": rep}
    b = "research.lib.xbuild:tennis_welo"
    ch = {"std_new150": {**base, "builder": b, "params": {"weight": "none", "newcomer_delta": 150.0}, "model": m},
          "welo_new150": {**base, "builder": b, "params": {"newcomer_delta": 150.0}, "model": m},
          "welo_new100": {**base, "builder": b, "params": {"newcomer_delta": 100.0}, "model": m}}
    r = run_cycle(EXP, "atp", "A newcomer rating offset (with standard or weighted Elo) improves the ATP model", ch,
                  adds_complexity=False)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
