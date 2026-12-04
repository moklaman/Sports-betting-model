"""S1 holdout reads (one per promoted candidate). Pre-registered primaries are in the read() calls below."""
import json

from research.lib import holdout
from research.lib.common import EXPERIMENTS, read_json
from research.lib.nba_players import player_games


def arm(exp, name):
    return read_json(EXPERIMENTS / exp / "spec.json")["arms"][name]


def main():
    out = {}
    gids = set(player_games().gid)
    pbp = {"pbp_covered": lambda j, f: j.rid.isin(set(f[f.game_id.isin(gids)].rid))}
    out["nba"] = holdout.read("nba", "E009_nba_availability.miss1", arm("E009_nba_availability", "miss1"),
                              arm("E000_nba", "champion"),
                              "paired dlogloss vs production replica on 2026 games with play-by-play participation "
                              "(Jan-Jun 2026); consistent if < 0, confirmed if CI95 upper < 0", pbp)
    out["wta"] = holdout.read("wta", "E003_wta_welo.welo_replace", arm("E003_wta_welo", "welo_replace"),
                              arm("E000_wta", "champion"),
                              "paired dlogloss vs production replica on all 2026 eval rows; consistent if < 0, "
                              "confirmed if CI95 upper < 0")
    for s, r in out.items():
        for k in ("all_2026", "pbp_covered"):
            if k in r:
                d = r[k]
                print(s, k, d["n"], d["months"], round(d["d_logloss"], 5), [round(x, 5) for x in d["d_logloss_ci"]],
                      "months better", round(d["share_periods_better"], 2), "brier", round(d["d_brier"], 5))
        if "market_rows" in r:
            m = r["market_rows"]
            print("  market rows", m["n"], {k: round(m[k]["logloss"], 4) for k in ("market", "candidate", "reference")})


if __name__ == "__main__":
    main()
