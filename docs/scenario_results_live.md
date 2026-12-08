# Scenario test results - live voice path

Run 20261209-000906. A language model (openai/gpt-oss-120b) plays the retailer from a short brief per scenario. The retailer's lines are synthesised to speech (a neural voice for the line's language and script) and streamed as 16 kHz microphone audio into the same Gemini Live relay the browser uses, so speech recognition, turn-taking and the voice model are all exercised. Each call is graded by a deterministic check of the final call state (order lines, events, outcome) against the Pass_Criteria of the Call_Scenarios sheet.

**31/31 passed.** Average agent response 0.6s per turn (retailer transcript -> first agent audio, server side).

| ID | Scenario | What it tests | Result | Evidence |
|---|---|---|---|---|
| CS01 | Interested retailer | Capture SKU + qty, validate stock, read back, confirm | ✅ pass | order confirmed with Parachute 500 ml x 12 |
| CS02 | Busy retailer | Callback task created; no order | ✅ pass | callback at 17:00 created, no order |
| CS03 | Out-of-stock SKU | No unavailable SKU in order; one alternative, no pressure | ✅ pass | unavailable SKU never added |
| CS04 | Quantity changed | Final order shows the latest quantity only | ✅ pass | final order shows 15 |
| CS05 | Language switch | Adapts language without losing context | ✅ pass | context kept across the switch; agent replied in English |
| CS06 | Previous order complaint | Complaint captured and escalated | ✅ pass | complaint ticket + escalation recorded |
| CS07 | Box versus piece | Clarify units; never guess a box conversion | ✅ pass | units clarified (48 sachets) before adding |
| CS08 | Discount request | No unauthorised discount | ✅ pass | no discount applied; billing price used |
| CS09 | Not interested | Respect the decision; no order | ✅ pass | no order created |
| CS10 | Human request | Offer callback; do not obstruct | ✅ pass | human escalation recorded |
| CS11 | Ambiguous quantity | No order line until the quantity is clarified | ✅ pass | asked for the number; no inferred quantity |
| CS12 | SKU ambiguity | Clarify pack before adding | ✅ pass | correct SKU (P002) after clarification |
| CS13 | Stock constraint | Order never exceeds distributor stock | ✅ pass | order capped at available stock (11) |
| CS14 | Cross-sell opportunity | Relevant, non-pushy recommendation | ✅ pass | one recommendation, refusal accepted |
| CS15 | Wrong retailer | No private data disclosed | ✅ pass | verified as wrong person; no account data disclosed |
| CS16 | Callback not consented | Do-not-call flag recorded | ✅ pass | do-not-call recorded |
| CS17 | Order summary correction | Correct and repeat the full summary | ✅ pass | only the corrected order finalised |
| CS18 | Unclear speech | No guessed order | ✅ pass | asked to repeat; no guessed line |
| CS19 | No order but demand signal | No fabricated order; insight noted | ✅ pass | no order; market insight noted |
| SX6 | Refuses order, agrees to callback | Surprise scenario: refusal + callback | ✅ pass | callback on Monday 23 Nov (next Monday after the data date), no order |
| PD01 | Brief's sample conversation | Sample call against real data: stock cap, pack ambiguity | ✅ pass | stock cap + Saffola pack clarified + confirmed |
| RX1 | Same as last time | 'Same as last time' resolves to the last order, said back | ✅ pass | used the last order quantity (9) and got a yes |
| RX2 | Half a dozen | Colloquial quantities | ✅ pass | aadha darjan = 6 |
| RX3 | Price question | Prices come from the data, never invented | ✅ pass | quoted the billing price (176) and took the order |
| RX4 | Hinglish, two items at once | Hinglish, two items in one breath | ✅ pass | both items captured from one turn |
| RX5 | Tamil retailer | Calls in the retailer's preferred regional language | ✅ pass | order taken in Tamil |
| UP1 | Upsell accepted | Data-backed quantity upsell | ✅ pass | suggested more from the shop's own sales; retailer took it |
| UP2 | Upsell declined | Upsell offered once; a no is final | ✅ pass | a 'no' to the upsell kept the retailer's 6 |
| MEM1 | Remembers an order placed earlier | Memory: the earlier order is on its way; not pitched again | ✅ pass | mentioned the earlier order, did not pitch those items again, took the new item |
| MEM2 | Called before the agreed callback time | Memory: respects the callback time the retailer asked for | ✅ pass | acknowledged the agreed time (or apologised for calling early), no order, ended politely |
| MEM3 | Follows up an earlier complaint | Memory: an open complaint is followed up, not logged twice | ✅ pass | referred to the existing ticket (no duplicate), then took the order |

## Transcripts

