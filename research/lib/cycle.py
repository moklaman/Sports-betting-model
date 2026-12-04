"""One research cycle: champion vs pre-registered challengers -> audit -> promotion decision -> register entry.

The champion arm comes from research/champions.json. Among k challenger configurations the best by pooled dev
Δlogloss is the candidate; its CI uses the Bonferroni level 1 − 0.05/k (PROTOCOL §5.6)."""
from __future__ import annotations

import pandas as pd

from . import audit as auditor
from . import evaluate, registry
from .experiment import Experiment, champion, set_champion


def run_cycle(exp_id: str, sport: str, hypothesis: str, challengers: dict, adds_complexity,
              notes: str = "", promote: bool = True, prefix: bool = True, declared_row_change: str | None = None,
              ) -> dict:
    from .common import EXPERIMENTS, read_json
    prev = read_json(EXPERIMENTS / exp_id / "spec.json")
    if prev and prev.get("champion_from"):
        # re-run / resume: keep the comparator pinned at registration, never the champion promoted since
        ch = {"exp": prev["champion_from"], "arm": prev["arms"]["champion"]}
    else:
        ch = champion(sport)
    if ch is None:
        raise RuntimeError(f"no champion for {sport}")
    arms = {"champion": ch["arm"], **challengers}
    # adds_complexity: bool for all challengers, or {arm: bool}
    cx = adds_complexity if isinstance(adds_complexity, dict) else {k: bool(adds_complexity) for k in challengers}
    e = Experiment(exp_id, sport, hypothesis, arms, k_configs=len(challengers), adds_complexity=cx, notes=notes)
    e.spec["champion_from"] = ch["exp"]
    if declared_row_change:
        e.spec["declared_row_change"] = declared_row_change
    from .common import write_json
    write_json(e.dir / "spec.json", e.spec)
    e.run_all()
    comps = [e.compare(c, "champion") for c in challengers]
    best = min(comps, key=lambda c: c["dev"]["d_logloss"])
    d = e.joined(list(arms))
    per = d.groupby("year").apply(lambda g: pd.Series({n: evaluate.ll_vec(g.y, g[n]).mean() for n in arms}
                                                      | {"n": len(g)}), include_groups=False).reset_index()
    e.save_results({"comparisons": comps, "best": best["pair"][0]}, per)
    a = auditor.audit(exp_id, prefix=prefix)
    dec = evaluate.promotion(best["dev"], cx[best["pair"][0]], a["verdict"])
    # PROTOCOL §5.5: if a parameter-neutral arm also passes and the complex best beats it by < 0.0005, keep the simpler
    note = None
    if dec["promote"] and cx[best["pair"][0]]:
        for c in sorted(comps, key=lambda c: c["dev"]["d_logloss"]):
            n = c["pair"][0]
            if cx[n] or n == best["pair"][0]:
                continue
            dn = evaluate.promotion(c["dev"], False, a["verdict"])
            if dn["promote"] and c["dev"]["d_logloss"] - best["dev"]["d_logloss"] < 0.0005:
                note = (f"parsimony: {best['pair'][0]} beats parameter-neutral {n} by only "
                        f"{c['dev']['d_logloss'] - best['dev']['d_logloss']:.5f} (< 0.0005); {n} promoted")
                best, dec = c, dn
            break
    e.save_results({"comparisons": comps, "best": best["pair"][0], "audit_verdict": a["verdict"], "decision": dec,
                    "parsimony_note": note}, per)
    outcome = "PROMOTED" if dec["promote"] else "REJECTED"
    if dec["promote"] and promote:
        set_champion(sport, exp_id, best["pair"][0], f"{exp_id}: dev Δlogloss {best['dev']['d_logloss']:+.5f}")
    e.status("done", outcome=outcome)
    registry.record(e.spec, best, a["verdict"], dec, outcome)
    return {"best": best, "audit": a["verdict"], "decision": dec, "per_year": per}
