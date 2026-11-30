"""E1. Speech to a numeric interval.

The live call asks what the household received. This module turns that
utterance into the strict extraction schema. It never computes a
shortfall, a percentage, or a total. Those belong to the rules engine.

Two providers:

* an LLM (Gemini or OpenAI) with a JSON schema, used when a key is set
* a deterministic Hindi/Hinglish parser, used with no key and whenever
  the model output fails the evidence check

Evidence values have to be substrings of the transcript. A field whose
quote is not literally in the transcript is dropped.
"""

from __future__ import annotations

import json
import os
import re
from typing import Literal

import httpx
from pydantic import BaseModel, Field

CardType = Literal["PHH", "AAY", "unknown"]
Excuse = Literal[
    "deferred_stock",
    "stock_not_arrived",
    "epos_down",
    "name_missing",
    "scale_broken",
    "none",
    "other",
]


class RationExtraction(BaseModel):
    """What one ration answer contained. Intervals, not judgements."""

    card_type: CardType
    members: int | None = None
    received_kg: tuple[float, float] | None = None
    received_full: bool | None = None
    excuse: Excuse
    evidence: dict[str, str] = Field(default_factory=dict)
    confidence: float = 0.0


class MgnregaExtraction(BaseModel):
    days_worked: tuple[float, float] | None = None
    days_paid: tuple[float, float] | None = None
    excuse: Literal["delayed_payment", "muster_missing", "none", "other"] = "other"
    evidence: dict[str, str] = Field(default_factory=dict)
    confidence: float = 0.0


class PensionExtraction(BaseModel):
    amount_received: tuple[float, float] | None = None
    excuse: Literal["cut", "not_credited", "agent_kept", "none", "other"] = "other"
    evidence: dict[str, str] = Field(default_factory=dict)
    confidence: float = 0.0


class PmayExtraction(BaseModel):
    instalment_received: tuple[float, float] | None = None
    excuse: Literal["not_received", "partial", "none", "other"] = "other"
    evidence: dict[str, str] = Field(default_factory=dict)
    confidence: float = 0.0


class PoshanExtraction(BaseModel):
    meals_received: tuple[float, float] | None = None
    eggs_received: tuple[float, float] | None = None
    excuse: Literal["meals_missing", "eggs_missing", "none", "other"] = "other"
    evidence: dict[str, str] = Field(default_factory=dict)
    confidence: float = 0.0


EXTRACTION_SYSTEM_PROMPT = """You extract fields from one spoken answer about a ration delivery.
Extract only. Never compute shortfalls, percentages, or totals.

Rules:
- Vague quantities become intervals. "barah-terah kilo" → [12, 13]. "das-baarah" → [10, 12]. "lagbhag 15" → [14, 16]. "aadha" of X → [X/2, X/2]. An exact number → [n, n]. The interval must have lo <= hi.
- card_type is PHH, AAY, or unknown. Use unknown when the utterance does not name the card.
- members is the number of people on the card, or null.
- received_kg is [lo, hi] in kilograms, or null when no quantity was said.
- received_full is true for "poora mila" (the full quota), false only when they explicitly say it was not full, otherwise null.
- excuse is one of: deferred_stock (the rest will come next month), stock_not_arrived, epos_down, name_missing, scale_broken, none (they got the full amount and named no problem), other.
- evidence maps each field you set to an exact substring that appears in the transcript, character for character. Do not paraphrase. Do not include a field you cannot quote.
- Code-mixed Hindi/English and both Devanagari and romanised text are valid.
- confidence is your certainty from 0 to 1.

Return JSON only, matching the schema.
"""

