"""Per-player box stats and Game Score from the cached ESPN NBA summaries (data/cache/espn_nba_summary, read-only).

Purpose (roadmap N9b): a live data path for the E009 availability input after the cdn.nba.com play-by-play ends
(May 2026). Post-game data: it may only feed features of LATER games (xbuild.nba_avail_ext keeps read -> emit ->
update).

- `espn_player_games()`: one row per (espn_id, athlete_id, team) for every final regular / play-in / playoff game
  (preseason dropped), with the same counting stats and Hollinger Game Score as `nba_players.player_games`.
- `id_map()`: ESPN athlete id -> NBA personId, learned on games that both sources cover (mid-Apr -> mid-May 2026).
  Players are paired inside a game and team by an exact stat line (pts, fgm, fga, ftm, fta, reb, ast, tov); the
  mapping is the majority pairing per athlete. Unmapped athletes keep the key "e<athlete_id>".
Cached in research/derived/ with an input-hash manifest."""
from __future__ import annotations

import json
from collections import Counter, defaultdict

import pandas as pd

from .common import DERIVED, ROOT, dump, git_commit, load, now_utc, read_json, sha256, write_json

CACHE = ROOT / "data" / "cache" / "espn_nba_summary"
ESPN_TO_NBA = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS", "PHO": "PHX"}
GAME_TYPE = {2: "regular", 3: "playoffs", 5: "play-in"}
STAT_KEY = ["pts", "fgm", "fga", "ftm", "fta", "reb", "ast", "tov"]


def _num(s) -> float:
    try:
        return float(s)
    except (TypeError, ValueError):
        return 0.0                                         # "--" = no value (e.g. a few seconds played)


def _made_att(s: str) -> tuple[int, int]:
    if not isinstance(s, str) or s.count("-") != 1 or s.startswith("-"):
        return 0, 0
    m, a = s.split("-")
    return int(_num(m)), int(_num(a))


def _parse(doc: dict) -> list[dict]:
    d = doc["data"]
    h = d["header"]
    c = h["competitions"][0]
    stype = h.get("season", {}).get("type")
    if stype not in GAME_TYPE or c["status"]["type"]["name"] != "STATUS_FINAL":
        return []
    side = {t["team"]["abbreviation"]: t["homeAway"] for t in c["competitors"]}
    rows = []
    for team in d["boxscore"].get("players", []):
        abbr = team["team"]["abbreviation"]
        st = team["statistics"][0]
        names = st.get("names") or st.get("labels")
        for a in st["athletes"]:
            if not a.get("stats"):
                continue                                   # DNP / inactive: no stat line
            v = dict(zip(names, a["stats"]))
            fgm, fga = _made_att(v["FG"])
            ftm, fta = _made_att(v["FT"])
            r = dict(espn_id=str(h["id"]), tip_utc=c["date"], game_type=GAME_TYPE[stype],
                     team=ESPN_TO_NBA.get(abbr, abbr), side=side.get(abbr), athlete_id=str(a["athlete"]["id"]),
                     player=a["athlete"].get("displayName"), starter=bool(a.get("starter")),
                     minutes=_num(v["MIN"]), pts=int(_num(v["PTS"])), fgm=fgm, fga=fga, ftm=ftm, fta=fta,
                     orb=int(_num(v["OREB"])), drb=int(_num(v["DREB"])), reb=int(_num(v["REB"])), ast=int(_num(v["AST"])),
                     stl=int(_num(v["STL"])), blk=int(_num(v["BLK"])), tov=int(_num(v["TO"])), pf=int(_num(v["PF"])))
            rows.append(r)
    return rows


