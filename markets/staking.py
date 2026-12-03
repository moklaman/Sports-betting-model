"""Bankroll + unit sizing.  Quarter-Kelly fraction -> recommended units and dollar stake.

    units = floor_to_step( kelly_fraction * 100 / UNIT_SIZE_PCT )   capped at MAX_UNITS
    WARN  -> units * min(warn scale of each WARN reason), re-rounded down;  BLOCK -> 0
    stake_$ = units * BANKROLL * UNIT_SIZE_PCT / 100

Config: config/staking.json; .env overrides BANKROLL, UNIT_SIZE_PCT, MAX_UNITS.
Default 1u = 1% of bankroll, max 2.00u. kelly_stake from markets/edge.py is already 1/4-Kelly, capped at 2%.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field

import pandas as pd

from shared.paths import ROOT


@dataclass
class StakingConfig:
    bankroll: float = 1000.0
    unit_size_pct: float = 1.0
    max_units: float = 2.0
    unit_step: float = 0.25
    min_units: float = 0.25
    default_warn_scale: float = 0.5
    warn_scale: dict = field(default_factory=dict)

    @property
    def unit_dollars(self) -> float:
        return self.bankroll * self.unit_size_pct / 100


def load_config(path=ROOT / "config" / "staking.json") -> StakingConfig:
    from data_connectors.odds_api_client import load_env
    load_env()
    raw = json.loads(path.read_text()) if path.exists() else {}
    raw = {k: v for k, v in raw.items() if not k.startswith("_")}
    cfg = StakingConfig(**raw)
    for env, attr in (("BANKROLL", "bankroll"), ("UNIT_SIZE_PCT", "unit_size_pct"), ("MAX_UNITS", "max_units")):
        if os.environ.get(env, "").strip():
            setattr(cfg, attr, float(os.environ[env]))
    return cfg


def _floor_step(x: float, step: float) -> float:
    return math.floor(x / step + 1e-9) * step


def warn_multiplier(reasons: str, cfg: StakingConfig) -> float:
    if not reasons:
        return 1.0
    mult = 1.0
    for reason in str(reasons).split(";"):
        r = reason.strip().lower()
        if not r:
            continue
        hits = [v for k, v in cfg.warn_scale.items() if k in r]
        mult = min(mult, min(hits) if hits else cfg.default_warn_scale)
    return mult


def units_for(kelly_fraction: float, audit: str = "PASS", reasons: str = "",
              cfg: StakingConfig | None = None) -> tuple[float, float, float]:
    """Returns (units, stake_dollars, warn_multiplier)."""
    cfg = cfg or load_config()
    if audit == "BLOCK" or not kelly_fraction or kelly_fraction != kelly_fraction or kelly_fraction <= 0:
        return 0.0, 0.0, 0.0 if audit == "BLOCK" else 1.0
    raw = min(kelly_fraction * 100 / cfg.unit_size_pct, cfg.max_units)
    mult = warn_multiplier(reasons, cfg) if audit == "WARN" else 1.0
    u = _floor_step(raw * mult, cfg.unit_step)
    if u < cfg.min_units:
        u = 0.0
    return u, round(u * cfg.unit_dollars, 2), mult


def apply(edges: pd.DataFrame, cfg: StakingConfig | None = None) -> pd.DataFrame:
    """Adds units, units_str, stake_dollars, warn_mult. Unflagged edges get 0u."""
    if edges.empty:
        return edges
    cfg = cfg or load_config()
    out = edges.copy()
    res = [units_for(k if f else 0.0, a, r, cfg) for k, f, a, r in
           zip(out.kelly_stake, out.get("flag_ev", True), out.get("audit", "PASS"), out.get("audit_reasons", ""))]
    out["units"] = [r[0] for r in res]
    out["stake_dollars"] = [r[1] for r in res]
    out["warn_mult"] = [r[2] for r in res]
    out["units_str"] = [f"{u:.2f}u" for u in out.units]
    return out
