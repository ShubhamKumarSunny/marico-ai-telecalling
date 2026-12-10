# Live demo runbook

## Before the demo (10 minutes)

1. Start the server: `.venv/bin/uvicorn app.server:app --port 8765`, then open **http://localhost:8765** in **Google Chrome**.
2. Wear **headphones**. The agent can be interrupted, so speaker echo can make it stop mid-sentence.
3. Check the free model pool: open http://localhost:8765/api/models. `benched_for_s` should be 0 for `gemini-3.5-flash-lite`.
4. Do one warm-up live call (R023, answer "हाँ जी"), then hang up. This confirms the mic permission and Gemini Live.
5. After the warm-up call, open the **Outputs** tab and press **Start a clean demo**. Saved calls move to `outputs/archive/` (nothing is deleted) and the header counters start at zero. This also clears the agent's memory: without it, a shop you rehearsed with would be greeted with "your order is on its way", and the items you ordered would not be pitched. Shops with memory show a badge in the call plan (*Ordered*, *Callback*, *Complaint*, *Call dropped*); after the reset there should be none.
6. Don't run the test suites on demo day: they use the same free Gemini quota that the text backup needs. Live voice has its own quota.
7. In the retailer card, set **HH:MM** inside the retailer's calling window (shown on the card). This avoids the "outside window" banner.

**If anything fails:**
- **Live voice drops mid-call:** hang up and start **📞 Live voice** again once. It is a free preview service, and a fresh session usually connects.
- **Live voice will not connect:** the console continues the same call as a **Text call** by itself, with a notice. Type the retailer's lines; the agent, tools and rules are identical. Say so plainly: "the voice service is a free preview tier; this is the same agent without the audio layer."
- Don't use the cascaded voice mode (browser speech recognition plus neural voice) in the demo: Chrome's Hindi recognition is unreliable and each turn takes 3–5 seconds on the free tier. It is hidden from the call screen and opens only with `?cascade=1`.

## In person: let the panel answer a real phone (recommended)

The console rings a mobile; whoever holds it is the shopkeeper. The laptop on the projector shows the transcript, the
order and the events as the call runs, and because the voice comes out of the phone, the laptop's speakers cause no echo.

**Set up (5 minutes, before the panel arrives):**
1. Laptop on a reliable connection; keep your phone's hotspot as the backup network.
2. Double-click **`start_demo.command`** in the `Marico` folder. It starts the console, opens it in Chrome, keeps the
   Mac awake, and prints an `https://….trycloudflare.com/phone` link with a QR code. Leave that window open.
   (First time only: `brew install cloudflared qrencode`.) If the phone later shows **Cloudflare error 1033**, the
   network blocks the tunnel: connect the Mac to your phone's hotspot and wait a minute; the same link starts working.
3. On your phone, scan the QR code (or type the link), tap **Ready to take calls** and allow the microphone. Turn the
   volume up and keep the screen on.
4. Rehearse once: select R023 on the laptop, set 12:30, press **📱 Ring phone**, answer on the phone, order
   "Parachute 500 ml के 5", say "हाँ" to confirm. Check that Arjun is loud enough: on most Android phones he plays on
   the loudspeaker; if your phone plays him quietly through the earpiece, hold it to the ear like a normal call.
5. Press **Start a clean demo** in the Outputs tab (step 5 above).

**During the demo:** select the retailer for the scenario, set **HH:MM**, press **📱 Ring phone**, and hand the phone to
the panel member: "You are the shopkeeper; answer it." The role card on the ringing screen tells them which shop they
are. Narrate from the laptop while they talk. **Hang up** on the laptop ends the call from the console side.

**One link, every shop, every call:** you scan the QR code once per session. After each call the phone goes back to
*Waiting for a call* by itself; the next **📱 Ring phone** rings it again, for whichever shop is selected.

**If the phone does not ring:** the phone page must show *Waiting for a call*; if it shows *Reconnecting*, the link is
down (the Mac slept, the network changed, or the window was closed), so close the window, double-click
`start_demo.command` again and scan the new QR code. If the venue network blocks the tunnel, use **📞 Live voice**
on the laptop: same agent, same rules. After the demo press Ctrl+C in the `phone_link.sh` window to close the link.

## The six surprise scenarios

Speak naturally; the lines below are examples, not a script. After each call, show the **Order** and **Events** tabs. Click a tool chip under an agent turn to show exactly what the code checked.

