"""The Odds API (v4) client - decimal odds. Defaults: regions=au,eu, markets=h2h (2 credits per /odds call).
Override with ODDS_REGIONS / ODDS_MARKETS in .env only when explicitly asked (e.g. au,eu,us + h2h,spreads,totals = 9).

Key:   ODDS_API_KEY in .env (never committed). The API only accepts the key as the `apiKey` query
       param; it is redacted from cache keys and from anything written to disk.
Modes (ODDS_API_MODE in .env):
  live  - call the API, cache each response (ODDS_CACHE_TTL seconds, default 300)
  cache - serve ANY cached response regardless of age; call the API only on a cache miss
  mock  - never call the API; serve data_connectors/fixtures/odds_*.json (SYNTHETIC, for plumbing tests)
Quota: each /odds call costs  len(markets) x len(regions)  credits (1 x 2 = 2 by default).
       /sports and /events are free. Remaining credits are logged from the x-requests-remaining header.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

from shared.paths import ROOT
from .http import get_json, now_utc

BASE = "https://api.the-odds-api.com/v4"
FIXTURES = Path(__file__).parent / "fixtures"

SHARP_BOOKS = ["pinnacle", "betfair_ex_au", "betfair_ex_eu"]
RETAIL_BOOKS = ["sportsbet", "tab", "ladbrokes_au", "neds", "pointsbetau", "unibet", "bet365",
                "draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers"]
EXCHANGES = {"betfair_ex_au", "betfair_ex_eu", "betfair_ex_uk", "matchbook"}


def load_env(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader (KEY=VALUE lines); does not override variables already set."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class OddsApiClient:
    def __init__(self, mode: str | None = None):
        load_env()
        self.key = os.environ.get("ODDS_API_KEY", "")
        self.mode = (mode or os.environ.get("ODDS_API_MODE", "cache")).lower()
        self.ttl = float(os.environ.get("ODDS_CACHE_TTL", "300"))
        self.regions = os.environ.get("ODDS_REGIONS", "au,eu")
        self.markets = os.environ.get("ODDS_MARKETS", "h2h")
        if self.mode in ("live", "cache") and not self.key:
            print("[odds] ODDS_API_KEY missing -> falling back to mock mode (synthetic fixtures)")
            self.mode = "mock"
        self.last_quota: dict = {}

    def _get(self, path: str, params: dict, namespace: str):
        if self.mode == "mock":
            raise RuntimeError("mock mode")
        ttl = None if self.mode == "cache" else self.ttl
        data, meta = get_json(f"{BASE}{path}", {**params, "apiKey": self.key}, namespace, ttl, redact=("apiKey",))
        if meta["headers"]:
            self.last_quota = meta["headers"]
            if not meta["from_cache"]:
                print(f"[odds] quota used={meta['headers'].get('x-requests-used')} "
                      f"remaining={meta['headers'].get('x-requests-remaining')} last_cost={meta['headers'].get('x-requests-last')}")
        return data, meta

    def sports(self, all_: bool = False) -> list[dict]:
        if self.mode == "mock":
            return json.loads((FIXTURES / "odds_sports.json").read_text())
        data, _ = self._get("/sports", {"all": str(all_).lower()}, "odds_sports")
        return data

    def events(self, sport_key: str) -> list[dict]:
        """Upcoming/live events without odds. Costs 0 credits (Odds API /events endpoint).
        TTL-cached like live data regardless of mode, so the board stays current."""
        if self.mode == "mock":
            return []
        data, meta = get_json(f"{BASE}/sports/{sport_key}/events", {"dateFormat": "iso", "apiKey": self.key},
                              f"odds_events_{sport_key}", self.ttl, redact=("apiKey",))
        if meta["headers"]:
            self.last_quota = meta["headers"]
        return data

    def active_keys(self, prefix: str) -> list[str]:
        """e.g. prefix='tennis_atp' -> currently active ATP tournament keys."""
        return [s["key"] for s in self.sports() if s["key"].startswith(prefix) and s.get("active")]

    def odds(self, sport_key: str, markets: str | None = None, regions: str | None = None,
             bookmakers: str | None = None) -> tuple[list, str]:
        """Returns (events, snapshot_utc). `bookmakers` overrides `regions` when given (API rule)."""
        if self.mode == "mock":
            f = FIXTURES / f"odds_{sport_key}.json"
            if not f.exists():
                f = FIXTURES / ("odds_basketball_nba.json" if "basketball" in sport_key else "odds_tennis_sample.json")
            events = json.loads(f.read_text())
            # Re-stamp synthetic events a few hours ahead so they can match today's real schedule.
            soon = (pd.Timestamp.now(tz="UTC") + pd.Timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
            for e in events:
                e["commence_time"] = soon
                for b in e["bookmakers"]:
                    b["last_update"] = now_utc()
                    for m in b["markets"]:
                        m["last_update"] = now_utc()
            return events, now_utc()
        params = {"markets": markets or self.markets, "oddsFormat": "decimal", "dateFormat": "iso"}
        if bookmakers:
            params["bookmakers"] = bookmakers
        else:
            params["regions"] = regions or self.regions
        data, meta = self._get(f"/sports/{sport_key}/odds", params, f"odds_{sport_key}")
        return data, meta["fetched_utc"]


def to_long(events: list, snapshot_utc: str, sport_key: str | None = None) -> pd.DataFrame:
    """Flatten to one row per (event, bookmaker, market, outcome)."""
    rows = []
    for e in events:
        for b in e.get("bookmakers", []):
            for m in b.get("markets", []):
                for o in m.get("outcomes", []):
                    rows.append({
                        "sport_key": sport_key or e.get("sport_key"), "event_id": e["id"],
                        "commence_time": e["commence_time"], "home_team": e.get("home_team"),
                        "away_team": e.get("away_team"), "book": b["key"], "book_title": b.get("title"),
                        "book_last_update": m.get("last_update") or b.get("last_update"),
                        "market": m["key"], "outcome": o["name"], "point": o.get("point"),
                        "price": float(o["price"]), "snapshot_utc": snapshot_utc,
                        "is_sharp": b["key"] in SHARP_BOOKS, "is_exchange": b["key"] in EXCHANGES,
                    })
    df = pd.DataFrame(rows)
    if not df.empty:
        df["synthetic"] = [str(e).startswith("SYNTHETIC") for e in df.event_id]
    return df
