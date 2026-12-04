"""E021 (NBA): is a live-feasible availability input (minutes lost) non-inferior to the Game Score version?

Production use of the E009 champion (proposal P3) is blocked: Game Score needs box-score stats, and the live ESPN
player box (2026-04 →) has only minutes, plus-minus and starter flags. Minutes exist in both the play-by-play stints
and the ESPN box. Arm (k = 1): impact = minutes (rolling minutes of the top-8 rotation lost to players absent from the
last game), everything else as the champion. Parameter-neutral.
Pre-registered NON-INFERIORITY rule (not a promotion test): the minutes arm is acceptable for a live implementation
if the upper bound of the CI95 of Δlogloss (minutes − GmSc champion) is below +0.0005, and it is reported against the
production replica as well. The standard promotion rule is still applied and reported.
"""
from research.lib import evaluate, run
from research.lib.common import EXPERIMENTS, read_json, write_json
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E021_nba_avail_minutes"

if __name__ == "__main__":
    base = comparator(EXP, "nba")
    ch = {"minutes": {**base, "params": {**(base.get("params") or {}), "impact": "minutes"}}}
    r = run_cycle(EXP, "nba", "Availability valued by rotation minutes lost (live-feasible) is non-inferior to the "
                  "Game Score version", ch, adds_complexity=False, promote=False)
    d = r["best"]["dev"]
    noninf = d["d_logloss_ci"][1] < 0.0005
    h_min = read_json(EXPERIMENTS / EXP / "spec.json")["arm_hashes"]["minutes"]
    h_prod = read_json(EXPERIMENTS / "E000_nba" / "spec.json")["arm_hashes"]["champion"]
    pm, _ = run.saved("arms", h_min)
    pp, _ = run.saved("arms", h_prod)
    j = pm.rename(columns={"p": "minutes"}).merge(pp[["rid", "p"]].rename(columns={"p": "prod"}), on="rid")
    vs_prod = evaluate.paired(j, "minutes", "prod")
    res = read_json(EXPERIMENTS / EXP / "results.json")
    res["non_inferiority"] = {"margin": 0.0005, "upper_ci": d["d_logloss_ci"][1], "non_inferior": noninf,
                              "vs_production_replica": {"d_logloss": vs_prod["d_logloss"], "ci": vs_prod["d_logloss_ci"],
                                                        "share_years_better": vs_prod["share_periods_better"]}}
    write_json(EXPERIMENTS / EXP / "results.json", res)
    st = read_json(EXPERIMENTS / EXP / "status.json")
    st["outcome"] = ("NON-INFERIOR (live-feasible variant)" if noninf else "NOT NON-INFERIOR") + \
        f"; vs production replica Δ {vs_prod['d_logloss']:+.5f} {[round(x, 5) for x in vs_prod['d_logloss_ci']]}"
    write_json(EXPERIMENTS / EXP / "status.json", st)
    print(r["per_year"].to_string(index=False))
    print("vs champion", d["d_logloss"], d["d_logloss_ci"], "non-inferior", noninf)
    print("vs production", vs_prod["d_logloss"], vs_prod["d_logloss_ci"], vs_prod["share_periods_better"], r["audit"])