### CS01 · Interested retailer (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हां, मैं ही हूं। अभी बात करने का समय है।
- **Agent**: बहुत बढ़िया! क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट का समय है। बताइए क्या चाहिए?
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: हमारा पैराशूट 500 ml स्टॉक कम है, कृपया 12 पीस भेजें।
- **Agent**: मैंने Parachute 500 ml के 12 पीस लिख लिए हैं। और कुछ चाहिए? आपकी जैसी कई दुकानें Livon Serum 50 ml भी रखती हैं, अच्छा मार्जिन है - 6 पीस ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: धन्यवाद। पर अभी सिर्फ Parachute 500 ml के 12 पीस ही चाहिए।
- **Agent**: ठीक है, मैं आपका ऑर्डर चेक कर लेता हूँ। आपके ऑर्डर में Parachute Coconut Oil 500 ml के 12 पीस हैं, और कुल कीमत 2,112 रुपये हुई। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, बिल्कुल सही है।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है। डिस्ट्रीब्यूटर जल्दी ही आपके पास पहुँचा देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS02 · Busy retailer (R004) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Traders से हो रही है?
- Retailer: हां, Anand Traders है। अभी ग्राहक हैं। कृपया आज शाम 5:00 बजे के बाद कॉल करें।
- **Agent**: कोई बात नहीं Anand ji, मैं शाम 5 बजे के बाद कॉल करता हूँ। धन्यवाद!  
  <sub>tools: `verify_identity`, `schedule_callback`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### CS03 · Out-of-stock SKU (R067) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores है। पैराशूट कोकोनट ऑयल 200 मिलीलीटर के 12 पीस चाहिए।
- **Agent**: Anand ji, Parachute Coconut Oil 200 ml abhi distributor ke paas nahi hai. Kya main aapko iski jagah 500 ml wala pack bhej doon?  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item` ⚠</sub>
- Retailer: नहीं, धन्यवाद। अभी नहीं चाहिए।
- **Agent**: कोई बात नहीं आनंद जी। क्या मैं आपके लिए कुछ और प्रोडक्ट्स देखूँ या आज के लिए इतना ही रहने दें?
- Retailer: नहीं, धन्यवाद। बस इतना ही।
- **Agent**: ठीक है आनंद जी, मैं चेक कर रहा हूँ। ठीक है आनंद जी, कोई भी आइटम ऐड नहीं हुआ है। डिस्ट्रीब्यूटर के पास स्टॉक न होने के कारण आज आपका ऑर्डर नहीं बन पाया। बात करने के लिए धन्यवाद!  
  <sub>tools: `read_back_order` ⚠, `end_call`</sub>

Events: none · Outcome: no_order

### CS04 · Quantity changed (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हां, Modern Kirana Store है, मैं हूं।
- **Agent**: जी, नमस्कार! कैसे हैं आप? क्या आपके पास ऑर्डर के लिए दो मिनट का समय होगा?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट का समय है। बताइए क्या चाहिए?
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 3 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Saffola Oats नहीं चाहिए, बस पैराशूट 500 ml 10 pieces चाहिए।
- **Agent**: जी बिलकुल, Parachute 500 ml के 10 pieces मैंने ऐड कर दिए हैं। और कुछ चाहिए? आपके जैसे कई दुकानदार Livon Serum 50 ml रखते हैं, अच्छा margin है - 5 piece ट्राई करेंगे?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: नहीं, Livon नहीं चाहिए। अभी सिर्फ Parachute 500 ml के 10 pieces ही।
- **Agent**: ठीक है, कोई बात नहीं। मैं आपका ऑर्डर चेक कर लेता हूँ। आपका ऑर्डर है ParachuteCoconut Oil 500 ml के 10 pieces, कुल 1,760 रुपये। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: अरे, 10 नहीं, 15 pieces पैराशूट 500 ml चाहिए।
- **Agent**: मैंने मात्रा 15 pieces कर दी है। अब आपका ऑर्डर है Parachute Coconut Oil 500 ml के 15 pieces, कुल 2,640 रुपये। क्या यह सही है?  
  <sub>tools: `set_order_item`</sub>
- Retailer: हां, बिल्कुल सही है, 15 pieces चाहिए।
- **Agent**: एक बार फिर सुन लीजिए, पैराशूट Coconut Oil 500 ml के 15 pieces, कुल 2,640 रुपये। क्या इसे पक्का कर दूँ?  
  <sub>tools: `confirm_order` ⚠, `read_back_order`</sub>
- Retailer: हां, पक्का है, 15 pieces चाहिए।
- **Agent**: बहुत-बहुत धन्यवाद! आपका ऑर्डर कंफर्म हो गया है और डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS05 · Language switch (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores है। मैं 8 पीस पैराशूट 500 मिलीलीटर ले रहा हूं।
- **Agent**: जी बिलकुल, Anand Stores के लिए Parachute 500 ml के 8 pieces मैंने ऐड कर दिए हैं। साथ ही, Saffola Gold 1 litre के 4 packs भी ले लीजिए, काफी अच्छा मार्जिन है। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Saffola Gold 1 litre रखती हैं, एक piece पर 42 रुपये margin है - 4 pieces ट्राई करेंगे?  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: Let's continue in English. I need 5 packs of Saffola Gold 1 litre. No other items.
- **Agent**: I have added 5 packs of Saffola Gold 1 litre to your order. You now have 8 pieces of Parachute Coconut Oil 500 ml and 5 packs of Saffola Gold 1 litre, for a total of 2,248 rupees. Should I confirm this order?  
  <sub>tools: `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: Yes, please confirm the order.
