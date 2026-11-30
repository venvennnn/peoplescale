"""Deterministic entitlement gate.

Scheme packs are YAML. This module loads them, checks they have the
fields the audit needs, and turns an entitlement, a logged claim, and
a received interval into a shortfall interval.

The short-changed bit is not a model. It is a threshold on the lower
end of that interval: the call counts only when the smallest plausible
shortfall is still above the pack's threshold (10% of entitlement for
NFSA).
"""

from __future__ import annotations

from pathlib import Path

import yaml

PACK_DIR = Path(__file__).resolve().parent.parent / "packs"
REQUIRED_KEYS = ("id", "name", "entitlement", "short_threshold", "chain", "claim_source")


def load_packs(directory: Path | None = None) -> dict[str, dict]:
    """Load and validate every scheme pack in ``directory``."""
    root = directory or PACK_DIR
    packs: dict[str, dict] = {}
    for path in sorted(root.glob("*.yaml")):
        with path.open(encoding="utf-8") as handle:
            pack = yaml.safe_load(handle)
        validate_pack(pack)
        packs[pack["id"]] = pack
    if "nfsa" not in packs:
        raise ValueError("nfsa pack is required")
    return packs


def validate_pack(pack: dict) -> None:
    """Raise if a pack is missing a required field or breaks a known constraint.

    NSAP's amount stays the placeholder ``[STATE_AMOUNT]``. The pension
    is state-specific and this prototype does not invent a rupee figure.
    """
    if not isinstance(pack, dict):
        raise ValueError("pack must be a mapping")
    missing = [key for key in REQUIRED_KEYS if key not in pack]
    if missing:
        raise ValueError(f"pack {pack.get('id')} missing {missing}")
    threshold = pack["short_threshold"]
    if not isinstance(threshold, (int, float)) or not 0 <= float(threshold) <= 1:
        raise ValueError(f"pack {pack['id']} short_threshold must be in [0, 1]")
    if not isinstance(pack["chain"], list) or not pack["chain"]:
        raise ValueError(f"pack {pack['id']} chain must be a non-empty list")
    if pack["id"] == "nsap_pension":
        amount = pack["entitlement"].get("amount")
        if amount != "[STATE_AMOUNT]":
            raise ValueError("nsap_pension amount must stay [STATE_AMOUNT]")
    if pack["id"] == "nfsa":
        phh = pack["entitlement"].get("PHH", {})
        aay = pack["entitlement"].get("AAY", {})
        if "per_person_kg" not in phh or "per_household_kg" not in aay:
            raise ValueError("nfsa entitlement must define PHH and AAY")


def entitlement_kg(pack: dict, card_type: str, members: int | None) -> float:
    """NFSA kilogram entitlement for one household.

    PHH is ``per_person_kg × members``. AAY is a household quantity.
    Other packs are not wired into the live call; their entitlement
    stays in the YAML.
    """
    if pack["id"] != "nfsa":
        raise ValueError(f"entitlement_kg is implemented for nfsa, not {pack['id']}")
    if card_type == "AAY":
        return float(pack["entitlement"]["AAY"]["per_household_kg"])
    if card_type == "PHH":
        if members is None or members <= 0:
            raise ValueError("PHH entitlement needs a positive member count")
        return float(pack["entitlement"]["PHH"]["per_person_kg"]) * int(members)
    raise ValueError(f"cannot entitle card type {card_type}")


def compute_shortfall(
    entitled: float,
    logged: float,
    received_interval: tuple[float, float],
) -> tuple[float, float]:
    """Shortfall as a fraction of entitlement, returned as ``(lo, hi)``.

    The lower percentage uses the upper end of the received interval
    (the smallest plausible gap). The upper percentage uses the lower
    end. ``logged`` is the official claim kept beside the entitlement
    in the audit record; the percentage is versus entitlement because
    the short-changed rule is defined as a share of entitlement.

    Worked example: a 4-person PHH card is entitled to 20 kg, the ePoS
    log says 20 kg, the household reports 12–13 kg. The shortfall is
    (20 − 13) / 20 = 35% at the low end and (20 − 12) / 20 = 40% at
    the high end.
    """
    if entitled <= 0:
        raise ValueError("entitlement must be positive")
    if logged < 0:
        raise ValueError("logged claim cannot be negative")
    lo, hi = received_interval
    if hi < lo:
        lo, hi = hi, lo
    short_lo = (entitled - hi) / entitled
    short_hi = (entitled - lo) / entitled
    return (float(short_lo), float(short_hi))


def is_short_changed(shortfall_lo: float, threshold: float) -> bool:
    """True when the shortfall lower bound is strictly above ``threshold``.

    A call that might be only 10% short does not count. The lower bound
    has to clear the threshold.
    """
    return float(shortfall_lo) > float(threshold)
