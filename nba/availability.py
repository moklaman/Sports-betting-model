"""LIVE-ONLY player availability adjustment (heuristic, NOT backtested - no historical injury snapshots).

1. Player impact from current-season ESPN box scores (crude on/off from plus-minus):
       on_net48  = sum(plus_minus) / minutes * 48
       off_net48 = (team_margin_in_his_games - sum(plus_minus)) / (48*games - minutes) * 48
       impact    = shrink(on_net48 - off_net48) * (minutes_per_game / 48)       [points per game]
   shrink(x) = x * minutes / (minutes + SHRINK_MIN). Noisy by construction; heavily regressed.
2. ESPN injury report snapshot: weight by status (Out 1.0, Doubtful 0.75, Questionable 0.4, Day-To-Day 0.25).
   Only players ACTIVE in >= 3 of the team's last 5 games count - long-term absences are already in
   the team's Elo / rolling ratings (avoids double counting).
3. Team adjustment (points) = -sum(weight * max(impact, 0)) ; applied as a shift of the expected margin.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from shared.paths import PROCESSED

STATUS_WEIGHT = {"out": 1.0, "doubtful": 0.75, "questionable": 0.4, "day-to-day": 0.25, "probable": 0.05}
SHRINK_MIN = 600.0


def player_impacts(season: int) -> pd.DataFrame:
    pf, gf = PROCESSED / "nba" / "espn_player_box.csv", PROCESSED / "nba" / "espn_games.csv"
    if not pf.exists() or not gf.exists():
        return pd.DataFrame()
    p = pd.read_csv(pf, dtype={"espn_id": str, "athlete_id": str})
    g = pd.read_csv(gf, dtype={"espn_id": str})
    g = g[(g.season == season) & g.completed.astype(bool)]
    p = p[p.espn_id.isin(g.espn_id)].merge(g[["espn_id", "home", "away", "home_pts", "away_pts", "tip_utc"]], on="espn_id")
    p["team_margin"] = np.where(p.team == p.home, p.home_pts - p.away_pts, p.away_pts - p.home_pts)
    agg = p.groupby(["team", "athlete_id", "player"]).agg(games=("espn_id", "nunique"), minutes=("minutes", "sum"),
                                                          pm=("plus_minus", "sum"), team_margin=("team_margin", "sum")).reset_index()
    agg = agg[agg.minutes > 0]
    off_min = (48 * agg.games - agg.minutes).clip(lower=48)
    agg["on_net48"] = agg.pm / agg.minutes * 48
    agg["off_net48"] = (agg.team_margin - agg.pm) / off_min * 48
    raw = agg.on_net48 - agg.off_net48
    agg["onoff_shrunk"] = raw * agg.minutes / (agg.minutes + SHRINK_MIN)
    agg["mpg"] = agg.minutes / agg.games
    agg["impact_pts"] = agg.onoff_shrunk * agg.mpg / 48
    # recent activity: played in >= 3 of team's last 5 games
    last5 = (g.melt(id_vars=["espn_id", "tip_utc"], value_vars=["home", "away"], value_name="team")
             .sort_values("tip_utc").groupby("team").tail(5))
    recent = p[p.espn_id.isin(last5.espn_id)].groupby(["team", "athlete_id"]).espn_id.nunique().rename("recent_games")
    agg = agg.merge(recent.reset_index(), on=["team", "athlete_id"], how="left").fillna({"recent_games": 0})
    return agg


def team_adjustments(injuries: pd.DataFrame, season: int) -> pd.DataFrame:
    """Returns team, avail_adj_pts (negative = weaker), n_flagged, detail, latest_report_utc."""
    imp = player_impacts(season)
    if imp.empty or injuries.empty:
        return pd.DataFrame(columns=["team", "avail_adj_pts", "n_flagged", "detail", "latest_report_utc"])
    inj = injuries.copy()
    inj["w"] = inj.status.str.lower().map(lambda s: next((v for k, v in STATUS_WEIGHT.items() if k in str(s)), 0.0))
    m = inj.merge(imp, on="athlete_id", how="inner", suffixes=("", "_box"))
    m["team"] = m.team.fillna(m.team_box)
    m = m[(m.recent_games >= 3) & (m.w > 0)]
    m["adj"] = -m.w * m.impact_pts.clip(lower=0)
    return (m.groupby("team").agg(avail_adj_pts=("adj", "sum"), n_flagged=("player", "size"),
                                  detail=("player", lambda s: "; ".join(
                                      f"{n} ({st})" for n, st in zip(s, m.loc[s.index, "status"]))),
                                  latest_report_utc=("report_utc", "max")).reset_index())
