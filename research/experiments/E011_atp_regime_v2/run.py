"""E011 (ATP): ESPN-regime robustness, follow-up to E004 (roadmap A2b).

E004 found that production loses 0.004-0.011 log loss in a simulated ESPN regime, and that dropping only
log_rank_ratio and minutes7_diff (arm D) recovered −0.0020 (CI touched 0; 2 simulated years). Here the simulation runs
on four development years, Y ∈ {2022, 2023, 2024, 2025}: inputs ESPN cannot supply are blanked from Y-01-01 on, and
year Y is predicted with monthly refits. 2022 and 2023 are fresh evidence; 2024-25 repeat E004 and are not
independent of it.
Comparator A = production features on the masked frame. Challengers (k = 2, pre-registered):
  D   drop log_rank_ratio, minutes7_diff
  DW  D with elo/selo replaced by weighted Elo
Rule: pooled Δ CI (level 1 − 0.05/2) below 0, better in ≥ 60% of years and in the latest, Brier not worse, ECE within
+0.005, audit PASS. The fresh years (2022-23) are reported separately.
"""
import pandas as pd

from research.lib import audit as auditor
from research.lib import evaluate, registry
from research.lib.common import write_json
from research.lib.experiment import Experiment, comparator

EXP = "E011_atp_regime_v2"
YEARS = (2022, 2023, 2024, 2025)


def arms():
    base = comparator(EXP, "atp")
    m, feats = base["model"], base["model"]["features"]
    d = [f for f in feats if f not in ("log_rank_ratio", "minutes7_diff")]
    dw = [{"elo_diff": "welo_diff", "selo_diff": "swelo_diff"}.get(f, f) for f in d]
    out = {"champion": base}
    for y in YEARS:
        w = {"test_start": f"{y}-01-01", "test_end": f"{y + 1}-01-01"}
        mk = {"builder": "research.lib.xbuild:tennis_masked", "params": {"mask_from": f"{y}-01-01"}, **w}
        mw = {"builder": "research.lib.xbuild:tennis_masked", "params": {"mask_from": f"{y}-01-01", "welo": True}, **w}
        out[f"A_{y}"] = {**mk, "model": m}
        out[f"D_{y}"] = {**mk, "model": {**m, "features": d}}
        out[f"DW_{y}"] = {**mw, "model": {**m, "features": dw}}
    return out


def main():
    a = arms()
    e = Experiment(EXP, "atp", "In the simulated ESPN regime, dropping rank/minutes (D) or D + weighted Elo (DW) beats "
                   "production's neutral fills (4 simulated years)", a, k_configs=2,
                   adds_complexity={"D": False, "DW": False}, notes="champion arm listed for reference only")
    e.spec["champion_from"] = "E000_atp"
    write_json(e.dir / "spec.json", e.spec)
    for k in a:
        e.run_arm(k)
    comps, pooled, fresh = [], {}, {}
    for c in ("D", "DW"):
        parts = []
        for y in YEARS:
            comps.append(e.compare(f"{c}_{y}", f"A_{y}", market=False))
            parts.append(e.joined([f"{c}_{y}", f"A_{y}"]).rename(columns={f"{c}_{y}": c, f"A_{y}": "A"}))
        allp = pd.concat(parts, ignore_index=True)
        pooled[c] = evaluate.paired(allp, c, "A", k_configs=2)
        fresh[c] = evaluate.paired(allp[allp.year <= 2023], c, "A", k_configs=2)
    best = min(pooled, key=lambda c: pooled[c]["d_logloss"])
    per = pd.DataFrame([{"year": y, "arm": c, **evaluate.metrics(*(lambda j: (j.y, j[f"{c}_{y}"]))(
        e.joined([f"{c}_{y}"])))} for y in YEARS for c in ("A", "D", "DW")])
    e.save_results({"comparisons": comps, "pooled": pooled, "fresh_2022_2023": fresh, "best": best}, per)
    au = auditor.audit(EXP)
    dec = evaluate.promotion(pooled[best], False, au["verdict"])
    e.save_results({"comparisons": comps, "pooled": pooled, "fresh_2022_2023": fresh, "best": best,
                    "audit_verdict": au["verdict"], "decision": dec}, per)
    e.status("done", outcome="PASS (proposal candidate)" if dec["promote"] else "REJECTED")
    registry.regenerate()
    print(per[["year", "arm", "n", "logloss", "cal_slope"]].to_string(index=False))
    for c in pooled:
        print(c, "pooled", round(pooled[c]["d_logloss"], 5), [round(x, 5) for x in pooled[c]["d_logloss_ci"]],
              [round(x["d_logloss"], 5) for x in pooled[c]["periods"]], "| fresh", round(fresh[c]["d_logloss"], 5),
              [round(x, 5) for x in fresh[c]["d_logloss_ci"]])
    print("audit", au["verdict"], dec)


if __name__ == "__main__":
    main()