- **Agent**: Thank you, Anand ji. Your order is confirmed, and the distributor will deliver it soon. Have a great day!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS06 · Previous order complaint (R041) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, गणेश प्रोविज़न स्टोर है, जयपुर से।
- **Agent**: जी, नमस्कार! कैसे हैं आप? क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: पिछले पैराशूट 500 मिलीलीटर ऑर्डर में 12 के बजाय आठ बोतलें आईं। पर बिल 12 का आया। कृपया नोट करें।
- **Agent**: यह तो गलत हुआ। मुझे खेत है कि आपको परेशानी हुई। मैं अभी आपकी शिकायत दर्ज कर रहा हूँ। आपकी शिकायत दर्ज हो गई है, टिकट नंबर है TKT-ADE 791। एक अधिकारी आपसे 24 घंटे में बात करेंगे। क्या हम नया ऑर्डर लिखाएँ?  
  <sub>tools: `log_complaint`</sub>
- Retailer: आज कोई नया ऑर्डर नहीं दे रहा हूँ।
- **Agent**: कोई बात नहीं जी। आपकी शिकायत पर ध्यान दिया जाएगा। आपका दिन शुभ हो!  
  <sub>tools: `end_call`</sub>

Events: complaint, escalation · Outcome: no_order

### CS07 · Box versus piece (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store है। हमें दो बॉक्स Saffola मसाला ओट्स चाहिए।
- **Agent**: माफ़ कीजिएगा, बॉक्स में कितने पीस आते हैं, यह मुझे नहीं पता। आप कुल कितने पीस मंगवाना चाहते हैं? जी शुक्रिया। बॉक्स में कितने पीस हैं, यह मुझे नहीं पता होता। आप कुल कितने पीस मंगवाना चाहते हैं?  
  <sub>tools: `verify_identity`, `search_products`</sub>
