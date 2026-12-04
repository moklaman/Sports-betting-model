"""E009 (NBA): pre-game player availability from play-by-play participation (roadmap N4).

Weakness: no historical injury data exists (data/external/availability is empty), and the model trails the untimed
close by ~0.025 log loss. Books price injuries; Elo only learns about an absence after games are lost.
Proxy (knowable before tip): for each team, the rolling Game Score of its top-8 recent rotation players versus the
same sum over those who actually appeared in the team's last game(s). A star who missed the last game is likely out.
Builder research.lib.xbuild:nba_avail (one chronological pass; season start and game-type switches get 0).
Arms (k = 2, pre-registered): miss1 = absent from the last game; miss2 = absent from both of the last two games.
Each adds one input (avail_loss_diff): adds complexity.
Diagnostic seen before the run (all seasons 2020-26, sanity check only, not used to pick an arm): correlation of
avail_loss_diff with the Elo residual 0.08 (miss1) / 0.07 (miss2).
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E009_nba_availability"

if __name__ == "__main__":
    base = comparator(EXP, "nba")
    feats = base["model"]["features"] + ["avail_loss_diff"]
    ch = {f"miss{m}": {**base, "builder": "research.lib.xbuild:nba_avail", "params": {"miss_games": m},
                       "model": {**base["model"], "features": feats}} for m in (1, 2)}
    r = run_cycle(EXP, "nba", "A pre-game availability proxy from play-by-play participation (top-8 rotation strength "
                  "lost to players absent from recent games) improves the NBA model", ch, adds_complexity=True)
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
