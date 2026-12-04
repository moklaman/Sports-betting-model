"""E023 (ATP): under the simulated ESPN regime, also drop the serve-derived inputs (roadmap A2d).

Hypothesis: once ESPN supplies no serve or break-point stats, logit_p_sr, bp_save_diff and bp_conv_diff freeze at
their last pre-regime values, and a model fitted mostly on pre-regime rows over-weights them. E011/E014's DW (WElo,
no rank/minutes) was over-confident in the regime (slope 0.93). DWS = DW without the three serve-derived inputs.

Design (fixed before any DWS prediction existed): for each Y in 2018..2025, the regime is simulated from Y-01-01 and
year Y is tested (same arms as E011/E014; A and DW predictions are reused from the arm cache, identical specs).
Primary: pooled DWS vs A (production replica in the regime) over all 8 years. Secondary (descriptive): DWS vs DW.
Rule: PROTOCOL §5 with k = 4, because the same simulated years have now served four regime hypotheses (E004 D,
E011 D/DW, E014 DW, E023 DWS); the CI level is 1 − 0.05/4.
"""
import pandas as pd

from research.lib import audit as auditor
from research.lib import evaluate, registry
from research.lib.common import EXPERIMENTS, read_json, write_json
from research.lib.experiment import Experiment

EXP = "E023_atp_regime_no_serve"
YEARS = tuple(range(2018, 2026))
SERVE = ("logit_p_sr", "bp_save_diff", "bp_conv_diff")


def arms():
    base = read_json(EXPERIMENTS / "E000_atp" / "spec.json")["arms"]["champion"]     # production replica
    m, feats = base["model"], base["model"]["features"]
    d = [f for f in feats if f not in ("log_rank_ratio", "minutes7_diff")]
    dw = [{"elo_diff": "welo_diff", "selo_diff": "swelo_diff"}.get(f, f) for f in d]
    dws = [f for f in dw if f not in SERVE]
    out = {"champion": base}
    for y in YEARS:
        w = {"test_start": f"{y}-01-01", "test_end": f"{y + 1}-01-01"}
        mw = {"builder": "research.lib.xbuild:tennis_masked", "params": {"mask_from": f"{y}-01-01", "welo": True}, **w}
        out[f"A_{y}"] = {"builder": "research.lib.xbuild:tennis_masked", "params": {"mask_from": f"{y}-01-01"}, **w,
                         "model": m}
        out[f"DW_{y}"] = {**mw, "model": {**m, "features": dw}}
        out[f"DWS_{y}"] = {**mw, "model": {**m, "features": dws}}
    return out


def main():
    a = arms()
    e = Experiment(EXP, "atp", "In the simulated ESPN regime, DW without the stale serve-derived inputs (DWS) beats "
                   "production's neutral fills over 8 simulated years (2018-25), better calibrated than DW", a,
                   k_configs=4, adds_complexity={"DWS": False},
                   notes="k = 4 regime hypotheses on the same simulated years; A/DW reused from E011/E014 specs")
    e.spec["champion_from"] = "E000_atp"
    write_json(e.dir / "spec.json", e.spec)
    for k in a:
        if k != "champion":
            e.run_arm(k)
    comps, parts = [], []
    for y in YEARS:
        comps.append(e.compare(f"DWS_{y}", f"A_{y}", market=False))
        parts.append(e.joined([f"DWS_{y}", f"DW_{y}", f"A_{y}"]).rename(
            columns={f"DWS_{y}": "DWS", f"DW_{y}": "DW", f"A_{y}": "A"}))
    j = pd.concat(parts, ignore_index=True)
    pooled = {"DWS": evaluate.paired(j, "DWS", "A", k_configs=4),
              "DWS_vs_DW": evaluate.paired(j, "DWS", "DW", k_configs=1)}
    per = pd.DataFrame([{"year": y, "arm": c, **evaluate.metrics(*(lambda jj: (jj.y, jj[f"{c}_{y}"]))(
        e.joined([f"{c}_{y}"])))} for y in YEARS for c in ("A", "DW", "DWS")])
    au = auditor.audit(EXP)
    dec = evaluate.promotion(pooled["DWS"], False, au["verdict"])
    e.save_results({"comparisons": comps, "pooled": pooled, "best": "DWS", "audit_verdict": au["verdict"],
                    "decision": dec}, per)
    e.status("done", outcome="PASSED (proposal candidate, regime only)" if dec["promote"] else "REJECTED")
    registry.regenerate()
    print(per[["year", "arm", "n", "logloss", "ece", "cal_slope"]].to_string(index=False))
    for k, p in pooled.items():
        print(k, round(p["d_logloss"], 5), [round(x, 5) for x in p["d_logloss_ci"]], p["ci_level"],
              [round(x["d_logloss"], 4) for x in p["periods"]], "ece", round(p["a"]["ece"], 4), round(p["b"]["ece"], 4),
              "slope", round(p["a"]["cal_slope"], 3), round(p["b"]["cal_slope"], 3))
    print("audit", au["verdict"], dec)


if __name__ == "__main__":
    main()
