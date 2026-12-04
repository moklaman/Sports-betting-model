"""Feature builders: raw history -> point-in-time feature frame. A spec names a builder as "module:function" plus
params, so the auditor can rebuild the same features independently (prefix-invariance test, PROTOCOL §6.7).

Production builders are called with module constants patched in memory only (`common.patched`); no file changes."""
from __future__ import annotations

import importlib

import pandas as pd

from .common import ROOT, patched


def resolve(name: str):
    mod, fn = name.split(":")
    return getattr(importlib.import_module(mod), fn)


# ------------------------------------------------------------------ raw loaders (read-only)

def raw(sport: str) -> pd.DataFrame:
    if sport == "nba":
        from nba.data import load_games
        return load_games(include_scheduled=False)
    return pd.read_csv(ROOT / "data" / "processed" / "tennis" / f"{sport}_matches.csv",
                       parse_dates=["tourney_date", "est_date"], low_memory=False)


def raw_time(sport: str, df: pd.DataFrame) -> pd.Series:
    """Event time used to truncate raw history in the prefix test."""
    if sport == "nba":
        return pd.to_datetime(df.tip_utc, utc=True, format="ISO8601")
    return pd.to_datetime(df.tourney_date).dt.tz_localize("UTC")   # whole tournaments (est_date is an estimate)


def input_files(sport: str) -> list:
    p = ROOT / "data"
    if sport == "nba":
        return [p / "processed/nba/games.csv", p / "processed/nba/espn_games.csv", p / "historical.db"]
    return [p / f"processed/tennis/{sport}_matches.csv", p / f"external/odds/tennis_{sport}.csv"]


# ------------------------------------------------------------------ production builders (constants patchable)

import nba.features as _nf          # noqa: E402
import tennis.features as _tf       # noqa: E402

# originals captured at import: frames.py temporarily swaps the module attribute to inject a builder
_NBA_BUILD, _TENNIS_BUILD = _nf.build_features, _tf.build_features


def nba_prod(games: pd.DataFrame, **params) -> pd.DataFrame:
    with patched(_nf, **params):
        return _NBA_BUILD(games)


def tennis_prod(matches: pd.DataFrame, **params) -> pd.DataFrame:
    with patched(_tf, **params):
        return _TENNIS_BUILD(matches)
