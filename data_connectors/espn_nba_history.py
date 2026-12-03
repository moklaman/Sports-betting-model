"""ESPN historical NBA games + free historical moneyline odds (open / close) -> local cache + CSVs.

Games:  site.api.espn.com/.../basketball/nba/scoreboard?dates=YYYYMMDD  (ET game date)
Odds:   sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{id}/competitions/{id}/odds
        One item per sportsbook ("provider") with homeTeamOdds/awayTeamOdds.{open,close,current}.moneyLine.
        Verified Dec 2026: 2023-24 regular season ~12 US books; 2024 playoffs -> 2024-25 ESPN BET only;
        2025-26 onward DraftKings only. NO Pinnacle, NO timestamps. "Live Odds" providers are in-play -> dropped.

Price typing (never mixed):
  open   = the book's opening line   (time UNKNOWN; before tip by ESPN semantics)
  close  = the book's closing line   (time UNKNOWN; last pre-tip line by ESPN semantics)
Both are stored with price_timestamp_utc = NaN and timestamp_quality = "unknown".

Outputs (gitignored, reproducible from the raw cache under data/cache/):
  data/processed/nba/espn_hist_games.csv   one row per game (espn_id, tip_utc, date_et, date_aedt, teams, scores)
  data/processed/nba/espn_hist_odds.csv    long: espn_id, book_id, book, side, price_type, american, decimal

  python -m data_connectors.espn_nba_history --start 2023-10-01 --end 2026-12-03 --workers 6
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from shared.paths import PROCESSED, ensure
from .espn_client import EspnClient, parse_nba_scoreboard
from .http import get_json

CORE = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba"
SEASON_MONTHS = {10, 11, 12, 1, 2, 3, 4, 5, 6}


def american_to_decimal(a) -> float:
    try:
        a = float(str(a).replace("+", ""))
    except (TypeError, ValueError):
        return np.nan
    if a >= 100:
        return 1 + a / 100
    if a <= -100:
        return 1 + 100 / -a
    return np.nan


def _ml(block: dict):
    ml = (block or {}).get("moneyLine") or {}
    am = ml.get("american") or ml.get("alternateDisplayValue")
    return am, american_to_decimal(am)


def parse_odds(eid: str, payload: dict) -> list[dict]:
    rows = []
    for it in payload.get("items", []):
        prov = it.get("provider", {}) or {}
        name = str(prov.get("name", ""))
        if "live" in name.lower():
            continue  # in-play prices, never pre-match
        for side in ("home", "away"):
            t = it.get(f"{side}TeamOdds", {}) or {}
            for ptype in ("open", "close"):
                am, dec = _ml(t.get(ptype))
                if dec == dec:
                    rows.append({"espn_id": eid, "book_id": str(prov.get("id")), "book": name, "side": side,
                                 "price_type": ptype, "american": am, "decimal": round(dec, 4),
                                 "price_timestamp_utc": np.nan, "timestamp_quality": "unknown",
                                 "source": "espn_core_odds", "market": "h2h"})
    return rows


def games(start: date, end: date, workers: int = 6) -> pd.DataFrame:
    cli = EspnClient()
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    days = [d for d in days if d.month in SEASON_MONTHS]

    def one(d):
        ttl = None if d < date.today() - timedelta(days=2) else 300
        try:
            sb, meta = cli.nba_scoreboard(d, ttl=ttl)
            return parse_nba_scoreboard(sb, meta["fetched_utc"])
        except RuntimeError as e:
            print(f"[espn hist] scoreboard {d}: {e}")
            return pd.DataFrame()

    with ThreadPoolExecutor(workers) as ex:
        frames = list(ex.map(one, days))
    g = pd.concat([f for f in frames if not f.empty], ignore_index=True).drop_duplicates("espn_id")
    g["tip_utc"] = pd.to_datetime(g.tip_utc, utc=True)
    g["date_et"] = g.tip_utc.dt.tz_convert("America/New_York").dt.date
    g["date_aedt"] = g.tip_utc.dt.tz_convert("Australia/Sydney").dt.date
    return g.sort_values("tip_utc").reset_index(drop=True)


def odds(event_ids: list[str], workers: int = 6) -> tuple[pd.DataFrame, list[str]]:
    failed = []

    def one(eid):
        try:
            p, _ = get_json(f"{CORE}/events/{eid}/competitions/{eid}/odds", {"limit": 100}, "espn_nba_odds", None)
            return parse_odds(eid, p)
        except RuntimeError as e:
            failed.append(f"{eid}: {e}")
            return []

    with ThreadPoolExecutor(workers) as ex:
        rows = [r for rs in ex.map(one, event_ids) for r in rs]
    return pd.DataFrame(rows), failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2023-10-01")
    ap.add_argument("--end", default=date.today().isoformat())
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    s, e = (datetime.strptime(x, "%Y-%m-%d").date() for x in (a.start, a.end))
    g = games(s, e, a.workers)
    out = ensure(PROCESSED / "nba")
    g.to_csv(out / "espn_hist_games.csv", index=False)
    done = g[g.completed.astype(bool) & g.game_type.isin(["regular", "playoffs", "playin"])]
    o, failed = odds(done.espn_id.astype(str).tolist(), a.workers)
    o.to_csv(out / "espn_hist_odds.csv", index=False)
    (out / "espn_hist_odds_failed.txt").write_text("\n".join(failed))
    have = o.espn_id.nunique() if not o.empty else 0
    print(f"[espn hist] games {len(g):,} (completed reg/PO/play-in {len(done):,}); with odds {have:,}; "
          f"rows {len(o):,}; failed {len(failed)}")


if __name__ == "__main__":
    main()
