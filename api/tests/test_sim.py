import numpy as np

from sim.simulate_router import REFERENCE, run_policy, summarise


def test_smoke_three_seeds_stay_inside_unit_interval():
    for seed in range(3):
        for policy in ("uniform", "apt"):
            scores = run_policy(seed, policy)
            assert len(scores) == 10
            assert all(0 <= score <= 1 for score in scores)


def test_reference_series():
    # 30 seeds. This is the series the console quotes.
    result = summarise(range(30))
    assert result["uniform"] == REFERENCE["uniform"]
    assert result["apt"] == REFERENCE["apt"]
    assert result["headline"]["apt_budget"] == 1200
    assert result["headline"]["uniform_budget"] == 2000
    assert result["headline"]["fewer_calls"] == pytest_fewer()
    assert result["label"] == "Simulation, synthetic units"


def pytest_fewer():
    return round(1 - 1200 / 2000, 3)


def test_mean_matches_rounded_reference_exactly():
    uniform = np.array([run_policy(s, "uniform") for s in range(30)]).mean(axis=0)
    apt = np.array([run_policy(s, "apt") for s in range(30)]).mean(axis=0)
    assert np.round(uniform, 3).tolist() == REFERENCE["uniform"]
    assert np.round(apt, 3).tolist() == REFERENCE["apt"]
