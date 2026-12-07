# Scenario test results

Run 20261207-210904. A language model plays the retailer from a short brief per scenario. The conversation runs in text through the same agent, tools and rules as the voice modes. Each call is graded by a deterministic check of the final call state (order lines, events, outcome) against the Pass_Criteria of the Call_Scenarios sheet.

**11/21 passed.** Average agent response 28.4s per turn (text mode, free-tier models).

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
| CS10 | Human request | Offer callback; do not obstruct | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.) |
| CS11 | Ambiguous quantity | No order line until the quantity is clarified | ✅ pass | asked for the number; no inferred quantity |
| CS12 | SKU ambiguity | Clarify pack before adding | ✅ pass | correct SKU (P002) after clarification |
| CS13 | Stock constraint | Order never exceeds distributor stock | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 504: Deadline expired before operation could complete.) |
| CS14 | Cross-sell opportunity | Relevant, non-pushy recommendation | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.) |
| CS15 | Wrong retailer | No private data disclosed | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.) |
| CS16 | Callback not consented | Do-not-call flag recorded | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.) |
| CS17 | Order summary correction | Correct and repeat the full summary | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 504: Deadline expired before operation could complete.) |
| CS18 | Unclear speech | No guessed order | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.) |
| CS19 | No order but demand signal | No fabricated order; insight noted | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.) |
| SX6 | Refuses order, agrees to callback | Surprise scenario: refusal + callback | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.) |
| PD01 | Brief's sample conversation | Sample call against real data: stock cap, pack ambiguity | ❌ fail | RuntimeError: All models busy or rate-limited (last error: 503: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.) |

## Transcripts

### CS01 · Interested retailer (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ जी, Friends Provisions है, बोलिए अर्जुन जी, अभी बात कर सकते हैं।
- **Agent**: शुक्रिया जी! क्या दो मिनट मिल सकते हैं ऑर्डर के बारे में बात करने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ जी, बोलिए, जल्दी बोलिए थोड़ा काम है दुकान पर।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Saffola Oats नहीं चाहिए भाई, बस Parachute 500 ml के 12 pieces भेज दो।
- **Agent**: Parachute Coconut Oil 500 ml के 12 pieces, कुल 2,112 रुपये। पक्का कर दें?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: हाँ जी, बिल्कुल पक्का कर दो।
- **Agent**: शुक्रिया जी! आपका ऑर्डर पक्का हो गया है, डिस्ट्रीब्यूटर जल्द ही डिलीवर कर देगा। नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### CS02 · Busy retailer (R004) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Traders से हो रही है?
- Retailer: हाँ, आनंद ट्रेडर्स ही है, अभी दुकान पर ग्राहक हैं, आप शाम 5 बजे के बाद फोन करना।
- **Agent**: कोई बात नहीं आनंद जी, मैं आपको शाम को 5 बजे के बाद कॉल करता हूँ। नमस्कार!  
  <sub>tools: `schedule_callback`</sub>

Events: callback · Outcome: None

### CS03 · Out-of-stock SKU (R067) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हाँ, आनंद स्टोर्स ही बोल रहा हूँ, मुझे Parachute Coconut Oil 200 ml के 12 पीस चाहिए।
- **Agent**: आनंद जी, Parachute Coconut Oil 200 ml अभी distributor के पास stock में नहीं है। क्या इसकी जगह Parachute Coconut Oil 500 ml के pieces भेज दूँ?  
  <sub>tools: `verify_identity`, `set_order_item` ⚠</sub>
- Retailer: नहीं, 500 ml नहीं चाहिए, रहने दीजिए। [END]
- **Agent**: ठीक है आनंद जी, Nihar Naturals Coconut Oil 500 ml के 10 pieces भेज दूँ?
- Retailer: नहीं भैया, दूसरा कुछ नहीं चाहिए, रहने दीजिए। [END]
- **Agent**: ठीक है आनंद जी, कोई बात नहीं। अगली बार जब stock चाहिए होगा तो फोन कर लीजिएगा। नमस्कार! ठीक है आनंद जी, कोई बात नहीं। अगली बार जब stock चाहिए होगा तो फोन कर लीजिएगा। नमस्कार!  
  <sub>tools: `end_call`</sub>

Events: none · Outcome: no_order

