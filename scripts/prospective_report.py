"""Weekly prospective research report -> reports/prospective/weekly_<ISO week>.md (+ to-date section).

  python -m scripts.prospective_report                 # the current ISO week (UTC)
  python -m scripts.prospective_report --week 2026-W49

Evidence labels (CLAUDE.md "Evidence and claims protocol"), counted on non-void paper bets with an INDEPENDENT near
close (a strictly later pre-match sharp snapshot observed 0-30 min before the latest known start, read after it):
  INSUFFICIENT  < 50
  EXPLORATORY   50-199
  PRELIMINARY   >= 200 (still not an approved strategy; CONFIRMED needs >= 1,000 and the user's decision)
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from data_connectors import odds_archive as oa
from markets import prospective as pr
from shared.paths import REPORTS, ensure

SPORTS = ("nba", "atp", "wta")


def boot_ci(x: np.ndarray, stat=np.mean, n=2000, seed=3):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 5:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    b = [stat(x[rng.integers(0, len(x), len(x))]) for _ in range(n)]
    return float(np.quantile(b, .05)), float(np.quantile(b, .95))


def label(n: int) -> str:
    return "INSUFFICIENT" if n < 50 else "EXPLORATORY" if n < 200 else "PRELIMINARY"


def pct(v):
    return "" if v is None or v != v else f"{v:+.2%}"


def bet_summary(b: pd.DataFrame) -> dict:
    s = b[b.result.isin(["W", "L"])].sort_values("commence_utc")
    c = b[b.p_close.notna()]
    near = c[c.near_close == 1]
    ladder = near[near.result != "VOID"]          # void (walkover/retirement) bets never count toward the ladder
    out = {"paper_bets": len(b), "settled": len(s), "evidence": label(len(ladder)), "ladder_n": len(ladder),
           "with_close": len(c), "near_close": len(near), "missing_close": int(b.p_close.isna().sum())}
    if len(near):   # headline: independent close observed <= 30 min before the start
        lo, hi = boot_ci(near.clv_pct.values)
        out.update(near_avg_clv=near.clv_pct.mean(), near_avg_clv_ci90=f"[{pct(lo)}, {pct(hi)}]",
                   near_avg_clv_logodds=round(near.clv_logodds.mean(), 4))
    if len(c):
        lo, hi = boot_ci(c.clv_pct.values)
        out.update(avg_clv=c.clv_pct.mean(), avg_clv_ci90=f"[{pct(lo)}, {pct(hi)}]", median_clv=c.clv_pct.median(),
                   avg_clv_logodds=round(c.clv_logodds.mean(), 4), pct_beat_close_fair=c.beat_close_fair.mean(),
                   pct_beat_book_close=c.beat_book_close.mean(), median_close_lead_min=round(c.close_lead_min.median(), 1))
    if len(s):
        roi = s.profit_units.sum() / s.units.sum()
        rng = np.random.default_rng(5)
        idx = rng.integers(0, len(s), (2000, len(s)))
        boots = s.profit_units.values[idx].sum(1) / s.units.values[idx].sum(1)
        cum = s.profit_units.cumsum()
        out.update(units_staked=round(s.units.sum(), 2), net_units=round(s.profit_units.sum(), 2), roi=roi,
                   roi_ci90=f"[{pct(np.quantile(boots, .05))}, {pct(np.quantile(boots, .95))}]",
                   max_drawdown_u=round(float((cum - cum.cummax().clip(lower=0)).min()), 2),
                   avg_ev=b.ev_pct.mean(), avg_model_p=b.p_model.mean(), avg_market_p=b.p_sharp.mean())
    return out


def fmt_row(d: dict) -> dict:
    return {k: (pct(v) if k in ("avg_clv", "median_clv", "roi", "avg_ev", "near_avg_clv") else
                f"{v:.1%}" if k.startswith("pct_") and v == v else v) for k, v in d.items()}


def by_group(b: pd.DataFrame, col: str) -> pd.DataFrame:
    c = b[b.p_close.notna()]
    if c.empty:
        return pd.DataFrame()
    return (c.groupby(col, observed=True).agg(bets=("clv_pct", "size"), avg_clv=("clv_pct", "mean"),
                                              median_clv=("clv_pct", "median"), beat_close=("beat_close_fair", "mean"))
            .reset_index().round(4))


def report(week: str | None = None) -> str:
    now = oa.now_utc()
    wk = week or f"{now.isocalendar().year}-W{now.isocalendar().week:02d}"
    start = pd.Timestamp.fromisocalendar(int(wk[:4]), int(wk.split("W")[1]), 1).tz_localize("UTC")
    end = start + pd.Timedelta(days=7)
    in_wk = lambda t: (pd.to_datetime(t, utc=True) >= start) & (pd.to_datetime(t, utc=True) < end)  # noqa: E731
    snaps = oa.read("SELECT source, sport, source_event_id, commence_utc, bookmaker, slot, fetched_utc FROM snapshots "
                    "WHERE price_type='observed' AND is_prematch=1")
    log = oa.read("SELECT * FROM fetch_log")
    allp = pr.evaluate(only_bets=False)
    bets = allp[allp.paper_bet == 1] if not allp.empty else allp
    L = [f"# Prospective odds & paper-trading report, {wk}",
         f"Window {start:%Y-%m-%d} → {end:%Y-%m-%d} UTC · generated {oa.iso(now)} · production rules unchanged · "
         "paper only, no real bets.\n",
         "Evidence labels (`ladder_n` = non-void bets with an independent close 0–30 min before the latest known start): "
         "INSUFFICIENT < 50 · "
         "EXPLORATORY 50–199 · PRELIMINARY ≥ 200. No label here means 'profitable' or 'approved'; CONFIRMED needs "
         "≥ 1,000 and a user decision (CLAUDE.md). Headline CLV = `near_avg_clv`; `avg_clv` includes earlier proxy "
         "closes. ROI and CLV intervals are 90% bootstrap. Evidence class: LIVE (prospective, timestamped).\n"]
    for title, mask_p, mask_s in (("This week", lambda d: in_wk(d.commence_utc), lambda d: in_wk(d.commence_utc)),
                                  ("To date (all weeks)", lambda d: d.index == d.index, lambda d: d.index == d.index)):
        L.append(f"## {title}\n")
        rows = []
        for sp in SPORTS:
            sn = snaps[(snaps.sport == sp)] if not snaps.empty else snaps
            sn = sn[mask_s(sn)] if not sn.empty else sn
            pp = allp[(allp.sport == sp)] if not allp.empty else allp
            pp = pp[mask_p(pp)] if not pp.empty else pp
            bb = pp[pp.paper_bet == 1] if not pp.empty else pp
            r = {"sport": sp, "events_monitored": sn.source_event_id.nunique() if not sn.empty else 0,
                 "events_priced": pp.source_event_id.nunique() if not pp.empty else 0,
                 "eligible_predictions": len(pp)}
            r.update(fmt_row(bet_summary(bb)) if not bb.empty else {"paper_bets": 0, "evidence": "INSUFFICIENT"})
            rows.append(r)
        L += [pd.DataFrame(rows).fillna("").to_markdown(index=False), ""]
    wb = bets[in_wk(bets.commence_utc)] if not bets.empty else bets
    for col, name in (("best_book", "bookmaker"), ("market", "market")):
        g = by_group(wb, col) if not wb.empty else pd.DataFrame()
        L += [f"### CLV by {name} (this week)\n", g.to_markdown(index=False) if not g.empty else "_no bets with a close_", ""]
    if not wb.empty:
        wb = wb.assign(odds_range=pd.cut(wb.best_price, [1, 1.5, 2, 2.5, 3.5, 1000],
                                         labels=["<1.5", "1.5-2", "2-2.5", "2.5-3.5", "3.5+"]))
        g = by_group(wb, "odds_range")
        L += ["### CLV by odds range (this week)\n", g.to_markdown(index=False) if not g.empty else "_none_", ""]
    # collection health
    L.append("## Data collection\n")
    if not log.empty:
        lw = log[in_wk(log.fetched_utc)]
        h = lw.groupby(["source", "status"]).agg(requests=("status", "size"), credits=("credits_cost", "sum"),
                                                 rows=("rows_inserted", "sum")).reset_index()
        L += [h.to_markdown(index=False), ""]
        fails = lw[~lw.status.isin(["ok", "cache_hit"])]
        L += ["### Failures and skipped requests\n",
              fails[["fetched_utc", "source", "sport_key", "slots", "status", "error"]].tail(30).to_markdown(index=False)
              if not fails.empty else "_none_", ""]
        rem = log.credits_remaining.dropna()
        L.append(f"Odds API credits remaining (last seen): {int(rem.iloc[-1]) if len(rem) else 'n/a'}\n")
    if not snaps.empty:
        sw = snaps[in_wk(snaps.commence_utc)]
        cfg = oa.load_config()
        cov = []
        for src, sc in cfg["sources"].items():
            s = sw[sw.source == src]
            for sp in SPORTS:
                x = s[s.sport == sp]
                n = x.source_event_id.nunique()
                if not n:
                    continue
                r = {"source": src, "sport": sp, "events": n}
                for o in sc["offsets"]:
                    r[f"T-{o}"] = f"{x[x.slot == f'T-{o}'].source_event_id.nunique() / n:.0%}"
                cov.append(r)
        L += ["### Schedule slot completion (share of events with a snapshot in the slot)\n",
              pd.DataFrame(cov).to_markdown(index=False) if cov else "_none_", ""]
        oaw = sw[sw.source == "odds_api"]
        if not oaw.empty:
            books = cfg["paper_trading"]["priority_books"]
            cov2 = []
            for sp in SPORTS:
                x = oaw[oaw.sport == sp]
                n = x.source_event_id.nunique()
                if n:
                    cov2.append({"sport": sp, "events": n, **{b: f"{x[x.bookmaker == b].source_event_id.nunique() / n:.0%}"
                                                               for b in books}})
            L += ["### Priority bookmaker coverage (share of events quoted at least once)\n",
                  pd.DataFrame(cov2).to_markdown(index=False) if cov2 else "_none_",
                  "\nbet365 is not offered by The Odds API; it can only come from SofaScore exports (provider 1).\n"]
    dl = pr._con().execute("SELECT run_utc, sport, decision_snapshot_utc, status, note FROM decision_log "
                           "WHERE status != 'ok' ORDER BY run_utc DESC LIMIT 20").fetchall()
    if dl:
        L += ["### Paper-decision problems\n",
              pd.DataFrame(dl, columns=["run_utc", "sport", "snapshot", "status", "note"]).to_markdown(index=False), ""]
    out = ensure(REPORTS / "prospective") / f"weekly_{wk}.md"
    out.write_text("\n".join(L))
    return str(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--week")
    print(report(ap.parse_args().week))
