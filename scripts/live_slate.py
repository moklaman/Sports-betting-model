"""Live slate verification (run FIRST, before any scan). Zero Odds API credits.

  python -m scripts.live_slate            # compact tables
  python -m scripts.live_slate --json     # one JSON object (for agents)

Checks: ESPN NBA board (ET + AEDT dates), ESPN ATP/WTA boards, ESPN NBA injury feed (age + teams on the
board), Odds API /sports (active keys) and /events (both free). Exit code 1 if a feed is unreachable.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

import pandas as pd

from data_connectors import slate
from data_connectors.espn_client import EspnClient, parse_nba_injuries, tricode
from data_connectors.odds_api_client import OddsApiClient


def run(as_json: bool = False) -> dict:
    now = datetime.now(timezone.utc)
    out: dict = {"now_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "now_ET": now.astimezone(slate.ET).strftime("%Y-%m-%d %H:%M"),
                 "now_AEDT": now.astimezone(slate.SYD).strftime("%Y-%m-%d %H:%M"),
                 "espn_dates_queried": [d.isoformat() for d in slate.board_dates(now)], "errors": []}
    tables = {}

    try:
        nba, stamps = slate.nba_board(now)
        out["nba_fetched_utc"] = max(stamps) if stamps else None
        cols = ["start_ET", "start_AEDT", "away", "home", "status"]
        nba = nba.rename(columns={"status_name": "status"}) if "status_name" in nba else nba
        tables["NBA (ESPN)"] = nba[[c for c in cols if c in nba]] if not nba.empty else nba
        out["nba_games"] = len(nba)
    except Exception as e:  # noqa: BLE001 - report every feed failure, keep checking others
        out["errors"].append(f"espn nba: {e}")
        nba = pd.DataFrame()

    try:
        raw, meta = EspnClient().nba_injuries()
        inj = parse_nba_injuries(raw, meta["fetched_utc"])
        teams = set(nba.home) | set(nba.away) if not nba.empty else set()
        on = inj[inj.team.isin(teams)]
        age = (now - pd.Timestamp(meta["fetched_utc"])).total_seconds() / 60
        latest = pd.to_datetime(inj.report_utc, utc=True, errors="coerce").max()
        out["injury_feed"] = {"fetched_utc": meta["fetched_utc"], "age_min": round(age, 1), "rows": len(inj),
                              "latest_report_utc": str(latest), "rows_for_board_teams": len(on),
                              "out_or_doubtful": int(on.status.str.contains("Out|Doubtful", case=False, na=False).sum()),
                              "gtd_or_questionable": int(on.status.str.contains("Day|Question|Game", case=False, na=False).sum())}
        flagged = on[on.status.str.contains("Day|Question|Game|Doubtful", case=False, na=False)]
        tables["NBA questionable/GTD/doubtful on board teams"] = flagged[["team", "player", "status"]]
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"espn injuries: {e}")

    for tour in ("atp", "wta"):
        try:
            t, stamps = slate.tennis_board(tour, now)
            out[f"{tour}_fetched_utc"] = max(stamps) if stamps else None
            out[f"{tour}_matches"] = len(t)
            if not t.empty:
                tables[f"{tour.upper()} (ESPN)"] = t[["start_ET", "start_AEDT", "tournament", "round", "p1_name", "p2_name", "state"]]
        except Exception as e:  # noqa: BLE001
            out["errors"].append(f"espn {tour}: {e}")

    try:
        cli = OddsApiClient()
        keys = [s["key"] for s in cli.sports() if s.get("active") and
                (s["key"] == "basketball_nba" or s["key"].startswith(("tennis_atp", "tennis_wta")))]
        out["odds_active_keys"] = keys
        for k in keys:
            ev = slate.odds_board(k, now)
            out[f"odds_events_{k}"] = len(ev)
            if not ev.empty:
                tables[f"Odds API events: {k}"] = ev[["start_ET", "start_AEDT", "away_team", "home_team"]]
        if not nba.empty and "odds_events_basketball_nba" in out:
            ev = slate.odds_board("basketball_nba", now)
            from nba.teams import NAME_TO_TRI
            pairs = {(NAME_TO_TRI.get(a), NAME_TO_TRI.get(h)) for a, h in zip(ev.away_team, ev.home_team)}
            out["nba_espn_vs_odds_unmatched"] = [f"{a}@{h}" for a, h in zip(nba.away, nba.home) if (a, h) not in pairs]
        out["odds_quota"] = cli.last_quota
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"odds api: {e}")

    if as_json:
        out["tables"] = {k: v.to_dict(orient="records") for k, v in tables.items()}
        print(json.dumps(out, default=str))
    else:
        head = {k: v for k, v in out.items() if not isinstance(v, (dict, list)) or k in ("espn_dates_queried", "errors", "odds_active_keys", "nba_espn_vs_odds_unmatched")}
        print(json.dumps(head, default=str))
        if "injury_feed" in out:
            print("injury_feed", json.dumps(out["injury_feed"]))
        for name, df in tables.items():
            print(f"\n## {name} ({len(df)})")
            print(df.to_markdown(index=False) if not df.empty else "(none)")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    r = run(ap.parse_args().json)
    sys.exit(1 if r["errors"] else 0)
