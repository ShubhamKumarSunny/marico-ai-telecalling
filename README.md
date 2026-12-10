# AI Sales Agent for General Trade telecalling

Shubham Kumar Sunny · Marico AI-Powered General Trade Telecalling challenge, December 2026

A voice agent that phones a kirana retailer, confirms who it is speaking to, recommends a replenishment order from
the retailer's purchase history, checks the mapped distributor's stock, upsells once when the retailer under-orders, makes one cross-sell (never more than two suggestions a call), reads the order back,
takes an explicit "yes" and writes a structured order record for the distributor's order system. It remembers
earlier calls with the same shop (an order already placed, an open complaint, the callback time asked for). It opens in the
retailer's own language (all ten in the data: Hindi, Tamil, Marathi, Telugu, Gujarati, Kannada, Malayalam, Bengali,
Odia, Assamese), speaks Hinglish to Hindi retailers, and switches language mid-call when the retailer does.

Everything runs on **free API tiers** (Google AI Studio key; no card).

## Submission documents

| Document | What it covers |
|---|---|
| [`docs/slides/Solution_Presentation.pdf`](docs/slides/Solution_Presentation.pdf) | 5 slides: what the agent does, one call end to end, solution architecture, technology stack, key integrations |
| [`docs/slides/Scalability_Approach.pdf`](docs/slides/Scalability_Approach.pdf) | 3 slides: pilot to 5 lakh retailers in gated phases, capacity and cost, scaling across states and languages |
| [`docs/solution.md`](docs/solution.md) | The full solution document: architecture, business logic, impact, scaling and roadmap |
| [`docs/scenario_results_live.md`](docs/scenario_results_live.md) | Every scenario card through the real voice path, with transcripts |
| [`docs/scenario_results.md`](docs/scenario_results.md) | The same cards on the typed path |
| [`docs/demo_runbook.md`](docs/demo_runbook.md) | How to run the live demo |

Where each item in the brief is answered:

| The brief asks for | Where it is |
|---|---|
| A. Working prototype | This repository (`app/`, `web/`); see *Run it* below |
| B. Product and technology architecture: voice interface, speech-to-text, text-to-speech, language model, conversation logic, recommendation engine, data integration | Solution Presentation slides 3–4; `docs/solution.md` §3 |
| B. Roadmap to scale to 5 lakh outlets called in a day | Scalability Approach (all 3 slides); `docs/solution.md` §6 |
| C. Business logic: when to call, what and how much to recommend, when to cross-sell, when to escalate | `docs/solution.md` §4.1–4.5 |
| D. Business impact: engagement, productivity, conversion, order value, assortment, cost per order | `docs/solution.md` §5; Scalability Approach slide 2 |
| E. Future roadmap to production | `docs/solution.md` §7; Solution Presentation slide 5 (today → next) |
| The 12 functional requirements | `docs/solution.md` §2, each with where to see it in the console |
| The six surprise scenarios | Cards CS05, CS03, CS06, CS04, CS07 and SX6 in the scenario results |

## Run it (2 minutes)

```bash
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt   # or: python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # paste a free key from https://aistudio.google.com/apikey into GEMINI_API_KEY
.venv/bin/uvicorn app.server:app --port 8765
```

Open **http://localhost:8765** in Google Chrome, pick a retailer from *Today's call plan*, and press **📞 Live voice**.
Allow the microphone and talk to the agent as the shop owner. Headphones avoid echo.

| Button | What it does |
|---|---|
| **📞 Live voice** | Speech-to-speech with Gemini Live (native audio). About 1–2 s response, and you can interrupt the agent. If Live cannot connect, the same call continues as a text call. |
| **📱 Ring phone** | Rings a mobile phone that has `/phone` open: it shows an incoming call from Arjun, and whoever answers is the shopkeeper. The call runs on the phone's microphone and speaker through the same live voice, agent and rules, while the console shows the transcript, order and events as they happen. See *Ring a real mobile* below. |
| **Text call** | Type the retailer's lines: the same agent, tools and rules. Useful for walking through edge cases quickly. |

A cascaded voice mode (Chrome speech recognition → the same agent → Microsoft neural voice) is built but hidden, because Chrome's Hindi recognition is unreliable and each turn takes 3–5 s on the free tier. Open the console with `/?cascade=1` to show its button.

### Ring a real mobile

A phone browser allows the microphone only on an `https://` page, so give the phone a secure link to the console:

```bash
brew install cloudflared qrencode      # free; the tunnel needs no account
./phone_link.sh                        # prints https://<random>.trycloudflare.com/phone and a QR code
```

Or double-click **`start_demo.command`** in Finder: it starts the console, opens it in Chrome, keeps the Mac awake and
prints the phone link with its QR code. Open that link on the phone (any Android or iPhone browser), tap **Ready to take
calls**, then press **📱 Ring phone** in the console. The same link serves every shop: pick the shop in the console before
ringing. The link changes each time it is restarted. If the phone shows Cloudflare error 1033, the network blocks the
tunnel; connect the Mac to the phone's hotspot and it connects within a minute. The phone rings; answer it and talk. No telephone number is dialled: the brief asks for real outbound calls
to be simulated or made only through an approved, consent-based setup. In production the same relay sits behind a
telephony provider's media stream (Exotel or Twilio), which needs a business account and number verification.

