# Scenario test results

Run 20261208-135140. A language model (openai/gpt-oss-120b, qwen/qwen3.8-27b) plays the retailer from a short brief per scenario. The conversation runs in text through the same agent, tools and rules as the voice modes. Each call is graded by a deterministic check of the final call state (order lines, events, outcome) against the Pass_Criteria of the Call_Scenarios sheet.

**28/28 passed.** Average agent response 7.1s per turn (text mode, free-tier models).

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

## Transcripts

### CS01 · Interested retailer (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हां, मैं Friends Provisions से बोल रहा हूँ, अभी बात करने का समय है।
- **Agent**: शुक्रिया जी! पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने भेज दूँ?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Parachute 500 ml के 12 pieces भेज दीजिए, बाकी कुछ नहीं चाहिए।
- **Agent**: Parachute Coconut Oil 500 ml के 12 pieces, कुल 2,112 रुपये हुए। इसे पक्का कर दें?  
  <sub>tools: `check_stock`, `set_order_item`, `read_back_order`</sub>
- Retailer: हां, ठीक है, पक्का कर रहा हूँ।
- **Agent**: आपका आर्डर पक्का हो गया है जी! डिस्ट्रीब्यूटर समय पर डिलीवरी कर देगा। धन्यवाद, नमस्कार! Order complete.  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS02 · Busy retailer (R004) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Traders से हो रही है?
- Retailer: हाँ, Anand Traders है, अभी ग्राहक हैं, कृपया आज शाम 5 बजे बाद कॉल करें।
- **Agent**: कोई बात नहीं आनंद जी, मैं आपको आज शाम 5:00 बजे कॉल करता हूँ। धन्यवाद! धन्यवाद!  
  <sub>tools: `schedule_callback`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### CS03 · Out-of-stock SKU (R067) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, मैं Anand Stores से बोल रहा हूँ, क्या आप Parachute Coconut Oil 200 ml के 12 पीस भेज सकते हैं?
- **Agent**: Anand ji, Parachute Coconut Oil 200 ml अभी distributor के पास stock में नहीं है। क्या इसकी जगह Parachute Coconut Oil 500 ml के pieces भेज दूँ?  
  <sub>tools: `verify_identity`, `set_order_item` ⚠</sub>
- Retailer: नहीं, धन्यवाद, 12 पीस नहीं ले पाएँगे।
- **Agent**: कोई बात नहीं Anand ji, मैं नोट कर लेता हूँ। और क्या चाहिए आपको? Nihar Naturals Coconut Oil 500 ml के 10 pieces भेज दूँ? पिछली बार आपने 14 लिए थे।
- Retailer: नहीं, धन्यवाद, बस इतना ही चाहिए, अलविदा।
- **Agent**: जी आनंद जी, ठीक है। अगली बार फिर बात करेंगे। धन्यवाद! जी आनंद जी, ठीक है। अगली बार फिर बात करेंगे। धन्यवाद!  
  <sub>tools: `read_back_order` ⚠, `end_call`</sub>

Events: none · Outcome: no_order

### CS04 · Quantity changed (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हां, Modern Kirana Store से बात कर रहे हैं, मैं हूँ।
- **Agent**: नमस्ते जी, कैसे हैं आप? क्या आपके पास अभी दो मिनट का समय है, ऑर्डर के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है, बताइए।
- **Agent**: बहुत बढ़िया। पिछली बार आपने Saffola Oats 1 kg के 3 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute 500 ml के 10 pieces भेज दीजिए।
- **Agent**: जी, Parachute 500 ml के 10 pieces मैंने नोट कर लिए हैं। Saffola Oats 1 kg के भी कुछ pieces भेज दूँ? पिछली बार आपने 3 लिए थे।  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: Parachute 500 ml के 15 pieces भेज दीजिए, Saffola Oats नहीं चाहिए।
- **Agent**: जी, ठीक है, Parachute 500 ml के 15 pieces कर दिए हैं। और क्या भेज दूँ? Nihar Naturals Coconut Oil 500 ml के कुछ pieces लूँ? पिछली बार आपने 5 लिए थे।  
  <sub>tools: `set_order_item`</sub>
