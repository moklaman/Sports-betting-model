"""Unified local historical database (SQLite, data/historical.db, gitignored, rebuilt from cached sources).

Tables
  events   event_id, sport (nba|atp|wta), competition, start_utc, date_et, date_aedt, side1, side2,
           source, model_key (NBA: date_et|home|away ; tennis: our match_key or NULL if unmatched)
  results  event_id, winner_side (1|2), score1, score2, outcome_type, sets_completed
  odds     event_id, source, bookmaker, market, side (1|2), price_type, decimal, price_timestamp_utc,
           timestamp_quality
side1 = home team (NBA) / tennis player p1 in OUR orientation (unmatched tennis rows: tennis-data winner).

Price types are never merged or overwritten:
  open                      ESPN opening line, time unknown (NBA)
  close                     ESPN closing line, time unknown (NBA)
  prematch_unknown_time     tennis-data.co.uk pre-match price (B365, PS, BFE), time not published
  aggregate_max / _avg      tennis-data Oddsportal max / average across books (not a single bookmaker)
Non-bookmakers on ESPN (accuscore, betegy - prediction services) and in-play "Live Odds" feeds are excluded.

  python -m sim.history_db
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from shared.paths import DATA, EXTERNAL, PROCESSED

DB = DATA / "historical.db"
NOT_BOOKS = {"accuscore", "betegy"}
TD_BOOKS = {"b365": ("bet365", "prematch_unknown_time"), "ps": ("pinnacle", "prematch_unknown_time"),
            "bfe": ("betfair_exchange", "prematch_unknown_time"), "max": ("oddsportal_max", "aggregate_max"),
            "avg": ("oddsportal_avg", "aggregate_avg")}


def nba_frames():
    g = pd.read_csv(PROCESSED / "nba" / "espn_hist_games.csv", dtype={"espn_id": str})
    g = g[g.game_type.isin(["regular", "playoffs", "playin"])]
    o = pd.read_csv(PROCESSED / "nba" / "espn_hist_odds.csv", dtype={"espn_id": str, "book_id": str})
    o = o[~o.book.str.lower().isin(NOT_BOOKS)]
    g["event_id"] = "nba:" + g.espn_id
    ev = pd.DataFrame({"event_id": g.event_id, "sport": "nba", "competition": "NBA " + g.game_type,
                       "start_utc": g.tip_utc, "date_et": g.date_et, "date_aedt": g.date_aedt,
                       "side1": g.home, "side2": g.away, "source": "espn",
                       "model_key": g.date_et.astype(str) + "|" + g.home + "|" + g.away})
    done = g[g.completed.astype(bool)]
    res = pd.DataFrame({"event_id": done.event_id, "winner_side": np.where(done.home_pts > done.away_pts, 1, 2),
                        "score1": done.home_pts, "score2": done.away_pts, "outcome_type": "completed",
                        "sets_completed": np.nan})
    od = pd.DataFrame({"event_id": "nba:" + o.espn_id, "source": "espn_core_odds", "bookmaker": o.book,
                       "market": "h2h", "side": np.where(o.side == "home", 1, 2), "price_type": o.price_type,
                       "decimal": o.decimal, "price_timestamp_utc": None, "timestamp_quality": "unknown"})
    od = od.drop_duplicates(["event_id", "bookmaker", "side", "price_type"])
    return ev, res, od


def tennis_frames(tour: str):
    from data_connectors.tennis_data_odds import load_files
    td = load_files(tour)
    j = pd.read_csv(EXTERNAL / "odds" / f"tennis_{tour}.csv")
    m = pd.read_csv(PROCESSED / "tennis" / f"{tour}_matches.csv", low_memory=False,
                    usecols=["match_key", "p1_name", "p2_name", "y", "outcome_type", "est_date", "tourney_name"])
    td = td.reset_index(drop=True)
    td["td_row"] = td.index
    key = td.Date.dt.strftime("%Y%m%d") + "|" + td.Winner.astype(str) + "|" + td.Loser.astype(str)
    td["event_id"] = f"{tour}:" + key
    jk = j.assign(k=pd.to_datetime(j.date).dt.strftime("%Y%m%d") + "|" + j.td_winner + "|" + j.td_loser)
    td = td.merge(jk[["k", "event_key", "td_winner_is_p1", "sets_completed"]].rename(columns={"k": "key"}),
                  left_on=key.values, right_on="key", how="left")
    td = td.drop_duplicates("event_id")
    w_is_1 = td.td_winner_is_p1.fillna(True).astype(bool)
    start = td.Date.dt.tz_localize("UTC")
    ev = pd.DataFrame({"event_id": td.event_id, "sport": tour, "competition": td.Tournament,
                       "start_utc": start.astype(str), "date_et": td.Date.dt.date, "date_aedt": td.Date.dt.date,
                       "side1": np.where(w_is_1, td.Winner, td.Loser), "side2": np.where(w_is_1, td.Loser, td.Winner),
                       "source": "tennis-data.co.uk", "model_key": td.event_key})
    res = pd.DataFrame({"event_id": td.event_id, "winner_side": np.where(w_is_1, 1, 2), "score1": np.nan,
                        "score2": np.nan, "outcome_type": td.Comment.str.lower(), "sets_completed": td.sets_completed})
    rows = []
    for k, (book, ptype) in TD_BOOKS.items():
        col = {"b365": "B365", "ps": "PS", "bfe": "BFE", "max": "Max", "avg": "Avg"}[k]
        if f"{col}W" not in td:
            continue
        w = pd.to_numeric(td[f"{col}W"], errors="coerce")
        lo = pd.to_numeric(td[f"{col}L"], errors="coerce")
        for side, price in ((1, np.where(w_is_1, w, lo)), (2, np.where(w_is_1, lo, w))):
            rows.append(pd.DataFrame({"event_id": td.event_id, "source": "tennis-data.co.uk", "bookmaker": book,
                                      "market": "h2h", "side": side, "price_type": ptype, "decimal": price,
                                      "price_timestamp_utc": None, "timestamp_quality": "unknown (date only)"}))
    od = pd.concat(rows, ignore_index=True)
    od = od[od.decimal > 1]
    return ev, res, od


def build() -> dict:
    parts = [nba_frames()] + [tennis_frames(t) for t in ("atp", "wta")]
    ev = pd.concat([p[0] for p in parts], ignore_index=True)
    res = pd.concat([p[1] for p in parts], ignore_index=True)
    od = pd.concat([p[2] for p in parts], ignore_index=True)
    for c in ("date_et", "date_aedt", "start_utc"):
        ev[c] = ev[c].astype(str)
    with sqlite3.connect(DB) as con:  # rebuild OUR tables only; sofascore_* tables (separate source) are kept
        for t in ("events", "results", "odds"):
            con.execute(f"DROP TABLE IF EXISTS {t}")
        ev.to_sql("events", con, index=False)
        res.to_sql("results", con, index=False)
        od.to_sql("odds", con, index=False)
        con.execute("CREATE INDEX ix_odds ON odds(event_id)")
        con.execute("CREATE UNIQUE INDEX ux_odds ON odds(event_id, source, bookmaker, side, price_type)")
    stats = {"events": ev.groupby("sport").size().to_dict(), "odds_rows": od.merge(ev[["event_id", "sport"]])
             .groupby(["sport", "bookmaker", "price_type"]).size().to_dict()}
    print(f"[history_db] {DB}: events {stats['events']}, odds rows {len(od):,}")
    return stats


def load(sql: str) -> pd.DataFrame:
    with sqlite3.connect(DB) as con:
        return pd.read_sql(sql, con)


if __name__ == "__main__":
    build()
