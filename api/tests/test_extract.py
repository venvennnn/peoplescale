import pytest

from engines.extract import RationExtraction, parse_ration_rules, validate_evidence

DEMO = (
    "Chaar logon ka card hai, par dealer ne sirf barah-terah kilo diya "
    "aur bola baaki agle mahine."
)


def _parse(text: str) -> RationExtraction:
    got = parse_ration_rules(text)
    for quote in got.evidence.values():
        assert quote in text
    return got


def test_demo_sentence():
    got = _parse(DEMO)
    assert got.members == 4
    assert got.received_kg == (12, 13)
    assert got.excuse == "deferred_stock"
    assert got.card_type == "unknown"
    assert got.evidence["members"] == "Chaar logon"
    assert got.evidence["received_kg"] == "barah-terah kilo"
    assert got.evidence["excuse"] == "agle mahine"


def test_demo_sentence_devanagari():
    text = "चार लोगों का कार्ड है, पर डीलर ने सिर्फ बारह-तेरह किलो दिया और बोला बाकी अगले महीने।"
    got = _parse(text)
    assert got.members == 4
    assert got.received_kg == (12, 13)
    assert got.excuse == "deferred_stock"


@pytest.mark.parametrize(
    "text, members, received, excuse, card",
    [
        ("das-baarah kilo mila", None, (10, 12), "other", "unknown"),
        ("lagbhag 15 kilo diya", None, (14, 16), "other", "unknown"),
        ("20 kilo mila", None, (20, 20), "other", "unknown"),
        ("bees kilo", None, (20, 20), "other", "unknown"),
        ("teen logon ko paanch kilo mila", 3, (5, 5), "other", "unknown"),
        ("poora mila, char log", 4, None, "none", "unknown"),
        ("stock nahi aaya", None, None, "stock_not_arrived", "unknown"),
        ("kaanta kharab hai, das kilo", None, (10, 10), "scale_broken", "unknown"),
        ("epos band hai", None, None, "epos_down", "unknown"),
        ("naam nahi hai list mein, do log", 2, None, "name_missing", "unknown"),
        ("pachees kilo", None, (25, 25), "other", "unknown"),
        ("chaalees kilo", None, (40, 40), "other", "unknown"),
        ("unnees kilo aur paanch log", 5, (19, 19), "other", "unknown"),
        ("takriban das kilo", None, (9, 11), "other", "unknown"),
        ("12-13 kg for 4 logon", 4, (12, 13), "other", "unknown"),
        ("antyodaya card hai, 30 kilo", None, (30, 30), "other", "AAY"),
        ("GYARAH kilo", None, (11, 11), "other", "unknown"),
        ("aadha kilo", None, (0.5, 0.5), "other", "unknown"),
        ("10 ka aadha", None, (5, 5), "other", "unknown"),
        ("char sadasya, barah kilo", 4, (12, 12), "other", "unknown"),
        ("PHH card, saat logon, solah kilo", 7, (16, 16), "other", "PHH"),
    ],
)
def test_phrasings(text, members, received, excuse, card):
    got = _parse(text)
    assert got.members == members
    assert got.received_kg == received
    assert got.excuse == excuse
    assert got.card_type == card
    if text.startswith("poora"):
        assert got.received_full is True


@pytest.mark.parametrize(
    "text",
    [
        "चार लोगों का कार्ड है पर डीलर ने सिर्फ बारह तेरह किलो दिया और बोला बाकी अगले महीने",
        "चार लोगों का कार्ड है पर डीलर ने सिर्फ 12 13 किलो दिया और बोला बाकी अगले महीने",
        "4 लोगों का कार्ड है डीलर ने सिर्फ 12 से 13 किलो दिया बाकी अगले महीने",
        "chaar logon ka card hai dealer ne sirf barah terah kilo diya baaki agle mahine",
    ],
)
def test_spoken_ranges_without_a_hyphen(text):
    got = _parse(text)
    assert got.members == 4
    assert got.received_kg == (12, 13)
    assert got.excuse == "deferred_stock"


def test_unrelated_space_separated_numbers_stay_a_point():
    got = _parse("4 20 किलो मिला")
    assert got.received_kg == (20, 20)


def test_poora_with_words_before_mila():
    got = _parse("हमें पूरा 20 किलो मिला")
    assert got.received_full is True
    assert got.received_kg == (20, 20)
    assert got.excuse == "none"


def test_forged_evidence_is_dropped():
    forged = RationExtraction(
        card_type="PHH",
        members=4,
        received_kg=(12, 13),
        received_full=None,
        excuse="deferred_stock",
        evidence={
            "card_type": "not in the transcript",
            "members": "not in the transcript",
            "received_kg": "not in the transcript",
            "excuse": "not in the transcript",
        },
        confidence=0.9,
    )
    cleaned = validate_evidence("bilkul alag vakya", forged)
    assert cleaned.card_type == "unknown"
    assert cleaned.members is None
    assert cleaned.received_kg is None
    assert cleaned.excuse == "other"
    assert cleaned.evidence == {}
