"""Ledgers, performance tables, charts and markdown reports from the historical simulation.

Run after `python -m sim.experiments`:   python -m sim.report
Writes reports/historical_*.csv, reports/{nba,atp,wta}_backtest.md, reports/combined_performance.md,
reports/charts/*.png. Strategies: production | dev_best_compliant | dev_best_experimental | nested.
"""
from __future__ import annotations

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from markets import staking  # noqa: E402
from shared import metrics  # noqa: E402
from shared.paths import REPORTS, ensure  # noqa: E402
from sim.experiments import HOLDOUT, SCENARIOS, SIM, split  # noqa: E402
from sim.strategy import ledger, summarise  # noqa: E402

SPORTS = ("nba", "atp", "wta")
HOLD = HOLDOUT.strftime("%Y-%m-%d")
CH = REPORTS / "charts"
# reference categorical palette (dataviz skill, light mode), fixed order
C = {"nba": "#257de0", "atp": "#f47230", "wta": "#00b894", "combined": "#6a4ce2"}
SER = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": .6,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                     "figure.dpi": 150, "savefig.bbox": "tight"})


def parse(cid: str) -> dict:
    s, sc, m, w, thr, st = cid.split("|")
    return dict(sport=s, scenario=sc, model=m, w=float(w[2:]), thr=float(thr[4:]), stale_test=st.endswith("on"))


def strategy_ledgers(sport, pred, sel):
    mv = f"{sport}-oos-{pd.Timestamp.today():%Y%m%d}"
    out = []
    for name in ("production", "dev_best_compliant", "dev_best_experimental"):
        ids = sel[name] if isinstance(sel[name], list) else [sel[name]]
        for cid in [i for i in ids if i]:
            c = parse(cid)
            L = ledger(pred, sport, c["scenario"], c["model"], c["w"], c["thr"], c["stale_test"],
                       model_version=f"{mv}|{c['model']}")
            # NBA production decides at the opening line (the close is a variant: no CLV, later information)
            strat = name if not (name == "production" and sport == "nba" and c["scenario"] == "close") \
                else "production_variant_at_close"
            out.append(L.assign(strategy=strat, config=cid))
    nest = pd.read_csv(SIM / f"{sport}_nested.csv")
    parts = []
    for cid, g in nest[~nest.chosen_config.str.startswith("none")].groupby("chosen_config"):
        c = parse(cid)
        L = ledger(pred, sport, c["scenario"], c["model"], c["w"], c["thr"], c["stale_test"], model_version=mv)
        parts.append(L[L.event_date.str[:7].isin(g.month)].assign(strategy="nested", config=cid))
    if parts:
        out.append(pd.concat(parts))
    return pd.concat(out, ignore_index=True)


def perf_rows(L, label):
    rows = []
    for (strat, sport), g in L.groupby(["strategy", "sport"]):
        for per, x in (("development", g[g.event_date < HOLD]), ("holdout_2026", g[g.event_date >= HOLD]),
                       ("full", g)):
            rows.append({"strategy": strat, "sport": sport, "period": per, **summarise(x, n_boot=2000)})
    return rows


def bankroll(s: dict, cfg) -> dict:
    unit = cfg.bankroll * cfg.unit_size_pct / 100   # flat units sized on the starting bankroll
    net = s.get("net_units", 0) or 0
    dd = s.get("max_drawdown_u", 0) or 0
    return {"start_bankroll": cfg.bankroll, "end_bankroll": round(cfg.bankroll + net * unit, 2),
            "worst_dd_pct_bankroll": round(-dd * cfg.unit_size_pct, 2)}


# ------------------------------------------------------------------ charts

def _save(fig, name):
    fig.savefig(ensure(CH) / name)
    plt.close(fig)
    return f"charts/{name}"


