"""S2 holdout reads (one per new candidate). Pre-registered primaries are in the read() calls."""
from research.lib import holdout
from research.lib.common import EXPERIMENTS, read_json


def arm(exp, name):
    return read_json(EXPERIMENTS / exp / "spec.json")["arms"][name]


def main():
    out = {
        "atp": holdout.read("atp", "E020_atp_newcomer.welo_new150", arm("E020_atp_newcomer", "welo_new150"),
                            arm("E000_atp", "champion"),
                            "paired dlogloss vs production replica on all 2026 eval rows (ESPN regime); consistent if "
                            "< 0, confirmed if CI95 upper < 0"),
        "wta": holdout.read("wta", "E018_wta_newcomer_rating.delta150", arm("E018_wta_newcomer_rating", "delta150"),
                            arm("E000_wta", "champion"),
                            "paired dlogloss vs production replica on all 2026 eval rows; consistent if < 0, "
                            "confirmed if CI95 upper < 0"),
    }
    for s, r in out.items():
        d = r["all_2026"]
        print(s, d["n"], d["months"], round(d["d_logloss"], 5), [round(x, 5) for x in d["d_logloss_ci"]],
              "months better", round(d["share_periods_better"], 2), "brier", round(d["d_brier"], 5),
              "slope cand/ref", round(d["a"]["cal_slope"], 3), round(d["b"]["cal_slope"], 3))
        m = r.get("market_rows")
        if m:
            print("  market rows", m["n"], {k: round(m[k]["logloss"], 4) for k in ("market", "candidate", "reference")})


if __name__ == "__main__":
    main()
