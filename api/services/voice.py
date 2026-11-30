"""Sarvam proxy. Keys stay on the server.

Speech-to-text uses Saaras v4 (`saaras:v4`, mode `transcribe`) at
POST https://api.sarvam.ai/speech-to-text. Saarika v2.5 is deprecated;
Saaras with mode=transcribe is the current model and the one the docs
tell new integrations to call. Override with SARVAM_STT_MODEL.

Text-to-speech uses Bulbul v4 Flash at
POST https://api.sarvam.ai/text-to-speech. Hindi defaults to the
conversational speaker `ritu_hi_conversation`. Tamil uses
`gokul_ta_narration`, Kannada uses `chaitra_kn_conversation`.
The response field `audios[0]` is base64 audio.
"""

from __future__ import annotations

import base64
import os

import httpx

from scripts import bcp47

STT_URL = "https://api.sarvam.ai/speech-to-text"
TTS_URL = "https://api.sarvam.ai/text-to-speech"

SPEAKERS = {
    "hi-IN": "ritu_hi_conversation",
    "ta-IN": "gokul_ta_narration",
    "kn-IN": "chaitra_kn_conversation",
}


def sarvam_configured() -> bool:
    return bool(os.getenv("SARVAM_API_KEY"))


def transcribe(content: bytes, filename: str, content_type: str, language: str) -> str:
    key = os.environ["SARVAM_API_KEY"]
    lang = bcp47(language)
    model = os.getenv("SARVAM_STT_MODEL", "saaras:v4")
    data = {"model": model, "language_code": lang}
    # mode is part of the Saaras contract. Older model ids ignore it.
    if model.startswith("saaras"):
        data["mode"] = "transcribe"
    response = httpx.post(
        STT_URL,
        headers={"api-subscription-key": key},
        data=data,
        files={"file": (filename or "audio.webm", content, content_type or "audio/webm")},
        timeout=45.0,
    )
    response.raise_for_status()
    body = response.json()
    transcript = body.get("transcript") or ""
    return transcript


def synthesize(text: str, language: str) -> bytes:
    key = os.environ["SARVAM_API_KEY"]
    lang = bcp47(language)
    speaker = SPEAKERS[lang]
    if lang == "hi-IN":
        speaker = os.getenv("SARVAM_TTS_SPEAKER", speaker)
    payload = {
        "text": text[:2500],
        "language_code": lang,
        "model": os.getenv("SARVAM_TTS_MODEL", "bulbul:v4-flash"),
        "speaker": speaker,
        "pace": 1.0,
        "speech_sample_rate": 22050,
        "output_audio_codec": "wav",
    }
    response = httpx.post(
        TTS_URL,
        headers={"api-subscription-key": key, "Content-Type": "application/json"},
        json=payload,
        timeout=45.0,
    )
    response.raise_for_status()
    audios = response.json().get("audios") or []
    if not audios:
        raise RuntimeError("Sarvam TTS returned no audio")
    return base64.b64decode(audios[0])
