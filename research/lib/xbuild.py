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
                share_exp: float = 1.0, k_scale: float = 1.0, **params) -> pd.DataFrame:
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
        elif weight == "none":                    # control: standard Elo (optionally with a scaled K)
            share = 1.0
        else:
            share = g[0] / (g[0] + g[1]) if g else 1.0
        share = k_scale * share ** share_exp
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


# columns ESPN cannot supply (ATP 2026 / all WTA): ranks, serve/return and break-point stats, minutes, height
ESPN_MISSING = ["p1_rank", "p2_rank", "p1_rank_points", "p2_rank_points", "minutes", "p1_ht", "p2_ht"] + [
    f"p{i}_{c}" for i in (1, 2) for c in ("ace", "df", "svpt", "1stIn", "1stWon", "2ndWon", "SvGms", "bpSaved",
                                          "bpFaced")]


def mask_espn_regime(matches: pd.DataFrame, mask_from: str) -> pd.DataFrame:
    """Simulate the ESPN data regime from `mask_from` on: blank every input ESPN cannot supply (in memory)."""
    m = matches.copy()
    k = pd.to_datetime(m.tourney_date) >= pd.Timestamp(mask_from)
    m.loc[k, [c for c in ESPN_MISSING if c in m]] = np.nan
    return m


def tennis_masked(matches: pd.DataFrame, mask_from: str, welo: bool = False, **params) -> pd.DataFrame:
    m = mask_espn_regime(matches, mask_from)
    return tennis_welo(m, **params) if welo else tennis_prod(m, **params)


def nba_avail(games: pd.DataFrame, miss_games: int = 1, top_k: int = 8, alpha: float = 0.15, prior: float = 3.0,
              roster_games: int = 10, **params) -> pd.DataFrame:
    """Production NBA features + a pre-game availability proxy built from play-by-play participation.

    For team T before a game: roster = players whose latest team is T and who appeared for T in one of T's last
    `roster_games` games. Impact = EWM Game Score (alpha) shrunk by n/(n+prior). Full strength = sum of the top_k
    impacts on the roster; available strength = the same over roster players who appeared in at least one of T's
    last `miss_games` games. loss = full − available (≥ 0). Emits home/away_avail_loss and
    avail_loss_diff = away_loss − home_loss (positive favours home). The first game of a team's season, and the first after a game-type switch
    (regular -> play-in -> playoffs), get 0.
    One chronological pass: read state -> emit -> update with the finished game's participation."""
    from .nba_players import player_games
    base = nba_prod(games, **params)
    pg = player_games()
    pg = pg[pg.gid.isin(set(base.game_id))]
    by_game = {g: d for g, d in pg.groupby("gid")}
    ewm, n_g, last_team = {}, defaultdict(int), {}
    team_hist = defaultdict(list)          # team -> list of sets of pids (appearances), most recent last
    team_season, team_type = {}, {}
    out = np.zeros((len(base), 2))

    def strength(pids):
        v = sorted((ewm.get(p, 0.0) * n_g[p] / (n_g[p] + prior) for p in pids), reverse=True)
        return sum(v[:top_k])

    for i, r in enumerate(base[["game_id", "home", "away", "season", "game_type", "home_pts"]].itertuples(index=False)):
        for j, t in enumerate((r.home, r.away)):
            h = team_hist[t]
            # no information: first game of a season, or the first game after a regular -> play-in/playoff switch
            # (teams rest starters in the final regular-season game; that is not an injury)
            if not h or team_season.get(t) != r.season or team_type.get(t) != r.game_type:
                continue
            roster = {p for s in h[-roster_games:] for p in s if last_team.get(p) == t}
            avail = {p for s in h[-miss_games:] for p in s} & roster
            out[i, j] = strength(roster) - strength(avail)
        if r.home_pts != r.home_pts or r.game_id not in by_game:      # not final / no play-by-play
            continue
        d = by_game[r.game_id]
        for t in (r.home, r.away):
            dt = d[d.team == t]
            team_hist[t].append(set(dt.pid))
            team_season[t], team_type[t] = r.season, r.game_type
            for p, gs in zip(dt.pid, dt.gmsc):
                ewm[p] = gs if p not in ewm else (1 - alpha) * ewm[p] + alpha * gs
                n_g[p] += 1
                last_team[p] = t
    base = base.copy()
    base["home_avail_loss"], base["away_avail_loss"] = out[:, 0], out[:, 1]
    base["avail_loss_diff"] = out[:, 1] - out[:, 0]
    return base
