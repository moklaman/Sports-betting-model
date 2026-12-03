"""Download + clean ATP match data (Sackmann CSV schema) into one chronologically ordered file.

Source: Tennismylife/TML-Database (ATP, Sackmann-format, 1968-present, updated during the season).
Jeff Sackmann's original tennis_atp / tennis_wta repos return 404 as of late 2026. If you obtain
WTA (or ATP) files in the same schema, drop them in data/raw/tennis/<tour>/<year>.csv and run with
--tour wta --no-download.

Output: data/processed/tennis/<tour>_matches.csv with
  - est_date      : estimated match day (tourney_date is the tournament *start*; see ROUND_DAY)
  - order_key     : strict chronological order (date, tourney, round, match_num)
  - outcome_type  : completed | retired | walkover | default | abandoned
  - p1_*/p2_*     : orientation randomised per match (y = 1 if p1 won) - never winner/loser order
"""
from __future__ import annotations

import argparse
import hashlib
import math

import numpy as np
import pandas as pd

from shared.download import fetch
from shared.paths import PROCESSED, RAW, ensure

from data_connectors.stats_loader import norm_name

SOURCES = {
    "atp": "https://raw.githubusercontent.com/Tennismylife/TML-Database/master/{year}.csv",
}
ROUND_ORDER = {"Q1": 0, "Q2": 1, "Q3": 2, "R128": 3, "R64": 4, "R32": 5, "R16": 6, "RR": 6,
               "QF": 7, "SF": 8, "BR": 9, "F": 10}
PLAYER_COLS = ["id", "name", "hand", "ht", "ioc", "age", "rank", "rank_points", "seed", "entry"]
STAT_COLS = ["ace", "df", "svpt", "1stIn", "1stWon", "2ndWon", "SvGms", "bpSaved", "bpFaced"]
SURFACES = {"Hard": "Hard", "Clay": "Clay", "Grass": "Grass", "Carpet": "Hard"}


def outcome_type(score: str) -> str:
    s = str(score).upper()
    if "W/O" in s or "WALKOVER" in s:
        return "walkover"
    if "RET" in s:
        return "retired"
    if "DEF" in s:
        return "default"
    if "ABD" in s or "UNFINISHED" in s or s in ("", "NAN"):
        return "abandoned"
    return "completed"


def est_day_offset(row) -> int:
    """Estimated days after tourney start a round is played (data only has the start date)."""
    r = ROUND_ORDER.get(row["round"], 5)
    if row["tourney_level"] == "D":
        return 1
    draw = row["draw_size"] if row["draw_size"] == row["draw_size"] else 32  # NaN -> 32
    span = 13 if row["tourney_level"] == "G" else (11 if draw >= 96 else 6)
    first = ROUND_ORDER.get(f"R{2 ** math.ceil(math.log2(min(max(draw, 8), 128)))}", 5)
    rounds = max(ROUND_ORDER["F"] - first, 1)
    return int(round(span * max(r - first, 0) / rounds))


def flip(key: str) -> bool:
    return int(hashlib.md5(key.encode()).hexdigest(), 16) % 2 == 1


def download(tour: str, years: range) -> list:
    files = []
    for y in years:
        f = fetch(SOURCES[tour].format(year=y), RAW / "tennis" / tour / f"{y}.csv")
        if f is not None:
            files.append(f)
    return files


TML_CUTOFF = pd.Timestamp("2026-01-15")   # TML stops updating in Jan 2026; ESPN supplies matches after this


def drop_cross_source_duplicates(df: pd.DataFrame, days: int = 21) -> pd.DataFrame:
    """Where TML and ESPN overlap (Jan 2026), keep the TML row (it has serve stats) and drop the ESPN row of
    the same player pair within +-`days` of the tournament date. A tournament-level date cut used to drop the
    whole 2026 Australian Open (ESPN tourney_date 2026-01-11 < cutoff, but TML never carried it)."""
    if not {"tml"} <= set(df.source.unique()) or (df.source != "tml").sum() == 0:
        return df
    pair = np.sort(df[["winner_id", "loser_id"]].astype(str).values, axis=1)
    df = df.assign(_pair=pair[:, 0] + "|" + pair[:, 1],
                   _d=pd.to_datetime(df.tourney_date.astype(str), format="%Y%m%d", errors="coerce"))
    t = df[df.source == "tml"][["_pair", "_d"]]
    e = df[df.source != "tml"].reset_index()
    m = e.merge(t, on="_pair", suffixes=("", "_tml"))
    dup = m[(m._d - m._d_tml).abs() <= pd.Timedelta(days=days)]["index"].unique()
    if len(dup):
        print(f"[tennis.ingest] dropped {len(dup)} ESPN rows duplicated in TML")
    return df.drop(index=dup).drop(columns=["_pair", "_d"])


