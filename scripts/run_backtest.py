"""Run every out-of-sample backtest:  python -m scripts.run_backtest [--rebuild] [--out DIR]

Reports go to reports/<sport>/latest.md (owner: modeler). Other agents re-scoring a model (auditor) pass
`--out reports/audit/backtest` so they never overwrite the owner's file, and never pass --rebuild (it rewrites the
processed feature datasets, which only data-scout/modeler own).
"""
import argparse
import os

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", choices=["nba", "tennis", "all"], default="all")
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--out", help="write reports under DIR/<sport>/ instead of reports/<sport>/")
    a = ap.parse_args()
    if a.out:
        os.environ["BACKTEST_REPORT_DIR"] = a.out
    from nba.backtest import run as nba_run
    from tennis.backtest import run as tennis_run
    if a.sport in ("tennis", "all"):
        tennis_run("atp", [2022, 2023, 2024, 2025, 2026], 2010, a.rebuild)
        tennis_run("wta", [2024, 2025, 2026], 2022, a.rebuild)
    if a.sport in ("nba", "all"):
        nba_run([2023, 2024, 2025, 2026], 2021, a.rebuild)
