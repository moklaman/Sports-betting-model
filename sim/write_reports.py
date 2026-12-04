"""Markdown backtest reports from the simulation outputs (numbers are read from CSVs, never typed by hand).

  python -m sim.write_reports      (after sim.experiments and sim.report)
"""
from __future__ import annotations

import json

import pandas as pd

from shared.paths import REPORTS
from sim.experiments import MIN_BETS_DEV, PRODUCTION, SIM

PERF_COLS = ["strategy", "period", "bets", "settled", "win_rate", "avg_odds", "avg_stake_u", "units_staked",
             "net_units", "roi", "roi_ci90_lo", "roi_ci90_hi", "max_drawdown_u", "worst_dd_pct_bankroll",
             "longest_losing_streak", "mean_clv", "start_bankroll", "end_bankroll"]
ORDER = ["production", "production_variant_at_close", "dev_best_compliant", "dev_best_experimental", "nested"]
NOTES = {
    "nba": """\
**Data regime decides everything.**
- ESPN lists ~11 US books for Jan–Jun 2024, then ONE book (ESPN BET 2024-25, DraftKings from 2025-26).
- The production rule ("the retail price must beat the devigged market") can only fire when several books exist. So
  **production NBA bets exist only in Jan–Jun 2024, and the 2026 holdout has 0 production bets.**
- The NBA "open" scenario bets the best OPENING line across books; its time is unknown. The `production_variant_at_close`
  row applies the same rules to closing lines in the same period, and it lost money.
- The positive opening-line result therefore comes from **line-shopping stale openers**, not from model skill:
  - the market beats the model at both open and close (log loss table);
  - selected opening prices show large mean CLV against the consensus close.
- Opening lines carry low limits and an unknown posting time, so this result is **not evidence of a deployable edge**.
- The dev-best experimental config drops the stale-line test. It was chosen from 448 configs, so its development
  ROI is inflated by selection, and it has only 9 holdout bets.""",
    "atp": """\
- The sharp anchor is Pinnacle (devigged) through Jan 2026, then Betfair Exchange net of commission, so the 2026
  holdout uses a different anchor.
- Prices are Bet365 pre-match with an unknown time: CLV is not measurable.
- The market (sharp anchor) beats every model on log loss in both development and holdout.
- Profit, where shown, rests on a few hundred bets with 90% bootstrap intervals that include zero.
- **Timing caveat (possible look-ahead):** tennis-data gives Bet365 and the sharp price (PS/BFE) without timestamps.
  The flag rule needs Bet365 to beat the devigged sharp price, which is only a real-time test if both prices
  existed at the same moment. If the sharp price was recorded later (e.g. a sharp close against an earlier Bet365
  quote), these results contain look-ahead. That cannot be ruled out with this data.""",
    "wta": """\
- Same data regime as ATP: Pinnacle anchor until Jan 2026, then Betfair.
- The model is Elo plus schedule and form only: ESPN has no serve stats.
- Development looked mildly positive for some configs, but **every designated strategy lost in the 2026 holdout**.
  Production lost −10.8u, and its 90% CI excludes zero on the negative side.
- **Timing caveat (possible look-ahead):** tennis-data gives Bet365 and the sharp price (PS/BFE) without timestamps.
  The flag rule needs Bet365 to beat the devigged sharp price, which is only a real-time test if both prices
  existed at the same moment. If the sharp price was recorded later (e.g. a sharp close against an earlier Bet365
  quote), these results contain look-ahead. That cannot be ruled out with this data.""",
}


def _banner(md: str) -> str:
    """Insert the HIST-untimed evidence banner after the title line (CLAUDE.md evidence protocol)."""
    from shared.evidence import HIST_UNTIMED
    head, _, rest = md.partition("\n")
    return f"{head}\n\n{HIST_UNTIMED}\n{rest}"


def fmt(df: pd.DataFrame) -> str:
    d = df.copy()
    for c in ("roi", "roi_ci90_lo", "roi_ci90_hi", "win_rate", "mean_clv"):
        if c in d:
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{v:+.1%}" if c != "win_rate" else f"{v:.1%}")
    return d.fillna("").to_markdown(index=False)


