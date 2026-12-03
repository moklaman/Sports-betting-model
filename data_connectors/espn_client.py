"""ESPN public (unauthenticated, undocumented) JSON API client + parsers.

Endpoints (site.api.espn.com unless noted):
  NBA scoreboard / schedule   /apis/site/v2/sports/basketball/nba/scoreboard?dates=YYYYMMDD
  NBA box score + summary     /apis/site/v2/sports/basketball/nba/summary?event={EVENT_ID}
  NBA injuries                /apis/site/v2/sports/basketball/nba/injuries
  NBA teams                   /apis/site/v2/sports/basketball/nba/teams
  NBA standings               site.web.api.espn.com/apis/v2/sports/basketball/nba/standings
  ATP / WTA scoreboard+draws  /apis/site/v2/sports/tennis/{atp|wta}/scoreboard?dates=YYYYMMDD
  Tennis match summary        /apis/site/v2/sports/tennis/{atp|wta}/summary?event={EVENT_ID}

ESPN `season.year` is the END year (2027 = 2026-27). This codebase labels NBA seasons by START year.
The API is unofficial: fields can disappear without notice, so every parser is defensive.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

import pandas as pd

from .http import get_json

SITE = "https://site.api.espn.com/apis/site/v2/sports"
WEB = "https://site.web.api.espn.com/apis/v2/sports"

# ESPN abbreviation -> NBA tricode used in the historical pbp data
ESPN_TO_NBA = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS", "PHO": "PHX"}
SEASON_TYPES = {1: "preseason", 2: "regular", 3: "playoffs", 5: "playin"}
LIVE_TTL, FINAL_TTL = 300, None


def tricode(abbr: str) -> str:
    return ESPN_TO_NBA.get(abbr, abbr)


class EspnClient:
    # ---------------- NBA ----------------
    def nba_scoreboard(self, day: date | None = None, ttl: float | None = LIVE_TTL):
        params = {"dates": day.strftime("%Y%m%d")} if day else {}
        if day and day < date.today() - timedelta(days=2):
            ttl = FINAL_TTL
        return get_json(f"{SITE}/basketball/nba/scoreboard", params, "espn_nba_sb", ttl)

    def nba_summary(self, event_id: str, final: bool = True):
        return get_json(f"{SITE}/basketball/nba/summary", {"event": event_id}, "espn_nba_summary",
                        FINAL_TTL if final else LIVE_TTL)

    def nba_injuries(self, ttl: float = 600):
        return get_json(f"{SITE}/basketball/nba/injuries", None, "espn_nba_injuries", ttl)

    def nba_teams(self):
        return get_json(f"{SITE}/basketball/nba/teams", None, "espn_nba_teams", 86400)

    def nba_standings(self):
        return get_json(f"{WEB}/basketball/nba/standings", None, "espn_nba_standings", 3600)

    # ---------------- Tennis ----------------
    def tennis_scoreboard(self, tour: str, day: date | None = None, ttl: float | None = LIVE_TTL):
        params = {"dates": day.strftime("%Y%m%d")} if day else {}
        if day and day < date.today() - timedelta(days=10):
            ttl = FINAL_TTL
        return get_json(f"{SITE}/tennis/{tour}/scoreboard", params, f"espn_{tour}_sb", ttl)

    def tennis_summary(self, tour: str, event_id: str):
        return get_json(f"{SITE}/tennis/{tour}/summary", {"event": event_id}, f"espn_{tour}_summary", LIVE_TTL)


# ====================== parsers ======================

def parse_nba_scoreboard(sb: dict, snapshot_utc: str) -> pd.DataFrame:
    rows = []
    for e in sb.get("events", []):
        c = e["competitions"][0]
        teams = {t["homeAway"]: t for t in c["competitors"]}
        if set(teams) != {"home", "away"} or not all(t.get("team", {}).get("abbreviation") for t in teams.values()):
            continue  # All-Star / TBD fixtures carry no team abbreviation
        st = e["status"]["type"]
        season = e.get("season", {})
        rows.append({
            "espn_id": e["id"], "tip_utc": e["date"], "season": int(season.get("year", 0)) - 1,
            "game_type": SEASON_TYPES.get(season.get("type"), "other"),
            "home": tricode(teams["home"]["team"]["abbreviation"]), "away": tricode(teams["away"]["team"]["abbreviation"]),
            "home_name": teams["home"]["team"]["displayName"], "away_name": teams["away"]["team"]["displayName"],
            "state": st.get("state"), "completed": bool(st.get("completed")),
            "home_pts": float(teams["home"].get("score") or 0) if st.get("completed") else None,
            "away_pts": float(teams["away"].get("score") or 0) if st.get("completed") else None,
            "periods": e["status"].get("period"), "neutral_site": bool(c.get("neutralSite")),
            "snapshot_utc": snapshot_utc,
        })
    return pd.DataFrame(rows)


def _stat(stats: list, name: str):
    for s in stats:
        if s.get("name") == name:
            return s.get("displayValue")
    return None


def parse_nba_box(summary: dict) -> dict:
    """Team box totals (+ possessions), officials, venue city, and per-player minutes/plus-minus."""
    out = {"officials": "|".join(o.get("displayName", "") for o in summary.get("gameInfo", {}).get("officials", [])),
           "venue_city": summary.get("gameInfo", {}).get("venue", {}).get("address", {}).get("city")}
    for t in summary.get("boxscore", {}).get("teams", []):
        side = t.get("homeAway")
        st = t.get("statistics", [])
        try:
            fga = int(_stat(st, "fieldGoalsMade-fieldGoalsAttempted").split("-")[1])
            fg3a = int(_stat(st, "threePointFieldGoalsMade-threePointFieldGoalsAttempted").split("-")[1])
            fta = int(_stat(st, "freeThrowsMade-freeThrowsAttempted").split("-")[1])
            oreb = int(_stat(st, "offensiveRebounds"))
            tov = int(_stat(st, "totalTurnovers") or _stat(st, "turnovers"))
            paint = int(_stat(st, "pointsInPaint") or 0)
        except (AttributeError, TypeError, ValueError, IndexError):
            continue
        out.update({f"{side}_fga": fga, f"{side}_fg3a": fg3a, f"{side}_fta": fta, f"{side}_oreb": oreb,
                    f"{side}_tov": tov, f"{side}_paint_pts": paint,
                    f"{side}_poss": fga + 0.44 * fta - oreb + tov})
    players = []
    team_side = {t["team"]["abbreviation"]: t.get("homeAway") for t in summary.get("boxscore", {}).get("teams", [])}
    for team in summary.get("boxscore", {}).get("players", []):
        abbr = team["team"]["abbreviation"]
        for block in team.get("statistics", []):
            keys = block.get("keys", [])
            for a in block.get("athletes", []):
                vals = dict(zip(keys, a.get("stats", [])))
                if not vals or a.get("didNotPlay"):
                    continue
                try:
                    mins = float(vals.get("minutes") or 0)
                    pm = float(str(vals.get("plusMinus", "0")).replace("+", "") or 0)
                except ValueError:
                    continue
                players.append({"team": tricode(abbr), "side": team_side.get(abbr), "athlete_id": a["athlete"]["id"],
                                "player": a["athlete"]["displayName"], "minutes": mins, "plus_minus": pm,
                                "starter": bool(a.get("starter"))})
    out["players"] = players
    return out


def _athlete_id(ath: dict) -> str | None:
    """ESPN injury rows carry the INJURY record id at `id`; the athlete id only appears in the profile link
    (.../player/_/id/<athlete_id>/...) or headshot URL. Joining on the injury id silently matched nobody."""
    if ath.get("id"):
        return str(ath["id"])
    for url in [l.get("href", "") for l in ath.get("links", [])] + [str((ath.get("headshot") or {}).get("href", ""))]:
        m = re.search(r"/id/(\d+)", url) or re.search(r"/players/full/(\d+)\.", url)
        if m:
            return m.group(1)
    return None


def parse_nba_injuries(inj: dict, snapshot_utc: str) -> pd.DataFrame:
    rows = []
    for team in inj.get("injuries", []):
        for i in team.get("injuries", []):
            ath = i.get("athlete", {})
            team_abbr = (ath.get("team") or {}).get("abbreviation")
            from nba.teams import NAME_TO_TRI
            tri = tricode(team_abbr) if team_abbr else NAME_TO_TRI.get(team.get("displayName"))
            rows.append({"team_name": team.get("displayName"), "team": tri,
                         "athlete_id": _athlete_id(ath), "injury_id": str(i.get("id")), "player": ath.get("displayName"),
                         "status": i.get("status"), "report_utc": i.get("date"),
                         "detail": i.get("shortComment"), "snapshot_utc": snapshot_utc})
    return pd.DataFrame(rows)


def parse_tennis_scoreboard(sb: dict, tour: str, snapshot_utc: str) -> pd.DataFrame:
    """One row per singles match (scheduled, live or final)."""
    rows = []
    for ev in sb.get("events", []):
        for g in ev.get("groupings", []):
            # ATP scoreboard also carries women's draws at combined events (Slams, IW, Miami...)
            if g.get("grouping", {}).get("slug", "") != ("mens-singles" if tour == "atp" else "womens-singles"):
                continue
            for c in g.get("competitions", []):
                comps = sorted(c.get("competitors", []), key=lambda x: x.get("order", 9))
                if len(comps) != 2:
                    continue
                st = c.get("status", {}).get("type", {})
                note = " ".join(n.get("text", "") for n in c.get("notes", []))
                p = [x.get("athlete", {}) for x in comps]
                sets = [[ls.get("value") for ls in x.get("linescores", [])] for x in comps]
                rows.append({
                    "tour": tour, "espn_match_id": c["id"], "tournament": ev.get("name"),
                    "tournament_id": ev.get("id"), "tourney_start": ev.get("date"), "major": bool(ev.get("major")),
                    "start_utc": c.get("startDate") or c.get("date"), "venue": (c.get("venue") or {}).get("fullName"),
                    "round": (c.get("round") or {}).get("displayName"),
                    "p1_name": p[0].get("displayName"), "p2_name": p[1].get("displayName"),
                    "p1_espn_id": comps[0].get("id"), "p2_espn_id": comps[1].get("id"),
                    "p1_won": comps[0].get("winner"), "state": st.get("state"), "completed": bool(st.get("completed")),
                    "status_name": st.get("name"), "note": note,
                    "p1_sets": sets[0], "p2_sets": sets[1], "best_of": (c.get("format", {}).get("regulation", {}) or {}).get("periods"),
                    "snapshot_utc": snapshot_utc,
                })
    return pd.DataFrame(rows)


def daterange(start: date, end: date, step: int = 1):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=step)
