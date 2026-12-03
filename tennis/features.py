"""Sequential, strictly pre-match feature generation for tennis.

One pass in chronological order. For each match:
  1. read the current state of both players -> features (pre-match only)
  2. THEN update the state with the result (if the match was actually played)

Ratings:
  * Overall Elo and surface Elo (538-style decaying K). Blended rating = SURF_W*surface + (1-SURF_W)*overall.
  * Serve/return: time-decayed serve points won (SPW) and return points won (RPW) per surface,
    shrunk toward the running tour average, combined Barnett-Clarke style:
        p_serve(A vs B) = tour_spw + (spw_A - tour_spw) - (rpw_B - tour_rpw)
    and converted to a match probability with the Markov hierarchy in markov.py.
Walkovers and scheduled (future) rows never update anything. Retirements update fatigue (court
time, sets) but not ratings/stats. Extra features: break-point save/conversion rates (decayed, shrunk),
sets played in last 14 days, left-hander matchup (hand from TML, carried to ESPN rows by name).
"""
from __future__ import annotations

import math
from collections import defaultdict, deque

import numpy as np
import pandas as pd

from shared.elo import expected, k_decay, logit
from .markov import match_prob

SURF_W = 0.5
HALF_LIFE_DAYS = 365.0
PRIOR_POINTS = 400.0          # pseudo-points of tour average for shrinkage
DEFAULT_SPW, DEFAULT_RPW = 0.63, 0.37

FEATURES = ["elo_diff", "selo_diff", "logit_p_sr", "log_rank_ratio", "rest_diff",
            "matches14_diff", "minutes7_diff", "sets14_diff", "surface_switch_diff", "exp_surface_diff",
            "elo_x_bo5", "bp_save_diff", "bp_conv_diff", "lefty_matchup"]
BP_PRIOR = 60.0                 # pseudo break points toward tour average (save ~0.60)
TOUR_BP_SAVE = 0.60
# Anything describing the match itself (score, minutes, in-match serve stats) is post-match.
POST_MATCH = ["score", "minutes", "_svpt", "_1stIn", "_1stWon", "_2ndWon", "_ace", "_df", "_SvGms", "_bp"]


class DecayedRatio:
    """Exponentially time-decayed numerator/denominator."""
    __slots__ = ("num", "den", "t")

    def __init__(self):
        self.num, self.den, self.t = 0.0, 0.0, None

    def _decay(self, t):
        if self.t is not None:
            w = 0.5 ** ((t - self.t).days / HALF_LIFE_DAYS)
            self.num *= w
            self.den *= w
        self.t = t

    def add(self, t, num, den):
        self._decay(t)
        self.num += num
        self.den += den

    def shrunk(self, t, prior):
        if self.t is not None:
            w = 0.5 ** ((t - self.t).days / HALF_LIFE_DAYS)
            num, den = self.num * w, self.den * w
        else:
            num, den = 0.0, 0.0
        return (num + PRIOR_POINTS * prior) / (den + PRIOR_POINTS)


def _shrink(ratio: "DecayedRatio", t, prior: float) -> float:
    if ratio.t is None:
        return prior
    w = 0.5 ** ((t - ratio.t).days / HALF_LIFE_DAYS)
    return (ratio.num * w + BP_PRIOR * prior) / (ratio.den * w + BP_PRIOR)


