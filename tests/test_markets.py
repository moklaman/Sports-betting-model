import math

import pytest

from markets.devig import devig, overround
from markets.edge import kelly


@pytest.mark.parametrize("method", ["multiplicative", "additive", "power", "shin"])
def test_devig_sums_to_one(method):
    p = devig([1.18, 5.40], method)
    assert math.isclose(sum(p), 1.0, abs_tol=1e-9)
    assert p[0] > p[1]


def test_shin_shades_longshot_more_than_multiplicative():
    shin, mult = devig([1.18, 5.40], "shin"), devig([1.18, 5.40], "multiplicative")
    assert shin[1] < mult[1]


def test_no_margin_is_identity():
    p = devig([2.0, 2.0], "shin")
    assert p == pytest.approx([0.5, 0.5])
    assert overround([2.0, 2.0]) == pytest.approx(0.0)


def test_kelly_zero_without_edge_and_capped():
    assert kelly(0.5, 1.9) == 0.0
    assert kelly(0.9, 3.0) == 0.02
