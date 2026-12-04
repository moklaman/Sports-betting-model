"""Error analysis: log loss by segment for model arms and (where present) the HIST-untimed market close."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .evaluate import ll_vec


def add_segments(sport: str, d: pd.DataFrame, f: pd.DataFrame) -> pd.DataFrame:
    if sport == "nba":
        cols = ["rid", "season", "game_type", "early_season", "home_b2b", "away_b2b", "elo_diff", "n_books_close"]
        d = d.merge(f[cols], on="rid", how="left")
        d["b2b"] = np.where((d.home_b2b + d.away_b2b) > 0, "b2b", "none")
        d["books"] = np.where(d.n_books_close.isna(), "no_odds", np.where(d.n_books_close > 1, "multi", "single"))
        d["phase"] = np.where(d.early_season == 1, "early", "settled")
    else:
        cols = ["rid", "tourney_level", "surface", "best_of", "round", "outcome_type", "elo_diff", "anchor",
                "p1_n_matches", "p2_n_matches"]
        d = d.merge(f[[c for c in cols if c in f]], on="rid", how="left")
        d["min_hist"] = pd.cut(np.minimum(d.p1_n_matches, d.p2_n_matches), [0, 20, 50, 100, 1e9],
                               labels=["5-19", "20-49", "50-99", "100+"], right=False).astype(str)
    d["elo_gap"] = pd.qcut(d.elo_diff.abs(), 4, labels=["q1_close", "q2", "q3", "q4_mismatch"]).astype(str)
    return d


def by_segment(d: pd.DataFrame, arms: list[str], seg_cols: list[str], mkt: str | None = "p_mkt") -> pd.DataFrame:
    rows = []
    for s in seg_cols:
        for v, g in d.groupby(s):
            r = {"segment": s, "value": str(v), "n": len(g)}
            for a in arms:
                r[a] = float(ll_vec(g.y, g[a]).mean())
            if mkt and mkt in g:
                m = g[g[mkt].notna()]
                r["n_mkt"] = len(m)
                if len(m) >= 30:
                    r["mkt_ll"] = float(ll_vec(m.y, m[mkt]).mean())
                    r[f"{arms[0]}_on_mkt_rows"] = float(ll_vec(m.y, m[arms[0]]).mean())
            rows.append(r)
    return pd.DataFrame(rows)
