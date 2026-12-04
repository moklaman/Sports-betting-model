"""Live candidate scan: odds -> model -> fair prices -> candidates -> audit gates -> report (paper only).

EV is model-implied versus the blended price and unvalidated (CLAUDE.md claim ladder). Fresh paid /odds calls made
here are logged to data/odds_archive.db fetch_log with status 'manual' so the collector's reserve sees them.

  python -m scripts.find_edges --sport nba
  python -m scripts.find_edges --sport tennis --tour atp
  python -m scripts.find_edges --sport nba --mode mock      # synthetic fixtures, zero quota

Outputs reports/edges/<sport>_<stamp>.csv and latest_<sport>.md. Edges with audit=PASS/WARN and
flag_ev=True are appended to reports/edges/bets_log.csv (legacy paper log; not CLV evidence) unless synthetic.
"""
from __future__ import annotations

import argparse
from datetime import date

import pandas as pd

from audit import gates
from data_connectors.espn_client import EspnClient, parse_tennis_scoreboard
from data_connectors.odds_api_client import OddsApiClient, to_long
from markets import clv, staking
from markets.edge import find_edges
from shared.evidence import CANDIDATE_SCAN, stale_banner
from shared.paths import REPORTS, ensure

SHOW = ["snapshot_utc", "audit", "flag_ev", "market", "outcome", "point", "best_book", "best_price", "p_model", "p_sharp",
        "sharp_source", "p_blend", "ev_pct", "edge_bps", "kelly_stake", "units_str", "stake_dollars", "n_retail_books", "home_team",
        "away_team", "commence_time", "audit_reasons"]


def _log_manual(client: OddsApiClient, key: str, events, snap) -> None:
    """Record a FRESH paid /odds call (not mock, not served from cache) in the collector's fetch_log."""
    if client is None or client.mode == "mock" or not snap:
        return
    from data_connectors import odds_archive as oa
    fetched = pd.Timestamp(snap)
    if (oa.now_utc() - fetched).total_seconds() >= 60:      # served from cache: no credits spent
        return
    q = client.last_quota or {}
    rem = q.get("x-requests-remaining")
    oa.log_fetch("odds_api", key, "", "manual", len(events or []), 0, int(float(q.get("x-requests-last", 0) or 0)),
                 int(float(rem)) if rem not in (None, "") else None, "find_edges manual scan", at=fetched)


def run_nba(client: OddsApiClient | None, days: int, refresh: bool, long: pd.DataFrame | None = None):
    """`long` = an already-archived odds snapshot (paper trading): priced as-is, no API call, not re-appended."""
    from nba.availability import player_impacts
    from nba.predict import model_rows_for_odds, slate
    if long is None:
        events, snap = client.odds("basketball_nba")
        _log_manual(client, "basketball_nba", events, snap)
        long = to_long(events, snap, "basketball_nba")
        clv.append_snapshot("nba", long)
    up, inj = slate(days_ahead=days, refresh=refresh)
    model = model_rows_for_odds(up, long)
    edges = find_edges(long, model if not model.empty else pd.DataFrame(columns=["event_id", "market", "outcome", "point", "p_model"]), "nba")
    if not up.empty and not long.empty:
        ev = long.drop_duplicates("event_id")[["event_id", "home_team", "away_team"]]
        from nba.teams import NAME_TO_TRI
        ev["home"], ev["away"] = ev.home_team.map(NAME_TO_TRI), ev.away_team.map(NAME_TO_TRI)
        up = up.merge(ev[["event_id", "home", "away"]], on=["home", "away"], how="inner")
    impacts = player_impacts(int(up.season.max())) if not up.empty else pd.DataFrame()
    return gates.nba(edges, up, inj, impacts), up


