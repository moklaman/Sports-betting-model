"""Prospective, timestamped pre-match odds archive: data/odds_archive.db (SQLite, gitignored, append-only).

Tables
  snapshots   one row per (fetch, event, bookmaker, market, outcome[, point], price_type)
              fetched_utc / fetched_sydney = when WE read the price (the only timestamp we can vouch for)
              book_last_update_utc        = the source's own last-update time, when it gives one (Odds API)
              is_prematch                 = fetched_utc < commence_utc at fetch time (0 = in-play / started)
              slot                        = schedule slot the fetch served for THIS event ("T-5", "T-360", "adhoc")
              price_type                  = "observed" (price on offer at fetched_utc)
                                            | "source_labelled_open" (ESPN's own 'open' line: time unknown)
              No row is ever typed opening/closing. A "final pre-match" price is derived at analysis time as the
              last observed pre-match snapshot, and always reported with its lead time.
  events      registry per (source, source_event_id): sport, competition, participants, latest commence time
  fetch_log   every request: source, sport_key, slot(s), status, rows inserted, credits cost/remaining, error
  predictions / paper_bets / results     written by markets/prospective.py
UNIQUE indexes + INSERT OR IGNORE: re-running a fetch or re-importing never duplicates or overwrites a row.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from shared.paths import DATA, ROOT

DB = DATA / "odds_archive.db"
CONFIG = ROOT / "config" / "collection.json"
SYDNEY = "Australia/Sydney"

DDL = """
CREATE TABLE IF NOT EXISTS snapshots (
  source TEXT NOT NULL, source_event_id TEXT NOT NULL, sport TEXT, sport_key TEXT, competition TEXT,
  participant_home TEXT, participant_away TEXT, commence_utc TEXT, market TEXT NOT NULL, outcome TEXT NOT NULL,
  point REAL, bookmaker TEXT NOT NULL, bookmaker_title TEXT, decimal_odds REAL NOT NULL, original_odds TEXT,
  book_last_update_utc TEXT, fetched_utc TEXT NOT NULL, fetched_sydney TEXT NOT NULL, is_prematch INTEGER NOT NULL,
  minutes_to_start REAL, slot TEXT, price_type TEXT NOT NULL, is_sharp INTEGER, is_exchange INTEGER);
CREATE UNIQUE INDEX IF NOT EXISTS ux_snap ON snapshots(source, source_event_id, bookmaker, market, outcome,
  IFNULL(point, -9999), fetched_utc, price_type);
CREATE INDEX IF NOT EXISTS ix_snap_event ON snapshots(source_event_id, fetched_utc);
CREATE TABLE IF NOT EXISTS events (
  source TEXT NOT NULL, source_event_id TEXT NOT NULL, sport TEXT, sport_key TEXT, competition TEXT,
  participant_home TEXT, participant_away TEXT, commence_utc TEXT, first_seen_utc TEXT, last_seen_utc TEXT,
  PRIMARY KEY (source, source_event_id));
CREATE TABLE IF NOT EXISTS fetch_log (
  fetched_utc TEXT, source TEXT, sport_key TEXT, slots TEXT, status TEXT, events_returned INTEGER,
  rows_inserted INTEGER, credits_cost INTEGER, credits_remaining INTEGER, error TEXT);
