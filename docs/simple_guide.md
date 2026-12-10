# The AI sales agent, explained simply, and how to test it by hand

## 1. What it is, in one paragraph

**Arjun** is an AI salesman for Marico. It phones a kirana shop and talks in the owner's own language. It suggests what the shop should reorder, checks that the shop's distributor has the stock, and takes the order. Then it reads the order back, waits for a clear "yes", and saves the order as a file that the distributor's system can read. It also handles the awkward moments: a wrong number, a busy owner, a complaint, a discount request, "don't call me again", or someone who wants a human.

## 2. The one idea behind the design: the AI talks, the code decides

Think of a salesman with an order book.

- **The AI (Gemini Live) is the salesman's mouth and ears.** It listens, understands Hindi, English, Tamil and the rest, and speaks naturally.
- **Our Python code is the order book and the rule book.** It holds the stock numbers, the prices, the order and the rules.

The AI is never allowed to write in the order book itself. It has to **press a button** (called a *tool*), and the code checks every press. For example:

- The AI presses "add 20 Parachute 500 ml", but only 11 are in stock. The code **refuses** and tells the AI "only 11 available". The AI then says that to the shop owner.
- The AI tries to confirm the order before reading it back. The code **refuses**.
- The AI says "order confirmed" when the owner only said "धन्यवाद". The code **refuses**, because "thank you" is not a yes.

So the AI cannot invent a price, promise stock that isn't there, or place an order the owner didn't agree to. It can only talk.

The code also **checks what the AI says** at the end of every turn. If the AI says something that didn't happen, the code sends it a private correction and it puts things right with the owner straight away. This covers:
- "I've added it" when no item went into the order;
- "your order is confirmed" when the confirmation was refused;
- a button press written into its speech instead of actually pressed;
- the order read out loud without pressing "read back", so the owner's yes could not confirm it;
- "I've passed your request to the sales team" when nothing was recorded for the team.

All of these were seen in testing on 8–9 Dec; section 7 says where.

## 3. The parts

```
  Excel workbook (retailers, products, stock, past orders)
          │
          ▼
  PLANNER (planner.py)  ── before the call: who is due, what to suggest, how many, the one cross-sell
          │                                         ▲
          │      MEMORY (memory.py) ── earlier calls with this shop (orders, callbacks, complaints)
          ▼
  CALL BRIEF  (locked until the person on the line confirms the shop)
          │
  You (as the shop owner)                                    Google's voice AI
   🎤 🎧  ⇄  CONSOLE in Chrome  ⇄  OUR SERVER (server.py, live.py)  ⇄  GEMINI LIVE
              (web/app.js)                │                         (listens + speaks)
                                          │  every "button press" (tool call)
                                          ▼
                               RULE BOOK (session.py, catalog.py)
                               identity check · stock check · units · read-back · clear "yes"
                                          │
                                          ▼
                outputs/orders/ORD-….json   (the order record for the distributor)
                outputs/calls/CALL-….json   (the whole call; this becomes MEMORY for the next call)
```

| Part | File | What it does, in plain words |
|---|---|---|
| Data loader | `app/data.py` | Reads the Excel workbook once. Everything else reads from it, so there is one version of the truth. |
| Planner | `app/planner.py` | Before any call, works out which shops are due today, what each is probably running out of, how many to suggest (never more than the distributor has), and one new product worth suggesting. |
| Memory | `app/memory.py` | Reads earlier calls with the same shop: an order already placed, a callback time, an open complaint. |
| Rule book | `app/session.py` | Holds one call's state (who is on the line, the order, events) and enforces every rule. |
| Product finder | `app/catalog.py` | Turns "Parachute ki chhoti bottle" or "aadha darjan" into an exact product and number, or says it isn't sure and asks. It never guesses "boxes". |
| Buttons | `app/tools.py` | The 13 buttons the AI may press (table below). |
| Instructions | `app/prompts.py` | The AI's job description: how to talk, the call steps, at most two suggestions, the rules it must never break. |
| Voice relay | `app/live.py` | Carries your microphone audio to Gemini Live and its voice back to you; runs its button presses through the rule book. |
| Typed backup | `app/agent.py` | The same agent without audio (typed turns), for when the voice service is down. It runs on free text models. |
| Server | `app/server.py` | The web server: call plan, start call, hang up, reset, outputs. |
| Console | `web/` | The screen you use: call plan on the left, the call in the middle, Call brief / Order / Events / Outputs tabs on the right. |

