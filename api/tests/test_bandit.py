from engines.bandit import apt_index, rank_units


def test_closer_to_the_threshold_is_called_sooner_at_the_same_n():
    close = apt_index(4, 0.30, 0.30)
    far = apt_index(4, 0.50, 0.30)
    assert close < far


def test_fewer_calls_is_called_sooner_at_the_same_distance():
    assert apt_index(4, 0.30, 0.30) < apt_index(16, 0.30, 0.30)


def test_apt_ordering():
    ranked = rank_units([("b", 4, 0.50), ("a", 4, 0.30), ("c", 16, 0.30)], 0.30)
    assert [item.unit_id for item in ranked] == ["a", "c", "b"]
    assert ranked[0].index == apt_index(4, 0.30, 0.30)