"""


def load_config() -> dict:
    return json.loads(CONFIG.read_text())


def now_utc() -> pd.Timestamp:
    return pd.Timestamp(datetime.now(timezone.utc)).floor("s")


def iso(t) -> str | None:
    t = pd.Timestamp(t) if t is not None and t == t else None
    if t is None:
        return None
    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def sydney(t) -> str:
    return pd.Timestamp(t).tz_convert(SYDNEY).strftime("%Y-%m-%dT%H:%M:%S%z")


@contextmanager
def connect(db=None):
    db = db or DB
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.executescript(DDL)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def slot_for(minutes_to_start: float, offsets, tol: dict) -> str:
    """Nearest configured slot whose window contains minutes_to_start, else 'adhoc' / 'inplay'."""
    if minutes_to_start is None or minutes_to_start != minutes_to_start:
        return "adhoc"
    if minutes_to_start <= 0:
        return "inplay"
    best = None
    for o in offsets:
        t = float(tol.get(str(o), max(2, 0.2 * o)))
        if abs(minutes_to_start - o) <= t and (best is None or abs(minutes_to_start - o) < abs(minutes_to_start - best)):
            best = o
    return f"T-{best}" if best is not None else "adhoc"


def write_snapshots(rows: pd.DataFrame, db=None) -> int:
    """rows: the snapshots columns (see DDL). Refuses synthetic data. Returns rows inserted."""
    if rows.empty:
        return 0
    if "synthetic" in rows and rows.synthetic.astype(bool).any():
        raise ValueError("synthetic odds must never enter the archive")
    cols = ["source", "source_event_id", "sport", "sport_key", "competition", "participant_home", "participant_away",
            "commence_utc", "market", "outcome", "point", "bookmaker", "bookmaker_title", "decimal_odds",
            "original_odds", "book_last_update_utc", "fetched_utc", "fetched_sydney", "is_prematch",
            "minutes_to_start", "slot", "price_type", "is_sharp", "is_exchange"]
    r = rows.reindex(columns=cols)
    bad = r.decimal_odds.isna() | (r.decimal_odds <= 1) | r.fetched_utc.isna()
    r = r[~bad]
    with connect(db) as con:
        before = con.total_changes
        con.executemany(f"INSERT OR IGNORE INTO snapshots ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                        r.astype(object).where(r.notna(), None).itertuples(index=False, name=None))
        n = con.total_changes - before
        ev = r.drop_duplicates("source_event_id")
        for e in ev.itertuples(index=False):
            con.execute("""INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(source, source_event_id) DO UPDATE SET commence_utc=excluded.commence_utc,
                last_seen_utc=excluded.last_seen_utc""",
                        (e.source, e.source_event_id, e.sport, e.sport_key, e.competition, e.participant_home,
                         e.participant_away, e.commence_utc, e.fetched_utc, e.fetched_utc))
    return n


def log_fetch(source, sport_key, slots, status, events_returned=0, rows_inserted=0, cost=0, remaining=None,
              error=None, db=None, at=None):
    with connect(db) as con:
        con.execute("INSERT INTO fetch_log VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (iso(at or now_utc()), source, sport_key, slots, status, events_returned, rows_inserted, cost,
                     remaining, (error or "")[:500]))


def read(sql: str, params=(), db=None) -> pd.DataFrame:
    db = db or DB      # resolved at call time (tests point DB at a temp file)
    if not db.exists():
        return pd.DataFrame()
    with connect(db) as con:
        return pd.read_sql(sql, con, params=params)


# ------------------------------------------------------------------ sources

def odds_api_rows(long: pd.DataFrame, fetched: pd.Timestamp, offsets, tol, sport: str) -> pd.DataFrame:
    """Odds API long frame (odds_api_client.to_long) -> archive rows."""
    if long.empty:
        return pd.DataFrame()
    start = pd.to_datetime(long.commence_time, utc=True)
    mins = (start - fetched).dt.total_seconds() / 60
    return pd.DataFrame({
        "source": "odds_api", "source_event_id": long.event_id, "sport": sport, "sport_key": long.sport_key,
        "competition": long.get("sport_title", long.sport_key), "participant_home": long.home_team,
        "participant_away": long.away_team, "commence_utc": start.map(iso), "market": long.market,
        "outcome": long.outcome, "point": pd.to_numeric(long.point, errors="coerce"), "bookmaker": long.book,
        "bookmaker_title": long.book_title, "decimal_odds": long.price.astype(float), "original_odds": long.price.astype(str),
        "book_last_update_utc": long.book_last_update, "fetched_utc": iso(fetched), "fetched_sydney": sydney(fetched),
        "is_prematch": (mins > 0).astype(int), "minutes_to_start": mins.round(2),
        "slot": [slot_for(m, offsets, tol) for m in mins], "price_type": "observed",
        "is_sharp": long.is_sharp.astype(int), "is_exchange": long.is_exchange.astype(int),
        "synthetic": long.get("synthetic", False)})


def espn_nba_rows(eid: str, game: dict, payload: dict, fetched: pd.Timestamp, offsets, tol) -> pd.DataFrame:
    """ESPN core odds for one upcoming NBA game -> 'observed' (current) + 'source_labelled_open' rows."""
    from data_connectors.espn_nba_history import american_to_decimal
    start = pd.Timestamp(game["tip_utc"])
    start = start.tz_localize("UTC") if start.tzinfo is None else start
    mins = (start - fetched).total_seconds() / 60
    rows = []
    for it in payload.get("items", []):
        prov = (it.get("provider") or {}).get("name", "")
        if not prov or "live" in prov.lower():
            continue
        for side, team in (("home", game["home"]), ("away", game["away"])):
            t = it.get(f"{side}TeamOdds") or {}
            for ptype, block in (("observed", t.get("current")), ("source_labelled_open", t.get("open"))):
                ml = (block or {}).get("moneyLine")
                am = ml.get("american") if isinstance(ml, dict) else ml
                if ptype == "observed" and am is None:
                    am = t.get("moneyLine")  # top-level = current line on ESPN
                dec = american_to_decimal(am)
                if dec != dec:
                    continue
                rows.append({"source": "espn_nba", "source_event_id": str(eid), "sport": "nba",
                             "sport_key": "basketball_nba", "competition": "NBA", "participant_home": game["home"],
                             "participant_away": game["away"], "commence_utc": iso(start), "market": "h2h",
                             "outcome": team, "point": np.nan, "bookmaker": prov.lower().replace(" ", "_"),
                             "bookmaker_title": prov, "decimal_odds": round(dec, 4), "original_odds": str(am),
                             "book_last_update_utc": None, "fetched_utc": iso(fetched), "fetched_sydney": sydney(fetched),
                             "is_prematch": int(mins > 0), "minutes_to_start": round(mins, 2),
                             "slot": slot_for(mins, offsets, tol) if ptype == "observed" else "n/a (time unknown)",
                             "price_type": ptype, "is_sharp": 0, "is_exchange": 0})
    return pd.DataFrame(rows)


def backfill_legacy_snapshots(db=None) -> dict:
    """Import data/odds_snapshots/<sport>.csv (written by find_edges) as 'observed' odds_api rows. The CSVs are
    left untouched; INSERT OR IGNORE makes this idempotent. snapshot_utc there = our fetch time."""
    from data_connectors.odds_api_client import to_long  # noqa: F401  (same column layout)
    cfg = load_config()["sources"]["odds_api"]
    out = {}
    for f in sorted((DATA / "odds_snapshots").glob("*.csv")):
        long = pd.read_csv(f, dtype={"event_id": str})
        long = long[~long.synthetic.astype(str).str.lower().eq("true")]
        sport = "nba" if f.stem == "nba" else f.stem.replace("tennis_", "")
        n = 0
        for snap, g in long.groupby("snapshot_utc"):
            fetched = pd.Timestamp(snap)
            n += write_snapshots(odds_api_rows(g.drop(columns=["synthetic"]), fetched, cfg["offsets"],
                                               cfg["tolerance_minutes"], sport), db)
            log_fetch("odds_api", f"backfill:{f.name}", "", "backfill", g.event_id.nunique(), n, 0, None,
                      "imported from legacy snapshot CSV", db, at=fetched)
        out[f.name] = n
    return out
