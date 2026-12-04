"""Per-game player participation and box impact from the raw cdn.nba.com play-by-play (read-only tar.xz).

One row per (game_id, player, team): appeared (any event, substitutions included), counting stats and Hollinger
Game Score (GmSc). Cached in research/derived/nba_player_games.pkl with an input-hash manifest. Post-game data: it
may only feed features of LATER games (the builder in xbuild.nba_avail enforces read -> emit -> update)."""
from __future__ import annotations

import tarfile

import numpy as np
import pandas as pd

from .common import DERIVED, ROOT, dump, git_commit, load, now_utc, read_json, sha256, write_json

RAW = ROOT / "data" / "raw" / "nba"
COLS = ["gameId", "actionType", "subType", "personId", "teamTricode", "shotResult", "assistPersonId"]


def _season(path) -> pd.DataFrame:
    with tarfile.open(path, "r:xz") as tar:
        m = next(x for x in tar.getmembers() if x.name.endswith(".csv"))
        p = pd.read_csv(tar.extractfile(m), usecols=COLS, low_memory=False)
    p = p[(p.personId.fillna(0) != 0) & p.teamTricode.notna()].copy()
    p["gid"] = p.gameId.astype(int).astype(str).str.zfill(10)
    at, made = p.actionType, p.shotResult.eq("Made")
    fg = at.isin(["2pt", "3pt"])
    p["fga"], p["fgm"] = fg.astype(int), (fg & made).astype(int)
    p["pts"] = (fg & made) * np.where(at == "3pt", 3, 2) + ((at == "freethrow") & made).astype(int)
    p["fta"], p["ftm"] = (at == "freethrow").astype(int), ((at == "freethrow") & made).astype(int)
    p["orb"] = ((at == "rebound") & (p.subType == "offensive")).astype(int)
    p["drb"] = ((at == "rebound") & (p.subType == "defensive")).astype(int)
    p["stl"], p["blk"] = (at == "steal").astype(int), (at == "block").astype(int)
    p["tov"], p["pf"] = (at == "turnover").astype(int), (at == "foul").astype(int)
    p["pid"] = p.personId.astype(int)
    g = p.groupby(["gid", "pid", "teamTricode"])[["fga", "fgm", "pts", "fta", "ftm", "orb", "drb", "stl", "blk", "tov",
                                                  "pf"]].sum()
    ast = (p[(fg & made) & p.assistPersonId.notna()]
           .assign(pid=lambda d: d.assistPersonId.astype(int))
           .groupby(["gid", "pid", "teamTricode"]).size().rename("ast"))
    g = g.join(ast, how="left").fillna({"ast": 0}).reset_index()
    g["gmsc"] = (g.pts + 0.4 * g.fgm - 0.7 * g.fga - 0.4 * (g.fta - g.ftm) + 0.7 * g.orb + 0.3 * g.drb + g.stl
                 + 0.7 * g.ast + 0.7 * g.blk - 0.4 * g.pf - g.tov)
    return g.rename(columns={"teamTricode": "team"})


def player_games(refresh: bool = False) -> pd.DataFrame:
    files = sorted(RAW.glob("cdnnba_*.tar.xz"))
    inputs = {f.name: sha256(f) for f in files}
    pkl, man = DERIVED / "nba_player_games.pkl", DERIVED / "nba_player_games.manifest.json"
    m = read_json(man)
    if not refresh and pkl.exists() and m and m.get("inputs") == inputs:
        return load(pkl)
    out = pd.concat([_season(f) for f in files], ignore_index=True)
    dump(pkl, out)
    write_json(man, {"inputs": inputs, "rows": len(out), "games": int(out.gid.nunique()), "git": git_commit(),
                     "built_utc": now_utc()})
    return out
