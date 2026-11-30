"""Synthetic demo district.

Nothing here is a real shop, a real household, or a real phone number.
Phone numbers are hashed before they are stored. The shapes of the
history are chosen so the models have something to say:

* Market Town's five shops are mostly short, all with "stock nahi aaya",
  so GD-2 is tagged upstream.
* FPS-221 is heavily short ("kaanta kharab hai") while the other Canal
  Belt shops are clean, so it is tagged counter.
* A-12 sits near the 30% threshold with a household still to call.
* A-07 sits near 40%, so raising tau moves the front of the queue.
* FPS-860 is the shop whose verdict flips between 30% and 40%.
* GP-3 delays wages, BM-2 cuts pensions, SC-15 is missing eggs.
* North Hills is mostly clean.

Register quantities for MGNREGA days and school eggs are synthetic
counts for this district. They are not a national norm. The NSAP
amount is not seeded at all.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

from sqlmodel import Session

from engines.rules import compute_shortfall, is_short_changed
from models import Block, Call, Depot, Household, RRResponse, Unit

CYCLE = "2026-11"
START = datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)

BLOCKS = [
    {"id": "north_hills", "name": "North Hills", "polygon": [[80, 36], [840, 28], [820, 168], [100, 180]]},
    {"id": "river_block", "name": "River Block", "polygon": [[64, 196], [330, 184], [348, 448], [72, 460]]},
    {"id": "market_town", "name": "Market Town", "polygon": [[352, 172], [620, 160], [636, 440], [364, 452]]},
    {"id": "canal_belt", "name": "Canal Belt", "polygon": [[640, 156], [860, 144], [872, 448], [648, 436]]},
    {"id": "south_fields", "name": "South Fields", "polygon": [[72, 476], [868, 460], [848, 612], [88, 620]]},
]

DEPOTS = [
    {"id": "gd-2", "code": "GD-2", "name": "GD-2", "block_id": "market_town", "x": 500, "y": 310},
    {"id": "gd-5", "code": "GD-5", "name": "GD-5", "block_id": "canal_belt", "x": 760, "y": 300},
]

# type, scheme, block, depot, x, y, calls (n, k, excuse)
UNITS = [
    ("FPS-402", "fair_price_shop", "nfsa", "market_town", "gd-2", 420, 230, 8, 7, "stock_not_arrived"),
    ("FPS-405", "fair_price_shop", "nfsa", "market_town", "gd-2", 560, 236, 9, 8, "stock_not_arrived"),
    ("FPS-409", "fair_price_shop", "nfsa", "market_town", "gd-2", 430, 370, 8, 7, "stock_not_arrived"),
    ("FPS-411", "fair_price_shop", "nfsa", "market_town", "gd-2", 560, 380, 10, 8, "stock_not_arrived"),
    ("FPS-512", "fair_price_shop", "nfsa", "market_town", "gd-2", 490, 410, 8, 7, "stock_not_arrived"),
    ("FPS-221", "fair_price_shop", "nfsa", "canal_belt", "gd-5", 700, 210, 10, 9, "scale_broken"),
    ("FPS-224", "fair_price_shop", "nfsa", "canal_belt", "gd-5", 810, 220, 8, 0, "none"),
    ("FPS-230", "fair_price_shop", "nfsa", "canal_belt", "gd-5", 710, 370, 8, 0, "none"),
    ("FPS-118", "fair_price_shop", "nfsa", "canal_belt", "gd-5", 820, 390, 8, 0, "none"),
    ("A-12", "fair_price_shop", "nfsa", "river_block", "gd-5", 190, 300, 2, 0, "none"),
    ("A-07", "fair_price_shop", "nfsa", "north_hills", "gd-5", 500, 110, 3, 1, "deferred_stock"),
    ("FPS-860", "fair_price_shop", "nfsa", "south_fields", "gd-5", 360, 560, 10, 5, "deferred_stock"),
    ("GP-3", "gram_panchayat", "mgnrega", "south_fields", None, 230, 530, 9, 7, "delayed_payment"),
    ("GP-7", "gram_panchayat", "mgnrega", "north_hills", None, 230, 100, 8, 1, "delayed_payment"),
    ("GP-9", "gram_panchayat", "mgnrega", "river_block", None, 250, 380, 6, 0, "none"),
    ("BM-2", "bank_mitra", "nsap_pension", "south_fields", None, 560, 545, 8, 6, "cut"),
    ("BM-4", "bank_mitra", "nsap_pension", "river_block", None, 140, 400, 6, 0, "none"),
    ("SC-7", "school", "pm_poshan", "north_hills", None, 360, 90, 8, 0, "none"),
    ("SC-12", "school", "pm_poshan", "north_hills", None, 680, 96, 7, 1, "meals_missing"),
    ("SC-15", "school", "pm_poshan", "canal_belt", None, 760, 420, 8, 6, "eggs_missing"),
]

TRANSCRIPTS = {
    "stock_not_arrived": "Is mahine stock nahi aaya, dealer ne kaha baad mein aayega.",
    "scale_broken": "Kaanta kharab hai, andaz se thoda sa diya.",
    "deferred_stock": "Thoda diya, baaki agle mahine bole.",
    "delayed_payment": "Mazdoori ke paise der se aaye, pandrah din se zyada ho gaye.",
    "cut": "Pension poori nahi mili.",
    "eggs_missing": "Is hafte ande nahi mile.",
    "meals_missing": "Do din khana nahi mila.",
    "none": "Poora mila, koi dikkat nahi.",
}


def _hash_phone(code: str, number: int) -> str:
    return hashlib.sha256(f"synthetic:{code}:{number}".encode()).hexdigest()


def _card(code: str, number: int) -> tuple[str | None, int | None, float | None]:
    """Return card type, members, and the logged claim.

    A-12 household 3 is the demo call: PHH, 4 members, ePoS logged 20 kg.
    Pension claims are left empty because the amount is state-specific.
    MGNREGA days and school egg counts are synthetic register figures.
    """
    if code == "A-12" and number == 3:
        return "PHH", 4, 20.0
    scheme = next(row[2] for row in UNITS if row[0] == code)
    if scheme == "nsap_pension":
        return None, None, None
    if scheme == "mgnrega":
        return None, None, 12.0
    if scheme == "pm_poshan":
        return None, None, 5.0
    if code == "FPS-402" and number == 9:
        return "AAY", 5, 35.0
    members = 2 + (number % 5)
    return "PHH", members, float(5 * members)


def seed(session: Session) -> None:
    for block in BLOCKS:
        session.add(Block(id=block["id"], name=block["name"], polygon_json=json.dumps(block["polygon"])))
    for depot in DEPOTS:
        session.add(Depot(**depot))
        session.add(
            Unit(
                id=depot["id"],
                code=depot["code"],
                name=depot["name"],
                type="depot",
                scheme="nfsa",
                block_id=depot["block_id"],
                depot_id=None,
                x=depot["x"],
                y=depot["y"],
            )
        )

    clock = 0
    ration_units: list[tuple[str, str]] = []
    for code, kind, scheme, block_id, depot_id, x, y, n_calls, k_short, excuse in UNITS:
        unit_id = code.lower()
        session.add(
            Unit(
                id=unit_id,
                code=code,
                name=code,
                type=kind,
                scheme=scheme,
                block_id=block_id,
                depot_id=depot_id,
                x=x,
                y=y,
            )
        )
        if scheme == "nfsa" and kind == "fair_price_shop":
            ration_units.append((unit_id, block_id))
        for number in range(1, 11):
            card, members, logged = _card(code, number)
            session.add(
                Household(
                    id=f"{unit_id}-h{number}",
                    unit_id=unit_id,
                    number=number,
                    phone_hash=_hash_phone(code, number),
                    language="hi",
                    card_type=card,
                    members=members,
                    logged_qty=logged,
                    scheme=scheme,
                )
            )
            if number > n_calls:
                continue
            short = number <= k_short
            call_excuse = excuse if short else "none"
            entitled = logged_lo = logged_hi = s_lo = s_hi = None
            logged_claim = logged
            if scheme == "nfsa" and logged is not None:
                entitled = logged
                if short:
                    logged_lo = round(entitled * 0.50, 2)
                    logged_hi = round(entitled * 0.60, 2)
                else:
                    logged_lo = logged_hi = float(entitled)
                s_lo, s_hi = compute_shortfall(entitled, logged, (logged_lo, logged_hi))
                short = is_short_changed(s_lo, 0.10)
            # Market Town calls sit later in the month so the console's
            # "last call" opens on the upstream excuse before anyone dials.
            day_boost = 18 if block_id == "market_town" else 0
            # Short Market Town calls are the newest seeded ration calls,
            # so the console opens on the upstream excuse.
            if block_id == "market_town" and short:
                day_boost += 6
            created = START + timedelta(hours=clock + day_boost * 24)
            clock += 3
            session.add(
                Call(
                    id=f"seed-{unit_id}-h{number}",
                    household_id=f"{unit_id}-h{number}",
                    unit_id=unit_id,
                    status="completed",
                    step="completed",
                    cycle=CYCLE,
                    language="hi",
                    followup_used=False,
                    transcript=TRANSCRIPTS[call_excuse],
                    extraction_json=None,
                    entitled=entitled,
                    logged=logged_claim if scheme == "nfsa" else None,
                    received_lo=logged_lo,
                    received_hi=logged_hi,
                    shortfall_lo=s_lo,
                    shortfall_hi=s_hi,
                    short_changed=short,
                    excuse=call_excuse,
                    created_at=created.isoformat(),
                )
            )

    # 12 forced-or-real "haan" out of 40. Stored with a unit and a block,
    # never a household. lambda = 0.30, so pi = (0.30 - 0.25) / 0.75.
    answers = ["haan"] * 12 + ["nahi"] * 28
    for index, answer in enumerate(answers):
        unit_id, block_id = ration_units[index % len(ration_units)]
        session.add(
            RRResponse(
                id=f"seed-rr-{index}",
                unit_id=unit_id,
                block_id=block_id,
                answer=answer,
                created_at=(START + timedelta(hours=index)).isoformat(),
            )
        )
