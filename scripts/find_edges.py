"""Live +EV scan: odds -> model -> fair prices -> edges -> audit gates -> report.

  python -m scripts.find_edges --sport nba
  python -m scripts.find_edges --sport tennis --tour atp
  python -m scripts.find_edges --sport nba --mode mock      # synthetic fixtures, zero quota

Outputs reports/edges/<sport>_<stamp>.csv and latest_<sport>.md. Edges with audit=PASS/WARN and
flag_ev=True are appended to reports/edges/bets_log.csv (paper log for CLV tracking) unless synthetic.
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
from shared.paths import REPORTS, ensure

SHOW = ["audit", "flag_ev", "market", "outcome", "point", "best_book", "best_price", "p_model", "p_sharp",
        "sharp_source", "p_blend", "ev_pct", "edge_bps", "kelly_stake", "units_str", "stake_dollars", "n_retail_books", "home_team",
        "away_team", "commence_time", "audit_reasons"]


def run_nba(client: OddsApiClient | None, days: int, refresh: bool, long: pd.DataFrame | None = None):
    """`long` = an already-archived odds snapshot (paper trading): priced as-is, no API call, not re-appended."""
    from nba.availability import player_impacts
    from nba.predict import model_rows_for_odds, slate
    if long is None:
        events, snap = client.odds("basketball_nba")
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
    md = [f"# {tag.upper()} edge scan {stamp}" + (" — SYNTHETIC MOCK ODDS, NOT REAL PRICES" if synthetic else ""), "",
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
    print(f"\nflagged +EV: {int(edges.flag_ev.sum())} | audit PASS/WARN among flagged: {len(bets)}"
          f"\nreport: {out / f'latest_{tag}.md'}")


if __name__ == "__main__":
    main()
