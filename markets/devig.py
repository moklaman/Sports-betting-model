"""Remove bookmaker margin (vig/overround) from a set of mutually exclusive decimal prices.

All functions take decimal odds for ONE complete market (both sides of a moneyline, Over+Under at the
same point, etc.) and return fair probabilities summing to 1.

  multiplicative : p_i = (1/o_i) / sum(1/o)                       - proportional, simplest
  additive       : p_i = 1/o_i - (overround / n)                   - can go negative for longshots
  power          : p_i = (1/o_i)^k, k solved so sum = 1             - shades longshots more
  shin           : Shin (1993) insider-trading model, z solved so sum = 1
                   - best-supported for favourite-longshot bias in win markets; default for h2h
"""
from __future__ import annotations

import math
from typing import Sequence


def _implied(odds: Sequence[float]) -> list[float]:
    if any(o is None or o <= 1.0 for o in odds):
        raise ValueError(f"Decimal odds must be > 1: {odds}")
    return [1.0 / o for o in odds]


def overround(odds: Sequence[float]) -> float:
    return sum(_implied(odds)) - 1.0


def multiplicative(odds: Sequence[float]) -> list[float]:
    pi = _implied(odds)
    s = sum(pi)
    return [p / s for p in pi]


def additive(odds: Sequence[float]) -> list[float]:
    pi = _implied(odds)
    adj = (sum(pi) - 1) / len(pi)
    return [max(p - adj, 1e-9) for p in pi]


def _bisect(f, lo, hi, tol=1e-12, it=200):
    flo = f(lo)
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if abs(fm) < tol:
            return mid
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def power(odds: Sequence[float]) -> list[float]:
    pi = _implied(odds)
    if abs(sum(pi) - 1) < 1e-12:
        return pi
    k = _bisect(lambda k: sum(p ** k for p in pi) - 1, 0.5, 3.0)
    return [p ** k for p in pi]


def shin(odds: Sequence[float]) -> list[float]:
    pi = _implied(odds)
    big_pi = sum(pi)
    if big_pi <= 1.0:          # no margin (or arbitrage) -> nothing to remove
        return [p / big_pi for p in pi]

    def probs(z):
        return [(math.sqrt(z * z + 4 * (1 - z) * p * p / big_pi) - z) / (2 * (1 - z)) for p in pi]

    z = _bisect(lambda z: sum(probs(z)) - 1, 0.0, 0.4)
    out = probs(z)
    s = sum(out)
    return [p / s for p in out]


METHODS = {"multiplicative": multiplicative, "additive": additive, "power": power, "shin": shin}


def devig(odds: Sequence[float], method: str = "shin") -> list[float]:
    return METHODS[method](odds)
