import pytest

from tennis.markov import game, match_distribution, match_prob, p_game_handicap, p_total_over


def test_game_symmetry():
    assert game(0.5) == pytest.approx(0.5)


def test_distribution_matches_closed_form():
    for bo in (3, 5):
        d = match_distribution(0.66, 0.62, bo)
        assert d["p_win"] == pytest.approx(match_prob(0.66, 0.62, bo), abs=1e-9)
        assert sum(d["total_games"].values()) == pytest.approx(1.0)


def test_handicap_and_totals_are_consistent():
    d = match_distribution(0.65, 0.65, 3)
    # symmetric players: P(A covers +0.5 games) = P(margin >= 0) = 1 - P(B wins by 1+) -> > 0.5
    assert p_game_handicap(d, 0.5) == pytest.approx(sum(v for k, v in d["game_margin"].items() if k >= 0))
    assert p_game_handicap(d, -100) == 0.0 and p_game_handicap(d, 100) == pytest.approx(1.0)
    assert 0 < p_total_over(d, 22.5) < 1
