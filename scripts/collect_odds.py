"""One collection pass: take the odds snapshots that are DUE now, store them, then run paper trading.

Run every ~5 minutes (cron / Task Scheduler / launchd). A pass makes paid Odds API calls only when a schedule
slot is due for an upcoming event AND the credit guard allows it. /sports, /events and ESPN are free.

  python -m scripts.collect_odds              # one pass (collect + paper decisions + settle + CLV)
  python -m scripts.collect_odds --dry-run    # show what is due and what it would cost; free requests only
  python -m scripts.collect_odds --no-paper   # collect only
  python -m scripts.collect_odds --loop 300   # keep running, one pass every 300 s

Rules: pre-match only (no request for an event that has started); one Odds API call serves every event of its
sport key; a sport key is not re-requested within `min_interval_seconds_same_key`; remaining credits (read fresh from
the free /sports call each pass, so manual scans are reflected) never go below `reserve_credits`; the collector's own
spend never exceeds `daily_credit_cap` per UTC day. Every collector request is written to fetch_log; manual
find_edges calls are logged there too (status 'manual') but do not count toward the collector's daily cap.
"""
from __future__ import annotations

import argparse
import time
from datetime import timedelta

import pandas as pd

from data_connectors import odds_archive as oa

ODDS_SPORT = {"basketball_nba": "nba"}


def _sport_of(key: str) -> str:
    return ODDS_SPORT.get(key) or ("atp" if key.startswith("tennis_atp") else "wta" if key.startswith("tennis_wta") else key)


def done_slots(source: str, ids) -> set:
    ids = list(ids)
    if not ids:
        return set()
    d = oa.read(f"SELECT DISTINCT source_event_id, slot FROM snapshots WHERE source=? AND price_type='observed' "
                f"AND source_event_id IN ({','.join('?' * len(ids))})", [source, *ids])
    return set(zip(d.source_event_id, d.slot)) if not d.empty else set()


def due_offsets(events: pd.DataFrame, now, offsets, tol, done: set) -> dict:
    """{offset: [event ids due now]} for upcoming events only."""
    out = {}
    for e in events.itertuples(index=False):
        mins = (e.commence - now).total_seconds() / 60
        if mins <= 0:
            continue
        for o in offsets:
            t = float(tol.get(str(o), max(2, 0.2 * o)))
            if abs(mins - o) <= t and (e.id, f"T-{o}") not in done:
                out.setdefault(o, []).append(e.id)
    return out


def planned_calls(events: pd.DataFrame, now, offsets, tol, done: set, horizon_h: float) -> dict:
    """Rough count of future calls per offset in the horizon: one per cluster of start times whose windows overlap."""
    out = {}
    for o in offsets:
        t = float(tol.get(str(o), max(2, 0.2 * o)))
        starts = sorted(e.commence for e in events.itertuples(index=False)
                        if (e.commence - now).total_seconds() / 60 > o - t
                        and (e.commence - now) <= pd.Timedelta(hours=horizon_h) + pd.Timedelta(minutes=o)
                        and (e.id, f"T-{o}") not in done)
        n, last = 0, None
        for s in starts:
            if last is None or (s - last).total_seconds() / 60 > 2 * t:
                n, last = n + 1, s
        out[o] = n
    return out


COLLECTOR_STATUSES = ("ok", "cache_hit")   # rows that count toward daily_credit_cap


def credit_state(today) -> tuple[int, int | None]:
    """(credits the COLLECTOR spent this UTC day, latest known remaining credits).
    The daily cap governs the collector's own spend only. Manual scans (status 'manual', logged by
    scripts/find_edges) are not counted toward the cap, but they lower `remaining`, which the reserve floor guards."""
    log = oa.read("SELECT fetched_utc, status, credits_cost, credits_remaining FROM fetch_log WHERE source='odds_api'")
    if log.empty:
        return 0, None
    day = log[(log.fetched_utc.str[:10] == today.strftime("%Y-%m-%d")) & log.status.isin(COLLECTOR_STATUSES)]
    spent = int(day.credits_cost.fillna(0).sum())
    rem = log.dropna(subset=["credits_remaining"]).sort_values("fetched_utc", kind="stable")
    return spent, (int(rem.credits_remaining.iloc[-1]) if len(rem) else None)


# ------------------------------------------------------------------ Odds API

