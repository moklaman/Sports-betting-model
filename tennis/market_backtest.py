"""Market-residual walk-forward backtest for tennis (ATP/WTA) on tennis-data.co.uk odds, 2024-2026.

Monthly folds from TEST_START: train on the previous WINDOW_DAYS (24 months) with optional exponential recency weights
(shared.recency.TRAIN_HALF_LIFE; off by default), predict the month. Models, all scored out-of-sample on matches with a Pinnacle close:
  p_market  Shin-devigged Pinnacle close (the bar to beat)
  p_stats   stats logistic (tennis.features.FEATURES), 24-month window + recency weights
  p_blend   production blend  sigmoid(0.35*logit p_stats + 0.65*logit p_market)  (markets/edge.py)
  p_resid   market-residual model (markets/residual.py) on the same features, anchored on p_market

Bet simulation (paper, per side): taken price = Bet365 (tennis-data has no opening line and no time stamps).
Bet if  p_model*price - 1 >= MIN_EV  AND  price beats the Pinnacle fair close  AND  p_stats agrees in direction.
Stake = markets/staking units from 1/4-Kelly. Settlement: walkover void; retirement void unless >= 1 set
completed (Bet365 rule), else stands for the listed winner.
CLV % = price * p_close - 1. CAVEAT: Bet365 here is collected near the close, so CLV is positive by
construction for every bet passing the stale-line test. Net units is the real test; CLV becomes informative
only once live snapshots give true early prices (markets/clv.py).

  python -m tennis.market_backtest --tour atp
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from markets import residual, staking
from markets.devig import devig
from markets.edge import EXCHANGE_COMMISSION, KELLY_FRACTION, MIN_EV, MIN_EXCHANGE_PRICE, MODEL_WEIGHT, kelly
from shared import backtest as bt
from shared import leakage, metrics
from shared.paths import EXTERNAL, PROCESSED, REPORTS, ensure
from shared.recency import TRAIN_HALF_LIFE, WINDOW_DAYS, decay_weights
from .backtest import EVAL_LEVELS
from .features import FEATURES, POST_MATCH, build_features

TEST_START = "2024-07-01"
L2 = 30.0


def shin_pair(o1, o2):
    out = np.full((len(o1), 2), np.nan)
    for i, (a, b) in enumerate(zip(o1, o2)):
        if a == a and b == b and a > 1 and b > 1 and -0.02 <= 1 / a + 1 / b - 1 <= 0.15:
            out[i] = devig([a, b], "shin")
    return out


def load(tour: str) -> pd.DataFrame:
    raw = pd.read_csv(PROCESSED / "tennis" / f"{tour}_matches.csv", parse_dates=["tourney_date", "est_date"],
                      low_memory=False)
    feats = build_features(raw)
    leakage.assert_sorted_by_time(feats, ["order_key"])
    leakage.assert_no_forbidden_features(FEATURES, POST_MATCH)
    o = pd.read_csv(EXTERNAL / "odds" / f"tennis_{tour}.csv")
    for c in [c for c in o if c.endswith(("_p1", "_p2"))]:
        o[c] = pd.to_numeric(o[c], errors="coerce")
    d = feats[(feats.outcome_type != "walkover") & feats.tourney_level.astype(str).isin(EVAL_LEVELS)].copy()
    d = d.merge(o, left_on="match_key", right_on="event_key", how="left")
    # tennis-data has no time stamps: PS/B365 are pre-start closing prices by construction, stamped only with the
    # local match DATE (ESPN est_date is the UTC date -> +-1 day). The enforceable guard is the join itself:
    # the odds row must belong to this match (same players, |date gap| <= tolerance) - stop the run otherwise.
    k = d.event_key.notna()
    if (d.loc[k, "date_gap_days"].abs() > 5).any() or (d.loc[k, "p1_id_check"] != d.loc[k, "p1_id"]).any():
        raise leakage.LeakageError("tennis-data join: odds row attached to the wrong match/date")
    # Sharp anchor = Pinnacle close (Shin); else Betfair Exchange net of commission (Shin) - same order as live.
    # tennis-data stopped carrying Pinnacle after Jan 2026, so 2026 is Betfair-anchored.
    ps = shin_pair(d.ps_p1.values, d.ps_p2.values)[:, 0]
    c = EXCHANGE_COMMISSION["betfair_ex_eu"]
    bfe = shin_pair(1 + (d.bfe_p1.values - 1) * (1 - c), 1 + (d.bfe_p2.values - 1) * (1 - c))[:, 0]
    bfe_ok = (d.bfe_p1 > MIN_EXCHANGE_PRICE) & (d.bfe_p2 > MIN_EXCHANGE_PRICE)
    d["p_market"] = np.where(~np.isnan(ps), ps, np.where(bfe_ok, bfe, np.nan))
    d["anchor"] = np.where(~np.isnan(ps), "pinnacle", np.where(bfe_ok & ~np.isnan(bfe), "betfair", "none"))
    d["close_p1"] = np.where(d.anchor == "pinnacle", d.ps_p1, d.bfe_p1)
    d["close_p2"] = np.where(d.anchor == "pinnacle", d.ps_p2, d.bfe_p2)
    d["t"] = pd.to_datetime(d.est_date).dt.tz_localize("UTC")
    return d.sort_values("order_key").reset_index(drop=True)


def run(tour: str = "atp", test_start: str = TEST_START, test_end: str | None = None,
        half_life: float | None = TRAIN_HALF_LIFE["tennis"], window_days: int | None = WINDOW_DAYS, write: bool = True) -> dict:
    d = load(tour)
    test_end = test_end or (d.t.max() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    coefs = {}

    def fit_predict(train, test, cutoff):
        tr = train[train.outcome_type == "completed"]
        leakage.assert_walk_forward(tr.order_key, test.order_key, f"{tour} {cutoff:%Y-%m}")
        w = decay_weights(tr.t, cutoff, half_life)
        stats = bt.fit_logistic(tr[FEATURES].fillna(0), tr.y.astype(int), C=0.5, sample_weight=w)
        trm = tr[tr.p_market.notna()]
        wm = decay_weights(trm.t, cutoff, half_life)
        res = residual.fit(trm[FEATURES].values, trm.p_market.values, trm.y.values, FEATURES, wm, l2=L2)
        coefs[cutoff.strftime("%Y-%m")] = res.coefficients()
        p_stats = stats.predict_proba(test[FEATURES].fillna(0).values)[:, 1]
        pm = test.p_market.values
        p_res = np.where(np.isnan(pm), np.nan, res.predict(test[FEATURES].values, np.nan_to_num(pm, nan=0.5)))
        return {"p_stats": p_stats, "p_resid": p_res}

    pred = bt.walk_forward_rolling(d, "t", test_start, test_end, fit_predict, "MS", window_days)
    w = MODEL_WEIGHT["tennis"]
    pred["p_blend"] = residual.sigmoid(w * residual.logit(pred.p_stats) + (1 - w) * residual.logit(pred.p_market))
    scored = pred[pred.p_market.notna()].copy()
    scored["y"] = scored.y.astype(int)
    models = ["p_market", "p_stats", "p_blend", "p_resid"]
    summary = pd.concat([bt.summarise(scored, "y", models, by="year"),
                         bt.summarise(scored, "y", models, by="anchor").assign(segment=lambda x: "anchor=" + x.segment),
                         bt.summarise(scored[scored.outcome_type == "completed"], "y", models)
                         .assign(segment="completed only")], ignore_index=True)

    bets = {m: simulate(scored, m) for m in ("p_resid", "p_blend", "p_stats")}
    bet_summary = pd.DataFrame([summarise_bets(b, m) for m, b in bets.items()])
    info = {"tour": tour, "n_test_with_odds": int(len(scored)), "test_window": f"{test_start} -> {test_end}",
            "train_window_days": window_days, "half_life_days": half_life, "residual_l2": L2,
            "residual_coefs_last_fold": coefs[max(coefs)] if coefs else {},
            "b_mkt_by_fold": {k: v["b_mkt"] for k, v in coefs.items()}}
    if write:
        write_report(tour, summary, bet_summary, bets["p_resid"], scored, info)
    return {"summary": summary, "bets": bets, "bet_summary": bet_summary, "pred": scored, "info": info}


def simulate(df: pd.DataFrame, model: str, min_ev: float = MIN_EV) -> pd.DataFrame:
    cfg = staking.load_config()
    rows = []
    for r in df.itertuples(index=False):
        pm = getattr(r, model)
        if pm != pm:
            continue
        for side, p, price, p_close, ps_price, p_st in (
                (r.p1_name, pm, r.b365_p1, r.p_market, r.close_p1, r.p_stats),
                (r.p2_name, 1 - pm, r.b365_p2, 1 - r.p_market, r.close_p2, 1 - r.p_stats)):
            if not (price == price and price > 1):
                continue
            ev = p * price - 1
            if ev < min_ev or p_close * price <= 1 or p_st < 1 / price:
                continue
            k = kelly(p, price, KELLY_FRACTION)
            units, stake, _ = staking.units_for(k, "PASS", "", cfg)
            if units <= 0:
                continue
            won = (r.y == 1) == (side == r.p1_name)
            void = r.outcome_type == "walkover" or (r.outcome_type in ("retired", "default") and r.sets_completed < 1)
            net = 0.0 if void else (units * (price - 1) if won else -units)
            rows.append({"date": pd.Timestamp(r.est_date).date(), "tournament": r.tourney_name, "round": r.round,
                         "match": f"{r.p1_name} v {r.p2_name}", "pick": side,
                         "taken_odds_b365": price, "model_prob": round(p, 4), "close_odds": ps_price, "close_src": r.anchor,
                         "fair_close_prob": round(p_close, 4), "result": "VOID" if void else ("W" if won else "L"),
                         "clv_pct": round(price * p_close - 1, 4), "ev_pct": round(ev, 4),
                         "units": units, "net_units": round(net, 3), "outcome_type": r.outcome_type})
    return pd.DataFrame(rows)


def summarise_bets(b: pd.DataFrame, model: str, n_boot: int = 2000, seed: int = 7) -> dict:
    if b.empty:
        return {"model": model, "bets": 0}
    s = b[b.result != "VOID"]
    roi = s.net_units.sum() / s.units.sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), (n_boot, len(s)))
    boots = s.net_units.values[idx].sum(1) / s.units.values[idx].sum(1)
    return {"model": model, "bets": len(b), "settled": len(s), "units_staked": round(s.units.sum(), 2),
            "net_units": round(s.net_units.sum(), 2), "roi": round(roi, 4),
            "roi_ci90": f"[{np.quantile(boots, .05):.3f}, {np.quantile(boots, .95):.3f}]",
            "mean_clv": round(s.clv_pct.mean(), 4), "beat_close": round((s.clv_pct > 0).mean(), 3),
            "win_rate": round((s.result == "W").mean(), 3), "avg_odds": round(s.taken_odds_b365.mean(), 2)}


def write_report(tour, summary, bet_summary, bets, scored, info):
    out = ensure(REPORTS / f"tennis_{tour}")
    stamp = pd.Timestamp.now(tz="UTC").strftime("%Y%m%dT%H%M%SZ")
    bets.to_csv(out / f"market_audit_{stamp}.csv", index=False)
    rel = metrics.reliability_table(scored.y, scored.p_resid)
    audit_cols = ["date", "match", "pick", "taken_odds_b365", "model_prob", "close_odds", "close_src", "fair_close_prob",
                  "result", "clv_pct", "units", "net_units"]
    from shared.evidence import HIST_UNTIMED
    md = [f"# {tour.upper()} market-residual backtest ({stamp})", "", HIST_UNTIMED, "",
          "Taken odds = Bet365 (proxy; tennis-data has no opening line). Close = Pinnacle (Shin devig), else Betfair "
          "Exchange net of 5% commission (Shin) - tennis-data has no Pinnacle after Jan 2026. "
          "CLV is near-mechanical here (both prices are near-close) - judge by net units.", "",
          "## Probability scores (OOS, matches with a sharp close)", "",
          summary.to_markdown(index=False, floatfmt=".4f"), "",
          "## Paper betting (1/4-Kelly -> units, 1u = 1% bankroll, cap 2u)", "",
          bet_summary.to_markdown(index=False), "",
          "## Audit table: Taken odds -> Model prob -> Close odds -> Result -> CLV & net units (last 25 bets, p_resid)", "",
          bets[audit_cols].tail(25).to_markdown(index=False, floatfmt=".3f") if not bets.empty else "(no bets)", "",
          f"Full table: `market_audit_{stamp}.csv`", "",
          "## Reliability (p_resid)", "", rel.to_markdown(index=False, floatfmt=".3f"), "",
          "## Run details", "", "```json", json.dumps(info, indent=1, default=str), "```"]
    (out / f"market_report_{stamp}.md").write_text("\n".join(md))
    (out / "market_latest.md").write_text("\n".join(md))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tour", default="atp", choices=["atp", "wta"])
    ap.add_argument("--test-start", default=TEST_START)
    a = ap.parse_args()
    r = run(a.tour, a.test_start)
    print(r["summary"][r["summary"].segment.isin(["ALL", "completed only"])].to_string(index=False))
    print(r["bet_summary"].to_string(index=False))
