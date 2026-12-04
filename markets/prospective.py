"""Prospective paper trading + independent closing-line evaluation on the odds archive (data/odds_archive.db).

DECIDE   For each event, the decision snapshot = the FIRST odds_api snapshot of the event taken at least
         `decision_min_lead_minutes` before the start. That snapshot (as archived, no new API call) goes through
         the UNCHANGED production pipeline (scripts/find_edges.run_nba / run_tennis -> markets/edge.find_edges ->
         audit gates -> markets/staking). Every priced side -> `predictions`; flagged PASS/WARN with units > 0 ->
         `paper_bets`. A decision is only made while the snapshot is fresh (<= decision_max_staleness_minutes):
         a late pass would mix old odds with newer injury/news inputs, so it is recorded as skipped instead.
         No real bets are ever placed.
CLOSE    Closing benchmark = the LAST odds_api pre-match snapshot of the event taken STRICTLY AFTER the
         decision snapshot (Pinnacle preferred, then Betfair AU, then Betfair EU; Shin devig, exchange commission
         removed). It is looked up only at evaluation time, after the start, so it can never feed the prediction.
         If no later snapshot exists the bet has no CLV (counted as missing, never filled with the decision price).
         The close is always reported with its lead time (minutes before start); only closes observed
         <= NEAR_CLOSE_MAX_LEAD_MIN before the start count as "near_close" (headline CLV), earlier ones are proxies.
         The fair close is the last later snapshot that carries a sharp quote; the book close is the last later
         snapshot of that bookmaker. Events that have not started yet get no close (it would be provisional). It is "the final observed
         pre-match price", not an exchange-certified closing price.
SETTLE   Results from ESPN (free): NBA scoreboard; tennis scoreboards (walkover void; retirement void unless a
         full set was completed - the unverified bet365 rule in config/settlement_rules.json).

CLV      clv_pct     = taken_odds * p_close_fair - 1
         clv_logodds = logit(p_close_fair) - logit(1 / taken_odds)
         beat_close_fair = clv_pct > 0 ; beat_book_close = taken_odds > same bookmaker's final observed price
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from data_connectors import odds_archive as oa

DDL = """
CREATE TABLE IF NOT EXISTS predictions (
  prediction_utc TEXT, decision_snapshot_utc TEXT, sport TEXT, sport_key TEXT, source_event_id TEXT, commence_utc TEXT,
  home TEXT, away TEXT, market TEXT, outcome TEXT, point REAL, p_model REAL, p_sharp REAL, sharp_source TEXT,
  p_blend REAL, best_book TEXT, best_price REAL, ev_pct REAL, edge_bps REAL, flag_ev INTEGER, audit TEXT,
  audit_reasons TEXT, units REAL, paper_bet INTEGER, model_version TEXT,
  PRIMARY KEY (source_event_id, market, outcome, point, decision_snapshot_utc));