def load_sources(tour: str, years: range, do_download: bool = True) -> pd.DataFrame:
    """TML (ATP, with serve stats) up to TML_CUTOFF + ESPN results (ATP after cutoff, all WTA)."""
    frames = []
    if tour in SOURCES:
        files = download(tour, years) if do_download else sorted((RAW / "tennis" / tour).glob("*.csv"))
        files = [f for f in files if f.stem.isdigit() and int(f.stem) in years]
        if files:
            tml = pd.concat([pd.read_csv(f, low_memory=False) for f in files], ignore_index=True)
            tml["source"] = "tml"
            frames.append(tml)
    espn_path = PROCESSED / "tennis" / f"espn_{tour}_matches.csv"
    if espn_path.exists():
        e = pd.read_csv(espn_path, dtype={"match_num": str, "tourney_date": str}, low_memory=False)
        e = e[pd.to_datetime(e.tourney_date, format="%Y%m%d", errors="coerce").dt.year.isin(list(years))]
        if frames:  # ESPN only from the year TML stops; TML duplicates removed per match below
            e = e[pd.to_datetime(e.tourney_date, format="%Y%m%d") >= TML_CUTOFF.replace(month=1, day=1)]
        frames.append(e)
    if not frames:
        raise SystemExit(f"No data for {tour}. Run: python -m data_connectors.stats_loader tennis --tour {tour} --start 2021-01-01")
    df = pd.concat(frames, ignore_index=True)
    # One player key across sources: normalised name. Carry static attributes (hand, height) from TML.
    for side in ("winner", "loser"):
        df[f"{side}_id"] = df[f"{side}_name"].map(norm_name)
    df = drop_cross_source_duplicates(df)
    attrs = pd.concat([df[[f"{s}_id", f"{s}_hand", f"{s}_ht"]].set_axis(["pid", "hand", "ht"], axis=1)
                       for s in ("winner", "loser")]).dropna(subset=["hand"]).drop_duplicates("pid", keep="last")
    for side in ("winner", "loser"):
        m = df[f"{side}_id"].map(attrs.set_index("pid").hand)
        df[f"{side}_hand"] = df[f"{side}_hand"].fillna(m)
    return df


def build(tour: str, years: range, do_download: bool = True) -> pd.DataFrame:
    df = load_sources(tour, years, do_download)
    df["tourney_date"] = pd.to_datetime(df.tourney_date.astype(str), format="%Y%m%d", errors="coerce")
    df = df.dropna(subset=["tourney_date", "winner_id", "loser_id"])
    df["draw_size"] = pd.to_numeric(df.draw_size, errors="coerce")
    df["surface"] = df.surface.map(SURFACES)
    df = df.dropna(subset=["surface"])
    df["outcome_type"] = df.score.map(outcome_type)
    df["round_idx"] = df["round"].map(ROUND_ORDER).fillna(5).astype(int)
    df["est_date"] = df.tourney_date + pd.to_timedelta(df.apply(est_day_offset, axis=1), unit="D")
    if "match_start_utc" in df:  # ESPN gives the real scheduled start: use its date when present
        real = pd.to_datetime(df.match_start_utc, errors="coerce").dt.normalize()
        df["est_date"] = real.fillna(df.est_date)
    df["best_of"] = pd.to_numeric(df.best_of, errors="coerce").fillna(3).astype(int)
    df = df.sort_values(["est_date", "tourney_date", "tourney_id", "round_idx", "match_num"],
                        kind="mergesort").reset_index(drop=True)
    df["order_key"] = np.arange(len(df))
    # Stable across rebuilds: tournament + round + the two player ids (sorted, so no winner info).
    ids = np.sort(df[["winner_id", "loser_id"]].astype(str).values, axis=1)
    df["match_key"] = (df.tourney_id.astype(str).fillna("na") + "-" + df["round"].astype(str).fillna("na")
                       + "-" + ids[:, 0] + "-" + ids[:, 1])

    # Randomise orientation so the label is not encoded by column position.
    swap = df.match_key.map(flip).values
    out = df[["order_key", "match_key", "tourney_id", "tourney_name", "tourney_level", "tourney_date",
              "est_date", "surface", "indoor", "draw_size", "round", "round_idx", "best_of",
              "score", "minutes", "outcome_type"]].copy()
    out["source"] = df.source.values
    out["surface_method"] = df.get("surface_method", pd.Series("source", index=df.index)).fillna("source").values
    out["year"] = out.tourney_date.dt.year
    for c in PLAYER_COLS:
        w, l = df[f"winner_{c}"].values, df[f"loser_{c}"].values
        out[f"p1_{c}"] = np.where(swap, l, w)
        out[f"p2_{c}"] = np.where(swap, w, l)
    for c in STAT_COLS:
        w, l = df[f"w_{c}"].values, df[f"l_{c}"].values
        out[f"p1_{c}"] = np.where(swap, l, w)
        out[f"p2_{c}"] = np.where(swap, w, l)
    out["y"] = (~swap).astype(int)  # 1 if p1 is the winner

    path = ensure(PROCESSED / "tennis") / f"{tour}_matches.csv"
    out.to_csv(path, index=False)
    print(f"[tennis.ingest] {tour}: {len(out):,} matches {out.year.min()}-{out.year.max()} -> {path}")
    print(out.outcome_type.value_counts().to_string())
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tour", default="atp", choices=["atp", "wta"])
    ap.add_argument("--start", type=int, default=2000)
    ap.add_argument("--end", type=int, default=2026)
    ap.add_argument("--no-download", action="store_true")
    a = ap.parse_args()
    build(a.tour, range(a.start, a.end + 1), do_download=not a.no_download)
