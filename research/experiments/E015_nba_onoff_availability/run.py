"""E015 (NBA): availability valued by on/off impact from substitution stints (roadmap N6b).

E009's availability input values absent players by box-score Game Score, which ignores defence and lineup context.
New derived table research.lib.nba_players.player_stints (minutes and on-court plus-minus per player-game, rebuilt
from substitutions; median team total 240 player-minutes, plus-minus sums to 5 × margin in 94% of games).
Value = shrunk on/off net per 48 × minutes share (decay 0.97/game, prior 10 games of minutes; fixed before any run).
Arms (k = 2, pre-registered): onoff (replaces avail_loss_diff with avail_onoff_diff; parameter-neutral),
combo (adds avail_onoff_diff; +1 parameter). Dev correlation of the two inputs: 0.55.
"""
from research.lib.cycle import run_cycle
from research.lib.experiment import comparator

EXP = "E015_nba_onoff_availability"

if __name__ == "__main__":
    base = comparator(EXP, "nba")
    f = base["model"]["features"]
    b2 = {**base, "builder": "research.lib.xbuild:nba_avail2"}
    ch = {"onoff": {**b2, "model": {**base["model"], "features": [x if x != "avail_loss_diff" else "avail_onoff_diff"
                                                                  for x in f]}},
          "combo": {**b2, "model": {**base["model"], "features": f + ["avail_onoff_diff"]}}}
    r = run_cycle(EXP, "nba", "Availability valued by on/off impact from substitution stints beats (or adds to) the "
                  "Game Score version", ch, adds_complexity={"onoff": False, "combo": True})
    print(r["per_year"].to_string(index=False))
    d = r["best"]["dev"]
    print(r["best"]["pair"], d["d_logloss"], d["d_logloss_ci"], d["share_periods_better"], r["audit"], r["decision"])
