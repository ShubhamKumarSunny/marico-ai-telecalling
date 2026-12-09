"""Live speech-to-speech mode: browser mic <-> this relay <-> Gemini Live (native audio, free tier).

Same system prompt, same 13 tools and the same deterministic guard rails as the text agent: the model only
talks and decides; every stock check, order line, read-back and confirmation still goes through CallSession.

Browser protocol on /ws/calls/{call_id}/live
  browser -> server : binary = PCM16 mono 16 kHz mic audio
                      text   = {"type": "text", "text": ...} (typed retailer turn) | {"type": "hangup"}
  server  -> browser: binary = PCM16 mono 24 kHz agent audio
                      text   = {"type": "transcript", "role": "agent"|"retailer", "delta": ...}
                               {"type": "tools", "tools": [...], "state": {...}}
                               {"type": "interrupted"} | {"type": "latency", "s": 1.2}
                               {"type": "turn_complete", "state": {...}} | {"type": "ended", "state": {...}}
                               {"type": "flush_audio"} (stop playing queued agent audio)
                               {"type": "error", "message": ...}
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from typing import Callable

from fastapi import WebSocket, WebSocketDisconnect
from google import genai
from google.genai import types

from .agent import api_key, function_declarations
from .prompts import opening_line, system_prompt
from .session import CallSession
from .tools import (dropped_items, dropped_items_check, claims_add, leaked_call_check, leaked_calls, run_tool,
                    strip_leaked_calls, unconfirmed_claim, UNCONFIRMED_CHECK, UNRECORDED_ADD_CHECK, unrecorded_add,
                    unlogged_handoff, UNLOGGED_HANDOFF_CHECK, spoken_readback, READBACK_CHECK)

log = logging.getLogger("live")

LIVE_MODEL = os.getenv("LIVE_MODEL", "gemini-4-live")
LIVE_VOICE = os.getenv("LIVE_VOICE", "Puck")
HOLD_CAP_BYTES = 6 * 48000      # at most 6 s of agent audio is held while deciding whether it is a repeat

VOICE_ADDENDUM = """
# Voice channel (this overrides anything above about text or speech recognition)
- You are speaking on a live phone line and hear the retailer's own voice. Talk like a friendly Indian salesman: natural pace, warm, short turns.
- Say quantities and rupees the way a shopkeeper says them aloud. Never speak SKU codes, tool names or anything technical.
- If you could not clearly hear a product or a number (noise, cut-off, mumbling), ask them to repeat it. Never guess.
- If the retailer starts talking while you speak, stop and listen.
- Tools come BEFORE words. When the retailer names an item or a quantity, call search_products / set_order_item first
  and speak only after the result is back. Never say an item is added, noted or "लिख लिया" before set_order_item has
  returned ok - the tool may refuse it (stock limit, unclear unit).
- Use the tools silently. Do not announce that you are checking unless it takes a moment, and then say only a few words.
- Finish each turn with one clear question or statement, then stop and let the retailer talk. Do not add a second part
  to your turn after a pause.