def chart_equity(sel_bets, strat, title, name):
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for i, sp in enumerate(SPORTS):
        b = sel_bets[(sel_bets.strategy.str.startswith(strat)) & (sel_bets.sport == sp)].sort_values("event_date")
        b = b[b.result != "VOID"]
        if b.empty:
            continue
        x = pd.to_datetime(b.event_date)
        y = b.profit_units.cumsum()
        ax.plot(x, y, color=SER[i], lw=2, label=sp.upper())
        ax.annotate(f"{sp.upper()} {y.iloc[-1]:+.1f}u", (x.iloc[-1], y.iloc[-1]), xytext=(4, 0),
                    textcoords="offset points", color=INK, fontsize=8, va="center")
    ax.axhline(0, color=INK2, lw=.8)
    ax.axvline(HOLDOUT.tz_localize(None), color=INK2, lw=.8, ls="--")
    ax.text(HOLDOUT.tz_localize(None), ax.get_ylim()[1], " holdout", color=INK2, fontsize=8, va="top")
    ax.set_title(title, loc="left", color=INK, fontsize=10)
    ax.set_ylabel("cumulative units")
    ax.legend(loc="upper left", ncol=3)
    return _save(fig, name)


def chart_monthly(mon, strat, name):
    fig, axes = plt.subplots(3, 1, figsize=(8, 6), sharex=True)
    for ax, sp, col in zip(axes, SPORTS, SER):
        m = mon[(mon.strategy.str.startswith(strat)) & (mon.sport == sp)]
        m = m.groupby("month").pnl.sum()
        if not m.empty:
            x = pd.to_datetime(m.index)
            ax.bar(x, m.values, width=22, color=np.where(m.values >= 0, col, "#9c9c9c"))
        ax.axhline(0, color=INK2, lw=.8)
        ax.set_title(f"{sp.upper()} monthly P&L (units) - grey = losing month", loc="left", color=INK, fontsize=9)
    return _save(fig, name)


def chart_drawdown(sel_bets, strat, name):
    fig, ax = plt.subplots(figsize=(8, 3))
    for i, sp in enumerate(SPORTS):
        b = sel_bets[(sel_bets.strategy.str.startswith(strat)) & (sel_bets.sport == sp) & (sel_bets.result != "VOID")]
        b = b.sort_values("event_date")
        if b.empty:
            continue
        cum = b.profit_units.cumsum()
        ax.plot(pd.to_datetime(b.event_date), cum - cum.cummax().clip(lower=0), color=SER[i], lw=2, label=sp.upper())
    ax.set_title(f"Drawdown from peak (units), {strat}", loc="left", color=INK, fontsize=10)
    ax.legend(loc="lower left", ncol=3)
    return _save(fig, name)


def chart_models(mc, name):
    fig, axes = plt.subplots(1, 3, figsize=(9, 3), sharey=False)
    for ax, sp in zip(axes, SPORTS):
        x = mc[mc.sport == sp]
        ax.barh(x.model, x.logloss, color=[C[sp] if "market" in m else "#9c9c9c" for m in x.model], height=.55)
        for yy, v in enumerate(x.logloss):
            ax.text(v, yy, f" {v:.4f}", va="center", fontsize=8, color=INK)
        ax.set_xlim(x.logloss.min() - .01, x.logloss.max() + .012)
        ax.set_title(f"{sp.upper()} log loss (lower = better)", loc="left", fontsize=9, color=INK)
        ax.invert_yaxis()
    fig.tight_layout()
    return _save(fig, name)


def chart_calibration(preds, name):
    fig, axes = plt.subplots(1, 3, figsize=(9, 3.2))
    for ax, sp in zip(axes, SPORTS):
        p = preds[sp]
        sc = SCENARIOS[sp][-1]
        k = p[f"p_mkt_{sc}"].notna()
        for i, (col, lab) in enumerate((("p_stats", "stats"), (f"p_resid_{sc}", "residual"), (f"p_mkt_{sc}", "market"))):
            r = metrics.reliability_table(p.y[k], p[col][k])
            r = r[r.n >= 30]
            ax.plot(r.mean_pred, r.observed, marker="o", ms=4, lw=2, color=SER[i], label=lab)
        ax.plot([0, 1], [0, 1], color=INK2, lw=.8, ls="--")
        ax.set_title(f"{sp.upper()} reliability ({sc})", loc="left", fontsize=9, color=INK)
        ax.set_xlabel("predicted")
    axes[0].set_ylabel("observed")
    axes[0].legend(loc="upper left")
    fig.tight_layout()
    return _save(fig, name)


