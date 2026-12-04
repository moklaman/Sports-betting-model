"""Single, logged read of the 2026 holdout for a candidate that passed every development criterion (PROTOCOL §2, §5).

Guard: a candidate (arm hash) can be read once. The pre-registered primary metric is written to HOLDOUT_LOG.md BEFORE
predictions are computed. Monthly walk-forward continues exactly as in development (24-month window).
Results: research/holdout/<candidate>.json (committed); predictions under research/derived/holdout/ (gitignored)."""
from __future__ import annotations

import pandas as pd

from . import evaluate, frames, models
from .common import DERIVED, DEV_END, RESEARCH, WINDOW_DAYS, dump, now_utc, write_json
from .experiment import arm_hash

LOG = RESEARCH / "HOLDOUT_LOG.md"


def _predict(sport, arm, label):
    f = frames.get(sport, arm.get("builder"), arm.get("params"))
    fp = models.make(arm["model"])
    end = f.t.max() + pd.Timedelta(days=1)
    cuts = list(pd.date_range(DEV_END, end, freq="MS", tz="UTC")) + [end]
    out = []
    for c, nxt in zip(cuts[:-1], cuts[1:]):
        test = f[f.eval_ok & (f.t >= c) & (f.t < nxt)]
        train = f[f.train_ok & (f.t >= c - pd.Timedelta(days=arm.get("window_days", WINDOW_DAYS))) & (f.t < c)]
        if test.empty or train.empty:
            continue
        assert train.t.max() < c <= test.t.min()
        out.append(test[["rid", "t", "month", "year", "y", "p_mkt"]].assign(p=fp(train, test, c)))
    p = pd.concat(out, ignore_index=True)
    dump(DERIVED / "holdout" / f"{label}.pkl", p)
    return p, f


def read(sport: str, candidate_id: str, arm: dict, reference: dict, primary: str, segments=None) -> dict:
    h = arm_hash(sport, arm)
    text = LOG.read_text()
    if f"`{h}`" in text:
        raise RuntimeError(f"holdout already read for arm {h}; a second read is not allowed")
    with open(LOG, "a") as fh:      # pre-registration line, written before any prediction exists
        fh.write(f"| pre-registered {now_utc()} | {candidate_id} (`{h}`) | primary: {primary} | (pending) | | |\n")
    pa, f = _predict(sport, arm, f"{candidate_id}_candidate")
    pr, _ = _predict(sport, reference, f"{candidate_id}_reference")
    j = pa.rename(columns={"p": "cand"}).merge(pr[["rid", "p"]].rename(columns={"p": "ref"}), on="rid")
    res = {"candidate": candidate_id, "arm_hash": h, "sport": sport, "read_utc": now_utc(), "primary": primary,
           "all_2026": evaluate.paired(j, "cand", "ref", period="month")}
    for name, mask in (segments or {}).items():
        jj = j[mask(j, f)]
        if len(jj):
            res[name] = evaluate.paired(jj, "cand", "ref", period="month")
    m = j[j.p_mkt.notna()]
    if len(m):
        res["market_rows"] = {"n": len(m), "market": evaluate.metrics(m.y, m.p_mkt),
                              "candidate": evaluate.metrics(m.y, m.cand), "reference": evaluate.metrics(m.y, m.ref)}
    write_json(RESEARCH / "holdout" / f"{candidate_id}.json", res)
    return res
