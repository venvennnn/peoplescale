"""The live call: extract, one follow-up, randomised response, then score.

Randomised-response answers are written to rr_response with a unit and
a block and no household id. They are not copied onto the call row, and
they are not part of the transcript the console shows later.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlmodel import Session

from broadcast import broker
from engines.extract import RationExtraction, extract_ration
from engines.rr import parse_yes_no
from engines.rules import compute_shortfall, entitlement_kg, is_short_changed, load_packs
from models import Call, Household, RRResponse, Unit
from scripts import confirmation, line, normalise_lang
from services.district import CYCLE, snapshot

PACKS = load_packs()


def _dump(ext: RationExtraction) -> dict:
    data = ext.model_dump()
    if data["received_kg"] is not None:
        data["received_kg"] = [float(data["received_kg"][0]), float(data["received_kg"][1])]
    return data


def _load(data: dict) -> RationExtraction:
    payload = {key: data.get(key) for key in RationExtraction.model_fields}
    if payload.get("received_kg"):
        payload["received_kg"] = (float(payload["received_kg"][0]), float(payload["received_kg"][1]))
    return RationExtraction(**payload)


def _merge(old: RationExtraction, new: RationExtraction) -> RationExtraction:
    data = old.model_dump()
    fresh = new.model_dump()
    evidence = dict(data.get("evidence") or {})
    for field in ("card_type", "members", "received_kg", "received_full", "excuse"):
        new_value = fresh[field]
        new_empty = new_value in (None, "unknown", "other")
        old_empty = data[field] in (None, "unknown", "other")
        if not new_empty and (old_empty or field in (new.evidence or {})):
            data[field] = new_value
            if field in (new.evidence or {}):
                evidence[field] = new.evidence[field]
    data["evidence"] = evidence
    data["confidence"] = max(float(data["confidence"]), float(fresh["confidence"]))
    if data["received_kg"] is not None:
        lo, hi = data["received_kg"]
        data["received_kg"] = (float(lo), float(hi))
    return RationExtraction(**data)


def _apply_register(ext: RationExtraction, household: Household) -> dict:
    data = _dump(ext)
    sources: dict[str, str] = {}
    if data["card_type"] == "unknown" and household.card_type in ("PHH", "AAY"):
        data["card_type"] = household.card_type
        sources["card_type"] = "ration_card_register"
    elif data["card_type"] != "unknown":
        sources["card_type"] = "speech"
    else:
        sources["card_type"] = "missing"
    if data["members"] is None and household.members:
        data["members"] = household.members
        sources["members"] = "ration_card_register"
    elif data["members"] is not None:
        sources["members"] = "speech"
    else:
        sources["members"] = "missing"
    if data["received_kg"] is not None or data["received_full"]:
        sources["received_kg"] = "speech"
    else:
        sources["received_kg"] = "missing"
    sources["excuse"] = "speech" if data["excuse"] != "other" else "missing"
    data["sources"] = sources
    return data


def _missing(ext: RationExtraction, household: Household) -> str | None:
    has_qty = ext.received_kg is not None or ext.received_full is True
    members = ext.members if ext.members is not None else household.members
    if not has_qty:
        return "received"
    if members is None:
        return "members"
    return None


def _append(existing: str | None, transcript: str) -> str:
    transcript = transcript.strip()
    if existing:
        return existing.rstrip() + "\n" + transcript
    return transcript


def start_call(session: Session, household_id: str, language: str | None) -> dict:
    household = session.get(Household, household_id)
    if household is None:
        raise LookupError(household_id)
    unit = session.get(Unit, household.unit_id)
    if unit is None or unit.scheme != "nfsa":
        raise ValueError("the live call is the ration pack")
    lang = normalise_lang(language or household.language)
    call = Call(
        id=uuid.uuid4().hex[:12],
        household_id=household.id,
        unit_id=unit.id,
        status="open",
        step="await_answer",
        cycle=CYCLE,
        language=lang,
        followup_used=False,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    session.add(call)
    session.commit()
    return {
        "call_id": call.id,
        "unit_id": unit.id,
        "unit_code": unit.code,
        "household_number": household.number,
        "language": lang,
        "lines": [
            {"step": "greet", "text": line(lang, "greet")},
            {"step": "ask", "text": line(lang, "ask")},
        ],
        "listen_for": "answer_received",
    }


def answer_call(session: Session, call_id: str, step: str, transcript: str) -> dict:
    call = session.get(Call, call_id)
    if call is None:
        raise LookupError(call_id)
    if call.status != "open":
        raise ValueError("call is already complete")
    household = session.get(Household, call.household_id)
    assert household is not None
    lang = call.language

    if step in ("answer_received", "follow_up"):
        extraction, provider = extract_ration(transcript)
        if call.extraction_json and step == "follow_up":
            extraction = _merge(_load(json.loads(call.extraction_json)), extraction)
        call.transcript = _append(call.transcript, transcript)
        missing = _missing(extraction, household)
        if missing and not call.followup_used:
            call.followup_used = True
            call.step = "await_followup"
            call.extraction_json = json.dumps(_dump(extraction))
            session.add(call)
            session.commit()
            question = line(lang, "follow_members" if missing == "members" else "follow_qty")
            return {
                "extraction": _dump(extraction),
                "provider": provider,
                "highlights": extraction.evidence,
                "next": {"step": "follow_up", "text": question},
            }
        public = _apply_register(extraction, household)
        call.extraction_json = json.dumps(public)
        call.step = "await_rr"
        session.add(call)
        session.commit()
        return {
            "extraction": public,
            "provider": provider,
            "highlights": extraction.evidence,
            "next": {"step": "rr", "text": line(lang, "rr")},
        }

    if step == "rr":
        yn = parse_yes_no(transcript)
        if yn is None:
            return {"rr": None, "next": {"step": "rr", "text": line(lang, "rr_repeat")}}
        unit = session.get(Unit, call.unit_id)
        assert unit is not None
        session.add(
            RRResponse(
                id=uuid.uuid4().hex[:12],
                unit_id=unit.id,
                block_id=unit.block_id,
                answer=yn,
                created_at=datetime.now(timezone.utc).isoformat(),
            )
        )
        data = json.loads(call.extraction_json or "{}")
        received = data.get("received_kg")
        text = confirmation(lang, data.get("members"), received, data.get("received_full"))
        call.step = "await_complete"
        session.add(call)
        session.commit()
        broker.publish("rr_updated", {"unit_id": unit.id})
        return {"rr": yn, "next": {"step": "confirm", "text": text}}

    raise ValueError(f"unknown step {step}")


def _queue_view(queue: dict, previous: dict | None) -> list[dict]:
    prev = {}
    if previous:
        prev = {item["household_id"]: item["rank"] for item in previous["calls"]}
    top = []
    for item in queue["calls"][:3]:
        top.append({**item, "previous_rank": prev.get(item["household_id"])})
    return top


def complete_call(session: Session, call_id: str, tau: float) -> dict:
    call = session.get(Call, call_id)
    if call is None:
        raise LookupError(call_id)
    if call.status == "completed":
        raise ValueError("call is already complete")
    if not call.extraction_json:
        raise ValueError("the call has no extraction yet")
    data = json.loads(call.extraction_json)
    household = session.get(Household, call.household_id)
    assert household is not None
    pack = PACKS["nfsa"]
    card = data.get("card_type")
    members = data.get("members")
    received = data.get("received_kg")
    if data.get("received_full") and not received and card in ("PHH", "AAY") and members:
        entitled_full = entitlement_kg(pack, card, members)
        received = [entitled_full, entitled_full]
    if not received or card not in ("PHH", "AAY") or not members:
        raise ValueError("the answer did not include a quantity and a household size")

    before = snapshot(session, tau)
    before_detail = before.unit_detail(call.unit_id)
    queue_before = before.queue(8)

    entitled = entitlement_kg(pack, card, members)
    logged = float(household.logged_qty) if household.logged_qty is not None else entitled
    short_lo, short_hi = compute_shortfall(entitled, logged, (float(received[0]), float(received[1])))
    short = is_short_changed(short_lo, float(pack["short_threshold"]))

    call.status = "completed"
    call.step = "completed"
    call.entitled = entitled
    call.logged = logged
    call.received_lo = float(received[0])
    call.received_hi = float(received[1])
    call.shortfall_lo = short_lo
    call.shortfall_hi = short_hi
    call.short_changed = short
    call.excuse = data.get("excuse")
    session.add(call)
    session.commit()

    after = snapshot(session, tau)
    after_detail = after.unit_detail(call.unit_id)
    queue_after = after.queue(8)
    broker.publish("unit_updated", {"unit_id": call.unit_id})
    broker.publish("queue_updated", {})

    def side(detail: dict) -> dict:
        post = detail["posterior"]
        return {
            "alpha": post["alpha"],
            "beta": post["beta"],
            "mean": post["mean"],
            "ci": [post["ci_low"], post["ci_high"]],
            "p_above": post["p_above"],
            "verdict": detail["verdict"],
            "curve": post["curve"],
            "n": detail["n"],
            "k": detail["k"],
        }

    return {
        "call_id": call.id,
        "unit_id": call.unit_id,
        "extraction": data,
        "rules": {
            "entitled": entitled,
            "logged": logged,
            "received": [float(received[0]), float(received[1])],
            "shortfall": [short_lo, short_hi],
            "shortfall_pct": [round(short_lo * 100, 1), round(short_hi * 100, 1)],
            "short_changed": short,
            "threshold": float(pack["short_threshold"]),
            "card_type": card,
            "members": members,
            "excuse": data.get("excuse"),
        },
        "posterior": {
            "prior": before_detail["prior"],
            "before": side(before_detail),
            "after": side(after_detail),
        },
        "queue": _queue_view(queue_after, queue_before),
        "queue_before": queue_before["calls"],
        "queue_after": queue_after["calls"],
    }
