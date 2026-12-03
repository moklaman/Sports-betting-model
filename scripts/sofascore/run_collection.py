"""Run a SMALL, conservative SofaScore Scraper collection, then export odds + events for the importer.

The scraper is a separate tool (its own checkout + virtualenv; set SSC to its `ssc` binary). This wrapper:
  1. `ssc doctor --live`             one request; stops if SofaScore refuses (no retries, no breaker override)
  2. `ssc fetch tournament ID --season S --dry-run`   prints the request cost; nothing is sent
  3. with --go: the same fetch for real at rate 1/s, circuit breaker on; exit code 4 (blocked) stops everything
  4. `ssc export --dataset odds|events --format jsonl` -> data_connectors/sofascore/exports/
Then: python -m scripts.sofascore.import_exports --odds ... --events ... --dry-run

  SSC=/path/to/.venv/bin/ssc python -m scripts.sofascore.run_collection --tournament 132 --season <id> [--go]
  SSC=... python -m scripts.sofascore.run_collection --event <id> <id> ... [--go]     (a few matches only)
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime, timezone

from shared.paths import DATA, ROOT

CONFIG = ROOT / "data_connectors" / "sofascore" / "config" / "sofascore.toml"
EXPORTS = ROOT / "data_connectors" / "sofascore" / "exports"
STORE = DATA / "sofascore_store"     # the scraper's own data folder (gitignored under data/)
EXIT = {0: "ok", 1: "error", 2: "config error", 3: "partial", 4: "BLOCKED by SofaScore (circuit breaker)",
        5: "storage error", 6: "data folder locked"}


def ssc(*args: str) -> int:
    exe = os.environ.get("SSC", "ssc")
    cmd = [exe, "--config", str(CONFIG), "--data-dir", str(STORE), "--rate", "1", *args]
    print("[sofascore] $", " ".join(cmd[1:]), flush=True)
    rc = subprocess.call(cmd)
    print(f"[sofascore] exit {rc}: {EXIT.get(rc, '?')}", flush=True)
    return rc


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--tournament", type=int)
    g.add_argument("--event", type=int, nargs="+")
    ap.add_argument("--season", type=int, action="append", default=[])
    ap.add_argument("--go", action="store_true", help="actually send requests (default: dry run only)")
    a = ap.parse_args()
    if ssc("doctor", "--live") != 0:
        print("[sofascore] live check failed (SofaScore refused or the setup is incomplete): STOP, nothing collected")
        return 4
    fetch = ["fetch", "tournament", str(a.tournament), *sum((["--season", str(s)] for s in a.season), [])] \
        if a.tournament else ["fetch", "event", *map(str, a.event)]
    if ssc(*fetch, "--dry-run") != 0 or not a.go:
        return 0
    rc = ssc(*fetch)
    if rc == 4:
        print("[sofascore] SofaScore is blocking: STOP. Do not retry with --ignore-breaker or a higher rate.")
        return 4
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    EXPORTS.mkdir(parents=True, exist_ok=True)
    for ds in ("odds", "events"):
        ssc("export", "--dataset", ds, "--format", "jsonl", "--out", str(EXPORTS / f"{ds}_{stamp}.jsonl"))
    print(f"[sofascore] next: python -m scripts.sofascore.import_exports --odds {EXPORTS}/odds_{stamp}.jsonl "
          f"--events {EXPORTS}/events_{stamp}.jsonl --dry-run")
    return rc


if __name__ == "__main__":
    sys.exit(main())