def espn_player_games(refresh: bool = False) -> pd.DataFrame:
    files = sorted(CACHE.glob("*.json"))
    inputs = {f.name: sha256(f) for f in files}
    pkl, man = DERIVED / "espn_player_games.pkl", DERIVED / "espn_player_games.manifest.json"
    m = read_json(man)
    if not refresh and pkl.exists() and m and m.get("inputs") == inputs:
        return load(pkl)
    rows = [r for f in files for r in _parse(json.loads(f.read_text()))]
    out = pd.DataFrame(rows)
    out["tip_utc"] = pd.to_datetime(out.tip_utc, utc=True)
    out["gmsc"] = (out.pts + 0.4 * out.fgm - 0.7 * out.fga - 0.4 * (out.fta - out.ftm) + 0.7 * out.orb
                   + 0.3 * out.drb + out.stl + 0.7 * out.ast + 0.7 * out.blk - 0.4 * out.pf - out.tov)
    out = out.drop_duplicates(["espn_id", "athlete_id"]).reset_index(drop=True)
    dump(pkl, out)
    write_json(man, {"inputs_n": len(inputs), "inputs": inputs, "rows": len(out), "games": int(out.espn_id.nunique()),
                     "git": git_commit(), "built_utc": now_utc()})
    return out


def overlap_games(frame_games: pd.DataFrame, eg: pd.DataFrame) -> pd.DataFrame:
    """Pair play-by-play games with ESPN events by (US-Eastern date, home, away). Returns gid, espn_id."""
    g = frame_games[frame_games.source == "pbp"][["game_id", "tip_utc", "home", "away"]].copy()
    g["d"] = pd.to_datetime(g.tip_utc, utc=True).dt.tz_convert("America/New_York").dt.date
    e = eg.groupby("espn_id").agg(tip_utc=("tip_utc", "first")).reset_index()
    hs = eg[eg.side == "home"].groupby("espn_id").team.first().rename("home")
    aw = eg[eg.side == "away"].groupby("espn_id").team.first().rename("away")
    e = e.join(hs, on="espn_id").join(aw, on="espn_id")
    e["d"] = e.tip_utc.dt.tz_convert("America/New_York").dt.date
    return g.merge(e[["espn_id", "d", "home", "away"]], on=["d", "home", "away"]).rename(columns={"game_id": "gid"})


def id_map(pairs: pd.DataFrame, pg: pd.DataFrame, eg: pd.DataFrame) -> tuple[dict, dict]:
    """ESPN athlete id -> NBA personId by exact stat-line pairing on overlap games. Returns (map, quality)."""
    pg = pg.assign(reb=pg.orb + pg.drb)
    votes = defaultdict(Counter)
    n_rows = n_paired = 0
    for gid, eid in zip(pairs.gid, pairs.espn_id):
        a = pg[pg.gid == gid]
        b = eg[eg.espn_id == eid]
        for t in set(b.team):
            at, bt = a[a.team == t], b[b.team == t]
            ka = Counter(tuple(r) for r in at[STAT_KEY].itertuples(index=False))
            idx = {tuple(r[1:]): r[0] for r in at[["pid"] + STAT_KEY].itertuples(index=False)}
            for aid, key in zip(bt.athlete_id, bt[STAT_KEY].itertuples(index=False)):
                n_rows += 1
                key = tuple(key)
                if ka.get(key) == 1:                       # unique exact stat line in this team-game
                    votes[aid][idx[key]] += 1
                    n_paired += 1
    mp, conflicts = {}, 0
    for aid, c in votes.items():
        (pid, k), *rest = c.most_common()
        conflicts += bool(rest)
        mp[aid] = int(pid)
    return mp, {"espn_rows": n_rows, "paired_rows": n_paired, "athletes_mapped": len(mp), "conflicts": conflicts}


# ------------------------------------------------------------------ name fallback for athletes not seen in the overlap

SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


def name_key(name: str) -> str | None:
    """'Darius Acuff Jr.' / 'D. Acuff Jr.' -> 'd acuff'. First initial + last surname token (accents folded)."""
    import re
    import unicodedata
    if not isinstance(name, str) or not name.strip():
        return None
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    toks = [t for t in re.split(r"[\s.]+", s.replace("'", "")) if t and t not in SUFFIX]
    if len(toks) < 2:
        return None
    return f"{toks[0][0]} {toks[-1]}"