def roi_by(sel_bets, col, bins, labels, strat):
    b = sel_bets[(sel_bets.strategy.str.startswith(strat)) & (sel_bets.result != "VOID")].copy()
    b["bucket"] = pd.cut(b[col], bins, labels=labels)
    t = b.groupby(["sport", "bucket"], observed=True).agg(bets=("profit_units", "size"),
                                                          staked=("recommended_units", "sum"),
                                                          pnl=("profit_units", "sum")).reset_index()
    t["roi"] = t.pnl / t.staked
    return t


def chart_roi(t, title, name):
    fig, ax = plt.subplots(figsize=(8, 3))
    buckets = list(dict.fromkeys(t.bucket.astype(str)))
    xs = np.arange(len(buckets))
    for i, sp in enumerate(SPORTS):
        x = t[t.sport == sp].set_index(t[t.sport == sp].bucket.astype(str)).reindex(buckets)
        ax.bar(xs + (i - 1) * .26, x.roi.fillna(0) * 100, width=.24, color=SER[i], label=sp.upper())
    ax.set_xticks(xs, buckets)
    ax.axhline(0, color=INK2, lw=.8)
    ax.set_ylabel("ROI %")
    ax.set_title(title, loc="left", color=INK, fontsize=10)
    ax.legend(ncol=3)
    return _save(fig, name)


# ------------------------------------------------------------------ main

