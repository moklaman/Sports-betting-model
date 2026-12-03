"""Historical backfill + rolling 2026 stats.

Tennis
  * ATP history: TML-Database (Sackmann schema, includes serve/return stats) - its 2026 file stops
    in mid-January 2026, and Sackmann's own repos are offline (404) as of late 2026.
  * ATP 2026 onward + all WTA: ESPN tennis scoreboards (results, set scores, round; NO serve stats,
    NO surface, NO ranking). Surface is inferred (see infer_surface) - an approximation the auditor flags.
  * Players are keyed by normalised name across sources (TML ids and ESPN ids do not match).
NBA
  * 2020-21..2025-26 regular season from shufinskiy/nba_data play-by-play (nba/ingest.py).
  * Anything after that file's coverage (2025-26 playoffs tail, 2026-27) from ESPN scoreboard + summary
    box scores, incl. per-player minutes/plus-minus (crude on/off) and referee crews.
  * nba_api (stats.nba.com) is attempted for on/off splits but usually times out from cloud IPs.

CLI:
  python -m data_connectors.stats_loader tennis --tour wta --start 2022-01-01
  python -m data_connectors.stats_loader nba --start 2026-04-01
"""
from __future__ import annotations

import argparse
import re
import unicodedata
from datetime import date, datetime, timedelta

import pandas as pd

from shared.paths import PROCESSED, ensure
from .espn_client import EspnClient, daterange, parse_nba_box, parse_nba_scoreboard, parse_tennis_scoreboard

# --------------------------------------------------------------------------- tennis

CLAY = ["roland garros", "french open", "madrid", "internazionali", "rome", "monte carlo", "monte-carlo",
        "barcelona", "hamburg", "gstaad", "kitzbuhel", "kitzbühel", "generali open", "umag", "bastad", "båstad",
        "nordea", "estoril", "oeiras", "munich", "bmw open", "geneva", "lyon", "auvergne", "houston", "clay court",
        "marrakech", "hassan", "bucharest", "tiriac", "rabat", "morocco", "strasbourg", "palermo", "prague",
        "charleston", "credit one", "bogota", "colsanitas", "rio open", "argentina open", "buenos aires",
        "chile open", "santiago", "cordoba", "córdoba", "lausanne", "budapest", "iasi", "parma", "bol",
        "rouen", "porsche", "stuttgart", "makarska", "warsaw", "contrexeville", "brescia", "figueira",
        "belgrade", "serbia open", "sardegna", "cagliari", "zagreb", "istanbul", "croatia open", "swiss open",
        "austrian open", "swedish open", "polish open", "mutua", "foro italico"]
GRASS = ["wimbledon", "boss open", "queen's", "queens", "hsbc championships", "halle", "terra wortmann",
         "hertogenbosch", "libema", "eastbourne", "mallorca", "nottingham", "birmingham", "bad homburg",
         "berlin", "newport", "hall of fame", "rothesay", "lexus", "ilkley", "surbiton", "cinch"]


def _has(name: str, words: list[str]) -> bool:
    return any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", name) for w in words)


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s.replace("-", " ")).strip()


def infer_surface(name: str, when: pd.Timestamp) -> tuple[str, str]:
    """(surface, method). Keyword match first, then a calendar fallback (grass window, else hard)."""
    n = str(name).lower()
    if _has(n, GRASS):
        return "Grass", "keyword"
    if _has(n, CLAY):
        return "Clay", "keyword"
    md = (when.month, when.day)
    if (6, 5) <= md <= (7, 14):
        return "Grass", "calendar"
    return "Hard", "calendar"


def _score_string(r) -> str:
    sets = []
    for a, b in zip(r.w_sets, r.l_sets):
        if a is None or b is None:
            continue
        sets.append(f"{int(a)}-{int(b)}")
    note = str(r.note).lower()
    s = " ".join(sets)
    if re.search(r"\bw/o\b|walkover", note):
        return "W/O"
    if re.search(r"\bret\b|retired", note):
        return (s + " RET").strip()
    if re.search(r"\bdef\b|default", note):
        return (s + " DEF").strip()
    return s


