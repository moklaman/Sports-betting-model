"""Point -> game -> set -> match win probabilities from serve point-win probabilities.

pa = P(A wins a point on A's serve), pb = P(B wins a point on B's serve).
Assumes points are i.i.d. given server (the standard Barnett-Clarke hierarchy).
"""
from __future__ import annotations

from functools import lru_cache
from math import comb


def game(p: float) -> float:
    q = 1 - p
    pre_deuce = sum(comb(3 + k, k) * p ** 4 * q ** k for k in range(3))
    deuce = comb(6, 3) * p ** 3 * q ** 3 * (p * p / (1 - 2 * p * q))
    return pre_deuce + deuce


def tiebreak(pa: float, pb: float) -> float:
    """A serves first point, then alternate every two points. First to 7, win by 2."""
    def a_wins_point(n):  # n = 0-indexed point number
        a_serving = ((n + 1) // 2) % 2 == 0
        return pa if a_serving else 1 - pb

    @lru_cache(None)
    def f(i, j):
        if i == 7 and j <= 5:
            return 1.0
        if j == 7 and i <= 5:
            return 0.0
        if i == 6 and j == 6:
            a, b = pa * (1 - pb), (1 - pa) * pb  # one serve each per pair
            return a / (a + b)
        p = a_wins_point(i + j)
        return p * f(i + 1, j) + (1 - p) * f(i, j + 1)
    return f(0, 0)


def set_prob(pa: float, pb: float, a_serves_first: bool = True) -> float:
    ga, gb = game(pa), 1 - game(pb)  # P(A wins game) on A serve / on B serve
    tb = tiebreak(pa, pb) if a_serves_first else 1 - tiebreak(pb, pa)

    @lru_cache(None)
    def f(i, j):
        if i == 6 and j <= 4 or i == 7:
            return 1.0
        if j == 6 and i <= 4 or j == 7:
            return 0.0
        if i == 6 and j == 6:
            return tb
        a_serving = ((i + j) % 2 == 0) == a_serves_first
        p = ga if a_serving else gb
        return p * f(i + 1, j) + (1 - p) * f(i, j + 1)
    return f(0, 0)


@lru_cache(maxsize=200_000)
def match_prob(pa: float, pb: float, best_of: int = 3) -> float:
    s = 0.5 * (set_prob(pa, pb, True) + set_prob(pa, pb, False))
    need = best_of // 2 + 1
    return sum(comb(need - 1 + k, k) * s ** need * (1 - s) ** k for k in range(need))


# ------------------------------------------------------------------ full score distributions
def set_score_dist(pa: float, pb: float, a_serves_first: bool = True) -> dict:
    """{(games_A, games_B): prob} for one set (tiebreak at 6-6 -> 7-6 / 6-7)."""
    ga, gb = game(pa), 1 - game(pb)
    tb = tiebreak(pa, pb) if a_serves_first else 1 - tiebreak(pb, pa)
    dist: dict = {}
    frontier = {(0, 0): 1.0}
    while frontier:
        nxt: dict = {}
        for (i, j), pr in frontier.items():
            if i == 6 and j == 6:
                dist[(7, 6)] = dist.get((7, 6), 0) + pr * tb
                dist[(6, 7)] = dist.get((6, 7), 0) + pr * (1 - tb)
                continue
            a_serving = ((i + j) % 2 == 0) == a_serves_first
            p = ga if a_serving else gb
            for (ni, nj), q in (((i + 1, j), p), ((i, j + 1), 1 - p)):
                done = (ni >= 6 and ni - nj >= 2) or (nj >= 6 and nj - ni >= 2)
                tgt = dist if done else nxt
                tgt[(ni, nj)] = tgt.get((ni, nj), 0) + pr * q
        frontier = nxt
    return dist


@lru_cache(maxsize=50_000)
def match_distribution(pa: float, pb: float, best_of: int = 3) -> dict:
    """Exact distribution under i.i.d. points, tracking who serves first in each set.

    Returns {"p_win", "set_scores": {(sa,sb): p}, "total_games": {n: p}, "game_margin": {d: p}}
    (game_margin = games_A - games_B). Averages over who serves first in set 1.
    """
    need = best_of // 2 + 1
    sd = {True: set_score_dist(pa, pb, True), False: set_score_dist(pa, pb, False)}
    res_sets: dict = {}
    res_tot: dict = {}
    res_mar: dict = {}
    for first in (True, False):
        # state: (sets_a, sets_b, a_serves_first_next, games_a, games_b) -> prob
        frontier = {(0, 0, first, 0, 0): 0.5}
        while frontier:
            nxt: dict = {}
            for (sa, sb, af, ga_, gb_), pr in frontier.items():
                for (x, y), q in sd[af].items():
                    nsa, nsb = sa + (x > y), sb + (y > x)
                    # server of next set's first game: alternates each game; tiebreak counts as one game
                    naf = af if (x + y) % 2 == 0 else not af
                    st = (nsa, nsb, naf, ga_ + x, gb_ + y)
                    if nsa == need or nsb == need:
                        res_sets[(nsa, nsb)] = res_sets.get((nsa, nsb), 0) + pr * q
                        res_tot[st[3] + st[4]] = res_tot.get(st[3] + st[4], 0) + pr * q
                        res_mar[st[3] - st[4]] = res_mar.get(st[3] - st[4], 0) + pr * q
                    else:
                        nxt[st] = nxt.get(st, 0) + pr * q
            frontier = nxt
    p_win = sum(p for (a, b), p in res_sets.items() if a > b)
    return {"p_win": p_win, "set_scores": res_sets, "total_games": res_tot, "game_margin": res_mar}


def p_total_over(dist: dict, line: float) -> float:
    return sum(p for n, p in dist["total_games"].items() if n > line)


def p_game_handicap(dist: dict, line: float) -> float:
    """P(A covers A's game handicap `line`, e.g. -3.5 means A must win by 4+ games)."""
    return sum(p for d, p in dist["game_margin"].items() if d + line > 0)


def p_set_handicap(dist: dict, line: float) -> float:
    """P(A covers set handicap, e.g. -1.5 in Bo3 = A wins 2-0)."""
    return sum(p for (a, b), p in dist["set_scores"].items() if (a - b) + line > 0)