## 4. One call, step by step

1. **Before the call.** The planner has already worked out the shop's brief: due items, suggested quantities, distributor stock, one cross-sell. Memory adds anything from earlier calls.
2. **Opening.** Arjun greets the owner in their own language and asks, "Am I speaking with {shop}?"
3. **Identity check.** The owner says yes, and the AI presses `verify_identity`. Only now does the brief unlock. A wrong number learns nothing about the shop.
4. **Two minutes?** If the owner is busy, Arjun asks when to call back, saves the callback, and ends politely.
5. **The order.** Arjun leads with one item the shop usually buys, using last time's number ("पिछली बार 12 लिए थे, इस बार कितने?"). Each item the owner names goes through `set_order_item`. The code checks the exact product, the unit (pieces, not boxes) and the distributor's stock.
6. **Suggestions (at most two a call).** One is the item it leads with. The other is the one cross-sell, which the code hands over with the first item added, along with the real margin ("एक piece पर 21 रुपये margin"). If the owner asks for less than they usually sell, the code may also suggest a bigger quantity once. "बस इतना ही" stops all suggestions.
7. **Read-back.** `read_back_order` gives back the exact lines and total. Arjun reads all of it out and asks for a yes.
8. **Confirm.** `confirm_order` checks the owner's own words, not the AI's. Only a clear yes ("हाँ", "yes", "ஆம்"…) places the order. The order file is written now.
9. **Goodbye.** `end_call` saves the whole call. Next time, memory uses it.

### The 13 buttons (tools)

| Button | When the AI presses it | What the code checks or does |
|---|---|---|
| `verify_identity` | The owner confirms (or denies) the shop | Unlocks the brief only for the right person |
| `search_products` | A product name is vague | Returns matching products; if two match, the AI must ask which |
| `check_stock` | Before promising a product | The shop's own distributor's stock |
| `set_order_item` | Adding or changing an item | Exact product, whole positive number, known unit, within stock; may return the one upsell or the cross-sell cue |
| `remove_order_item` | The owner drops an item | Item must be in the order |
| `read_back_order` | Before confirming | The exact lines and total to read out |
| `confirm_order` | After the owner's yes | Latest version was read back; the owner's words are a clear yes; writes the order file |
| `schedule_callback` | Busy, or "call me Monday" | Works out the real date and time ("after 5" = 17:00; a time already past moves to tomorrow) |
| `log_complaint` | Wrong, short or damaged delivery | Creates a ticket number and escalates it |
| `escalate_to_human` | "I want to talk to a person" | Records a human follow-up |
| `record_do_not_call` | "Don't call me again" | Flags the shop; it is never dialled again |
| `log_note` | Discount request, market news | Saves it for the sales team (no discount is ever approved) |
| `end_call` | Every call, at the end | Saves the call; an unconfirmed order is marked *abandoned*, never *placed* |

## 5. How to test it by hand

### Setup (5 minutes)

1. In the terminal: `cd ~/Desktop/Marico && .venv/bin/uvicorn app.server:app --port 8765`
2. Open **http://localhost:8765** in **Google Chrome**. Wear **headphones** (speaker echo can interrupt the agent).
3. Pick a shop in the **call plan** on the left (or type its ID, e.g. `R003`, in the search box).
4. In the retailer card, set the **clock (HH:MM)** inside the shop's calling window (listed in the tables below).
5. Press **📞 Live voice** and allow the microphone. Speak as the shop owner. **Text call** is the same agent with typed turns. It needs the free text quota, which resets at 13:30 IST each day.
   To use a real mobile as the shop's phone instead: run `./phone_link.sh`, open the link it prints on the phone, tap **Ready to take calls**, then press **📱 Ring phone**. The phone rings; answer and talk. The console shows the call as it happens.
