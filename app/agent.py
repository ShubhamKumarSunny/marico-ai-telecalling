"""Text conversation engine: an LLM with function calling over the shared tool layer.

Used by (a) the cascaded voice mode (browser STT -> this -> TTS), (b) typed chat, and (c) the
scenario test harness.

Runs entirely on free API tiers. `generate()` keeps a pool of models across providers
(Gemini API models by bare name; any OpenAI-compatible free provider as "groq:<model>",
"nvidia:<model>" or "openrouter:<model>") and fails over between them, benching each model for as
long as its provider asks when it is rate-limited, over quota or overloaded.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from .prompts import opening_line, system_prompt
from .session import CallSession
from .tools import (dropped_items, dropped_items_check, TOOL_SPECS, UNCONFIRMED_CHECK, UNRECORDED_ADD_CHECK,
                    leaked_call_check, leaked_calls, run_tool, strip_leaked_calls, unconfirmed_claim, unrecorded_add,
                    unlogged_handoff, UNLOGGED_HANDOFF_CHECK, spoken_readback, READBACK_CHECK)

log = logging.getLogger("agent")

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

MAX_TOOL_STEPS = 8

# Measured on a free key (Dec 2026): flash-lite answers the full prompt in ~1.5 s with correct Hinglish tool calls
# and has the most generous free quota; the bigger flash models are capped at 20 requests/day, so they come last.
DEFAULT_MODELS = ("gemini-3.5-flash-lite,gemma-4-26b-a4b-it,gemini-3.1-flash-lite,gemini-3.8-flash,"
                  "gemini-3.7-flash,gemini-3.6-flash,gemma-4-31b-it")

# OpenAI-compatible free providers. A model joins the pool only when its key is set.
PROVIDERS = {
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "nvidia": ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
}
# Groq is not in the agent pool by default: measured Dec 2026, its free tier allows 8K tokens/min per model and
# one agent request is ~3.5K tokens (cached tokens still count), so a call is rate-limited by its second turn.
# Groq plays the simulated retailer in run_scenarios.py instead. Opt in with COMPAT_MODELS="groq:openai/gpt-oss-120b".
DEFAULT_COMPAT_MODELS = "nvidia:meta/llama-3.3-70b-instruct"


def api_key() -> str:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set. Put it in .env (free key: https://aistudio.google.com/apikey).")
    return key


def _available(model: str) -> bool:
    if ":" not in model:
        return bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    prov = model.split(":", 1)[0]
    return prov in PROVIDERS and bool(os.getenv(PROVIDERS[prov][1]))


def text_models() -> list[str]:
    """Pool order: LLM_MODELS (Gemini API), then COMPAT_MODELS - each only if its provider's key is set."""
    names = os.getenv("LLM_MODELS", DEFAULT_MODELS).split(",") + os.getenv("COMPAT_MODELS", DEFAULT_COMPAT_MODELS).split(",")
    out: list[str] = []
    for m in (n.strip() for n in names):
        if m and m not in out and _available(m):
            out.append(m)
    return out


def function_declarations() -> list[types.FunctionDeclaration]:
    return [types.FunctionDeclaration(name=t["name"], description=t["description"],
                                      parameters_json_schema=t["parameters"]) for t in TOOL_SPECS]


_client: genai.Client | None = None
_http: httpx.Client | None = None
_BENCH: dict[str, float] = {}             # model -> unix time until which we skip it (shared across calls)
_RECENT: dict[str, deque] = defaultdict(deque)   # model -> timestamps of requests in the last minute
_LOCK = threading.Lock()
RPM_PER_MODEL = int(os.getenv("RPM_PER_MODEL", "14"))   # free tiers allow 15-30 requests/min per model
MAX_WAIT_S = float(os.getenv("MAX_WAIT_S", "20"))
TIMEOUT_S = int(os.getenv("LLM_TIMEOUT_MS", "25000")) / 1000


def client() -> genai.Client:
    global _client
    if _client is None:
        # Our own failover (generate() below) replaces SDK retries; a hung request must never stall a call.
        _client = genai.Client(api_key=api_key(), http_options=types.HttpOptions(
            timeout=int(TIMEOUT_S * 1000), retry_options=types.HttpRetryOptions(attempts=1)))
    return _client


class ModelError(Exception):
    """A provider-neutral failure: `bench_s` is how long to leave the model alone (None = not retryable)."""

    def __init__(self, code: int, message: str, bench_s: float | None):
        super().__init__(f"{code}: {message[:200]}")
        self.code, self.bench_s = code, bench_s