def count_sets(score) -> int:
    return sum(1 for tok in str(score).split() if "-" in tok and tok[0].isdigit())


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values("order_key").reset_index(drop=True)
    elo = defaultdict(lambda: 1500.0)
    selo = defaultdict(lambda: 1500.0)          # key (pid, surface)
    n_all = defaultdict(int)
    n_surf = defaultdict(int)
    spw = defaultdict(DecayedRatio)             # key (pid, surface)
    rpw = defaultdict(DecayedRatio)
    history = defaultdict(lambda: deque(maxlen=30))   # pid -> (date, minutes, surface, sets)
    bp_save = defaultdict(DecayedRatio)         # pid -> break points saved / faced (on serve)
    bp_conv = defaultdict(DecayedRatio)         # pid -> break points converted / chances (on return)
    tour = defaultdict(lambda: [DEFAULT_SPW * 1e4, 1e4])  # surface -> [serve pts won, serve pts]

    rows = []
    for r in df.itertuples(index=False):
        t, s = r.est_date, r.surface
        a, b = r.p1_id, r.p2_id
        tour_spw = tour[s][0] / tour[s][1]
        tour_rpw = 1 - tour_spw

        # ---------- pre-match features ----------
        ea, eb = elo[a], elo[b]
        sa, sb = selo[(a, s)], selo[(b, s)]
        ba, bb = SURF_W * sa + (1 - SURF_W) * ea, SURF_W * sb + (1 - SURF_W) * eb
        p_elo = expected(ba, bb)

        f_a, g_a = spw[(a, s)].shrunk(t, tour_spw), rpw[(a, s)].shrunk(t, tour_rpw)
        f_b, g_b = spw[(b, s)].shrunk(t, tour_spw), rpw[(b, s)].shrunk(t, tour_rpw)
        pa = min(max(tour_spw + (f_a - tour_spw) - (g_b - tour_rpw), 0.3), 0.9)
        pb = min(max(tour_spw + (f_b - tour_spw) - (g_a - tour_rpw), 0.3), 0.9)
        p_sr = match_prob(round(pa, 3), round(pb, 3), 5 if r.best_of == 5 else 3)

        def fatigue(pid):
            h = history[pid]
            last = h[-1] if h else None
            rest = min((t - last[0]).days, 30) if last else 30
            m14 = sum(1 for d, *_ in h if 0 <= (t - d).days <= 14)
            min7 = sum((mn or 0) for d, mn, _, _ in h if 0 <= (t - d).days <= 7)
            sets14 = sum(st for d, _, _, st in h if 0 <= (t - d).days <= 14)
            switch = int(last is not None and last[2] != s)
            return rest, m14, min7, switch, sets14

        ra, m14a, min7a, swa, s14a = fatigue(a)
        rb, m14b, min7b, swb, s14b = fatigue(b)
        tour_bp_conv = 1 - TOUR_BP_SAVE
        hand_a, hand_b = getattr(r, "p1_hand", None), getattr(r, "p2_hand", None)
        rank_a = r.p1_rank if r.p1_rank == r.p1_rank else 2000
        rank_b = r.p2_rank if r.p2_rank == r.p2_rank else 2000

        rows.append({
            "elo_diff": ea - eb, "selo_diff": sa - sb, "p_elo": p_elo,
            "p_sr": p_sr, "logit_p_sr": logit(p_sr), "pa_serve": pa, "pb_serve": pb,
            "log_rank_ratio": math.log(rank_b / rank_a),
            "rest_diff": ra - rb, "matches14_diff": m14a - m14b, "minutes7_diff": min7a - min7b,
            "p1_surface_switch": swa, "p2_surface_switch": swb, "surface_switch_diff": swa - swb,
            "exp_surface_diff": math.log1p(n_surf[(a, s)]) - math.log1p(n_surf[(b, s)]),
            "p1_n_matches": n_all[a], "p2_n_matches": n_all[b],
            "elo_x_bo5": (ba - bb) * (r.best_of == 5),
            "sets14_diff": s14a - s14b,
            "bp_save_diff": _shrink(bp_save[a], t, TOUR_BP_SAVE) - _shrink(bp_save[b], t, TOUR_BP_SAVE),
            "bp_conv_diff": _shrink(bp_conv[a], t, tour_bp_conv) - _shrink(bp_conv[b], t, tour_bp_conv),
            "lefty_matchup": int(hand_a == "L" and hand_b == "R") - int(hand_b == "L" and hand_a == "R"),
        })

        # ---------- post-match state update ----------
        if r.outcome_type in ("walkover", "scheduled"):
            continue
        mins = r.minutes if r.minutes == r.minutes else None
        n_sets = count_sets(r.score)
        history[a].append((t, mins, s, n_sets))
        history[b].append((t, mins, s, n_sets))
        if r.outcome_type != "completed":
            continue  # retirement/default/abandoned: court time counted, ratings untouched
        win, lose = (a, b) if r.y == 1 else (b, a)
        p_w = expected(elo[win], elo[lose])
        kw, kl = k_decay(n_all[win]), k_decay(n_all[lose])
        elo[win] += kw * (1 - p_w)
        elo[lose] -= kl * (1 - p_w)
        ps_w = expected(selo[(win, s)], selo[(lose, s)])
        kws, kls = k_decay(n_surf[(win, s)]), k_decay(n_surf[(lose, s)])
        selo[(win, s)] += kws * (1 - ps_w)
        selo[(lose, s)] -= kls * (1 - ps_w)
        for pid in (win, lose):
            n_all[pid] += 1
            n_surf[(pid, s)] += 1

        sv1 = (r.p1_svpt, r.p1_1stWon, r.p1_2ndWon)
        sv2 = (r.p2_svpt, r.p2_1stWon, r.p2_2ndWon)
        if all(x == x for x in sv1 + sv2) and r.p1_svpt > 0 and r.p2_svpt > 0:
            w1, w2 = r.p1_1stWon + r.p1_2ndWon, r.p2_1stWon + r.p2_2ndWon
            spw[(a, s)].add(t, w1, r.p1_svpt)
            rpw[(a, s)].add(t, r.p2_svpt - w2, r.p2_svpt)
            spw[(b, s)].add(t, w2, r.p2_svpt)
            rpw[(b, s)].add(t, r.p1_svpt - w1, r.p1_svpt)
            tour[s][0] = 0.999 * tour[s][0] + (w1 + w2)
            tour[s][1] = 0.999 * tour[s][1] + (r.p1_svpt + r.p2_svpt)
        bp = (r.p1_bpSaved, r.p1_bpFaced, r.p2_bpSaved, r.p2_bpFaced)
        if all(x == x for x in bp):
            bp_save[a].add(t, r.p1_bpSaved, r.p1_bpFaced)
            bp_save[b].add(t, r.p2_bpSaved, r.p2_bpFaced)
            bp_conv[a].add(t, r.p2_bpFaced - r.p2_bpSaved, r.p2_bpFaced)
            bp_conv[b].add(t, r.p1_bpFaced - r.p1_bpSaved, r.p1_bpFaced)

    return pd.concat([df, pd.DataFrame(rows)], axis=1)
