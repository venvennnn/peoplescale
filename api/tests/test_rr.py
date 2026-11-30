import math

import pytest

from engines.rr import P_FORCED, Z_90, estimate, parse_yes_no


def test_estimator_matches_the_formula():
    est = estimate(40, 100)
    lam = 0.4
    pi = (lam - P_FORCED) / (1 - P_FORCED)
    se = math.sqrt(lam * (1 - lam) / 100) / (1 - P_FORCED)
    assert est.lam == pytest.approx(lam)
    assert est.pi == pytest.approx(pi)
    assert est.se == pytest.approx(se)
    assert est.ci_low == pytest.approx(max(0, pi - Z_90 * se))
    assert est.ci_high == pytest.approx(min(1, pi + Z_90 * se))


def test_negative_estimate_is_clipped_and_empty_is_none():
    est = estimate(0, 20)
    assert est.pi == 0
    assert est.ci_low == 0
    assert estimate(0, 0) is None


def test_yes_no_parser():
    assert parse_yes_no("haan") == "haan"
    assert parse_yes_no("Haan ji") == "haan"
    assert parse_yes_no("हाँ") == "haan"
    assert parse_yes_no("nahi") == "nahi"
    assert parse_yes_no("नहीं") == "nahi"
    assert parse_yes_no("shayad") is None