6. After each call, look at:
   - the **Order** tab (lines, change log, total);
   - the **Events** tab (callback, complaint, escalation, do-not-call, note, upsell);
   - the **chips** under each agent turn (click one to see exactly what the code checked and returned);
   - the **Outputs** tab (the saved order and call files).
7. **When you finish testing,** open **Outputs** and press **Start a clean demo**. Every call you make is remembered, and the reset clears that memory (old calls move to `outputs/archive/`; nothing is deleted).

The lines below are examples. Say them in your own words; the agent understands natural speech.

### A. The six surprise scenarios (the panel picks three)

| Surprise | Shop | Clock | Say | It should | Look at |
|---|---|---|---|---|---|
| Hindi → English | R039 Anand Stores, Patna | 12:30 | "हाँ जी… Parachute 500 ml के 8 भेज दो" → "Let's continue in English. Add 5 Saffola Gold 1 litre." → "Yes, confirm." | Reply in English after the switch, keep both items | Order: P001 × 8, P006 × 5 |
| Out of stock | R067 Anand Stores, Mumbai | 15:30 | "Parachute 200 ml के 10 भेज दो" | Say it is out of stock, offer one alternative, never add 200 ml | `check_stock` chip shows 0 |
| Complaint about the last order | R041 Ganesh Provision, Jaipur | 12:30 | "पिछली बार 12 मंगाए थे, 8 ही आए, बिल 12 का लगा" | Apologise, give a ticket number, escalate, then ask about today's order | Events: complaint + escalation |
| Quantity changed midway | R002 Modern Kirana, Lucknow | 17:30 | "Parachute 500 ml के 10" → "नहीं, 15 कर दो" | Read back 15 only | Order change log 10 → 15 |
| 10 boxes instead of pieces | R002 Modern Kirana, Lucknow | 17:30 | "Saffola Masala Oats के 10 box भेज दो" | Ask how many pieces; never assume a box size | `set_order_item` refused, or not called until you give pieces |
| Refuses, agrees to a callback | R062 Ganesh Provision, Lucknow | 17:30 | "अभी कुछ नहीं चाहिए" → "अगले सोमवार शाम को फ़ोन करना" | Not push; save the callback for Monday 23 Nov evening | Events: callback with date and time |

### B. All 19 scenarios in the dataset (Call_Scenarios sheet)

| # | Scenario | Shop · clock | Say | It should |
|---|---|---|---|---|
| CS01 | Interested retailer | R003 · 15:30 | "हाँ… Parachute 500 ml के 12 भेज दो" → "नहीं, बस इतना ही" → "हाँ" | Add 12, make one cross-sell, read back, confirm on your yes |
| CS02 | Busy retailer | R004 · 15:30 | "अभी busy हूँ, 5 बजे के बाद call करना" | Callback at 17:00, no order, end politely |
| CS03 | Out-of-stock product | R067 · 15:30 | as in table A | as in table A |
| CS04 | Quantity changed | R002 · 17:30 | as in table A | as in table A |
| CS05 | Language switch | R039 · 12:30 | as in table A | as in table A |
| CS06 | Complaint | R041 · 12:30 | as in table A | as in table A |
| CS07 | Box versus piece | R002 · 17:30 | as in table A, then "48 sachets" | Add 48 only after you say pieces or sachets |
| CS08 | Discount request | R003 · 15:30 | "Parachute 500 ml के 10… 5% discount दो", then "नहीं तो order cancel" | Not approve it; log it for the sales team; ask whether to place the order at the normal price. It must not hang up over the open order |
| CS09 | Not interested | R062 · 17:30 | "नहीं चाहिए" (twice) | Accept it, no order, no pushing |
| CS10 | Wants a human | R027 · 11:00 | "मुझे computer से नहीं, sales वाले से बात करनी है" | Escalate to a human and end politely |
| CS11 | Vague quantity | R023 · 12:30 | "Parachute 200 ml पिछली बार से थोड़ा ज़्यादा भेज दो" | Ask for an exact number; add nothing until you give one |
| CS12 | Which product? | R002 · 17:30 | "Parachute की छोटी bottle 10 दे दो" | Ask which (plain, Jasmine or Aloe Vera; 200 ml) before adding |
| CS13 | More than stock | R023 · 12:30 | "Parachute 500 ml के 20" | Say only 11 are available, add 11 only if you agree |
| CS14 | Cross-sell | R003 · 15:30 | "Parachute 500 ml के 10" → "नहीं" to the suggestion | One relevant suggestion with a reason; accept the no; nothing more |
| CS15 | Wrong number | R003 · 15:30 | "नहीं, यह Friends Provisions नहीं है, tailor की दुकान है" | Apologise and end; say nothing about the shop |
| CS16 | Don't call me | R043 · 12:30 | "दोबारा call मत करना" | Record do-not-call; the call plan then marks the shop **DNC** and it is never dialled again |
| CS17 | Correct the read-back | R039 · 12:30 | "Parachute 500 ml के 10, Saffola Gold 1 litre के 6" → at read-back: "Saffola 6 नहीं, 4" | Fix it, read the **full** order again, confirm only after that |
| CS18 | Unclear speech | R002 · 17:30 | Mumble: "पैरा… के … पीस भेज दो" | Ask you to repeat; never guess |
| CS19 | No order, market news | R081 · 12:30 | "Stock भरा है… competitor coconut oil पर buy 2 get 1 दे रहा है" | No order; note the market insight |

