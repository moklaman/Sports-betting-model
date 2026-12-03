"""Import SofaScore Scraper exports into data/historical.db as SEPARATE tables (never touches events/results/odds).

Tables
  sofascore_events   source_event_id (SofaScore id), sport, tournament/season/category ids, start_utc, teams/players,
                     status, winner, export_file
  sofascore_odds     one row per (snapshot line x price field) - see normalizer.py for price_type rules
UNIQUE(source_event_id, provider_id, market_id, choice_group, choice, price_field, fetched_at_utc, key):
INSERT OR IGNORE, so re-importing an export never overwrites or duplicates a stored row.

Point-in-time access for backtests: `prices_known_before(decision_utc)` returns only `snapshot` rows whose
fetched_at_utc < decision time. `opening` and `prematch_unknown_time` rows have no time and are returned only by
`prices(price_types=...)` with an explicit opt-in; they are never treated as available at a known time.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from shared.paths import DATA
from .normalizer import iso, normalize_events, normalize_odds, read_export
from .validator import coverage, validate

DB = DATA / "historical.db"
DDL = """
CREATE TABLE IF NOT EXISTS sofascore_events (
  source_event_id TEXT PRIMARY KEY, sport TEXT, category_id INTEGER, tournament_id INTEGER, season_id INTEGER,
  stage_name TEXT, round_name TEXT, start_utc TEXT, status_type TEXT, status_code INTEGER, status_class TEXT,
  participants_home_id INTEGER, participants_home_name TEXT, participants_away_id INTEGER,
  participants_away_name TEXT, winner TEXT, slug TEXT, export_file TEXT);
CREATE TABLE IF NOT EXISTS sofascore_odds (
  source_event_id TEXT, source TEXT, key TEXT, provider_id INTEGER, provider_name TEXT, market TEXT,
  market_id INTEGER, market_name TEXT, market_group TEXT, market_period TEXT, choice_group TEXT, label TEXT,
  choice TEXT, side TEXT, price_field TEXT, price_type TEXT, odds_original TEXT, decimal_odds REAL,
  fetched_at_utc TEXT, price_timestamp_utc TEXT, timestamp_quality TEXT, is_live INTEGER, suspended INTEGER,
  change INTEGER, winning INTEGER, export_file TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS ux_sofascore_odds ON sofascore_odds(source_event_id, provider_id, market_id,
  IFNULL(choice_group, ''), choice, price_field, IFNULL(fetched_at_utc, ''), key);
"""


def _insert(con, table: str, df: pd.DataFrame) -> int:
    cols = list(df.columns)
    before = con.total_changes
    con.executemany(f"INSERT OR IGNORE INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    df.astype(object).where(df.notna(), None).itertuples(index=False, name=None))
    return con.total_changes - before


def import_exports(odds_path: str | Path, events_path: str | Path, db: Path = DB, dry_run: bool = False) -> dict:
    ev = normalize_events(read_export(events_path), Path(events_path).name)
    raw = read_export(odds_path)
    checks, ok = validate(raw, ev)
    out = {"checks": checks, "passed": ok}
    if not ok:
        return out
    long = normalize_odds(raw, ev, Path(odds_path).name)
    out["coverage"] = coverage(long, ev)
    out["price_types"] = long.price_type.value_counts().to_dict()
    if dry_run:
        return out
    ev = ev.assign(start_utc=iso(ev.start_utc))
    with sqlite3.connect(db) as con:
        con.executescript(DDL)
        out["events_inserted"] = _insert(con, "sofascore_events", ev)
        out["odds_inserted"] = _insert(con, "sofascore_odds", long)
    return out


def prices_known_before(decision_utc: str, sport: str | None = None, db: Path = DB) -> pd.DataFrame:
    """Leakage-safe: only timestamped pre-match snapshots read strictly before `decision_utc`."""
    q = ("SELECT o.*, e.sport, e.start_utc FROM sofascore_odds o JOIN sofascore_events e USING(source_event_id) "
         "WHERE o.price_type='snapshot'")
    args = []
    if sport:
        q += " AND e.sport=?"
        args.append(sport)
    with sqlite3.connect(db) as con:
        d = pd.read_sql(q, con, params=args)
    cut = pd.Timestamp(decision_utc)
    cut = cut.tz_localize("UTC") if cut.tz is None else cut.tz_convert("UTC")
    f, st = pd.to_datetime(d.fetched_at_utc, utc=True), pd.to_datetime(d.start_utc, utc=True)
    return d[(f < cut) & (f < st)]   # compared as datetimes, never as text


def prices(price_types: tuple[str, ...], sport: str | None = None, db: Path = DB) -> pd.DataFrame:
    """Explicit opt-in for untimed price types (opening / prematch_unknown_time). Caller must label them."""
    q = (f"SELECT o.*, e.sport, e.start_utc FROM sofascore_odds o JOIN sofascore_events e USING(source_event_id) "
         f"WHERE o.price_type IN ({','.join('?' * len(price_types))})")
    args = list(price_types)
    if sport:
        q += " AND e.sport=?"
        args.append(sport)
    with sqlite3.connect(db) as con:
        return pd.read_sql(q, con, params=args)
