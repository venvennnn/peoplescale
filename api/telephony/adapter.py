"""Outbound telephony. The browser demo does not place a PSTN call.

Production is meant to run on Exotel. This module is the seam: the
browser handset is a demo of the same script, not a fake phone call.
"""

from typing import Protocol


class OutboundCallAdapter(Protocol):
    def place_call(self, phone_hash: str, script_id: str) -> str:
        """Place an outbound call. Returns the provider call id.

        `phone_hash` is a one-way hash. The adapter is the only place
        that would be allowed to see a real number, and it does not,
        in this prototype.
        """
        ...


class ExotelAdapter:
    """Stub for an Exotel outbound call.

    TODO: POST the call to the Exotel connect API with the hashed
    number resolved inside the provider account, not in this repo.
    TODO: point Exotel's status callback at a webhook that appends
    timings to the Call row.
    TODO: play the Hindi script through Exotel's audio prompt or a
    streamed Bulbul TTS file.
    TODO: receive the caller's speech as a recording URL and pass it
    to the same /api/voice/stt proxy the browser uses.
    """

    def place_call(self, phone_hash: str, script_id: str) -> str:
        raise NotImplementedError(
            "Browser demo of the phone call. Wire ExotelAdapter.place_call "
            "when a real outbound number is available."
        )
