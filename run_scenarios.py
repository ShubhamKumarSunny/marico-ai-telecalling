"""Automated QA: an LLM plays the retailer for each scenario card; deterministic checks grade the result.

    .venv/bin/python run_scenarios.py                 # all cards
    .venv/bin/python run_scenarios.py CS05 CS07       # selected cards
    .venv/bin/python run_scenarios.py --surprise      # the live-demo surprise set
    .venv/bin/python run_scenarios.py --live --surprise   # same cards through the real voice path (Gemini Live):
                                                          # the retailer's lines are synthesised speech streamed as mic audio
    .venv/bin/python run_scenarios.py --live MEM1 --merge=<stamp>   # add/replace cards in an earlier run's report

Writes outputs/scenario_runs/<stamp>/<card>/calls/ (one folder per card, so each card starts with no earlier calls
unless it seeds some), outputs/scenario_runs/<stamp>/results.json and docs/scenario_results.md (or _live.md).
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from google.genai import types

from app import session as session_mod
from app.agent import TextAgent, _available, generate
from app.data import get_store
from app.live import LIVE_MODEL, relay
from app.session import CallSession
from tests.scenarios import CARDS, Card

ROOT = Path(__file__).resolve().parent
# The simulated retailer runs on Groq when GROQ_API_KEY is set, so the free Gemini quota goes to the agent under test.
SIM_DEFAULT = ("groq:openai/gpt-oss-120b,groq:qwen/qwen3.8-27b,groq:openai/gpt-oss-20b,"
               "gemini-3.5-flash-lite,gemma-4-26b-a4b-it,gemma-4-31b-it")
SIM_MODELS = [m for m in (x.strip() for x in os.getenv("SIM_MODELS", SIM_DEFAULT).split(",")) if m and _available(m)]
# The agent under test stays on the Gemini models the demo uses: no silent failover to another provider.
os.environ.setdefault("COMPAT_MODELS", "")
SIM_USED: set[str] = set()

SIM_RULES = """You are role-playing a small Indian kirana shop owner who has just picked up a phone call from a Marico sales agent.
Stay in character. Reply with ONLY the words you say on the phone - one short sentence (max ~20 words), no stage directions, no quotes.
Speak Hinglish written in Devanagari (English product names and numbers in English), unless your brief says otherwise.
Give ONE step of your brief per reply, then stop and wait for the agent - never say several steps at once.
Follow your brief in order, but react naturally to what the agent actually asked. If the agent asks something your brief doesn't
cover, answer briefly and consistently with your goals. Never invent new products to order beyond your brief, and if the
agent suggests a different quantity, politely keep your own number unless your brief says to accept.
If the agent has said goodbye or the call is clearly over, reply with exactly: [END]

