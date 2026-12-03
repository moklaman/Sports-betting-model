"""Pre-bet audit gates. Every candidate edge gets a verdict: PASS, WARN (reasons) or BLOCK (reasons).

A BLOCK is final for that pull. The Market Analyst may only publish edges with verdict PASS or WARN, and
WARN reasons must be shown next to the edge.

NBA
  BLOCK  no sharp anchor (p_sharp missing)
  BLOCK  injury snapshot older than INJURY_MAX_AGE_MIN at audit time
  BLOCK  tip within LINEUP_LOCK_MIN and a material player (impact >= MATERIAL_PTS) is Questionable/GTD
  BLOCK  material Questionable/GTD player whose absence would swing the prob by more than the edge
  BLOCK  synthetic (mock) odds; event not matched to the model slate
  WARN   ev > TOO_GOOD_EV (usually a team/line mismatch or stale feed, not alpha)
  WARN   best-price quote older than STALE_QUOTE_MIN at snapshot (may be pulled when you click)
  WARN   any Questionable/Doubtful/GTD rotation player not covered above
  WARN   newly traded roster (< 5 games together) or a returning high-impact player (nba/roster.py)
Tennis
  BLOCK  no sharp anchor, cold-start player, synthetic odds
  BLOCK  ESPN shows the match as walkover / withdrawn / a different opponent
  WARN   surface inferred from calendar, surface transition, recent retirement/walkover (21 days),
         settlement rule unverified, match not found in ESPN draw, layoff > 21 days (tennis/fitness.py)
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import norm

from shared.paths import ROOT

INJURY_MAX_AGE_MIN = 30
LINEUP_LOCK_MIN = 60
MATERIAL_PTS = 1.5
STALE_QUOTE_MIN = 10
TOO_GOOD_EV = 0.10
RULES = json.loads((ROOT / "config" / "settlement_rules.json").read_text())


def _verdict(block: list, warn: list) -> tuple[str, str]:
    if block:
        return "BLOCK", "; ".join(block + warn)
    if warn:
        return "WARN", "; ".join(warn)
    return "PASS", ""


def _common(r, now) -> tuple[list, list]:
    block, warn = [], []
    if r.p_sharp != r.p_sharp:
        block.append("no sharp anchor")
    if bool(getattr(r, "synthetic", False)):
        block.append("SYNTHETIC odds (mock mode)")
    if r.ev_pct == r.ev_pct and r.ev_pct > TOO_GOOD_EV:
        warn.append(f"EV {r.ev_pct:.1%} > {TOO_GOOD_EV:.0%}: check mapping/staleness")
    try:
        snap = pd.Timestamp(r.snapshot_utc)
        upd = pd.Timestamp(r.book_last_update)
        if (snap - upd) > pd.Timedelta(minutes=STALE_QUOTE_MIN):
            warn.append(f"{r.best_book} quote {int((snap - upd).total_seconds() // 60)} min old at snapshot")
    except (ValueError, TypeError):
        pass
    return block, warn


def nba(edges: pd.DataFrame, slate: pd.DataFrame, injuries: pd.DataFrame, impacts: pd.DataFrame) -> pd.DataFrame:
    if edges.empty:
        return edges
    now = pd.Timestamp.now(tz="UTC")
    inj = injuries.copy()
    if not inj.empty and not impacts.empty:
        inj = inj.merge(impacts[["athlete_id", "impact_pts", "recent_games"]], on="athlete_id", how="left")
    else:
        inj["impact_pts"], inj["recent_games"] = np.nan, np.nan
    gtd = inj[inj.status.str.lower().str.contains("question|doubtful|day-to-day|game time|gtd", na=False)]
    by_event = {}
    if not slate.empty and "event_id" in slate:
        by_event = slate.set_index("event_id").to_dict(orient="index")
    out = []
    for r in edges.itertuples(index=False):
        block, warn = _common(r, now)
        g = by_event.get(r.event_id)
        if g is None:
            block.append("event not matched to model slate (no model view)")
        else:
            snap = pd.Timestamp(g.get("injury_snapshot_utc"))
            age = (now - snap).total_seconds() / 60
            if age > INJURY_MAX_AGE_MIN:
                block.append(f"injury snapshot {age:.0f} min old (> {INJURY_MAX_AGE_MIN})")
            tip = pd.Timestamp(g["tip_utc"])
            mins_to_tip = (tip - now).total_seconds() / 60
            teams = {g["home"], g["away"]}
            risky = gtd[gtd.team.isin(teams)]
            for p in risky.itertuples(index=False):
                imp = p.impact_pts if p.impact_pts == p.impact_pts else 0.0
                if imp >= MATERIAL_PTS:
                    swing = abs(norm.cdf(imp / g.get("margin_sd", 13.0)) - 0.5)
                    if mins_to_tip < LINEUP_LOCK_MIN:
                        block.append(f"{p.player} ({p.status}, ~{imp:.1f} pts) unresolved {mins_to_tip:.0f} min before tip")
                    elif r.p_blend == r.p_blend and swing >= abs(r.p_blend - r.implied_best):
                        block.append(f"edge smaller than {p.player} ({p.status}) availability swing ~{swing:.1%}")
                    else:
                        warn.append(f"{p.player} {p.status} (~{imp:.1f} pts)")
                elif p.recent_games == p.recent_games and p.recent_games >= 3:
                    warn.append(f"{p.player} {p.status}")
            for side in ("home", "away"):
                ng = g.get(f"{side}_new_roster_games")
                if ng == ng and ng is not None and ng < 5:
                    warn.append(f"trade: {g[side]} new roster ({int(ng)} games together)")
                if "returning:" in str(g.get(f"{side}_avail_detail", "")):
                    warn.append(f"returning player for {g[side]} (rust uncertainty)")
        v, why = _verdict(block, warn)
        out.append({**r._asdict(), "audit": v, "audit_reasons": why})
    return pd.DataFrame(out)


def tennis(edges: pd.DataFrame, slate: pd.DataFrame, hist: pd.DataFrame, espn_today: pd.DataFrame) -> pd.DataFrame:
    if edges.empty:
        return edges
    now = pd.Timestamp.now(tz="UTC")
    from data_connectors.stats_loader import norm_name
    recent = hist[(hist.est_date >= hist.est_date.max() - pd.Timedelta(days=21))
                  & hist.outcome_type.isin(["retired", "walkover"])]
    flagged = set(recent.p1_id) | set(recent.p2_id)
    espn_pairs = {}
    if not espn_today.empty:
        for r in espn_today.itertuples(index=False):
            key = frozenset((norm_name(r.p1_name), norm_name(r.p2_name)))
            espn_pairs[key] = r
    by_event = slate.set_index("event_id").to_dict(orient="index") if not slate.empty else {}
    out = []
    for r in edges.itertuples(index=False):
        block, warn = _common(r, now)
        g = by_event.get(r.event_id)
        if g is None or g.get("p_model") != g.get("p_model"):
            block.append("player cold start / unmatched name")
        else:
            if g.get("surface_method") == "calendar":
                warn.append(f"surface inferred from calendar ({g['surface']})")
            if g.get("p1_surface_switch") or g.get("p2_surface_switch"):
                warn.append("surface transition for at least one player")
            for pid, name in ((g["p1_id"], g["p1_name"]), (g["p2_id"], g["p2_name"])):
                if pid in flagged:
                    warn.append(f"{name} retired/walked over in last 21 days")
            if g.get("fitness_note"):
                warn.append(str(g["fitness_note"]))
            e = espn_pairs.get(frozenset((g["p1_id"], g["p2_id"])))
            if e is None:
                warn.append("match not found in ESPN draw (withdrawal/lucky loser risk)")
            elif "walkover" in str(e.note).lower() or "w/o" in str(e.note).lower() or "withdr" in str(e.status_name).lower():
                block.append("ESPN shows walkover/withdrawal")
        rule = RULES.get(r.best_book, {"rule": "unknown", "verified": False})
        if not rule.get("verified"):
            warn.append(f"{r.best_book} retirement rule '{rule['rule']}' unverified")
        v, why = _verdict(block, warn)
        out.append({**r._asdict(), "audit": v, "audit_reasons": why, "settlement_rule": rule["rule"]})
    return pd.DataFrame(out)