def _duration_s(text: str) -> float | None:
    """'61986s', '17h13m6.7s', '1m30s', '2.5' -> seconds."""
    m = re.fullmatch(r"\s*(?:(\d+)h)?\s*(?:(\d+)m(?!s))?\s*(?:([\d.]+)s?)?\s*", text or "")
    if not m or not any(m.groups()):
        return None
    h, mi, s = m.groups()
    return int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0)


MAX_BENCH_S = float(os.getenv("MAX_BENCH_S", "900"))


def _gemini_error(e: errors.APIError) -> ModelError:
    msg = str(e.message or "")
    if e.code == 429:
        retry = None
        for d in ((e.details or {}).get("error") or {}).get("details", []) if isinstance(e.details, dict) else []:
            if "retryDelay" in d:
                retry = _duration_s(d["retryDelay"])
        if retry is None:
            m = re.search(r"retry in ([\dhms.]+)", msg)
            retry = _duration_s(m.group(1).rstrip(".")) if m else None   # "retry in 17.2s."
        # Capped: a 429 once asked for a 15 h wait while the model kept working, which took the main free model
        # out of the pool for the day. A real daily cap now costs one retry every 15 minutes.
        return ModelError(429, msg, min(retry or 30, MAX_BENCH_S) + 0.5)
    if e.code in (500, 502, 503, 504):
        return ModelError(e.code, msg, 90)                      # "high demand": try again in a while
    if e.code in (400, 403, 404) and "model" in msg.lower():
        return ModelError(e.code, msg, 3600)                    # model not offered to this key
    return ModelError(e.code, msg, None)


# ---------------------------------------------------------------- OpenAI-compatible free providers

def _to_openai_messages(contents, system: str | None) -> list[dict]:
    """Gemini-style history -> OpenAI chat messages (tool calls paired with their results by position)."""
    msgs: list[dict] = [{"role": "system", "content": system}] if system else []
    if isinstance(contents, str):
        return msgs + [{"role": "user", "content": contents}]
    pending: list[str] = []          # ids of the last assistant turn's tool calls, in order
    for i, c in enumerate(contents):
        parts = c.parts or []
        if c.role == "model":
            text = " ".join(p.text for p in parts if p.text and not p.thought).strip()
            calls = [p.function_call for p in parts if p.function_call]
            pending = [fc.id or f"call_{i}_{j}" for j, fc in enumerate(calls)]
            m: dict = {"role": "assistant", "content": text or None}
            if calls:
                m["tool_calls"] = [{"id": cid, "type": "function", "function": {
                    "name": fc.name, "arguments": json.dumps(dict(fc.args or {}), ensure_ascii=False)}}
                    for cid, fc in zip(pending, calls)]
            msgs.append(m)
        else:
            responses = [p.function_response for p in parts if p.function_response]
            for j, fr in enumerate(responses):
                cid = fr.id or (pending[j] if j < len(pending) else f"call_{i}_{j}")
                msgs.append({"role": "tool", "tool_call_id": cid,
                             "content": json.dumps(fr.response, ensure_ascii=False, default=str)})
            text = " ".join(p.text for p in parts if p.text).strip()
            if text:
                msgs.append({"role": "user", "content": text})
    return msgs


def _openai_compat(model: str, contents, config: types.GenerateContentConfig) -> types.GenerateContentResponse:
    global _http
    prov, name = model.split(":", 1)
    base, key_var = PROVIDERS[prov]
    body: dict = {"model": name, "temperature": 0.3, "max_tokens": 700,
                  "messages": _to_openai_messages(contents, config.system_instruction if config else None)}
    decls = [d for t in (config.tools or []) for d in (t.function_declarations or [])] if config else []
    if decls:
        body["tools"] = [{"type": "function", "function": {"name": d.name, "description": d.description,
                                                            "parameters": d.parameters_json_schema}} for d in decls]
        body["tool_choice"] = "auto"
    if "gpt-oss" in name:
        body["reasoning_effort"] = "low"
    _http = _http or httpx.Client(timeout=TIMEOUT_S)
    r = _http.post(f"{base}/chat/completions", json=body, headers={"Authorization": f"Bearer {os.getenv(key_var)}"})
    if r.status_code != 200:
        msg = r.text[:400]
        if r.status_code == 429 or (r.status_code == 413 and "rate" in msg.lower()):
            retry = _duration_s(r.headers.get("retry-after", "")) or \
                (_duration_s(m.group(1).rstrip(".")) if (m := re.search(r"try again in ([\dhms.]+)", msg)) else None)
            raise ModelError(429, msg, min(retry or 30, MAX_BENCH_S) + 0.5)
        if r.status_code >= 500:
            raise ModelError(r.status_code, msg, 90)
        if r.status_code in (401, 403, 404) or "model" in msg.lower():
            raise ModelError(r.status_code, msg, 3600)
        raise ModelError(r.status_code, msg, None)
    msg = r.json()["choices"][0]["message"]
    parts = [types.Part(text=msg["content"])] if msg.get("content") else []
    for tc in msg.get("tool_calls") or []:
        try:
            args = json.loads(tc["function"].get("arguments") or "{}")
        except json.JSONDecodeError:
            args = {}
        parts.append(types.Part(function_call=types.FunctionCall(id=tc.get("id"), name=tc["function"]["name"], args=args)))
    return types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(role="model", parts=parts))])


