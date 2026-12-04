"""E019 (WTA): extend the newcomer-offset grid beyond E018's edge.

E018 promoted δ = 150 (Δ −0.0015 vs δ = 0), with the improvement monotone in δ over {50, 100, 150}, so the optimum may
lie beyond the grid. Arms (k = 3, pre-registered) against the new champion (δ = 150): δ ∈ {200, 250, 300}.
Parameter-neutral. The same rule applies: the CI must exclude 0 against δ = 150, not against production.
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E019_wta_newcomer_grid"

if __name__ == "__main__":
    base = comparator(EXP, "wta")
    p0 = base.get("params") or {}
    ch = {f"delta{v}": {**base, "params": {**p0, "newcomer_delta": float(v)}} for v in (200, 250, 300)}
    r = run_cycle(EXP, "wta", "A larger newcomer offset (200-300 Elo) beats the promoted 150", ch, adds_complexity=False)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