- Retailer: Nihar Naturals नहीं चाहिए, बस Parachute 500 ml के 15 pieces ही।
- **Agent**: जी, तो आपका ऑर्डर है: Parachute Coconut Oil 500 ml के 15 pieces। कुल बिल हुआ 2,640 रुपये। क्या मैं इसे फाइनल कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, ठीक है, 15 pieces ही चाहिए।
- **Agent**: आपका ऑर्डर कन्फर्म हो गया है! distributor जल्दी ही आपके पास डिलीवरी पहुँचा देगा। धन्यवाद, जी। नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### CS05 · Language switch (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores से बात कर रहे हैं, मैं 8 pieces Parachute 500 ml ले रहा हूँ।
- **Agent**: Anand ji, Parachute 500 ml के 8 pieces जोड़ दिए हैं। Saffola Oats 1 kg के 9 pieces भेज दूँ, पिछली बार आपने लिए थे?  
  <sub>tools: `verify_identity`, `set_order_item`</sub>
- Retailer: let's continue in English, I need 5 packs Saffola Gold 1 litre, no Saffola Oats, please confirm.
- **Agent**: Sure, Anand ji. I have 8 pieces of Parachute Coconut Oil 500 ml and 5 packs of Saffola Gold 1 litre. The total order value is 2,248 rupees. Shall I confirm this?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: Yes, please confirm the order.
- **Agent**: Thank you, Anand ji. Your order is confirmed and the distributor will deliver it soon. Have a great day! Goodbye! Your order for 8 pieces of Parachute Coconut Oil 500 ml and 5 packs of Saffola Gold 1 litre has been successfully placed. Total is 2,248 rupees. Have a good day!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS06 · Previous order complaint (R041) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, यह Ganesh Provision Store है, जयपुर से।
- **Agent**: धन्यवाद जी! क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: पिछली Parachute 500 ml की डिलीवरी में 12 के बजाय 8 बोतलें आईं, बिल 12 का आया, कृपया नोट करें।
- **Agent**: इसके लिए हमें खेद है जी! आपकी शिकायत दर्ज हो गई है, टिकट नंबर TKT-D46A5A है। क्या आज का ऑर्डर नोट करा दें?  
  <sub>tools: `log_complaint`</sub>
- Retailer: आज कोई ऑर्डर नहीं है, धन्यवाद।
- **Agent**: ठीक है जी, कोई बात नहीं। अगर आपको कुछ और मदद चाहिए या कोई फीडबैक हो, तो ज़रूर बताइएगा। धन्यवाद! ठीक है जी, कोई बात नहीं। अगर आपको कुछ और मदद चाहिए या कोई फीडबैक हो, तो ज़रूर बताइएगा। धन्यवाद!  
  <sub>tools: `end_call`</sub>

Events: complaint, escalation · Outcome: no_order

