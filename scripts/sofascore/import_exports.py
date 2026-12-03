"""Validate + import SofaScore Scraper exports into data/historical.db (sofascore_* tables) and write the coverage
report reports/sofascore_coverage.md. --dry-run validates and reports without writing to the database.

  python -m scripts.sofascore.import_exports --odds exports/odds_X.jsonl --events exports/events_X.jsonl [--dry-run]
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

from data_connectors.sofascore.importer import import_exports
from shared.paths import REPORTS, ensure


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--odds", required=True)
    ap.add_argument("--events", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    r = import_exports(a.odds, a.events, dry_run=a.dry_run)
    chk = pd.DataFrame(r["checks"])
    lines = [f"# SofaScore export coverage\n", f"Odds: `{a.odds}`  \nEvents: `{a.events}`  \n"
             f"Mode: {'dry run (nothing written)' if a.dry_run else 'imported'}\n", "## Validation\n",
             chk.to_markdown(index=False), ""]
    if r["passed"]:
        lines += ["## Price classes\n", pd.Series(r["price_types"]).rename("rows").to_markdown(), "",
                  "## Coverage by sport / season / bookmaker / price class\n",
                  r["coverage"].to_markdown(index=False), ""]
        if not a.dry_run:
            lines.append(f"Inserted: {r['events_inserted']:,} events, {r['odds_inserted']:,} odds rows "
                         f"(INSERT OR IGNORE: existing rows untouched)\n")
    else:
        lines.append("**Validation FAILED - nothing imported.**\n")
    out = ensure(REPORTS) / "sofascore_coverage.md"
    out.write_text("\n".join(lines))
    print(chk.to_string(index=False))
    print(f"[sofascore] report -> {out}")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
