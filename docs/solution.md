# AI Sales Agent for General Trade: solution document

*Marico AI Sales Transformation build challenge · prototype, architecture, business logic, impact and roadmap*

## 1. Summary

We built a working voice agent that calls a General Trade retailer and does what a good Marico telecaller does:

- confirms who it is talking to;
- speaks the retailer's own language (all ten in the data), Hinglish for Hindi retailers, and switches when the retailer does;
- leads with what this shop actually buys and is likely running out of;
- checks the mapped distributor's stock before agreeing to anything;
- suggests a bigger quantity once, with the shop's own numbers, when the retailer asks for too little to last until the next order;
- makes one well-chosen cross-sell, and never more than two product suggestions in a call; "only this" ends them;
- remembers earlier calls with the same shop: an order already placed is not pitched again, and an open complaint, the callback time they asked for, or an order left unconfirmed when a call dropped is followed up;
- reads the order back and takes an explicit "yes";
- writes a structured order record for the distributor's order system.

It also handles callbacks, complaints, discount requests, wrong numbers, do-not-call requests, unclear speech and requests for a human.

Three design choices matter most:

1. **The language model talks; deterministic code decides.** Stock limits, quantities, unit conversion, prices, identity checks and order confirmation are enforced in code the model cannot bypass. The model cannot invent stock, add more than the distributor holds, guess how many pieces are in a box, or confirm an order that was not read back.
2. **Recommendations are computed before the call, not improvised during it.** A planner estimates each retailer's on-hand stock from purchase history, decides who is due and how much to suggest, and validates the cross-sell. The agent receives this as a short brief, and only after the person on the line confirms the shop.
3. **Real speech-to-speech voice.** The main mode streams the retailer's voice to a native-audio model (Gemini Live) and back. The agent starts replying about 1–2 seconds after the retailer stops, sounds like a person rather than an IVR, and can be interrupted mid-sentence. If Live is unavailable, the same call continues as a typed text call with the same agent and rules.

Evidence:

- 76 automated rule tests, all passing.
- All 31 scenario cards on the typed path, on the final code, each graded by a deterministic check of the final call state: 31/31 passed on 9–10 Dec, with the agent on the free Gemini models. The free text quota ran out partway through, so the last 13 cards ran the next afternoon after it reset. PD01 first failed because the simulated retailer said its 200 ml stock was fine and never ordered it (the agent took everything it was asked for); the retailer's script now insists on both items, and the re-run passed. Text-mode replies averaged 15.7 s per turn because the free tier was overloaded and requests failed over between models; the voice path the demo uses is the 0.7 s figure below.
- All 31 cards through the real audio path with synthesised retailer voices: the 19 dataset scenarios (all six surprise types among them), the brief's sample call, the everyday-talk cards, the Tamil retailer, both upsell cards and three calls to a shop that was called earlier the same day. 31/31 passed on 9 Dec, none with more than two suggestions, with the agent's voice starting 0.7 s on average after the retailer's words were transcribed. The 13 cards the last fixes could affect were re-run on the final code; the other 18 passed in the full run just before those fixes.

The whole prototype runs on free API tiers.

At 5 lakh outlets a day the system needs about 4,500 concurrent call channels at the evening peak. It costs roughly ₹5 per connected call, against roughly ₹16 for a human telecaller. The bigger gains are coverage (every eligible outlet, every cycle, in its window and language) and a recommendation in every call.

## 2. What the prototype does

