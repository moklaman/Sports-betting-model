"""Optional closing-odds benchmark.

Neither free source ships odds. If you add a CSV to data/external/odds/<sport>.csv with columns
    event_key, odds_side1, odds_side2, odds_timestamp_utc
(decimal odds, side1 = home team for NBA / player p1 for tennis), the backtest de-vigs it
and scores the market as an extra row. odds_timestamp_utc must be before the event start.
"""
from __future__ import annotations

import pandas as pd

from .paths import EXTERNAL


def load(sport: str) -> pd.DataFrame | None:
    f = EXTERNAL / "odds" / f"{sport}.csv"
    if not f.exists():
        return None
    o = pd.read_csv(f)
    inv1, inv2 = 1 / o.odds_side1, 1 / o.odds_side2
    o["p_market"] = inv1 / (inv1 + inv2)  # proportional de-vig
    return o[["event_key", "p_market", "odds_timestamp_utc"]]
