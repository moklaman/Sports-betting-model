"""Experimental feature builders (research only). Each wraps a production builder and adds or changes inputs in a
separate chronological pass (read state -> emit -> update), so prefix invariance is preserved."""
from __future__ import annotations

import re
from collections import defaultdict

import numpy as np
import pandas as pd

from shared.elo import expected, k_decay

from .builders import nba_prod, tennis_prod


def dedupe_tennis(matches: pd.DataFrame) -> pd.DataFrame:
    """Drop repeated match_keys (keep the first in processing order). WTA 2022 ESPN rows appear twice with p1/p2
    swapped; production counts them twice in Elo. Raw files are untouched (this runs in memory)."""
    m = matches.sort_values("order_key")
    return m[~m.match_key.duplicated(keep="first")]


def _games(score) -> tuple[int, int] | None:
    sets = re.findall(r"(\d+)-(\d+)", re.sub(r"\(\d+\)", "", str(score)))
    if not sets:
        return None
    w = sum(int(a) for a, _ in sets)
    l_ = sum(int(b) for _, b in sets)
    return (w, l_) if w + l_ > 0 else None


def tennis_welo(matches: pd.DataFrame, dedupe: bool = False, surf_w: float = 0.5, weight: str = "games",
                **params) -> pd.DataFrame:
    """Production features + weighted Elo (Angelini, Candila & De Angelis 2022, EJOR): the K-factor update of the
    winner/loser is multiplied by the winner's share of games (weight="games") or sets ("sets"), so a narrow win
    moves ratings less than a rout. Emits welo_diff, swelo_diff (surface), p_welo (blend surf_w)."""
    if dedupe:
        matches = dedupe_tennis(matches)
    base = tennis_prod(matches, **params)                  # sorted by order_key, row-aligned with its own input
    elo = defaultdict(lambda: 1500.0)
    selo = defaultdict(lambda: 1500.0)
    n_all, n_surf = defaultdict(int), defaultdict(int)
    out = np.empty((len(base), 3))
    for i, r in enumerate(base[["p1_id", "p2_id", "surface", "outcome_type", "y", "score"]].itertuples(index=False)):
        a, b, s = r.p1_id, r.p2_id, r.surface
        ea, eb, sa, sb = elo[a], elo[b], selo[(a, s)], selo[(b, s)]
        out[i] = (ea - eb, sa - sb, expected(surf_w * sa + (1 - surf_w) * ea, surf_w * sb + (1 - surf_w) * eb))
        if r.outcome_type != "completed":
            continue
        g = _games(r.score)
        if weight == "sets":
            sets = re.findall(r"(\d+)-(\d+)", re.sub(r"\(\d+\)", "", str(r.score)))
            sw = sum(int(x) > int(y) for x, y in sets)
            share = sw / len(sets) if sets else 1.0
        else:
            share = g[0] / (g[0] + g[1]) if g else 1.0
        win, lose = (a, b) if r.y == 1 else (b, a)
        p_w = expected(elo[win], elo[lose])
        elo[win] += k_decay(n_all[win]) * (1 - p_w) * share
        elo[lose] -= k_decay(n_all[lose]) * (1 - p_w) * share
        ps = expected(selo[(win, s)], selo[(lose, s)])
        selo[(win, s)] += k_decay(n_surf[(win, s)]) * (1 - ps) * share
        selo[(lose, s)] -= k_decay(n_surf[(lose, s)]) * (1 - ps) * share
        for pid in (win, lose):
            n_all[pid] += 1
            n_surf[(pid, s)] += 1
    base = base.copy()
    base["welo_diff"], base["swelo_diff"], base["p_welo"] = out[:, 0], out[:, 1], out[:, 2]
    return base


def tennis_dedupe(matches: pd.DataFrame, **params) -> pd.DataFrame:
    return tennis_prod(dedupe_tennis(matches), **params)


def nba_params(games: pd.DataFrame, **params) -> pd.DataFrame:
    return nba_prod(games, **params)
