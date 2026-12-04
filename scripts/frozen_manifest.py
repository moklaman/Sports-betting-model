"""Hash manifest of the FROZEN production files (CLAUDE.md "Frozen production").

tests/test_frozen.py fails when any of these files differs from config/frozen_manifest.json, so no agent can change
model logic, weights, gates or staking without it showing up as a failing test. Agent instructions alone cannot
prevent edits (agents with Bash can write any file); this makes an edit detectable and forces an explicit step.

  python -m scripts.frozen_manifest              # check (exit 1 on drift)
  python -m scripts.frozen_manifest --write --reason "user approved <change> on <date>"   # ONLY with user approval
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone

from shared.paths import ROOT

MANIFEST = ROOT / "config" / "frozen_manifest.json"
FROZEN = [
    "markets/edge.py", "markets/devig.py", "markets/staking.py", "markets/residual.py",
    "audit/gates.py", "config/staking.json",
    "shared/recency.py", "shared/backtest.py",
    "nba/predict.py", "nba/features.py", "nba/availability.py", "nba/roster.py", "nba/backtest.py",
    "tennis/predict.py", "tennis/features.py", "tennis/markov.py", "tennis/fitness.py", "tennis/backtest.py",
]


def digest(rel: str) -> str:
    """sha256 of the file with line endings normalised (a Windows checkout must not look like an edit)."""
    data = (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def drift() -> list[str]:
    m = json.loads(MANIFEST.read_text())["files"]
    out = [f"{f}: not in manifest" for f in FROZEN if f not in m]
    out += [f"{f}: changed" for f in FROZEN if f in m and digest(f) != m[f]]
    out += [f"{f}: in manifest but not frozen list" for f in m if f not in FROZEN]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--reason")
    a = ap.parse_args()
    if a.write:
        if not a.reason:
            sys.exit("--write needs --reason (record the user's approval)")
        prev = json.loads(MANIFEST.read_text()).get("history", []) if MANIFEST.exists() else []
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        MANIFEST.write_text(json.dumps({"_README": __doc__.strip().splitlines()[0],
                                        "files": {f: digest(f) for f in FROZEN},
                                        "history": prev + [{"utc": stamp, "reason": a.reason}]}, indent=2) + "\n")
        print(f"wrote {MANIFEST}")
        return
    d = drift()
    print("\n".join(d) if d else "frozen files unchanged")
    sys.exit(1 if d else 0)


if __name__ == "__main__":
    main()