# ---------------------------------------------------------------- failover

def _is_network_error(e: Exception) -> bool:
    n = type(e).__name__.lower()
    return any(k in n for k in ("timeout", "connect", "transport", "network", "remoteprotocol", "readerror"))


def _pick(models: list[str]) -> tuple[str | None, float]:
    """First model that is neither benched nor at its per-minute budget; else how long until one frees up."""
    now = time.time()
    soonest = float("inf")
    with _LOCK:
        for m in models:
            q = _RECENT[m]
            while q and now - q[0] > 60:
                q.popleft()
            free_at = max(_BENCH.get(m, 0), (q[0] + 60) if len(q) >= RPM_PER_MODEL else 0)
            if free_at <= now:
                q.append(now)
                return m, 0.0
            soonest = min(soonest, free_at - now)
    return None, soonest


_SKIP_SIG = b"skip_thought_signature_validator"   # documented escape hatch for function calls made elsewhere


def _for_gemini(contents):
    """Gemini 3+ rejects replayed function calls without a thought signature; calls produced by another model in
    the pool have none, so mark them with the documented placeholder (and strip signatures for Gemma)."""
    if isinstance(contents, str):
        return contents
    out = []
    for c in contents:
        if c.role == "model" and any(p.function_call and not p.thought_signature for p in c.parts or []):
            c = c.model_copy(update={"parts": [p.model_copy(update={"thought_signature": _SKIP_SIG})
                                               if p.function_call and not p.thought_signature else p for p in c.parts]})
        out.append(c)
    return out


def _for_gemma(contents):
    if isinstance(contents, str):
        return contents
    return [c.model_copy(update={"parts": [p.model_copy(update={"thought_signature": None, "thought": None})
                                           for p in c.parts or [] if not p.thought]})
            if c.role == "model" else c for c in contents]


def _call(model: str, contents, config):
    if ":" in model:
        return _openai_compat(model, contents, config)
    if model.startswith("gemma"):
        contents = _for_gemma(contents)
        if config is not None and config.thinking_config is not None:
            config = config.model_copy(update={"thinking_config": None})  # Gemma has no thinking levels
    else:
        contents = _for_gemini(contents)
    try:
        return client().models.generate_content(model=model, contents=contents, config=config)
    except errors.APIError as e:
        raise _gemini_error(e) from e


def generate(models: list[str], contents, config) -> tuple[types.GenerateContentResponse, str]:
    """Rate-limited failover across free-tier models.

    Never sleeps while some model has capacity; overloaded (503) or rate-limited (429) models are benched
    for as long as the provider asks. Only when every model is unavailable does it wait, never beyond MAX_WAIT_S.
    """
    deadline = time.time() + MAX_WAIT_S
    last: Exception | None = None
    while True:
        model, wait = _pick(models)
        if model is None:
            if time.time() + wait > deadline:
                raise RuntimeError(f"All models busy or rate-limited (last error: {last})")
            time.sleep(min(wait, 2.0) + 0.05)
            continue
        try:
            return _call(model, contents, config), model
        except ModelError as e:
            if e.bench_s is None:
                raise
            last = e
            _BENCH[model] = time.time() + e.bench_s
            if e.bench_s > 60:
                quota = re.findall(r"Quota exceeded for metric: [^\n]*", str(e))   # which limit: per minute or per day
                log.warning("benching %s for %.0fs after %s: %s", model, e.bench_s, e.code,
                            "; ".join(quota) or str(e)[:300])
        except Exception as e:
            if not _is_network_error(e):
                raise
            last = e
            _BENCH[model] = time.time() + 90      # a hung model costs a full timeout per try: leave it alone longer


def pool_status() -> list[dict]:
    """For the UI/diagnostics: which models are usable right now."""
    now = time.time()
    return [{"model": m, "benched_for_s": max(0, round(_BENCH.get(m, 0) - now))} for m in text_models()]