def run_tennis(client: OddsApiClient | None, tour: str, long: pd.DataFrame | None = None):
    """`long` = an already-archived odds snapshot (paper trading): priced as-is, no API call, not re-appended."""
    from tennis.ingest import build
    from tennis.predict import apply_residual, model_rows_for_odds, residual_live, slate
    fresh = long is None
    if fresh:
        keys = client.active_keys(f"tennis_{tour}")
        sports = {s["key"]: s.get("title", s["key"]) for s in client.sports()}
        longs = []
        for k in keys:
            events, snap = client.odds(k)
            _log_manual(client, k, events, snap)
            longs.append(to_long(events, snap, k).assign(sport_title=sports.get(k, k)))
        long = pd.concat(longs, ignore_index=True) if longs else pd.DataFrame()
    if long.empty:
        print(f"[edges] no active {tour} markets")
        return pd.DataFrame(), pd.DataFrame()
    if fresh:
        clv.append_snapshot(f"tennis_{tour}", long)
    ev = long.drop_duplicates("event_id")[["event_id", "home_team", "away_team", "commence_time", "sport_title"]]
    sch = slate(tour, ev)
    model = model_rows_for_odds(sch, long)
    empty = pd.DataFrame(columns=["event_id", "market", "outcome", "point", "p_model"])
    edges = find_edges(long, model if not model.empty else empty, "tennis")
    res = residual_live(tour)
    if res is not None and not edges.empty and not sch.empty:
        # market-residual layer: re-anchor the model on the live devigged sharp price, then re-price
        h2h = edges[(edges.market == "h2h") & edges.p_sharp.notna()]
        p1 = sch.set_index("event_id").p1_name
        sharp_p1 = h2h[h2h.outcome == h2h.event_id.map(p1)].set_index("event_id").p_sharp
        sch = apply_residual(sch, res, sharp_p1)
        model = model_rows_for_odds(sch, long)
        edges = find_edges(long, model if not model.empty else empty, "tennis")
        print(f"[edges] tennis model: market-residual (b_mkt={res.b_mkt:.3f})")
    sb, meta = EspnClient().tennis_scoreboard(tour, date.today())
    espn_today = parse_tennis_scoreboard(sb, tour, meta["fetched_utc"])
    hist = build(tour, range(2000, date.today().year + 1), do_download=False)
    return gates.tennis(edges, sch, hist, espn_today), sch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", choices=["nba", "tennis"], required=True)
    ap.add_argument("--tour", default="atp", choices=["atp", "wta"])
    ap.add_argument("--mode", choices=["live", "cache", "mock"])
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--no-refresh", action="store_true")
    a = ap.parse_args()
    client = OddsApiClient(mode=a.mode)
    print(f"[edges] odds mode = {client.mode}")
    if a.sport == "nba":
        edges, _ = run_nba(client, a.days, not a.no_refresh)
        tag = "nba"
    else:
        edges, _ = run_tennis(client, a.tour)
        tag = f"tennis_{a.tour}"
    out = ensure(REPORTS / "edges")
    stamp = pd.Timestamp.now(tz="UTC").strftime("%Y%m%dT%H%M%SZ")
    if edges.empty:
        print("[edges] nothing to price")
        return
    edges = staking.apply(edges)
    edges.to_csv(out / f"{tag}_{stamp}.csv", index=False)
    cols = [c for c in SHOW if c in edges]
    top = edges[cols].head(40)
    synthetic = bool(edges.get("synthetic", pd.Series([False])).any())
    snaps = pd.to_datetime(edges.get("snapshot_utc", pd.Series(dtype=str)), utc=True, errors="coerce").dropna()
    snap_utc = snaps.min() if len(snaps) else None
    age = (pd.Timestamp.now(tz="UTC") - snap_utc).total_seconds() / 60 if snap_utc is not None else float("nan")
    md = [f"# {tag.upper()} candidate scan {stamp}" + (" — SYNTHETIC MOCK ODDS, NOT REAL PRICES" if synthetic else ""), "",
          CANDIDATE_SCAN, "",
          f"odds snapshot_utc: {snap_utc.strftime('%Y-%m-%dT%H:%M:%SZ') if snap_utc is not None else 'n/a'} "
          f"| age at report: {age:.0f} min", stale_banner(age) if age == age else "", "",
          f"odds mode: {client.mode} | regions={client.regions} markets={client.markets} | quota: {client.last_quota or 'n/a'}",
          f"staking: 1u = {staking.load_config().unit_size_pct}% of ${staking.load_config().bankroll:,.0f} "
          f"(${staking.load_config().unit_dollars:,.2f}), cap {staking.load_config().max_units}u, WARN scaled", "",
          top.to_markdown(index=False, floatfmt=".4f")]
    (out / f"latest_{tag}.md").write_text("\n".join(md))
    bets = edges[edges.flag_ev & edges.audit.isin(["PASS", "WARN"])]
    if not synthetic and not bets.empty:
        bets.assign(sport=tag.split("_")[0] if tag == "nba" else tag, logged_utc=stamp).to_csv(
            clv.BETS_LOG, mode="a", header=not clv.BETS_LOG.exists(), index=False)
    print(top.to_string(index=False, max_colwidth=60))
    print(f"\ncandidates (model-implied EV >= MIN_EV, unvalidated, paper only): {int(edges.flag_ev.sum())} "
          f"| audit PASS/WARN among them: {len(bets)} | snapshot age {age:.0f} min"
          f"\nreport: {out / f'latest_{tag}.md'}")


if __name__ == "__main__":
    main()
