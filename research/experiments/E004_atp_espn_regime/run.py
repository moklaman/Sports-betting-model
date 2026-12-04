"""E004 (ATP): robustness to the 2026 ESPN data regime (roadmap A2).

Every 2026 ATP row comes from ESPN: no ranks, serve/return or break-point stats, minutes or height. Production keeps
its full-feature model and fills the gaps neutrally (rank -> 2000 for both, so log_rank_ratio = 0; serve and BP
ratios go stale and drift back to the tour average; minutes count as 0). The 2026 slice is the holdout, so the regime
is SIMULATED on development years: for Y in {2024, 2025}, inputs ESPN cannot supply are blanked from Y-01-01 on, and
year Y is predicted with monthly refits exactly as production would (training rows before Y keep full data).

Comparator A = production features on the masked frame (= production behaviour in the regime).
Challengers (k = 3, pre-registered):
  B  no_stats:      drop logit_p_sr, log_rank_ratio, minutes7_diff, bp_save_diff, bp_conv_diff (11 features)
  C  no_stats_welo: B with elo/selo replaced by weighted Elo
  D  drop_rank_min: drop only log_rank_ratio and minutes7_diff (keep the stale serve/BP signal)
Decision rule (PROTOCOL §5 adapted to two simulated years): pooled Δ CI (level 1 − 0.05/3) below 0, better in both
years, Brier not worse, ECE within +0.005, audit PASS. A pass is evidence for a production PROPOSAL only.
"""
import pandas as pd

from research.lib import audit as auditor
from research.lib import evaluate, registry
from research.lib.experiment import Experiment, comparator

EXP = "E004_atp_espn_regime"
DROP_ALL = ["logit_p_sr", "log_rank_ratio", "minutes7_diff", "bp_save_diff", "bp_conv_diff"]
YEARS = (2024, 2025)


def arms():
    base = comparator(EXP, "atp")
    feats = base["model"]["features"]
    m = base["model"]
    no_stats = [f for f in feats if f not in DROP_ALL]
    welo = [{"elo_diff": "welo_diff", "selo_diff": "swelo_diff"}.get(f, f) for f in no_stats]
    drop_rm = [f for f in feats if f not in ("log_rank_ratio", "minutes7_diff")]
    out = {"champion": base}
    for y in YEARS:
        w = {"test_start": f"{y}-01-01", "test_end": f"{y + 1}-01-01"}
        mk = {"builder": "research.lib.xbuild:tennis_masked", "params": {"mask_from": f"{y}-01-01"}, **w}
        mw = {"builder": "research.lib.xbuild:tennis_masked", "params": {"mask_from": f"{y}-01-01", "welo": True}, **w}
        out[f"A_{y}"] = {**mk, "model": m}
        out[f"B_{y}"] = {**mk, "model": {**m, "features": no_stats}}
        out[f"C_{y}"] = {**mw, "model": {**m, "features": welo}}
        out[f"D_{y}"] = {**mk, "model": {**m, "features": drop_rm}}
    return out


def main():
    a = arms()
    e = Experiment(EXP, "atp", "In the ESPN data regime (no rank/serve/BP/minutes), a model trained without those "
                   "inputs beats production's neutral fills", a, k_configs=3,
                   adds_complexity={"B": False, "C": False, "D": False},
                   notes="Simulated regime on dev years 2024, 2025; the champion arm is listed only for reference")
    e.spec["champion_from"] = "E000_atp"
    from research.lib.common import write_json
    write_json(e.dir / "spec.json", e.spec)
    for k in a:
        if k != "champion":
            e.run_arm(k)
    e.run_arm("champion")
    comps, pooled = [], {}
    for c in "BCD":
        parts = []
        for y in YEARS:
            comps.append(e.compare(f"{c}_{y}", f"A_{y}", market=False))
            j = e.joined([f"{c}_{y}", f"A_{y}"]).rename(columns={f"{c}_{y}": c, f"A_{y}": "A"})
            parts.append(j)
        pooled[c] = evaluate.paired(pd.concat(parts, ignore_index=True), c, "A", k_configs=3)
    best = min(pooled, key=lambda c: pooled[c]["d_logloss"])
    # the unmasked champion on the same years shows how much the regime itself costs
    ch = e.joined(["champion"])
    cost = {}
    for y in YEARS:
        jj = ch[ch.year == y].merge(e.joined([f"A_{y}"])[["rid", f"A_{y}"]], on="rid")
        cost[y] = {"full_data": evaluate.metrics(jj.y, jj.champion)["logloss"],
                   "masked_production": evaluate.metrics(jj.y, jj[f"A_{y}"])["logloss"], "n": len(jj)}
    per = pd.DataFrame([{"year": y, "arm": c, **{k: v for k, v in evaluate.metrics(
        *(lambda j: (j.y, j[f"{c}_{y}"]))(e.joined([f"{c}_{y}"]))).items()}} for y in YEARS for c in "ABCD"])
    e.save_results({"comparisons": comps, "pooled": pooled, "best": best, "regime_cost": cost}, per)
    au = auditor.audit(EXP)
    dec = evaluate.promotion(pooled[best], False, au["verdict"])
    dec["criteria"]["2a_60pct_periods_better"] = all(p["d_logloss"] < 0 for p in pooled[best]["periods"])
    dec["promote"] = all(dec["criteria"].values())
    e.save_results({"comparisons": comps, "pooled": pooled, "best": best, "regime_cost": cost,
                    "audit_verdict": au["verdict"], "decision": dec}, per)
    e.status("done", outcome="PASS (proposal candidate)" if dec["promote"] else "REJECTED")
    registry.regenerate()
    print(per.to_string(index=False))
    for c, p in pooled.items():
        print(c, round(p["d_logloss"], 5), [round(x, 5) for x in p["d_logloss_ci"]],
              [round(x["d_logloss"], 5) for x in p["periods"]])
    print("regime cost", cost, "audit", au["verdict"], dec)


if __name__ == "__main__":
    main()
