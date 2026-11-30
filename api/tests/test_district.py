"""The seeded district has to tell the demo's story."""

import pytest
from fastapi.testclient import TestClient

from db import override_database


@pytest.fixture()
def client(tmp_path):
    override_database(f"sqlite:///{tmp_path}/demo.db")
    from main import app

    with TestClient(app) as test_client:
        yield test_client


def test_health_is_keyless(client):
    health = client.get("/api/health").json()
    assert health["stt"] == "browser"
    assert health["llm"] == "rules"


def test_market_town_upstream_and_fps_221_counter(client):
    units = client.get("/api/units?tau=0.3").json()["units"]
    shops = {u["code"]: u for u in units if u["type"] == "fair_price_shop"}
    gd2 = next(u for u in units if u["code"] == "GD-2")
    assert gd2["root_cause"] == "upstream"
    assert gd2["flagged_shop_count"] >= 3
    for code in ("FPS-402", "FPS-405", "FPS-409", "FPS-411", "FPS-512"):
        assert shops[code]["verdict"] == "Flag"
        assert shops[code]["root_cause"] == "upstream"
        assert shops[code]["top_excuse"] == "stock_not_arrived"
    assert shops["FPS-221"]["verdict"] == "Flag"
    assert shops["FPS-221"]["root_cause"] == "counter"
    assert shops["FPS-221"]["top_excuse"] == "scale_broken"
    for code in ("FPS-224", "FPS-230", "FPS-118"):
        assert shops[code]["verdict"] == "Clear"
    # The 30% → 40% toggle moves at least one verdict.
    at_40 = {u["code"]: u for u in client.get("/api/units?tau=0.4").json()["units"]}
    changed = [code for code, row in shops.items() if row["verdict"] != at_40[code]["verdict"]]
    assert changed


def test_queue_leader_changes_with_tau_and_starts_at_a12(client):
    low = client.get("/api/queue?tau=0.3&limit=8").json()["calls"]
    high = client.get("/api/queue?tau=0.4&limit=8").json()["calls"]
    assert low[0]["unit_code"] == "A-12"
    assert low[0]["household_number"] == 3
    assert low[0]["language"] == "hi"
    assert [item["unit_code"] for item in low] != [item["unit_code"] for item in high]
    assert high[0]["unit_code"] != "A-12"


def test_market_town_leads_the_blocks(client):
    blocks = client.get("/api/blocks?tau=0.3").json()
    assert blocks[0]["name"] == "Market Town"
    assert blocks[0]["pooled_rate"] > blocks[1]["pooled_rate"]
    assert blocks[0]["top_issue"] == "stock_not_arrived"


def test_rr_estimate_and_privacy(client):
    body = client.get("/api/rr?scope=district").json()
    assert body["n"] == 40
    assert body["yes"] == 12
    assert body["pi"] == pytest.approx((0.30 - 0.25) / 0.75)
    text = client.get("/api/units/a-12").text + client.get("/api/queue").text + client.get("/api/rr").text
    assert "phone" not in text.lower()
    assert "household_id" not in client.get("/api/rr").text


def test_worked_example_is_the_rules_engine(client):
    example = client.get("/api/units").json()["worked_example"]
    assert example["shortfall_pct"] == [35, 40]
    assert example["entitled_kg"] == 20
    assert example["short_changed"] is True


DEMO = (
    "Chaar logon ka card hai, par dealer ne sirf barah-terah kilo diya "
    "aur bola baaki agle mahine."
)


def test_call_flow_scores_the_demo_sentence(client):
    before = client.get("/api/units/a-12?tau=0.3").json()
    queued = client.get("/api/queue?tau=0.3&limit=1").json()["calls"][0]
    assert queued["household_id"] == "a-12-h3"
    started = client.post("/api/calls", json={"household_id": "a-12-h3", "language": "hi"}).json()
    answered = client.post(
        f"/api/calls/{started['call_id']}/answer",
        json={"step": "answer_received", "transcript": DEMO},
    ).json()
    extraction = answered["extraction"]
    assert extraction["members"] == 4
    assert extraction["received_kg"] == [12, 13]
    assert extraction["excuse"] == "deferred_stock"
    assert extraction["card_type"] == "PHH"
    assert extraction["sources"]["card_type"] == "ration_card_register"
    assert answered["next"]["step"] == "rr"
    for quote in answered["highlights"].values():
        assert quote in DEMO
    rr = client.post(
        f"/api/calls/{started['call_id']}/answer",
        json={"step": "rr", "transcript": "haan"},
    ).json()
    assert rr["rr"] == "haan"
    assert rr["next"]["step"] == "confirm"
    # The yes/no is not on the call payload.
    assert "household" not in client.get("/api/rr").text
    done = client.post(f"/api/calls/{started['call_id']}/complete?tau=0.3").json()
    assert done["rules"]["entitled"] == 20
    assert done["rules"]["logged"] == 20
    assert done["rules"]["received"] == [12, 13]
    assert done["rules"]["shortfall_pct"] == [35.0, 40.0]
    assert done["rules"]["short_changed"] is True
    assert done["posterior"]["after"]["p_above"] > done["posterior"]["before"]["p_above"]
    assert done["posterior"]["after"]["k"] == before["k"] + 1
    assert done["posterior"]["after"]["n"] == before["n"] + 1
    after = client.get("/api/units/a-12?tau=0.3").json()
    assert after["k"] == before["k"] + 1
    assert after["n"] == before["n"] + 1
    rr_after = client.get("/api/rr").json()
    assert rr_after["n"] == 41
    assert rr_after["yes"] == 13
    # The stored transcript the console can see is the ration answer, not the RR bit.
    snippets = " ".join(s["text"] or "" for s in after["snippets"])
    assert "Chaar logon" in snippets
    assert "haan" not in snippets.lower()
