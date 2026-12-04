"""Independent programmatic auditor (PROTOCOL §6). Reads only saved artifacts (spec.json, results.json, saved arm
predictions and folds) and recomputes everything itself. Writes research/experiments/<id>/audit.json.

    python -m research.lib.audit <exp_id> [--no-prefix]
"""
from __future__ import annotations

import argparse
import sys
import zlib

import numpy as np
import pandas as pd

from . import builders, evaluate, run
from .common import DERIVED, DEV_END, EXPERIMENTS, now_utc, read_json, sha256, write_json

EXACT_FORBIDDEN = {"y", "margin", "total", "winner_side", "home_pts", "away_pts", "score", "minutes",
                   "outcome_type", "p_mkt", "p_mkt_close", "p_market", "close_p1", "close_p2"}
LIVE_REFRESHED = {"data/processed/nba/espn_games.csv"}     # holdout-only rows; dev rows cannot depend on it


def _forbidden(sport):
    if sport == "nba":
        from nba.features import POST_GAME as P
    else:
        from tennis.features import POST_MATCH as P
    return list(P)


def _model_features(m: dict) -> list:
    return list(m.get("features", [])) + ([m["col"]] if "col" in m else [])


def prefix_invariance(sport: str, builder: str, params: dict, features: list, seed: int, n_cuts: int = 3) -> dict:
    raw = builders.raw(sport)
    fn = builders.resolve(builder)
    if sport == "nba":
        order = builders.raw_time(sport, raw).argsort(kind="stable").values
        key = "game_id"
    else:
        order = raw.order_key.argsort(kind="stable").values
        key = ["match_key", "order_key"]          # match_key alone is not unique (WTA 2022 duplicates)
    raw = raw.iloc[order].reset_index(drop=True)
    tt = builders.raw_time(sport, raw)
    full = fn(raw.copy(), **params).set_index(key)
    rng = np.random.default_rng(seed)
    dev_pos = np.flatnonzero((tt < DEV_END).values)
    lo = int(len(dev_pos) * 0.3)
    cuts = sorted(rng.choice(dev_pos[lo:], size=n_cuts, replace=False))      # positions inside the dev period
    res = []
    for c in cuts:
        part = fn(raw.iloc[:c].copy(), **params).set_index(key)
        common = part.index.intersection(full.index)
        bad = {}
        for col in features:
            if col not in part:
                continue
            a, b = part.loc[common, col].astype(float).values, full.loc[common, col].astype(float).values
            ok = np.isclose(a, b, rtol=0, atol=1e-9, equal_nan=True)
            if not ok.all():
                bad[col] = int((~ok).sum())
        res.append({"cut_pos": int(c), "cut_t": str(tt.iloc[c]), "rows_compared": int(len(common)), "mismatches": bad})
    return {"cuts": res, "pass": all(not r["mismatches"] for r in res)}


