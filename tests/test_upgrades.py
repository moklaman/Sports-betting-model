from datetime import datetime, timezone

import numpy as np
import pandas as pd

from data_connectors import slate
from data_connectors.espn_client import parse_nba_injuries
from data_connectors.tennis_data_odds import our_keys, td_key
from markets import residual
from tennis import fitness


def test_board_dates_cover_et_and_aedt():
    now = datetime(2026, 12, 3, 21, 0, tzinfo=timezone.utc)        # 16:00 ET Dec 3 = 08:00 AEDT Dec 4
    ds = [d.isoformat() for d in slate.board_dates(now)]
    assert "2026-12-03" in ds and "2026-12-04" in ds
    m = slate.in_board_window(["2026-12-04T03:00:00Z", "2026-12-05T00:00:00Z", "2026-12-02T23:00:00Z"], now)
    assert m.tolist() == [True, False, False]   # late US tip kept; tomorrow ET (= Sat AEDT) dropped
    early = datetime(2026, 12, 4, 7, 30, tzinfo=timezone.utc)        # 02:30 ET: previous ET date still queried
    assert "2026-12-03" in [d.isoformat() for d in slate.board_dates(early)]


def test_residual_collapses_to_market_without_signal_and_finds_signal():
    rng = np.random.default_rng(0)
    n = 6000
    pm = rng.uniform(0.15, 0.85, n)
    x_noise = rng.normal(size=(n, 2))
    y = (rng.uniform(size=n) < pm).astype(float)
    m = residual.fit(x_noise, pm, y, ["a", "b"], l2=20)
    assert abs(m.b_mkt - 1) < 0.1 and np.all(np.abs(m.beta) < 0.08)
    sig = rng.normal(size=n)
    p_true = residual.sigmoid(residual.logit(pm) + 0.5 * sig)
    y2 = (rng.uniform(size=n) < p_true).astype(float)
    m2 = residual.fit(np.column_stack([sig, x_noise[:, 0]]), pm, y2, ["sig", "noise"], l2=20)
    assert m2.beta[0] > 0.35 and abs(m2.beta[1]) < 0.08


def test_tennis_data_name_keys():
    assert td_key("Auger-Aliassime F.") & our_keys("felix auger aliassime")
    assert td_key("De Minaur A.") & our_keys("alex de minaur")
    assert td_key("Zhang S.") & our_keys("zhang shuai")
    assert not (td_key("Sinner J.") & our_keys("jack draper"))


def test_fitness_layoff_and_retirement_penalties():
    sch = pd.DataFrame({"p_model": [0.6, 0.6], "p1_name": ["A", "A"], "p2_name": ["B", "B"],
                        "p1_days_since": [70, 3], "p2_days_since": [5, 4],
                        "p1_retired_recent": [0, 0], "p2_retired_recent": [0, 1]})
    out = fitness.apply(sch)
    assert out.p_model[0] < 0.6 and "layoff" in out.fitness_note[0]
    assert out.p_model[1] > 0.6 and "retired" in out.fitness_note[1]


def test_injury_parser_uses_athlete_id_not_injury_id():
    raw = {"injuries": [{"displayName": "Utah Jazz", "injuries": [{
        "id": "539622", "status": "Out", "date": "2026-12-03T15:00Z",
        "athlete": {"displayName": "X Y", "team": {"abbreviation": "UTAH"},
                    "links": [{"href": "https://www.espn.com/nba/player/_/id/4873201/x-y"}]}}]}]}
    df = parse_nba_injuries(raw, "2026-12-03T20:00:00Z")
    assert df.athlete_id[0] == "4873201" and df.injury_id[0] == "539622" and df.team[0] == "UTA"