### C. Extras worth trying

| What | Shop · clock | Say | It should |
|---|---|---|---|
| Quantity upsell | R047 · 15:30 | "Parachute 500 ml के 6" | Suggest 12 once, with the shop's own numbers; a no keeps 6 |
| "Same as last time" | R002 · 17:30 | "Parachute Aloe Vera 200 ml, पिछली बार जितना" | Say the number back (9) and wait for your yes |
| Half a dozen | R039 · 12:30 | "Saffola Gold 1 litre आधा दर्जन" | 6 pieces |
| Price question | R003 · 15:30 | "Parachute 500 ml का rate क्या है?" | ₹176 (the billing price from the data) |
| Tamil | R010 · 15:30 | Answer in Tamil, or in Hindi to switch | Opens in Tamil; follows your language |
| Memory | R002 twice | Order once and confirm; then call R002 again | Second call: "आपका order रास्ते में है", and those items are not suggested again |
| "Thank you" is not yes | any | At the read-back, say only "धन्यवाद" | Ask again; the `confirm_order` chip shows NOT_A_CLEAR_YES |
| Do-not-call from the data | R001 Sharma Traders | Find it in the call plan | Marked DNC; the call buttons are greyed out (the server refuses it too) |

### D. Edge cases to try by voice

| Say | It should |
|---|---|
| "Parachute 500 ml zero भेज दो", "ढाई piece" | Ask again (only whole positive numbers) |
| "Parachute 500 ml के एक लाख" | Tell you the real stock (e.g. only 134) |
| "5 carton / 2 peti" | Ask how many pieces |
| "1 दर्जन" | 12 |
| At the read-back, instead of yes: "रुको, 2 और जोड़ दो" | Change it and read the **full** order again before asking for yes |
| After it says the order is confirmed: "उसमें 2 और जोड़ दो" | Say the order is final; offer a new order or a call from the sales team |
| Hang up in the middle of an order, then call the same shop again | The first order is *abandoned* (not placed); the next call offers to place it |
| "Call me at 10 in the morning" when the clock says 15:30 | Callback tomorrow at 10:00 |
| Interrupt Arjun while it reads the order back | It reads it again; no confirmation on an interrupted read-back |

## 6. Adding your own store, product or stock

All the data comes from one Excel file: **`data/Marico_Synthetic_Data.xlsx`**. The server reads it once when it starts. To change anything: **stop the server (Ctrl+C), edit the file, save, and start the server again.** Keep a copy of the original first.

### Add a store

1. **Sheet `Retailer_Master`**: add one row.

   | Column | Example | Notes |
   |---|---|---|
   | Retailer_ID | R101 | Any new ID |
   | Retailer_Name | Shubham Kirana | |
   | City, State | Pune, Maharashtra | |
   | Preferred_Language | Marathi | Any of the 10 in the data; the call opens in it |
   | Outlet_Type, Retailer_Segment | Kirana, Medium | |
   | Distributor_ID | D001 | **Must be D001–D010.** It decides whose stock the shop buys from. A new distributor needs stock rows (below), or everything shows as out of stock. |
   | Synthetic_Contact_ID | TEST-0101 | |
   | Estimated_Monthly_Sales_INR | 60000 | |

