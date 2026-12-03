"""Fair-price construction and +EV detection.

Inputs: long odds frame from data_connectors.odds_api_client.to_long  +  model probabilities.

Per (event, market, point, outcome):
  p_sharp   : devigged sharp fair prob. Pinnacle (Shin) preferred, else Betfair exchange (multiplicative),
              else NaN (no sharp anchor -> never flagged as +EV, only reported).
  p_model   : our calibrated model probability (NaN if the model has no view, e.g. unmatched player).
  p_blend   : logit-space blend  w*logit(p_model) + (1-w)*logit(p_sharp)   (w = MODEL_WEIGHT[sport]).
              Markets are efficient; the model is a tie-breaker, not an oracle.
  best_price/best_book : best retail price available for that outcome.
  ev_pct    : p_blend * best_price - 1
  edge_bps  : (p_blend - 1/best_price) * 10_000
  kelly     : fractional Kelly stake (bankroll fraction), capped.
Flag rules (all must hold): ev_pct >= MIN_EV, the retail price also beats the SHARP fair price
(stale-line test), and the model has a view that agrees in direction (p_model >= 1/best_price).
Empty/broken markets (overround outside VALID_OVERROUND, exchange quotes <= 1.03) are dropped before devig.
Best price is taken only from ODDS_BETTABLE_BOOKS when that is set in .env.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .devig import devig

MODEL_WEIGHT = {"nba": 0.25, "tennis": 0.35}
MIN_EV = 0.02
KELLY_FRACTION = 0.25
KELLY_CAP = 0.02
EXCHANGE_COMMISSION = {"betfair_ex_au": 0.06, "betfair_ex_eu": 0.05, "betfair_ex_uk": 0.05}
VALID_OVERROUND = (-0.02, 0.15)   # outside this a two-way market is empty/broken (e.g. exchange 1.01/1.01)
MIN_EXCHANGE_PRICE = 1.03         # exchange back price <= this = no liquidity on that side


def bettable_books() -> set[str] | None:
    """Books you can actually bet at (ODDS_BETTABLE_BOOKS in .env, comma-separated). None = any retail."""
    import os
    from data_connectors.odds_api_client import load_env
    load_env()
    raw = os.environ.get("ODDS_BETTABLE_BOOKS", "").strip()
    return {b.strip() for b in raw.split(",") if b.strip()} or None


def kelly(p: float, price: float, fraction: float = KELLY_FRACTION, cap: float = KELLY_CAP) -> float:
    b = price - 1
    if b <= 0 or not (0 < p < 1):
        return 0.0
    f = (p * price - 1) / b
    return float(min(max(f * fraction, 0.0), cap))


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def blend(p_model, p_sharp, w):
    pm, ps = np.asarray(p_model, float), np.asarray(p_sharp, float)
    out = 1 / (1 + np.exp(-(w * _logit(pm) + (1 - w) * _logit(ps))))
    out = np.where(np.isnan(pm), ps, out)
    return np.where(np.isnan(ps), np.nan, out)


def fair_probs(long: pd.DataFrame) -> pd.DataFrame:
    """Devigged fair probability per (event, market, point-group, book, outcome)."""
    rows = []
    key = ["event_id", "market", "book"]
    for (ev, mkt, book), g in long.groupby(key, sort=False):
        # spreads: pair outcomes at mirrored points; totals: same point
        if mkt == "totals":
            groups = [x for _, x in g.groupby("point")]
        elif mkt == "spreads":
            groups = [x for _, x in g.groupby(g.point.abs())]
        else:
            groups = [g]
        for x in groups:
            if len(x) != 2:
                continue
            prices = x.price.tolist()
            ovr = sum(1 / o for o in prices) - 1
            if not (VALID_OVERROUND[0] <= ovr <= VALID_OVERROUND[1]):
                continue
            if bool(x.is_exchange.iloc[0]) and min(prices) <= MIN_EXCHANGE_PRICE:
                continue
            if book in EXCHANGE_COMMISSION:   # back price net of commission on winnings
                c = EXCHANGE_COMMISSION[book]
                prices = [1 + (o - 1) * (1 - c) for o in prices]
            method = "shin" if mkt == "h2h" else "multiplicative"
            try:
                fp = devig(prices, method)
                fp_mult = devig(prices, "multiplicative")
                fp_pow = devig(prices, "power")
            except ValueError:
                continue
            for (_, r), p, pmu, ppw in zip(x.iterrows(), fp, fp_mult, fp_pow):
                rows.append({**r.to_dict(), "fair_p": p, "fair_p_mult": pmu, "fair_p_power": ppw,
                             "devig_method": method, "overround": sum(1 / o for o in x.price) - 1})
    return pd.DataFrame(rows)


def find_edges(long: pd.DataFrame, model: pd.DataFrame, sport: str, min_ev: float = MIN_EV) -> pd.DataFrame:
    """model: rows of event_id, market, outcome, point(optional), p_model."""
    if long.empty:
        return pd.DataFrame()
    fp = fair_probs(long)
    k = ["event_id", "market", "outcome", "point"]
    fp["point"] = fp.point.astype(float)

    sharp = (fp[fp.book == "pinnacle"][k + ["fair_p"]].rename(columns={"fair_p": "p_pinnacle"})
             .drop_duplicates(k))
    bf = (fp[fp.book.str.startswith("betfair_ex")][k + ["fair_p"]].rename(columns={"fair_p": "p_betfair"})
          .groupby(k, dropna=False).mean().reset_index())
    retail = fp[~fp.is_sharp & ~fp.is_exchange]
    allowed = bettable_books()
    if allowed:
        retail = retail[retail.book.isin(allowed)]
    best = (retail.sort_values("price", ascending=False).drop_duplicates(k)
            [k + ["book", "price", "book_last_update", "commence_time", "home_team", "away_team",
                  "sport_key", "snapshot_utc", "synthetic"]]
            .rename(columns={"book": "best_book", "price": "best_price"}))
    n_books = retail.groupby(k, dropna=False).book.nunique().rename("n_retail_books").reset_index()

    out = best.merge(sharp, on=k, how="left").merge(bf, on=k, how="left").merge(n_books, on=k, how="left")
    out["p_sharp"] = out.p_pinnacle.fillna(out.p_betfair)
    out["sharp_source"] = np.where(out.p_pinnacle.notna(), "pinnacle",
                                   np.where(out.p_betfair.notna(), "betfair", "none"))
    m = model.copy()
    if "point" not in m:
        m["point"] = np.nan
    m["point"] = m.point.astype(float)
    out = out.merge(m[k + ["p_model"]], on=k, how="left")
    w = MODEL_WEIGHT.get(sport, 0.25)
    out["p_blend"] = blend(out.p_model, out.p_sharp, w)
    out["implied_best"] = 1 / out.best_price
    out["ev_pct"] = out.p_blend * out.best_price - 1
    out["ev_vs_sharp_pct"] = out.p_sharp * out.best_price - 1
    out["ev_vs_model_pct"] = out.p_model * out.best_price - 1
    out["edge_bps"] = (out.p_blend - out.implied_best) * 1e4
    out["kelly_stake"] = [kelly(p, o) if p == p else 0.0 for p, o in zip(out.p_blend, out.best_price)]
    # model must have a view AND agree in direction (CLAUDE.md rule 5)
    out["flag_ev"] = ((out.ev_pct >= min_ev) & (out.ev_vs_sharp_pct > 0) &
                      out.p_model.notna() & (out.p_model >= out.implied_best))
    return out.sort_values(["flag_ev", "ev_pct"], ascending=False).reset_index(drop=True)
