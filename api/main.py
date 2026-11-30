"""PeopleScale API. Models live here; the browser only renders them."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from broadcast import broker
from db import init_db, rebuild, session
from engines.extract import llm_provider
from engines.scan import ScanPoint, kulldorff_scan
from services.calls import answer_call, complete_call, start_call
from services.district import snapshot
from services.voice import sarvam_configured, synthesize, transcribe
from sim.simulate_router import ensure_results


@asynccontextmanager
async def lifespan(_app: FastAPI):
    broker.loop = asyncio.get_running_loop()
    init_db()
    ensure_results()
    yield


app = FastAPI(title="PeopleScale", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _tau(tau: float) -> float:
    if not 0 < tau < 1:
        raise HTTPException(400, "tau must be between 0 and 1")
    return tau


class CallStart(BaseModel):
    household_id: str
    language: str | None = None


class CallAnswer(BaseModel):
    step: str
    transcript: str


class SpeechBody(BaseModel):
    text: str
    language: str = "hi"


@app.get("/api/health")
def health():
    return {
        "stt": "sarvam" if sarvam_configured() else "browser",
        "llm": llm_provider(),
    }


@app.get("/api/units")
def units(tau: float = 0.3):
    with session() as db:
        return snapshot(db, _tau(tau)).payload()


@app.get("/api/units/{unit_id}")
def unit_detail(unit_id: str, tau: float = 0.3):
    with session() as db:
        detail = snapshot(db, _tau(tau)).unit_detail(unit_id)
    if detail is None:
        raise HTTPException(404, "unit not found")
    return detail


@app.get("/api/queue")
def queue(tau: float = 0.3, limit: int = Query(5, ge=1, le=30)):
    with session() as db:
        return snapshot(db, _tau(tau)).queue(limit)


@app.get("/api/blocks")
def blocks(tau: float = 0.3):
    with session() as db:
        return snapshot(db, _tau(tau)).blocks_payload()


@app.get("/api/rr")
def rr(scope: str = "district", block: str | None = None, tau: float = 0.3):
    if scope not in ("district", "block"):
        raise HTTPException(400, "scope must be district or block")
    with session() as db:
        try:
            return snapshot(db, _tau(tau)).rr(scope, block)
        except KeyError:
            raise HTTPException(400, "unknown block")


@app.get("/api/sim")
def sim():
    return ensure_results()


@app.get("/api/scan")
def scan(tau: float = 0.3):
    with session() as db:
        rows = snapshot(db, _tau(tau)).rows
    points = [
        ScanPoint(unit_id=row["id"], x=row["x"], y=row["y"], k=row["k"], n=row["n"])
        for row in rows
        if row["type"] == "fair_price_shop" and row["n"] > 0
    ]
    return kulldorff_scan(points)


@app.post("/api/calls")
def create_call(body: CallStart):
    with session() as db:
        try:
            return start_call(db, body.household_id, body.language)
        except LookupError:
            raise HTTPException(404, "household not found")
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@app.post("/api/calls/{call_id}/answer")
def post_answer(call_id: str, body: CallAnswer):
    with session() as db:
        try:
            return answer_call(db, call_id, body.step, body.transcript)
        except LookupError:
            raise HTTPException(404, "call not found")
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@app.post("/api/calls/{call_id}/complete")
def post_complete(call_id: str, tau: float = 0.3):
    with session() as db:
        try:
            return complete_call(db, call_id, _tau(tau))
        except LookupError:
            raise HTTPException(404, "call not found")
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@app.post("/api/voice/stt")
async def voice_stt(file: UploadFile = File(...), language: str = Form("hi")):
    if not sarvam_configured():
        raise HTTPException(503, "Sarvam key is not configured")
    content = await file.read()
    try:
        transcript = transcribe(content, file.filename or "audio.webm", file.content_type or "audio/webm", language)
    except Exception:
        raise HTTPException(502, "Sarvam speech-to-text failed")
    return {"transcript": transcript}


@app.post("/api/voice/tts")
def voice_tts(body: SpeechBody):
    if not sarvam_configured():
        raise HTTPException(503, "Sarvam key is not configured")
    try:
        audio = synthesize(body.text, body.language)
    except Exception:
        raise HTTPException(502, "Sarvam text-to-speech failed")
    return Response(content=audio, media_type="audio/wav")


@app.get("/api/stream")
async def stream():
    queue: asyncio.Queue = asyncio.Queue()
    broker.queues.append(queue)

    async def events():
        try:
            yield "retry: 2000\n\n"
            while True:
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                yield f"event: {payload['event']}\ndata: {json.dumps(payload['data'])}\n\n"
        finally:
            if queue in broker.queues:
                broker.queues.remove(queue)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/reset")
def reset():
    rebuild()
    broker.publish("unit_updated", {})
    broker.publish("queue_updated", {})
    return {"ok": True}