def audit(exp_id: str, prefix: bool = True) -> dict:
    d = EXPERIMENTS / exp_id
    spec, results = read_json(d / "spec.json"), read_json(d / "results.json")
    sport = spec["sport"]
    checks, warns, fails = {}, [], []

    def chk(name, ok, detail="", warn_only=False):
        checks[name] = {"ok": bool(ok), "detail": detail}
        if not ok:
            (warns if warn_only else fails).append(name)

    preds = {}
    for name, h in spec["arm_hashes"].items():
        try:
            p, folds = run.saved("arms", h)
        except FileNotFoundError:
            chk(f"{name}:saved", False, "no saved predictions")
            continue
        preds[name] = p
        f = folds
        ok = (f.train_t_max < f.cutoff).all() and (f.cutoff <= f.test_t_min).all()
        chk(f"{name}:fold_boundaries", ok, f"{len(f)} folds")
        chk(f"{name}:no_holdout_rows", (p.t < DEV_END).all(), f"max t {p.t.max()}")
        chk(f"{name}:probabilities_valid", ((p.p > 0) & (p.p < 1)).all())
        chk(f"{name}:unique_rows", not p.rid.duplicated().any())
        if sport != "nba":
            rates = p.groupby("year").y.mean()
            chk(f"{name}:label_balance", rates.between(.47, .53).all(), rates.round(3).to_dict())
        m = spec["arms"][name]["model"]
        feats = _model_features(m)
        try:
            from shared.leakage import assert_no_forbidden_features
            assert_no_forbidden_features(feats, _forbidden(sport))
            bad = [x for x in feats if x in EXACT_FORBIDDEN]
            chk(f"{name}:no_post_event_features", not bad, bad)
        except Exception as e:                       # noqa: BLE001
            chk(f"{name}:no_post_event_features", False, str(e))
        meta = read_json(DERIVED / "preds" / "arms" / h / "meta.json") or {}
        rec = (meta.get("frame") or {}).get("inputs", {})
        for path, hsh in rec.items():
            cur = builders.ROOT / path
            same = cur.exists() and sha256(cur) == hsh
            chk(f"{name}:input:{path}", same, "changed since the arm was computed" if not same else "",
                warn_only=(path in LIVE_REFRESHED))

    # pairing + recomputed metrics
    for cmp in (results or {}).get("comparisons", []):
        a, b = cmp["pair"]
        if a not in preds or b not in preds:
            continue
        ja = preds[a][["rid", "month", "year", "y", "p"]].rename(columns={"p": a})
        jb = preds[b][["rid", "p"]].rename(columns={"p": b})
        j = ja.merge(jb, on="rid", how="inner")
        same = len(j) == len(ja) == len(jb)
        detail = f"{len(ja)} / {len(jb)} / joined {len(j)}"
        if not same and spec.get("declared_row_change") == "dedupe":
            # allowed only if every unmatched row is a second copy of a match that IS in the comparison
            # allowed only if each unmatched row is absent from the challenger's frame (a removed copy) or is
            # present but no longer eval-eligible there (the cold-start count changed after the dedupe)
            from . import frames
            arm = spec["arms"][a]
            fa = frames.get(sport, arm.get("builder"), arm.get("params")).set_index("rid")
            miss = set(ja.rid) ^ set(jb.rid)
            why = {r: ("removed" if r not in fa.index else ("not_eval_ok" if not fa.at[r, "eval_ok"] else "BAD"))
                   for r in miss}
            same = "BAD" not in why.values()
            detail += f"; unmatched rows explained by the declared dedupe: {why}"
        chk(f"pairing:{a}~{b}", same, detail)
        rec = evaluate.paired(j, a, b, k_configs=spec["k_configs"])
        diff = abs(rec["d_logloss"] - cmp["dev"]["d_logloss"]) + abs(rec["a"]["logloss"] - cmp["dev"]["a"]["logloss"])
        chk(f"recompute:{a}~{b}", diff < 1e-9, f"|diff| = {diff:.2e}")

    if prefix:
        seen = set()
        for name, arm in spec["arms"].items():
            b = arm.get("builder") or ("research.lib.builders:nba_prod" if sport == "nba"
                                       else "research.lib.builders:tennis_prod")
            key = (b, str(sorted((arm.get("params") or {}).items())))
            if key in seen:
                continue
            seen.add(key)
            feats = _model_features(arm["model"])
            r = prefix_invariance(sport, b, arm.get("params") or {}, feats, seed=zlib.crc32(exp_id.encode()))
            chk(f"prefix_invariance:{name}", r["pass"], r["cuts"])
    verdict = "FAIL" if fails else ("WARN" if warns else "PASS")
    out = {"exp": exp_id, "verdict": verdict, "fails": fails, "warns": warns, "checks": checks, "audited_utc": now_utc(),
           "auditor": "research/lib/audit.py (programmatic; reads saved artifacts only)"}
    write_json(d / "audit.json", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("exp_id")
    ap.add_argument("--no-prefix", action="store_true")
    a = ap.parse_args()
    o = audit(a.exp_id, prefix=not a.no_prefix)
    print(o["verdict"], "fails:", o["fails"], "warns:", o["warns"])
    sys.exit(1 if o["verdict"] == "FAIL" else 0)