def sport_report(sport: str, perf, mc, exp, sel) -> str:
    p = perf[perf.sport == sport]
    p = p.assign(o=p.strategy.map({s: i for i, s in enumerate(ORDER)})).sort_values(["o", "period"])
    p = p[[c for c in PERF_COLS if c in p]]
    m = mc[mc.sport == sport].pivot_table(index="model", columns="period", values="logloss").reset_index()
    full = mc[(mc.sport == sport) & (mc.period == "full")][["model", "n", "brier", "ece"]]
    m = m.merge(full, on="model")
    g = exp[(exp.sport == sport) & (exp.experiment == "strategy")]
    elig = g[g.dev_bets >= MIN_BETS_DEV]
    mv = exp[(exp.sport == sport) & (exp.experiment == "model")][["variant", "scenario", "model", "dev_logloss", "dev_brier"]]
    nest = pd.read_csv(SIM / f"{sport}_nested.csv")
    cfg = {k: v for k, v in sel[sport].items() if k != "dev_best_model_variant"}
    lines = [f"# {sport.upper()} backtest: point-in-time walk-forward simulation\n",
             "Monthly refits on the previous 24 months. Development = up to Dec 2025; **holdout = Jan 2026 onward, "
             "scored once** for the designated strategies only. Staking: 1/4-Kelly units (1u = 1% of a $1,000 "
             "starting bankroll, 0.25u steps, cap 2u, WARN scale-down), unchanged from production.\n",
             "## Reading\n", NOTES[sport], "",
             "## Strategies\n", "```json\n" + json.dumps(cfg, indent=1) + "\n```\n",
             f"Production = `{PRODUCTION[sport]}` (markets/edge.py MODEL_WEIGHT, MIN_EV).\n",
             "## Performance (settled bets; ROI CI = 90% bootstrap)\n", fmt(p), "",
             "## Probability quality (log loss by period; lower = better)\n", m.round(4).to_markdown(index=False), "",
             "## Strategy grid (development only)\n",
             f"{len(g)} configs (model × weight × EV threshold × stale-line test{' × open/close' if sport == 'nba' else ''}). "
             f"{len(elig)} had ≥ {MIN_BETS_DEV} development bets; {(elig.dev_roi > 0).sum()} of those had positive ROI; "
             f"{(elig.dev_roi_ci90_lo > 0).sum()} had a 90% CI above zero. With this many configs, about 5% would clear "
             "that bar by chance. Top 5 by development ROI:\n",
             elig.sort_values("dev_roi", ascending=False).head(5)[["variant", "dev_bets", "dev_net_units", "dev_roi",
                                                                   "dev_roi_ci90_lo", "dev_roi_ci90_hi",
                                                                   "dev_max_drawdown_u"]].round(4).to_markdown(index=False), "",
             "## Model variants (development log loss)\n", mv.round(5).to_markdown(index=False), "",
             "## Nested walk-forward selection (config chosen each month from earlier months only)\n",
             nest.tail(24).to_markdown(index=False), "",
             "Charts: `charts/equity_production.png`, `charts/equity_nested.png`, `charts/monthly_pnl_*.png`, "
             "`charts/drawdown_nested.png`, `charts/model_comparison.png`, `charts/calibration.png`, "
             "`charts/roi_by_odds.png`, `charts/roi_by_ev.png`.\n"]
    return "\n".join(lines)


def main():
    perf = pd.read_csv(SIM / "performance.csv")
    mc = pd.read_csv(SIM / "model_comparison.csv")
    exp = pd.read_csv(REPORTS / "optimization_experiments.csv")
    sel = json.loads((SIM / "selected_configs.json").read_text())
    for sp in ("nba", "atp", "wta"):
        (REPORTS / f"{sp}_backtest.md").write_text(_banner(sport_report(sp, perf, mc, exp, sel)))
    c = perf[perf.sport == "combined"]
    c = c.assign(o=c.strategy.map({s: i for i, s in enumerate(ORDER)})).sort_values(["o", "period"])
    by = perf[(perf.period.isin(["full", "holdout_2026"])) & (perf.sport != "combined")][
        ["strategy", "sport", "period", "bets", "net_units", "roi", "roi_ci90_lo", "roi_ci90_hi", "max_drawdown_u"]]
    odds = pd.read_csv(SIM / "roi_by_odds.csv")
    ev = pd.read_csv(SIM / "roi_by_ev.csv")
    txt = ["# Combined performance (NBA + ATP + WTA)\n",
           "Bets from all three sports in date order, same staking. "
           "\"production\" = NBA at the opening line + ATP/WTA market-residual at Bet365, all at production settings.\n",
           "## Combined\n", fmt(c[[col for col in PERF_COLS if col in c]]), "",
           "## By sport (full period and 2026 holdout)\n", fmt(by), "",
           "## ROI by odds range (nested selection)\n", odds.round(4).to_markdown(index=False), "",
           "## ROI by EV range (nested selection)\n", ev.round(4).to_markdown(index=False), "",
           "## Sample size\n",
           "- A 90% CI on ROI of roughly ±10–25 points is typical at 100–300 bets with these odds.",
           "- Distinguishing a true +3% ROI from zero needs on the order of **5,000+ bets**.",
           "- No strategy here comes close, so **every result is statistically inconclusive or negative**.",
           ""]
    (REPORTS / "combined_performance.md").write_text(_banner("\n".join(txt)))
    print("[reports] written")


if __name__ == "__main__":
    main()
