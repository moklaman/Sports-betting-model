"""Model matrices for research: production frame construction (sim.predict_oos / tennis.market_backtest joins and
guards) with an injectable feature builder, standard columns, and a cached pickle + input-hash manifest in
research/derived/frames/ (gitignored, regenerable).

Standard columns added: rid (stable row id), t (UTC), y, month, year, train_ok, eval_ok, cold, p_mkt (close,
HIST-untimed), p_mkt_open (NBA only; ESPN untimed open)."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from . import builders
from .common import DERIVED, SPORTS, dump, git_commit, load, now_utc, patched, read_json, sha256, write_json

MIN_PRIOR = 5          # production backtest eval filter: both players >= 5 prior matches


def _key(sport, builder, params) -> str:
    s = json.dumps({"sport": sport, "builder": builder, "params": params}, sort_keys=True, default=str)
    return hashlib.sha1(s.encode()).hexdigest()[:12]


def _build(sport: str, builder: str, params: dict) -> pd.DataFrame:
    fn = builders.resolve(builder)
    if sport == "nba":
        import nba.features as nf
        from sim.predict_oos import nba_frame
        with patched(nf, build_features=lambda g: fn(g, **params)):
            f = nba_frame()
        f["rid"] = f.model_key
        f["train_ok"] = f.season >= 2021
        f["eval_ok"] = True
        f["cold"] = False
        f["p_mkt"] = f.p_mkt_close
    else:
        import tennis.market_backtest as mb
        with patched(mb, build_features=lambda m: fn(m, **params)):
            f = mb.load(sport)        # drops walkovers + non-tour levels; joins odds with its own guards
        f["rid"] = f.match_key.astype(str) + "|" + f.order_key.astype(str)   # WTA has duplicated match_keys (see DATA_INVENTORY)
        f["cold"] = (f.p1_n_matches < MIN_PRIOR) | (f.p2_n_matches < MIN_PRIOR)
        f["train_ok"] = f.outcome_type == "completed"
        f["eval_ok"] = ~f.cold
        f["p_mkt"] = f.p_market
        f["p_mkt_open"] = np.nan
    f["t"] = pd.to_datetime(f.t, utc=True)
    f = f[f.y.notna()].copy()
    f["y"] = f.y.astype(int)
    f["month"] = f.t.dt.strftime("%Y-%m")
    f["year"] = f.t.dt.year
    f["train_ok"] &= f.t >= pd.Timestamp(SPORTS[sport]["train_from"], tz="UTC")
    if f.rid.duplicated().any():
        raise ValueError(f"{sport}: duplicate row ids")
    return f.sort_values(["t", "rid"]).reset_index(drop=True)


def get(sport: str, builder: str | None = None, params: dict | None = None, refresh: bool = False) -> pd.DataFrame:
    builder = builder or ("research.lib.builders:nba_prod" if sport == "nba" else "research.lib.builders:tennis_prod")
    params = params or {}
    k = _key(sport, builder, params)
    pkl, man = DERIVED / "frames" / f"{sport}_{k}.pkl", DERIVED / "frames" / f"{sport}_{k}.manifest.json"
    inputs = {str(p.relative_to(builders.ROOT)): sha256(p) for p in builders.input_files(sport) if p.exists()}
    m = read_json(man)
    if not refresh and pkl.exists() and m and m.get("inputs") == inputs:
        return load(pkl)
    f = _build(sport, builder, params)
    dump(pkl, f)
    write_json(man, {"sport": sport, "builder": builder, "params": params, "inputs": inputs, "git": git_commit(),
                     "built_utc": now_utc(), "rows": len(f), "t_min": str(f.t.min()), "t_max": str(f.t.max())})
    return f


def manifest(sport: str, builder: str | None = None, params: dict | None = None) -> dict:
    builder = builder or ("research.lib.builders:nba_prod" if sport == "nba" else "research.lib.builders:tennis_prod")
    return read_json(DERIVED / "frames" / f"{sport}_{_key(sport, builder, params or {})}.manifest.json")
