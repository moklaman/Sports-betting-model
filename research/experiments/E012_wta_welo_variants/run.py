"""E012 (WTA): weighted-Elo variants and a K-scale control (roadmap W5).

E003 promoted WElo (update × winner's game share). Because the average winner's game share is about 0.6, WElo also
cuts the effective K by about 40%, so part of its gain could be a smaller K rather than the margin signal.
Arms (k = 4, pre-registered, all parameter-neutral vs the champion):
  control_k0.6   standard Elo with K × 0.6 (no margin information) — tests the confound
  welo_exp2      update × share²  (more weight on margin)
  welo_exp0.5    update × share^0.5
  welo_k1.25     WElo with K × 1.25 (restores the average update size)
A promotion needs the usual rule against the WElo champion. Separately, if control_k0.6 matches WElo, the E003 gain is
attributed to K, not margin (reported, whatever the promotion outcome).
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E012_wta_welo_variants"

if __name__ == "__main__":
    base = comparator(EXP, "wta")
    p0 = base.get("params") or {}
    var = {"control_k0.6": {"weight": "none", "k_scale": 0.6}, "welo_exp2": {"share_exp": 2.0},
           "welo_exp0.5": {"share_exp": 0.5}, "welo_k1.25": {"k_scale": 1.25}}
    ch = {k: {**base, "params": {**p0, **v}} for k, v in var.items()}
    r = run_cycle(EXP, "wta", "Variants of weighted Elo (exponent, K scale) beat the WElo champion; a K-only control "
                  "tests whether E003's gain is margin or K", ch, adds_complexity=False)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
