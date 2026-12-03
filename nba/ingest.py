"""Download NBA play-by-play (shufinskiy/nba_data, cdn.nba.com format) and collapse it to one row
per game with team box totals needed for possession-based ratings.

Season label = starting year (2025 -> 2025-26). Regular season + play-in + playoffs.
Output: data/processed/nba/games.csv, one row per game:
  game_id, season, game_type, tip_utc, game_date_et, home, away, home_pts, away_pts, periods,
  {home,away}_{fga,fta,oreb,tov,poss}
Notes:
  * Possessions = FGA + 0.44*FTA - OREB + TOV, OREB = player offensive rebounds (team rebounds excluded,
    consistent with ESPN box scores used for later seasons).
  * Home team is inferred from which team's scoring moves `scoreHome`.
  * Box totals are POST-GAME facts: only ever used for *later* games' rolling ratings.
"""
from __future__ import annotations

import argparse
import tarfile

import pandas as pd

from shared.download import fetch
from shared.paths import PROCESSED, RAW, ensure

URL = "https://raw.githubusercontent.com/shufinskiy/nba_data/main/datasets/{name}.tar.xz"
USECOLS = ["gameId", "timeActual", "period", "actionType", "subType", "teamTricode",
           "scoreHome", "scoreAway", "orderNumber", "personId"]
GAME_TYPES = {"002": "regular", "004": "playoffs", "005": "playin", "006": "cup_final"}


def load_pbp(name: str) -> pd.DataFrame | None:
    f = fetch(URL.format(name=name), RAW / "nba" / f"{name}.tar.xz")
    if f is None:
        return None
    with tarfile.open(f, "r:xz") as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith(".csv"))
        return pd.read_csv(tar.extractfile(member), usecols=USECOLS, low_memory=False)


def collapse(pbp: pd.DataFrame, season: int) -> pd.DataFrame:
    pbp = pbp.sort_values(["gameId", "orderNumber"])
    pbp["gid"] = pbp.gameId.astype(str).str.zfill(10)
    pbp["d_home"] = pbp.groupby("gid").scoreHome.diff().fillna(pbp.scoreHome)
    pbp["d_away"] = pbp.groupby("gid").scoreAway.diff().fillna(pbp.scoreAway)

    home = (pbp[pbp.d_home > 0].groupby("gid").teamTricode.agg(lambda s: s.mode().iat[0]))
    away = (pbp[pbp.d_away > 0].groupby("gid").teamTricode.agg(lambda s: s.mode().iat[0]))
    g = pbp.groupby("gid").agg(tip_utc=("timeActual", "min"), home_pts=("scoreHome", "max"),
                               away_pts=("scoreAway", "max"), periods=("period", "max"))
    g = g.join(home.rename("home")).join(away.rename("away")).dropna(subset=["home", "away"])

    a = pbp.assign(
        fga=pbp.actionType.isin(["2pt", "3pt"]).astype(int),
        fta=(pbp.actionType == "freethrow").astype(int),
        # player rebounds only (personId != 0): matches ESPN box-score OREB, so pace is consistent
        oreb=((pbp.actionType == "rebound") & (pbp.subType == "offensive") & (pbp.personId != 0)).astype(int),
        tov=(pbp.actionType == "turnover").astype(int),
    ).groupby(["gid", "teamTricode"])[["fga", "fta", "oreb", "tov"]].sum()
    a["poss"] = a.fga + 0.44 * a.fta - a.oreb + a.tov
    for side in ("home", "away"):
        idx = pd.MultiIndex.from_arrays([g.index, g[side]])
        vals = a.reindex(idx)
        for c in a.columns:
            g[f"{side}_{c}"] = vals[c].values

    g = g.reset_index().rename(columns={"gid": "game_id"})
    g["season"] = season
    g["game_type"] = g.game_id.str[:3].map(GAME_TYPES)
    g = g.dropna(subset=["game_type"])
    g["tip_utc"] = pd.to_datetime(g.tip_utc, utc=True, format="ISO8601")
    g["game_date_et"] = g.tip_utc.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    g = g[(g.home != g.away) & (g.home_pts != g.away_pts)]
    return g


def build(seasons: range) -> pd.DataFrame:
    frames = []
    for s in seasons:
        for name in (f"cdnnba_{s}", f"cdnnba_po_{s}"):
            pbp = load_pbp(name)
            if pbp is None:
                print(f"[nba.ingest] {name}: not published, skipped")
                continue
            frames.append(collapse(pbp, s))
            print(f"[nba.ingest] {name}: {frames[-1].shape[0]} games")
    games = pd.concat(frames, ignore_index=True).drop_duplicates("game_id")
    games = games.sort_values(["tip_utc", "game_id"]).reset_index(drop=True)
    path = ensure(PROCESSED / "nba") / "games.csv"
    games.to_csv(path, index=False)
    print(f"[nba.ingest] {len(games):,} games {games.season.min()}-{games.season.max()} -> {path}")
    return games


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=2020)
    ap.add_argument("--end", type=int, default=2025)
    a = ap.parse_args()
    build(range(a.start, a.end + 1))
