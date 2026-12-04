"""E016 (NBA, analysis, no promotion): does the model add information to the OPENING line but not the close?

Evidence class: HIST-untimed. ESPN's "open" and "close" have no observation times, so this is a hypothesis
generator for prospective tests only, never CLV or ROI evidence. Walk-forward stacking (PROTOCOL §4), on development
rows with both prices, for the production replica (E000) and the availability champion (E009):
  base  y ~ logit(p_mkt_open)          stack  y ~ logit(p_mkt_open) + logit(p_model)
and the same against the close. Also reported: market open vs close log loss, and whether the model predicts the
open -> close move (correlation of logit(p_model) − logit(open) with logit(close) − logit(open)).
"""
import numpy as np
import pandas as pd

from research.lib import evaluate, frames, run
from research.lib.common import EXPERIMENTS, read_json, write_json


def main():
    out = {}
    f = frames.get("nba")[["rid", "p_mkt_open", "p_mkt_close", "n_books_open", "n_books_close"]]
    for exp, arm in (("E000_nba", "champion"), ("E009_nba_availability", "miss1")):
        h = read_json(EXPERIMENTS / exp / "spec.json")["arm_hashes"][arm]
        p, _ = run.saved("arms", h)
        d = p.merge(f, on="rid").dropna(subset=["p_mkt_open", "p_mkt_close"])
        r = {"n": len(d), "market_open_ll": float(evaluate.ll_vec(d.y, d.p_mkt_open).mean()),
             "market_close_ll": float(evaluate.ll_vec(d.y, d.p_mkt_close).mean()),
             "model_ll": float(evaluate.ll_vec(d.y, d.p).mean())}
        for col in ("p_mkt_open", "p_mkt_close"):
            mv = evaluate.market_value(d.rename(columns={"p": "model"}), "model", mkt_col=col)
            r[f"stack_vs_{col}"] = {"n": mv["n"], "d_logloss": mv["d_logloss"], "ci": mv["d_logloss_ci"],
                                    "w_model_last": mv["model_weight_last"]}
        lo, lc, lm = (evaluate.logit(d[c]) for c in ("p_mkt_open", "p_mkt_close", "p"))
        r["corr_model_minus_open_vs_move"] = float(np.corrcoef(lm - lo, lc - lo)[0, 1])
        for era, m in (("multi_book_open", d.n_books_open > 1), ("single_book_open", d.n_books_open <= 1)):
            r[f"corr_move_{era}"] = float(np.corrcoef((lm - lo)[m], (lc - lo)[m])[0, 1]) if m.sum() > 50 else None
            r[f"n_{era}"] = int(m.sum())
        out[f"{exp}/{arm}"] = r
    write_json(EXPERIMENTS / "E016_nba_open_vs_close" / "results.json",
               {"id": "E016_nba_open_vs_close", "type": "analysis", "evidence": "HIST-untimed", **out})
    for k, r in out.items():
        print(k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in r.items() if not isinstance(b, dict)})
        for a, b in r.items():
            if isinstance(b, dict):
                print("  ", a, b["n"], round(b["d_logloss"], 5), [round(x, 5) for x in b["ci"]], round(b["w_model_last"], 3))


if __name__ == "__main__":
    main()