def tennis_espn(tour: str, start: date, end: date | None = None, step: int = 3,
                include_qualifying: bool = False) -> pd.DataFrame:
    """Completed singles matches from ESPN, converted to the Sackmann/TML column schema."""
    cli = EspnClient()
    end = end or date.today()
    frames = []
    for d in daterange(start, end, step):
        try:
            sb, meta = cli.tennis_scoreboard(tour, d)
        except RuntimeError as e:
            print(f"[espn {tour}] {d}: {e}")
            continue
        frames.append(parse_tennis_scoreboard(sb, tour, meta["fetched_utc"]))
    if not frames:
        return pd.DataFrame()
    m = pd.concat(frames, ignore_index=True).drop_duplicates("espn_match_id", keep="last")
    m = m[m.completed & m.p1_won.notna()]
    if not include_qualifying:
        m = m[~m["round"].fillna("").str.contains("Qualif", case=False)]
    m["start_ts"] = pd.to_datetime(m.start_utc, utc=True, errors="coerce").dt.tz_localize(None)
    m["tourney_ts"] = pd.to_datetime(m.tourney_start, utc=True, errors="coerce").dt.tz_localize(None)
    w_first = m.p1_won.astype(bool)
    m["winner_name"] = m.p1_name.where(w_first, m.p2_name)
    m["loser_name"] = m.p2_name.where(w_first, m.p1_name)
    m["w_sets"] = m.p1_sets.where(w_first, m.p2_sets)
    m["l_sets"] = m.p2_sets.where(w_first, m.p1_sets)
    m["score"] = m.apply(_score_string, axis=1)
    sf = m.apply(lambda r: infer_surface(r.tournament, r.tourney_ts), axis=1)
    m["surface"], m["surface_method"] = [s for s, _ in sf], [x for _, x in sf]
    # ESPN labels main-draw rounds "Round 1..n" then Quarterfinal/Semifinal/Final.
    m["round_k"] = m["round"].str.extract(r"Round (\d+)", expand=False).astype(float)
    depth = m.groupby("tournament_id").round_k.transform("max").fillna(0)
    def rnd(label, k, n):
        label = str(label)
        for key, code in (("Quarterfinal", "QF"), ("Semifinal", "SF"), ("Group", "RR"), ("Round Robin", "RR")):
            if key in label:
                return code
        if label.strip() == "Final":
            return "F"
        if k == k:
            return f"R{2 ** int(n - k + 4)}"
        return "R32"
    m["round_code"] = [rnd(l, k, n) for l, k, n in zip(m["round"], m.round_k, depth)]
    m["draw_est"] = (2 ** (depth + 3)).where(depth > 0)
    out = pd.DataFrame({
        "tourney_id": "espn-" + m.tournament_id.astype(str), "tourney_name": m.tournament,
        "surface": m.surface, "draw_size": m.draw_est,
        "tourney_level": m.major.map({True: "G", False: "E"}),  # E = ESPN tour-level, level unknown
        "indoor": pd.NA, "tourney_date": m.tourney_ts.dt.strftime("%Y%m%d"),
        "match_num": m.espn_match_id, "winner_id": m.winner_name.map(norm_name), "winner_name": m.winner_name,
        "loser_id": m.loser_name.map(norm_name), "loser_name": m.loser_name, "score": m.score,
        "best_of": ((m.major & (tour == "atp")).map({True: 5, False: 3})), "round": m.round_code,
        "minutes": pd.NA, "source": f"espn_{tour}", "surface_method": m.surface_method,
        "match_start_utc": m.start_ts,
    })
    for side in ("winner", "loser"):
        for c in ["seed", "entry", "hand", "ht", "ioc", "age", "rank", "rank_points"]:
            out[f"{side}_{c}"] = pd.NA
    for p in ("w", "l"):
        for c in ["ace", "df", "svpt", "1stIn", "1stWon", "2ndWon", "SvGms", "bpSaved", "bpFaced"]:
            out[f"{p}_{c}"] = pd.NA
    path = ensure(PROCESSED / "tennis") / f"espn_{tour}_matches.csv"
    if path.exists():  # merge with previous backfills
        old = pd.read_csv(path, dtype={"match_num": str, "tourney_date": str})
        out = pd.concat([old, out.astype({"match_num": str})]).drop_duplicates(["match_num"], keep="last")
    out.to_csv(path, index=False)
    print(f"[stats_loader] ESPN {tour}: {len(out):,} singles matches -> {path}")
    return out


# --------------------------------------------------------------------------- NBA

