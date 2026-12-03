"""Disciplined optimisation on the point-in-time OOS predictions.

Periods (fixed before any experiment was run):
  development  NBA 2024-01..2025-12, tennis 2024-07..2025-12   -> every experiment is scored here
  holdout      2026-01..end of data                            -> scored ONLY for: production, dev-best,
                                                                  nested walk-forward selection
Experiments
  A. model variants (log loss on dev): stats C, residual L2, feature ablations, rolling Platt calibration
  B. strategy grid on the production model family: model {stats,resid} x weight {0,.05,.1,.15,.2,.25,.35,.5}
     x EV threshold {1,2,3,4,5,7,10}% x scenario (NBA open/close) x stale-line test {on (production), off (exp.)}
  C. nested walk-forward selection: each month pick the config with the best cumulative net units over all
     earlier months (>= 50 settled bets, production-compliant configs only), bet it next month.
Everything (including failures / zero-bet configs) goes to reports/optimization_experiments.csv.

  python -m sim.experiments
"""
from __future__ import annotations

import itertools
import json

import numpy as np
import pandas as pd

from shared import metrics
from shared.paths import PROCESSED, REPORTS, ensure
from sim import predict_oos
from sim.strategy import ledger, summarise

HOLDOUT = pd.Timestamp("2026-01-01", tz="UTC")
WEIGHTS = [0, .05, .10, .15, .20, .25, .35, .50]
THRESHOLDS = [.01, .02, .03, .04, .05, .07, .10]
PRODUCTION = {"nba": dict(model="stats", w=.25, thr=.02, stale_test=True),
              "atp": dict(model="resid", w=.35, thr=.02, stale_test=True),
              "wta": dict(model="resid", w=.35, thr=.02, stale_test=True)}
SCENARIOS = {"nba": ["open", "close"], "atp": ["b365"], "wta": ["b365"]}
MIN_BETS_DEV, MIN_BETS_NESTED = 100, 50
SIM = PROCESSED / "sim"


def _t(p):
    t = pd.to_datetime(p.t)
    return t.dt.tz_localize("UTC") if t.dt.tz is None else t


def split(p):
    t = _t(p)
    return p[t < HOLDOUT], p[t >= HOLDOUT]


def ll(p, col, mcol):
    k = p[col].notna() & p[mcol].notna()
    return (round(metrics.log_loss(p.y[k], p[col][k]), 5), round(metrics.brier(p.y[k], p[col][k]), 5), int(k.sum()))


def platt_rolling(p: pd.DataFrame, col="p_stats") -> np.ndarray:
    """Rolling Platt: month M calibrated on all EARLIER OOS predictions (none for the first 3 months)."""
    from sklearn.linear_model import LogisticRegression
    out = p[col].values.copy()
    m = _t(p).dt.strftime("%Y-%m").values
    months = sorted(set(m))
    z = np.log(np.clip(p[col].values, 1e-6, 1 - 1e-6) / (1 - np.clip(p[col].values, 1e-6, 1 - 1e-6)))
    for i, mm in enumerate(months[3:], 3):
        tr, te = np.isin(m, months[:i]), m == mm
        lr = LogisticRegression(C=1e6).fit(z[tr, None], p.y.values[tr].astype(int))
        out[te] = lr.predict_proba(z[te, None])[:, 1]
    return out


# ------------------------------------------------------------------ A. model variants

def model_variants(sport: str) -> list[dict]:
    import nba.features as nf
    import tennis.features as tf
    if sport == "nba":
        base_f, c0 = nf.FEATURES, 1.0
        abl = {"no_form": [f for f in base_f if f != "form_diff"],
               "no_travel": [f for f in base_f if f not in ("travel_diff_1000km", "away_tz_shift")]}
        cs = [0.1, 10.0]
    else:
        base_f, c0 = tf.FEATURES, 0.5
        abl = {"no_markov_psr": [f for f in base_f if f != "logit_p_sr"],
               "no_recency": [f for f in base_f if f not in ("form_diff", "layoff_diff")]}
        cs = [0.1, 2.0]
    specs = [("base", c0, 30.0, base_f)] + [(f"C={c}", c, 30.0, base_f) for c in cs] + \
            [(f"L2={l}", c0, l, base_f) for l in (10.0, 100.0)] + [(k, c0, 30.0, v) for k, v in abl.items()]
    rows, preds = [], {}
    for name, C, l2, feats in specs:
        print(f"[exp] {sport} model variant {name}", flush=True)
        try:
            p = predict_oos.build(sport, C=C, l2=l2, features=feats)
        except Exception as e:  # recorded, never hidden
            rows.append({"sport": sport, "experiment": "model", "variant": name, "status": f"FAILED: {e}"})
            continue
        preds[name] = p
        dev, _ = split(p)
        for sc in SCENARIOS[sport]:
            mcol = f"p_mkt_{sc}"
            for col in ("p_stats", f"p_resid_{sc}", mcol):
                l, b, n = ll(dev, col, mcol)
                rows.append({"sport": sport, "experiment": "model", "variant": name, "scenario": sc,
                             "model": col, "C": C, "l2": l2, "n_features": len(feats), "dev_n": n,
                             "dev_logloss": l, "dev_brier": b, "status": "ok"})
    base = preds["base"]
    base["p_stats_platt"] = platt_rolling(base)
    dev, _ = split(base)
    sc = SCENARIOS[sport][0]
    l, b, n = ll(dev, "p_stats_platt", f"p_mkt_{sc}")
    rows.append({"sport": sport, "experiment": "model", "variant": "base+rolling_platt", "scenario": sc,
                 "model": "p_stats_platt", "C": c0, "l2": 30.0, "dev_n": n, "dev_logloss": l, "dev_brier": b,
                 "status": "ok"})
    return rows, preds


