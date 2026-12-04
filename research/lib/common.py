"""Shared paths, constants and small helpers for the research harness (research/PROTOCOL.md)."""
from __future__ import annotations

import contextlib
import hashlib
import json
import pickle
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "research"
DERIVED = RESEARCH / "derived"
EXPERIMENTS = RESEARCH / "experiments"
DEV_END = pd.Timestamp("2026-01-01", tz="UTC")          # holdout = t >= DEV_END (PROTOCOL §2)

# PROTOCOL §3 development design per sport
SPORTS = {
    "nba": {"test_start": "2022-10-01", "train_from": "2021-07-01"},   # season 2021 onwards (2020 = Elo burn-in)
    "atp": {"test_start": "2016-01-01", "train_from": "2010-01-01"},
    "wta": {"test_start": "2023-01-01", "train_from": "2022-01-01"},   # 2021 = Elo burn-in
}
WINDOW_DAYS = 730                                         # production shared.recency.WINDOW_DAYS


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str))
    tmp.replace(path)                                     # atomic: a crash never leaves half a checkpoint


def read_json(path: Path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def load(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


@contextlib.contextmanager
def patched(module, **attrs):
    """Set module attributes for the duration of a research run only (never edits a file). Restores on exit."""
    old = {k: getattr(module, k) for k in attrs}
    try:
        for k, v in attrs.items():
            setattr(module, k, v)
        yield module
    finally:
        for k, v in old.items():
            setattr(module, k, v)