class TextAgent:
    def __init__(self, session: CallSession):
        self.s = session
        self.models = text_models()
        if not self.models:
            raise RuntimeError("No LLM configured: set GEMINI_API_KEY (or GROQ_API_KEY / NVIDIA_API_KEY) in .env")
        self.model_used = self.models[0]
        self.config = types.GenerateContentConfig(
            system_instruction=system_prompt(session),
            tools=[types.Tool(function_declarations=function_declarations())],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(thinking_level=os.getenv("THINKING_LEVEL", "LOW")),
            temperature=float(os.getenv("TEMPERATURE", "0.4")),
        )
        self.contents: list[types.Content] = []
        self.tool_log: list[dict] = []
        self.latencies: list[float] = []
        self.models_seen: set[str] = set()

    def start(self) -> str:
        line = opening_line(self.s)
        self.contents += [
            types.Content(role="user", parts=[types.Part(text="[Call connected. The retailer picked up.]")]),
            types.Content(role="model", parts=[types.Part(text=line)]),
        ]
        self.s.log("agent", line)
        return line

    def _generate(self) -> types.GenerateContentResponse:
        order = [self.model_used] + [m for m in self.models if m != self.model_used]  # stick with what works
        resp, model = generate(order, self.contents, self.config)
        self.model_used = model
        self.models_seen.add(model)
        return resp

    def reply(self, retailer_text: str) -> dict:
        t0 = time.time()
        self.s.log("retailer", retailer_text)
        self.s.hear(retailer_text + " ")
        self.contents.append(types.Content(role="user", parts=[types.Part(text=retailer_text)]))
        spoken: list[str] = []
        turn_tools: list[dict] = []
        checked = False
        for _ in range(MAX_TOOL_STEPS):
            resp = self._generate()
            cand = resp.candidates[0].content if resp.candidates else None
            if cand is None or not cand.parts:
                if not spoken:
                    spoken.append("जी, एक बार फिर से बताइए?" if self.s.retailer.language == "Hindi" else "Sorry, could you say that again?")
                break
            self.contents.append(cand)
            spoken += [p.text for p in cand.parts if p.text and not p.thought]
            calls = [p.function_call for p in cand.parts if p.function_call]
            if not calls:
                # Code checks what it is about to say against what happened; one correction, before it is spoken
                said, fix = " ".join(spoken), None
                if not checked:
                    if unconfirmed_claim(said, self.s):
                        fix = (UNCONFIRMED_CHECK, "agent said the order was confirmed but it was not")
                    elif names := leaked_calls(said):
                        fix = (leaked_call_check(names), f"agent wrote {', '.join(names)} as text, not a call")
                    elif dropped := dropped_items(said, turn_tools, self.s):
                        fix = (dropped_items_check(dropped), f"agent said {', '.join(dropped)} went in; it was refused")
                    elif spoken_readback(said, turn_tools, self.s):
                        fix = (READBACK_CHECK, "agent read the order out without read_back_order")
                    elif unrecorded_add(said, turn_tools):
                        fix = (UNRECORDED_ADD_CHECK, "agent claimed an item was added but no order line changed")
                    elif unlogged_handoff(said, turn_tools, self.s):
                        fix = (UNLOGGED_HANDOFF_CHECK, "agent said the sales team has the request; nothing was recorded")
                if fix:
                    checked = True
                    spoken = []
                    self.s.note_guard(fix[1])
                    self.contents.append(types.Content(role="user", parts=[types.Part(text=fix[0])]))
                    continue
                break
            responses = []
            for fc in calls:
                args = dict(fc.args or {})
                result = run_tool(self.s, fc.name, args)
                entry = {"tool": fc.name, "args": args, "result": result}
                turn_tools.append(entry)
                self.tool_log.append(entry)
                responses.append(types.Part(function_response=types.FunctionResponse(id=fc.id, name=fc.name, response=result)))
            self.contents.append(types.Content(role="user", parts=responses))
        text = strip_leaked_calls(" ".join(t.strip() for t in spoken if t.strip())).strip()
        self.s.log("agent", text)
        self.s.transcript[-1]["tools"] = turn_tools   # kept with the call record for audit / replay
        if self.s.ended:
            self.s.save()     # end_call saved the record before this turn's goodbye was logged
        self.latencies.append(time.time() - t0)
        self.s.metrics["turn_latency_s"] = [round(x, 2) for x in self.latencies]
        return {"text": text, "tools": turn_tools, "ended": self.s.ended, "model": self.model_used,
                "latency_s": round(self.latencies[-1], 2)}
