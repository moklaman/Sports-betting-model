"""Evidence-class banners for generated reports (CLAUDE.md "Evidence and claims protocol").

One source of truth so every generator states what its numbers are, and are not, evidence of.
"""
from __future__ import annotations

HIST_UNTIMED = ("> **Evidence class: HIST-untimed.** Historical prices with no observation time (tennis-data.co.uk, "
                "ESPN open/close). CLV here is mechanical and is **not** independent CLV evidence; ROI is a hypothesis "
                "test, not a validated edge. No strategy is approved for deployment (CLAUDE.md).")

CANDIDATE_SCAN = ("> **Candidates only — paper, unvalidated.** EV is model-implied versus the blended price; the market "
                  "beats our models on log loss and no strategy is approved for deployment. Units and $ are paper "
                  "sizing, not recommendations (CLAUDE.md claim ladder).")

STALE_MAX_MIN = 15   # CLAUDE.md rule 9: a snapshot older than this is never presented as current prices


def stale_banner(age_min: float) -> str:
    return (f"> **STALE: odds snapshot is {age_min:.0f} min old (> {STALE_MAX_MIN}). These are NOT current prices.**"
            if age_min > STALE_MAX_MIN else "")