RATION_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "card_type": {"type": "string", "enum": ["PHH", "AAY", "unknown"]},
        "members": {"type": ["integer", "null"]},
        "received_kg": {
            "anyOf": [
                {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
                {"type": "null"},
            ]
        },
        "received_full": {"type": ["boolean", "null"]},
        "excuse": {
            "type": "string",
            "enum": [
                "deferred_stock",
                "stock_not_arrived",
                "epos_down",
                "name_missing",
                "scale_broken",
                "none",
                "other",
            ],
        },
        "evidence": {"type": "object", "additionalProperties": {"type": "string"}},
        "confidence": {"type": "number"},
    },
    "required": [
        "card_type",
        "members",
        "received_kg",
        "received_full",
        "excuse",
        "evidence",
        "confidence",
    ],
}


# Hindi number words, longest first when compiled so "chaalees" wins over "char".
NUMBER_WORDS: dict[str, float] = {
    "ek": 1, "एक": 1,
    "do": 2, "दो": 2,
    "teen": 3, "tin": 3, "तीन": 3,
    "chaar": 4, "char": 4, "चार": 4,
    "paanch": 5, "panch": 5, "पांच": 5, "पाँच": 5,
    "chhah": 6, "chhe": 6, "cheh": 6, "che": 6, "छह": 6,
    "saat": 7, "saath": 7, "सात": 7,
    "aath": 8, "ath": 8, "आठ": 8,
    "nau": 9, "नौ": 9,
    "das": 10, "दस": 10,
    "gyaarah": 11, "gyarah": 11, "ग्यारह": 11,
    "baarah": 12, "barah": 12, "bara": 12, "बारह": 12,
    "terah": 13, "तेरह": 13,
    "chaudah": 14, "chodah": 14, "चौदह": 14,
    "pandrah": 15, "pandra": 15, "पंद्रह": 15, "पन्द्रह": 15,
    "solah": 16, "सोलह": 16,
    "satrah": 17, "सत्रह": 17,
    "atharah": 18, "अठारह": 18,
    "unnees": 19, "unnis": 19, "उन्नीस": 19,
    "bees": 20, "bis": 20, "बीस": 20,
    "ikkees": 21, "ikkis": 21, "इक्कीस": 21,
    "baees": 22, "bais": 22, "बाईस": 22,
    "pachees": 25, "pachchees": 25, "pachis": 25, "पच्चीस": 25,
    "tees": 30, "तीस": 30,
    "paintees": 35, "paintis": 35, "paitis": 35, "पैंतीस": 35, "पैतीस": 35,
    "chaalees": 40, "chalis": 40, "चालीस": 40,
}

_WORD_KEYS = sorted(NUMBER_WORDS, key=len, reverse=True)
_NUM_ALT = "|".join(re.escape(key) for key in _WORD_KEYS) + r"|\d+(?:\.\d+)?"
_BOUNDARY = r"(?<![A-Za-z0-9\u0900-\u097F])"
_BOUNDARY_END = r"(?![A-Za-z0-9\u0900-\u097F])"
NUMBER_RE = _BOUNDARY + r"(?:" + _NUM_ALT + r")" + _BOUNDARY_END

MEMBER_RE = re.compile(
    NUMBER_RE + r"\s*(?:logon|log|sadasyaon|sadasya|members|लोगों|लोग|सदस्य)",
    re.IGNORECASE,
)
KILO_RE = r"(?:kilogram|kilo|kg|किलो)"
# Speech-to-text drops the hyphen in "barah-terah", so "barah terah" and
# "12 13" have to be ranges too. A bare space is only kept when the two
# numbers are a small ascending gap; see _plausible_range.
PAIR_RE = re.compile(
    NUMBER_RE
    + r"(?P<sep>\s*[-–—]\s*|\s+(?:se|से|to|ya|या|aur|और)\s+|\s+)"
    + NUMBER_RE
    + r"(?:\s*"
    + KILO_RE
    + r")?",
    re.IGNORECASE,
)
LAG_RE = re.compile(
    r"(?:lagbhag|lag\s*bhag|takreeban|takriban|kareeb|around|about|लगभग|करीब)\s+"
    + NUMBER_RE
    + r"(?:\s*"
    + KILO_RE
    + r")?",
    re.IGNORECASE,
)
SINGLE_RE = re.compile(NUMBER_RE + r"\s*" + KILO_RE, re.IGNORECASE)
AADHA_OF_RE = re.compile(
    NUMBER_RE + r"\s+ka\s+(?:aadha|adha|आधा|half)(?:\s*" + KILO_RE + r")?",
    re.IGNORECASE,
)
AADHA_RE = re.compile(
    r"(?:aadha|adha|आधा|half)(?:\s+" + NUMBER_RE + r")?(?:\s*" + KILO_RE + r")?",
    re.IGNORECASE,
)
CARD_AAY_RE = re.compile(r"antyodaya|\bAAY\b|अंत्योदय", re.IGNORECASE)
CARD_PHH_RE = re.compile(r"\bPHH\b|priority household|प्राथमिक", re.IGNORECASE)
FULL_RE = re.compile(
    r"(?:poora|pura|पूरा|पूरी)(?:\s+\S+){0,3}?\s+(?:mila|मिला|मिली)"
    r"|sab\s+mila|सब\s+मिला|full\s+mila"
    r"|poora\s+ration|pura\s+ration|पूरा\s+राशन",
    re.IGNORECASE,
)

