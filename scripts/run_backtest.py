"""Run every out-of-sample backtest:  python -m scripts.run_backtest [--rebuild]"""
import argparse

from nba.backtest import run as nba_run
from tennis.backtest import run as tennis_run

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", choices=["nba", "tennis", "all"], default="all")
    ap.add_argument("--rebuild", action="store_true")
    a = ap.parse_args()
    if a.sport in ("tennis", "all"):
        tennis_run("atp", [2022, 2023, 2024, 2025, 2026], 2010, a.rebuild)
        tennis_run("wta", [2024, 2025, 2026], 2022, a.rebuild)
    if a.sport in ("nba", "all"):
        nba_run([2023, 2024, 2025, 2026], 2021, a.rebuild)
