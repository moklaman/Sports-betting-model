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
                share_exp: float = 1.0, k_scale: float = 1.0, init: float = 1500.0, newcomer_delta: float = 0.0,
                burn_in_days: int = 180, **params) -> pd.DataFrame:
    """Production features + weighted Elo (Angelini, Candila & De Angelis 2022, EJOR): the K-factor update of the
    winner/loser is multiplied by the winner's share of games (weight="games") or sets ("sets"), so a narrow win
    moves ratings less than a rout. Emits welo_diff, swelo_diff (surface), p_welo (blend surf_w)."""
    if dedupe:
        matches = dedupe_tennis(matches)
    base = tennis_prod(matches, **params)                  # sorted by order_key, row-aligned with its own input
    elo = defaultdict(lambda: init)                        # init: uniform start (a no-op on differences; see E017)
    selo = defaultdict(lambda: init)
    t0 = pd.to_datetime(base.est_date).min()
    newcomer_from = t0 + pd.Timedelta(days=burn_in_days)
    n_all, n_surf = defaultdict(int), defaultdict(int)
    out = np.empty((len(base), 3))
    seen, newcomers = set(), set()
    for i, r in enumerate(base[["p1_id", "p2_id", "surface", "outcome_type", "y", "score", "est_date"]]
                          .itertuples(index=False)):
        a, b, s = r.p1_id, r.p2_id, r.surface
        for pid in (a, b):                 # newcomer after the burn-in starts newcomer_delta below the average
            if pid not in seen:
                seen.add(pid)
                if newcomer_delta and pd.Timestamp(r.est_date) >= newcomer_from:
                    elo[pid] = init - newcomer_delta
                    newcomers.add(pid)
            if pid in newcomers and (pid, s) not in selo:        # a newcomer's first match on this surface
                selo[(pid, s)] = init - newcomer_delta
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


def nba_espn_players(base: pd.DataFrame, prefer_espn: bool = False) -> pd.DataFrame:
    """ESPN box rows in the player-game layout of nba_players.player_games (gid, pid, team, gmsc).

    Games without play-by-play (frame game_id 'espn<id>') always use ESPN. With prefer_espn=True, games that both
    sources cover use ESPN instead of play-by-play (validation of the ESPN path only). ESPN athletes are mapped to
    NBA personIds (espn_box.full_map); unmapped ones keep the key 'e<athlete_id>'."""
    from . import espn_box as eb
    from .nba_players import player_games
    eg = eb.espn_player_games()
    pairs = eb.overlap_games(base, eg)
    smap, _ = eb.id_map(pairs, player_games(), eg)
    mp, _ = eb.full_map(smap, eg, eb.pbp_names(), eb.rookies())
    eg = eg.assign(pid=[mp.get(a, "e" + a) for a in eg.athlete_id])
    gid = {"espn" + e: "espn" + e for e in eg.espn_id.unique()}
    if prefer_espn:
        gid.update(dict(zip(pairs.espn_id.map(lambda e: "espn" + e), pairs.gid)))
    eg["gid"] = ("espn" + eg.espn_id).map(gid)
    eg = eg[eg.gid.isin(set(base.game_id))]
    return eg[["gid", "pid", "team", "gmsc"]]


def nba_avail(games: pd.DataFrame, miss_games: int = 1, top_k: int = 8, alpha: float = 0.15, prior: float = 3.0,
              roster_games: int = 10, impact: str = "gmsc", source: str = "pbp", **params) -> pd.DataFrame:
    """Production NBA features + a pre-game availability proxy built from play-by-play participation.

    For team T before a game: roster = players whose latest team is T and who appeared for T in one of T's last
    `roster_games` games. Impact = EWM Game Score (alpha) shrunk by n/(n+prior). Full strength = sum of the top_k
    impacts on the roster; available strength = the same over roster players who appeared in at least one of T's
    last `miss_games` games. loss = full − available (≥ 0). Emits home/away_avail_loss and
    avail_loss_diff = away_loss − home_loss (positive favours home). source="pbp" uses play-by-play only (E009);
    "ext" adds the ESPN box for games without play-by-play; "espn_pref" also uses ESPN where both exist.
    The first game of a team's season, and the first after a game-type switch (regular -> play-in -> playoffs), get 0.
    One chronological pass: read state -> emit -> update with the finished game's participation."""
    from .nba_players import player_games
    base = nba_prod(games, **params)
    pg = player_games()
    pg = pg[pg.gid.isin(set(base.game_id))]
    if source in ("ext", "espn_pref"):    # add the ESPN box path for games without play-by-play (roadmap N9b)
        ex = nba_espn_players(base, prefer_espn=source == "espn_pref")
        pg = pd.concat([pg[~pg.gid.isin(set(ex.gid))][["gid", "pid", "team", "gmsc"]], ex], ignore_index=True)
    if impact == "minutes":          # live-feasible variant: value = minutes played (ESPN box has minutes)
        from .nba_players import player_stints
        st = player_stints()[["gid", "pid", "team", "sec_on"]]
        pg = pg.drop(columns="gmsc").merge(st, on=["gid", "pid", "team"], how="left")
        pg["gmsc"] = pg.sec_on.fillna(0) / 60.0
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


