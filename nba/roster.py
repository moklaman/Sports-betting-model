"""Real-time trade / roster / injury impact engine (LIVE heuristic - no historical injury or roster snapshots
exist to backtest it; treat outputs as adjustments the auditor can veto).

Inputs: current-season ESPN player box scores (data/processed/nba/espn_player_box.csv), the ESPN injury
snapshot, and optionally ESPN team rosters (teams/{id}/roster, cached 6h).

Per team, in POINTS PER GAME of expected margin (negative = weaker), each with a reason string:
  injuries   - sum(status weight x max(impact, 0)) over players active in >= 3 of the team's last 5 games.
               Status weights: Out 1.0, Doubtful 0.75, Questionable 0.4, Day-To-Day 0.25, Probable 0.05.
               High-usage starters (starter share >= 50%, >= 28 mpg) are counted at USAGE_BOOST x impact.
  outgoing   - traded/waived players who played for the team in its last 10 games: their contribution is still
               in the team's rolling ratings, so remove it, fading as the team plays without them
               (x max(0, 1 - games_without / ABSORB_GAMES)).
  incoming   - newly acquired players: add INTEGRATION x impact, fading in as games_with -> ABSORB_GAMES
               (the ratings do not know them yet), minus a CHEMISTRY_PTS penalty per significant newcomer during
               the first CHEM_GAMES games together; also flagged for the auditor (WARN, smaller stake).
  returning  - players with >= 10 season games who missed >= 4 of the team's last 5 and are NOT on the injury
               report now: + (1 - RUST) x impact x share of the absence the ratings absorbed.
Availability-adjusted ratings: net rating per 100 possessions = net + adj_pts x 100 / pace (reported as
home_net_adj / away_net_adj). The margin shift drives p_model_adj in nba/predict.py.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from shared.paths import PROCESSED
from .availability import STATUS_WEIGHT, player_impacts

ABSORB_GAMES = 10
CHEM_GAMES = 5
CHEMISTRY_PTS = 0.5
INTEGRATION = 0.8
RUST = 0.25
USAGE_BOOST = 1.15
SIGNIFICANT_MPG = 20.0


def _box(season: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    pf, gf = PROCESSED / "nba" / "espn_player_box.csv", PROCESSED / "nba" / "espn_games.csv"
    if not pf.exists() or not gf.exists():
        return pd.DataFrame(), pd.DataFrame()
    p = pd.read_csv(pf, dtype={"espn_id": str, "athlete_id": str})
    g = pd.read_csv(gf, dtype={"espn_id": str})
    g = g[(g.season == season) & g.completed.astype(bool)].copy()
    g["tip_utc"] = pd.to_datetime(g.tip_utc, utc=True, format="ISO8601")
    p = p[p.espn_id.isin(g.espn_id)].copy()
    p["tip_utc"] = pd.to_datetime(p.tip_utc, utc=True, format="ISO8601")
    return p.sort_values("tip_utc"), g


def team_games(g: pd.DataFrame) -> pd.DataFrame:
    return (g.melt(id_vars=["espn_id", "tip_utc"], value_vars=["home", "away"], value_name="team")
            [["espn_id", "tip_utc", "team"]].sort_values("tip_utc"))


def detect_moves(p: pd.DataFrame, g: pd.DataFrame, rosters: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per player whose team changed this season (box scores), plus roster-only acquisitions."""
    tg = team_games(g)
    rows = []
    for aid, d in p.groupby("athlete_id"):
        teams = d.team.tolist()
        if len(set(teams)) < 2:
            continue
        last_team = teams[-1]
        prev = d[d.team != last_team]
        old = prev.team.iloc[-1]
        first_new = d[d.team == last_team].tip_utc.min()
        g_with = int(((tg.team == last_team) & (tg.tip_utc >= first_new)).sum())
        g_without = int(((tg.team == old) & (tg.tip_utc > prev.tip_utc.max())).sum())
        rows.append({"athlete_id": aid, "player": d.player.iloc[-1], "from_team": old, "to_team": last_team,
                     "first_game_new": first_new, "games_with_new": g_with, "games_without_old": g_without,
                     "mpg_old": prev.minutes.mean(), "source": "box"})
    mv = pd.DataFrame(rows)
    if rosters is not None and not rosters.empty:
        last = p.groupby("athlete_id").agg(box_team=("team", "last"), player=("player", "last"),
                                           mpg=("minutes", "mean"), last_tip=("tip_utc", "max")).reset_index()
        r = rosters.merge(last, on="athlete_id", how="inner")
        new = r[r.team != r.box_team]
        known = set(mv.athlete_id) if not mv.empty else set()
        extra = [{"athlete_id": x.athlete_id, "player": x.player, "from_team": x.box_team, "to_team": x.team,
                  "first_game_new": pd.NaT, "games_with_new": 0,
                  "games_without_old": int(((tg.team == x.box_team) & (tg.tip_utc > x.last_tip)).sum()),
                  "mpg_old": x.mpg, "source": "roster (not yet debuted)"}
                 for x in new.itertuples(index=False) if x.athlete_id not in known]
        mv = pd.concat([mv, pd.DataFrame(extra)], ignore_index=True)
    return mv


