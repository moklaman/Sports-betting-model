"""Today's live board, aligned across US Eastern and Australia/Sydney time.

The problem: an NBA game tipping at 7:30pm ET on Dec 3 is 11:30am AEDT on Dec 4. ESPN's `dates=` param is
the US (ET) game date, while an Australian bettor's "today" is the AEDT date. Querying only one of them
drops late US tip-offs (or shows yesterday's finals).

`board_dates(now)` returns every calendar date ESPN must be queried for: the ET date, the AEDT date, the
UTC date and, before 6am ET, the previous ET date (late games still live). `in_board_window` then keeps an
event if its start falls inside the current ET day OR the current AEDT day.

Zero Odds API credits: the Odds API `/events` endpoint (and `/sports`) cost nothing; odds are not pulled here.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

ET = ZoneInfo("America/New_York")
SYD = ZoneInfo("Australia/Sydney")


def board_dates(now: datetime | None = None) -> list[date]:
    now = now or datetime.now(timezone.utc)
    n_et, n_syd = now.astimezone(ET), now.astimezone(SYD)
    ds = {n_et.date(), n_syd.date(), now.astimezone(timezone.utc).date()}
    if n_et.hour < 6:
        ds.add(n_et.date() - timedelta(days=1))
    return sorted(ds)


def board_window(now: datetime | None = None) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """[(start, end)] in UTC for the current ET day and the current AEDT day."""
    now = now or datetime.now(timezone.utc)
    out = []
    for tz in (ET, SYD):
        d = now.astimezone(tz).date()
        s = pd.Timestamp(datetime(d.year, d.month, d.day, tzinfo=tz)).tz_convert("UTC")
        out.append((s, s + pd.Timedelta(days=1)))
    return out


def in_board_window(start_utc, now: datetime | None = None) -> pd.Series:
    t = pd.to_datetime(pd.Series(start_utc), utc=True, errors="coerce")
    m = pd.Series(False, index=t.index)
    for s, e in board_window(now):
        m |= (t >= s) & (t < e)
    return m


def _fmt(t: pd.Series) -> pd.DataFrame:
    t = pd.to_datetime(t, utc=True)
    return pd.DataFrame({"start_ET": t.dt.tz_convert(ET).dt.strftime("%a %d %b %H:%M"),
                         "start_AEDT": t.dt.tz_convert(SYD).dt.strftime("%a %d %b %H:%M")})


def nba_board(now: datetime | None = None) -> tuple[pd.DataFrame, list[str]]:
    from .espn_client import EspnClient, parse_nba_scoreboard
    cli, frames, stamps = EspnClient(), [], []
    for d in board_dates(now):
        sb, meta = cli.nba_scoreboard(d)
        stamps.append(meta["fetched_utc"])
        frames.append(parse_nba_scoreboard(sb, meta["fetched_utc"]))
    g = pd.concat(frames, ignore_index=True).drop_duplicates("espn_id") if frames else pd.DataFrame()
    if g.empty:
        return g, stamps
    g = g[in_board_window(g.tip_utc, now).values].sort_values("tip_utc").reset_index(drop=True)
    return pd.concat([g, _fmt(g.tip_utc)], axis=1), stamps


def tennis_board(tour: str, now: datetime | None = None) -> tuple[pd.DataFrame, list[str]]:
    from .espn_client import EspnClient, parse_tennis_scoreboard
    cli, frames, stamps = EspnClient(), [], []
    for d in board_dates(now):
        sb, meta = cli.tennis_scoreboard(tour, d)
        stamps.append(meta["fetched_utc"])
        frames.append(parse_tennis_scoreboard(sb, tour, meta["fetched_utc"]))
    t = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if t.empty:
        return t, stamps
    t = t.drop_duplicates("espn_match_id")
    t = t[(t.p1_name != "TBD") & (t.p2_name != "TBD")]
    t = t[in_board_window(t.start_utc, now).values | (t.state == "in").values]
    t = t.sort_values("start_utc").reset_index(drop=True)
    return pd.concat([t, _fmt(t.start_utc)], axis=1), stamps


def odds_board(sport_key: str, now: datetime | None = None) -> pd.DataFrame:
    """Odds API events on today's board (free /events endpoint: 0 credits)."""
    from .odds_api_client import OddsApiClient
    cli = OddsApiClient()
    if cli.mode == "mock":
        return pd.DataFrame()
    ev = pd.DataFrame(cli.events(sport_key))
    if ev.empty:
        return ev
    ev = ev[in_board_window(ev.commence_time, now).values].sort_values("commence_time").reset_index(drop=True)
    return pd.concat([ev, _fmt(ev.commence_time)], axis=1)
