"""E024 (ATP + WTA, analysis of a production component): does the LIVE fitness layer (tennis/fitness.py) improve
the probabilities it is applied to?

tennis/fitness.py is applied after the model in tennis/predict.py and has never been backtested (CLAUDE.md "Known
gaps"). It shifts the logit by 0.10 (0.20 beyond 60 days) for a player more than 21 days without a match, by 0.15 for
a retirement/default loss in the last 21 days, and shrinks the logit by 0.90 when either player is in a layoff.

Pre-registered questions (fixed before any number was computed; no parameter is tuned here):
  Q1. On development eval rows, paired Δlogloss of fitness.apply(p) − p for the production replica (E000) and for the
      current experimental champion. "Helps" if the 95% month-block CI is below 0, "hurts" if above 0.
  Q2. The same on the HIST-untimed market close (does the market already price fitness?).
  Q3. A learned walk-forward layer (logistic on logit(p), layoff and retirement indicators, and logit(p)·layoff,
      refitted monthly on all earlier test months, >= 12 months of history) as the data's own estimate of the
      direction and size of each adjustment. Descriptive only.
The production file is imported read-only; nothing in production changes.
"""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from research.lib import evaluate, frames, run, registry
from research.lib.common import EXPERIMENTS, now_utc, read_json, write_json
from tennis import fitness

EXP = "E024_tennis_fitness_layer"
D = EXPERIMENTS / EXP
MODELS = {"atp": (("E000_atp", "champion"), ("E020_atp_newcomer", "welo_new150")),
          "wta": (("E000_wta", "champion"), ("E018_wta_newcomer_rating", "delta150"))}
COLS = ["rid", "p1_name", "p2_name", "p1_days_since", "p2_days_since", "p1_retired_recent", "p2_retired_recent"]


def spec():
    if not (D / "spec.json").exists():
        write_json(D / "spec.json", {
            "id": EXP, "sport": "atp+wta", "type": "analysis",
            "hypothesis": "The live tennis fitness layer (layoff and recent-retirement logit penalties, layoff "
                          "shrink) improves out-of-sample log loss of the probabilities it adjusts.",
            "arms": {}, "arm_hashes": {}, "k_configs": 0, "registered_utc": now_utc()})
        write_json(D / "status.json", {"state": "registered", "history": []})


def _apply(d, col):
    x = d.rename(columns={col: "p_model"})
    return fitness.apply(x).p_model.values


def _design(d, col):
    lp = evaluate.logit(d[col].clip(1e-6, 1 - 1e-6))
    lay = [(d[f"p{i}_days_since"] > fitness.LAYOFF_DAYS).astype(float) for i in (1, 2)]
    lon = [(d[f"p{i}_days_since"] > fitness.LONG_LAYOFF_DAYS).astype(float) for i in (1, 2)]
    ret = [d[f"p{i}_retired_recent"].astype(float) for i in (1, 2)]
    anylay = ((lay[0] + lay[1]) > 0).astype(float)
    return np.column_stack([lp, lay[0] - lay[1], lon[0] - lon[1], ret[0] - ret[1], lp * anylay])


def _learned(d, col, min_months=12):
    months = sorted(d.month.unique())
    out = pd.Series(np.nan, index=d.index)
    coefs = None
    for i, m in enumerate(months):
        if i < min_months:
            continue
        tr, te = d[d.month < m], d[d.month == m]
        lr = LogisticRegression(C=1.0, max_iter=1000).fit(_design(tr, col), tr.y)
        out.loc[te.index] = lr.predict_proba(_design(te, col))[:, 1]
        coefs = lr.coef_[0].tolist() + [float(lr.intercept_[0])]
    return out, coefs


def main():
    spec()
    res = {"id": EXP, "type": "analysis", "evidence": {"model rows": "HIST-timed", "market rows": "HIST-untimed"}}
    for sport, arms in MODELS.items():
        f = frames.get(sport)[COLS + ["p_mkt"]]
        for exp, arm in arms:
            h = read_json(EXPERIMENTS / exp / "spec.json")["arm_hashes"][arm]
            p, _ = run.saved("arms", h)
            d = p.merge(f, on="rid").reset_index(drop=True)
            d["fit"] = _apply(d, "p")
            lay = (d.p1_days_since > 21) | (d.p2_days_since > 21)
            ret = (d.p1_retired_recent + d.p2_retired_recent) > 0
            r = {"n": len(d), "share_layoff_rows": float(lay.mean()), "share_retired_rows": float(ret.mean()),
                 "Q1_all": evaluate.paired(d, "fit", "p"),
                 "Q1_layoff_rows": evaluate.paired(d[lay], "fit", "p"),
                 "Q1_retired_rows": evaluate.paired(d[ret], "fit", "p")}
            d["learned"], coefs = _learned(d, "p")
            dl = d[d.learned.notna()]
            r["Q3_learned_vs_p"] = evaluate.paired(dl, "learned", "p")
            r["Q3_fixed_vs_p_same_rows"] = evaluate.paired(dl, "fit", "p")
            r["Q3_last_coefs"] = dict(zip(["logit_p", "layoff_diff", "long_layoff_diff", "retired_diff",
                                           "logit_p_x_layoff", "intercept"], coefs))
            res[f"{sport}:{exp}/{arm}"] = r
        m = d[d.p_mkt.notna()].copy()                               # market rows (same for both models)
        m["mkt_fit"] = _apply(m, "p_mkt")
        res[f"{sport}:market"] = {"n": len(m), "Q2": evaluate.paired(m, "mkt_fit", "p_mkt")}
    write_json(D / "results.json", res)

    def s(c):
        return f"{c['d_logloss']:+.5f} [{c['d_logloss_ci'][0]:+.5f}, {c['d_logloss_ci'][1]:+.5f}] n={c['n']}"
    lines = []
    for k, r in res.items():
        if k.endswith(":market"):
            lines.append(f"{k} Q2 {s(r['Q2'])}")
        elif ":" in k:
            lines.append(f"{k} Q1 all {s(r['Q1_all'])} | layoff {s(r['Q1_layoff_rows'])} | retired "
                         f"{s(r['Q1_retired_rows'])} | Q3 learned {s(r['Q3_learned_vs_p'])} coefs "
                         f"{ {a: round(b, 3) for a, b in r['Q3_last_coefs'].items()} }")
    hurts = [k for k, r in res.items() if ":" in k and not k.endswith(":market") and r["Q1_all"]["d_logloss_ci"][0] > 0]
    helps = [k for k, r in res.items() if ":" in k and not k.endswith(":market") and r["Q1_all"]["d_logloss_ci"][1] < 0]
    write_json(D / "status.json", {"state": "done", "outcome": f"ANALYSIS: fitness layer hurts {len(hurts)}/4, "
                                   f"helps {len(helps)}/4 model checks", "history": []})
    registry.regenerate()
    print("\n".join(lines))


if __name__ == "__main__":
    main()