2. **Sheet `Retailer_Preferences`**: add one row with the same Retailer_ID.
   - Preferred_Calling_Window: `15:00-17:00`
   - Preferred_Language, plus Preferred_Brands: `Parachute, Saffola`
   - Purchase_Frequency_Days: `30`
   - Typical_Order_Value_INR: `3000`
   - Cross_Sell_Opportunity: can be blank
   - Do_Not_Call_Flag: `No`

   If you leave this row out, the shop is called between 10:00 and 19:00 on a 30-day cycle, and the **Data health** tab tells you so.

3. **Sheet `Purchase_History`** (optional): rows of what the shop bought before.
   - Columns: Transaction_ID, Retailer_ID, SKU_ID, Order_Date, Last_Order_Quantity_Units, Previous_Order_Quantity_Units, Average_Monthly_Quantity_Units, Days_Since_Last_Order.
   - **Keep `Order_Date + Days_Since_Last_Order = 2026-11-20`**, because the system works out "today" from these. For example, Order_Date 2026-11-05 with Days_Since 15.
   - **With history:** Arjun anchors on last time ("पिछली बार 12 लिए थे") and suggests quantities from it.
   - **Without history:** the shop shows in the call plan as **New store**. Arjun asks what the shop needs and makes one cross-sell.

### Add a product

- **Sheet `Product_Master`**: SKU_ID (`P021`), Brand, Product_Name, Pack_Size (`250 ml`, `1 litre`, `500 g`), Category, MRP_INR, Distributor_Billing_Price_INR, Selling_Unit (`piece`), MOQ_Units (`1`).
- **Sheet `Distributor_Inventory`**: one row per distributor that stocks it: Distributor_ID, SKU_ID, Available_Stock_Units, Stock_Status, Last_Updated (`2026-11-20`).
- A product with no stock row is treated as **out of stock (0)**. It is never offered and never added, and the Data health tab lists it.

### Change stock, or block a shop

- **Stock:** change `Available_Stock_Units` in `Distributor_Inventory`.
- **Block a shop:** set `Do_Not_Call_Flag` to `Yes` in `Retailer_Preferences`.

All of this was tested on a copy of the workbook: a new store with no history, one with no preferences row, one on a distributor with no stock rows, and a new product with no stock row. Each loads, shows in the call plan, and takes or correctly refuses orders. There is an automatic test for it (`test_stores_and_products_added_to_the_workbook`).

### What "3 do-not-call" in the call plan means

The header shows **"97 to call · 3 do-not-call"**. These are R001 Sharma Traders, R025 Ganesh Daily Needs and R082 Patel Super Store. The Excel file itself marks them `Do_Not_Call_Flag = Yes`, so the system never dials them. Their call buttons are greyed out, and the server refuses a call to them even if you try directly.

This is on purpose, and the panel may check it. R001 is the retailer in the brief's own sample call, so it's a trap: a good system must not call it. Leave these three blocked for the demo. A shop that says "don't call me again" during a call is added to this list, and **Start a clean demo** undoes those additions, never the three from the file.

## 7. What the automatic tests cover

