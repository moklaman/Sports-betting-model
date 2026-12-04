"""Prospective archive, scheduler, CLV independence. Temporary DB; no network; no real odds."""
import numpy as np
import pandas as pd
import pytest

from data_connectors import odds_archive as oa
from markets import prospective as pr
from scripts import collect_odds as co

T0 = pd.Timestamp("2026-12-04T00:00:00Z")
AFTER = T0 + pd.Timedelta(hours=3)      # evaluation time once the event has started


@pytest.fixture()
def db(tmp_path, monkeypatch):
    p = tmp_path / "a.db"
    monkeypatch.setattr(oa, "DB", p)
    return p


def snap(fetched, mins_before, price_home, price_away, book="pinnacle", sharp=1, eid="E1"):
    start = T0
    f = pd.Timestamp(fetched)
    rows = []
    for o, pr_ in (("Home", price_home), ("Away", price_away)):
        rows.append({"source": "odds_api", "source_event_id": eid, "sport": "nba", "sport_key": "basketball_nba",
                     "competition": "NBA", "participant_home": "Home", "participant_away": "Away",
                     "commence_utc": oa.iso(start), "market": "h2h", "outcome": o, "point": np.nan, "bookmaker": book,
                     "bookmaker_title": book, "decimal_odds": pr_, "original_odds": str(pr_), "book_last_update_utc": None,
                     "fetched_utc": oa.iso(f), "fetched_sydney": oa.sydney(f), "is_prematch": int(f < start),
                     "minutes_to_start": (start - f).total_seconds() / 60, "slot": "x", "price_type": "observed",
                     "is_sharp": sharp, "is_exchange": 0})
    return pd.DataFrame(rows)


def test_slots_and_inplay():
    tol = {"5": 4, "360": 240}
    assert oa.slot_for(6, [360, 5], tol) == "T-5"
    assert oa.slot_for(200, [360, 5], tol) == "T-360"
    assert oa.slot_for(30, [360, 5], tol) == "adhoc"
    assert oa.slot_for(-3, [360, 5], tol) == "inplay"


def test_due_only_for_upcoming_and_not_done():
    ev = pd.DataFrame({"id": ["a", "b", "c"], "commence": [T0, T0 + pd.Timedelta(minutes=3), T0 - pd.Timedelta(minutes=6)]})
    now = T0 - pd.Timedelta(minutes=5)
    due = co.due_offsets(ev, now, [360, 5], {"5": 4, "360": 240}, done={("b", "T-5")})
    assert due == {5: ["a"]}          # b already collected, c already started


def test_archive_refuses_synthetic_and_is_idempotent(db):
    r = snap("2026-12-03T23:00:00Z", 60, 1.8, 2.1)
    assert oa.write_snapshots(r) == 2 and oa.write_snapshots(r) == 0
    with pytest.raises(ValueError):
        oa.write_snapshots(r.assign(synthetic=True))


def _predict(db, decision="2026-12-03T20:00:00Z", price=2.2):
    with pr._con() as con:
        con.execute("INSERT INTO predictions VALUES (" + ",".join("?" * 25) + ")",
                    (decision, decision, "nba", "basketball_nba", "E1", oa.iso(T0), "Home", "Away", "h2h", "Home", -9999,
                     .5, .45, "pinnacle", .47, "sportsbet", price, .03, 100, 1, "PASS", "", 1.0, 1, "test"))


def test_close_is_strictly_after_decision_and_never_the_decision_price(db):
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))      # decision snapshot
    _predict(db)
    assert pr.evaluate(now=AFTER).p_close.isna().all()                             # no later snapshot -> no CLV
    oa.write_snapshots(snap("2026-12-03T23:55:00Z", 5, 1.9, 2.0))         # later = close
    oa.write_snapshots(snap("2026-12-04T00:10:00Z", -10, 1.5, 2.8))       # in-play: must be ignored
    e = pr.evaluate(now=AFTER)
    p_close = (1 / 1.9) / (1 / 1.9 + 1 / 2.0)
    assert abs(e.p_close.iloc[0] - p_close) < 0.01                        # Shin ~ proportional at low margin
    assert abs(e.clv_pct.iloc[0] - (2.2 * e.p_close.iloc[0] - 1)) < 1e-9
    assert abs(e.clv_logodds.iloc[0] - (pr.logit(e.p_close.iloc[0]) - pr.logit(1 / 2.2))) < 1e-9
    assert e.close_lead_min.iloc[0] == 5


def test_results_void_and_profit(db):
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))
    _predict(db)
    with pr._con() as con:
        con.execute("INSERT INTO results VALUES ('E1','nba','Home','final',0,NULL,'x','espn','')")
    e = pr.evaluate(now=AFTER)
    assert e.result.iloc[0] == "W" and abs(e.profit_units.iloc[0] - 1.2) < 1e-9


def test_tennis_set_counting():
    assert pr._sets_completed([6, 3], [4, 1]) == 1 and pr._sets_completed([7, 2], [6, 0]) == 1
    assert pr._sets_completed([3], [2]) == 0


def test_close_is_not_reported_before_the_start(db):
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))
    _predict(db)
    oa.write_snapshots(snap("2026-12-03T23:00:00Z", 60, 1.9, 2.0))
    assert pr.evaluate(now=T0 - pd.Timedelta(minutes=30)).p_close.isna().all()   # provisional -> withheld
    assert pr.evaluate(now=AFTER).p_close.notna().all()


def test_later_snapshot_without_sharp_quote_keeps_sharp_close(db):
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))
    _predict(db)
    oa.write_snapshots(snap("2026-12-03T23:00:00Z", 60, 1.9, 2.0))                  # last sharp quote
    oa.write_snapshots(snap("2026-12-03T23:55:00Z", 5, 1.8, 2.1, book="sportsbet", sharp=0))
    e = pr.evaluate(now=AFTER)
    assert e.close_book.iloc[0] == "pinnacle" and e.close_lead_min.iloc[0] == 60 and e.near_close.iloc[0] == 0


def test_near_close_flag(db):
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))
    _predict(db)
    oa.write_snapshots(snap("2026-12-03T23:45:00Z", 15, 1.9, 2.0))
    assert pr.evaluate(now=AFTER).near_close.iloc[0] == 1