CREATE TABLE IF NOT EXISTS decision_log (
  run_utc TEXT, sport TEXT, decision_snapshot_utc TEXT, events INTEGER, priced INTEGER, paper_bets INTEGER,
  status TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS results (
  source_event_id TEXT PRIMARY KEY, sport TEXT, winner TEXT, status TEXT, void INTEGER, sets_completed INTEGER,
  settled_utc TEXT, result_source TEXT, detail TEXT);
"""
MAX_STALE_MIN = 15
TOUR_OF = {"atp": "atp", "wta": "wta"}


def _con():
    con = sqlite3.connect(oa.DB)
    con.executescript(oa.DDL + DDL)
    return con


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return np.log(p / (1 - p))


def snapshot_long(fetched_utc: str, sport_key: str) -> pd.DataFrame:
    """Rebuild the odds_api long frame (odds_api_client.to_long layout) of ONE archived fetch."""
    s = oa.read("SELECT * FROM snapshots WHERE source='odds_api' AND price_type='observed' AND fetched_utc=? "
                "AND sport_key=? AND is_prematch=1", (fetched_utc, sport_key))
    if s.empty:
        return s
    return pd.DataFrame({"sport_key": s.sport_key, "event_id": s.source_event_id, "commence_time": s.commence_utc,
                         "home_team": s.participant_home, "away_team": s.participant_away, "book": s.bookmaker,
                         "book_title": s.bookmaker_title, "book_last_update": s.book_last_update_utc,
                         "market": s.market, "outcome": s.outcome, "point": s.point, "price": s.decimal_odds,
                         "snapshot_utc": s.fetched_utc, "is_sharp": s.is_sharp.astype(bool),
                         "is_exchange": s.is_exchange.astype(bool), "synthetic": False, "sport_title": s.competition})


def pending_decisions(min_lead: float) -> pd.DataFrame:
    s = oa.read("SELECT sport, sport_key, source_event_id, fetched_utc, minutes_to_start FROM snapshots "
                "WHERE source='odds_api' AND price_type='observed' AND is_prematch=1 AND minutes_to_start >= ? "
                "GROUP BY sport, sport_key, source_event_id, fetched_utc", (min_lead,))
    if s.empty:
        return s
    first = s.sort_values("fetched_utc").drop_duplicates("source_event_id")
    with _con() as con:
        seen = pd.read_sql("SELECT DISTINCT source_event_id FROM predictions", con).source_event_id
        skipped = pd.read_sql("SELECT DISTINCT decision_snapshot_utc, sport FROM decision_log", con)
    first = first[~first.source_event_id.isin(seen)]
    key = first.fetched_utc + "|" + first.sport
    return first[~key.isin(skipped.decision_snapshot_utc + "|" + skipped.sport)]


def price_snapshot(sport: str, long: pd.DataFrame) -> pd.DataFrame:
    """Production pipeline, unchanged, on an archived snapshot."""
    from markets import staking
    from scripts.find_edges import run_nba, run_tennis
    if sport == "nba":
        edges, _ = run_nba(None, days=3, refresh=True, long=long)
    else:
        edges, _ = run_tennis(None, sport, long=long)
    return staking.apply(edges) if not edges.empty else edges


def decide(cfg, now=None) -> list[str]:
    pt = cfg["paper_trading"]
    now = now or oa.now_utc()
    pend = pending_decisions(pt.get("decision_min_lead_minutes", 30))
    msgs = []
    if pend is None or pend.empty:
        return ["paper: no new decision snapshots"]
    for (sport, key, fetched), grp in pend.groupby(["sport", "sport_key", "fetched_utc"]):
        age = (now - pd.Timestamp(fetched)).total_seconds() / 60
        if age > pt.get("decision_max_staleness_minutes", MAX_STALE_MIN):
            _log(sport, fetched, len(grp), 0, 0, "skipped_stale", f"snapshot {age:.0f} min old at decision time")
            msgs.append(f"paper {sport}: snapshot {fetched} too old ({age:.0f} min) - skipped, recorded")
            continue
        long = snapshot_long(fetched, key)
        long = long[long.event_id.isin(grp.source_event_id)]
        try:
            edges = price_snapshot(sport, long)
        except Exception as e:  # noqa: BLE001 - a failed pricing run is logged, never silently dropped
            _log(sport, fetched, len(grp), 0, 0, "error", repr(e)[:400])
            msgs.append(f"paper {sport}: pricing failed: {e!r}")
            continue
        if edges.empty or "p_model" not in edges:
            _log(sport, fetched, len(grp), 0, 0, "no_model_rows", "no event matched the model slate")
            msgs.append(f"paper {sport}: {len(grp)} events, nothing priced")
            continue
        e = edges[edges.p_model.notna()].copy()
        e["paper_bet"] = (e.flag_ev.astype(bool) & e.audit.isin(["PASS", "WARN"]) & (e.units > 0)).astype(int)
        start = e.event_id.map(long.drop_duplicates("event_id").set_index("event_id").commence_time)
        rows = pd.DataFrame({
            "prediction_utc": oa.iso(now), "decision_snapshot_utc": fetched, "sport": sport, "sport_key": key,
            "source_event_id": e.event_id, "commence_utc": start, "home": e.home_team, "away": e.away_team,
            "market": e.market, "outcome": e.outcome, "point": pd.to_numeric(e.point, errors="coerce").fillna(-9999),
            "p_model": e.p_model, "p_sharp": e.p_sharp, "sharp_source": e.sharp_source, "p_blend": e.p_blend,
            "best_book": e.best_book, "best_price": e.best_price, "ev_pct": e.ev_pct, "edge_bps": e.edge_bps,
            "flag_ev": e.flag_ev.astype(int), "audit": e.audit, "audit_reasons": e.audit_reasons, "units": e.units,
            "paper_bet": e.paper_bet, "model_version": f"production@{oa.iso(now)[:10]}"})
        with _con() as con:
            con.executemany(f"INSERT OR IGNORE INTO predictions VALUES ({','.join('?' * rows.shape[1])})",
                            rows.astype(object).where(rows.notna(), None).itertuples(index=False, name=None))
        _log(sport, fetched, len(grp), len(rows), int(rows.paper_bet.sum()), "ok", "")
        msgs.append(f"paper {sport}: {len(grp)} events, {len(rows)} priced sides, {int(rows.paper_bet.sum())} paper bets")
    return msgs


def _log(sport, fetched, events, priced, bets, status, note):
    with _con() as con:
        con.execute("INSERT INTO decision_log VALUES (?,?,?,?,?,?,?,?)",
                    (oa.iso(oa.now_utc()), sport, fetched, events, priced, bets, status, note))


# ------------------------------------------------------------------ settlement (ESPN, free)

def _sets_completed(a: list, b: list) -> int:
    n = 0
    for x, y in zip(a or [], b or []):
        try:
            x, y = float(x), float(y)
        except (TypeError, ValueError):
            continue
        if (max(x, y) >= 6 and abs(x - y) >= 2) or max(x, y) == 7:
            n += 1
    return n


def _surname(n: str) -> str:
    import unicodedata
    n = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    return n.replace("-", " ").split()[-1] if n.strip() else ""


def settle(now=None) -> list[str]:
    from data_connectors.espn_client import EspnClient, parse_nba_scoreboard, parse_tennis_scoreboard
    from nba.teams import NAME_TO_TRI
    now = now or oa.now_utc()
    with _con() as con:
        todo = pd.read_sql("SELECT DISTINCT p.source_event_id, p.sport, p.commence_utc, p.home, p.away FROM predictions p "
                           "LEFT JOIN results r USING(source_event_id) WHERE r.source_event_id IS NULL", con)
    todo = todo[pd.to_datetime(todo.commence_utc, utc=True) < now - pd.Timedelta(hours=3)]
    if todo.empty:
        return ["settle: nothing to settle"]
    cli, out = EspnClient(), []
    for r in todo.itertuples(index=False):
        start = pd.Timestamp(r.commence_utc)
        res = None
        if r.sport == "nba":
            d = start.tz_convert("America/New_York").date()
            sb, meta = cli.nba_scoreboard(d, ttl=600)
            g = parse_nba_scoreboard(sb, meta["fetched_utc"])
            m = g[(g.home == NAME_TO_TRI.get(r.home)) & (g.away == NAME_TO_TRI.get(r.away))]
            if len(m) and bool(m.completed.iloc[0]):
                x = m.iloc[0]
                res = (r.home if x.home_pts > x.away_pts else r.away, "final", 0, None, f"{x.home_pts}-{x.away_pts}")
        else:
            want = {_surname(r.home), _surname(r.away)}
            for d in {start.date(), (start - pd.Timedelta(days=1)).date(), (start + pd.Timedelta(days=1)).date()}:
                sb, meta = cli.tennis_scoreboard(TOUR_OF[r.sport], d, ttl=600)
                t = parse_tennis_scoreboard(sb, TOUR_OF[r.sport], meta["fetched_utc"])
                if t.empty:
                    continue
                hit = t[[{_surname(a), _surname(b)} == want for a, b in zip(t.p1_name, t.p2_name)]]
                if len(hit) and bool(hit.completed.iloc[0]):
                    x = hit.iloc[0]
                    winner_espn = x.p1_name if x.p1_won else x.p2_name
                    winner = r.home if _surname(winner_espn) == _surname(r.home) else r.away
                    status = f"{x.status_name} {x.note}".lower()
                    sets = _sets_completed(x.p1_sets, x.p2_sets)
                    walkover = "walkover" in status or "w/o" in status
                    retired = "retire" in status or "ret." in status
                    void = int(walkover or (retired and sets < 1))
                    res = (winner, "walkover" if walkover else "retired" if retired else "final", void, sets, x.status_name)
                    break
        if res:
            with _con() as con:
                con.execute("INSERT OR IGNORE INTO results VALUES (?,?,?,?,?,?,?,?,?)",
                            (r.source_event_id, r.sport, res[0], res[1], res[2], res[3], oa.iso(now), "espn", res[4]))
            out.append(f"settled {r.sport} {r.home} v {r.away}: {res[0]} ({res[1]}{', VOID' if res[2] else ''})")
        elif now - start > pd.Timedelta(days=3):
            out.append(f"UNSETTLED >3 days: {r.sport} {r.home} v {r.away} ({r.commence_utc}) - check manually")
    return out or ["settle: results not final yet"]


# ------------------------------------------------------------------ CLV

def closing_benchmarks(sharp_books=("pinnacle", "betfair_ex_au", "betfair_ex_eu"), now=None) -> pd.DataFrame:
    """Per (event, decision snapshot): last pre-match odds_api snapshot strictly AFTER the decision, for events
    that have started by `now` (before the start the 'close' would be provisional and is not reported)."""
    now = pd.Timestamp(now) if now is not None else oa.now_utc()
    from markets.edge import fair_probs
    with _con() as con:
        dec = pd.read_sql("SELECT DISTINCT source_event_id, decision_snapshot_utc FROM predictions", con)
    if dec.empty:
        return pd.DataFrame()
    s = oa.read("SELECT source_event_id, bookmaker, market, outcome, point, decimal_odds, fetched_utc, commence_utc, "
                "is_exchange, is_sharp FROM snapshots WHERE source='odds_api' AND price_type='observed' AND is_prematch=1")
    s = s.merge(dec, on="source_event_id")
    s = s[(s.fetched_utc > s.decision_snapshot_utc)            # strictly later than the decision (another fetch)
          & (pd.to_datetime(s.commence_utc, utc=True) <= now)]  # event started: the close is final, not provisional
    if s.empty:
        return pd.DataFrame()
    long = s.rename(columns={"source_event_id": "event_id", "bookmaker": "book", "decimal_odds": "price"})
    long["is_exchange"] = long.is_exchange.astype(bool)
    # fair close: the last later snapshot that actually carries a sharp quote (a later fetch without one must not
    # erase the benchmark); book close: the last later snapshot of each bookmaker
    sh = long[long.book.isin(sharp_books)]
    sh = sh[sh.fetched_utc == sh.groupby(["event_id", "decision_snapshot_utc"]).fetched_utc.transform("max")]
    long = long[long.fetched_utc == long.groupby(["event_id", "decision_snapshot_utc", "book"]).fetched_utc.transform("max")]
    parts = []
    for dec_utc, g in sh.groupby("decision_snapshot_utc"):      # one devig per decision: never pool decisions
        f = fair_probs(g.drop(columns=["decision_snapshot_utc"]))
        if not f.empty:
            parts.append(f.assign(decision_snapshot_utc=dec_utc))
    cols = ["event_id", "market", "outcome", "decision_snapshot_utc", "p_close", "close_book", "close_fetched_utc"]
    if not parts:
        close_fair = pd.DataFrame(columns=cols)
    else:
        fair = pd.concat(parts, ignore_index=True)
        fair["rank"] = fair.book.map({b: i for i, b in enumerate(sharp_books)})
        close_fair = (fair.sort_values("rank").drop_duplicates(["event_id", "market", "outcome", "decision_snapshot_utc"])
                      .rename(columns={"fair_p": "p_close", "book": "close_book", "fetched_utc": "close_fetched_utc"})
                      [cols])
    book_close = long[["event_id", "market", "outcome", "book", "price", "fetched_utc", "commence_utc",
                       "decision_snapshot_utc"]].rename(columns={"price": "book_close_price", "fetched_utc": "book_close_fetched_utc"})
    return book_close.merge(close_fair, on=["event_id", "market", "outcome", "decision_snapshot_utc"], how="outer")


NEAR_CLOSE_MAX_LEAD_MIN = 30   # headline CLV uses closes observed <= 30 min before the start; earlier = proxy


def evaluate(only_bets: bool = True, now=None) -> pd.DataFrame:
    with _con() as con:
        p = pd.read_sql("SELECT p.*, r.winner, r.status AS result_status, r.void FROM predictions p "
                        "LEFT JOIN results r USING(source_event_id)" + (" WHERE p.paper_bet=1" if only_bets else ""), con)
    if p.empty:
        return p
    cb = closing_benchmarks(now=now)
    side = ["source_event_id", "market", "outcome", "decision_snapshot_utc"]
    if not cb.empty:
        cb = cb.rename(columns={"event_id": "source_event_id"})
        fair = cb.dropna(subset=["p_close"]).drop_duplicates(side)[side + ["p_close", "close_book", "close_fetched_utc"]]
        book = (cb.dropna(subset=["book_close_price"]).rename(columns={"book": "best_book"})
                .drop_duplicates(side + ["best_book"])[side + ["best_book", "book_close_price"]])
        p = p.merge(fair, on=side, how="left").merge(book, on=side + ["best_book"], how="left")
    for c in ("p_close", "book_close_price", "close_fetched_utc", "close_book"):
        if c not in p:
            p[c] = np.nan
    p["clv_pct"] = p.best_price * p.p_close - 1
    p["clv_logodds"] = logit(p.p_close) - logit(1 / p.best_price)
    p["beat_close_fair"] = np.where(p.p_close.notna(), (p.clv_pct > 0).astype(float), np.nan)
    p["beat_book_close"] = np.where(p.book_close_price.notna(), (p.best_price > p.book_close_price).astype(float), np.nan)
    p["close_lead_min"] = (pd.to_datetime(p.commence_utc, utc=True) - pd.to_datetime(p.close_fetched_utc, utc=True)
                           ).dt.total_seconds() / 60
    p["near_close"] = np.where(p.p_close.notna(), (p.close_lead_min <= NEAR_CLOSE_MAX_LEAD_MIN).astype(float), np.nan)
    won = p.winner.notna() & (p.winner == p.outcome)
    settled = p.winner.notna()
    p["result"] = np.where(~settled, "open", np.where(p.void.fillna(0).astype(bool), "VOID", np.where(won, "W", "L")))
    p["profit_units"] = np.select([p.result == "W", p.result == "L"], [p.units * (p.best_price - 1), -p.units], 0.0)
    return p


def run(cfg) -> list[str]:
    msgs = decide(cfg)
    try:
        msgs += settle()
    except RuntimeError as e:
        msgs.append(f"settle: ESPN error {e}")
    return msgs