def fetch_rosters() -> pd.DataFrame:
    """Current ESPN rosters (30 cached calls, 6h TTL). Empty frame on failure - never invented."""
    from data_connectors.espn_client import SITE, EspnClient, tricode
    from data_connectors.http import get_json
    try:
        teams, _ = EspnClient().nba_teams()
        rows = []
        for t in teams["sports"][0]["leagues"][0]["teams"]:
            tid, abbr = t["team"]["id"], tricode(t["team"]["abbreviation"])
            r, _ = get_json(f"{SITE}/basketball/nba/teams/{tid}/roster", None, "espn_nba_roster", 6 * 3600)
            for a in r.get("athletes", []):
                rows.append({"team": abbr, "athlete_id": str(a.get("id")), "roster_player": a.get("displayName")})
        return pd.DataFrame(rows)
    except Exception as e:  # noqa: BLE001 - optional feed
        print(f"[roster] ESPN rosters unavailable ({type(e).__name__}); box-score trade detection only")
        return pd.DataFrame()


def engine(injuries: pd.DataFrame, season: int, rosters: pd.DataFrame | None = None) -> pd.DataFrame:
    """Per-team adjustment table: team, adj_pts, injury_pts, outgoing_pts, incoming_pts, chemistry_pts,
    returning_pts, new_roster_games (min games together among significant newcomers), notes."""
    p, g = _box(season)
    cols = ["team", "adj_pts", "injury_pts", "outgoing_pts", "incoming_pts", "chemistry_pts", "returning_pts",
            "new_roster_games", "notes"]
    if p.empty:
        return pd.DataFrame(columns=cols)
    imp = player_impacts(season)
    by_player = (imp.groupby("athlete_id").apply(lambda d: pd.Series({
        "impact": float((d.impact_pts * d.games).sum() / max(d.games.sum(), 1)), "games": int(d.games.sum()),
        "mpg": float(d.minutes.sum() / max(d.games.sum(), 1))}), include_groups=False).reset_index())
    starters = p.groupby("athlete_id").starter.mean()
    by_player["starter_share"] = by_player.athlete_id.map(starters).fillna(0)
    by_player["high_usage"] = (by_player.starter_share >= 0.5) & (by_player.mpg >= 28)
    info = by_player.set_index("athlete_id")
    tg = team_games(g)
    last5 = tg.groupby("team").tail(5)
    last10 = tg.groupby("team").tail(10)
    played = p[["espn_id", "athlete_id", "team"]]
    teams = sorted(set(tg.team))
    acc = {t: {"injury_pts": 0.0, "outgoing_pts": 0.0, "incoming_pts": 0.0, "chemistry_pts": 0.0,
               "returning_pts": 0.0, "new_roster_games": np.nan, "notes": []} for t in teams}

    # injuries (players active in >= 3 of the team's last 5 games)
    inj = injuries.copy() if injuries is not None else pd.DataFrame(columns=["athlete_id", "status", "player", "team"])
    inj["w"] = inj.status.astype(str).str.lower().map(lambda s: next((v for k, v in STATUS_WEIGHT.items() if k in s), 0.0))
    on_report = set(inj.athlete_id.astype(str))
    for r in inj[inj.w > 0].itertuples(index=False):
        if r.athlete_id not in info.index or r.team not in acc:
            continue
        recent = played[(played.athlete_id == r.athlete_id) & played.espn_id.isin(last5[last5.team == r.team].espn_id)]
        if recent.espn_id.nunique() < 3:
            continue
        x = info.loc[r.athlete_id]
        boost = USAGE_BOOST if x.high_usage else 1.0
        pts = -r.w * max(x.impact, 0) * boost
        acc[r.team]["injury_pts"] += pts
        if pts < -0.05:
            acc[r.team]["notes"].append(f"{r.player} {r.status}{' [high-usage starter]' if x.high_usage else ''} {pts:+.1f}")

    # trades / roster moves
    mv = detect_moves(p, g, rosters)
    for m in mv.itertuples(index=False):
        imp_m = max(info.impact.get(m.athlete_id, 0.0), 0.0)
        if m.from_team in acc:
            was_recent = played[(played.athlete_id == m.athlete_id) &
                                played.espn_id.isin(last10[last10.team == m.from_team].espn_id)].shape[0] > 0
            fade = max(0.0, 1 - m.games_without_old / ABSORB_GAMES)
            if was_recent and fade > 0 and imp_m > 0:
                acc[m.from_team]["outgoing_pts"] -= imp_m * fade
                acc[m.from_team]["notes"].append(f"traded away {m.player} -> {m.to_team} {-imp_m * fade:+.1f}")
        if m.to_team in acc:
            fade_in = max(0.0, 1 - m.games_with_new / ABSORB_GAMES)
            acc[m.to_team]["incoming_pts"] += INTEGRATION * imp_m * fade_in
            if (m.mpg_old or 0) >= SIGNIFICANT_MPG and m.games_with_new < CHEM_GAMES:
                pen = -CHEMISTRY_PTS * (CHEM_GAMES - m.games_with_new) / CHEM_GAMES
                acc[m.to_team]["chemistry_pts"] += pen
                cur = acc[m.to_team]["new_roster_games"]
                acc[m.to_team]["new_roster_games"] = m.games_with_new if cur != cur else min(cur, m.games_with_new)
                acc[m.to_team]["notes"].append(f"trade: new roster, {m.player} {m.games_with_new} games with {m.to_team} ({pen:+.1f})")

    # returning players (not on the report, missed >= 4 of last 5, >= 10 games this season)
    for t in teams:
        l5 = set(last5[last5.team == t].espn_id)
        if len(l5) < 5:
            continue
        roster_t = played[played.team == t].athlete_id.unique()
        for aid in roster_t:
            if aid in on_report or aid not in info.index:
                continue
            x = info.loc[aid]
            if x.games < 10 or x.impact <= 0.5:
                continue
            n_recent = played[(played.athlete_id == aid) & played.espn_id.isin(l5)].shape[0]
            moved = (not mv.empty) and aid in set(mv.athlete_id)
            if n_recent <= 1 and not moved:
                pts = (1 - RUST) * x.impact * 0.5   # ~half of the absence is baked into the rolling ratings
                acc[t]["returning_pts"] += pts
                name = p[p.athlete_id == aid].player.iloc[-1]
                acc[t]["notes"].append(f"returning: {name} (missed {5 - n_recent}/5, rust) {pts:+.1f}")
    out = []
    for t, a in acc.items():
        adj = a["injury_pts"] + a["outgoing_pts"] + a["incoming_pts"] + a["chemistry_pts"] + a["returning_pts"]
        out.append({"team": t, "adj_pts": round(adj, 2), **{k: (round(v, 2) if isinstance(v, float) else v)
                    for k, v in a.items() if k != "notes"}, "notes": "; ".join(a["notes"])})
    return pd.DataFrame(out, columns=cols)