def pbp_names(seasons=(2024, 2025), refresh: bool = False) -> pd.DataFrame:
    """personId -> playerNameI and last team/time seen, from the listed play-by-play seasons (regular + playoffs)."""
    import tarfile
    raw = ROOT / "data" / "raw" / "nba"
    files = [raw / f"cdnnba_{p}{s}.tar.xz" for s in seasons for p in ("", "po_") if (raw / f"cdnnba_{p}{s}.tar.xz").exists()]
    inputs = {f.name: sha256(f) for f in files}
    pkl, man = DERIVED / "pbp_names.pkl", DERIVED / "pbp_names.manifest.json"
    m = read_json(man)
    if not refresh and pkl.exists() and m and m.get("inputs") == inputs:
        return load(pkl)
    parts = []
    for f in files:
        with tarfile.open(f, "r:xz") as tar:
            mm = next(x for x in tar.getmembers() if x.name.endswith(".csv"))
            p = pd.read_csv(tar.extractfile(mm), usecols=["gameId", "personId", "playerNameI", "teamTricode"],
                            low_memory=False)
        p = p[(p.personId.fillna(0) != 0) & p.playerNameI.notna() & p.teamTricode.notna()]
        parts.append(p)
    p = pd.concat(parts, ignore_index=True)
    p["pid"] = p.personId.astype(int)
    out = (p.sort_values("gameId").groupby("pid").agg(name=("playerNameI", "last"), team=("teamTricode", "last"),
                                                       last_game=("gameId", "max")).reset_index())
    out["key"] = out.name.map(name_key)
    dump(pkl, out)
    write_json(man, {"inputs": inputs, "rows": len(out), "git": git_commit(), "built_utc": now_utc()})
    return out


def rookies() -> set:
    """ESPN athlete ids with experience.years == 0 on the cached 2026-27 team rosters (static attribute)."""
    out = set()
    for f in sorted((ROOT / "data" / "cache" / "espn_nba_roster").glob("*.json")):
        for a in json.loads(f.read_text()).get("data", {}).get("athletes", []):
            if (a.get("experience") or {}).get("years") == 0:
                out.add(str(a["id"]))
    return out


def full_map(stat_map: dict, eg: pd.DataFrame, names: pd.DataFrame, rookie_ids: set | None = None
             ) -> tuple[dict, dict]:
    """Stat-line map first; then name-key matches for the remaining athletes. Rules (fixed before any outcome was
    looked at): candidates exclude personIds already in the stat map; a unique candidate maps, else a unique
    same-team candidate; rookies (ESPN experience 0) never map by name; a personId
    claimed by two athletes maps to neither. Also reports how often the name rule agrees with the stat-line map."""
    rookie_ids = rookie_ids or set()
    by_key = defaultdict(list)
    for pid, k, t in zip(names.pid, names.key, names.team):
        if k:
            by_key[k].append((pid, t))
    first = eg.sort_values("tip_utc").drop_duplicates("athlete_id")[["athlete_id", "player", "team"]]

    used = set(stat_map.values())

    def by_name(player, team, exclude=frozenset()):
        c = [x for x in by_key.get(name_key(player), []) if x[0] not in exclude]
        if len(c) == 1:
            return int(c[0][0])
        same = [pid for pid, t in c if t == team]
        return int(same[0]) if len(same) == 1 else None

    agree = checked = rookies = 0
    claims = defaultdict(list)
    for aid, player, team in first.itertuples(index=False):
        if aid in stat_map:
            pid = by_name(player, team)
            if pid is not None:
                checked += 1
                agree += pid == stat_map[aid]
            continue
        if aid in rookie_ids:
            rookies += 1
            continue
        pid = by_name(player, team, exclude=used)
        if pid is not None:
            claims[pid].append(aid)
    mp = dict(stat_map)
    for pid, aids in claims.items():
        if len(aids) == 1:
            mp[aids[0]] = int(pid)
    return mp, {"name_checked_vs_stat": checked, "name_agree": agree, "rookies_skipped": rookies,
                "name_added": sum(len(a) == 1 for a in claims.values()),
                "name_dropped_shared": sum(len(a) for a in claims.values() if len(a) > 1)}
