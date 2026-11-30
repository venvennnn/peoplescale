from engines.scan import ScanPoint, kulldorff_scan, zone_llr


def test_zone_llr_is_zero_when_the_rate_is_not_higher():
    assert zone_llr(1, 10, 50, 100) == 0


def test_obvious_cluster_is_significant():
    # Two hot units fit together under the 30% population cap; the cold
    # units sit far enough away that the window should not reach them.
    points = [
        ScanPoint("hot-a", 0, 0, 6, 6),
        ScanPoint("hot-b", 1, 0, 5, 6),
        ScanPoint("cold-a", 80, 0, 0, 10),
        ScanPoint("cold-b", 81, 0, 1, 10),
        ScanPoint("cold-c", 82, 0, 0, 10),
    ]
    result = kulldorff_scan(points, n_perm=199, seed=0)
    assert result["status"] == "ok"
    assert result["clusters"]
    members = set(result["clusters"][0]["member_ids"])
    assert "hot-a" in members and "hot-b" in members
    assert result["clusters"][0]["p_value"] < 0.05
