"""S3 holdout read: the E009 availability champion with the ESPN box path (E022 accepted it on pre-registered
agreement criteria; development predictions are identical to E009 by construction). One read, primary logged first."""
import copy

from research.lib import holdout
from research.lib.common import EXPERIMENTS, read_json


def arm(exp, name):
    return read_json(EXPERIMENTS / exp / "spec.json")["arms"][name]


def espn_only(j, f):
    src = f.set_index("rid").source
    return j.rid.map(src).eq("espn")


def main():
    cand = copy.deepcopy(arm("E009_nba_availability", "miss1"))
    cand["params"] = {**cand.get("params", {}), "source": "ext"}
    r = holdout.read("nba", "E022_nba_espn_box_path.miss1_ext", cand, arm("E000_nba", "champion"),
                     "paired dlogloss vs production replica on 2026 games WITHOUT play-by-play (ESPN box only: "
                     "May-Jun 2026 playoffs + 2026-27); consistent if < 0, confirmed if CI95 upper < 0",
                     segments={"espn_only": espn_only})
    for k in ("espn_only", "all_2026"):
        d = r[k]
        print(k, d["n"], d["months"], round(d["d_logloss"], 5), [round(x, 5) for x in d["d_logloss_ci"]],
              "months better", round(d["share_periods_better"], 2), "brier", round(d["d_brier"], 5))
    m = r.get("market_rows")
    if m:
        print("market rows", m["n"], {k: round(m[k]["logloss"], 4) for k in ("market", "candidate", "reference")})


if __name__ == "__main__":
    main()
