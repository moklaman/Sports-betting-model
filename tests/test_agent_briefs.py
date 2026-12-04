"""CLAUDE.md and .claude/agents/*.md must agree with each other and with the code they describe.

Documentation only drifts silently; these checks make a stale number or a superseded rule fail the suite.
"""
import json
import re

import pytest

from audit import gates
from markets import edge, prospective
from scripts import prospective_report
from shared.paths import ROOT

AGENTS = ROOT / ".claude" / "agents"


def _flat(s: str) -> str:   # collapse line wraps so wrapped sentences still match
    return re.sub(r"\s+", " ", s)


RAW = {p.stem: p.read_text() for p in sorted(AGENTS.glob("*.md"))}
BRIEFS = {k: _flat(v) for k, v in RAW.items()}
CLAUDE = _flat((ROOT / "CLAUDE.md").read_text())
COLLECTION = json.loads((ROOT / "config" / "collection.json").read_text())
# other files that state the same rules (docs and generated-output code)
OTHER = {f: _flat((ROOT / f).read_text()) for f in ("docs/COLLECTOR_SETUP.md", "reports/final_model_recommendation.md",
                                                     "scripts/find_edges.py", "scripts/prospective_report.py")}


def test_four_agents_with_matching_frontmatter():
    assert set(BRIEFS) == {"auditor", "data-scout", "market-analyst", "modeler"}
    for name, text in RAW.items():
        fm = text.split("---")[1]
        assert re.search(rf"^name: {re.escape(name)}$", fm, re.M), name
        assert re.search(r"^tools: .+$", fm, re.M), name


@pytest.mark.parametrize("name", ["auditor", "data-scout", "market-analyst", "modeler"])
def test_every_brief_defers_to_the_evidence_protocol(name):
    t = BRIEFS[name]
    assert "Evidence and claims protocol" in t and "CLAUDE.md" in t


SUPERSEDED = [
    r"SHIP WITH WARNINGS",                    # verdicts are LOG AS PAPER / LOG WITH WARNINGS / BLOCK
    r"T[−-]24h",                              # cadence lives in config/collection.json
    r"Default to `ODDS_API_MODE=cache`",      # cache has no expiry
    r"track CLV on `reports/edges/bets_log\.csv`",
    r"not trainable yet",                     # NBA residual is trainable, not deployed
    r"proven edge",
    r"Pinnacle > Betfair AU > Betfair EU",    # close uses the decision rule: Pinnacle, else mean of Betfair
    r"edge scan",                             # scan output is a "candidate scan"
    r"flagged \+EV",
    r"live \+EV scan",
    r"already requires ≥ 200",
    r"fewer than 50 settled bets",            # the ladder counts non-void near-close bets
]


@pytest.mark.parametrize("pattern", SUPERSEDED)
def test_no_superseded_rule(pattern):
    for name, text in {**BRIEFS, "CLAUDE": CLAUDE, **OTHER}.items():
        assert not re.search(pattern, text), f"{name}: {pattern}"


def test_model_weight_and_min_ev_match_code():
    w = edge.MODEL_WEIGHT
    assert f"NBA {w['nba']}, tennis {w['tennis']}" in BRIEFS["market-analyst"]
    assert f"MIN_EV ({edge.MIN_EV:.0%})" in BRIEFS["market-analyst"]


def test_gate_thresholds_match_code():
    a = BRIEFS["auditor"]
    assert f"more than {gates.INJURY_MAX_AGE_MIN} min old" in a
    assert f"within {gates.LINEUP_LOCK_MIN} min of tip" in a
    assert f"more than {gates.STALE_QUOTE_MIN} min older" in a
    assert f"EV > {gates.TOO_GOOD_EV:.0%}" in a


def test_clv_and_staleness_constants_match_code():
    assert f"0 < lead ≤ {prospective.NEAR_CLOSE_MAX_LEAD_MIN} min before the latest known start" in CLAUDE
    assert f"≤ {prospective.MAX_STALE_MIN} min old" in CLAUDE
    assert COLLECTION["paper_trading"]["decision_min_lead_minutes"] == 30 and "≥ 30 min before the start" in CLAUDE


def test_collection_schedule_matches_config():
    oa_offsets = COLLECTION["sources"]["odds_api"]["offsets"]
    espn = COLLECTION["sources"]["espn_nba"]["offsets"]
    oa_txt = " and ".join(f"T-{o}" for o in sorted(oa_offsets, reverse=True))
    espn_txt = "T-" + "/".join(str(o) for o in sorted(espn, reverse=True))
    for text in (CLAUDE, BRIEFS["auditor"]):
        assert f"Odds API {oa_txt}" in text and f"ESPN NBA {espn_txt}" in text


def test_claim_ladder_matches_report_labels():
    assert prospective_report.label(49) == "INSUFFICIENT" and prospective_report.label(50) == "EXPLORATORY"
    assert prospective_report.label(199) == "EXPLORATORY" and prospective_report.label(200) == "PRELIMINARY"
    for row in ("| INSUFFICIENT | < 50 |", "| EXPLORATORY | 50–199 |", "| PRELIMINARY | ≥ 200 |"):
        assert row in CLAUDE


def test_single_writer_rules_are_stated():
    assert "run_backtest --out reports/audit/backtest" in BRIEFS["auditor"]
    assert "run_backtest --out reports/audit/backtest" in CLAUDE
    assert "never run `scripts.prospective_report`" in BRIEFS["data-scout"]
    assert "only writer of `reports/<sport>/latest.md`" in BRIEFS["modeler"]


def test_generated_reports_carry_evidence_banners():
    for f in ("sim/write_reports.py", "tennis/market_backtest.py"):
        assert "HIST_UNTIMED" in (ROOT / f).read_text(), f
    assert "CANDIDATE_SCAN" in OTHER["scripts/find_edges.py"] and "stale_banner" in OTHER["scripts/find_edges.py"]


def test_frozen_guard_is_documented():
    for text in (CLAUDE, BRIEFS["auditor"], BRIEFS["modeler"]):
        assert "test_frozen.py" in text
