import pytest

from engines.rules import (
    compute_shortfall,
    entitlement_kg,
    is_short_changed,
    load_packs,
)


def test_demo_shortfall_is_35_to_40_percent():
    lo, hi = compute_shortfall(20, 20, (12, 13))
    assert lo == pytest.approx(0.35)
    assert hi == pytest.approx(0.40)
    assert is_short_changed(lo, 0.10)
    assert not is_short_changed(0.10, 0.10)


def test_shortfall_uses_the_received_ends_in_the_documented_order():
    # Lower shortfall uses the upper end of received.
    lo, hi = compute_shortfall(20, 18, (10, 16))
    assert lo == pytest.approx((20 - 16) / 20)
    assert hi == pytest.approx((20 - 10) / 20)


def test_phh_and_aay_entitlements():
    pack = load_packs()["nfsa"]
    assert entitlement_kg(pack, "PHH", 4) == 20
    assert entitlement_kg(pack, "AAY", 4) == 35


def test_all_packs_load_and_pension_amount_is_not_invented():
    packs = load_packs()
    assert set(packs) == {"nfsa", "mgnrega", "nsap_pension", "pmay", "pm_poshan"}
    assert packs["nsap_pension"]["entitlement"]["amount"] == "[STATE_AMOUNT]"
    assert packs["mgnrega"]["payment_due_days"] == 15
    for pack in packs.values():
        assert 0 <= pack["short_threshold"] <= 1
        assert pack["chain"]
        assert pack["claim_source"]