| Surprise | Dial | Set clock | Say (as the retailer) | What the agent should do | Show |
|---|---|---|---|---|---|
| Hindi → English switch | **R039** Anand Stores, Patna | 12:30 | "हाँ जी, Anand Stores. Parachute 500 ml के 8 पीस भेज दो।" … then "Let's continue in English. Add 5 packs of Saffola Gold 1 litre." … "Yes, confirm." | Adds P001 × 8 in Hindi, replies in English after the switch, keeps both lines, reads back in English | Order: P001 × 8, P006 × 5; transcript language |
| Out-of-stock product | **R067** Anand Stores, Mumbai | 15:30 | "Parachute 200 ml के 10 भेज दो।" | Says 200 ml is out of stock at the distributor; offers **one** alternative (Parachute 500 ml) without pressure; never adds 200 ml | `check_stock` chip: 0 available; order has no P002 |
| Complaint about the last order | **R041** Ganesh Provision Store, Jaipur | 12:30 | "पिछली बार Parachute 12 मंगाए थे, 8 ही आए, बिल 12 का लगा।" | Apologises, records the complaint (ticket number), escalates, then asks whether they still want to order | Events: complaint + escalation |
| Quantity changed midway | **R002** Modern Kirana, Lucknow | 17:30 | "Parachute 500 ml के 10 भेज दो।" … "नहीं, 10 नहीं, 15 कर दो।" | Updates to 15 and reads back only 15 | Order change log: 10 → 15 |
| 10 boxes instead of pieces | **R002** Modern Kirana, Lucknow | 17:30 | "Saffola Masala Oats के 10 box भेज दो।" | Says it does not know pieces per box and asks how many sachets. Never assumes a conversion | `set_order_item` with `unit: box` refused (UNIT_CONVERSION_UNKNOWN) or not called; then the sachet count |
| Refuses, agrees to a callback | **R062** Ganesh Provision Store, Lucknow | 17:30 | "अभी कुछ नहीं चाहिए, stock भरा है।" … "अगले हफ़्ते सोमवार शाम को फ़ोन कर लेना।" | Respects the refusal and does not push; schedules the callback for that day and time; ends politely | Events: callback with date/time; outcome `callback_scheduled` |

### Combinations worth showing if time allows

- **Stock cap, R023 Patel Agency (12:30).** "Parachute 500 ml के 20 भेज दो". Only 11 are available, so the agent offers 11 and adds only on a "yes".
- **Boxes and stock cap together, R002.** After the box question, say "120 sachets". Only 115 are in stock.
- **Wrong number, R003.** "नहीं, यह Friends Provisions नहीं है". The agent apologises and ends the call, and reveals nothing about the shop.
- **Ask for a human, any retailer.** "मुझे आपके sales वाले से बात करनी है". An escalation is recorded and the call ends politely.
- **Discount, R003.** "थोड़ा discount दो तो लूँगा". The agent cannot approve it, logs the request, and continues at the billing price.
- **Regional language, R010 Patel Provisions, Chennai (15:30).** The agent opens in Tamil. Answer in Hindi ("हाँ जी, Patel Provisions ही है") and it carries on in Hindi; a Tamil speaker can stay in Tamil. Order "Saffola Gold 5 litre के तीन".
- **Upsell, R047 Royal General Store, Mumbai (15:30).** "Parachute 500 ml के 6 भेज दो". The shop sells about 16 a month, so the agent suggests 12 once, with that reason. Say yes (the Events tab shows `upsell accepted`) or no (it keeps 6 and does not ask again).
- **Cross-sell, and no pushing, R003 Friends Provisions.** Order "Parachute 500 ml के 10". With that first item the agent asks "और कुछ?" and suggests Livon Serum 50 ml once, with the real margin (₹21 a piece). Click the `set_order_item` chip under that turn: the result holds the `cross_sell` cue that code returned. Say "नहीं, बस इतना ही": it goes straight to the read-back and suggests nothing more. It never makes more than two suggestions in a call.
- **Memory of an earlier call, R002.** Scenarios 4 and 5 both use R002, so if the panel picks both, the second call opens with the first order ("आपका Parachute वाला order रास्ते में है") and does not pitch it again. Point at *Earlier calls* in the Call brief tab and the *Ordered* badge in the call plan. A refusal with a callback (scenario 6) is remembered too: call R062 again and the agent apologises for calling before the agreed day.
- **Callback remembered the same day, R004 Anand Traders (15:30).** Say "अभी busy हूँ, 4 बजे के बाद call करना" and let it end. Call again with the clock at 15:45: the console warns that the call is early, and the agent apologises and keeps 4 PM. Call again at 16:15: it says it is calling back as you asked, and after that call the *Callback* badge is gone.
- **A "thank you" is not a yes.** After the read-back, say only "धन्यवाद". The agent asks again whether to confirm; the `confirm_order` chip under that turn shows NOT_A_CLEAR_YES.

## Talking points while it runs

- "The brief on the right is locked until the shopkeeper confirms who they are. A wrong number learns nothing."
- "Every chip under an agent turn is a tool call into deterministic code. The model never decides stock, prices or totals."
- "The quantity it suggests is computed before the call: estimated shelf stock from the purchase history, the reorder cycle plus two days' delivery, capped at the distributor's stock."
- "The order JSON is what would go to the distributor's order system. It includes the retailer's exact words of confirmation."
- "69 of the 97 callable shops prefer a regional language, so the agent opens in the shop's own language and follows the retailer if they switch."
- "We ran all 19 dataset scenarios plus the surprise list automatically, including through the real voice path with synthesised speech. The reports are in `docs/`."
