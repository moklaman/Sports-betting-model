"""E014 (ATP): independent replication of E011's DW arm on four untouched years (roadmap A2c).

E011: under the simulated ESPN regime, DW (drop log_rank_ratio and minutes7_diff, weighted Elo instead of Elo) gave
pooled Δ −0.0025 (CI97.5 [−0.0047, −0.0005]) on 2022-25, but failed ECE by 0.0005. Re-tuning DW on 2022-25 would reuse
that data. Instead, the exact DW specification is re-tested, unchanged, on Y ∈ {2018, 2019, 2020, 2021}, which no
regime experiment has used. k = 1. Same decision rule as E011 (pooled CI95 below 0, ≥ 60% of years better and the
latest not worse, Brier not worse, ECE within +0.005, audit PASS).
"""
import pandas as pd

from research.lib import audit as auditor
from research.lib import evaluate, registry
from research.lib.common import write_json
from research.lib.experiment import Experiment, comparator

EXP = "E014_atp_regime_replication"
YEARS = (2018, 2019, 2020, 2021)


def arms():
    base = comparator(EXP, "atp")
    m, feats = base["model"], base["model"]["features"]
    d = [f for f in feats if f not in ("log_rank_ratio", "minutes7_diff")]
    dw = [{"elo_diff": "welo_diff", "selo_diff": "swelo_diff"}.get(f, f) for f in d]
    out = {"champion": base}
    for y in YEARS:
        w = {"test_start": f"{y}-01-01", "test_end": f"{y + 1}-01-01"}
        out[f"A_{y}"] = {"builder": "research.lib.xbuild:tennis_masked", "params": {"mask_from": f"{y}-01-01"}, **w,
                         "model": m}
        out[f"DW_{y}"] = {"builder": "research.lib.xbuild:tennis_masked",
                          "params": {"mask_from": f"{y}-01-01", "welo": True}, **w, "model": {**m, "features": dw}}
    return out


def main():
    a = arms()
    e = Experiment(EXP, "atp", "Replication: E011's DW regime model beats production's neutral fills on 4 untouched "
                   "simulated years (2018-21)", a, k_configs=1, adds_complexity={"DW": False},
                   notes="champion arm listed for reference only; DW specification frozen from E011")
    e.spec["champion_from"] = "E000_atp"
    write_json(e.dir / "spec.json", e.spec)
    for k in a:
        if k != "champion":
            e.run_arm(k)
    comps, parts = [], []
    for y in YEARS:
        comps.append(e.compare(f"DW_{y}", f"A_{y}", market=False))
        parts.append(e.joined([f"DW_{y}", f"A_{y}"]).rename(columns={f"DW_{y}": "DW", f"A_{y}": "A"}))
    pooled = {"DW": evaluate.paired(pd.concat(parts, ignore_index=True), "DW", "A", k_configs=1)}
    per = pd.DataFrame([{"year": y, "arm": c, **evaluate.metrics(*(lambda j: (j.y, j[f"{c}_{y}"]))(
        e.joined([f"{c}_{y}"])))} for y in YEARS for c in ("A", "DW")])
    e.save_results({"comparisons": comps, "pooled": pooled, "best": "DW"}, per)
    au = auditor.audit(EXP)
    dec = evaluate.promotion(pooled["DW"], False, au["verdict"])
    e.save_results({"comparisons": comps, "pooled": pooled, "best": "DW", "audit_verdict": au["verdict"],
                    "decision": dec}, per)
    e.status("done", outcome="REPLICATED (proposal candidate)" if dec["promote"] else "NOT REPLICATED")
    registry.regenerate()
    print(per[["year", "arm", "n", "logloss", "ece", "cal_slope"]].to_string(index=False))
    p = pooled["DW"]
    print("DW pooled", round(p["d_logloss"], 5), [round(x, 5) for x in p["d_logloss_ci"]],
          [round(x["d_logloss"], 5) for x in p["periods"]], "ece", round(p["a"]["ece"], 4), round(p["b"]["ece"], 4))
    print("audit", au["verdict"], dec)


if __name__ == "__main__":
    main()