def collect_odds_api(cfg, now, dry: bool, mode: str | None) -> list[str]:
    from data_connectors.odds_api_client import OddsApiClient, to_long
    sc = cfg["sources"]["odds_api"]
    cli = OddsApiClient(mode=mode or "live")
    cli.ttl = float(cfg.get("min_interval_seconds_same_key", 240))   # same key within the interval -> cache, 0 credits
    cli.regions, cli.markets = sc["regions"], sc["markets"]
    cost = len(sc["regions"].split(",")) * len(sc["markets"].split(","))
    msgs = []
    try:
        cli.ttl = 0                      # /sports is free: always fetch it fresh so the quota header is current
        sports = cli.sports()
        cli.ttl = float(cfg.get("min_interval_seconds_same_key", 240))
    except RuntimeError as e:
        oa.log_fetch("odds_api", "/sports", "", "error", error=str(e))
        return [f"odds_api /sports failed: {e}"]
    if (cli.last_quota or {}).get("x-requests-remaining"):
        oa.log_fetch("odds_api", "/sports", "", "quota_check", 0, 0, 0, int(float(cli.last_quota["x-requests-remaining"])))
    titles = {s["key"]: s.get("title", s["key"]) for s in sports}
    keys = list(sc["sport_keys"]) + [s["key"] for s in sports if s.get("active")
                                     and any(s["key"].startswith(p) for p in sc.get("tennis_prefixes", []))]
    evs = {}
    for k in keys:
        try:
            e = cli.events(k)    # free
        except RuntimeError as ex:
            oa.log_fetch("odds_api", k, "", "error", error=f"/events: {ex}")
            continue
        if e:
            evs[k] = pd.DataFrame({"id": [x["id"] for x in e],
                                   "commence": pd.to_datetime([x["commence_time"] for x in e], utc=True)})
    allev = pd.concat(evs.values(), ignore_index=True) if evs else pd.DataFrame(columns=["id", "commence"])
    done = done_slots("odds_api", allev.id)
    spent, remaining = credit_state(now)
    plan = planned_calls(allev, now, sc["offsets"], sc["tolerance_minutes"], done, sc.get("lookahead_hours", 24))
    for k, e in evs.items():
        due = due_offsets(e, now, sc["offsets"], sc["tolerance_minutes"], done)
        if not due:
            continue
        top = min(due, key=sc["offsets"].index)               # highest-priority slot due for this key
        higher = sum(plan.get(o, 0) for o in sc["offsets"][:sc["offsets"].index(top)])
        reserve_for_higher = cost * max(higher, 0)
        ok_daily = spent + cost + reserve_for_higher <= sc["daily_credit_cap"]
        ok_floor = remaining is None or remaining - cost >= sc["reserve_credits"]
        slots = ",".join(f"T-{o}:{len(v)}ev" for o, v in sorted(due.items()))
        if not (ok_daily and ok_floor):
            why = (f"daily cap ({spent}+{cost}+{reserve_for_higher} reserved > {sc['daily_credit_cap']})"
                   if not ok_daily else f"reserve floor (remaining {remaining} - {cost} < {sc['reserve_credits']})")
            msgs.append(f"odds_api {k}: due {slots} SKIPPED: {why}")
            if not dry:
                oa.log_fetch("odds_api", k, slots, "skipped_budget", error=why)
            continue
        if dry:
            msgs.append(f"odds_api {k}: due {slots} -> would call /odds ({cost} credits)")
            continue
        try:
            events, snap = cli.odds(k)
        except RuntimeError as ex:
            oa.log_fetch("odds_api", k, slots, "error", error=str(ex))
            msgs.append(f"odds_api {k}: ERROR {ex}")
            continue
        hdr = cli.last_quota or {}
        fetched = pd.Timestamp(snap)
        fresh = (now - fetched).total_seconds() < 60
        long = to_long(events, snap, k).assign(sport_title=titles.get(k, k)) if events else pd.DataFrame()
        rows = oa.odds_api_rows(long, fetched, sc["offsets"], sc["tolerance_minutes"], _sport_of(k)) if not long.empty else long
        n = oa.write_snapshots(rows)
        c = int(hdr.get("x-requests-last", cost)) if fresh else 0
        rem = int(hdr["x-requests-remaining"]) if fresh and hdr.get("x-requests-remaining") else None
        oa.log_fetch("odds_api", k, slots, "ok" if fresh else "cache_hit", len(events or []), n, c, rem, at=fetched)
        spent += c
        remaining = rem if rem is not None else remaining
        msgs.append(f"odds_api {k}: {slots} -> {len(events or [])} events, {n} rows, cost {c}, remaining {remaining}")
    if not msgs:
        msgs.append(f"odds_api: nothing due ({len(allev)} upcoming events tracked, spent today {spent}, remaining {remaining})")
    return msgs


