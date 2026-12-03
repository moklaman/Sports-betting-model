"""Sequential, strictly pre-game NBA features.

For each game in tip-off order: read both teams' state -> features, THEN update state with the result.

  * Elo (538-style): K=20, MOV multiplier, home-court HCA Elo points, 25% regression to mean
    between seasons. p_elo includes HCA plus a rest adjustment (REST_ELO per extra rest day,
    B2B_ELO penalty on a back-to-back).
  * Ratings: per-season exponentially weighted offensive/defensive rating (pts per 100 poss) and pace,
    shrunk toward last season's final values (or league average) with PRIOR_GAMES pseudo-games.
    The EWM is TIME-based (RATING_HALF_LIFE_DAYS, default 28 = shared.recency); None = legacy per-game alpha.
  * Form: time-decayed (FORM_HALF_LIFE_DAYS) mean of the Elo-residual margin over the last FORM_LAST_N
    games (actual margin minus Elo-expected margin), shrunk with FORM_PRIOR pseudo-games -> form_diff.
    Captures streaks / tactical shifts / post-injury rust that Elo's slow K has not absorbed yet.
  * Schedule: rest days, back-to-back, 3-games-in-4-nights.
  * Travel: km since previous game venue, timezone shift for the away team, altitude (DEN/UTA).
  * exp_total: pace x average of (own ORtg, opp DRtg) for both sides -> totals baseline.
Rows with no score (scheduled games) get features but never update state.
"""
from __future__ import annotations

from collections import defaultdict, deque

import numpy as np
import pandas as pd

from shared.elo import expected, mov_multiplier
from .travel import HIGH_ALTITUDE, km, tz_shift
from shared.paths import EXTERNAL
from shared import leakage
from shared.recency import FORM_HALF_LIFE, FORM_LAST_N, HALF_LIFE, ewm_alpha

K = 20.0
HCA = 70.0
REST_ELO = 8.0          # Elo points per extra rest day (capped at 3 days difference)
B2B_ELO = 25.0
CARRY = 0.75
MEAN = 1505.0
EWM_ALPHA = 0.10
PRIOR_GAMES = 6.0
LEAGUE_RTG = 112.0
RATING_HALF_LIFE_DAYS: float | None = HALF_LIFE["nba"]
FORM_HALF_LIFE_DAYS = FORM_HALF_LIFE["nba"]
FORM_LAST_N_GAMES = FORM_LAST_N["nba"]
FORM_PRIOR = 3.0
ELO_PER_POINT = 28.0

FEATURES = ["elo_diff", "net_diff", "rest_diff", "home_b2b", "away_b2b",
            "home_3in4", "away_3in4", "early_season", "is_playoffs",
            "travel_diff_1000km", "away_tz_shift", "altitude_home", "altitude_x_away_b2b", "form_diff"]
MARGIN_FEATURES = FEATURES
TOTAL_FEATURES = ["exp_total", "pace_exp", "home_b2b", "away_b2b", "early_season", "is_playoffs"]
POST_GAME = ["home_pts", "away_pts", "periods", "_fga", "_fta", "_oreb", "_tov", "_poss"]


class TeamSeason:
    def __init__(self, prior_o: float, prior_d: float, prior_pace: float):
        self.prior = (prior_o, prior_d, prior_pace)
        self.ewm = None
        self.n = 0
        self.last_t = None

    def current(self):
        if self.ewm is None:
            return self.prior
        w = self.n / (self.n + PRIOR_GAMES)
        return tuple(w * e + (1 - w) * p for e, p in zip(self.ewm, self.prior))

    def update(self, o, d, pace, t=None):
        x = (o, d, pace)
        if RATING_HALF_LIFE_DAYS and t is not None and self.last_t is not None:
            a = ewm_alpha((t - self.last_t).days, RATING_HALF_LIFE_DAYS)
        else:
            a = EWM_ALPHA
        self.ewm = x if self.ewm is None else tuple(a * v + (1 - a) * e for v, e in zip(x, self.ewm))
        self.n += 1
        self.last_t = t


def _form(hist, t) -> float:
    """Decayed, shrunk mean of Elo-residual margins (most recent FORM_LAST_N_GAMES)."""
    if not hist:
        return 0.0
    num = den = 0.0
    for d, r in hist:
        w = 0.5 ** (max((t - d).days, 0) / FORM_HALF_LIFE_DAYS)
        num += w * r
        den += w
    return num / (den + FORM_PRIOR)