# Complaint patterns, most specific first. The quote stored is the match.
EXCUSE_RES: list[tuple[str, re.Pattern[str]]] = [
    (
        "scale_broken",
        re.compile(r"kaanta|kanta|कांटा|tarazu|तराजू|weighing scale", re.IGNORECASE),
    ),
    (
        "epos_down",
        re.compile(r"e-?pos|machine\s+band|मशीन\s+बंद|machine\s+kharab", re.IGNORECASE),
    ),
    (
        "name_missing",
        re.compile(
            r"naam\s+nahi|naam\s+nahin|नाम\s+नहीं|name\s+missing|list\s+mein\s+nahi",
            re.IGNORECASE,
        ),
    ),
    (
        "stock_not_arrived",
        re.compile(
            r"stock\s+(?:nahi|nahin|not)|maal\s+nahi\s+aaya|anaj\s+nahi\s+aaya|"
            r"ration\s+nahi\s+aaya|स्टॉक\s+नहीं",
            re.IGNORECASE,
        ),
    ),
    (
        "deferred_stock",
        re.compile(
            r"agle\s+mahine|agle\s+mahina|agale\s+mahine|next\s+month|अगले\s+महीने|baad\s+mein|बाद\s+में",
            re.IGNORECASE,
        ),
    ),
]


def _parse_token(token: str) -> float | None:
    key = token.strip().lower()
    if key in NUMBER_WORDS:
        return float(NUMBER_WORDS[key])
    # Devanagari keys are not lower-cased by str.lower in a useful way, but
    # they are stored as-is and also checked before lower.
    if token.strip() in NUMBER_WORDS:
        return float(NUMBER_WORDS[token.strip()])
    try:
        return float(token)
    except ValueError:
        return None


def _first_number(chunk: str) -> tuple[float, str] | None:
    match = re.search(NUMBER_RE, chunk, flags=re.IGNORECASE)
    if not match:
        return None
    value = _parse_token(match.group(0))
    if value is None:
        return None
    return value, match.group(0)


def _numbers_in(chunk: str) -> list[tuple[float, str]]:
    found = []
    for match in re.finditer(NUMBER_RE, chunk, flags=re.IGNORECASE):
        value = _parse_token(match.group(0))
        if value is not None:
            found.append((value, match.group(0)))
    return found


def _plausible_range(lo: float, hi: float, sep: str) -> bool:
    """A hyphen is always a range. A space or joining word is one only when
    the first number is smaller and the gap is at most 5 kg.

    That keeps "barah terah" and "12 se 13" as [12, 13], and leaves
    "4 20 किलो" as a single quantity of 20.
    """
    if re.search(r"[-–—]", sep):
        return True
    return lo < hi and (hi - lo) <= 5


def _kilo_near(text: str, start: int, end: int, window: int = 16) -> bool:
    left = max(0, start - window)
    right = min(len(text), end + window)
    return re.search(KILO_RE, text[left:right], flags=re.IGNORECASE) is not None


