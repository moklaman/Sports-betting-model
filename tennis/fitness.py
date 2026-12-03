"""Tennis fitness / rust layer (LIVE heuristic, applied after the calibrated model; not backtested - the
backtest's layoff_diff feature carries the learnable part).

Per player, from the pre-match features (tennis/features.py):
  layoff     days since last match > LAYOFF_DAYS (21): logit penalty LAYOFF_PEN (0.10), LONG_LAYOFF_PEN
             (0.20) beyond 60 days, and the match probability is shrunk toward 0.5 by UNCERTAINTY_SHRINK
             (less confidence either way).
  retired    lost by retirement/default in the last 21 days (fitness doubt): logit penalty RETIRED_PEN (0.15).
Medical timeouts are not in any feed we have (ESPN notes rarely carry them); a retirement is the proxy.
Outputs p_model (adjusted), p_model_raw, fitness_note (shown as an auditor WARN).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LAYOFF_DAYS = 21
LONG_LAYOFF_DAYS = 60
LAYOFF_PEN = 0.10
LONG_LAYOFF_PEN = 0.20
RETIRED_PEN = 0.15
UNCERTAINTY_SHRINK = 0.90


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def apply(sch: pd.DataFrame) -> pd.DataFrame:
    if sch.empty or "p_model" not in sch:
        return sch
    out = sch.copy()
    out["p_model_raw"] = out.p_model
    shift, shrink, notes = [], [], []
    for r in out.itertuples(index=False):
        s, k, n = 0.0, 1.0, []
        for i, sign in ((1, 1), (2, -1)):
            days = getattr(r, f"p{i}_days_since", np.nan)
            name = getattr(r, f"p{i}_name")
            if days == days and days > LAYOFF_DAYS:
                pen = LONG_LAYOFF_PEN if days > LONG_LAYOFF_DAYS else LAYOFF_PEN
                s -= sign * pen
                k = min(k, UNCERTAINTY_SHRINK)
                n.append(f"layoff: {name} {int(days)} days without a match")
            if getattr(r, f"p{i}_retired_recent", 0):
                s -= sign * RETIRED_PEN
                n.append(f"{name} retired in last 21 days (fitness)")
        shift.append(s)
        shrink.append(k)
        notes.append("; ".join(n))
    lp = _logit(out.p_model.astype(float).values)
    adj = 1 / (1 + np.exp(-(np.array(shrink) * lp + np.array(shift))))
    out["p_model"] = np.where(out.p_model.notna(), adj, np.nan)
    out["fitness_note"] = notes
    return out