Deep links: `/?r=R023&start=live` dials a retailer immediately; `/?call=CALL-…` replays a finished call.
Set **HH:MM** on the retailer card to simulate the time of day (the agent respects calling windows and callback times).

## What you will see

- **Call brief**: the planner's recommendation for this retailer: what is due, suggested quantities, the distributor's stock, one validated cross-sell, and why. It stays locked until the person on the line confirms the shop.
- **Order**: the live cart, then the structured order JSON (order id, distributor, lines, billing prices, confirmation evidence, change log), downloadable.
- **Events**: callbacks, complaints (with ticket), escalations, do-not-call requests, discount requests and market insights.
- **Outputs**: every call so far, with conversion and order value. These are the integration feed: `outputs/calls/*.json`, `outputs/orders/*.json`.
- **Data health**: what is wrong or ambiguous in the dataset, and how the agent handles it.

## How it is built

```
browser (call console)                         server (FastAPI)
 mic ── PCM16 16 kHz ── websocket ──► live.py ──► Gemini Live (speech in, speech out, tool calls)
 speaker ◄─ PCM16 24 kHz ─────────────┘     │
 or: Chrome STT ─► /api/calls/{id}/say ─► agent.py (LLM + tool loop, free-model failover) ─► /api/tts
                                            │
                     tools.py (13 tools) ───┴──► session.py  ← all business rules live here, not in the LLM
                                                 planner.py  ← what to recommend and to whom, before the call
                                                 catalog.py  ← SKU resolution, "chhoti bottle", darjan, box ≠ pieces
                                                 data.py     ← the Excel dataset (as-of date derived from the data)
```

The language model talks and decides what to do next. Every fact and every commitment goes through deterministic code:

- The brief is revealed only after identity is verified.
- Quantities are capped at the mapped distributor's stock.
- Boxes, cartons and peti are never converted to pieces by assumption.
- Ambiguous SKUs return a question, not a guess.
- An order can be confirmed only against the latest read-back version, and only on the retailer's own clear "yes"
  heard after that read-back: code judges the transcribed words, not the model's account of them (a "thank you" is
  not a yes). It is re-validated against stock at confirmation.
- `end_call` refuses "order placed" for an unconfirmed order.

## Tests

```bash
.venv/bin/python -m pytest -q                  # 76 deterministic tests of the rules above
.venv/bin/python run_scenarios.py              # all scenario cards end-to-end with a simulated retailer
.venv/bin/python run_scenarios.py --surprise   # the live-demo surprises (out-of-stock, quantity change, language switch, complaint, boxes, correction, refusal)
.venv/bin/python run_scenarios.py --live       # every card through the real voice path: retailer lines synthesised to speech
```

`run_scenarios.py` has a language model play the retailer from a short brief for each scenario in the dataset's
*Call_Scenarios* sheet. It grades the final call state (order lines, events, outcome) with deterministic checks.
Results go to `docs/scenario_results.md` (typed) and `docs/scenario_results_live.md` (voice), with full transcripts.

## Free-tier configuration

`app/agent.py` keeps a pool of free models and fails over between them. A model that is rate-limited, over quota or
overloaded is benched for exactly as long as the provider asks. Defaults, from measurements on a free key:
`gemini-3.5-flash-lite` first (about 1.5 s per request, 15 requests/min), then Gemma 4 and the other flash models.
The larger flash models are limited to 20 requests a day.

Optional: a free `GROQ_API_KEY` (console.groq.com) makes Groq's gpt-oss and Qwen models play the simulated retailer in
`run_scenarios.py`, so the Gemini quota goes to the agent under test. Groq is not used as the agent: its free tier
allows 8K tokens a minute and one agent request is about 3.5K, so a call stalls by its second turn. An
`NVIDIA_API_KEY` (build.nvidia.com) adds Llama 3.3 70B to the agent pool through the same OpenAI-compatible adapter.
`GET /api/models` shows the pool and which models are currently benched.

## Repository map

| Path | Purpose |
|---|---|
| `app/data.py` | Loads the dataset; derives the as-of date (2026-11-20) from the data |
| `app/planner.py` | Call queue (DNC excluded, ordered by calling window and priority) and per-retailer brief |
| `app/catalog.py` | Product search, colloquial sizes, units and MOQ |
| `app/session.py` | One call: identity gate, cart, stock caps, read-back/confirm, events, call record |
| `app/tools.py` | The 13 tools the model can call, with their JSON schemas |
| `app/prompts.py` | Persona, language rules, call flow and hard rules |
| `app/agent.py` | Text/voice agent loop and free-model failover |
| `app/live.py` | Gemini Live speech-to-speech relay |
| `app/server.py` | API, websocket and static UI |
| `app/data_health.py` | Data issues found and how each is handled |
| `web/` | Call console (vanilla JS, no build step); `web/phone.html` is the retailer's phone for **📱 Ring phone** |
| `phone_link.sh` | Free HTTPS link (Cloudflare quick tunnel) so a mobile can open `/phone` |
| `start_demo.command` | Double-click demo start: console, Chrome, no sleep, phone link and QR code |
| `tests/` | Unit tests and scenario cards |
| `docs/` | Solution document, slides (PDF), scenario results, demo runbook, a plain-language guide |