def parse_ration_rules(transcript: str) -> RationExtraction:
    """Deterministic Hindi/Hinglish parser.

    Handles the demo sentence exactly:
    "Chaar logon ka card hai, par dealer ne sirf barah-terah kilo diya
    aur bola baaki agle mahine."
    → members 4, received [12, 13], excuse deferred_stock.
    Card type stays unknown unless the utterance names PHH or AAY.
    The call pipeline fills the card from the ration-card register.
    """
    text = transcript or ""
    evidence: dict[str, str] = {}

    card_type: CardType = "unknown"
    aay = CARD_AAY_RE.search(text)
    phh = CARD_PHH_RE.search(text)
    if aay:
        card_type = "AAY"
        evidence["card_type"] = aay.group(0)
    elif phh:
        card_type = "PHH"
        evidence["card_type"] = phh.group(0)

    members: int | None = None
    member_match = MEMBER_RE.search(text)
    if member_match:
        parsed = _first_number(member_match.group(0))
        if parsed is not None:
            members = int(parsed[0])
            evidence["members"] = member_match.group(0)

    received: tuple[float, float] | None = None
    received_quote: str | None = None

    lag = LAG_RE.search(text)
    if lag:
        parsed = _first_number(lag.group(0))
        if parsed is not None:
            n = parsed[0]
            received = (n - 1.0, n + 1.0)
            received_quote = lag.group(0)

    if received is None:
        for pair in PAIR_RE.finditer(text):
            nums = _numbers_in(pair.group(0))
            if len(nums) < 2:
                continue
            if not _plausible_range(nums[0][0], nums[1][0], pair.group("sep")):
                continue
            if not _kilo_near(text, pair.start(), pair.end()) and not re.search(
                KILO_RE, pair.group(0), flags=re.IGNORECASE
            ):
                continue
            lo, hi = sorted((nums[0][0], nums[1][0]))
            received = (lo, hi)
            received_quote = pair.group(0)
            break

    if received is None:
        of = AADHA_OF_RE.search(text)
        if of:
            parsed = _first_number(of.group(0))
            if parsed is not None:
                half = parsed[0] / 2.0
                received = (half, half)
                received_quote = of.group(0)
        else:
            aadha = AADHA_RE.search(text)
            if aadha and _kilo_near(text, aadha.start(), aadha.end()):
                nums = _numbers_in(aadha.group(0))
                if nums:
                    half = nums[0][0] / 2.0
                    received = (half, half)
                else:
                    received = (0.5, 0.5)
                received_quote = aadha.group(0)

    if received is None:
        single = SINGLE_RE.search(text)
        if single:
            parsed = _first_number(single.group(0))
            if parsed is not None:
                received = (parsed[0], parsed[0])
                received_quote = single.group(0)

    if received is not None and received_quote:
        lo, hi = received
        if hi < lo:
            lo, hi = hi, lo
        received = (float(lo), float(hi))
        evidence["received_kg"] = received_quote

    received_full: bool | None = None
    full = FULL_RE.search(text)
    excuse: Excuse = "other"
    excuse_quote: str | None = None
    for name, pattern in EXCUSE_RES:
        match = pattern.search(text)
        if match:
            excuse = name  # type: ignore[assignment]
            excuse_quote = match.group(0)
            break
    if excuse == "other" and full:
        excuse = "none"
        excuse_quote = full.group(0)
        received_full = True
        evidence["received_full"] = full.group(0)
    elif full and excuse == "other":
        received_full = True
        evidence["received_full"] = full.group(0)
    if excuse_quote and excuse not in ("other",):
        evidence["excuse"] = excuse_quote

    confidence = 0.35
    if members is not None:
        confidence += 0.2
    if received is not None or received_full:
        confidence += 0.25
    if excuse != "other":
        confidence += 0.15
    confidence = round(min(0.95, confidence), 2)

    extraction = RationExtraction(
        card_type=card_type,
        members=members,
        received_kg=received,
        received_full=received_full,
        excuse=excuse,
        evidence=evidence,
        confidence=confidence,
    )
    return validate_evidence(text, extraction)