| Required capability | How the prototype does it | Where to see it |
|---|---|---|
| Voice interaction | Live speech-to-speech (Gemini Live, interruptible); a typed text call if Live is unavailable | **📞 Live voice** button |
| Retailer identification | Calls by Retailer_ID / contact ID, never by name (20 shop names repeat across 42 rows); asks "am I speaking with…" and reveals nothing until confirmed | CS15 (wrong number) |
| Language adaptation | Opens in the preferred language (all ten in the data) and continues in it; follows a mid-call switch (Hindi to English, or a Tamil retailer answering in Hindi) without losing the cart | CS05; a Tamil voice test call |
| Personalisation | Anchors on the retailer's last order ("पिछली बार आपने 500 ml के 12 लिए थे…"); salutation only when the shop name is a surname ("Patel ji", never "Ganesh ji") | every call |
| Product discovery | 20-SKU catalogue with brand, pack, price and MRP; colloquial names ("chhoti bottle", "aadha litre") resolved; ambiguous names trigger a question | CS12 |
| Recommendations | Planner: estimated on-hand stock → due SKUs → suggested quantity (Section 4) | Call brief tab |
| Inventory awareness | Every quantity is checked against the mapped distributor's live stock; out-of-stock items are never offered, and one in-stock alternative only if asked | CS03, CS13 |
| Order capture | Pieces, dozens ("ek darjan"), litres/kg converted only when they give whole packs; boxes/cartons/peti never assumed | CS07, CS11 |
| Order validation | SKU, MOQ, stock, positive quantities; every change versioned in a change log | Order tab |
| Order confirmation | Full read-back with total; confirmation accepted only for the latest read-back; stock re-validated at confirmation | CS04, CS17 |
| Structured output | JSON order record: order id, retailer, distributor, lines, billing prices, totals, confirmation evidence (the retailer's own words), change log | `outputs/orders/` |
| Exception handling | Callback scheduling, complaint ticket and escalation, human hand-off, DNC, discount requests logged (never granted), market insights captured | CS02, CS06, CS08–CS10, CS16, CS19 |
| Product, price and pack questions | Answered from the catalogue: billing price (MRP only if asked), pack sizes, what is in stock at the mapped distributor | RX3 |
| Cross-sell and upsell | One cross-sell per call, validated against the shop's own history; a one-time quantity upsell decided in code when the retailer asks for under 75% of what their own sales need, and a "no" is final; never more than two suggestions a call | CS14, UP1, UP2 |
| Current stock and needs | The planner estimates what is left on the shop's shelf before the call; the agent asks what is running low and leads with what is due | Call brief tab |
| Memory of earlier calls | Each call starts from the shop's saved call records: items ordered earlier this cycle are not pitched again, a declined upsell is not repeated, and code picks the one thing to mention first (an order on its way, an open ticket, the agreed callback time, an order left unconfirmed). Released to the agent only after the identity check. | Call brief tab → *Earlier calls*; queue badges; MEM1–MEM3 |

## 3. Product and technology architecture

### 3.1 Components

| Layer | Prototype | Production |
|---|---|---|
| Voice interface | Browser console, or a mobile phone that the console rings (`/phone`, **📱 Ring phone**): microphone streamed as 16 kHz PCM over a websocket. No number is dialled; the brief asks for real outbound calls to be simulated unless there is an approved, consent-based setup | SIP trunk / telephony API (Exotel, Plivo, Tata Tele) into the same media relay |
| Speech-to-text | Inside Gemini Live (native audio). A cascaded path with Chrome speech recognition is built but hidden (`?cascade=1`): Chrome's Hindi recognition is unreliable | Same; the cascaded path becomes the fallback with a dedicated Indian-language recogniser |
| Text-to-speech | Inside Gemini Live; fallback: Microsoft neural voices (hi-IN-Madhur, en-IN-Prabhat) | Same, with a fixed Marico agent voice |
| Language model | Gemini Live for voice; a free-tier failover pool (Gemini 3.5 Flash-Lite, Gemma 4, other Flash models; NVIDIA when a key is added) for the cascaded and text modes; Groq's free gpt-oss plays the simulated retailer in tests | Paid tier with provisioned throughput in an Indian region; a second provider as a hot standby |
| Conversation logic | System prompt (persona, call flow, hard rules) plus 13 tools; all state lives in a call session object | Same code, with session state in Redis |
| Recommendation engine | Deterministic planner over the Excel data (Section 4) | Nightly batch on DMS/SFA data, with a learning loop from call outcomes |
| Data integration | Excel workbook → in-memory store; call and order JSON files, which are also the agent's memory of earlier calls | DMS/SFA APIs for live stock and order push; event stream to the data platform |

### 3.2 How a call works

```
Dialler picks the next retailer (planner queue: DNC removed, ordered by calling window and priority)
   │
   ▼
Call session opens ── identity gate: brief is locked
   │
   ▼  retailer audio ⇄ Gemini Live ⇄ agent audio            (or: STT → agent → TTS)
   │         │
   │         └─ tool calls ─► verify_identity · search_products · check_stock · set_order_item
   │                          remove_order_item · read_back_order · confirm_order · schedule_callback
   │                          log_complaint · escalate_to_human · record_do_not_call · log_note · end_call
   │                                   │
   │                                   ▼
   │                         Call session (deterministic): stock caps, unit rules, versioned cart,
   │                         read-back gate, events, outcome
   ▼
Call record (transcript, tool calls, events, metrics) + order JSON  ──► distributor order system / CRM
```

The model sees only tools; it never computes stock, prices or totals itself. The tools return plain instructions with their results, for example "only 11 units available, not added; ask whether to take 11". So the model's next sentence is grounded in what actually happened.

### 3.3 Guard rails, enforced in code

- **Identity gate.** The brief (purchase history, quantities) is returned only after `verify_identity(true)`. On a wrong number the call ends without revealing anything.
- **Stock.** `set_order_item` refuses quantities above the mapped distributor's available units and says how many there are. Out-of-stock SKUs cannot be added.
- **Units.** Box, carton, case, peti and dabba are refused with "ask how many pieces"; the dataset has no pack-per-case data, and guessing would create wrong orders. Litres and kilograms convert only to whole packs.
- **Ambiguity.** "Parachute chhoti bottle" resolves to 200 ml. "Saffola Gold 10 litre" matches both 1 L and 5 L packs, so the agent asks.
- **Confirmation.** The cart is versioned. `confirm_order` succeeds only if the latest version was read back and the retailer then said a clear yes, and it re-checks stock. Code judges the retailer's own transcribed words since the read-back, not the words the model reports: in one voice test the model read the order back, asked "Shall I confirm this order?" and confirmed in the same breath, passing its own question as the retailer's answer. That is now refused until the retailer speaks. A "thank you" or a "no" is refused too, so the agent asks again; a Tamil test call had confirmed on "நன்றி" (thank you). The order JSON stores the retailer's words as heard. `end_call` refuses "order placed" while an order is unconfirmed. It also refuses, once, to end a call over items the retailer asked for but never confirmed, so the order is offered before it is dropped: in one test call the model met a second discount push by escalating and hanging up over ten Parachute. A callback, a wrong number, a do-not-call request or a dropped line is never held up.
- **Do-not-call.** DNC retailers (R001, R025, R082) are removed before dialling. A DNC request during a call sets the flag immediately.
- **No duplicate tickets.** If an earlier call with the shop logged a complaint, a new `log_complaint` is refused once with that ticket's number, so the agent quotes it instead of opening a second ticket. A different problem is logged when the agent calls again.
- **An AI, and says so.** The agent is Marico's AI sales assistant. Asked whether it is a computer or a real person, it says it is an AI; asked for a person, it hands over to a sales representative. In one test call it had answered "I want a real sales rep, not a computer" by claiming to be the rep; the prompt now rules that out.
- **Claims are checked.** If the agent says an item is added or noted but no order line changed in that turn, code sends it a correction to add the item and logs the event. Found by the voice-path run, where the model once said "noted five packs" after only searching. The reverse also happens: the voice model says "added", calls the tool, then says it again; the relay drops that second telling when the tool succeeded. Code also catches an order and its total read aloud without `read_back_order` (the retailer's yes could not confirm it, so the agent is told to call the tool before they answer), and "I have passed your request to the sales team" with nothing recorded.
- **No invented commercial terms.** Discounts and schemes are logged for the sales team and never granted. Prices quoted are the distributor billing price. A retailer who pushes again or threatens to cancel hears the same answer and is asked whether to place the order at the normal price; a discount push is never a reason to escalate or end the call.

### 3.4 Testing

- **Rule tests (76, pytest)** cover each guard rail and scenario rule directly: stock caps, unit refusal, read-back gate, the clear-yes check, the one-time upsell, the once-a-call cross-sell cue, memory of earlier calls (orders, callbacks, tickets, declined upsells, DNC after a restart), DNC, the as-of date, callback dates, opening lines in every language, salutations, the failover pool, the demo reset, a workbook with stores and products added by hand (no preferences row, no stock row, no history), the one-time refusals to end a call over an unconfirmed order or to log the same complaint twice, the AI disclosure in the prompt, and the phone mode (ring, answer, decline, cancel; a call that never connects leaves no record). Fourteen of them drive the voice relay with a scripted stand-in for the model. Each of the following gets corrected by code: an unrecorded "noted", an "order confirmed" after the confirmation was refused, a tool call written into the speech instead of made, an "added" for an item the code refused, an order and total read aloud without `read_back_order`, and a "passed to the sales team" with nothing recorded. A real add is not second-guessed, a repeated reply is dropped, an add said twice around the tool is dropped while new words and corrections still play, a tool called mid-sentence is never held back, and a confirmation in the same breath as the read-back is refused while one after the retailer's yes goes through.
- **Scenario harness.** A second language model (gpt-oss-120b on Groq's free tier, so the Gemini quota goes to the agent under test) plays the retailer from a short brief for each card. The cards are all 19 Call_Scenarios, a "refuses but agrees to a callback" card from the surprise list, the brief's sample call, four everyday-talk cards ("same as last time", "aadha darjan", a price question, romanized Hinglish), a retailer who speaks only Tamil, and two upsell cards (accepted, declined). Each call is graded by a deterministic check of the final state, for example "confirmed P001 = 8 and P006 = 5 and the last two agent turns contain no Devanagari" for the language switch. Every card also counts the turns in which the agent suggested a product the retailer had not asked for and did not take; more than two fails the card, however the order came out (the detector has its own tests, on lines from real calls).
- **Voice-path regression.** All 31 cards are run through the real Gemini Live relay. Each memory card first saves a scripted earlier call with the shop (an order, a request to call after 5 PM, a complaint), then checks that the next call follows it up: the order is mentioned and not pitched again, the agreed time is kept, the existing ticket is quoted instead of a new one being logged. The simulated retailer's lines are synthesised as speech (a neural voice for each line's language: Hindi, Indian English, Tamil and others) and streamed as microphone audio. This tests speech recognition, turn-taking and the voice model, not only the reasoning.

Results are in `docs/scenario_results.md` and `docs/scenario_results_live.md`, with full transcripts.

### 3.5 Working with imperfect data

The workbook has deliberate traps. The agent's behaviour depends on handling them correctly, and the console's *Data health* tab lists each one:

- **The brief's sample retailer cannot be called.** R001 Sharma Traders is flagged Do-Not-Call, as are R025 and R082.
- **The data has its own "today".** Order dates plus days-since-last-order, and inventory update dates, all point to **20 Nov 2026**. The planner uses that date, not the system clock.
- **Shop names are not unique.** 20 names cover 42 rows, sometimes in the same city, so identity uses Retailer_ID and contact ID.
- **Cross-sell labels contradict purchase history.** Of 23 "Parachute 200 ml → 500 ml trade-up" labels, 17 are retailers who don't buy the 200 ml or already buy the 500 ml. All 13 "Oats cross-sell" labels are on retailers who already buy oats. 4 of 22 "Saffola Gold replenishment" labels are on retailers who have never bought Saffola Gold. The planner validates every label against history (Section 4.4).
- **No pack-per-case data exists,** so box quantities are always clarified.
- **README counts are wrong.** It says 100 inventory rows and 20 scenarios; the workbook has 200 inventory rows (10 distributors × 20 SKUs) and 19 scenarios.
- **"10 litres of Saffola Gold" is ambiguous.** The README reads it as ten 1 L packs, but a 5 L pack (P007) also exists, so the agent asks which pack.
- **Stock conflicts are common.** 80 retailer-SKU purchase rows are out of stock at the mapped distributor, and in 188 the monthly average exceeds the distributor's stock.
- **Margins are uniform.** Billing price is 80% of MRP for every SKU, so margin alone cannot rank products; the cross-sell uses penetration and history instead.

## 4. Business logic

### 4.1 When to call

1. **Eligibility.** Do-Not-Call retailers are never dialled. Retailers with nothing due this cycle are skipped.
2. **Due-ness.** For each SKU the retailer buys, the planner estimates what is left on the shelf. On-hand = last order − daily sales rate × days since the order, where daily rate = average monthly quantity ÷ 30. A retailer is due when SKUs run out before the next order cycle can be delivered.
3. **Priority.** Score = core basket value × urgency × stock-out factor.
   - Urgency is 1.0 once days since the last order exceed the purchase frequency, scaling down to 0.6 before that.
   - The stock-out factor adds 5% for every SKU likely already out at the shop.
4. **Timing.** Calls go out inside the retailer's preferred window, highest priority first. A callback request ("after 5", "next Monday") becomes a scheduled call at that time. The date is worked out in code from the call's own date, never left to the model. Outside the window, the console warns that production would defer the call.

### 4.2 What to recommend

- **Core basket.** SKUs the retailer already buys that will run short before the next order arrives, ordered by days of cover (fewest first). It is capped at 4 lines, because a 2–3 minute call can cover about four, and at 1.25× the retailer's typical order value, so the pitch stays credible.
- **Also due.** Further due SKUs, mentioned only if the retailer wants more.
- **Never offered:** SKUs out of stock at the mapped distributor. If the retailer asks for one, the agent says so and offers **one** in-stock alternative: same product in another pack, then same brand, then same category.

### 4.3 How much to recommend

```
order-up-to = daily rate × (purchase frequency + 2 days delivery lead time) × 1.10 safety factor
suggested   = order-up-to − estimated on-hand
            capped at 1.25 × the largest quantity this retailer has ever bought at once
            capped at the distributor's available stock
            raised to the SKU's MOQ if below it
```

The agent opens by anchoring on last time ("पिछली बार 12 लिए थे, इस बार कितने भेज दूँ?"). It offers the suggested quantity, with a short reason, only when the retailer asks for advice. Retailers trust their own numbers more than a machine's, and the anchor gets a faster answer.

### 4.4 When to cross-sell and upsell

**At most two product suggestions a call.** A suggestion is a product the retailer did not ask for. The agent may lead with one due item, anchored on last time. Once the retailer's own items are in, it asks "anything else?" and makes the one cross-sell in the same turn. Code picks that moment: `set_order_item` returns the cross-sell cue once, with the first item added, and never in the same turn as a quantity upsell. Left to choose the moment itself, the voice model asked a bare "anything else?", heard "bas", and the cross-sell never came. The rest of the due list is only for when the retailer asks what else to take, and nothing outside the brief is ever suggested. A "no" ends that product for the call. "बस इतना ही" / "only this" ends suggestions altogether, the cross-sell included. The cross-sell is also skipped if the retailer is in a hurry, irritated or complaining. The quantity upsell (below) and one alternative for an out-of-stock item are separate.

We added this limit after testing showed the need for it. Before it, a retailer who said "only this" three times still heard four pitches, one product after another down the brief. The scenario harness now counts the suggestions in every test call, and a card that makes more than two fails, whatever else it got right.

Candidates are scored from four signals:

1. **The dataset's opportunity label, validated against history.** A trade-up label is used only if the retailer buys 200 ml and not 500 ml. A Saffola Gold label on a retailer who has never bought Saffola Gold becomes a first-time cross-sell. An Oats label on an oats buyer becomes the missing oats pack.
2. **Preferred brands never ordered.** For example, Livon is listed as a preferred brand but has never been ordered.
3. **Peer penetration.** The share of same-format outlets (kirana, mini-mart, …) that stock the SKU.
4. **Distributor stock.** The SKU must be in stock to qualify.

The pitch is concrete: what similar shops stock and the rupee margin per unit. The suggested trial quantity is half of what peers usually take, between 2 and 6 units. A "no" is accepted at once.

**Upsell, decided in code.** Each quantity in the brief is sized to cover the next order cycle, not just to repeat the last order. If the retailer asks for less than 75% of that (and at least 2 units less), `set_order_item` returns a one-time suggestion with the shop's own numbers: "आपके यहाँ महीने में करीब 16 बिकते हैं, 6 अगले order से पहले खत्म हो जाएँगे - 12 कर दूँ?". It is made at most once per call, never above distributor stock, and a "no" is final. Both outcomes are logged (`upsell_offered`, `upsell_accepted`), so the upsell rate is measurable. If the retailer already asks for enough, there is no upsell. Where history supports it, the cross-sell is the 200 ml → 500 ml trade-up.

For the 97 callable retailers today, the planner produces a validated cross-sell for every one. The sources are 42 peer patterns, 39 validated or adjusted labels, and 16 preferred-brand gaps. The cross-sells total ₹57,520 at trial quantities.

### 4.5 When to escalate to a human

| Trigger | What the agent does |
|---|---|
| Retailer asks for a person | Doesn't argue; creates an escalation and confirms that someone will call back |
| Complaint (short or wrong delivery, damage, billing) | Apologises, captures the details, creates a ticket and a high-priority escalation, then asks whether they still want to order |
| Two failed attempts to understand a product or number | Offers a call back from a human rather than guessing |
| Discount, scheme or credit request | Explains it cannot approve this, logs it for the sales team and continues at the billing price |
| Question it cannot answer | Promises a follow-up from the sales team; never makes something up |
| "Don't call me again" | Records DNC immediately, apologises and ends the call |

### 4.6 What the agent remembers between calls

Every finished call is saved, and the next call to the same shop starts from those records, the way a regular salesman remembers a shop:

- **An order placed earlier this cycle** is on its way: those items leave the recommendation and are not pitched again (the retailer can still ask for more).
- **An upsell the shop declined** is not offered again this cycle.
- **A callback time the shop asked for** stands until a call comes at or after that time, or an order is placed. Calling before it, the agent apologises and keeps the agreed time; at or after it, it says it is calling back as asked. The console warns when a call is placed early.
- **An open complaint ticket** is quoted back, and the same problem is not logged twice.
- **An order left unconfirmed when a call dropped** is offered again; it still needs the read-back and a yes.
- **A do-not-call request** holds after a restart.

Code chooses the one thing the agent mentions first. Left to itself, the voice model only said "thanks for your previous order"; given the fact, it said "आपका जो ऑर्डर आज सुबह Saffola Oats और Nihar Oil का लगा था, वो रास्ते में है". The memory is part of the brief, so it is released only after the identity check. In production it would come from the CRM's call history rather than local files.

## 5. Business impact

| Lever | Mechanism | Evidence / estimate |
|---|---|---|
| Retailer engagement | Every eligible outlet is called every cycle, inside its own calling window and in its own language, with a conversation about *its* shelf | 97 of 100 retailers callable today; 40% prefer 17:00–19:00, when human teams are thinnest |
| Calling productivity | Capacity no longer depends on headcount; concurrency is a configuration setting | 5 lakh calls/day ≈ 8,300 telecallers at 60 connected calls/day; the AI needs ~4,500 concurrent channels at peak |
| Order conversion | Callbacks are honoured at the requested time; due SKUs are known before the call; stock-outs are avoided before they happen | Callback, complaint and DNC paths built and tested; the next call follows them up (Section 4.6) |
| Average order value | Core basket sized to cover the next cycle, a one-time upsell when the retailer under-orders against their own sales, "also due" items and a cross-sell in every call | Cross-sell ≈ ₹590 per call at trial quantity (≈ 10% of the median typical order of ₹6,118) |
| Assortment penetration | Validated cross-sell from peer penetration and brand gaps, not from noisy labels | Validated cross-sells for 97 of 97 callable retailers today |
| Cost per order | ≈ ₹4.7 per connected AI call (₹3.1 voice model + ₹1.1 telephony + ₹0.5 infrastructure) vs ≈ ₹16 for a human call | At 60% conversion: ≈ ₹8 per order vs ≈ ₹27 |

Cost assumptions:
- **Gemini 4 Live paid tier:** about $0.005 per minute of audio in and $0.018 per minute of audio out, a secondhand figure ([toolcolumn.com](https://www.toolcolumn.com/learn/gemini-4-live-api-pricing-and-limits)).
- **Call shape:** the agent talks half the time in a 2.5-minute call; $1 = ₹88.
- **Telephony:** Plivo India at ₹0.38 per minute ([plivo.com](https://www.plivo.com/voice/pricing/in/)), for 3 minutes including ringing.
- **Human telecaller:** ₹16,659 a month ([Indeed](https://in.indeed.com/career/telemarketer/salaries)), plus 40% for seat, supervision and telephony, at 60 connected calls a day over 24 days.

The comparison deliberately excludes the human team's management layer and the AI's development and QA cost; both narrow the gap. The cost advantage is real but secondary. The main value is coverage, consistency and a data-driven recommendation in every call.

## 6. Scaling to 5 lakh outlets a day

### 6.1 Sizing

The data's calling windows determine capacity, not the daily total.

Assumptions:
- 2.5-minute connected calls.
- 75% of first attempts answered.
- 30-second unanswered attempts.

| Window | Share of outlets | Outlets | Dial attempts | Concurrent channels |
|---|---|---|---|---|
| 10:00–12:00 | 12% | 61,900 | 82,500 | ~1,400 |
| 12:00–14:00 | 29% | 1,44,300 | 1,92,400 | ~3,200 |
| 15:00–17:00 | 19% | 92,800 | 1,23,700 | ~2,100 |
| 17:00–19:00 | 40% | 2,01,000 | 2,68,000 | **~4,500** |

Shifting about a quarter of evening calls into the 15:00–17:00 window, where a retailer's preferences allow it, levels the two windows and cuts peak capacity from ~4,500 to ~3,300 channels.

### 6.2 Architecture at scale

```
Data platform (nightly)                 Real-time calling                                   Integration
DMS/SFA sales, stock ──► Planner ──►   Campaign service ─► Dialler ─► SIP trunks (2+ carriers)
 retailer master         call queue,     (windows, retries,   │
 outcomes feedback       briefs          callbacks, DNC)      ▼
                                                     Media relay pods (stateless, autoscaled)
                                                              │  audio
                                                              ▼
                                                     Voice model (provisioned, Indian region)
                                                              │  tool calls
                                                              ▼
                                                     Order and rules service ── session state (Redis)
                                                              │
                                                              ├─► Order queue ─► distributor DMS (idempotent order ids)
                                                              ├─► CRM: callbacks, tickets, escalations, DNC
                                                              └─► Call records ─► QA sampling, analytics, planner feedback
```

- **Stateless media relays.** One call is one websocket pair, so relays scale horizontally. Around 4,500 channels at peak is a modest fleet, at perhaps 100–200 concurrent calls per pod.
- **The model is the scarce resource.** Production needs provisioned throughput, or several projects and regions with the same failover logic the prototype already has, plus a second provider as a hot standby.
- **Telephony.** Use two or more carriers for redundancy and per-circle pricing. Numbers and templates must be DLT-registered, and calls go from the 140 or 1600 series as TRAI classification requires.
- **Integration.** Orders go to the distributor's DMS through a queue with idempotent order ids, so a retry can never create a duplicate order. Stock is read from the DMS at call time, not from a nightly snapshot.
- **Compliance.** Consent is captured at retailer onboarding, every list is scrubbed against DND, and calls are disclosed as automated and recorded.
  - TRAI's 2026 amendment reportedly treats AI voice calls as automated calls requiring DLT declaration, per secondary sources such as [dograh.com](https://www.dograh.com/hub/blogs/trai-rules-ai-calls). Legal should verify this against the notified text.
  - Personal data is handled under the DPDP Act.

### 6.3 Rollout

| Phase | Scope | Gate to the next phase |
|---|---|---|
| Pilot | 1 distributor, ~2,000 outlets, Hindi belt | Order accuracy ≥ 99.5% against human-reviewed recordings; conversion within 10% of the human team; complaint rate no higher |
| State | ~50,000 outlets, 2–3 languages | Cost per order and AOV targets met; DMS integration stable |
| National | 5 lakh outlets/day, all regional languages | Capacity proven at evening-peak load; QA sampling and retraining loop running |

## 7. Roadmap: from prototype to production

1. **Telephony.** Connect a SIP trunk to the existing media relay. It already speaks the same audio format a telephony stream uses: PCM, which needs resampling from 8 kHz for PSTN. Add voicemail and no-answer detection, and warm transfer to a human for escalations.
2. **Live data.** Read stock from the distributor's DMS at call time, push orders with idempotent ids, and receive delivery confirmations back. Read each shop's call history from the CRM as the agent's memory (the prototype reads its own saved calls), and reserve stock for confirmed orders so two shops on one distributor cannot be promised the same units.
3. **Regional languages.** 69 of the 97 callable retailers prefer Tamil, Marathi, Telugu, Gujarati, Bengali, Kannada, Malayalam, Odia or Assamese. The prototype already opens in each of them and continues in it: the voice model spoke every opening line back word for word, and a full Tamil call (identity, history, order, cross-sell, read-back, confirmation) ran end to end. Production needs native-speaker review of each language, local salutation rules, and the scenario suite passed in each language.
4. **Learning loop.** Feed call outcomes back to the planner: accepted versus suggested quantities (already logged as `upsell_offered` / `upsell_accepted`), cross-sell acceptance by signal, best time to call. Then A/B test recommendation policies.
5. **Quality and safety.** Automatically score every call (order accuracy, rule violations, sentiment), with human review of a sample. Add red-team scenarios to the suite and gate every prompt or model change on it.
6. **Commercial features.** Connect live schemes and offers from a scheme engine (the agent currently refuses to improvise discounts), credit-limit checks and payment links, and send a WhatsApp order confirmation after the call.
7. **Operations.** Real-time dashboards (calls, conversion, AOV, escalations, cost), alerting, and a fallback chain: second model provider, then cascaded voice, then human callback.

## Appendix A: structured order record (example)

```json
{
  "order_id": "ORD-20261120-R023-643C",
  "retailer_id": "R023", "retailer_name": "Patel Agency", "distributor_id": "D003",
  "call_id": "CALL-20261120-R023-D6CF84", "channel": "AI_TELECALL", "order_date": "2026-11-20",
  "lines": [{"sku_id": "P001", "product_name": "Parachute Coconut Oil", "pack_size": "500 ml",
             "quantity_units": 11, "selling_unit": "piece", "unit_price_inr": 176, "line_value_inr": 1936}],
  "total_units": 11, "order_value_inr": 1936, "pricing_basis": "Distributor_Billing_Price_INR",
  "confirmation_status": "CONFIRMED",
  "confirmation_evidence": {"retailer_words": "हाँ, सही है, कन्फर्म कर दो।", "read_back_version": 1},
  "validation": {"stock_checked_at_distributor": "D003", "stock_snapshot_date": "2026-11-20",
                 "all_lines_within_stock": true},
  "change_log": [{"action": "add", "sku_id": "P001", "from": null, "to": 11}]
}
```

## Appendix B: how to run

See `README.md`. In short: add a free Gemini key to `.env`, run `uvicorn app.server:app --port 8765`, open the console in Chrome and press **📞 Live voice**.
