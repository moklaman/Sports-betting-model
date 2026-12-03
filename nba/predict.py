"""Live NBA slate: model probabilities for upcoming games, incl. spreads/totals at any offered line.

Steps: refresh ESPN schedule/results -> rebuild features (scheduled rows get pre-game features only)
-> fit models on the last 24 months of completed games (shared.recency) -> predict scheduled games
-> trade/roster/injury engine (nba/roster.py) shifts the expected margin -> p_model_adj.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.stats import norm

from data_connectors.espn_client import EspnClient, parse_nba_injuries
from data_connectors.stats_loader import nba_espn
from shared.recency import TRAIN_HALF_LIFE, WINDOW_DAYS, decay_weights, in_window
from .roster import engine, fetch_rosters
from .backtest import fit_all, predict_all
from .data import load_games
from .features import FEATURES, build_features
from .teams import NAME_TO_TRI


def slate(days_ahead: int = 2, train_start: int = 2021, refresh: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    if refresh:
        nba_espn(date.today() - timedelta(days=3), date.today() + timedelta(days=days_ahead))
    feats = build_features(load_games(include_scheduled=True))
    now = pd.Timestamp.now(tz="UTC")
    done = feats[feats.y.notna() & (feats.season >= train_start)]
    done = done[in_window(done.tip_utc, now, WINDOW_DAYS)]
    models = fit_all(done, FEATURES, sample_weight=decay_weights(done.tip_utc, now, TRAIN_HALF_LIFE["nba"]))
    up = feats[feats.y.isna() & (feats.tip_utc > now) & (feats.tip_utc < now + pd.Timedelta(days=days_ahead + 1))].copy()
    if up.empty:
        return up, pd.DataFrame()
    for k, v in predict_all(models, up, FEATURES).items():
        up[k] = v

    inj_raw, meta = EspnClient().nba_injuries()
    inj = parse_nba_injuries(inj_raw, meta["fetched_utc"])
    season = int(up.season.max())
    adj = engine(inj, season, fetch_rosters()).set_index("team")
    for side in ("home", "away"):
        up[f"{side}_avail_adj"] = up[side].map(adj.adj_pts).fillna(0.0)
        up[f"{side}_avail_detail"] = up[side].map(adj.notes).fillna("")
        up[f"{side}_new_roster_games"] = up[side].map(adj.new_roster_games)
        # availability-adjusted net rating (pts / 100 possessions)
        up[f"{side}_net_adj"] = (up[f"{side}_ortg_pre"] - up[f"{side}_drtg_pre"]
                                 + up[f"{side}_avail_adj"] * 100 / up.pace_exp)
    up["injury_snapshot_utc"] = meta["fetched_utc"]
    shift = up.home_avail_adj - up.away_avail_adj
    up["pred_margin_adj"] = up.pred_margin + shift
    z = norm.ppf(np.clip(up.p_model, 1e-6, 1 - 1e-6)) + shift / up.margin_sd
    up["p_model_adj"] = norm.cdf(z)
    return up, inj


def model_rows_for_odds(up: pd.DataFrame, long: pd.DataFrame) -> pd.DataFrame:
    """Map odds events to scheduled games (team names + tip within 6h) and price every offered line."""
    if up.empty or long.empty:
        return pd.DataFrame()
    ev = long.drop_duplicates("event_id")[["event_id", "home_team", "away_team", "commence_time"]].copy()
    ev["home"], ev["away"] = ev.home_team.map(NAME_TO_TRI), ev.away_team.map(NAME_TO_TRI)
    ev["ct"] = pd.to_datetime(ev.commence_time, utc=True)
    m = ev.merge(up, on=["home", "away"], how="inner")
    m = m[(m.ct - m.tip_utc).abs() < pd.Timedelta(hours=6)]
    rows = []
    lines = long[["event_id", "market", "outcome", "point"]].drop_duplicates()
    for r in m.itertuples(index=False):
        mu, sd, p = r.pred_margin_adj, r.margin_sd, r.p_model_adj
        rows += [{"event_id": r.event_id, "market": "h2h", "outcome": r.home_team, "point": np.nan, "p_model": p},
                 {"event_id": r.event_id, "market": "h2h", "outcome": r.away_team, "point": np.nan, "p_model": 1 - p}]
        for l in lines[lines.event_id == r.event_id].itertuples(index=False):
            if l.market == "spreads" and l.point == l.point:
                # P(team margin + point > 0); home margin ~ N(mu, sd)
                tm = mu if l.outcome == r.home_team else -mu
                rows.append({"event_id": r.event_id, "market": "spreads", "outcome": l.outcome, "point": l.point,
                             "p_model": 1 - norm.cdf((-l.point - tm) / sd)})
            elif l.market == "totals" and l.point == l.point:
                p_over = 1 - norm.cdf((l.point - r.pred_total) / r.total_sd)
                rows.append({"event_id": r.event_id, "market": "totals", "outcome": l.outcome, "point": l.point,
                             "p_model": p_over if l.outcome == "Over" else 1 - p_over})
    return pd.DataFrame(rows)