def main():
    cfg = staking.load_config()
    sel = json.loads((SIM / "selected_configs.json").read_text())
    preds = {sp: pd.read_pickle(SIM / f"{sp}_pred.pkl") for sp in SPORTS}
    L = pd.concat([strategy_ledgers(sp, preds[sp], sel[sp]) for sp in SPORTS], ignore_index=True)
    selb = L[L.status == "SELECTED"].sort_values(["strategy", "event_date"]).copy()
    selb["cumulative_units"] = selb.groupby(["strategy", "sport"]).profit_units.cumsum()
    cols_first = ["strategy", "config", "event_date", "sport", "competition", "event_id", "teams_or_players",
                  "selection", "model_probability", "market_probability_devigged", "blend_probability",
                  "available_odds", "bookmaker", "sharp_benchmark", "expected_value", "edge_bps",
                  "recommended_units", "result", "profit_units", "cumulative_units", "audit_status",
                  "audit_reasons", "rejection_reason", "clv_pct", "odds_source", "odds_timestamp", "price_type",
                  "model_version"]
    selb[cols_first + [c for c in selb.columns if c not in cols_first]].to_csv(REPORTS / "historical_selected_bets.csv", index=False)
    prod = L[L.strategy.str.startswith("production")]
    rej = prod[(prod.status == "REJECTED") & (prod.expected_value > 0)]
    rej.to_csv(REPORTS / "historical_rejected_signals.csv", index=False)
    prod.to_csv(REPORTS / "historical_all_predictions.csv", index=False)

    s = selb[selb.result != "VOID"]
    daily = s.groupby(["strategy", "sport", "event_date"]).agg(bets=("profit_units", "size"),
                                                               staked=("recommended_units", "sum"),
                                                               pnl=("profit_units", "sum")).reset_index()
    daily["cumulative_units"] = daily.groupby(["strategy", "sport"]).pnl.cumsum()
    comb = s.assign(sport="combined").groupby(["strategy", "sport", "event_date"]).agg(
        bets=("profit_units", "size"), staked=("recommended_units", "sum"), pnl=("profit_units", "sum")).reset_index()
    comb["cumulative_units"] = comb.groupby("strategy").pnl.cumsum()
    pd.concat([daily, comb]).to_csv(REPORTS / "historical_daily_performance.csv", index=False)
    mon = pd.concat([daily, comb]).assign(month=lambda d: d.event_date.str[:7]).groupby(
        ["strategy", "sport", "month"]).agg(bets=("bets", "sum"), staked=("staked", "sum"), pnl=("pnl", "sum")).reset_index()
    mon["roi"] = mon.pnl / mon.staked
    mon.to_csv(REPORTS / "historical_monthly_performance.csv", index=False)

    perf = pd.DataFrame(perf_rows(L, "") + perf_rows(L.assign(sport="combined"), ""))
    perf = pd.concat([perf, perf.apply(lambda r: pd.Series(bankroll(r, cfg)), axis=1)], axis=1)
    perf.to_csv(SIM / "performance.csv", index=False)

    # model comparison (full OOS + dev/holdout split)
    mc = []
    for sp in SPORTS:
        p = preds[sp]
        for sc in SCENARIOS[sp]:
            k = p[f"p_mkt_{sc}"].notna()
            for col, lab in (("p_stats", "stats"), (f"p_resid_{sc}", f"residual ({sc})"), (f"p_mkt_{sc}", f"market ({sc})")):
                if lab == "stats" and sc != SCENARIOS[sp][0]:
                    continue
                for per, x in (("full", p[k]), ("development", split(p[k])[0]), ("holdout_2026", split(p[k])[1])):
                    if len(x):
                        mc.append({"sport": sp, "model": lab, "period": per, "n": len(x),
                                   "logloss": round(metrics.log_loss(x.y, x[col]), 4),
                                   "brier": round(metrics.brier(x.y, x[col]), 4),
                                   "ece": round(metrics.ece(x.y, x[col]), 4)})
    mc = pd.DataFrame(mc)
    mc.to_csv(SIM / "model_comparison.csv", index=False)

    charts = {
        "equity_prod": chart_equity(selb[selb.strategy == "production"], "production", "Cumulative units, production rules", "equity_production.png"),
        "equity_nested": chart_equity(selb, "nested", "Cumulative units, nested walk-forward selection", "equity_nested.png"),
        "equity_exp": chart_equity(selb, "dev_best_experimental", "Cumulative units, dev-best experimental config",
                                   "equity_dev_best_experimental.png"),
        "monthly": chart_monthly(mon, "nested", "monthly_pnl_nested.png"),
        "monthly_prod": chart_monthly(mon[mon.strategy == "production"], "production", "monthly_pnl_production.png"),
        "dd": chart_drawdown(selb, "nested", "drawdown_nested.png"),
        "models": chart_models(mc[mc.period == "full"], "model_comparison.png"),
        "calib": chart_calibration(preds, "calibration.png"),
    }
    t_odds = roi_by(selb, "available_odds", [1, 1.5, 2, 2.5, 3.5, 100], ["<1.5", "1.5-2", "2-2.5", "2.5-3.5", "3.5+"], "nested")
    t_ev = roi_by(selb, "expected_value", [0, .02, .04, .07, .10, 10], ["0-2%", "2-4%", "4-7%", "7-10%", "10%+"], "nested")
    charts["roi_odds"] = chart_roi(t_odds, "ROI by odds range (nested selection)", "roi_by_odds.png")
    charts["roi_ev"] = chart_roi(t_ev, "ROI by EV range (nested selection)", "roi_by_ev.png")
    t_odds.to_csv(SIM / "roi_by_odds.csv", index=False)
    t_ev.to_csv(SIM / "roi_by_ev.csv", index=False)
    print(perf[perf.period != "development"][["strategy", "sport", "period", "bets", "net_units", "roi",
                                              "roi_ci90_lo", "roi_ci90_hi", "max_drawdown_u"]].to_string())
    print(json.dumps(charts))


if __name__ == "__main__":
    main()