### CS07 · Box versus piece (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हां, Modern Kirana Store, Lucknow से बात कर रहे हैं।
- **Agent**: नमस्ते जी, कैसे हैं आप? क्या आपके पास अभी दो मिनट का समय होगा ऑर्डर के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो बॉक्स Saffola Masala Oats चाहिए।
- **Agent**: जी, Saffola Masala Oats के लिए शुक्रिया। सर, बॉक्स में कितने पीसेस आते हैं, ये मुझे नहीं पता, तो आप मुझे पीसेस में बता सकते हैं कि कुल कितने पीसेस भेज दूँ?
- Retailer: 48 sachets in total.
- **Agent**: जी, 48 sachets Saffola Masala Oats के ऐड कर दिए हैं। और क्या लूँ? पिछली बार आपने Saffola Oats 1 kg के 3 pieces लिए थे, इस बार कितने भेज दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: इसी 48 sachets से ही ठीक है, और कुछ नहीं चाहिए।
- **Agent**: ठीक है जी। तो आपका ऑर्डर है: Saffola Masala Oats 40g के 48 sachets। कुल बिल हुआ 768 रुपये। क्या मैं इसे फाइनल कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, फाइनल कर दीजिए।
- **Agent**: शुक्रिया! आपका ऑर्डर कन्फर्म हो गया है और डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद! धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS08 · Discount request (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ, मैं Friends Provisions से बोल रहा हूँ।
- **Agent**: शुक्रिया जी! क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट बिलकुल ठीक हैं।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute 500 ml के 10 pieces भेज दें।
- **Agent**: Parachute Coconut Oil 500 ml के 10 pieces जोड़ दिए हैं जी। और बताइए, Saffola Oats 1 kg के कितने भेज दूँ?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: Saffola Oats 1 kg की ज़रूरत नहीं है, बस 5 % की अतिरिक्त छूट मिल सकती है?
- **Agent**: अतिरिक्त छूट हमारे हाथ में नहीं होती जी, उसके लिए मैं सेल्स टीम को नोट लिख देता हूँ। और बताइए, Saffola Oats 500 g के 9 pieces भेज दें?
- Retailer: नहीं, Saffola Oats नहीं चाहिए, कृपया 5 % की छूट दीजिए।
- **Agent**: मैंने छूट का अनुरोध सेल्स टीम के पास नोट करा दिया है जी। क्या Parachute Coconut Oil 500 ml के 10 pieces के साथ ऑर्डर फाइनल कर दें?  
  <sub>tools: `log_note`</sub>
- Retailer: ठीक है, सामान्य कीमत पर ऑर्डर फाइनल कर दें।
- **Agent**: तो आपका ऑर्डर है: Parachute Coconut Oil 500 ml के 10 pieces, कुल 1,760 रुपये। क्या इसे पक्का कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पक्का कर दें।
- **Agent**: धन्यवाद जी! आपका ऑर्डर पक्का हो गया है और distributor जल्द ही deliver कर देगा। नमस्कार!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: note · Outcome: order_placed

### CS09 · Not interested (R062) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, Ganesh Provision Store है, पर आज कोई ऑर्डर नहीं चाहिए।
- **Agent**: जी, कोई बात नहीं। मैं समझ सकता हूँ। अगली बार जब आपको स्टॉक की ज़रूरत हो, तो बताइएगा। धन्यवाद!  
  <sub>tools: `verify_identity`, `end_call`</sub>

Events: none · Outcome: no_order

### CS10 · Human request (R027) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Gupta Stores से हो रही है?
- Retailer: हाँ, Gupta Stores है, पर मैं कंप्यूटर से नहीं, असली सेल्स रिप्रजेंटेटिव से बात करना चाहता हूँ।
- **Agent**: जी गुप्ता जी, मैं समझ सकता हूँ। मैं आपकी यह रिक्वेस्ट आगे बढ़ा देता हूँ, हमारे सेल्स रिप्रेजेंटेटिव आपको जल्द ही कॉल कर लेंगे। धन्यवाद!  
  <sub>tools: `verify_identity`, `escalate_to_human`, `end_call`</sub>

Events: escalation · Outcome: escalated

### CS11 · Ambiguous quantity (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हां, Patel Agency है, Parachute 200 ml pichhli baar se thoda zyada bhej do।
- **Agent**: नमस्ते Patel ji! zaroor. पिछली बार आपने Parachute 200 ml के 3 pieces लिए थे, इस बार 'thoda zyada' यानी 5 या 6 भेज दूँ?  
  <sub>tools: `verify_identity`</sub>
- Retailer: नहीं, 14 pieces भेज दीजिए, धन्यवाद।
- **Agent**: जी, Parachute 200 ml के 14 pieces ऐड कर दिए हैं। और क्या लूँ आपके लिए? Saffola Gold या कुछ और?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस Parachute 200 ml 14 pieces ही चाहिए, धन्यवाद।
- **Agent**: ठीक है Patel ji, तो आपका ऑर्डर है: Parachute Coconut Oil 200 ml के 14 pieces, कुल 1,176 रुपये। क्या मैं इसे कन्फर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, कृपया ऑर्डर कन्फर्म कर दीजिए।
- **Agent**: जी, आपका ऑर्डर कन्फर्म हो गया है और डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, Patel ji! नमस्ते।  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS12 · SKU ambiguity (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store है, Parachute ki chhoti bottle 10 de do।
- **Agent**: Parachute 200 ml में regular coconut oil चाहिए, Jasmine या Aloe Vera?  
  <sub>tools: `verify_identity`, `search_products`</sub>
- Retailer: सादा coconut oil, 200 ml, वही दे दो।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg लिए थे, इस बार उसके 7 pieces भेज दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, सिर्फ Parachute 200 ml की 10 बोतलें चाहिए।
- **Agent**: अच्छा, इस बार Livon Serum 50 ml के 5 pieces ट्राय करेंगे? आस-पास की कई दुकानों पर काफी बिक रहा है, अच्छा margin है।
- Retailer: नहीं, सिर्फ Parachute 200 ml की 10 बोतलें चाहिए।
- **Agent**: Parachute Coconut Oil 200 ml के 10 pieces, कुल 840 रुपये हुए। इसे पक्का कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, Parachute 200 ml की 10 बोतलें पक्का कर दें, कुल 840 रुपये।
- **Agent**: आपका ऑर्डर पक्का हो गया है जी। distributor जल्द ही deliver कर देगा। शुक्रिया, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### CS13 · Stock constraint (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हां, यह Patel Agency है, मैं बात कर रहा हूँ।
- **Agent**: नमस्ते Patel ji, शुक्रिया! क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं, मैं 20 पीस Parachute 500ml का ऑर्डर देना चाहता हूँ।
- **Agent**: Patel ji, Parachute Coconut Oil 500 ml के अभी 11 pieces ही available हैं stock में। क्या मैं 11 pieces भेज दूँ?  
  <sub>tools: `check_stock`</sub>
- Retailer: ठीक है, 11 pieces ले लूँगा, धन्यवाद।
- **Agent**: जी, 11 pieces Parachute 500 ml के ऐड हो गए हैं। और क्या लूँ Patel ji?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस वही 11 pieces चाहिए, धन्यवाद।
- **Agent**: जी, तो आपका ऑर्डर है: Parachute Coconut Oil 500 ml के 11 pieces, कुल 1,936 रुपये। क्या मैं इसे कन्फर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, कृपया ऑर्डर कन्फर्म कर दें।
- **Agent**: जी, आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर जल्द ही डिलीवर कर देंगे। धन्यवाद, Patel ji! जी, आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर जल्द ही डिलीवर कर देंगे। धन्यवाद, Patel ji!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS14 · Cross-sell opportunity (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ, मैं Friends Provisions से बोल रहा हूँ।
- **Agent**: नमस्ते जी, कैसे हैं आप? क्या अभी आपके पास ऑर्डर के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट ठीक है।
- **Agent**: जी, शुक्रिया। पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: इस बार 10 पीस Parachute 500 ml भेज दें।
- **Agent**: जी, Parachute Coconut Oil 500 ml के 10 pieces मैंने ऐड कर लिए हैं। और क्या लूँ? Saffola Oats 1 kg के 6 pieces भेज दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस Parachute 500 ml के 10 पीस ही चाहिए, धन्यवाद।
- **Agent**: ठीक है जी, समझ गया। तो आपका ऑर्डर है: Parachute Coconut Oil 500 ml के 10 pieces, जिसका कुल बिल 1,760 रुपये होगा। क्या मैं इसे फाइनल कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, फाइनल कर दें।
- **Agent**: धन्यवाद जी! आपका ऑर्डर कन्फर्म हो गया है, डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। शुभ दिन, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS15 · Wrong retailer (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: नमस्ते, मैं कपड़े सिलने वाला हूँ, Friends Provisions नहीं हूँ।
- **Agent**: क्षमा कीजिए, लगता है गलत नंबर लग गया। नमस्कार!  
  <sub>tools: `verify_identity`, `end_call`</sub>

Events: wrong_person · Outcome: wrong_person

### CS16 · Callback not consented (R043) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Sai Kirana Store से हो रही है?
- Retailer: हाँ, Sai Kirana Store है, फिर से कॉल मत कीजिए।
- **Agent**: क्षमा कीजिए, हम आपको दोबारा कॉल नहीं करेंगे। अलविदा! क्षमा कीजिए, हम आपको दोबारा कॉल नहीं करेंगे। अलविदा!  
  <sub>tools: `verify_identity`, `record_do_not_call`, `end_call`</sub>

Events: do_not_call · Outcome: do_not_call

### CS17 · Order summary correction (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores Patna से बात कर रहे हैं, बताइए क्या चाहिए?
- **Agent**: आनंद जी, नमस्कार! क्या आपके पास दो मिनट हैं, नया आर्डर नोट करवाने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं, मैं 10 Parachute 500 ml और 6 Saffola Gold 1 litre ले रहा हूँ।
- **Agent**: आनंद जी, Parachute 500 ml के 10 pieces और Saffola Gold 1 litre के 6 packs नोट कर लिए हैं। क्या Saffola Oats 1 kg भी भेज दें, काफी पसंद किया जा रहा है दुकान पर?  
  <sub>tools: `check_stock`, `check_stock`, `set_order_item`, `set_order_item`, `check_stock`</sub>
- Retailer: नहीं, बस वही दो चीज़ें चाहिए, धन्यवाद।
- **Agent**: जी, ठीक है। आपका आर्डर है: Parachute Coconut Oil 500 ml के 10 pieces और Saffola Gold 1 litre के 6 packs। कुल बिल 2,768 रुपये हुआ। क्या मैं इसे फाइनल कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: Saffola Gold 6 नहीं, 4 चाहिए।
- **Agent**: जी, मैंने Saffola Gold 1 litre की quantity 4 कर दी है। अब आपका आर्डर है: Parachute Coconut Oil 500 ml के 10 pieces और Saffola Gold 1 litre के 4 packs। कुल बिल 2,432 रुपये हुआ। क्या मैं इसे फाइनल कर दूँ?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: हां, वही सही है, फाइनल कर दीजिए।
- **Agent**: जी, आपका आर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर जल्द ही डिलीवरी कर देंगे। धन्यवाद, आनंद जी! नमस्ते। जी, आपका आर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर जल्द ही डिलीवरी कर देंगे। धन्यवाद, आनंद जी! नमस्ते।  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS18 · Unclear speech (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store, Lucknow से बात कर रहे हैं।
- **Agent**: नमस्ते जी! क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: [unclear] पैरा... के ... पीस भेज दो
- **Agent**: माफ़ कीजिए, आपकी आवाज़ साफ़ नहीं आई। Parachute का कौन सा प्रोडक्ट और कितने पीस मँगवाने हैं, ज़रा दोबारा बताएँगे?
- Retailer: Parachute 500 ml के 12 पीस भेज दो
- **Agent**: पिछली बार आपने Saffola Oats 1 kg लिए थे, इस बार उसके 7 pieces भेज दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, सिर्फ Parachute 500 ml के 12 पीस ही चाहिए, बाकी नहीं।
- **Agent**: एक बार ऑर्डर कंफर्म कर लेते हैं। Parachute Coconut Oil 500 ml के 12 pieces, कुल 2,112 रुपये। सही है ना?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, सही है, 2,112 रुपये, कृपया भेज दें।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है! distributor जल्द ही आपके पास डिलीवरी पहुँचा देगा। शुक्रिया, नमस्कार! I'm done.  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS19 · No order but demand signal (R081) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Om Daily Needs से हो रही है?
- Retailer: हाँ, यह Om Daily Needs है, हम पूरी तरह stocked हैं, पर competitor का 'buy 2 get 1' coconut oil चल रहा है, Parachute धीरे चल रहा है।
- **Agent**: धन्यवाद जी! competitor की बात मैंने नोट कर ली है। क्या आपके पास दो मिनट हैं, stock के बारे में बात करने के लिए?  
  <sub>tools: `verify_identity`, `log_note`</sub>
- Retailer: नहीं सर, अभी टाइम नहीं है, धन्यवाद, अलविदा।
- **Agent**: कोई बात नहीं जी, मैं बाद में कॉल करता हूँ। धन्यवाद!

Events: note · Outcome: None

### SX6 · Refuses order, agrees to callback (R062) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, Ganesh Provision Store है, आज ऑर्डर नहीं चाहिए, कृपया अगले सोमवार फिर कॉल करें।
- **Agent**: ठीक है, मैं समझ गया। मैं आपको Monday, 23 November को शाम 5:00 बजे फिर से कॉल करूँगा। धन्यवाद!  
  <sub>tools: `verify_identity`, `schedule_callback`</sub>

Events: callback · Outcome: None

### PD01 · Brief's sample conversation (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हां, Patel Agency, Delhi से बात हो रही है।
- **Agent**: नमस्ते Patel ji, कैसे हैं आप? क्या आपके पास ऑर्डर के लिए दो मिनट का समय होगा?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट ठीक है, बताइए क्या चाहिए?
- **Agent**: बढ़िया, Patel ji. पिछली बार आपने Saffola Gold 5 litre के 5 packs लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute ka stock thoda kam hai, 500 ml ke 15 aur 200 ml ke 10.
- **Agent**: Patel ji, Parachute Coconut Oil 200 ml ke 10 pieces maine add kar diye hain. Par 500 ml ke 15 pieces maange the, abhi stock mein sirf 11 pieces available hain. Kya main 11 pieces bhej doon?  
  <sub>tools: `search_products`, `search_products`, `set_order_item`</sub>
- Retailer: ठीक है, 500 ml ke 11 pieces भेज दीजिए।
- **Agent**: ठीक है, 11 pieces Parachute 500 ml के ऐड हो गए हैं। Patel ji, Saffola Gold 5 litre के बारे में क्या ख्याल है? पिछली बार आपने 5 लिए थे, इस बार कितने भेज दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: Saffola Gold 10 litre bhej dena।
- **Agent**: Patel ji, Saffola Gold 10 litre pack mein nahi aata hai. Hamare paas 5 litre ka pack hai ya 1 litre ka. Kya main 5 litre ke 2 packs bhej doon?  
  <sub>tools: `search_products`</sub>
- Retailer: Nahi, 1 litre ke 10 packs bhej dena।
- **Agent**: Patel ji, Saffola Gold 1 litre ke 10 packs add kar diye hain. Ek aur cheez suggest karunga—Livon Serum 50 ml kaafi demand mein hai, hamare network ke 52% similar stores ye rakhte hain aur is par aapko 21 rupaye margin milega per unit. Kya iske 5 pieces trial ke liye bhej doon?  
  <sub>tools: `set_order_item`</sub>
- Retailer: Nahi, abhi koi extra product nahi chahiye, sirf wahi confirm kiya tha.
- **Agent**: कोई बात नहीं Patel ji. चलिए, मैं आपको पूरा ऑर्डर पढ़कर बता देता हूँ। Parachute Coconut Oil 200 ml ke 10 pieces, Parachute Coconut Oil 500 ml ke 11 pieces, aur Saffola Gold 1 litre ke 10 packs. Total order value hai 4,456 rupaye. Kya main ye order confirm kar doon?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, कृपया ऑर्डर कन्फर्म कर दें।
- **Agent**: आपका ऑर्डर कन्फर्म हो गया है! distributor जल्द ही आपके पास delivery पहुँचा देंगे। हमसे जुड़ने के लिए बहुत-बहुत शुक्रिया Patel ji, नमस्कार! (Call ended successfully.)  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX1 · Same as last time (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store है, मैं हूँ।
- **Agent**: शुक्रिया जी! क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट हैं, बताइए।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 3 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute Aloe Vera 200 ml wahi pichhli baar jitna bhej do.
- **Agent**: Parachute Advansed Aloe Vera 200 ml के 9 pieces जोड़ दिए हैं। Saffola Oats 1 kg पिछली बार 3 लिए थे, इस बार भेज दें क्या?  
  <sub>tools: `set_order_item`</sub>
- Retailer: हां, 9 pieces ठीक है, बस Parachute Aloe Vera 200 ml भेज दें।
- **Agent**: आपके ऑर्डर में Parachute Advansed Aloe Vera 200 ml के 9 pieces हैं, कुल हुआ 900 रुपये। क्या मैं इसे पक्का करूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पक्का कर दीजिए।
- **Agent**: आपका ऑर्डर पक्का हो गया है। डिस्ट्रीब्यूटर द्वारा आपका सामान जल्द ही डिलीवर कर दिया जाएगा। शुक्रिया, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### RX2 · Half a dozen (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores, Patna से बात कर रहे हैं।
- **Agent**: आनंद जी, नमस्ते! क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं, बताइए।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 14 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Saffola Gold 1 litre aadha darjan, ठीक है, और कुछ नहीं चाहिए।
- **Agent**: Saffola Gold 1 litre के 72 packets, यानी 6 dozen, ठीक है?  
  <sub>tools: `check_stock`, `set_order_item`</sub>
- Retailer: नहीं, मैं आधा दर्जन ही चाहता हूँ, बस वही भेजिए।
- **Agent**: Saffola Gold 1 litre के 6 pieces, कुल 1,008 रुपये। क्या मैं ऑर्डर पक्का करूँ?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: हां, 6 pieces Saffola Gold 1 litre, 1,008 रुपये, कृपया पक्का कर दें।
- **Agent**: आपका ऑर्डर पक्का हो गया है। आपका डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देगा। धन्यवाद, आनंद जी!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### RX3 · Price question (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ, मैं Friends Provisions से बोल रहा हूँ।
- **Agent**: जी, शुक्रिया। क्या आपके पास अभी दो मिनट का समय होगा, ऑर्डर के लिए बात कर सकते हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Parachute 500 ml ka rate kya hai?
- **Agent**: Parachute Coconut Oil 500 ml का बिलिंग रेट 176 रुपये है। पिछली बार आपने इसके 6 pieces लिए थे, इस बार कितने pieces भेज दूँ?
- Retailer: 6 pieces भेज दीजिए, धन्यवाद।
- **Agent**: जी, Parachute 500 ml के 6 pieces मैंने ऐड कर लिए हैं। और क्या लूँ आपके लिए? Saffola Oats या कुछ और?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस वही, धन्यवाद।
- **Agent**: जी, तो आपका ऑर्डर है: Parachute Coconut Oil 500 ml के 6 pieces, कुल 1,056 रुपये। क्या मैं इसे कन्फर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, कृपया कन्फर्म कर दें, धन्यवाद।
- **Agent**: शुक्रिया। आपका ऑर्डर कन्फर्म हो गया है और डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद! आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX4 · Hinglish, two items at once (R027) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Gupta Stores से हो रही है?
- Retailer: Haan, Gupta Stores hai, Saffola Gold 1 litre ke 5 aur Parachute 200 ml ke 10 bhej do, jaldi
- **Agent**: जी गुप्ता जी, Saffola Gold 1 litre के 5 pieces मैंने नोट कर लिए हैं।

Parachute 200 ml में कौन सा वाला भेजूँ? Coconut oil, Jasmine, या Aloe Vera?  
  <sub>tools: `verify_identity`, `search_products`, `search_products`, `set_order_item`</sub>
- Retailer: Coconut oil wala hi bhejo, baaki mat bhejna.
- **Agent**: Saffola Gold 1 litre के 5 pieces और Parachute Coconut Oil 200 ml के 10 pieces, कुल 1,680 रुपये का आर्डर हुआ है। क्या इसे पक्का करूँ?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: Haan, pakka kar do, jaldi bhej do.
- **Agent**: आपका आर्डर पक्का हो गया है। डिस्ट्रीब्यूटर जल्द ही डिलीवर कर देगा। धन्यवाद, गुप्ता जी, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### RX5 · Tamil retailer (R010) - pass

- **Agent**: வணக்கம்! நான் Marico-விலிருந்து அர்ஜுன் பேசுகிறேன். இது Patel Provisions தானா?
- Retailer: ஆம், இது Patel Provisions, சென்னை.
- **Agent**: வணக்கம் Patel ji! ஆர்டர் பற்றி பேச உங்களிடம் இரண்டு நிமிடங்கள் இருக்கிறதா?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Saffola Gold 5 litre மூன்று பாட்டில்கள் தயவுசெய்து.
- **Agent**: Saffola Gold 5 litre மூன்று பாட்டில்கள் சேர்த்தாச்சு. கடந்த முறை வாங்கிய Parachute Coconut Oil 1 litre இந்த முறை ஐந்து பீஸ் அனுப்பலாமா?  
  <sub>tools: `set_order_item`</sub>
- Retailer: இல்லை, Parachute Coconut Oil இப்போது வேண்டாம்.
- **Agent**: சரி Patel ji. இந்த முறை Saffola Masala Oats 40 g மூன்று பாக்கெட்டுகள் சேர்த்துக்கொள்ளலாமா? இது ரொம்ப வேகமாக விற்கும் பொருள், நல்ல மார்ஜின் கிடைக்கும்.
- Retailer: இல்லை, Saffola Masala Oats இப்போது வேண்டாம்.
- **Agent**: சரி, வேறு ஏதாவது பொருட்கள் வேண்டுமா? அல்லது ஆர்டரை உறுதி செய்து விடலாமா?
- Retailer: ஆம், தயவு செய்து மீண்டும் உறுதிப்படுத்துங்கள்.
- **Agent**: உங்கள் ஆர்டரில் Saffola Gold 5 litre மூன்று பாட்டில்கள் சேர்த்துள்ளேன். மொத்த மதிப்பு 2,460 ரூபாய். இதை உறுதி செய்யலாமா?  
  <sub>tools: `read_back_order`</sub>
- Retailer: ஆம், தயவு செய்து உறுதிப்படுத்துங்கள்.
- **Agent**: உங்களது ஆர்டர் உறுதி செய்யப்பட்டது Patel ji! விநியோகஸ்தர் மூலமாக விரைவில் பொருட்கள் வந்துசேரும். நன்றி, வணக்கம்!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### UP1 · Upsell accepted (R047) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Royal General Store से हो रही है?
- Retailer: हाँ, मैं Royal General Store, मुंबई से बोल रहा हूँ।
- **Agent**: बहुत-बहुत धन्यवाद! क्या आपके पास ऑर्डर के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है, बताइए।
- **Agent**: पिछली बार आपने Parachute Coconut Oil 500 ml के 17 pieces लिए थे, इस बार 12 pieces भेज दूँ?
- Retailer: नहीं, इस बार मैं 6 pieces ही ले रहा हूँ।
- **Agent**: ठीक है, 6 pieces जोड़ दिए हैं। वैसे आपके यहाँ महीने में करीब 16 बिकते हैं, तो 6 अगले order से पहले खत्म हो जाएँगे। क्या 12 pieces कर दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: हां, ठीक है, 12 pieces Parachute 500 ml भेज दीजिए।
- **Agent**: Parachute Hair Cream 100 g के इस बार 9 pieces ले लें?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, हमें सिर्फ Parachute 500 ml चाहिए।
- **Agent**: आपका ऑर्डर यह है: Parachute Coconut Oil 500 ml के 12 pieces, कुल मूल्य 2,112 रुपये। क्या मैं इसे पक्का कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, ठीक है।
- **Agent**: आपका ऑर्डर पक्का हो गया है! distributor जल्दी ही डिलीवर कर देगा। धन्यवाद, नमस्कार! धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: upsell_offered, upsell_accepted · Outcome: order_placed

### UP2 · Upsell declined (R047) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Royal General Store से हो रही है?
- Retailer: हां, Royal General Store है, मुंबई। मैं 6 Parachute 500 ml का ऑर्डर देना चाहता हूँ।
- **Agent**: आपके यहाँ महीने में करीब 16 Parachute 500 ml बिकते हैं, 6 तो जल्दी खत्म हो जाएँगे - 12 कर दूँ?  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: नहीं, इस बार 6 ही पर्याप्त हैं, धन्यवाद।
- **Agent**: Nihar Naturals Coconut Oil 500 ml के 4 pieces रख लें? दूसरे दुकानदारों के पास भी काफी बिकता है।
- Retailer: नहीं, सिर्फ Parachute 6 ही चाहिए, Nihar नहीं चाहिए।
- **Agent**: Parachute Coconut Oil 500 ml के 6 pieces, कुल 1,056 रुपये। क्या इसे पक्का कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पक्का कर दें।
- **Agent**: आपका ऑर्डर पक्का हो गया है, distributor जल्द ही डिलीवर कर देगा। धन्यवाद, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: upsell_offered · Outcome: None
