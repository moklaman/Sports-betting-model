"""Live tennis slate: model probabilities for matches listed by The Odds API.

Upcoming matches are appended as `scheduled` rows (features only, no state update), the logistic stack
is fit on all completed history, and the Markov hierarchy is re-centred so its match-win probability
equals the calibrated model probability before pricing set handicaps and game totals/handicaps.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from data_connectors.stats_loader import infer_surface, norm_name
from shared import backtest as bt
from .backtest import EVAL_LEVELS
from shared.recency import TRAIN_HALF_LIFE, WINDOW_DAYS, decay_weights, in_window
from . import fitness
from .features import FEATURES, build_features
from .ingest import build
from .markov import match_distribution, match_prob, p_game_handicap, p_total_over

SLAMS = ("australian open", "french open", "roland garros", "wimbledon", "us open")
MIN_HISTORY = 5


def _recentre(pa: float, pb: float, target: float, best_of: int) -> tuple[float, float]:
    lo, hi = -0.15, 0.15
    for _ in range(40):
        d = (lo + hi) / 2
        p = match_prob(round(min(max(pa + d, .3), .95), 4), round(min(max(pb - d, .3), .95), 4), best_of)
        lo, hi = (d, hi) if p < target else (lo, d)
    d = (lo + hi) / 2
    return round(min(max(pa + d, .3), .95), 3), round(min(max(pb - d, .3), .95), 3)


def slate(tour: str, events: pd.DataFrame, train_start: int = 2010) -> pd.DataFrame:
    """events: one row per Odds API event with event_id, home_team, away_team, commence_time, sport_title."""
    hist = build(tour, range(2000, pd.Timestamp.now().year + 1))
    up = []
    for e in events.itertuples(index=False):
        when = pd.Timestamp(e.commence_time).tz_convert(None).normalize()
        title = str(getattr(e, "sport_title", "") or "")
        surface, method = infer_surface(title, when)
        bo = 5 if (tour == "atp" and any(s in title.lower() for s in SLAMS)) else 3
        up.append({"order_key": hist.order_key.max() + 1 + len(up), "match_key": f"odds-{e.event_id}",
                   "event_id": e.event_id, "tourney_name": title, "tourney_level": "E", "tourney_date": when,
                   "est_date": when, "surface": surface, "surface_method": method, "best_of": bo,
                   "outcome_type": "scheduled", "score": "", "minutes": np.nan, "y": np.nan,
                   "year": when.year, "p1_name": e.home_team, "p2_name": e.away_team,
                   "p1_id": norm_name(e.home_team), "p2_id": norm_name(e.away_team),
                   "p1_rank": np.nan, "p2_rank": np.nan})
    up = pd.DataFrame(up)
    # carry last known rank/hand for scheduled rows
    last = pd.concat([hist[["order_key", f"p{i}_id", f"p{i}_rank", f"p{i}_hand"]]
                      .set_axis(["order_key", "pid", "rank", "hand"], axis=1) for i in (1, 2)])
    last = last.sort_values("order_key").groupby("pid").last()
    for i in (1, 2):
        up[f"p{i}_rank"] = up[f"p{i}_id"].map(last["rank"])
        up[f"p{i}_hand"] = up[f"p{i}_id"].map(last["hand"])
    allm = pd.concat([hist, up], ignore_index=True)
    feats = build_features(allm)
    train = feats[(feats.outcome_type == "completed") & (feats.year >= train_start)
                  & feats.tourney_level.astype(str).isin(EVAL_LEVELS)]
    t = pd.to_datetime(train.est_date).dt.tz_localize("UTC")
    now = pd.Timestamp.now(tz="UTC")
    keep = in_window(t, now, WINDOW_DAYS)
    train, t = train[keep], t[keep]
    model = bt.fit_logistic(train[FEATURES].fillna(0), train.y.astype(int), C=0.5,
                            sample_weight=decay_weights(t, now, TRAIN_HALF_LIFE["tennis"]))
    sch = feats[feats.outcome_type == "scheduled"].copy()
    sch["p_model"] = model.predict_proba(sch[FEATURES].fillna(0).values)[:, 1]
    cold = (sch.p1_n_matches < MIN_HISTORY) | (sch.p2_n_matches < MIN_HISTORY)
    sch.loc[cold, "p_model"] = np.nan
    sch["model_note"] = np.where(cold, f"cold start (<{MIN_HISTORY} matches or name unmatched)", "")
    sch["p_stats"] = sch.p_model
    sch = fitness.apply(sch)
    return sch


def residual_live(tour: str):
    """Market-residual model fit on the last 24 months of matches with a Pinnacle close (tennis-data odds,
    data/external/odds/tennis_<tour>.csv). Returns None when no odds file exists (stats model is used then)."""
    from shared.paths import EXTERNAL
    if not (EXTERNAL / "odds" / f"tennis_{tour}.csv").exists():
        return None
    from markets import residual
    from .market_backtest import L2, load
    d = load(tour)
    now = pd.Timestamp.now(tz="UTC")
    tr = d[(d.outcome_type == "completed") & d.p_market.notna() & in_window(d.t, now, WINDOW_DAYS)]
    if len(tr) < 500:
        return None
    return residual.fit(tr[FEATURES].values, tr.p_market.values, tr.y.values, FEATURES,
                        decay_weights(tr.t, now, TRAIN_HALF_LIFE["tennis"]), l2=L2)


def apply_residual(sch: pd.DataFrame, res, p_sharp_p1: pd.Series) -> pd.DataFrame:
    """p_model := residual(features, live sharp anchor for p1), then the fitness layer. Rows without a sharp
    anchor keep the stats probability (they cannot be flagged anyway: no sharp anchor, no bet)."""
    out = sch.copy()
    anchor = out.event_id.map(p_sharp_p1)
    ok = anchor.notna() & out.p_stats.notna()
    out["p_resid"] = np.nan
    if ok.any():
        out.loc[ok, "p_resid"] = res.predict(out.loc[ok, FEATURES].values, anchor[ok].values)
    out["p_model"] = out.p_resid.fillna(out.p_stats)
    out["model_source"] = np.where(ok, "market-residual", "stats")
    return fitness.apply(out.drop(columns=["p_model_raw", "fitness_note"], errors="ignore"))


def model_rows_for_odds(sch: pd.DataFrame, long: pd.DataFrame) -> pd.DataFrame:
    rows = []
    lines = long[["event_id", "market", "outcome", "point"]].drop_duplicates()
    for r in sch.itertuples(index=False):
        if r.p_model != r.p_model:
            continue
        rows += [{"event_id": r.event_id, "market": "h2h", "outcome": r.p1_name, "point": np.nan, "p_model": r.p_model},
                 {"event_id": r.event_id, "market": "h2h", "outcome": r.p2_name, "point": np.nan, "p_model": 1 - r.p_model}]
        pa, pb = _recentre(r.pa_serve, r.pb_serve, r.p_model, int(r.best_of))
        dist = match_distribution(pa, pb, int(r.best_of))
        for l in lines[lines.event_id == r.event_id].itertuples(index=False):
            if l.point != l.point:
                continue
            if l.market == "totals":
                po = p_total_over(dist, l.point)
                rows.append({"event_id": r.event_id, "market": "totals", "outcome": l.outcome, "point": l.point,
                             "p_model": po if l.outcome == "Over" else 1 - po})
            elif l.market == "spreads":
                # The Odds API `spreads` for tennis = GAME handicap. (Set handicaps: markov.p_set_handicap.)
                is_p1 = l.outcome == r.p1_name
                line = l.point if is_p1 else -l.point
                p1_cover = p_game_handicap(dist, line)
                rows.append({"event_id": r.event_id, "market": "spreads", "outcome": l.outcome, "point": l.point,
                             "p_model": p1_cover if is_p1 else 1 - p1_cover})
    return pd.DataFrame(rows)
