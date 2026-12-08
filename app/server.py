"""FastAPI app: call console API, streaming TTS, and the static web UI.

Run:  .venv/bin/uvicorn app.server:app --port 8765
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import edge_tts
from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .agent import TextAgent, pool_status, text_models
from .data import get_store
from .data_health import data_health
from . import memory
from .live import LIVE_MODEL, relay
from .planner import build_brief, build_queue
from .session import OUTPUT_DIR, CallSession

WEB = Path(__file__).resolve().parent.parent / "web"
app = FastAPI(title="Marico AI Telecaller")
app.mount("/static", StaticFiles(directory=WEB), name="static")

CALLS: dict[str, tuple[CallSession, TextAgent | None]] = {}   # agent is None for live calls

VOICE_HI = "hi-IN-MadhurNeural"
VOICE_EN = "en-IN-PrabhatNeural"


def state(s: CallSession, a: TextAgent | None = None, last: dict | None = None) -> dict:
    return {
        "call_id": s.call_id, "retailer_id": s.retailer.retailer_id, "mode": s.mode,
        "identity_verified": s.identity_verified, "order_status": s.order_status, "cart": s.cart(),
        "order": s.order_record, "events": [asdict(e) for e in s.events], "transcript": s.transcript,
        "outcome": s.outcome, "summary": s.summary, "ended": s.ended,
        "last_turn": last, "model": a.model_used if a else (LIVE_MODEL if s.mode == "live" else None),
        "clock": s.clock.strftime("%H:%M"),
    }


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/meta")
def meta():
    st = get_store()
    return {"as_of": st.as_of.isoformat(), "models": text_models(), "live_model": LIVE_MODEL, "voices": [VOICE_HI, VOICE_EN],
            "counts": {"retailers": len(st.retailers), "skus": len(st.products),
                       "history_rows": sum(len(v) for v in st.history.values()), "inventory_rows": len(st.stock)}}


@app.get("/api/data-health")
def health():
    return data_health(get_store())


@app.get("/api/queue")
def queue():
    return [asdict(e) for e in build_queue(get_store(), memory.load_calls(OUTPUT_DIR))]


@app.get("/api/retailers/{rid}")
def retailer(rid: str):
    st = get_store()
    if rid not in st.retailers:
        raise HTTPException(404, "unknown retailer")
    r = st.retailer(rid)
    b = build_brief(st, rid, memory.load_calls(OUTPUT_DIR).get(rid))
    return {"retailer": {**r.__dict__, "window": list(r.window), "do_not_call": r.do_not_call or b.dnc_requested},
            "brief": b.to_dict()}


class StartCall(BaseModel):
    retailer_id: str
    mode: str = "voice"          # "live" (Gemini Live speech-to-speech) | "voice" (browser STT + TTS) | "text"
    clock: str | None = None     # "HH:MM" simulated time of day


@app.post("/api/calls")
def start_call(req: StartCall):
    st = get_store()
    if req.retailer_id not in st.retailers:
        raise HTTPException(404, "unknown retailer")
    r = st.retailer(req.retailer_id)
    if r.do_not_call:
        raise HTTPException(403, f"{r.name} is on the Do-Not-Call list. The dialler never places this call.")
    clock = None
    if req.clock:
        h, m = map(int, req.clock.split(":"))
        clock = datetime.now().replace(hour=h, minute=m, second=0)
    s = CallSession(st, req.retailer_id, mode=req.mode, clock=clock)
    if s.brief.dnc_requested:
        raise HTTPException(403, f"{r.name} asked not to be called again in an earlier call. The dialler never places this call.")
    a, opening = None, None
    if req.mode != "live":            # live: the model speaks the opening itself once the socket connects
        a = TextAgent(s)
        opening = a.start()
    CALLS[s.call_id] = (s, a)
    start, end = r.window
    mins = s.clock.hour * 60 + s.clock.minute
    warnings = [] if start <= mins < end else [
        f"Outside the retailer's preferred window {r.calling_window} - in production this call would be "
        f"scheduled for the window. Placed now for the demo."]
    cb = s.brief.pending_callback
    if cb and s.clock < datetime.fromisoformat(cb["scheduled_for"]):
        warnings.append(f"{r.name} asked {cb['asked']} to be called back on {cb['say_it_as']} - in production the "
                        f"dialler waits until then. Placed now for the demo; the agent knows about it.")
    return {**state(s, a), "opening": opening, "window_warning": " ".join(warnings) or None}


class Say(BaseModel):
    text: str


@app.post("/api/calls/{call_id}/say")
def say(call_id: str, req: Say):
    if call_id not in CALLS:
        raise HTTPException(404, "unknown call")
    s, a = CALLS[call_id]
    if s.ended:
        raise HTTPException(409, "call already ended")
    if a is None:
        raise HTTPException(409, "live call: send typed turns over the call's websocket")
    try:
        turn = a.reply(req.text.strip())
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    return state(s, a, turn)


@app.post("/api/calls/{call_id}/hangup")
def hangup(call_id: str):
    if call_id not in CALLS:
        raise HTTPException(404, "unknown call")
    s, a = CALLS[call_id]
    if not s.ended:
        s.end_call("no_order" if s.order_status != "confirmed" else "order_placed", "Call disconnected.")
    return state(s, a)


@app.websocket("/ws/calls/{call_id}/live")
async def live_call(ws: WebSocket, call_id: str):
    if call_id not in CALLS or CALLS[call_id][0].ended:
        await ws.close(code=4404)
        return
    s, _ = CALLS[call_id]
    await relay(ws, s, lambda: state(s))


@app.get("/api/models")
def models():
    """Free-tier model pool and which models are currently benched (rate-limited / overloaded)."""
    return {"text_pool": pool_status(), "live_model": LIVE_MODEL}


@app.get("/api/calls/{call_id}")
def get_call(call_id: str):
    if call_id in CALLS:
        s, a = CALLS[call_id]
        return state(s, a)
    f = OUTPUT_DIR / "calls" / f"{Path(call_id).name}.json"     # finished call from disk (replay)
    if not f.exists():
        raise HTTPException(404, "unknown call")
    c = json.loads(f.read_text())
    return {**c, "cart": c["cart"], "events": c["events"], "ended": True, "last_turn": None, "model": None,
            "clock": c["simulated_clock"][11:16]}


@app.get("/api/outputs")
def outputs():
    """Everything the agent produced across calls: the integration feed for the distributor OMS / CRM."""
    calls = []
    for f in sorted((OUTPUT_DIR / "calls").glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        c = json.loads(f.read_text())
        calls.append({k: c[k] for k in ("call_id", "retailer_id", "retailer_name", "outcome", "order_status",
                                        "summary", "started_at")} | {
            "order_value_inr": (c.get("order") or {}).get("order_value_inr", 0),
            "events": [e["type"] for e in c.get("events", [])]})
    orders = [c for c in calls if c["order_status"] == "confirmed"]
    return {"calls": calls, "kpis": {
        "calls": len(calls), "orders": len(orders),
        "conversion": round(len(orders) / len(calls), 2) if calls else 0,
        "order_value_inr": sum(c["order_value_inr"] for c in orders),
        "avg_order_value_inr": round(sum(c["order_value_inr"] for c in orders) / len(orders)) if orders else 0,
        "callbacks": sum("callback" in c["events"] for c in calls),
        "escalations": sum("escalation" in c["events"] for c in calls)}}


@app.post("/api/reset")
def reset_demo():
    """Start a clean demo: move saved calls and orders to outputs/archive/<time>/ (nothing is deleted).

    The agent's memory of earlier calls is read from those files, so it starts empty too."""
    if any(not s.ended for s, _ in CALLS.values()):
        raise HTTPException(409, "A call is still in progress. Hang up first.")
    dest = OUTPUT_DIR / "archive" / datetime.now().strftime("%Y%m%d-%H%M%S")
    moved = 0
    for sub in ("calls", "orders"):
        files = list((OUTPUT_DIR / sub).glob("*.json"))
        if files:
            (dest / sub).mkdir(parents=True, exist_ok=True)
            for f in files:
                f.rename(dest / sub / f.name)
            moved += len(files) if sub == "calls" else 0
    CALLS.clear()
    st = get_store()                 # the archived calls take their memory with them, including any opt-outs
    for r in st.retailers.values():
        r.do_not_call = r.retailer_id in st.dnc_in_data
    return {"archived_calls": moved, "archive": str(dest.relative_to(OUTPUT_DIR.parent)) if moved else None}


_DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def clean_for_speech(text: str) -> str:
    t = re.sub(r"[*_#`>\[\]]", "", text)
    t = re.sub(r"\bRs\.?\s*", "₹", t)
    return t.strip()


@app.get("/api/tts")
async def tts(text: str, voice: str | None = None):
    """Stream MP3 as it is synthesised so playback starts on the first chunk."""
    t = clean_for_speech(text)
    if not t:
        raise HTTPException(400, "empty text")
    v = voice or (VOICE_HI if _DEVANAGARI.search(t) else VOICE_EN)

    async def gen():
        async for ch in edge_tts.Communicate(t, v, rate="+8%").stream():
            if ch["type"] == "audio":
                yield ch["data"]

    return StreamingResponse(gen(), media_type="audio/mpeg", headers={"Cache-Control": "no-store"})
