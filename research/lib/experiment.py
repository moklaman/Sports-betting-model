"""Experiment orchestration: spec + checkpoint files, arms with content-addressed prediction caches, paired
comparisons, the champion registry and the experiment register (PROTOCOL §7).

An arm = {"builder", "params", "model", "window_days"}. Predictions are cached under
research/derived/preds/arms/<arm hash>/, so the champion is computed once and reused by later experiments."""
from __future__ import annotations

import hashlib
import json

import pandas as pd

from . import evaluate, frames, models, run
from .common import DERIVED, EXPERIMENTS, RESEARCH, SPORTS, WINDOW_DAYS, git_commit, now_utc, read_json, write_json

CHAMPIONS = RESEARCH / "champions.json"


def arm_hash(sport: str, arm: dict) -> str:
    a = {"sport": sport, "test_start": SPORTS[sport]["test_start"], "builder": arm.get("builder"),
         "params": arm.get("params") or {}, "model": arm["model"], "window_days": arm.get("window_days", WINDOW_DAYS)}
    if arm.get("test_start") or arm.get("test_end"):          # non-default test window (only then: old hashes stay)
        a["test_start"], a["test_end"] = arm.get("test_start") or a["test_start"], arm.get("test_end")
    return hashlib.sha1(json.dumps(a, sort_keys=True, default=str).encode()).hexdigest()[:12]


def champion(sport: str) -> dict:
    return read_json(CHAMPIONS, {}).get(sport)


class Experiment:
    def __init__(self, exp_id: str, sport: str, hypothesis: str, arms: dict, k_configs: int = 1,
                 adds_complexity: bool = False, notes: str = ""):
        self.id, self.sport = exp_id, sport
        self.dir = EXPERIMENTS / exp_id
        self.arms = arms
        prev = read_json(self.dir / "spec.json")
        self.spec = {"id": exp_id, "sport": sport, "hypothesis": hypothesis, "arms": arms,
                     "arm_hashes": {k: arm_hash(sport, a) for k, a in arms.items()}, "k_configs": k_configs,
                     "adds_complexity": adds_complexity, "notes": notes,
                     "registered_utc": (prev or {}).get("registered_utc", now_utc()), "git": git_commit()}
        write_json(self.dir / "spec.json", self.spec)          # saved BEFORE any run (resume + pre-registration)
        self.status("registered")
        self.preds = {}

    def status(self, state: str, **kw):
        s = read_json(self.dir / "status.json", {"history": []})
        s.update({"state": state, "updated_utc": now_utc(), **kw})
        s["history"].append({"state": state, "utc": s["updated_utc"]})
        write_json(self.dir / "status.json", s)

    def run_arm(self, name: str) -> pd.DataFrame:
        a = self.arms[name]
        h = self.spec["arm_hashes"][name]
        self.status("running", arm=name)
        f = frames.get(self.sport, a.get("builder"), a.get("params"))
        meta = DERIVED / "preds" / "arms" / h / "meta.json"
        if not meta.exists():
            write_json(meta, {"sport": self.sport, "arm": a, "frame": frames.manifest(self.sport, a.get("builder"),
                                                                                      a.get("params")),
                              "first_exp": self.id, "created_utc": now_utc()})
        kw = {"test_start": a["test_start"]} if a.get("test_start") else {}
        if a.get("test_end"):
            kw["end"] = pd.Timestamp(a["test_end"], tz="UTC")
        p, folds = run.walk_forward(f, models.make(a["model"]), "arms", h, self.sport,
                                    window_days=a.get("window_days", WINDOW_DAYS), **kw)
        self.preds[name] = p
        return p

    def run_all(self):
        for k in self.arms:
            self.run_arm(k)

    def joined(self, names: list[str]) -> pd.DataFrame:
        base = None
        for n in names:
            p = self.preds[n] if n in self.preds else self.run_arm(n)
            p = p[["rid", "t", "month", "year", "y", "p"]].rename(columns={"p": n})
            base = p if base is None else base.merge(p[["rid", n]], on="rid", how="inner")
        return base

    def compare(self, challenger: str, champion_arm: str = "champion", market: bool = True) -> dict:
        names = [challenger, champion_arm]
        d = self.joined(names)
        out = {"pair": names, "dev": evaluate.paired(d, challenger, champion_arm, k_configs=self.spec["k_configs"])}
        if market:
            f = frames.get(self.sport, self.arms[challenger].get("builder"), self.arms[challenger].get("params"))
            dm = d.merge(f[["rid", "p_mkt"]], on="rid", how="left")
            dm = dm[dm.p_mkt.notna()]
            if len(dm):
                out["market_rows"] = {"n": len(dm), "from": dm.month.min(), "to": dm.month.max(),
                                      "market": evaluate.metrics(dm.y, dm.p_mkt),
                                      challenger: evaluate.metrics(dm.y, dm[challenger]),
                                      champion_arm: evaluate.metrics(dm.y, dm[champion_arm])}
                out["market_value"] = {n: evaluate.market_value(dm, n) for n in names}
        return out

    def save_results(self, results: dict, by_period: pd.DataFrame | None = None):
        write_json(self.dir / "results.json", {"id": self.id, "sport": self.sport, "saved_utc": now_utc(),
                                               **results})
        if by_period is not None:
            by_period.to_csv(self.dir / "by_period.csv", index=False)
        self.status("evaluated")


def set_champion(sport: str, exp_id: str, arm_name: str, reason: str):
    spec = read_json(EXPERIMENTS / exp_id / "spec.json")
    ch = read_json(CHAMPIONS, {})
    hist = ch.get("_history", [])
    hist.append({"sport": sport, "exp": exp_id, "arm": arm_name, "utc": now_utc(), "reason": reason,
                 "replaced": (ch.get(sport) or {}).get("exp")})
    ch[sport] = {"exp": exp_id, "arm_name": arm_name, "arm": spec["arms"][arm_name],
                 "arm_hash": spec["arm_hashes"][arm_name], "since_utc": now_utc(), "reason": reason}
    ch["_history"] = hist
    write_json(CHAMPIONS, ch)


def comparator(exp_id: str, sport: str) -> dict:
    """The champion arm an experiment is defined against: pinned in its spec once registered (so a re-run after a
    promotion rebuilds the same challengers), else the current champion."""
    prev = read_json(EXPERIMENTS / exp_id / "spec.json")
    if prev and prev.get("champion_from"):
        return prev["arms"]["champion"]
    return champion(sport)["arm"]
