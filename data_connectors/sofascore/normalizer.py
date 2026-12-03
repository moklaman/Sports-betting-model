"""SofaScore Scraper export rows -> our long odds schema, with conservative price-timing classes.

Input: the scraper's normalized `odds` dataset (`ssc export --dataset odds`, schema v1, OddsLine) and its
`events` dataset. One OddsLine = one outcome of one market of ONE snapshot read from ONE provider. Each line
carries two prices:
  decimal          the provider's price at the moment of the read (`fetched_at_utc`)
  initial_decimal  the provider's OPENING price as labelled by SofaScore (`initialFractionalValue`), no time

Classification (never inferred from position in a series - the first snapshot is NOT "opening", the last is NOT
"closing"):
  live                   market flagged is_live
  opening                initial_decimal of a pre-match market: SofaScore labels it the opening price.
                         timestamp_quality = "source_labelled_opening_time_unknown"
  snapshot               decimal of a pre-match market read BEFORE the scheduled start (fetched_at < start_utc):
                         a genuine timestamped observation, usable point-in-time
  prematch_unknown_time  decimal of a pre-match (is_live False) market read AT/AFTER the start, or with no
                         fetched_at / start time: the last pre-match price, but when it was set is unknown.
                         It is NOT called "closing" (no evidence of when the market was suspended)
  unknown                is_live missing and the read time does not settle it
Nothing is filled in: a missing provider name stays NULL (provider_id kept), a missing timestamp stays NULL.
Bookmakers are never merged.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ODDS_COLS = ["event_id", "key", "provider_id", "provider_name", "fetched_at_utc", "market_id", "market_name",
             "market_group", "market_period", "choice_group", "label", "is_live", "suspended", "choice",
             "fractional", "decimal", "initial_fractional", "initial_decimal", "change", "winning"]
EVENT_COLS = ["id", "sport", "category_id", "tournament_id", "season_id", "stage_name", "round_name", "start_utc",
              "status_type", "status_code", "status_class", "participants_home_id", "participants_home_name",
              "participants_away_id", "participants_away_name", "winner", "slug"]
# SofaScore category names for tennis tours (docs/status-matrix of the scraper: tournament.category.name)
TENNIS_CATEGORIES = {"ATP": "atp", "WTA": "wta"}
H2H_CHOICES = {"1": "home", "2": "away"}


def _flatten(rec: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in rec.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, key + "_"))
        else:
            out[key] = v
    return out


def read_export(path: str | Path) -> pd.DataFrame:
    """CSV, JSONL (nested records are flattened with "_", as the scraper's CSV does) or Parquet."""
    p = Path(path)
    if p.suffix == ".jsonl":
        with p.open() as fh:
            return pd.DataFrame([_flatten(json.loads(line)) for line in fh if line.strip()])
    if p.suffix == ".parquet":
        return pd.read_parquet(p)
    return pd.read_csv(p, dtype={"fractional": str, "initial_fractional": str, "choice": str, "choice_group": str})


def _bool(s: pd.Series) -> pd.Series:
    m = {"true": True, "false": False, "1": True, "0": False}
    return s.map(lambda v: v if isinstance(v, bool) else m.get(str(v).strip().lower(), np.nan))


def frac_to_decimal(f) -> float:
    try:
        a, b = str(f).split("/")
        return round(1 + float(a) / float(b), 3) if float(b) else np.nan
    except (ValueError, TypeError):
        return np.nan


def normalize_events(ev: pd.DataFrame, export_file: str = "") -> pd.DataFrame:
    missing = [c for c in ("id", "start_utc", "participants_home_name", "participants_away_name") if c not in ev]
    if missing:
        raise ValueError(f"events export lacks columns {missing}")
    e = ev.reindex(columns=EVENT_COLS).copy()
    e["source_event_id"] = e.id.astype("Int64").astype(str)
    e["start_utc"] = pd.to_datetime(e.start_utc, utc=True, errors="coerce")
    e["export_file"] = export_file
    return e.drop(columns=["id"])


def classify(o: pd.DataFrame, start_utc: pd.Series) -> pd.DataFrame:
    """Long rows: one per (snapshot line, price field) with price_type + timestamp_quality."""
    fetched = pd.to_datetime(o.fetched_at_utc, utc=True, errors="coerce")
    live = _bool(o.is_live)
    before = fetched.notna() & start_utc.notna() & (fetched < start_utc)
    cur = np.select([live == True, (live == False) & before, live == False],  # noqa: E712
                    ["live", "snapshot", "prematch_unknown_time"], "unknown")
    cur_q = np.select([cur == "snapshot", fetched.isna()],
                      ["fetched_at_utc (read time, before start)", "no read time"], "read after start: price time unknown")
    base = o.assign(fetched_at_utc=fetched, is_live=live)
    a = base.assign(price_field="decimal", price_type=cur, timestamp_quality=cur_q,
                    odds_original=o.fractional, decimal_odds=pd.to_numeric(o.decimal, errors="coerce"),
                    price_timestamp_utc=np.where(cur == "snapshot", fetched, pd.NaT))
    init_type = np.where(live == True, "live", np.where(live == False, "opening", "unknown"))  # noqa: E712
    b = base.assign(price_field="initial_decimal", price_type=init_type,
                    timestamp_quality="source_labelled_opening_time_unknown",
                    odds_original=o.initial_fractional, decimal_odds=pd.to_numeric(o.initial_decimal, errors="coerce"),
                    price_timestamp_utc=pd.NaT)
    out = pd.concat([a, b], ignore_index=True)
    return out[out.decimal_odds.notna()]


def normalize_odds(od: pd.DataFrame, events: pd.DataFrame, export_file: str = "") -> pd.DataFrame:
    missing = [c for c in ODDS_COLS if c not in od]
    if missing:
        raise ValueError(f"odds export lacks columns {missing} (expected the scraper's normalized `odds` dataset)")
    o = od[ODDS_COLS].copy()
    o["source_event_id"] = o.event_id.astype("Int64").astype(str)
    start = o.source_event_id.map(events.set_index("source_event_id").start_utc)
    long = classify(o, pd.to_datetime(start, utc=True))
    long["side"] = np.where(long.market_id.astype(str).isin(["1"]) | long.market_group.astype(str).str.lower()
                            .isin(["home/away", "1x2"]), long.choice.astype(str).map(H2H_CHOICES), None)
    long["market"] = np.where(long.side.notna() & long.market_period.astype(str).str.lower().str.contains("full|match|^nan$"),
                              "h2h", "other")
    long["source"] = "sofascore_scraper"
    long["export_file"] = export_file
    keep = ["source_event_id", "source", "key", "provider_id", "provider_name", "market", "market_id", "market_name",
            "market_group", "market_period", "choice_group", "label", "choice", "side", "price_field", "price_type",
            "odds_original", "decimal_odds", "fetched_at_utc", "price_timestamp_utc", "timestamp_quality",
            "is_live", "suspended", "change", "winning", "export_file"]
    long = long[keep]
    for c in ("fetched_at_utc", "price_timestamp_utc"):
        long[c] = iso(long[c])
    return long


def iso(s: pd.Series) -> pd.Series:
    """One text format for every stored time (ISO 8601 UTC, 'T' separator) so text order == time order."""
    t = pd.to_datetime(s, utc=True, errors="coerce")
    return t.dt.strftime("%Y-%m-%dT%H:%M:%SZ").where(t.notna(), None)