def nba_avail2(games: pd.DataFrame, decay: float = 0.97, prior_games: float = 10.0, top_k: int = 8,
               roster_games: int = 10, **params) -> pd.DataFrame:
    """E009 features (GmSc availability, top-8, miss1) + an on/off-based availability input from substitution stints.

    Player value = shrunk on/off net rating per 48 × minutes share, where on/off = (team margin per second with the
    player on court − team margin per second with him off), accumulated over his games with per-game decay `decay`
    and shrunk by on_sec / (on_sec + prior_games·2880). Team strength = sum of the top_k values on the roster
    (same roster rule as nba_avail); available = roster players who appeared in the last game. Emits
    home/away_onoff_loss and avail_onoff_diff = away − home. Same zeroing rules as nba_avail. One chronological pass."""
    from .nba_players import player_stints
    base = nba_avail(games, **params)
    st = player_stints()
    st = st[st.gid.isin(set(base.game_id))]
    by_game = {g: d for g, d in st.groupby("gid")}
    S = defaultdict(lambda: np.zeros(5))      # pid -> decayed [on_pm, on_sec, off_pm, off_sec, games]
    last_team = {}
    team_hist, team_season, team_type = defaultdict(list), {}, {}
    out = np.zeros((len(base), 2))

    def value(p):
        on_pm, on_sec, off_pm, off_sec, n = S[p]
        if on_sec <= 0 or n <= 0:
            return 0.0
        onoff = (on_pm / on_sec - (off_pm / off_sec if off_sec > 0 else 0.0)) * 2880
        shrink = on_sec / (on_sec + prior_games * 2880)
        return onoff * shrink * (on_sec / n / 2880)

    def strength(pids):
        return sum(sorted((value(p) for p in pids), reverse=True)[:top_k])

    cols = ["game_id", "home", "away", "season", "game_type", "home_pts", "away_pts", "periods"]
    for i, r in enumerate(base[cols].itertuples(index=False)):
        for j, t in enumerate((r.home, r.away)):
            h = team_hist[t]
            if not h or team_season.get(t) != r.season or team_type.get(t) != r.game_type:
                continue
            roster = {p for s in h[-roster_games:] for p in s if last_team.get(p) == t}
            out[i, j] = strength(roster) - strength(h[-1] & roster)
        if r.home_pts != r.home_pts or r.game_id not in by_game:
            continue
        d = by_game[r.game_id]
        gsec = 2880 + 300 * max(int(r.periods) - 4, 0)
        for t, margin in ((r.home, r.home_pts - r.away_pts), (r.away, r.away_pts - r.home_pts)):
            dt = d[d.team == t]
            team_hist[t].append(set(dt.pid))
            team_season[t], team_type[t] = r.season, r.game_type
            for p, sec, pm in zip(dt.pid, dt.sec_on, dt.pm_on):
                S[p] *= decay
                S[p] += (pm, sec, margin - pm, max(gsec - sec, 0.0), 1.0)
                last_team[p] = t
    base = base.copy()
    base["home_onoff_loss"], base["away_onoff_loss"] = out[:, 0], out[:, 1]
    base["avail_onoff_diff"] = out[:, 1] - out[:, 0]
    return base


def tennis_welo_fit(matches: pd.DataFrame, **params) -> pd.DataFrame:
    """tennis_welo + learnable versions of the live fitness layer (tennis/fitness.py, E024):
    retired_diff = p1_retired_recent − p2_retired_recent (retirement/default loss in the last 21 days), and
    lwelo_x_layoff = logit(p_welo) × [either player > 21 days without a match] (lets the fit shrink confidence after
    a layoff). Both use only pre-match information already in the frame."""
    base = tennis_welo(matches, **params)
    lay = ((base.p1_days_since > 21) | (base.p2_days_since > 21)).astype(float)
    p = base.p_welo.clip(1e-6, 1 - 1e-6)
    base = base.copy()
    base["retired_diff"] = base.p1_retired_recent.astype(float) - base.p2_retired_recent.astype(float)
    base["lwelo_x_layoff"] = np.log(p / (1 - p)) * lay
    return base
