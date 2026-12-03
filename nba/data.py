"""Single NBA game table: shufinskiy pbp (2020-21..2025-26) + ESPN (anything later, incl. scheduled)."""
from __future__ import annotations

import pandas as pd

from shared.paths import PROCESSED


def load_games(include_scheduled: bool = True) -> pd.DataFrame:
    pbp = pd.read_csv(PROCESSED / "nba" / "games.csv", dtype={"game_id": str})
    pbp["source"] = "pbp"
    frames = [pbp]
    ef = PROCESSED / "nba" / "espn_games.csv"
    if ef.exists():
        e = pd.read_csv(ef, dtype={"game_id": str, "espn_id": str})
        e["source"] = "espn"
        e["game_date_et"] = pd.to_datetime(e.game_date_et)
        pbp_keys = set(zip(pd.to_datetime(pbp.game_date_et).dt.date, pbp.home, pbp.away))
        dup = [(d.date(), h, a) in pbp_keys for d, h, a in zip(e.game_date_et, e.home, e.away)]
        e = e[~pd.Series(dup, index=e.index)]
        if not include_scheduled:
            e = e[e.completed.astype(bool)]
        # ESPN finals without box score -> no possessions; rating update is skipped for those rows
        frames.append(e)
    g = pd.concat(frames, ignore_index=True)
    g["tip_utc"] = pd.to_datetime(g.tip_utc, utc=True, format="ISO8601")
    g["game_date_et"] = pd.to_datetime(g.game_date_et)
    for c in ("home_poss", "away_poss", "periods"):
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["periods"] = g.periods.fillna(4)
    return g.sort_values(["tip_utc", "game_id"]).reset_index(drop=True)