def validate_evidence(transcript: str, extraction: RationExtraction) -> RationExtraction:
    """Drop any field whose evidence quote is not a literal substring.

    Missing evidence is treated the same as a quote that is not in the
    transcript: the field goes back to empty (unknown / null / other).
    """
    data = extraction.model_dump()
    evidence = dict(data.get("evidence") or {})
    kept: dict[str, str] = {}
    for field, quote in evidence.items():
        if isinstance(quote, str) and quote and quote in transcript:
            kept[field] = quote

    def drop(field: str) -> None:
        if field == "card_type":
            data["card_type"] = "unknown"
        elif field == "members":
            data["members"] = None
        elif field == "received_kg":
            data["received_kg"] = None
        elif field == "received_full":
            data["received_full"] = None
        elif field == "excuse":
            data["excuse"] = "other"

    for field in ("card_type", "members", "received_kg", "received_full", "excuse"):
        value = data.get(field)
        empty = value in (None, "unknown", "other")
        if field == "received_full" and value is None:
            empty = True
        if field == "excuse" and value == "other":
            empty = True
        if field == "card_type" and value == "unknown":
            empty = True
        if empty:
            continue
        if field not in kept:
            drop(field)
    data["evidence"] = {field: kept[field] for field in kept if data.get(field) not in (None, "unknown", "other")}
    if data.get("received_kg") is not None:
        lo, hi = data["received_kg"]
        lo_f, hi_f = float(lo), float(hi)
        if hi_f < lo_f:
            lo_f, hi_f = hi_f, lo_f
        data["received_kg"] = (lo_f, hi_f)
    data["confidence"] = float(min(1.0, max(0.0, data.get("confidence") or 0.0)))
    return RationExtraction(**data)


def llm_provider() -> str:
    """Which extractor /api/health should report."""
    if os.getenv("GEMINI_API_KEY"):
        return "gemini"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    return "rules"


def _from_payload(payload: dict) -> RationExtraction:
    received = payload.get("received_kg")
    if isinstance(received, list) and len(received) == 2:
        payload = {**payload, "received_kg": (float(received[0]), float(received[1]))}
    return RationExtraction(**payload)


def _gemini(transcript: str) -> RationExtraction:
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    key = os.environ["GEMINI_API_KEY"]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    body = {
        "systemInstruction": {"parts": [{"text": EXTRACTION_SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": transcript}]}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
            "responseSchema": RATION_JSON_SCHEMA,
        },
    }
    response = httpx.post(url, json=body, timeout=30.0)
    response.raise_for_status()
    data = response.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return _from_payload(json.loads(text))


def _openai(transcript: str) -> RationExtraction:
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    key = os.environ["OPENAI_API_KEY"]
    body = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": transcript},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "RationExtraction", "strict": True, "schema": RATION_JSON_SCHEMA},
        },
    }
    response = httpx.post(
        "https://api.openai.com/v1/chat/completions",
        json=body,
        headers={"Authorization": f"Bearer {key}"},
        timeout=30.0,
    )
    response.raise_for_status()
    text = response.json()["choices"][0]["message"]["content"]
    return _from_payload(json.loads(text))


def extract_ration(transcript: str, provider: str | None = None) -> tuple[RationExtraction, str]:
    """Extract, falling back to the rule parser if the LLM fails or has no key.

    Returns the extraction and the provider that actually produced it
    (``gemini``, ``openai``, or ``rules``).
    """
    chosen = provider or llm_provider()
    if chosen in ("gemini", "openai"):
        try:
            raw = _gemini(transcript) if chosen == "gemini" else _openai(transcript)
            checked = validate_evidence(transcript, raw)
            return checked, chosen
        except Exception:
            return parse_ration_rules(transcript), "rules"
    return parse_ration_rules(transcript), "rules"
