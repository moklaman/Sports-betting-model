"""Import tennis-data.co.uk historical odds (ATP `YYYY.xlsx`, WTA `YYYY_1.xlsx` / `YYYYw.xlsx`) and join them
to our match keys.

Source columns: Date, Tournament, Round, Winner/Loser ("Surname I."), Comment (Completed/Retired/Walkover),
W1..L5 set scores, B365W/L (Bet365), PSW/L (Pinnacle), MaxW/L + AvgW/L (Oddsportal max/avg), BFEW/L (Betfair).
IMPORTANT: tennis-data has NO opening line. PS is Pinnacle's closing price, the sharp anchor. B365 is our
"taken" retail price (a proxy for an AU retail book; the file has no time stamps on it either).

Output: data/external/odds/tennis_{tour}.csv, one row per matched match, oriented to OUR p1/p2:
  event_key (=match_key), date, ps_p1, ps_p2, b365_p1, b365_p2, max_p1, max_p2, avg_p1, avg_p2,
  bfe_p1, bfe_p2, td_comment, sets_completed, odds_timestamp_utc (= match date 00:00 UTC, pre-start)
Also keeps the legacy shared/odds.py columns (odds_side1/odds_side2 = Pinnacle close).

  python -m data_connectors.tennis_data_odds --tour atp      (reads data/raw/odds_hist/*.xlsx|csv)
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

from shared.paths import EXTERNAL, PROCESSED, RAW, ensure
from .stats_loader import norm_name

ODDS_DIR = RAW / "odds_hist"
DATE_TOL_DAYS = 5
BOOKS = {"ps": "PS", "b365": "B365", "max": "Max", "avg": "Avg", "bfe": "BFE"}


def td_key(name: str) -> set[str]:
    """'Auger-Aliassime F.' -> {'auger aliassime|f'} ; 'Zhang S.' -> {'zhang|s'}."""
    s = norm_name(re.sub(r"\.", " ", str(name)))
    toks = s.split()
    if len(toks) < 2:
        return {f"{s}|"}
    initial = toks[-1][0]
    return {f"{' '.join(toks[:-1])}|{initial}", f"{toks[-2]}|{initial}"}


def our_keys(pid: str) -> set[str]:
    """Our ids are normalised full names ('felix auger aliassime'). Generate surname|initial candidates,
    including reversed order for East-Asian names ('zhang shuai' -> 'zhang|s')."""
    toks = str(pid).split()
    if len(toks) < 2:
        return {f"{pid}|"}
    keys = {f"{' '.join(toks[k:])}|{toks[0][0]}" for k in range(1, len(toks))}
    keys.add(f"{toks[0]}|{toks[-1][0]}")
    return keys


def load_files(tour: str, folder: Path = ODDS_DIR) -> pd.DataFrame:
    frames = []
    for f in sorted(folder.glob("*")):
        if f.suffix.lower() not in (".xlsx", ".xls", ".csv"):
            continue
        d = pd.read_csv(f) if f.suffix.lower() == ".csv" else pd.read_excel(f)
        is_wta = "WTA" in d.columns or "Tier" in d.columns
        if (tour == "wta") != is_wta:
            continue
        d["source_file"] = f.name
        frames.append(d)
    if not frames:
        return pd.DataFrame()
    d = pd.concat(frames, ignore_index=True)
    d["Date"] = pd.to_datetime(d.Date)
    return d


def sets_completed(r) -> int:
    n = 0
    for i in range(1, 6):
        w, l = r.get(f"W{i}"), r.get(f"L{i}")
        if w == w and l == l and w is not None and l is not None:
            w, l = float(w), float(l)
            if (max(w, l) >= 6 and abs(w - l) >= 2) or max(w, l) == 7:
                n += 1
    return n


def join(tour: str, td: pd.DataFrame | None = None, matches: pd.DataFrame | None = None) -> pd.DataFrame:
    td = load_files(tour) if td is None else td
    if td.empty:
        return pd.DataFrame()
    m = matches if matches is not None else pd.read_csv(PROCESSED / "tennis" / f"{tour}_matches.csv",
                                                        parse_dates=["est_date"], low_memory=False)
    m = m[m.est_date >= td.Date.min() - pd.Timedelta(days=10)]
    # index our matches by every (keyA, keyB) candidate pair
    idx: dict[frozenset, list] = {}
    for r in m[["match_key", "est_date", "p1_id", "p2_id"]].itertuples(index=False):
        for ka in our_keys(r.p1_id):
            for kb in our_keys(r.p2_id):
                idx.setdefault(frozenset((ka, kb)), []).append((r.est_date, r.match_key, r.p1_id))
    p1_of = dict(zip(m.match_key, m.p1_id))
    rows, used = [], set()
    for r in td.itertuples(index=False):
        rd = r._asdict()
        cands = []
        for kw in td_key(r.Winner):
            for kl in td_key(r.Loser):
                for d, mk, p1 in idx.get(frozenset((kw, kl)), []):
                    gap = abs((d - r.Date).days)
                    if gap <= DATE_TOL_DAYS and mk not in used:
                        winner_is_p1 = bool(kw in our_keys(p1))
                        cands.append((gap, mk, winner_is_p1))
        if not cands:
            continue
        gap, mk, w_is_p1 = min(cands)
        used.add(mk)
        out = {"event_key": mk, "date": r.Date, "td_tournament": r.Tournament, "td_round": r.Round,
               "td_winner": r.Winner, "td_loser": r.Loser, "td_comment": r.Comment,
               "sets_completed": sets_completed(rd), "date_gap_days": gap, "td_winner_is_p1": w_is_p1,
               "odds_timestamp_utc": pd.Timestamp(r.Date).tz_localize("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")}
        for k, col in BOOKS.items():
            w = pd.to_numeric(rd.get(f"{col}W", np.nan), errors="coerce")
            l = pd.to_numeric(rd.get(f"{col}L", np.nan), errors="coerce")
            out[f"{k}_p1"], out[f"{k}_p2"] = (w, l) if w_is_p1 else (l, w)
        rows.append(out)
    o = pd.DataFrame(rows)
    if not o.empty:
        o["odds_side1"], o["odds_side2"] = o.ps_p1, o.ps_p2
        o["p1_id_check"] = o.event_key.map(p1_of)
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tour", default="atp", choices=["atp", "wta"])
    a = ap.parse_args()
    td = load_files(a.tour)
    o = join(a.tour, td)
    path = ensure(EXTERNAL / "odds") / f"tennis_{a.tour}.csv"
    o.to_csv(path, index=False)
    rate = len(o) / max(len(td), 1)
    print(f"[tennis_data_odds] {a.tour}: {len(td):,} source rows, {len(o):,} joined ({rate:.1%}) -> {path}")
    if rate < 0.85:
        print("[tennis_data_odds] WARNING: join rate < 85% - check name normalisation / missing match data")


if __name__ == "__main__":
    main()