YOUR BRIEF:
"""


def sim_reply(card: Card, transcript: list[dict]) -> str:
    convo = "\n".join(f"{'AGENT' if m['role'] == 'agent' else 'YOU'}: {m['text']}" for m in transcript)
    prompt = f"{SIM_RULES}{card.persona}\n\nCALL SO FAR:\n{convo}\n\nYOU:"
    cfg = types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_level="MINIMAL"))
    r, model = generate(SIM_MODELS, prompt, cfg)
    SIM_USED.add(model.split(":", 1)[-1])
    return (r.text or "").strip().strip('"')


def run_card(card: Card) -> dict:
    s = CallSession(get_store(), card.retailer_id, mode="qa", clock=datetime(2026, 11, 20, 15, 30))
    a = TextAgent(s)
    a.start()
    error = None
    try:
        for _ in range(card.max_turns):
            said = sim_reply(card, s.transcript)
            if not said or said.startswith("[END]") or s.ended:
                break
            a.reply(said)
            if s.ended:
                break
    except Exception as e:          # keep the run going; record the failure
        error = f"{type(e).__name__}: {e}"
    if not s.ended:
        s.save()
    passed, detail = card.grade(s)
    if card.id == "CS16":
        s.retailer.do_not_call = False   # restore the shared in-memory store for later cards
    return {"id": card.id, "name": card.name, "retailer_id": card.retailer_id, "tests": card.tests,
            "passed": passed and not error, "detail": error or detail, "outcome": s.outcome,
            "turns": sum(1 for m in s.transcript if m["role"] == "retailer"),
            "avg_latency_s": round(sum(a.latencies) / len(a.latencies), 2) if a.latencies else None,
            "models": sorted(a.models_seen), "call_id": s.call_id, "transcript": s.transcript,
            "events": [e.type for e in s.events], "order": s.order_record}


class PipeWS:
    """In-memory stand-in for the browser websocket, so the real relay() is exercised end to end."""

    def __init__(self):
        self.inbox: asyncio.Queue = asyncio.Queue()
        self.outbox: asyncio.Queue = asyncio.Queue()
        self.audio_bytes = 0
        self.play_until = 0.0     # when the agent's audio would finish playing on a real phone

    async def accept(self):
        pass

    async def receive(self):
        return await self.inbox.get()

    async def send_text(self, t: str):
        d = json.loads(t)
        if d.get("type") == "flush_audio":      # the phone stops playing what was queued
            self.play_until = time.time()
        await self.outbox.put(d)

    async def send_bytes(self, b: bytes):
        self.audio_bytes += len(b)
        self.play_until = max(time.time(), self.play_until) + len(b) / 48000     # PCM16 mono 24 kHz

    async def close(self):
        await self.outbox.put({"type": "_closed"})


SCRIPT_VOICES = [(r"[\u0900-\u097F]", "hi-IN-SwaraNeural"), (r"[\u0B80-\u0BFF]", "ta-IN-PallaviNeural"),
                 (r"[\u0C00-\u0C7F]", "te-IN-ShrutiNeural"), (r"[\u0C80-\u0CFF]", "kn-IN-SapnaNeural"),
                 (r"[\u0D00-\u0D7F]", "ml-IN-SobhanaNeural"), (r"[\u0A80-\u0AFF]", "gu-IN-DhwaniNeural"),
                 (r"[\u0980-\u09FF]", "bn-IN-TanishaaNeural")]


async def _speech_pcm16(text: str) -> bytes:
    """Retailer line -> neural TTS (a voice for the line's script) -> 16 kHz mono PCM16, as the browser would send."""
    import edge_tts
    text = re.sub(r"\[unclear\]\s*", "", text)   # a text-path marker; on the voice path the mumble itself is the test
    voice = next((v for rng, v in SCRIPT_VOICES if re.search(rng, text)), "en-IN-NeerjaNeural")
    mp3 = b"".join([c["data"] async for c in edge_tts.Communicate(text, voice).stream() if c["type"] == "audio"])
    ff = await asyncio.create_subprocess_exec("ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "16000",
                                              "-f", "s16le", "pipe:1", stdin=asyncio.subprocess.PIPE,
                                              stdout=asyncio.subprocess.PIPE)
    pcm, _ = await ff.communicate(mp3)
    return pcm


async def _agent_turn(ws: PipeWS, timeout: float = 45) -> str:
    while True:
        try:
            d = await asyncio.wait_for(ws.outbox.get(), timeout)
        except asyncio.TimeoutError:
            return "timeout"
        if d["type"] in ("turn_complete", "ended", "error", "_closed"):
            return d["type"] if d["type"] != "error" else f"error: {d.get('message')}"


async def _agent_finished(ws: PipeWS) -> str:
    """Wait like a person on the phone: until the agent's audio has finished playing and it has been quiet for a moment.
    Gemini Live sometimes sends turn_complete and then carries on (another tool call, a second sentence)."""
    ev = await _agent_turn(ws)
    while ev == "turn_complete":
        try:
            d = await asyncio.wait_for(ws.outbox.get(), max(0.0, ws.play_until - time.time()) + 1.0)
        except asyncio.TimeoutError:
            return "turn_complete"
        if d["type"] in ("ended", "_closed"):
            return d["type"]
        if d["type"] == "error":
            return f"error: {d.get('message')}"
    return ev


async def run_card_live(card: Card) -> dict:
    s = CallSession(get_store(), card.retailer_id, mode="qa-live", clock=datetime(2026, 11, 20, 15, 30))
    ws = PipeWS()
    task = asyncio.create_task(relay(ws, s, lambda: {}))
    error, said_lines = None, []
    try:
        for i in range(card.max_turns + 1):
            ev = await _agent_finished(ws)
            if ev != "turn_complete":
                if ev.startswith("error") or ev == "timeout":
                    error = ev
                break
            if i == card.max_turns:
                break
            said = (await asyncio.to_thread(sim_reply, card, s.transcript)).strip()
            if not said or said.startswith("[END]"):
                break
            said_lines.append(said)
            pcm = await _speech_pcm16(said)
            import logging
            logging.getLogger("live").debug("%.2f >>> retailer starts speaking (%.1fs): %s", time.time(), len(pcm) / 32000, said)
            for k in range(0, len(pcm), 2048):            # 64 ms chunks at ~2x real time
                await ws.inbox.put({"type": "websocket.receive", "bytes": pcm[k:k + 2048]})
                await asyncio.sleep(0.032)
            logging.getLogger("live").debug("%.2f >>> retailer audio sent, now silence", time.time())
            for _ in range(25):                           # 1.6 s of silence: end of the retailer's turn
                await ws.inbox.put({"type": "websocket.receive", "bytes": b"\x00" * 2048})
                await asyncio.sleep(0.032)
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
    finally:
        await ws.inbox.put({"type": "websocket.disconnect"})
        try:
            await asyncio.wait_for(task, 30)
        except Exception:
            task.cancel()
    passed, detail = card.grade(s)
    if card.id == "CS16":
        s.retailer.do_not_call = False
    lat = s.metrics.get("first_audio_after_transcript_s") or []
    return {"id": card.id, "name": card.name, "retailer_id": card.retailer_id, "tests": card.tests,
            "passed": passed and not error, "detail": error or detail, "outcome": s.outcome,
            "turns": sum(1 for m in s.transcript if m["role"] == "retailer"),
            "avg_latency_s": round(sum(lat) / len(lat), 2) if lat else None, "models": [LIVE_MODEL],
            "call_id": s.call_id, "transcript": s.transcript, "spoken_by_simulator": said_lines,
            "events": [e.type for e in s.events], "order": s.order_record}


def main(argv: list[str]):
    ids = {x for x in argv if not x.startswith("--")}
    cards = [c for c in CARDS if (not ids or c.id in ids) and ("--surprise" not in argv or "surprise" in c.tags)]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    runs = ROOT / "outputs" / "scenario_runs"           # keep QA calls out of the live dashboard
    run_dir = runs / stamp
    merge = next((a.split("=", 1)[1] for a in argv if a.startswith("--merge=")), None)
    if merge:     # an earlier run's report (report.json when that run was itself merged)
        base = json.loads(next(f for f in (runs / merge / "report.json", runs / merge / "results.json") if f.exists()).read_text())
        for b in base:
            b.setdefault("run", merge)
    else:
        base = []
    results = []
    live = "--live" in argv
    for c in cards:
        # Each card is its own shop history: no earlier calls (as the Call_Scenarios sheet assumes) unless it seeds some.
        session_mod.OUTPUT_DIR = run_dir / c.id
        if c.earlier:
            c.earlier(get_store())
        t = time.time()
        r = asyncio.run(run_card_live(c)) if "--live" in argv else run_card(c)
        r["run"] = stamp
        results.append(r)
        print(f"{'PASS' if r['passed'] else 'FAIL'}  {c.id:5} {c.name:32} {r['turns']:>2} turns  "
              f"{r['avg_latency_s']}s/turn  {time.time() - t:5.1f}s  {str(r['detail'])[:200]}", flush=True)
        run_dir.mkdir(parents=True, exist_ok=True)      # written after every card
        (run_dir / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
        new = {x["id"]: x for x in results}
        report = [new.pop(b["id"], b) for b in base] + list(new.values())   # replace re-run cards, append new ones
        if merge:
            (run_dir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
        write_report(report, stamp, live)
    print(f"\n{sum(r['passed'] for r in results)}/{len(results)} passed - report: docs/scenario_results{'_live' if live else ''}.md")


def write_report(results: list[dict], stamp: str, live: bool = False):
    lat = [r["avg_latency_s"] for r in results if r["avg_latency_s"]]
    how = ("The retailer's lines are synthesised to speech (a neural voice for the line's language and script) and streamed as 16 kHz "
           "microphone audio into the same Gemini Live relay the browser uses, so speech recognition, turn-taking and "
           "the voice model are all exercised." if live else
           "The conversation runs in text through the same agent, tools and rules as the voice modes.")
    by_run: dict[str, list[str]] = {}
    for r in results:
        by_run.setdefault(r.get("run", stamp), []).append(r["id"])
    runs = (f"Run {stamp}" if len(by_run) == 1 else
            "Runs " + "; ".join(f"{k} ({', '.join(v)})" for k, v in sorted(by_run.items())))
    md = [f"# Scenario test results{' - live voice path' if live else ''}\n",
          f"{runs}. A language model ({', '.join(sorted(SIM_USED)) or 'free tier'}) plays the retailer from a short brief per scenario. {how} Each call is graded "
          f"by a deterministic check of the final call state (order lines, events, outcome) against the Pass_Criteria "
          f"of the Call_Scenarios sheet.\n",
          f"**{sum(r['passed'] for r in results)}/{len(results)} passed.**"
          + (f" Average agent response {sum(lat) / len(lat):.1f}s per turn"
             f"{' (retailer transcript -> first agent audio, server side)' if live else ' (text mode, free-tier models)'}." if lat else "") + "\n",
          "| ID | Scenario | What it tests | Result | Evidence |", "|---|---|---|---|---|"]
    for r in results:
        detail = str(r['detail']).replace("|", "/").replace("\n", " ")
        md.append(f"| {r['id']} | {r['name']} | {r['tests']} | {'✅ pass' if r['passed'] else '❌ fail'} | "
                  f"{detail[:300] + ('…' if len(detail) > 300 else '')} |")
    md.append("\n## Transcripts\n")
    for r in results:
        md.append(f"### {r['id']} · {r['name']} ({r['retailer_id']}) - {'pass' if r['passed'] else 'FAIL'}\n")
        for m in r["transcript"]:
            who = "**Agent**" if m["role"] == "agent" else "Retailer"
            tools = ", ".join(f"`{t['tool']}`" + (" ⚠" if "error" in t["result"] else "") for t in m.get("tools", []))
            md.append(f"- {who}: {m['text']}" + (f"  \n  <sub>tools: {tools}</sub>" if tools else ""))
        md.append(f"\nEvents: {', '.join(r['events']) or 'none'} · Outcome: {r['outcome']}\n")
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / f"scenario_results{'_live' if live else ''}.md").write_text("\n".join(md))


if __name__ == "__main__":
    if os.getenv("LIVE_DEBUG"):
        import logging
        logging.basicConfig(filename=os.environ["LIVE_DEBUG"], level=logging.WARNING, format="%(message)s")
        logging.getLogger("live").setLevel(logging.DEBUG)
    main(sys.argv[1:])