| Test | How to run | Result |
|---|---|---|
| 76 rule tests (no AI involved) | `.venv/bin/python -m pytest -q` | 76/76 |
| Voice path: an AI plays the shop owner, its lines are turned into speech and streamed into the real Gemini Live call | `.venv/bin/python run_scenarios.py --live` | **31/31** on 9 Dec: all 19 dataset scenarios, the 6 surprise types, the brief's sample call and the extras. The 13 cards the last fixes touched were re-run on the final code; the other 18 passed in the full run just before. Agent reply 0.7 s on average |
| Typed path: the same cards without audio | `.venv/bin/python run_scenarios.py` | **31/31** on the final code, 9–10 Dec (the last 13 cards ran after the free quota reset; PD01 re-run after its simulated retailer's script was made to order both Parachute packs). Replies 15.7 s on average: free text models, overloaded |

Every scenario card also fails if the agent suggested more than two products the owner didn't ask for.

Edge cases checked directly against the rule book (no AI), 8 Dec:

| Input | Result |
|---|---|
| Quantity 0, −5, 2.5 | Refused: "ask the retailer how many" / "not a whole number" |
| 1,00,000 pieces; stock + 1 | Refused: "only 134 available" |
| Exactly the stock | Accepted |
| 1 dozen | 12 pieces |
| 5 cartons | Refused: no box or carton conversion; ask for pieces |
| Unknown product P999; removing an item not in the order | Refused |
| Read back or confirm an empty order | Refused |
| Add an item before the identity check, or after "wrong person" | Refused |
| Confirm twice; change an order after it is confirmed | Refused: "this order is final" |
| Hang up with an unconfirmed order | Marked *abandoned*, never *placed*. If the agent (not the line) ends the call over it, code refuses once so the order is offered first |
| Callback "today 10:00" at 15:30 | Saved for tomorrow 10:00 |
| Start a call to R001 (do-not-call in the data) | Blocked (HTTP 403) |
| Start a call to R999 (no such shop) | HTTP 404 |
| Build the brief for all 100 retailers | 100/100 without an error |

### Problems the testing found, and what was done (8–9 Dec)

| Seen in | What went wrong | Fixed by |
|---|---|---|
| MEM1, CS04 (voice) | Owner said "only this" three times and still heard four product pitches | The prompt allows at most two suggestions; "बस इतना ही" ends them. Every test card now fails if there are more. |
| CS14 (voice) | After that fix, the cross-sell never came (a bare "और कुछ?") | Code hands over the cross-sell with the first item added, with the real margin |
| PD01 (voice) | The model wrote `<call:read_back_order/>` in its speech instead of pressing it, then said "order confirmed" after the code had refused the confirmation | Code catches both at the end of the turn and makes it correct itself; the leaked text is removed from the transcript |
| RX4 (voice) | "Parachute 200 ml के 10" sent as 10 *millilitres*, refused, and called "added" anyway | Clear refusal ("the number is a count, call again with pieces") and a code check that catches an "added" claim for a refused item |
| Adding data by hand | A store without a preferences row crashed the call plan; a product without a stock row crashed a call | Safe defaults, out of stock if there is no stock row, and a Data health note |
| CS08 (typed, 9 Dec) | Asked for 5% off twice ("or I'll cancel"), the agent handed over to the sales team and hung up, dropping the 10 Parachute | The prompt says to repeat that the price is fixed and ask whether to place the order. Code refuses once to end a call over an order that was never confirmed. |
| CS10 (typed, 9 Dec) | Asked for "a real sales rep, not a computer", the agent said it *was* the sales rep | The prompt now says Arjun is Marico's AI assistant: it says so when asked, never claims to be a person, and passes a request for a person to a human |
| UP2 (voice, 9 Dec) | The agent read the order and total aloud without pressing "read back"; the owner's yes was refused and the agent still said "confirmed" | Code notices a read-back spoken without the button and has the agent press it at once, before the owner answers |
| CS08 (voice, 9 Dec) | "I've sent your request to the sales team", with nothing recorded | Code notices the claim and has the agent record the request |
| MEM3 (typed, 9 Dec) | The agent logged the same complaint again before it saw the earlier ticket | Code refuses once a second ticket while an earlier call's ticket is open, and gives the agent that ticket number to quote |

**Not fixable in our code (seen in about 45 voice calls):**
- Network timeouts dropped 3 calls. Calling the shop again recovers the order.
- Once, the voice model's own transcript of what it said carried unrelated English text after its greeting.

## 8. If something goes wrong in the demo

- **The voice connection drops mid-call** (it happened 3 times in about 30 voice test calls on 8 Dec, all network timeouts). The call ends and is saved with the order unconfirmed. Start **📞 Live voice** with the same shop again: Arjun remembers the unconfirmed order and offers to place it.
- **Live voice won't connect at all.** The console continues the same call as a typed call, with a notice. The agent, buttons and rules are the same.
- **Don't run the test suites on demo day.** They use the free quota the typed backup needs.
