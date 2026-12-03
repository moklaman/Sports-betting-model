"""Checks a SofaScore export BEFORE import, and writes the coverage report.

Checks (all reported; FAIL stops the import, WARN does not):
  odds_exist            any odds rows at all                                              FAIL if none
  events_join           every odds row's event is in the events export                    FAIL if < 95%
  bookmaker_names       provider_name present (provider_id is always kept)                WARN if missing
  multi_snapshots       events x provider with > 1 distinct fetched_at                    info
  timestamps            fetched_at parseable; share read before the scheduled start       WARN if none pre-start
  duplicates            identical (event, provider, market, line, choice, fetched_at)     WARN, dropped on import
  price_roundtrip       decimal == 1 + fractional, initial_decimal == 1 + initial_frac.   FAIL if > 0.5% mismatch
  price_range           1.0 < decimal < 1001                                              WARN
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .normalizer import frac_to_decimal

KEY = ["event_id", "provider_id", "market_id", "choice_group", "choice", "fetched_at_utc", "key"]


def validate(odds_raw: pd.DataFrame, events: pd.DataFrame) -> tuple[list[dict], bool]:
    res = []

    def add(check, status, detail):
        res.append({"check": check, "status": status, "detail": detail})

    n = len(odds_raw)
    add("odds_exist", "PASS" if n else "FAIL", f"{n:,} odds lines, {odds_raw.event_id.nunique() if n else 0:,} events")
    if not n:
        return res, False
    ids = set(events.source_event_id)
    j = odds_raw.event_id.astype("Int64").astype(str).isin(ids).mean()
    add("events_join", "PASS" if j >= .95 else "FAIL", f"{j:.1%} of odds lines have their event in the events export")
    nm = odds_raw.provider_name.isna().mean()
    add("bookmaker_names", "PASS" if nm == 0 else "WARN",
        f"providers {sorted(odds_raw.provider_id.dropna().astype(int).unique().tolist())}; name missing on {nm:.1%}")
    snaps = odds_raw.groupby(["event_id", "provider_id"]).fetched_at_utc.nunique()
    add("multi_snapshots", "INFO", f"{(snaps > 1).mean():.1%} of event x provider pairs have > 1 snapshot "
                                   f"(median {snaps.median():.0f}, max {snaps.max()})")
    f = pd.to_datetime(odds_raw.fetched_at_utc, utc=True, errors="coerce")
    st = pd.to_datetime(odds_raw.event_id.astype("Int64").astype(str).map(events.set_index("source_event_id").start_utc),
                        utc=True, errors="coerce")
    pre = ((f < st) & f.notna() & st.notna()).mean()
    add("timestamps", "PASS" if pre > 0 else "WARN",
        f"fetched_at missing {f.isna().mean():.1%}; read before start {pre:.1%} (only these are timestamped pre-match "
        f"snapshots); read after start {((f >= st) & f.notna()).mean():.1%}")
    d = odds_raw.duplicated([c for c in KEY if c in odds_raw]).sum()
    add("duplicates", "PASS" if d == 0 else "WARN", f"{d:,} duplicate lines (dropped on import)")
    bad = 0
    for dec, fr in (("decimal", "fractional"), ("initial_decimal", "initial_fractional")):
        x = odds_raw[[dec, fr]].dropna()
        bad += (np.abs(pd.to_numeric(x[dec], errors="coerce") - x[fr].map(frac_to_decimal)) > 0.002).sum()
    share = bad / max(n, 1)
    add("price_roundtrip", "PASS" if share <= .005 else "FAIL", f"{bad:,} decimal vs fractional mismatches")
    dec = pd.to_numeric(odds_raw.decimal, errors="coerce")
    oor = ((dec <= 1) | (dec >= 1001)).sum()
    add("price_range", "PASS" if oor == 0 else "WARN", f"{oor:,} prices outside (1, 1001)")
    return res, all(r["status"] != "FAIL" for r in res)


def coverage(long: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    e = events.set_index("source_event_id")
    x = long.assign(sport=long.source_event_id.map(e.sport), season=long.source_event_id.map(e.season_id),
                    year=pd.to_datetime(long.source_event_id.map(e.start_utc), utc=True).dt.year)
    return (x.groupby(["sport", "year", "season", "provider_name", "provider_id", "market", "price_type"], dropna=False)
            .agg(events=("source_event_id", "nunique"), rows=("decimal_odds", "size")).reset_index())