# ------------------------------------------------------------------ ESPN NBA (free)

def collect_espn_nba(cfg, now, dry: bool) -> list[str]:
    from data_connectors.espn_client import EspnClient, parse_nba_scoreboard
    from data_connectors.espn_nba_history import CORE
    from data_connectors.http import get_json
    sc = cfg["sources"]["espn_nba"]
    cli = EspnClient()
    et = now.tz_convert("America/New_York").date()
    games = []
    for d in (et - timedelta(days=1), et, et + timedelta(days=1)):
        try:
            sb, meta = cli.nba_scoreboard(d, ttl=300)
            games.append(parse_nba_scoreboard(sb, meta["fetched_utc"]))
        except RuntimeError as e:
            oa.log_fetch("espn_nba", f"scoreboard {d}", "", "error", error=str(e))
    g = pd.concat(games, ignore_index=True).drop_duplicates("espn_id") if games else pd.DataFrame()
    if g.empty:
        return ["espn_nba: no games on the board"]
    g = g[g.state == "pre"].copy()
    g["commence"] = pd.to_datetime(g.tip_utc, utc=True)
    ev = g.rename(columns={"espn_id": "id"})[["id", "commence"]].assign(id=lambda x: x.id.astype(str))
    done = done_slots("espn_nba", ev.id)
    due = due_offsets(ev, now, sc["offsets"], sc["tolerance_minutes"], done)
    ids = sorted({i for v in due.values() for i in v})[: sc.get("max_requests_per_run", 30)]
    if not ids:
        return [f"espn_nba: nothing due ({len(ev)} upcoming games)"]
    if dry:
        return [f"espn_nba: due {', '.join(f'T-{o}:{len(v)}' for o, v in sorted(due.items()))} -> {len(ids)} free requests"]
    have_open = set(oa.read("SELECT DISTINCT source_event_id FROM snapshots WHERE source='espn_nba' "
                            "AND price_type='source_labelled_open'").get("source_event_id", pd.Series(dtype=str)))
    n_rows = 0
    for i in ids:
        game = g[g.espn_id.astype(str) == i].iloc[0].to_dict()
        try:
            p, meta = get_json(f"{CORE}/events/{i}/competitions/{i}/odds", {"limit": 100}, "espn_nba_odds_live", 60)
        except RuntimeError as e:
            oa.log_fetch("espn_nba", i, "", "error", error=str(e))
            continue
        fetched = pd.Timestamp(meta["fetched_utc"])
        rows = oa.espn_nba_rows(i, game, p, fetched, sc["offsets"], sc["tolerance_minutes"])
        if i in have_open and not rows.empty:
            rows = rows[rows.price_type != "source_labelled_open"]
        n = oa.write_snapshots(rows)
        n_rows += n
        oa.log_fetch("espn_nba", i, rows.slot.iloc[0] if len(rows) else "", "ok" if not meta["from_cache"] else "cache_hit",
                     1, n, 0, None, at=fetched)
    return [f"espn_nba: {len(ids)} games -> {n_rows} rows"]


def one_pass(dry=False, paper=True, mode=None) -> list[str]:
    cfg = oa.load_config()
    now = oa.now_utc()
    msgs = [f"pass {oa.iso(now)} (Sydney {oa.sydney(now)})"]
    if cfg["sources"]["espn_nba"]["enabled"]:
        msgs += collect_espn_nba(cfg, now, dry)
    if cfg["sources"]["odds_api"]["enabled"]:
        msgs += collect_odds_api(cfg, now, dry, mode)
    if paper and not dry and cfg["paper_trading"]["enabled"]:
        from markets import prospective
        msgs += prospective.run(cfg)
    return msgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-paper", action="store_true")
    ap.add_argument("--loop", type=int, default=0, help="seconds between passes (0 = one pass)")
    ap.add_argument("--mode", choices=["live", "mock"], help="mock = synthetic plumbing test (nothing archived)")
    a = ap.parse_args()
    while True:
        for m in one_pass(a.dry_run, not a.no_paper, a.mode):
            print(m, flush=True)
        if not a.loop:
            break
        time.sleep(max(60, a.loop))


if __name__ == "__main__":
    main()
