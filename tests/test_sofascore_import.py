"""SofaScore integration layer on a SYNTHETIC fixture (tests/fixtures/sofascore_synthetic): no network, no data/."""
from pathlib import Path

import pandas as pd

from data_connectors.sofascore import importer
from data_connectors.sofascore.normalizer import normalize_events, normalize_odds, read_export
from data_connectors.sofascore.validator import validate

FX = Path(__file__).parent / "fixtures" / "sofascore_synthetic"


def _load():
    ev = normalize_events(read_export(FX / "events.jsonl"))
    raw = read_export(FX / "odds.jsonl")
    return ev, raw


def test_price_types_never_inferred_from_order():
    ev, raw = _load()
    long = normalize_odds(raw, ev)
    cur = long[long.price_field == "decimal"]
    nba = cur[cur.source_event_id == "900001"]
    # reads before tip are timestamped snapshots, the post-tip read is NOT "closing", the live read is live
    assert set(nba[nba.fetched_at_utc.str.startswith("2026-10-31")].price_type) == {"snapshot"}
    assert set(nba[nba.fetched_at_utc.str.startswith("2026-11-01T03")].price_type) == {"prematch_unknown_time"}
    assert set(nba[nba.is_live == True].price_type) == {"live"}  # noqa: E712
    assert "closing" not in set(long.price_type)
    init = long[(long.price_field == "initial_decimal") & (long.is_live == False)]  # noqa: E712
    assert set(init.price_type) == {"opening"} and init.price_timestamp_utc.isna().all()
    assert long[long.price_type == "snapshot"].price_timestamp_utc.notna().all()


def test_no_bookmaker_invented_and_sides_mapped():
    ev, raw = _load()
    long = normalize_odds(raw, ev)
    t = long[long.source_event_id == "900002"]
    assert t.provider_name.isna().all() and set(t.provider_id) == {5}
    assert set(long[long.market == "h2h"].side) == {"home", "away"}


def test_validation_flags_duplicates_and_missing_names():
    ev, raw = _load()
    checks, ok = validate(raw, ev)
    c = {r["check"]: r["status"] for r in checks}
    assert ok and c["duplicates"] == "WARN" and c["bookmaker_names"] == "WARN" and c["price_roundtrip"] == "PASS"


def test_import_is_idempotent_and_point_in_time(tmp_path):
    db = tmp_path / "h.db"
    r1 = importer.import_exports(FX / "odds.jsonl", FX / "events.jsonl", db=db)
    r2 = importer.import_exports(FX / "odds.jsonl", FX / "events.jsonl", db=db)
    assert r1["odds_inserted"] > 0 and r2["odds_inserted"] == 0 and r2["events_inserted"] == 0
    early = importer.prices_known_before("2026-10-31T18:00:00Z", db=db)
    assert len(early) == 2 and (pd.to_datetime(early.fetched_at_utc) < pd.Timestamp("2026-10-31T18:00:00Z")).all()
    late = importer.prices_known_before("2026-11-05T00:00:00Z", db=db)
    assert set(late.price_type) == {"snapshot"}   # post-start / untimed rows never leak into point-in-time access
