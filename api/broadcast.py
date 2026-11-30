"""Tiny in-process fan-out for Server-Sent Events."""

from __future__ import annotations

import asyncio


class Broker:
    def __init__(self) -> None:
        self.queues: list[asyncio.Queue] = []
        self.loop: asyncio.AbstractEventLoop | None = None

    def publish(self, event: str, data: dict | None = None) -> None:
        payload = {"event": event, "data": data or {}}
        loop = self.loop
        if loop is None:
            return
        for queue in list(self.queues):
            loop.call_soon_threadsafe(queue.put_nowait, payload)


broker = Broker()