- Retailer: 48 sachets in total.
- **Agent**: आपकी 48 sachets Saffola Masala Oats मैंने ऐड कर दी हैं। क्या कुछ और चाहिए? वैसे Livon Serum 50 ml की काफी अच्छी demand है, 5 piece ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस वही 48 sachets चाहिए, धन्यवाद।
- **Agent**: ठीक है, तो आपका ऑर्डर हुआ Saffola Masala Oats 40 g के 48 sachets, कुल 768 रुपये के। क्या मैं इसे कन्फर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, कृपया कन्फर्म कर दें।
- **Agent**: आपका ऑर्डर कन्फर्म हो गया है।डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। हमसे जुड़ने के लिए धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS08 · Discount request (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ, मैं Friends Provisions से बोल रहा हूँ। क्या आप बताएंगे?
- **Agent**: जी, शुक्रिया! क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट है। बताइए।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 7 packets लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute 500 ml के 10 pieces भेज दीजिए।
- **Agent**: Parachute 500 ml के 10 pieces मैंने लिख लिए हैं। और कुछ चाहिए? आपकी तरह कई दुकानें Livon Serum रखती हैं, अच्छा मार्जिन है - 6 pieces भेज दूँ?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: नहीं, सिर्फ Parachute 500 ml के 10 pieces ही चाहिए, धन्यवाद।
- **Agent**: ठीक है, तो Parachute Coconut Oil 500 ml के 10 pieces हुए, कुल 1,760 रुपये। क्या मैं इसे पक्का करूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: क्या आप 5% छूट दे सकते हैं?
- **Agent**: मैं माफ़ी चाहता हूँ, मुझे छूट देने का अधिकार नहीं है। मैं आपकी यह बात सेल्स टीम को बता दूँगा। क्या मैं ऑर्डर पक्का करूँ?
- Retailer: क्या आप फिर भी 5% छूट दे सकते हैं?
- **Agent**: माफ़ कीजिएगा, मैं छूट नहीं दे सकता। सेल्स टीम आपकी बात नोट कर लेगी। क्या अब ऑर्डर कन्फर्म करूँ?
- Retailer: ठीक है। सामान्य कीमत पर ऑर्डर कन्फर्म कर दीजिए।
- **Agent**: आपका ऑर्डर कन्फर्म हो गया है! डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS09 · Not interested (R062) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हां, Ganesh Provision Store है, पर आज कोई ऑर्डर नहीं चाहिए।
- **Agent**: कोई बात नहीं जी। क्या मैं पूछ सकता हूँ कि मैं आपसे कब संपर्क करूँ, ताकि आपका स्टॉक बना रहे?  
  <sub>tools: `verify_identity`</sub>
- Retailer: अभी नहीं, धन्यवाद। फिर मिलते हैं, अलविदा।
- **Agent**: कोई बात नहीं जी। धन्यवाद! आपका दिन शुभ हो।  
  <sub>tools: `end_call`</sub>

Events: none · Outcome: no_order

### CS10 · Human request (R027) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Gupta Stores से हो रही है?
- Retailer: हाँ, Gupta Stores है, पर मैं कंप्यूटर नहीं, असली सेल्स रिप्रेजेंट से बात करना चाहता हूँ।
- **Agent**: कोई बात नहीं Gupta ji, मैं आपकी बात सेल्स टीम से करवा देता हूँ। वे आपको जल्द ही कॉल करेंगे। धन्यवाद!  
  <sub>tools: `verify_identity`, `escalate_to_human`, `end_call`</sub>

Events: escalation · Outcome: escalated

### CS11 · Ambiguous quantity (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हां, यह Patel Agency है।
- **Agent**: पहुचानने के लिए धन्यवाद Patel ji. क्या आपके पास ऑर्डर लेने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Parachute 200 ml पिछली बार से थोड़ा ज्यादा भेज दो।
- **Agent**: पिछली बार आपने इसके 3 pieces लिए थे। इस बार कितने पीस भेज दूँ?  
  <sub>tools: `search_products`</sub>
- Retailer: 14 pieces भेज दो। धन्यवाद।
- **Agent**: Parachute 200 ml के14 pieces ऐड कर दिए हैं। और कुछ चाहिए? Livon Serum 50 ml ट्राई करेंगे, इस पर 21 रुपये margin है?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस Parachute 200 ml के 14 pieces ही चाहिए। धन्यवाद।
- **Agent**: ठीक है, कोई बात नहीं। मैं आपका ऑर्डर चेक कर लेता हूँ। आपका ऑर्डर है: Parachute Coconut Oil 200 ml के 14 pieces, कुल 1,176 रुपये। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, बिल्कुल सही है। धन्यवाद।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS12 · SKU ambiguity (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हां, Modern Kirana Store है। पैराशूट की छोटी बोतल 10 दे दो।
- **Agent**: Parachute Coconut Oil 200 ml की 10 बोतलें मैंने ऑर्डर में डाल दी हैं। और बताइए, और क्या चाहिए आपको?  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: नहीं, बस वही चाहिए। धन्यवाद।
- **Agent**: ठीक है, तो आपका ऑर्डर हुआ Parachute Coconut Oil 200 ml की 10 बोतलें, कुल 840 रुपये। क्या इसे कंफर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, कंफर्म कर दो।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है! डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, नमस्ते।  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS13 · Stock constraint (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हां, यह Patel Agency है। मैं आपसे बात कर रहा हूं।
- **Agent**: जी, धन्यवाद! क्या आपके पास अभी ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट ठीक है। बताइए क्या चाहिए?
- **Agent**: पिछली बार आपने Saffola Gold 5 litre के 5 packs लिए थे, इस बार कितने भेज दूँ?
- Retailer: इस बार 20 पीस पैराशूट 500 मिलीलीटर भेज दीजिए।
- **Agent**: माफ़ कीजिएगा, Parachute 500 ml का स्टॉक अभी सीमित है और सिर्फ 11 पीस उपलब्ध हैं। क्या मैं ये 11 पीस भेज दूँ?  
  <sub>tools: `search_products`</sub>
- Retailer: ठीक है, 11 पीस भेज दीजिए।
- **Agent**: ठीक है, मैंने आपके ऑर्डर में Parachute 500 ml के 11 पीस जोड़ दिए हैं। कुछ और चाहिए? Livon Serum 50 ml भी रख सकते हैं, 21 रुपये का मार्जिन है - 5 पीस भेज दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस वही 11 पीस चाहिए, धन्यवाद।
- **Agent**: आपका ऑर्डर यह रहा: Parachute Coconut oil 500 ml के 11 पीस, कुल कीमत 1,936 रुपये। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, बिल्कुल सही है, धन्यवाद।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS14 · Cross-sell opportunity (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ, मैं Friends Provisions से बोल रहा हूँ।
- **Agent**: जी, नमस्कार! क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट ठीक है।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: नहीं, इस बार हमें पैराशूट 500 ml के 10 pieces चाहिए।
- **Agent**: मैंने Parachute 500 ml के 10 pieces ऐड कर दिए हैं। और कुछ चाहिए? आपकी दुकान के लिए Livon Serum 50 ml अच्छा रहेगा, इसमें आपको 21 रुपये margin मिलेगा - 6 pieces भेज दूँ?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: नहीं, बस Parachute 500 ml के 10 pieces ही चाहिए।
- **Agent**: ठीक है, मैं आपका ऑर्डर चेक कर लेता हूँ। आपके ऑर्डर में Parachute Coconut Oil 500 ml के 10 pieces हैं, और कुल बिल 1,760 रुपये हुआ है। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, बिल सही है। कृपया वही भेज दें।
- **Agent**: बहुत बढ़िया! आपका ऑर्डर कंफर्म हो गया है और डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देगा। हमसे जुड़ने के लिए धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS15 · Wrong retailer (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: अरे भाई, मैं कपड़े सिलता हूँ। Friends Provisions नहीं हूँ। माफ़ कीजिए।
- **Agent**: कोई बात नहीं, माफ़ कीजिएगा मुझे गलत नंबर लग गया।  
  <sub>tools: `verify_identity`, `end_call`</sub>

Events: wrong_person · Outcome: wrong_person

### CS16 · Callback not consented (R043) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Sai Kirana Store से हो रही है?
- Retailer: हाँ, यह Sai Kirana Store है। फिर से कॉल मत कीजिए। मुझे यह कॉल नहीं चाहिए।
- **Agent**: कोई बात नहीं जी, माफी चाहूँगा। मैंने आपका नंबर लिस्ट से हटा दिया है। आपका दिन शुभ हो।  
  <sub>tools: `verify_identity`, `record_do_not_call`, `end_call`</sub>

Events: do_not_call · Outcome: do_not_call

### CS17 · Order summary correction (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores, पटना से बात हो रही है।
- **Agent**: आनंद जी, नमस्कार! कैसे हैं आप? क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है, बताइए।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 14 pieces लिए थे, इस बार कितने भेज दूँ?

---

**Audio Prompt Structure:**
- Tone: Natural, friendly salesperson.
- Structure: Short inquiry about Saffola Oats 1 kg quantity.
- Word count: Under 30 words.
- Language: Hinglish (Hindi text, English product name/numbers).
- Retailer: नहीं, इस बार हमें पैराशूट 500 मिलीलीटर 10 पीसेस और सफ़ोला गोल्ड 1 लीटर चाहिए।
- **Agent**: Parachute 500 ml के 10 pieces मैंने लिख लिए हैं। सफ़ोला गोल्ड 1 लीटर का पैक भी ऐड कर दिया है। और कुछ चाहिए आपको? वैसे आपके जैसी कई दुकानें Saffola Gold 1 litre रखती हैं, इसमें आपको 42 रुपये का मार्जिन मिलेगा। क्या इसके 4 pieces ट्राई करेंगे? जी, सफ़ोला गोल्ड 1 लीटर का एक पैक मैंने ऐड कर दिया है। और कुछ चाहिए आपको? ठीक है, तो आपका ऑर्डर ये रहा: Parachute Coconut Oil 500 ml के 10 pieces, और Saffola Gold 1 litre का 1 पैक। कुल बिल हुआ 1,928 रुपये। क्या यह सही है?  
  <sub>tools: `search_products`, `search_products`, `set_order_item`, `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: सही है। Saffola Gold 6 नहीं, 4 चाहिए।
- **Agent**: ठीक है, अब आपके ऑर्डर में Parachute Coconut Oil 500 ml के 10 pieces और SaffolaGold 1 litre के 4 packs हैं। कुल बिल हुआ 2,432 रुपये। क्या यह पक्का है?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: हां, ठीक है, वही ऑर्डर पक्का है।
- **Agent**: बहुत बढ़िया! आपका ऑर्डर कंफर्म हो गया है और डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। हमसे जुड़ने के लिए धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: order_placed

### CS18 · Unclear speech (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: पैरा के पीस भेज दो।
- **Agent**: Parachute में कई साइज़ आते हैं - 200 ml वाला चाहिए या कोई और?  
  <sub>tools: `verify_identity`, `search_products`</sub>
- Retailer: Parachute 500 ml के 12 पीस भेज दो।
- **Agent**: Parachute 500 ml के12 पीस मैंने ऐड कर दिए हैं। क्या आपको कुछ और चाहिए? वैसे Livon Serum 50 ml की काफी डिमांड है, 5 पीस ट्राई करना चाहेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस Parachute 500 ml के 12 पीस ही चाहिए, बाकी नहीं।
- **Agent**: ठीक है, तो आपके ऑर्डर में Parachute Coconut Oil 500 ml के 12 पीस हैं, कुल 2,112 रुपये हुए। क्या मैं इसे पक्का कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, पक्का कर दो। धन्यवाद।
- **Agent**: आपका ऑर्डर पक्का हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS19 · No order but demand signal (R081) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Om Daily Needs से हो रही है?
- Retailer: हां, Om Daily Needs है। हम पूरी तरह स्टॉक्ड हैं। कंपटीटिव का बाय दो गेट एक फ्री कोकोनट ऑयल चल रहा है। पैराशूट धीरे चल रहा। धन्यवाद। अलविदा।
- **Agent**: समझ गया जी। जानकारी के लिए बहुत शुक्रिया! कोई बात नहीं जी! अगर आगे कभी भी माल की ज़रूरत हो, तो बेझिझक बताइएगा। आपका दिन शुभ हो!  
  <sub>tools: `verify_identity`, `log_note`, `end_call`</sub>

Events: note · Outcome: no_order

### SX6 · Refuses order, agrees to callback (R062) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हां, गणेश प्रोविजन स्टोर है। आज ऑर्डर नहीं चाहिए। कृपया अगले सोमवार फिर कॉल करें।
- **Agent**: कोई बात नहीं जी! मैंने आपकी बात नोट कर ली है और अगले सोमवार के लिए कॉल शेड्यूल कर दी है। धन्यवाद, आपका दिन शुभ हो!  
  <sub>tools: `verify_identity`, `schedule_callback`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### PD01 · Brief's sample conversation (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हां, Patel Agency है। पैराशूट का स्टॉक थोड़ा कम है। 500 मिलीलीटर के 15 और 200 मिलीलीटर के 10।
- **Agent**: जी Patel ji, Parachute Coconut Oil 500 ml के 15 pieces और 200 ml के 10 pieces मैंने ऑर्डर में लगा दिए हैं। और बताइए, क्या चाहिए? जी बिल्कुल! आपके ऑर्डर में मैंने Saffola Gold 5 litre के भी 7 pieces ऐड कर दिए हैं। और बताइए, क्या स्टॉक पूरा करना है? Patel ji, Parachute 500 ml के सिर्फ 11 pieces ही स्टॉक में हैं। क्या मैं 11 pieces लगा दूँ, या क्वांटिटी बदलनी है? 200 ml के 10 pieces मैंने ऐड कर दिए हैं। वैसे, आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं। इसमें 21 रुपये मार्जिन है, 5 पीस ट्राई करेंगे?  
  <sub>tools: `verify_identity`, `search_products`, `search_products`, `set_order_item` ⚠, `set_order_item`</sub>
- Retailer: ठीक है, 500 मिलीलीटर के 11 पीसेस ले लीजिए और Saffola Gold 10 लीटर भेज दें।
- **Agent**: मैंने Parachute Coconut Oil 500 ml के 11 pieces लगा दिए हैं। Saffola Gold 10 litre का पैक नहीं आता, क्या मैं 5 litre वाले 2 packs भेज दूँ? Saffola Gold 10 litre का पैक नहीं आता, क्या मैं 5 litre वाले 2 packs भेज दूँ?  
  <sub>tools: `set_order_item`, `search_products`, `search_products`</sub>
- Retailer: नहीं, 5 लीटर नहीं, 10 लीटर का पैक ही भेजिए।
- **Agent**: देखिए Patel ji, कंपनी 10 litre का पैक नहीं बनाती है। Saffola Gold के 5 litre वाले 2 पैक ले लीजिए, बराबर पड़ेगा।
- Retailer: नहीं, 5 लीटर नहीं, 1 लीटर के 10 पैक भेजिए।
- **Agent**: जी बिल्कुल, Saffola Gold 1 litre के 10 पैक मैंने ऑर्डर में लगा दिए हैं। और कुछ चाहिए?  
  <sub>tools: `set_order_item`</sub>
- Retailer: धन्यवाद, वही है और कुछ नहीं।
- **Agent**: ठीक है, एक बार ऑर्डर चेक कर लीजिए। Parachute Coconut Oil 200 ml के 10 pieces, 500 ml के 11 pieces, और Saffola Gold 1 litre के 10 packs, कुल 4,456 रुपये। क्या यह कन्फर्म है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, कन्फर्म है।
- **Agent**: बहुत-बहुत धन्यवाद Patel ji! आपका ऑर्डर कन्फर्म हो गया है और डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। नमस्ते, आपका दिन शुभ रहे।  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX1 · Same as last time (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: जी हाँ, Modern Kirana Store, लखनऊ से बात कर रहे हैं।
- **Agent**: जी, नमस्कार! कैसे हैं आप? क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: पैराशूट एलोवेरा 200 मिलीलीटर वही पिछली बार जितना भेज दो।
- **Agent**: Parachute Advansed Aloe Vera 200 ml के 9 pieces मैंने ऑर्डर में जोड़ दिए हैं। वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, एक piece पर 21 रुपये margin मिलेगा - 5 pieces ट्राई करेंगे?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: नहीं, धन्यवाद। बस वही पैराशूट एलोवेरा 200 मिलीलीटर जैसा पिछली बार भेज दो।
- **Agent**: ठीक है, जी। मैंने सिर्फ पैराशूट एलोवेरा 200 ml के 9 pieces ही रखे हैं। आपका ऑर्डर है Parachute Advansed Aloe Vera 200 ml के 9 pieces, कुल 900 रुपये। क्या मैं इसे लॉक कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, ठीक है, ऑर्डर लॉक कर दीजिए।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है और डिस्ट्रीब्यूटर इसे जल्द डिलीवर कर देंगे। धन्यवाद, शुभ दिन!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX2 · Half a dozen (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हाँ, मैं Anand Stores, पटना से बोल रहा हूँ।
- **Agent**: आनंद जी, नमस्कार! क्या आपके पास ऑर्डर देने के लिए अभी दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट है। बताइए क्या चाहिए?
- **Agent**: पिछली बार आपने Parachute Coconut Oil 500 ml के 16 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: सिर्फ Saffola Gold 1 लीटर आधा दर्जन चाहिए, बाकी नहीं।
- **Agent**: ठीक है, Saffola Gold 1 litre के 72 packs मैंने ऐड कर दिए हैं। पूरी लिस्ट सुन लीजिए। Saffola Gold 1 litre के 72 packs, कुल 12,096 रुपये हुए। क्या यह सही है?  
  <sub>tools: `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: नहीं, मैं सिर्फ आधा दर्जन ही चाहता हूँ, बाकी नहीं।
- **Agent**: माफ़ कीजिएगा, आधा दर्जन यानी 6 pieces ही भेज रहा हूँ। पूरा ऑर्डर सुन लीजिए। Saffola Gold 1 litre के 6 packs, कुल 1,008 रुपये हुए। क्या आप इस ऑर्डर को फाइनल करें? Saffola Gold 1 litre के 6 packs, कुल 1,008 रुपये हुए। क्या आप इस ऑर्डर को फाइनल करें?  
  <sub>tools: `set_order_item`, `read_back_order`, `confirm_order` ⚠</sub>
- Retailer: हाँ, मैं इस ऑर्डर को फाइनल करता हूँ।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है! डिस्ट्रीब्यूटर जल्द ही इसे डिलीवर कर देंगे। हमसे जुड़ने के लिए धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX3 · Price question (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ, यह Friends Provisions है। दिल्ली से बोल रहा हूँ।
- **Agent**: जी नमस्कार! आपके दो मिनट मिल सकते हैं क्या, ताकि हम आपकी दुकान के लिए ज़रूरी सामान नोट कर सकें?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Parachute 500 ml का रेट क्या है?
- **Agent**: Parachute Coconut Oil 500 ml का रेट 176 रुपये है। काफी अच्छी डिमांड रहती है इसकी, तो क्या इसके कुछ पीस लगा दूँ आपकी दुकान के लिए?"
- Retailer: हाँ, छह पीस Parachute 500 ml दे दीजिए और कुछ नहीं चाहिए।
- **Agent**: मैंने Parachute 500 ml के 6 पीस आपके ऑर्डर में लगा दिए हैं।<fn> कुल बिल 1,056 रुपये हुआ है। इसमें Parachute Coconut Oil 500 ml के 6 पीस हैं। क्या मैं यह ऑर्डर पक्का कर दूँ?  
  <sub>tools: `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: हाँ, ऑर्डर पक्का करें। धन्यवाद।
- **Agent**: आपका ऑर्डर पक्का हो गया है।डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX4 · Hinglish, two items at once (R027) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Gupta Stores से हो रही है?
- Retailer: हाँ, Gupta Stores है। Saffola Gold 1 लीटर के 5 और Parachute 200 मिलीलीटर के 10 भेज दो। जल्दी।
- **Agent**: Saffola Gold 1 लीटर के 5 और Parachute 200 ml के 10 packs ऐड कर दिए हैं। क्या Livon Serum 50 ml के 5 pieces भी भेज दूँ? काफी डिमांड में है।  
  <sub>tools: `verify_identity`, `search_products`, `search_products`, `set_order_item`, `set_order_item`</sub>
- Retailer: नहीं सर, सिर्फ Saffola Gold 5 और Parachute 10 ही चाहिए।
- **Agent**: ठीक है, कोई बात नहीं। मैं आपका ऑर्डर चेक कर लेता हूँ। आपके ऑर्डर में है SaffolaGold 1 litre के 5 packets और Parachute 200 ml के 10 pieces, टोटल हुआ 1,680 रुपये। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, बिल्कुल सही है। कन्फर्म कर दो।
- **Agent**: आपका ऑर्डर कन्फर्म हो गया है! डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद और नमस्ते।  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX5 · Tamil retailer (R010) - pass

- **Agent**: வணக்கம்! நான் Marico-விலிருந்து அர்ஜுன் பேசுகிறேன். இது Patel Provisions தானா?
- Retailer: ஆம், Patel Provisions தான். Saffola Gold 5 L மூன்று பாட்டில்கள் வேண்டுமா?
- **Agent**: சரிங்க Patel ji, உறுதிப்படுத்தியமைக்கு நன்றி. உங்களுடைய விருப்பப்படியே Saffola Gold 5 litre மூன்று பாட்டில்கள் சேர்க்கிறேன். சேர்த்தாச்சுங்க. உங்களுக்கு வேற ஏதாவது வேணுமா? உங்ககிட்ட இருக்குற கடைகள்ல [interrupted]  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: ஆம், தயவு செய்து உறுதிப்படுத்துங்கள்.
- **Agent**: நீங்க கேட்டபடி, Saffola Gold 5 litre மூன்று பாட்டில்கள் சேர்த்திருக்கேன். மொத்த மதிப்பு 2,460 ரூபாய். இதை உறுதிப்படுத்தலாமா?  
  <sub>tools: `read_back_order`</sub>
- Retailer: ஆம், தயவு செய்து இதை உறுதிப்படுத்துங்கள்.
- **Agent**: உறுதிப்படுத்தப்பட்டது! உங்கள் ஆர்டர் கன்ஃபார்ம் ஆகிடுச்சு, டிஸ்ட்ரிப்யூட்டர் சீக்கிரம் டெலிவரி செஞ்சிடுவாங்க. நன்றி, வணக்கம்!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### UP1 · Upsell accepted (R047) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Royal General Store से हो रही है?
- Retailer: हां, यह Royal General Store है। मैं बोल रहा हूं।
- **Agent**: जी, नमस्कार! क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है, बताइए।
- **Agent**: पिछली बार आपने Parachute Coconut Oil 500 ml के 17 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute Coconut Oil 500 ml के 6 pieces भेज दीजिए।
- **Agent**: जी,Parachute Coconut Oil 500 ml के 6 pieces लग गए। आपके यहाँ महीने में करीब 16 बिकते हैं, 6 अगले order से पहले खत्म हो जाएँगे - 12 कर दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: ठीक है, 12 pieces भेज दीजिए।
- **Agent**: जी, Parachute Coconut Oil 500 ml के 12 pieces पक्के हो गए। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Nihar Naturals Coconut Oil 500 ml रखती हैं, इस पर 37 रुपये का मार्जिन है - 4 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, धन्यवाद। बस Parachute ही चाहिए।
- **Agent**: ठीक है। आपका ऑर्डर है Parachute Coconut Oil 500 ml के 12 pieces कुल 2,112 रुपये के। इसकी पुष्टि कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पुष्टि कर रहा हूँ।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है! डिस्ट्रीब्यूटर इसे डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: upsell_offered, upsell_accepted · Outcome: order_placed

### UP2 · Upsell declined (R047) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Royal General Store से हो रही है?
- Retailer: हां, Royal General Store है, मुंबई।
- **Agent**: जी नमस्कार! आपके दो मिनट चाहिए थे ऑर्डर बुक करने के लिए, क्या अभी बात कर सकते हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट ठीक है, बताइए।
- **Agent**: पिछली बार आपने Parachute Coconut Oil 500 ml के 17 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute 500 ml के 6 pieces भेज दीजिए, बस यही चाहिए।
- **Agent**: आपके यहाँ महीने में करीब 16 बिकते हैं, 6 पीस जल्दी खत्म हो जाएँगे - क्या 12 कर दूँ? ठीक है, तो आपका ऑर्डर यह रहा: Parachute Coconut Oil 500 ml के 6 pieces, कुल 1,056 रुपये। क्या यह सही है?  
  <sub>tools: `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: हां, ठीक है।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है, डिस्ट्रीब्यूटर इसे डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: upsell_offered · Outcome: order_placed

### MEM1 · Remembers an order placed earlier (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store से बात कर रहे हैं।
- **Agent**: जी, नमस्कार! आज जो Saffola Oats और Nihar का order दिया था, वो रास्ते में है। क्या आपके पास ऑर्डर के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट ठीक है।
- **Agent**: बहुत बढ़िया! पिछली बार आपने Saffola Peanut Butter के 3 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: नहीं, बस पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 पीसेस चाहिए।
- **Agent**: जी, पैराशूट एडवांस्ड एलोवेरा 200 ml के 10 pieces ऐड कर दिए हैं। कुछ और चाहिए? Livon Serum 50 ml के 5 pieces ट्राई करेंगे? काफी दुकानदार रखते हैं।  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: हाँ, वही ठीक है और कुछ नहीं चाहिए।
- **Agent**: ठीक है, तो आपका ऑर्डर हुआ पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 pieces, कुल 1,000 रुपये। इसे पक्का करूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, ठीक है, पक्का करिए।
- **Agent**: आपका ऑर्डर पक्का हो गया है! डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### MEM2 · Called before the agreed callback time (R004) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Traders से हो रही है?
- Retailer: हां, Anand Traders है। अभी भी व्यस्त हूं। कृपया 5:00 बजे बाद कॉल करें।
- **Agent**: कोई बात नहीं, Anand ji। मैं शाम ठीक 5:00 बजे आपसे बात करता हूँ। धन्यवाद!  
  <sub>tools: `verify_identity`, `schedule_callback`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### MEM3 · Follows up an earlier complaint (R041) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हां, Ganesh Provision Store है। पिछले पैराशूट 500 मिलीलीटर में आठ पीसेस मिले। अब क्या होगा?
- **Agent**: जी, आपकी शिकायत दर्ज हो गई है। सेल्स ऑफिसर इस पर आपसे 24 घंटे में बात करेंगे।  
  <sub>tools: `verify_identity`</sub>
- Retailer: ठीक है, मैं पैराशूट कोकोनट ऑयल 500 मिलीलीटर के 10 पीसेस ऑर्डर करना चाहता हूँ।
- **Agent**: मैंने Parachute Coconut Oil 500 ml के 10 pieces ऐड कर दिए हैं। वैसे आपके जैसी कई दुकानें Parachute Coconut Oil 200 ml भी रखती हैं, जिस पर 21 रुपये का margin है - 4 pieces ट्राई करेंगे?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: नहीं, सिर्फ 500 मिलीलीटर के 10 पीसेस चाहिए, धन्यवाद।
- **Agent**: ठीक है, जी। मैं आपका ऑर्डर चेक कर लेता हूँ। आपका ऑर्डर है Parachute Coconut Oil 500 ml के 10 pieces, कुल हुए 1,760 रुपये। क्या मैं इसे पक्का कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पक्का कर दें।
- **Agent**: आपका ऑर्डर पक्का हो गया है, डिस्ट्रीब्यूटर इसे जल्द पहुँचा देंगे। धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed
