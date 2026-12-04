"""E025 (WTA): learn the fitness layer inside the model (roadmap W10, from E024).

E024 found the live fitness heuristic improves WTA log loss (−0.0013, CI95 [−0.0018, −0.0008]) and a learned layer
points the same way (retirement −0.37 logit, stronger shrink after a layoff). The hypothesis was suggested by
development data, so the holdout is the real test of it.
Arms (k = 2, pre-registered), on the E018 champion (WElo + newcomer δ150):
  retired   + retired_diff
  fitness   + retired_diff + lwelo_x_layoff (logit(p_welo) × either player > 21 days without a match)
Both add parameters (parsimony applies). Descriptive: each arm against the champion + the fixed live heuristic.
"""
import pandas as pd

from research.lib import evaluate
from research.lib.common import EXPERIMENTS, write_json
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator
from research.lib import frames, run
from tennis import fitness

EXP = "E025_wta_fitness_features"

if __name__ == "__main__":
    base = comparator(EXP, "wta")
    b = {**base, "builder": "research.lib.xbuild:tennis_welo_fit"}
    feats = base["model"]["features"]
    ch = {"retired": {**b, "model": {**base["model"], "features": feats + ["retired_diff"]}},
          "fitness": {**b, "model": {**base["model"], "features": feats + ["retired_diff", "lwelo_x_layoff"]}}}
    r = run_cycle(EXP, "wta", "Learning the fitness layer (recent retirement; confidence after a layoff) inside the "
                  "WTA model improves on the champion", ch, adds_complexity=True)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
    # descriptive: champion + live heuristic (what production effectively applies) vs each arm
    from research.lib.experiment import Experiment
    from research.lib.common import read_json
    spec = read_json(EXPERIMENTS / EXP / "spec.json")
    f = frames.get("wta")[["rid", "p1_name", "p2_name", "p1_days_since", "p2_days_since", "p1_retired_recent",
                           "p2_retired_recent"]]
    champ, _ = run.saved("arms", spec["arm_hashes"]["champion"])
    j = champ.merge(f, on="rid")
    j["champ_heur"] = fitness.apply(j.rename(columns={"p": "p_model"})).p_model.values
    desc = {}
    for a in ch:
        pa, _ = run.saved("arms", spec["arm_hashes"][a])
        jj = j.merge(pa[["rid", "p"]].rename(columns={"p": a}), on="rid")
        desc[a] = evaluate.paired(jj, a, "champ_heur")
        print(a, "vs champion+heuristic", round(desc[a]["d_logloss"], 5), [round(x, 5) for x in desc[a]["d_logloss_ci"]])
    res = read_json(EXPERIMENTS / EXP / "results.json")
    res["descriptive_vs_champion_plus_heuristic"] = desc
    write_json(EXPERIMENTS / EXP / "results.json", res)