def nba_espn(start: date, end: date | None = None) -> pd.DataFrame:
    """Completed + scheduled NBA games from ESPN with box totals for completed games."""
    cli = EspnClient()
    end = end or date.today() + timedelta(days=2)
    games, players = [], []
    for d in daterange(start, end):
        try:
            sb, meta = cli.nba_scoreboard(d)
        except RuntimeError as e:
            print(f"[espn nba] {d}: {e}")
            continue
        g = parse_nba_scoreboard(sb, meta["fetched_utc"])
        for r in g.itertuples(index=False):
            row = r._asdict()
            if r.completed:
                try:
                    s, _ = cli.nba_summary(r.espn_id, final=True)
                    box = parse_nba_box(s)
                    for p in box.pop("players"):
                        players.append({"espn_id": r.espn_id, "tip_utc": r.tip_utc, **p})
                    row.update(box)
                except RuntimeError as e:
                    print(f"[espn nba] summary {r.espn_id}: {e}")
            games.append(row)
    g = pd.DataFrame(games)
    if g.empty:
        return g
    g = g[g.game_type.isin(["regular", "playoffs", "playin"])].drop_duplicates("espn_id", keep="last")
    g["game_id"] = "espn" + g.espn_id.astype(str)
    g["tip_utc"] = pd.to_datetime(g.tip_utc, utc=True)
    g["game_date_et"] = g.tip_utc.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    out_dir = ensure(PROCESSED / "nba")
    pl = pd.DataFrame(players)
    gp, pp = out_dir / "espn_games.csv", out_dir / "espn_player_box.csv"
    if gp.exists():  # incremental: merge with earlier pulls, newest snapshot wins
        old = pd.read_csv(gp, dtype={"espn_id": str, "game_id": str})
        old["tip_utc"] = pd.to_datetime(old.tip_utc, utc=True, format="ISO8601")
        old["game_date_et"] = pd.to_datetime(old.game_date_et)
        g = pd.concat([old, g]).drop_duplicates("espn_id", keep="last").sort_values("tip_utc")
    if pp.exists() and not pl.empty:
        oldp = pd.read_csv(pp, dtype={"espn_id": str, "athlete_id": str})
        pl = pd.concat([oldp, pl.astype({"espn_id": str, "athlete_id": str})]).drop_duplicates(
            ["espn_id", "athlete_id"], keep="last")
    elif pp.exists():
        pl = pd.read_csv(pp, dtype={"espn_id": str, "athlete_id": str})
    g.to_csv(gp, index=False)
    pl.to_csv(pp, index=False)
    players = pl
    print(f"[stats_loader] ESPN NBA: {len(g):,} games ({int(g.completed.astype(bool).sum())} final), "
          f"{len(players):,} player-game rows -> {out_dir}")
    return g


def nba_api_onoff(season: str = "2026-27", timeout: int = 20):
    """Team on/off splits via nba_api. stats.nba.com usually blocks/hangs cloud IPs: returns None then."""
    try:
        from nba_api.stats.endpoints import teamplayeronoffsummary  # noqa: F401
        from nba_api.stats.static import teams
    except ImportError:
        print("[nba_api] not installed (pip install nba_api) - using ESPN plus-minus fallback")
        return None
    rows = []
    try:
        for t in teams.get_teams():
            r = teamplayeronoffsummary.TeamPlayerOnOffSummary(team_id=t["id"], season=season, timeout=timeout)
            on, off = r.players_on_court_team_player_on_off_summary.get_data_frame(), \
                r.players_off_court_team_player_on_off_summary.get_data_frame()
            rows.append(on.merge(off, on="VS_PLAYER_ID", suffixes=("_on", "_off")).assign(team=t["abbreviation"]))
    except Exception as e:  # network blocks surface as many exception types
        print(f"[nba_api] unavailable from this host ({type(e).__name__}) - using ESPN plus-minus fallback")
        return None
    return pd.concat(rows, ignore_index=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["tennis", "nba"])
    ap.add_argument("--tour", default="atp")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end")
    ap.add_argument("--step", type=int, default=3)
    a = ap.parse_args()
    s = datetime.strptime(a.start, "%Y-%m-%d").date()
    e = datetime.strptime(a.end, "%Y-%m-%d").date() if a.end else None
    if a.what == "tennis":
        tennis_espn(a.tour, s, e, a.step)
    else:
        nba_espn(s, e)
