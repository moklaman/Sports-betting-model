"""Monthly walk-forward runner with per-year checkpoints (PROTOCOL §3).

For each cutoff c (first of each month, test_start <= c < DEV_END): train on rows with train_ok and
c - window <= t < c; predict rows with eval_ok and c <= t < next month. Each finished calendar year is saved to
research/derived/preds/<exp>/<label>/<year>.pkl, and a re-run skips years already saved (resume after interruption).
Fold metadata (train max t, test min t) is saved so the auditor can check boundaries."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from .common import DERIVED, DEV_END, SPORTS, WINDOW_DAYS, dump, load

KEEP = ["rid", "t", "month", "year", "y"]


def walk_forward(frame: pd.DataFrame, fit_predict, exp_id: str, label: str, sport: str,
                 window_days: int | None = WINDOW_DAYS, test_start: str | None = None, end=DEV_END,
                 resume: bool = True, verbose: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    """fit_predict(train, test, cutoff) -> np.ndarray of P(y=1) for test rows. Returns (preds, folds)."""
    start = pd.Timestamp(test_start or SPORTS[sport]["test_start"], tz="UTC")
    end = pd.Timestamp(end)
    if end > DEV_END:
        raise ValueError("walk_forward is development-only; holdout access goes through holdout.py")
    out_dir = DERIVED / "preds" / exp_id / label
    cuts = list(pd.date_range(start, end, freq="MS", tz="UTC"))
    if cuts[-1] != end:
        cuts.append(end)
    t = frame.t
    preds, folds = [], []
    for year in sorted({c.year for c in cuts[:-1]}):
        f = out_dir / f"{year}.pkl"
        if resume and f.exists():
            p, fo = load(f)
            preds.append(p), folds.append(fo)
            continue
        t0, yp, yf = time.time(), [], []
        for c, nxt in zip(cuts[:-1], cuts[1:]):
            if c.year != year:
                continue
            test = frame[frame.eval_ok & (t >= c) & (t < nxt)]
            lo = c - pd.Timedelta(days=window_days) if window_days else pd.Timestamp.min.tz_localize("UTC")
            train = frame[frame.train_ok & (t >= lo) & (t < c)]
            if test.empty or train.empty:
                continue
            p = np.asarray(fit_predict(train, test, c), float)
            if p.shape != (len(test),) or not np.isfinite(p).all() or (p <= 0).any() or (p >= 1).any():
                raise ValueError(f"{exp_id}/{label} {c:%Y-%m}: invalid predictions")
            yp.append(test[KEEP].assign(p=p, fold=c.strftime("%Y-%m")))
            yf.append({"fold": c.strftime("%Y-%m"), "cutoff": c, "train_n": len(train), "test_n": len(test),
                       "train_t_min": train.t.min(), "train_t_max": train.t.max(),
                       "test_t_min": test.t.min(), "test_t_max": test.t.max()})
        p = pd.concat(yp, ignore_index=True) if yp else pd.DataFrame(columns=KEEP + ["p", "fold"])
        fo = pd.DataFrame(yf)
        dump(f, (p, fo))
        preds.append(p), folds.append(fo)
        if verbose:
            print(f"  {exp_id}/{label} {year}: {len(p)} rows, {time.time() - t0:.0f}s", flush=True)
    return pd.concat(preds, ignore_index=True), pd.concat(folds, ignore_index=True)


def saved(exp_id: str, label: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load saved predictions for an experiment arm (used by the auditor and by later experiments)."""
    parts = [load(f) for f in sorted((DERIVED / "preds" / exp_id / label).glob("*.pkl"))]
    if not parts:
        raise FileNotFoundError(f"no saved predictions for {exp_id}/{label}")
    return (pd.concat([a for a, _ in parts], ignore_index=True), pd.concat([b for _, b in parts], ignore_index=True))