# ------------------------------------------------------------------ B/C. strategy grid + nested selection

def monthly(led: pd.DataFrame) -> pd.DataFrame:
    s = led[(led.status == "SELECTED") & (led.result != "VOID")]
    if s.empty:
        return pd.DataFrame(columns=["month", "bets", "staked", "pnl"])
    return (s.assign(month=s.event_date.str[:7]).groupby("month")
            .agg(bets=("profit_units", "size"), staked=("recommended_units", "sum"), pnl=("profit_units", "sum"))
            .reset_index())


def grid(sport: str, pred: pd.DataFrame) -> tuple[list[dict], pd.DataFrame]:
    dev, _ = split(pred)
    rows, months = [], []
    combos = list(itertools.product(SCENARIOS[sport], ["stats", "resid"], WEIGHTS, THRESHOLDS, [True, False]))
    for sc, model, w, thr, st in combos:
        cid = f"{sport}|{sc}|{model}|w={w}|thr={thr}|stale={'on' if st else 'off'}"
        led = ledger(pred, sport, sc, model, w, thr, st)
        led["month"] = led.event_date.str[:7]
        mm = monthly(led).assign(config=cid)
        months.append(mm)
        d = summarise(led[led.event_date < "2026-01-01"], len(dev), n_boot=500)
        rows.append({"sport": sport, "experiment": "strategy", "variant": cid, "scenario": sc, "model": model,
                     "w": w, "thr": thr, "stale_test": st, "production_compliant": st,
                     **{f"dev_{k}": v for k, v in d.items()},
                     "status": "ok" if d["bets"] else "no bets in dev"})
    return rows, pd.concat(months, ignore_index=True)


def nested(sport: str, months: pd.DataFrame, allowed: set[str], first: str) -> pd.DataFrame:
    """Month-by-month: choose config by cumulative net units in strictly earlier months."""
    allm = sorted(m for m in months.month.unique() if m >= first)
    piv = months.pivot_table(index="month", columns="config", values=["pnl", "staked", "bets"], aggfunc="sum").fillna(0)
    out = []
    for m in allm:
        prior = piv[piv.index < m]
        cum_b, cum_p = prior["bets"].sum(), prior["pnl"].sum()
        ok = [c for c in cum_b.index if c in allowed and cum_b[c] >= MIN_BETS_NESTED]
        pick = max(ok, key=lambda c: cum_p[c]) if ok else None
        row = {"sport": sport, "month": m, "chosen_config": pick or "none (insufficient history)"}
        if pick and m in piv.index:
            row.update(bets=piv.loc[m, ("bets", pick)], staked=piv.loc[m, ("staked", pick)],
                       pnl=piv.loc[m, ("pnl", pick)])
        out.append(row)
    return pd.DataFrame(out).fillna({"bets": 0, "staked": 0, "pnl": 0})


def run(sports=("nba", "atp", "wta")):
    ensure(SIM)
    all_rows, sel = [], {}
    for sport in sports:
        mrows, preds = model_variants(sport)
        all_rows += mrows
        base = preds["base"]
        base.to_pickle(SIM / f"{sport}_pred.pkl")
        srows, months = grid(sport, base)
        months.to_csv(SIM / f"{sport}_grid_monthly.csv", index=False)
        all_rows += srows
        g = pd.DataFrame(srows)
        prod = PRODUCTION[sport]
        prod_ids = {f"{sport}|{sc}|{prod['model']}|w={prod['w']}|thr={prod['thr']}|stale=on" for sc in SCENARIOS[sport]}
        elig = g[g.dev_bets >= MIN_BETS_DEV]
        best = {}
        for fam, sub in (("dev_best_compliant", elig[elig.stale_test]), ("dev_best_experimental", elig)):
            best[fam] = sub.sort_values("dev_roi", ascending=False).variant.iloc[0] if len(sub) else None
        allowed = set(g[g.stale_test].variant)
        first = "2025-01" if sport == "nba" else "2025-01"
        nest = nested(sport, months, allowed, first)
        nest.to_csv(SIM / f"{sport}_nested.csv", index=False)
        sel[sport] = {"production": sorted(prod_ids), **best}
        # model variant: dev-best by log loss
        mv = pd.DataFrame([r for r in mrows if r.get("status") == "ok"])
        sel[sport]["dev_best_model_variant"] = mv.sort_values("dev_logloss").iloc[0][["variant", "model"]].tolist()
    pd.DataFrame(all_rows).to_csv(ensure(REPORTS) / "optimization_experiments.csv", index=False)
    (SIM / "selected_configs.json").write_text(json.dumps(sel, indent=1, default=str))
    print(json.dumps(sel, indent=1, default=str))
    return sel


if __name__ == "__main__":
    run()
