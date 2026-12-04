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


def snap(fetched, mins_before, price_home, price_away, book="pinnacle", sharp=1, eid="E1", start=T0, ex=0):
    f = pd.Timestamp(fetched)
    rows = []
    for o, pr_ in (("Home", price_home), ("Away", price_away)):
        rows.append({"source": "odds_api", "source_event_id": eid, "sport": "nba", "sport_key": "basketball_nba",
                     "competition": "NBA", "participant_home": "Home", "participant_away": "Away",
                     "commence_utc": oa.iso(start), "market": "h2h", "outcome": o, "point": np.nan, "bookmaker": book,
                     "bookmaker_title": book, "decimal_odds": pr_, "original_odds": str(pr_), "book_last_update_utc": None,
                     "fetched_utc": oa.iso(f), "fetched_sydney": oa.sydney(f), "is_prematch": int(f < start),
                     "minutes_to_start": (start - f).total_seconds() / 60, "slot": "x", "price_type": "observed",
                     "is_sharp": sharp, "is_exchange": ex})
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


def test_close_skips_a_later_snapshot_whose_sharp_quote_is_invalid(db):
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))
    _predict(db)
    oa.write_snapshots(snap("2026-12-03T23:00:00Z", 60, 1.9, 2.0))                     # valid sharp quote
    one_sided = snap("2026-12-03T23:55:00Z", 5, 1.95, 2.0, book="betfair_ex_au", sharp=0, ex=1).iloc[:1]
    oa.write_snapshots(one_sided)                                                         # devig rejects it
    e = pr.evaluate(now=AFTER)
    assert e.p_close.notna().all() and e.close_book.iloc[0] == "pinnacle" and e.close_lead_min.iloc[0] == 60


def test_lead_is_measured_from_the_latest_known_start(db):
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))
    _predict(db)
    later = T0 + pd.Timedelta(hours=2)                                                    # rescheduled +2h
    oa.write_snapshots(snap("2026-12-04T00:30:00Z", 90, 1.9, 2.0, start=later))
    e = pr.evaluate(now=later + pd.Timedelta(hours=3))
    assert e.close_lead_min.iloc[0] == 90 and e.near_close.iloc[0] == 0
    assert pr.evaluate(now=T0 + pd.Timedelta(hours=1)).p_close.isna().all()             # not started yet


def test_snapshot_after_an_earlier_moved_start_is_not_a_close(db):
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))
    _predict(db)
    earlier = T0 - pd.Timedelta(minutes=30)                                               # real start 23:30
    oa.write_snapshots(snap("2026-12-03T23:20:00Z", 40, 1.95, 1.95))                    # genuinely pre-match
    oa.write_snapshots(snap("2026-12-03T23:35:00Z", 25, 1.9, 2.0))                      # API still said 00:00
    oa.write_snapshots(snap("2026-12-03T23:40:00Z", 0, 1.8, 2.1, start=earlier))        # API now says 23:30
    e = pr.evaluate(now=AFTER)
    # 23:35 looked pre-match against the stale start but is after the latest known start (23:30) -> excluded
    assert e.close_fetched_utc.iloc[0] == "2026-12-03T23:20:00Z" and e.close_lead_min.iloc[0] == 10


def test_betfair_fallback_is_the_decision_side_rule(db):
    from markets.edge import fair_probs, find_edges
    f = "2026-12-03T23:50:00Z"
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))
    _predict(db)
    for book, h, a in (("betfair_ex_au", 1.80, 2.30), ("betfair_ex_eu", 2.10, 1.85)):
        oa.write_snapshots(snap(f, 10, h, a, book=book, sharp=0, ex=1))
    oa.write_snapshots(snap(f, 10, 1.9, 1.9, book="sportsbet", sharp=0))
    long = pr.snapshot_long(f, "basketball_nba")
    model = pd.DataFrame({"event_id": ["E1", "E1"], "market": "h2h", "outcome": ["Home", "Away"], "point": np.nan,
                          "p_model": [.5, .5]})
    decision_side = find_edges(long, model, "nba").set_index("outcome").p_sharp            # frozen production rule
    close_side = pr.sharp_fair(fair_probs(long), oa.load_config()["paper_trading"]["sharp_books"]).set_index("outcome")
    assert abs(decision_side["Home"] - close_side.p_close["Home"]) < 1e-12
    e = pr.evaluate(now=AFTER)
    assert e.close_book.iloc[0] == "betfair:betfair_ex_au+betfair_ex_eu"
    assert abs(e.p_close.iloc[0] - decision_side["Home"]) < 1e-12


def test_config_sharp_books_cover_every_betfair_exchange():
    from markets.edge import EXCHANGE_COMMISSION
    books = oa.load_config()["paper_trading"]["sharp_books"]
    assert books[0] == "pinnacle" and all(b in books for b in EXCHANGE_COMMISSION if b.startswith("betfair_ex"))


def test_void_bets_do_not_count_toward_the_ladder(db):
    from scripts import prospective_report as rep
    oa.write_snapshots(snap("2026-12-03T20:00:00Z", 240, 2.0, 1.9))
    _predict(db)
    oa.write_snapshots(snap("2026-12-03T23:50:00Z", 10, 1.9, 2.0))
    with pr._con() as con:
        con.execute("INSERT INTO results VALUES ('E1','nba','Home','walkover',1,NULL,'x','espn','')")
    e = pr.evaluate(now=AFTER)
    assert e.near_close.iloc[0] == 1 and e.result.iloc[0] == "VOID"
    assert rep.bet_summary(e)["ladder_n"] == 0


def test_credit_state_cap_ignores_manual_calls_but_remaining_sees_them(db):
    now = pd.Timestamp("2026-12-04T05:00:00Z")
    oa.log_fetch("odds_api", "basketball_nba", "T-360", "ok", 7, 10, 2, 480, at=now - pd.Timedelta(hours=2))
    oa.log_fetch("odds_api", "basketball_nba", "", "manual", 7, 0, 2, 470, at=now - pd.Timedelta(hours=1))
    assert co.credit_state(now) == (2, 470)


def test_manual_scan_logging_only_for_fresh_paid_calls(db):
    from scripts import find_edges as fe

    class Cli:
        mode, last_quota = "live", {"x-requests-last": "2", "x-requests-remaining": "321"}
    fe._log_manual(Cli(), "basketball_nba", [{}], oa.iso(oa.now_utc()))                 # fresh -> logged
    fe._log_manual(Cli(), "basketball_nba", [{}], "2026-01-01T00:00:00Z")                # cached -> not logged
    Cli.mode = "mock"
    fe._log_manual(Cli(), "basketball_nba", [{}], oa.iso(oa.now_utc()))                 # mock -> not logged
    log = oa.read("SELECT status, credits_cost, credits_remaining FROM fetch_log")
    assert log.values.tolist() == [["manual", 2, 321]]
