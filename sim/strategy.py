"""Bet selection + settlement + staking over OOS predictions -> a full ledger (every side of every event).

Production rules reproduced (markets/edge.py + audit/gates.py + markets/staking.py):
  p_blend = sigmoid(w*logit(p_model) + (1-w)*logit(p_mkt))          (w = model weight)
  flag    = EV >= thr  AND  price beats the devigged market (p_mkt*price > 1, "no sharp anchor/stale line, no bet")
            AND the model agrees in direction (p_model >= 1/price)
  units   = 1/4-Kelly on p_blend -> 1u = 1% bankroll, 0.25u steps, cap 2u, WARN reasons scale down, BLOCK = 0
Gates reconstructable historically:
  all      BLOCK no market anchor; WARN EV > 10%
  tennis   BLOCK cold start (< 5 prior matches); WARN calendar-inferred surface, surface switch, layoff > 21d,
           retirement in last 21d, unverified bet365 retirement rule (always - config/settlement_rules.json)
  NBA      injury/lineup gates NOT reconstructable (no historical injury snapshots) -> noted, not applied
Variant "no_stale_test" drops the price-beats-market condition (EXPERIMENTAL: with a single book the production
rule can never fire, because a book's price never beats its own devigged probability).
Settlement: NBA normal; tennis walkover void, retirement void if < 1 set completed (bet365 rule) else stands.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from markets import staking
from markets.edge import KELLY_FRACTION, kelly
from markets.residual import logit, sigmoid

TOO_GOOD_EV = 0.10


def blend(pm, pk, w):
    return sigmoid(w * logit(pm) + (1 - w) * logit(pk))


def _tennis_warns(r, side: int) -> tuple[list, list]:
    block, warn = [], []
    if (r.get("p1_n_matches", 99) < 5) or (r.get("p2_n_matches", 99) < 5):
        block.append("cold start (<5 prior matches)")
    if r.get("surface_method") == "calendar":
        warn.append(f"surface inferred from calendar ({r.get('surface')})")
    if r.get("p1_surface_switch") or r.get("p2_surface_switch"):
        warn.append("surface transition")
    for i in (1, 2):
        d = r.get(f"p{i}_days_since", np.nan)
        if d == d and d > 21:
            warn.append(f"layoff: p{i} {int(d)} days")
        if r.get(f"p{i}_retired_recent", 0):
            warn.append(f"p{i} retired in last 21 days")
    warn.append("bet365 retirement rule 'one_set_completed' unverified")
    return block, warn


def ledger(pred: pd.DataFrame, sport: str, scenario: str, model: str, w: float, thr: float,
           stale_test: bool = True, cfg=None, model_version: str = "") -> pd.DataFrame:
    cfg = cfg or staking.load_config()
    pm_col = f"p_mkt_{scenario}"
    pk_col = "p_stats" if model == "stats" else f"p_resid_{scenario}"
    clv_col = "p_mkt_close" if (sport == "nba" and scenario == "open") else None
    rows = []
    for r in pred.to_dict("records"):
        pm1 = r.get(pm_col, np.nan)
        pk1 = r.get(pk_col, np.nan)
        for side in (1, 2):
            price = r.get(f"price{side}_{scenario}", np.nan)
            book = r.get(f"book{side}_{scenario}")
            p_mkt = pm1 if side == 1 else (1 - pm1 if pm1 == pm1 else np.nan)
            p_mod = pk1 if side == 1 else 1 - pk1
            p_st = r["p_stats"] if side == 1 else 1 - r["p_stats"]
            won = (r["y"] == 1) == (side == 1)
            base = {"event_date": pd.Timestamp(r["t"]).strftime("%Y-%m-%d"), "sport": sport,
                    "competition": r.get("competition"), "event_id": r.get("event_id"),
                    "teams_or_players": f"{r['side1']} v {r['side2']}", "selection": r[f"side{side}"],
                    "model_probability": p_mod, "stats_probability": p_st, "market_probability_devigged": p_mkt,
                    "available_odds": price, "bookmaker": book, "price_type": {"open": "open", "close": "close",
                                                                               "b365": "prematch_unknown_time"}[scenario],
                    "odds_source": "espn_core_odds" if sport == "nba" else "tennis-data.co.uk",
                    "odds_timestamp": "unknown", "sharp_benchmark": r.get("anchor", "consensus_us_books")
                    if sport != "nba" else f"consensus of {int(np.nan_to_num(r.get(f'n_books_{scenario}', 0)))} US books",
                    "model_version": model_version, "scenario": scenario, "model": model, "w": w, "thr": thr,
                    "stale_test": stale_test}
            if not (price == price and price > 1) or p_mkt != p_mkt or p_mod != p_mod:
                rows.append({**base, "status": "NO_PRICE_OR_ANCHOR", "rejection_reason": "missing price/anchor/model"})
                continue
            pb = float(blend(p_mod, p_mkt, w))
            ev = pb * price - 1
            reasons = []
            if ev < thr:
                reasons.append(f"EV {ev:.1%} < {thr:.0%}")
            if stale_test and p_mkt * price <= 1:
                reasons.append("price does not beat devigged market")
            if p_mod < 1 / price:
                reasons.append("model disagrees in direction")
            block, warn = ([], [])
            if sport != "nba":
                block, warn = _tennis_warns(r, side)
            if ev > TOO_GOOD_EV:
                warn.append(f"EV {ev:.1%} > 10%: check mapping/staleness")
            audit = "BLOCK" if block else ("WARN" if warn else "PASS")
            flagged = not reasons
            k = kelly(pb, price, KELLY_FRACTION)
            units, _, mult = staking.units_for(k if flagged else 0.0, audit, "; ".join(warn), cfg)
            void = False
            if sport != "nba":
                ot = str(r.get("outcome_type", "completed"))
                void = ot == "walkover" or (ot in ("retired", "default") and (r.get("sets_completed", 0) or 0) < 1)
            pnl = 0.0 if (void or units == 0) else (units * (price - 1) if won else -units)
            clv = (price * (r[clv_col] if side == 1 else 1 - r[clv_col]) - 1) if clv_col and r.get(clv_col) == r.get(clv_col) else np.nan
            status = "SELECTED" if (flagged and audit != "BLOCK" and units > 0) else "REJECTED"
            if flagged and audit == "BLOCK":
                reasons.append("audit BLOCK: " + "; ".join(block))
            elif flagged and units == 0:
                reasons.append("stake below 0.25u after WARN scaling")
            rows.append({**base, "blend_probability": pb, "expected_value": ev, "edge_bps": (pb - 1 / price) * 1e4,
                         "kelly_fraction": k, "recommended_units": units, "warn_multiplier": mult,
                         "audit_status": audit, "audit_reasons": "; ".join(block + warn),
                         "result": "VOID" if void else ("W" if won else "L"), "profit_units": pnl,
                         "clv_pct": clv, "status": status, "rejection_reason": "; ".join(reasons)})
    return pd.DataFrame(rows)


def summarise(led: pd.DataFrame, n_events: int | None = None, n_boot: int = 2000, seed: int = 11) -> dict:
    b = led[led.status == "SELECTED"].sort_values("event_date")
    s = b[b.result != "VOID"]
    out = {"events": n_events, "bets": len(b), "settled": len(s)}
    if s.empty:
        return {**out, "units_staked": 0.0, "net_units": 0.0, "roi": np.nan}
    cum = s.profit_units.cumsum()
    dd = (cum - cum.cummax().clip(lower=0)).min()
    streak = mx = 0
    for res in s.result:
        streak = streak + 1 if res == "L" else 0
        mx = max(mx, streak)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), (n_boot, len(s)))
    boots = s.profit_units.values[idx].sum(1) / s.recommended_units.values[idx].sum(1)
    return {**out, "win_rate": round((s.result == "W").mean(), 4), "avg_odds": round(s.available_odds.mean(), 3),
            "avg_ev": round(s.expected_value.mean(), 4), "avg_stake_u": round(s.recommended_units.mean(), 3),
            "units_staked": round(s.recommended_units.sum(), 2), "net_units": round(s.profit_units.sum(), 2),
            "roi": round(s.profit_units.sum() / s.recommended_units.sum(), 4),
            "roi_ci90_lo": round(float(np.quantile(boots, .05)), 4), "roi_ci90_hi": round(float(np.quantile(boots, .95)), 4),
            "max_drawdown_u": round(float(dd), 2), "longest_losing_streak": mx,
            "mean_clv": round(float(s.clv_pct.mean()), 4) if s.clv_pct.notna().any() else np.nan}