def build_features(games: pd.DataFrame) -> pd.DataFrame:
    g = games.sort_values(["tip_utc", "game_id"]).reset_index(drop=True)
    elo = defaultdict(lambda: 1500.0)
    season_of_elo = {}
    ratings: dict[tuple, TeamSeason] = {}
    last_final: dict[str, tuple] = {}
    played = defaultdict(lambda: deque(maxlen=4))   # team -> recent game dates
    games_in_season = defaultdict(int)
    last_venue: dict[str, str] = {}
    form = defaultdict(lambda: deque(maxlen=FORM_LAST_N_GAMES))   # team -> (date, elo-residual margin)

    rows = []
    for r in g.itertuples(index=False):
        h, a, s, d = r.home, r.away, r.season, r.game_date_et
        for t in (h, a):
            if season_of_elo.get(t) not in (None, s):               # new season: regress
                if (t, season_of_elo[t]) in ratings:
                    last_final[t] = ratings[(t, season_of_elo[t])].current()
                elo[t] = CARRY * elo[t] + (1 - CARRY) * MEAN
                played[t].clear()
            form[t].clear()
            season_of_elo[t] = s
            if (t, s) not in ratings:
                po, pd_, pp = last_final.get(t, (LEAGUE_RTG, LEAGUE_RTG, 98.0))
                ratings[(t, s)] = TeamSeason(po, pd_, pp)

        def sched(t):
            ds = played[t]
            rest = min((d - ds[-1]).days, 5) if ds else 5
            b2b = int(rest == 1)
            three_in_four = int(len(ds) >= 2 and (d - ds[-2]).days <= 3)
            return rest, b2b, three_in_four

        rh, bh, th = sched(h)
        ra, ba, ta = sched(a)
        trav_h, trav_a = km(last_venue.get(h, h), h), km(last_venue.get(a, a), h)
        tz_a = tz_shift(last_venue.get(a, a), h)
        alt = int(h in HIGH_ALTITUDE)
        oh, dh, ph = ratings[(h, s)].current()
        oa, da, pa = ratings[(a, s)].current()
        rest_adj = REST_ELO * float(np.clip(rh - ra, -3, 3)) - B2B_ELO * bh + B2B_ELO * ba
        p_elo = expected(elo[h] + HCA + rest_adj, elo[a])

        rows.append({
            "elo_home_pre": elo[h], "elo_away_pre": elo[a], "elo_diff": elo[h] - elo[a], "p_elo": p_elo,
            "net_diff": (oh - dh) - (oa - da), "pace_exp": (ph + pa) / 2,
            "home_ortg_pre": oh, "home_drtg_pre": dh, "away_ortg_pre": oa, "away_drtg_pre": da,
            "rest_home": rh, "rest_away": ra, "rest_diff": rh - ra, "home_b2b": bh, "away_b2b": ba,
            "home_3in4": th, "away_3in4": ta,
            "home_gp": games_in_season[(h, s)], "away_gp": games_in_season[(a, s)],
            "early_season": int(min(games_in_season[(h, s)], games_in_season[(a, s)]) < 10),
            "is_playoffs": int(r.game_type == "playoffs"),
            "home_travel_km": trav_h, "away_travel_km": trav_a,
            "travel_diff_1000km": (trav_a - trav_h) / 1000, "away_tz_shift": tz_a,
            "altitude_home": alt, "altitude_x_away_b2b": alt * ba,
            "exp_total": (ph + pa) / 2 * ((oh + da) / 2 + (oa + dh) / 2) / 100,
            "home_form": _form(form[h], d), "away_form": _form(form[a], d),
            "form_diff": _form(form[h], d) - _form(form[a], d),
        })
        for t in (h, a):
            last_venue[t] = h

        if r.home_pts != r.home_pts:   # scheduled / future game: features only, no state update
            continue

        # ---------- post-game update ----------
        margin = r.home_pts - r.away_pts
        home_won = margin > 0
        p_home = expected(elo[h] + HCA, elo[a])
        exp_margin = (elo[h] + HCA - elo[a]) / ELO_PER_POINT
        form[h].append((d, margin - exp_margin))
        form[a].append((d, -(margin - exp_margin)))
        winner_diff = (elo[h] + HCA - elo[a]) if home_won else (elo[a] - elo[h] - HCA)
        shift = K * mov_multiplier(margin, winner_diff) * ((1.0 if home_won else 0.0) - p_home)
        elo[h] += shift
        elo[a] -= shift
        if r.home_poss > 0 and r.away_poss > 0:
            poss = (r.home_poss + r.away_poss) / 2
            mins = 48 + 5 * max(r.periods - 4, 0)
            pace = poss * 48 / mins
            ratings[(h, s)].update(100 * r.home_pts / poss, 100 * r.away_pts / poss, pace, d)
            ratings[(a, s)].update(100 * r.away_pts / poss, 100 * r.home_pts / poss, pace, d)
        for t in (h, a):
            played[t].append(d)
            games_in_season[(t, s)] += 1
        # (scheduled games append nothing: rest for later fixtures counts only played games)

    out = pd.concat([g, pd.DataFrame(rows)], axis=1)
    out["y"] = (out.home_pts > out.away_pts).astype(float).where(out.home_pts.notna())
    out["margin"] = out.home_pts - out.away_pts
    out["total"] = out.home_pts + out.away_pts
    return merge_availability(out)


def merge_availability(df: pd.DataFrame) -> pd.DataFrame:
    """Optional: data/external/availability/nba.csv with
         game_id, home_avail_adj, away_avail_adj, snapshot_utc
    (rating points lost to absences, as known at snapshot_utc < tip_utc). Adds feature avail_diff."""
    f = EXTERNAL / "availability" / "nba.csv"
    if not f.exists():
        return df
    av = pd.read_csv(f, dtype={"game_id": str})
    df = df.merge(av, on="game_id", how="left")
    known = df.snapshot_utc.notna()
    leakage.assert_cutoff(df.loc[known, "snapshot_utc"], df.loc[known, "tip_utc"], "availability")
    df["avail_diff"] = (df.home_avail_adj.fillna(0) - df.away_avail_adj.fillna(0))
    return df