"""

_client: genai.Client | None = None


def live_client() -> genai.Client:
    global _client
    if _client is None:   # Live needs its own client: the text client's timeout/retry options break the websocket
        _client = genai.Client(api_key=api_key(), http_options=types.HttpOptions(api_version="v1beta"))
    return _client


def live_config(s: CallSession) -> types.LiveConnectConfig:
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=system_prompt(s) + VOICE_ADDENDUM,
        tools=[types.Tool(function_declarations=function_declarations())],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=LIVE_VOICE))),
    )


async def relay(ws: WebSocket, s: CallSession, state: Callable[[], dict]):
    """Bridge one browser call to one Gemini Live session until either side hangs up or the agent ends the call."""
    await ws.accept()

    async def send(obj: dict):
        await ws.send_text(json.dumps(obj, ensure_ascii=False, default=str))

    turn = {"retailer": "", "agent": "", "tools": [], "heard_at": None, "first_audio": False, "interrupted": False,
            "spoke_after_tools": True, "hold": False, "pre": "", "post": "", "held": [], "held_bytes": 0,
            "dropped": False}
    latencies: list[float] = []
    # last_spoken: the previous spoken agent turn; repeat: dropping a generation that repeats it;
    # checks: corrections sent because the agent said "noted" but the cart did not change
    ctl = {"last_spoken": "", "repeat": False, "checks": 0}

    def _norm(x: str) -> str:
        return re.sub(r"[\s.,!?।'\"-]+", "", x.lower())

    def is_repeat() -> bool:
        """Gemini Live occasionally generates its last reply a second time with no new input in between."""
        a = _norm(turn["agent"])
        return (len(a) >= 20 and not turn["retailer"].strip() and not turn["tools"]
                and _norm(ctl["last_spoken"]).startswith(a))

    def _words(x: str) -> list[str]:
        return re.sub(r"[.,!?।'\"\-–—:;…]", " ", x.lower()).split()

    def repeats_pre(post: str, pre: str) -> bool:
        """Most of the post-tool words were already said before the tool call."""
        w, seen = _words(post), set(_words(pre))
        return bool(w) and sum(x in seen for x in w) / len(w) >= 0.6

    async def settle_hold(interrupted: bool):
        """The agent spoke before a tool call; decide whether what it says after the result is just a repeat.
        Gemini Live sometimes says "added" first, then says it again once set_order_item returns."""
        held, post = turn["held"], turn["post"]
        turn.update(hold=False, held=[], held_bytes=0, post="")
        if interrupted:          # the retailer cut in before any of it played
            return
        tools_ok = all(r["result"].get("ok", True) is not False and "error" not in r["result"] for r in turn["tools"])
        if post.strip() and tools_ok and repeats_pre(post, turn["pre"]):
            turn["dropped"] = True
            s.note_guard("dropped a repeat of what the agent said before the tool call")
            log.info("dropping a post-tool repeat: %s", post[:80])
            return
        for kind, x in held:
            if kind == "audio":
                await ws.send_bytes(x)
            else:
                await send({"type": "transcript", "role": "agent", "delta": x})
        turn["agent"] += post

    def flush():
        """Write the finished turn into the call transcript (retailer first, then the agent with its tool calls)."""
        if turn["retailer"].strip():
            s.log("retailer", turn["retailer"].strip())
        if turn["agent"].strip() or turn["tools"]:
            text = strip_leaked_calls(turn["agent"]).strip() + (" [interrupted]" if turn["interrupted"] else "")
            last = s.transcript[-1] if s.transcript else None
            if last and last["role"] == "agent" and not turn["retailer"].strip():   # agent kept talking after a tool
                last["text"] = f"{last['text']} {text}".strip()
                last["tools"] = last.get("tools", []) + turn["tools"]
            else:
                s.log("agent", text)
                s.transcript[-1]["tools"] = turn["tools"]
            if turn["agent"].strip():
                ctl["last_spoken"] = turn["agent"].strip()
        turn.update(retailer="", agent="", tools=[], heard_at=None, first_audio=False, interrupted=False,
                    spoke_after_tools=True, hold=False, pre="", post="", held=[], held_bytes=0, dropped=False)

    async def upstream(session):
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                return
            if msg.get("bytes"):
                await session.send_realtime_input(audio=types.Blob(data=msg["bytes"], mime_type="audio/pcm;rate=16000"))
            elif msg.get("text"):
                d = json.loads(msg["text"])
                if d.get("type") == "hangup":
                    return
                if d.get("type") == "text" and d.get("text", "").strip():
                    turn["retailer"] += d["text"].strip() + " "
                    s.hear(d["text"].strip() + " ")
                    turn["heard_at"] = time.time()
                    await session.send_realtime_input(text=d["text"].strip())

    async def watchdog():
        """Hang up a few seconds after end_call even if the model never speaks its goodbye."""
        while not s.ended:
            await asyncio.sleep(0.5)
        await asyncio.sleep(8)

    async def downstream(session):
        while True:
            async for m in session.receive():
                if m.tool_call and log.isEnabledFor(logging.DEBUG):
                    log.debug("%.2f tool_call %s", time.time(), [fc.name for fc in m.tool_call.function_calls or []])
                if m.tool_call:
                    results = []
                    for fc in m.tool_call.function_calls or []:
                        args = dict(fc.args or {})
                        result = run_tool(s, fc.name, args)
                        turn["tools"].append({"tool": fc.name, "args": args, "result": result})
                        results.append(types.FunctionResponse(id=fc.id, name=fc.name, response=result))
                    turn["spoke_after_tools"] = False
                    # Said "added" before set_order_item ran: hold what follows the result, in case it says it again
                    if (not turn["hold"] and claims_add(turn["agent"])
                            and any(fc.name == "set_order_item" for fc in m.tool_call.function_calls or [])):
                        turn.update(hold=True, pre=turn["agent"])
                    await session.send_tool_response(function_responses=results)
                    await send({"type": "tools", "tools": turn["tools"][-len(results):], "state": state()})
                sc = m.server_content
                if sc is None:
                    continue
                if log.isEnabledFor(logging.DEBUG):
                    log.debug("%.2f in=%r out=%r audio=%s interrupted=%s gen_complete=%s turn_complete=%s", time.time(),
                              sc.input_transcription and sc.input_transcription.text,
                              sc.output_transcription and sc.output_transcription.text,
                              bool(sc.model_turn), sc.interrupted, sc.generation_complete, sc.turn_complete)
                if sc.input_transcription and sc.input_transcription.text:
                    turn["retailer"] += sc.input_transcription.text
                    s.hear(sc.input_transcription.text)
                    turn["heard_at"] = time.time()
                    await send({"type": "transcript", "role": "retailer", "delta": sc.input_transcription.text})
                if sc.model_turn:
                    for p in sc.model_turn.parts or []:
                        if p.inline_data and p.inline_data.data and turn["hold"]:
                            turn["held"].append(("audio", p.inline_data.data))
                            turn["held_bytes"] += len(p.inline_data.data)
                        elif p.inline_data and p.inline_data.data and turn["dropped"]:
                            pass
                        elif p.inline_data and p.inline_data.data and not ctl["repeat"]:
                            if not turn["first_audio"] and turn["heard_at"]:
                                latencies.append(round(time.time() - turn["heard_at"], 2))
                                await send({"type": "latency", "s": latencies[-1]})
                            turn["first_audio"] = True
                            await ws.send_bytes(p.inline_data.data)
                if sc.output_transcription and sc.output_transcription.text and (turn["hold"] or turn["dropped"]):
                    turn["spoke_after_tools"] = True
                    if turn["hold"]:
                        turn["post"] += sc.output_transcription.text
                        turn["held"].append(("text", sc.output_transcription.text))
                elif sc.output_transcription and sc.output_transcription.text:
                    turn["agent"] += sc.output_transcription.text
                    turn["spoke_after_tools"] = True
                    if not ctl["repeat"] and is_repeat():
                        ctl["repeat"] = True        # stop forwarding it and silence what the phone already queued
                        log.info("dropping a repeated agent turn: %s", turn["agent"][:80])
                        await send({"type": "flush_audio"})
                    if not ctl["repeat"]:
                        await send({"type": "transcript", "role": "agent", "delta": sc.output_transcription.text})
                if turn["hold"] and (sc.generation_complete or sc.turn_complete or sc.interrupted
                                     or turn["held_bytes"] > HOLD_CAP_BYTES):
                    await settle_hold(bool(sc.interrupted))
                if ctl["repeat"] and (sc.turn_complete or sc.interrupted):
                    ctl["repeat"] = False
                    s.note_guard("dropped a repeated agent turn")
                    turn.update(agent="", first_audio=False, interrupted=False)
                    await send({"type": "turn_complete", "state": state()})
                    continue
                if sc.interrupted:
                    turn["interrupted"] = True
                    if any(t["tool"] == "read_back_order" for t in turn["tools"]):
                        # cut off mid read-back: they never heard the whole order, so it must be read again
                        # confirm_order now answers READ_BACK_REQUIRED, so the model reads the order again
                        s.invalidate_readback("retailer interrupted the read-back")
                    await send({"type": "interrupted"})
                if sc.turn_complete or sc.interrupted:
                    # A turn that only ran tools is not over: the spoken reply to the tool results follows
                    # (after end_call that is the goodbye; the watchdog closes the line if it never comes).
                    spoke = (turn["agent"].strip() or turn["dropped"]) and turn["spoke_after_tools"]
                    if s.ended and (spoke or sc.interrupted):
                        flush()
                        return
                    if sc.interrupted or spoke:
                        # Code checks what the agent said against what happened, and sends one correction:
                        # "confirmed" while the order is not; a tool call written as text; "added" with no order line
                        fix = None
                        if not sc.interrupted and ctl["checks"] < 3:
                            if unconfirmed_claim(turn["agent"], s):
                                fix = (UNCONFIRMED_CHECK, "agent said the order was confirmed but it was not")
                            elif names := leaked_calls(turn["agent"]):
                                fix = (leaked_call_check(names), f"agent wrote {', '.join(names)} as text, not a call")
                            elif dropped := dropped_items(turn["agent"], turn["tools"], s):
                                fix = (dropped_items_check(dropped), f"agent said {', '.join(dropped)} went in; it was refused")
                            elif spoken_readback(turn["agent"], turn["tools"], s):
                                fix = (READBACK_CHECK, "agent read the order out without read_back_order")
                            elif unrecorded_add(turn["agent"], turn["tools"]):
                                fix = (UNRECORDED_ADD_CHECK, "agent claimed an item was added but no order line changed")
                            elif unlogged_handoff(turn["agent"], turn["tools"], s):
                                fix = (UNLOGGED_HANDOFF_CHECK, "agent said the sales team has the request; nothing was recorded")
                        flush()
                        if sc.turn_complete:
                            await send({"type": "turn_complete", "state": state()})
                        if fix:
                            ctl["checks"] += 1
                            s.note_guard(fix[1])
                            log.info("%s, sending a correction", fix[1])
                            await session.send_realtime_input(text=fix[0])

    try:
        async with live_client().aio.live.connect(model=LIVE_MODEL, config=live_config(s)) as session:
            # The agent speaks first, with the same scripted opening as the other modes.
            await session.send_realtime_input(text=(
                "[The call has connected and the retailer just picked up. Say exactly this opening line, "
                f"then stop and wait for the reply: \"{opening_line(s)}\"]"))
            tasks = {asyncio.create_task(upstream(session)), asyncio.create_task(downstream(session)),
                     asyncio.create_task(watchdog())}
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
            for t in done:
                if t.exception() and not isinstance(t.exception(), WebSocketDisconnect):
                    raise t.exception()
    except Exception as e:      # connection refused, quota, network: tell the browser, keep the server up
        log.exception("live relay failed")
        try:
            await send({"type": "error", "message": f"Live voice error: {type(e).__name__}: {str(e)[:200]}"})
        except Exception:
            pass
    finally:
        flush()
        if s.ended:
            try:
                await send({"type": "ended", "state": state()})
            except Exception:
                pass
        if latencies:
            s.metrics["first_audio_after_transcript_s"] = latencies   # server-side estimate
        if not s.ended and len(s.transcript) > 0:
            s.end_call("no_order" if s.order_status != "confirmed" else "order_placed", "Call disconnected.")
        elif s.ended:
            s.save()      # include any transcript tail that arrived after end_call
        try:
            await ws.close()
        except Exception:
            pass