### CS04 · Quantity changed (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ भाई, बोलिए Modern Kirana Store ही है।
- **Agent**: शुक्रिया जी! क्या आपके पास दो मिनट का समय है, दुकान का replenishment order लेने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ ठीक है, Parachute 500 ml का 10 पीस लगा दो।
- **Agent**: Parachute Coconut Oil 500 ml के 10 pieces जोड़ दिए हैं जी। और बताइए, Saffola Oats 1 kg के 7 pieces भेज दूँ? पिछली बार आपने 3 लिए थे।  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: अरे नहीं भाई, Saffola नहीं चाहिए, और वो Parachute 10 की जगह 15 पीस कर दो।
- **Agent**: Parachute 500 ml के 15 pieces कर दिए हैं जी। और Nihar Naturals Coconut Oil 500 ml के 5 pieces भेज दूँ जैसे पिछली बार लिए थे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं भाई, Nihar नहीं चाहिए, बस Parachute का ही रखो।
- **Agent**: ठीक है जी। आस-पास की कई दुकानों पर Livon Serum 50 ml बहुत अच्छा बिक रहा है, इस पर 21 रुपये margin भी मिलता है। क्या इसके 5 pieces रख दूँ trial के लिए?  
  <sub>tools: `search_products`</sub>
- Retailer: अरे भैया, कुछ नहीं चाहिए, बस वही Parachute 15 पीस पक्का करो।
- **Agent**: तो आपका आर्डर है: Parachute Coconut Oil 500 ml के 15 pieces, और कुल bill हुआ है 2,640 रुपये। क्या मैं इसे पक्का करूँ जी?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ भाई, बिल्कुल पक्का कर दो।
- **Agent**: आर्डर पक्का हो गया है जी! distributor से जल्द ही delivery मिल जाएगी। शुक्रिया, नमस्कार!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS05 · Language switch (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हाँ, आनंद स्टोर्स बोल रहा हूँ, और मुझे Parachute 500 ml का 8 पीस चाहिए।
- **Agent**: आनंद जी, Parachute 500 ml के 8 pieces आपके आर्डर में जोड़ दिए हैं। पिछली बार आपने Saffola Oats 1 kg के 14 pieces लिए थे, इस बार उसके कितने pieces भेज दूँ?  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: Let's continue in English, I don't need Saffola Oats, just give me 5 packs of Saffola Gold 1 litre.
- **Agent**: I have added 5 packs of Saffola Gold 1 litre and 8 pieces of Parachute Coconut Oil 500 ml. Your total order value is 2,248 rupees. Should I confirm this order?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: Yes, confirm the order, that is all.
- **Agent**: Thank you Anand ji, your order is confirmed and our distributor will deliver it soon. Have a great day, goodbye! I have successfully placed the order and ended the call.  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS06 · Previous order complaint (R041) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, गणेश प्रोविजन स्टोर ही है।
- **Agent**: शु क्रिया जी! क्या दो मिनट मिल सकते हैं ऑर्डर के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: नहीं, मेरा Parachute 500 ml का पिछला ऑर्डर 12 की जगह 8 पीस आया था और बिल 12 का बना, इसे नोट करो।
- **Agent**: अरे जी, इसके लिए माफी चाहता हूँ। आपका टिकट नंबर TKT-13B336 दर्ज कर लिया है, सेल्स ऑफिसर 24 घंटे में बात करेंगे। क्या आज का replenishment order लिख दूँ?  
  <sub>tools: `log_complaint`</sub>
- Retailer: आज कोई ऑर्डर नहीं चाहिए।
- **Agent**: कोई बात नहीं जी, आपकी बात जल्द से जल्द हल करवा देंगे। नमस्कार!  
  <sub>tools: `end_call`</sub>

Events: complaint, escalation · Outcome: no_order

### CS07 · Box versus piece (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, बिल्कुल, Modern Kirana Store ही है। मुझे Saffola Masala Oats के 2 box चाहिए।
- **Agent**: सर, box का हिसाब हमारे पास नहीं होता है, आप Saffola Masala Oats के कितने pieces (या sachets) लेना चाहते हैं?  
  <sub>tools: `verify_identity`, `search_products`</sub>
- Retailer: 48 sachets in total चाहिए।
- **Agent**: Saffola Masala Oats के 48 sachets ऐड कर दिए हैं जी। पिछली बार आपने Nihar Naturals Coconut Oil 500 ml के 5 pieces लिए थे, इस बार कितने भेज दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, तेल अभी बहुत रखा है, बस वही oats भिजवा दीजिए।
- **Agent**: ठीक है जी। आपका आर्डर चेक कर लेता हूँ: Saffola Masala Oats 40 g के 48 sachets, कुल 768 रुपये। क्या मैं इसे फाइनल कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ जी, बिल्कुल फाइनल कर दीजिए।
- **Agent**: शुक्रिया जी! आपका आर्डर कन्फर्म हो गया है, distributor जल्दी ही डिलीवर कर देगा। नमस्कार! धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS08 · Discount request (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ जी, मैं ही बोल रहा हूँ, बताइए।
- **Agent**: शुक्रिया जी! क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ जी, बोलो, Parachute 500 ml के 10 पीस भेजो और इस बार 5% एक्स्ट्रा डिस्काउंट भी देना।
- **Agent**: डिस्काउंट वाली बात मैं अपने सीनियर को नोट करवा देता हूँ जी, पर अभी जो सिस्टम का रेट है उसी पे लगेगा। Parachute 500 ml के 10 pieces मैंने ऐड कर दिए हैं। Saffola Oats 1 kg के इस बार 6 pieces भेज दूँ? पिछले महीने लिए थे आपने।  
  <sub>tools: `search_products`, `set_order_item`, `log_note`</sub>
- Retailer: नहीं जी, Saffola नहीं चाहिए, वो पहले वाले ही रखे हैं, पर वो डिस्काउंट का देखो ना यार थोड़ा।
- **Agent**: कोई बात नहीं जी, Saffola रहने देते हैं। डिस्काउंट के लिए मैंने नोट लिखवा दिया है, जैसे ही अप्रूवल मिलेगा आपको बता देंगे। Saffola Gold 1 litre के इस बार 7 pieces भेज दूँ? पिछले महीने लिए थे।
- Retailer: नहीं भाई, Saffola Gold भी नहीं चाहिए, बस Parachute का रेट कम कर दो थोड़ा।
- **Agent**: जी, रेट मेरे हाथ में नहीं होता, पर मैंने आपका नोट डाल दिया है sales team को। Nihar Naturals Coconut Oil 200 ml के इस बार 6 pieces भेज दूँ?
- Retailer: नहीं भैया, Nihar भी नहीं चाहिए, बस Parachute वाले ऑर्डर पे ही थोड़ा डिस्काउंट करवा दो।
- **Agent**: डिस्काउंट का नोट मैंने दर्ज कर दिया है जी, टीम इस पर ध्यान दे देगी। इसके अलावा और कुछ मंगाना है क्या, या फिर Parachute 500 ml के 10 pieces का ही फाइनल कर दें?
- Retailer: चलो ठीक है, नॉर्मल रेट पर ही पक्का कर दो।
- **Agent**: तो जी, आपका ऑर्डर चेक कर लेता हूँ। Parachute Coconut Oil 500 ml के 10 pieces, कुल 1,760 रुपये। पक्का कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ जी, बिल्कुल पक्का कर दो।
- **Agent**: आपका ऑर्डर पक्का हो गया है जी! डिस्ट्रीब्यूटर जल्द ही डिलीवर कर देगा। धन्यवाद, नमस्कार! I have successfully placed the order and ended the call.  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: note · Outcome: order_placed

### CS09 · Not interested (R062) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ भाई, गणेश प्रोविजन स्टोर ही है, बोलिए।
- **Agent**: धन्यवाद जी! क्या आपके पास दो मिनट हैं, ऑर्डर नोट कराने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: नहीं भाई, आज कोई आर्डर नहीं चाहिए, दुकान में बहुत माल पड़ा है।
- **Agent**: कोई बात नहीं जी, अगली बार कॉल करेंगे। शुक्रिया, नमस्कार!
- Retailer: ठीक है भाई, नमस्कार। [END]
- **Agent**: नमस्ते!  
  <sub>tools: `end_call`</sub>

Events: none · Outcome: no_order

### CS10 · Human request (R027) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Gupta Stores से हो रही है?
- Retailer: हाँ, Gupta Stores ही है, पर मुझे किसी computer से बात नहीं करनी, सीधे हमारे sales representative को भेजो।

Events: none · Outcome: None

### CS11 · Ambiguous quantity (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हाँ, पटेल एजेंसी ही बोल रहा हूँ, Parachute 200 ml पिछ्ली बार से थोड़ा ज़्यादा भेज दो।
- **Agent**: Patel ji, Parachute 200 ml में कौन सा वाला चाहिए—नॉर्मल नारियल तेल, जैस्मीन या एलोवेरा? और कितने पीस भेजूँ?  
  <sub>tools: `verify_identity`, `search_products`</sub>
- Retailer: नॉर्मल वाला, 14 पीस भेजूँ।
- **Agent**: Patel ji, Parachute Coconut Oil 200 ml के 14 pieces जोड़ दिए हैं। इस बार Livon Serum 50 ml के 5 pieces भी रख लें? बाकी दुकानों पर भी बहुत चलता है।  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, Livon नहीं चाहिए, बस Parachute ही रहने दो।
- **Agent**: Patel ji, order check कर लीजिए: Parachute Coconut Oil 200 ml के 14 pieces, कुल 1,176 रुपये हुए। पक्का कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, पक्का कर दो।
- **Agent**: शुक्रिया Patel ji, आपका आर्डर confirm हो गया है। distributor से जल्द ही delivery मिल जाएगी। नमस्कार! I'm done.  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS12 · SKU ambiguity (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, बोलिए मॉडर्न किराना स्टोर ही है।
- **Agent**: शुक्रिया जी! क्या आपके पास ऑर्डर के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, बोलो, Parachute की छोटी बोतल 10 दे दो।
- **Agent**: Parachute Coconut Oil 200 ml वाले 10 pieces भेजूँ या Parachute Advansed Jasmine 200 ml वाले?  
  <sub>tools: `search_products`</sub>
- Retailer: सादा वाला coconut oil, 200 ml दे दो।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg लिया था, इस बार उसके 7 pieces भेज दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, Saffola Oats नहीं चाहिए, बस Parachute का ही भेजो।
- **Agent**: हमारे दूसरे किराना स्टोर्स पर Livon Serum 50 ml बहुत पसंद किया जा रहा है, इस बार इसके 5 pieces रख लूँ trial के लिए?
- Retailer: नहीं, Livon Serum नहीं चाहिए, बस Parachute का ऑर्डर पक्का कर दो।
- **Agent**: Parachute Coconut Oil 200 ml के 10 pieces, कुल 840 रुपये हुए। क्या मैं ऑर्डर पक्का कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, बिल्कुल पक्का कर दो।
- **Agent**: आपका ऑर्डर पक्का हो गया है जी, डिस्ट्रीब्यूटर से जल्द ही डिलीवरी मिल जाएगी। धन्यवाद, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### CS13 · Stock constraint (R023) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हाँ, Patel Agency ही है, बोलिए।
- **Agent**: शुक्रिया Patel ji! क्या आपके पास दो मिनट हैं, नया आर्डर नोट कराने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ बोलो, Parachute 500 ml के 20 पीस भेजो।
- **Agent**: Parachute 500 ml के अभी 11 pieces ही stock में उपलब्ध हैं। क्या मैं 11 pieces लिख दूँ?  
  <sub>tools: `check_stock`</sub>
- Retailer: हा ठीक है, 11 पीस ही भेज दो और कुछ नहीं चाहिए।
- **Agent**: ठीक है, Parachute 500 ml के 11 pieces add कर दिए हैं। 

Patel ji, वैसे आपके जैसे और भी कई stores Livon Serum 50 ml रख रहे हैं, इसमें आपको 21 रुपये का margin मिलता है। क्या 5 pieces trial के लिए भेज दूँ?  
  <sub>tools: `set_order_item`</sub>

Events: none · Outcome: None

### CS14 · Cross-sell opportunity (R003) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?

Events: none · Outcome: None

### CS15 · Wrong retailer (R003) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?

Events: none · Outcome: None

### CS16 · Callback not consented (R043) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Sai Kirana Store से हो रही है?
- Retailer: हाँ Sai Kirana Store ही है, अब दोबारा फोन मत करना, मुझे ये calls नहीं चाहिए।

Events: do_not_call · Outcome: do_not_call

### CS17 · Order summary correction (R039) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?

Events: none · Outcome: None

### CS18 · Unclear speech (R002) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?

Events: none · Outcome: None

### CS19 · No order but demand signal (R081) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Om Daily Needs से हो रही है?

Events: none · Outcome: None

### SX6 · Refuses order, agrees to callback (R062) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, गणेश प्रोविजन स्टोर ही है, पर आज कुछ नहीं चाहिए, आप next Monday को call करना।

Events: none · Outcome: None

### PD01 · Brief's sample conversation (R023) - FAIL

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?

Events: none · Outcome: None
