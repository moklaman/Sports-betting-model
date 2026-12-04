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


# ------------------------------------------------------------------ stints: minutes and on/off plus-minus

SCOLS = ["gameId", "period", "clock", "actionType", "subType", "personId", "teamTricode", "scoreHome", "scoreAway",
         "orderNumber"]


def _secs(clock: str) -> float:
    # "PT11M43.00S" -> seconds remaining in the period
    c = clock[2:-1]
    m, s = c.split("M")
    return int(m) * 60 + float(s)


def _game_stints(ev: pd.DataFrame, home: str):
    """Per player: seconds on court and on-court plus-minus (own team perspective) for one game.
    Period starters = players whose first event in the period is not a substitution-in. Returns (rows, quality)."""
    on_sec, on_pm, team_of = {}, {}, {}
    five = tot = 0
    for _, pe in ev.groupby("period", sort=True):
        pe = pe.sort_values("orderNumber")
        plen = 720.0 if pe.period.iat[0] <= 4 else 300.0
        first = {}
        for pid, team, at, st in zip(pe.personId, pe.teamTricode, pe.actionType, pe.subType):
            if pid and team == team and pid not in first:
                first[pid] = (team, at == "substitution" and st == "in")
        court = {}
        for pid, (team, sub_in) in first.items():
            team_of[pid] = team
            if not sub_in:
                court.setdefault(team, set()).add(pid)
        prev_t, prev_h, prev_a = plen, None, None
        for clk, at, st, pid, team, sh, sa in zip(pe.clock, pe.actionType, pe.subType, pe.personId, pe.teamTricode,
                                                  pe.scoreHome, pe.scoreAway):
            t = _secs(clk) if isinstance(clk, str) else prev_t
            dt = max(prev_t - t, 0.0)
            dh = (sh - prev_h) if prev_h is not None else 0
            da = (sa - prev_a) if prev_a is not None else 0
            for tm, ps in court.items():
                sign = 1 if tm == home else -1
                for p in ps:
                    on_sec[p] = on_sec.get(p, 0.0) + dt
                    on_pm[p] = on_pm.get(p, 0.0) + sign * (dh - da)
            tot += 1
            five += all(len(ps) == 5 for ps in court.values()) and len(court) == 2
            prev_t, prev_h, prev_a = t, sh, sa
            if at == "substitution" and pid and team == team:
                s = court.setdefault(team, set())
                (s.add if st == "in" else s.discard)(pid)
                team_of[pid] = team
    rows = [(p, team_of[p], on_sec.get(p, 0.0), on_pm.get(p, 0.0)) for p in team_of]
    return rows, (five / tot if tot else 0.0)


def player_stints(refresh: bool = False) -> pd.DataFrame:
    """One row per (gid, pid, team): sec_on, pm_on, plus game quality = share of events with 5 v 5 on court."""
    files = sorted(RAW.glob("cdnnba_*.tar.xz"))
    games = pd.read_csv(ROOT / "data" / "processed" / "nba" / "games.csv", dtype={"game_id": str},
                        usecols=["game_id", "home"])
    inputs = {f.name: sha256(f) for f in files}
    inputs["games.csv"] = sha256(ROOT / "data" / "processed" / "nba" / "games.csv")
    pkl, man = DERIVED / "nba_player_stints.pkl", DERIVED / "nba_player_stints.manifest.json"
    m = read_json(man)
    if not refresh and pkl.exists() and m and m.get("inputs") == inputs:
        return load(pkl)
    home = dict(zip(games.game_id, games.home))
    out = []
    for f in files:
        with tarfile.open(f, "r:xz") as tar:
            mm = next(x for x in tar.getmembers() if x.name.endswith(".csv"))
            p = pd.read_csv(tar.extractfile(mm), usecols=SCOLS, low_memory=False)
        p["personId"] = p.personId.fillna(0).astype(int)
        p["gid"] = p.gameId.astype(int).astype(str).str.zfill(10)
        for gid, ev in p.groupby("gid", sort=False):
            if gid not in home:
                continue
            rows, q = _game_stints(ev, home[gid])
            out += [(gid, pid, tm, s, pm, q) for pid, tm, s, pm in rows]
    df = pd.DataFrame(out, columns=["gid", "pid", "team", "sec_on", "pm_on", "quality"])
    dump(pkl, df)
    write_json(man, {"inputs": inputs, "rows": len(df), "games": int(df.gid.nunique()), "git": git_commit(),
                     "built_utc": now_utc()})
    return df
