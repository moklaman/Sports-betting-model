"""Closing Line Value.

Every odds pull is appended to data/odds_snapshots/<sport>.csv by scripts/find_edges.py.
The CLOSING line for an event = the last sharp (Pinnacle, else Betfair) snapshot taken strictly before
commence_time. For each logged bet (reports/edges/bets_log.csv):

  clv_pct      = taken_price / closing_fair_odds - 1     (closing_fair_odds = 1 / devigged close prob)
  clv_logratio = ln(taken_price * p_close)               (additive across bets; >0 = beat the close)

Positive average CLV over hundreds of bets is the most reliable early evidence of real edge; P&L is
far too noisy at small samples.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from shared.paths import DATA, REPORTS
from .edge import fair_probs

SNAP_DIR = DATA / "odds_snapshots"
BETS_LOG = REPORTS / "edges" / "bets_log.csv"


def append_snapshot(sport: str, long: pd.DataFrame) -> None:
    if long.empty or bool(long.get("synthetic", pd.Series([False])).any()):
        return  # never pollute the snapshot history with synthetic fixtures
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    f = SNAP_DIR / f"{sport}.csv"
    long.to_csv(f, mode="a", header=not f.exists(), index=False)


def closing_fair(sport: str) -> pd.DataFrame:
    f = SNAP_DIR / f"{sport}.csv"
    if not f.exists():
        return pd.DataFrame()
    s = pd.read_csv(f)
    s = s[s.is_sharp.astype(bool)]
    s["snap"] = pd.to_datetime(s.snapshot_utc, utc=True)
    s["start"] = pd.to_datetime(s.commence_time, utc=True)
    s = s[s.snap < s.start]
    last = s.groupby(["event_id", "book"]).snap.transform("max")
    close = fair_probs(s[s.snap == last].drop(columns=["snap", "start"]))
    close["point"] = close.point.astype(float)
    pref = close.assign(rank=np.where(close.book == "pinnacle", 0, 1)).sort_values("rank")
    return (pref.drop_duplicates(["event_id", "market", "outcome", "point"])
            [["event_id", "market", "outcome", "point", "fair_p", "book", "snapshot_utc"]]
            .rename(columns={"fair_p": "p_close", "book": "close_book", "snapshot_utc": "close_snapshot_utc"}))


def evaluate(sport: str) -> pd.DataFrame:
    if not BETS_LOG.exists():
        return pd.DataFrame()
    bets = pd.read_csv(BETS_LOG)
    bets = bets[bets.sport == sport]
    bets["point"] = bets.point.astype(float)
    close = closing_fair(sport)
    if close.empty:
        return pd.DataFrame()
    b = bets.merge(close, on=["event_id", "market", "outcome", "point"], how="inner")
    b["clv_pct"] = b.best_price * b.p_close - 1
    b["clv_logratio"] = np.log(b.best_price * b.p_close)
    return b
