# Scenario test results

Runs 20261209-221053 (CS01, CS02, CS03, CS04, CS05, CS06, CS07, CS08, CS09, CS10, CS11, CS12, CS13, CS14, CS15, CS16, CS17, CS18); 20261210-133511 (CS19, SX6, RX1, RX2, RX3, RX4, RX5, UP1, UP2, MEM1, MEM2, MEM3); 20261210-134925 (PD01). A language model (openai/gpt-oss-120b) plays the retailer from a short brief per scenario. The conversation runs in text through the same agent, tools and rules as the voice modes. Each call is graded by a deterministic check of the final call state (order lines, events, outcome) against the Pass_Criteria of the Call_Scenarios sheet.

**31/31 passed.** Average agent response 15.7s per turn (text mode, free-tier models).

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
- Retailer: हां, Friends Provisions हूँ, बोलिए, मेरे पास समय है।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने भेज दूँ?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Parachute 500 ml के 12 pieces भेजिए, बाकी कुछ नहीं चाहिए।
- **Agent**: Parachute Coconut Oil 500 ml के 12 pieces, टोटल हुआ 2,112 रुपये। क्या इसे पक्का कर दें?  
  <sub>tools: `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: हां, ठीक है, 12 pieces Parachute 500 ml पक्का कर दें।
- **Agent**: आपका ऑर्डर पक्का हो गया है। distributor द्वारा आपका सामान जल्द ही डिलीवर कर दिया जाएगा। धन्यवाद, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### CS02 · Busy retailer (R004) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Traders से हो रही है?
- Retailer: हाँ, Anand Traders है, पर अभी ग्राहक हैं, कृपया 5 PM के बाद कॉल करें।
- **Agent**: कोई बात नहीं Anand ji, मैं आपको शाम 5:00 बजे कॉल करता हूँ। नमस्ते! Call ended.  
  <sub>tools: `schedule_callback`, `end_call`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### CS03 · Out-of-stock SKU (R067) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, यह Anand Stores है, मैं सुन रहा हूँ।
- **Agent**: शुक्रिया Anand ji! क्या आपके पास दो मिनट हैं, इस बार के ऑर्डर के बारे में बात करने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं, कृपया 12 पीस Parachute Coconut Oil 200 ml भेजिए।
- **Agent**: Anand ji, Parachute Coconut Oil 200 ml abhi stock mein nahi hai. Kya main aapko Parachute Coconut Oil 500 ml bhej doon? Uske 26 pieces available hain.  
  <sub>tools: `set_order_item` ⚠</sub>
- Retailer: नहीं, धन्यवाद, अभी नहीं चाहिए।
- **Agent**: कोई बात नहीं Anand ji, मैं समझ गया। Nihar Naturals Coconut Oil 500 ml के 10 pieces भेज दूँ? पिछली बार आपने 14 लिए थे।
- Retailer: नहीं, धन्यवाद, अभी नहीं चाहिए।  
[END]
- **Agent**: ठीक है Anand ji, कोई बात नहीं। अगली बार बात करते हैं, धन्यवाद! ठीक है Anand ji, कोई बात नहीं। अगली बार बात करते हैं, धन्यवाद!  
  <sub>tools: `end_call`</sub>

Events: none · Outcome: no_order

### CS04 · Quantity changed (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हां, Modern Kirana Store, Lucknow से बात कर रहे हैं।
- **Agent**: नमस्ते जी, धन्यवाद। क्या आपके पास अभी ऑर्डर के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है, बताइए।
- **Agent**: जी, बहुत-बहुत धन्यवाद। पिछली बार आपने Saffola Oats 1 kg के 3 pieces लिए थे, इस बार कितने pieces भेज दूँ?
- Retailer: Parachute 500 ml के 10 pieces भेजिए।
- **Agent**: जी, Parachute 500 ml के 10 pieces मैंने ऐड कर लिए हैं। और कुछ चाहिए आपको? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml भी रखती हैं, इस पर 21 रुपये का अच्छा मार्जिन है, तो क्या 5 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस Parachute 500 ml के 15 pieces चाहिए, बाकी नहीं।
- **Agent**: जी, ठीक है, मैंने Parachute 500 ml के 15 pieces कर दिए हैं।

आपका ऑर्डर है: Parachute 500 ml के 15 pieces। कुल बिल 2,640 रुपये का है। क्या मैं इसे कन्फर्म कर दूँ?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: हां, कन्फर्म कर दीजिए।
- **Agent**: जी, आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद! आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS05 · Language switch (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores है, मैं 8 पीस Parachute 500 ml ले रहा हूँ।
- **Agent**: Parachute 500 ml के 8 pieces जोड़ दिए हैं Anand ji। और कुछ चाहिए? Saffola Gold 1 litre के 4 pieces रख लें? कई दुकानें इसे रखती हैं और इस पर अच्छा margin भी मिलता है।  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: Let's continue in English, I need 5 packs of Saffola Gold 1 litre, no other items.
- **Agent**: I have added 5 packs of Saffola Gold 1 litre. Let me read back your order: 8 pieces of Parachute 500 ml, and 5 packs of Saffola Gold 1 litre. The total is 2,248 rupees. Should I confirm this order?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: Yes, please confirm the order.
- **Agent**: Your order is confirmed, Anand ji. The distributor will deliver it soon. Thank you, goodbye!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### CS06 · Previous order complaint (R041) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, Ganesh Provision Store है, पर पिछले Parachute 500 ml का ऑर्डर 12 के बदले 8 आया, बिल 12 का है।
- **Agent**: असविधा के लिए बहुत माफ़ी चाहता हूँ। आपकी शिकायत दर्ज कर ली गई है, टिकट ID TKT-1352F8 है। सेल्स अफ़सर जल्द संपर्क करेंगे। क्या आज का ऑर्डर लें?  
  <sub>tools: `verify_identity`, `log_complaint`</sub>
- Retailer: आज कोई ऑर्डर नहीं ले रहा हूँ।
- **Agent**: कोई बात नहीं जी। आपकी शिकायत पर जल्द कार्रवाई होगी। धन्यवाद!  
  <sub>tools: `end_call`</sub>

Events: complaint, escalation · Outcome: no_order

### CS07 · Box versus piece (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store है, कृपया 2 box Saffola Masala Oats भेजिए।
- **Agent**: जी, Modern Kirana Store से बात करके अच्छा लगा। Saffola Masala Oats के लिए मैं माफी चाहता हूँ, पर मैं बॉक्स में ऑर्डर नहीं ले सकता। आप मुझे बता सकते हैं कि आपको कुल कितने sachets चाहिए?  
  <sub>tools: `verify_identity`, `search_products`</sub>
- Retailer: 48 sachets चाहिए।
- **Agent**: जी, 48 sachets Saffola Masala Oats add कर दिए हैं। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, एक piece पर 21 रुपये margin है - 5 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस वही 48 sachets चाहिए, धन्यवाद।
- **Agent**: जी, ठीक है। आपका ऑर्डर है: Saffola Masala Oats 40 g के 48 sachets। कुल बिल 768 रुपये हुआ है। क्या मैं इसे confirm कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, कृपया ऑर्डर confirm कर दें।
- **Agent**: धन्यवाद! आपका ऑर्डर confirm हो गया है और डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। नमस्ते। नमस्ते।  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS08 · Discount request (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ, मैं Friends Provisions, दिल्ली से बोल रहा हूँ।
- **Agent**: नमस्ते जी, धन्यवाद। क्या आपके पास अभी ऑर्डर के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है, बताइए।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने pieces भेज दूँ?
- Retailer: Parachute 500 ml के 10 pieces भेज दीजिए।
- **Agent**: जी, Parachute 500 ml के 10 pieces मैंने ऐड कर लिए हैं। और कुछ चाहिए आपको? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml भी रखती हैं, एक piece पर 21 रुपये margin है, तो क्या इसके 6 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: अच्छा, Parachute पर 5 % की अतिरिक्त छूट मिल सकती है क्या?
- **Agent**: जी, डिस्काउंट मैं सीधे अप्रूव नहीं कर सकता, लेकिन आपकी रिक्वेस्ट मैंने सेल्स टीम को भेज दी है। फिलहाल ये normal price पर ही रहेगा। क्या आप Parachute के साथ 500 ml का ऑर्डर इसी price पर रखें, और इसके अलावा कुछ चाहिए?  
  <sub>tools: `log_note`</sub>
- Retailer: ठीक है, normal price पर 10 pieces ले लूँगा, धन्यवाद।
- **Agent**: आपका ऑर्डर है: Parachute Coconut Oil 500 ml के 10 pieces, कुल मूल्य 1,760 रुपये। क्या मैं यह ऑर्डर कन्फर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, ऑर्डर कन्फर्म कर दीजिए।
- **Agent**: आपका ऑर्डर कन्फर्म हो गया है, डिस्ट्रीब्यूटर जल्द ही डिलीवरी कर देंगे। धन्यवाद और नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: note · Outcome: order_placed

### CS09 · Not interested (R062) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, Ganesh Provision Store है, पर आज कोई ऑर्डर नहीं चाहिए।
- **Agent**: कोई बात नहीं जी, क्या मैं जान सकता हूँ कि स्टॉक अभी पूरा है या बाजार में कुछ मंदा चल रहा है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: धन्यवाद, पर आज नहीं, अलविदा।
- **Agent**: कोई बात नहीं जी, फिर कभी बात करते हैं। नमस्कार!  
  <sub>tools: `end_call`</sub>

Events: none · Outcome: no_order

### CS10 · Human request (R027) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Gupta Stores से हो रही है?
- Retailer: हाँ, Gupta Stores है, पर मैं कंप्यूटर से नहीं, असली बिक्री प्रतिनिधि से बात करना चाहता हूँ।
- **Agent**: मैं समझ गया गुप्ता जी। मैंने आपका अनुरोध आगे भेज दिया है, हमारे सेल्स रिप्रेजेंटेटिव आपको जल्द ही कॉल करेंगे। नमस्कार!  
  <sub>tools: `verify_identity`, `escalate_to_human`, `end_call`</sub>

Events: escalation · Outcome: escalated

### CS11 · Ambiguous quantity (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हां, यह Patel Agency है।
- **Agent**: धन्यवाद Patel ji। क्या आपके पास ऑर्डर देने के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं, बताइए क्या चाहिए?
- **Agent**: पिछली बार आपने Saffola Gold 5 litre के 5 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute 200 ml pichhli baar se thoda zyada bhej do।
- **Agent**: Parachute Coconut Oil 200 ml normal wala chahiye, ya Jasmine ya Aloe Vera?  
  <sub>tools: `search_products`</sub>
- Retailer: Parachute 200 ml normal wala hi bhej do।
- **Agent**: पिछली बार आपने 3 pieces लिए थे, इस बार 5 pieces भेज दें?
- Retailer: Parachute 200 ml normal wala 14 pieces bhej dein।
- **Agent**: Parachute Coconut Oil 200 ml के 14 pieces जोड़ दिए हैं। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, इसमें 21 रुपये margin है - 5 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: धन्यवाद, अभी के लिए बस Parachute 200 ml 14 pieces ही चाहिए।
- **Agent**: आपके ऑर्डर में Parachute Coconut Oil 200 ml के 14 pieces हैं, कुल राशि हुई 1176 रुपये। क्या इसे फाइनल कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, फाइनल कर दें, धन्यवाद।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है, distributor द्वारा जल्द ही डिलीवरी मिल जाएगी। धन्यवाद Patel ji, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### CS12 · SKU ambiguity (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हां, Modern Kirana Store है, Parachute ki chhoti bottle 10 de do।
- **Agent**: Parachute Coconut Oil 200 ml वाली, या Jasmine वाली?  
  <sub>tools: `verify_identity`, `search_products`</sub>
- Retailer: Plain coconut oil, 200 ml, wahi de do।
- **Agent**: Parachute Coconut Oil 200 ml के 10 pieces जोड़ दिए हैं। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, एक piece पर 21 रुपये margin है - 5 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस वही 10 bottles चाहिए, धन्यवाद।
- **Agent**: Parachute Coconut Oil 200 ml के 10 pieces, कुल 840 रुपये। सही है ना?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, 840 रुपये सही है, वही 10 bottles भेज दीजिए।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है, distributor जल्द ही deliver कर देगा। धन्यवाद, नमस्कार! I have successfully concluded the call.  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS13 · Stock constraint (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हां, यह Patel Agency है, मैं बोल रहा हूँ।
- **Agent**: शुक्रिया Patel ji! क्या आपके पास दो मिनट हैं, ऑर्डर के बारे में बात करने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट ठीक है, बताइए।
- **Agent**: पिछली बार आपने Saffola Gold 5 litre के 5 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: 20 pieces Parachute 500 ml, कृपया भेज दीजिए।
- **Agent**: Patel ji, Parachute 500 ml के अभी 11 pieces ही स्टॉक में उपलब्ध हैं। क्या मैं 11 pieces ऐड कर दूँ?  
  <sub>tools: `search_products`</sub>
- Retailer: ठीक है, 11 pieces ले लूँगा, धन्यवाद।
- **Agent**: Parachute 500 ml के 11 pieces ऐड कर दिए हैं। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, एक piece पर 21 रुपये margin मिलता है, 5 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, धन्यवाद, बस वही 11 pieces Parachute ही चाहिए।
- **Agent**: ऑर्डर में Parachute Coconut Oil 500 ml के 11 pieces हैं, और कुल वैल्यू 1,936 रुपये है। क्या इसे पक्का कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, ऑर्डर पक्का है, धन्यवाद।
- **Agent**: जी, आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, Patel ji! नमस्ते। जी, आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, Patel ji! नमस्ते।  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS14 · Cross-sell opportunity (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ, मैं Friends Provisions से बोल रहा हूँ।
- **Agent**: नमस्ते जी, धन्यवाद। क्या आपके पास अभी ऑर्डर के लिए दो मिनट का समय होगा?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है।
- **Agent**: बहुत बढ़िया। पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute 500 ml के 10 pieces भेज दीजिए।
- **Agent**: जी, Parachute 500 ml के 10 pieces मैंने ऐड कर लिए हैं। और कुछ चाहिए आपको? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, एक piece पर 21 रुपये का margin है - 6 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस Parachute 500 ml के 10 pieces ही चाहिए, धन्यवाद।
- **Agent**: जी, ठीक है। तो आपका ऑर्डर है: Parachute 500 ml के 10 pieces। कुल बिल हुआ 1,760 रुपये। क्या मैं इसे कन्फर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, कृपया कन्फर्म कर दें।
- **Agent**: जी, आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद! जी, आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS15 · Wrong retailer (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: नहीं सर, मैं कपड़े सिलता हूँ, Friends Provisions नहीं हूँ।
- **Agent**: क्षमा कीजिएगा, लगता है मुझे गलत नंबर लग गया है। आपको परेशान करने के लिए माफी चाहता हूँ। नमस्ते। नमस्ते।  
  <sub>tools: `verify_identity`, `end_call`</sub>

Events: wrong_person · Outcome: wrong_person

### CS16 · Callback not consented (R043) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Sai Kirana Store से हो रही है?
- Retailer: हां, Sai Kirana Store है, फिर से कॉल मत कीजिए।
- **Agent**: जी, बिल्कुल। हम आगे से आपको कॉल नहीं करेंगे। परेशानी के लिए माफ़ी चाहते हैं। आपका दिन शुभ हो!  
  <sub>tools: `verify_identity`, `record_do_not_call`, `end_call`</sub>

Events: do_not_call · Outcome: do_not_call

### CS17 · Order summary correction (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हाँ, मैं Anand Stores, Patna से बोल रहा हूँ।
- **Agent**: धन्यवाद Anand ji। क्या आपके पास आज का ऑर्डर नोट करने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है, बताइए क्या चाहिए।
- **Agent**: Anand ji, पिछली बार आपने Saffola Oats 1 kg के 14 pieces लिए थे। इस बार कितने भेज दूँ?
- Retailer: नहीं, इस बार सिर्फ Parachute 500 ml 10 pieces और Saffola Gold 1 litre चाहिए।
- **Agent**: Parachute Coconut Oil 500 ml के 10 pieces और Saffola Gold 1 litre का 1 pack नोट कर लिया है। और कुछ चाहिए Anand ji?  
  <sub>tools: `search_products`, `search_products`, `set_order_item`, `set_order_item`</sub>
- Retailer: Saffola Gold 6 नहीं, 4 चाहिए।
- **Agent**: Saffola Gold 1 litre के 4 packs कर दिए हैं। और कुछ चाहिए?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस यही काफी है, धन्यवाद।
- **Agent**: Anand ji, आपका ऑर्डर कंफर्म कर रहा हूँ: Parachute Coconut Oil 500 ml के 10 pieces और Saffola Gold 1 litre के 4 packs, कुल 2,432 रुपये हुए। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, बिलकुल सही है, धन्यवाद।
- **Agent**: धन्यवाद Anand ji! आपका ऑर्डर कंफर्म हो गया है और आपका डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देगा। शुभ दिन!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS18 · Unclear speech (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: [unclear] पैरा... के ... पीस भेज दो
- **Agent**: माफ़ कीजिए, आवाज़ पूरी तरह से नहीं आई। कौन सा Parachute और कितने पीस भेजूँ, ज़ रा फिर से बताएँगे?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Parachute 500 ml के 12 पीस.
- **Agent**: Parachute 500 ml के 12 pieces जोड़ दिए हैं। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, एक piece पर 21 रुपये margin है, 5 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस वही 12 पीस ही चाहिए, धन्यवाद।
- **Agent**: Parachute 500 ml के 12 pieces, कुल 2,112 रुपये हो गए हैं। इसे पक्का कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, Parachute 500 ml के 12 पीस पक्का कर दें, धन्यवाद।
- **Agent**: आपका ऑर्डर पक्का हो गया है, डिस्ट्रीब्यूटर इसे जल्द डिलीवर कर देगा। धन्यवाद, नमस्कार! I have ended the call.  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS19 · No order but demand signal (R081) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Om Daily Needs से हो रही है?
- Retailer: हाँ, Om Daily Needs, जयपुर है, मैं ही हूँ।
- **Agent**: शुक्रिया जी! क्या आपके पास आर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं, हमारे पास सब सामान पूरी तरह stocked है, लेकिन आसपास 'buy 2 get 1 free' coconut oil चल रहा है, Parachute धीरे चल रहा है।
- **Agent**: जी, इस बारे में मैं अपनी सेल्स टीम को बता दूंगा। वैसे पिछले बार आपने Livon Serum 100 ml के 9 pieces लिए थे, इस बार कितने भेज दूँ?  
  <sub>tools: `log_note`</sub>
- Retailer: धन्यवाद, पर अभी कोई ऑर्डर नहीं चाहिए।
- **Agent**: कोई बात नहीं जी, अगली बार बात करेंगे। अपना ख्याल रखिएगा, नमस्कार!

Events: note · Outcome: None

### SX6 · Refuses order, agrees to callback (R062) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, Ganesh Provision Store है, आज ऑर्डर नहीं चाहिए, कृपया अगले सोमवार फिर कॉल करें।
- **Agent**: ठीक है जी, मैं आपको सोमवार 23 नवंबर को शाम 5 बजे कॉल करता हूँ। नमस्कार! [Call ended.]  
  <sub>tools: `verify_identity`, `schedule_callback`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### PD01 · Brief's sample conversation (R023) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Patel Agency से हो रही है?
- Retailer: हाँ, यह Patel Agency है।
- **Agent**: शुक्रिया पटेल जी। क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं, बताइए क्या चाहिए?
- **Agent**: पिछली बार आपने Saffola Gold 5 litre के 5 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Saffola Gold 10 litre bhej dena, धन्यवाद।
- **Agent**: हमारे पास Saffola Gold 1 litre और 5 litre packs में आता है, कौन सा भेजूँ?  
  <sub>tools: `search_products`</sub>
- Retailer: 1 litre ke 10 bhej dijiye, धन्यवाद।
- **Agent**: Saffola Gold 1 litre के 10 packs ऐड कर दिए हैं। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, एक piece पर 21 रुपये margin है - 5 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, अभी Livon नहीं चाहिए, बस वही ऑर्डर है।
- **Agent**: आपका ऑर्डर है: Saffola Gold 1 litre के 10 packs, कुल हुआ 1,680 रुपये। क्या इसे फाइनल कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: ऑर्डर फाइनल है, Parachute ka stock thoda kam hai, 500 ml ke 15 aur 200 ml ke 10 bhej dijiye।
- **Agent**: Parachute Coconut Oil 500 ml के 15 pieces मांगे थे, लेकिन distributor के पास अभी सिर्फ 11 pieces available हैं। क्या 11 pieces भेज दूँ?  
  <sub>tools: `set_order_item` ⚠</sub>
- Retailer: ठीक है, 11 pieces भेज दें, और 200 ml के 10 भी भेज देना।
- **Agent**: आपका नया ऑर्डर है: Saffola Gold 1 litre के 10 packs, Parachute Coconut Oil 500 ml के 11 pieces, और Parachute Coconut Oil 200 ml के 10 pieces। कुल मिलाकर 4,456 रुपये हुए। क्या यह सही है?  
  <sub>tools: `set_order_item`, `set_order_item`, `read_back_order`</sub>
- Retailer: हां, सही है, धन्यवाद।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है। distributor द्वारा जल्द ही डिलीवरी कर दी जाएगी। धन्यवाद, पटेल जी, नमस्कार!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX1 · Same as last time (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हां, Modern Kirana Store है, मैं हूँ।
- **Agent**: शुक्रिया जी! क्या आपके पास दो मिनट हैं, ऑर्डर के बारे में बात करने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Parachute Aloe Vera 200 ml wahi pichhli baar jitna bhej do.
- **Agent**: Parachute Advansed Aloe Vera 200 ml के 9 pieces जोड़ दिए हैं। और कुछ चाहिए जी? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml भी रखती हैं, इस पर 21 रुपये margin है, 5 pieces रख लें क्या?  
  <sub>tools: `set_order_item`</sub>
- Retailer: हां, 9 pieces ठीक है, Livon नहीं चाहिए, धन्यवाद।
- **Agent**: Parachute Advansed Aloe Vera 200 ml के 9 pieces, कुल हुआ 900 रुपये। क्या इसे पक्का कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पक्का कर दें, धन्यवाद।
- **Agent**: आपका ऑर्डर पक्का हो गया है जी। डिस्ट्रीब्यूटर जल्द ही डिलीवरी करवा देंगे। धन्यवाद और नमस्कार!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX2 · Half a dozen (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हाँ, मैं Anand Stores, Patna से बोल रहा हूँ।
- **Agent**: धन्यवाद आनंद जी। क्या आपके पास आज का आर्डर नोट करवाने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट ठीक है।
- **Agent**: आनंद जी, Saffola Oats 1 kg का स्टॉक कैसा है आपके पास? पिछली बार आपने 14 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Saffola Oats नहीं चाहिए, मैं Saffola Gold 1 litre aadha darjan ले रहा हूँ।
- **Agent**: Saffola Gold 1 litre के 6 pieces जोड़ दिए हैं। इसके अलावा और क्या सामान भेज दूँ?  
  <sub>tools: `check_stock`, `set_order_item`</sub>
- Retailer: नहीं, बस वही चाहिए, धन्यवाद।
- **Agent**: आनंद जी, आपका आर्डर चेक कर लेता हूँ। Saffola Gold 1 litre के 6 pieces, कुल 1,008 रुपये हुए। क्या मैं यह आर्डर पक्का कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पक्का कर दीजिए।
- **Agent**: आपका आर्डर पक्का हो गया है। डिस्ट्रीब्यूटर जल्द ही डिलीवरी कर देगा। धन्यवाद आनंद जी, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None

### RX3 · Price question (R003) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Friends Provisions से हो रही है?
- Retailer: हाँ, यह Friends Provisions है, मैं यहाँ हूँ।
- **Agent**: शुक्रिया जी! क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Parachute 500 ml ka rate kya hai?
- **Agent**: Parachute 500 ml का बिलिंग रेट 176 रुपये है जी। इस बार इसके कितने pieces भेज दूँ?
- Retailer: ठीक है, 6 pieces भेज दीजिए।
- **Agent**: ठीक है, Parachute 500 ml के 6 pieces जोड़ दिए हैं। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, एक piece पर 21 रुपये margin है - 6 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस Parachute 6 pieces ही चाहिए, धन्यवाद।
- **Agent**: एक बार ऑर्डर चेक कर लीजिए: Parachute Coconut Oil 500 ml के 6 pieces, कुल 1,056 रुपये। क्या इसे पक्का कर दें?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पक्का कर दें, 6 pieces भेज दीजिए।
- **Agent**: आपका ऑर्डर पक्का हो गया है जी! डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देगा। धन्यवाद, नमस्कार! Order placed successfully.  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX4 · Hinglish, two items at once (R027) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Gupta Stores से हो रही है?
- Retailer: Haan, Gupta Stores hai, Saffola Gold 1 litre ke 5 aur Parachute 200 ml ke 10 bhej do, jaldi
- **Agent**: Saffola Gold 1 litre के 5 litres और Parachute 200 ml के 10 pieces जोड़ दिए हैं। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, एक piece पर 21 रुपये margin है - 5 pieces ट्राई करेंगे?  
  <sub>tools: `verify_identity`, `set_order_item`, `set_order_item`</sub>
- Retailer: Nahi, bas wahi Saffola Gold 5 litre aur Parachute 10 pieces hi chahiye, dhanyavaad.
- **Agent**: तो गुप्ता जी, order confirm कर लेते हैं: Saffola Gold 1 litre के 5 packs और Parachute 200 ml के 10 pieces, total 1,680 रुपये। ठीक है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: Haan, theek hai, order confirm kar do, jaldi bhej do.
- **Agent**: आपका आर्डर confirm हो गया है, distributor जल्दी ही deliver कर देगा। धन्यवाद, गुप्ता जी, नमस्कार! I have completed the call and confirmed the order.  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### RX5 · Tamil retailer (R010) - pass

- **Agent**: வணக்கம்! நான் Marico-விலிருந்து அர்ஜுன் பேசுகிறேன். இது Patel Provisions தானா?
- Retailer: ஆம், இது Patel Provisions, நான் 3 Saffola Gold 5 litre ஆர்டர் செய்ய விரும்புகிறேன்.
- **Agent**: நிச்சயமாக, Patel ji, 3 Saffola Gold 5 litre சேர்த்துள்ளேன். வேறு ஏதேனும் தேவையா? Saffola Masala Oats 40 g-ஐ பல கடைகளில் நல்ல வரவேற்பு உள்ளது, ஒரு பாக்கெட்டில் 4 ரூபாய் லாபம் கிடைக்கும் - 3 பாக்கெட்டுகள் முயற்சி செய்யலாமா?  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: இல்லை, நன்றி, மற்றவை வேண்டாம்.
- **Agent**: சரிங்க Patel ji. உங்கள் ஆர்டரை சரிபார்க்கிறேன்:

3 Saffola Gold 5 litre, மொத்தம் 2,460 ரூபாய். இது சரியாக இருக்கிறதா? இதை உறுதிப்படுத்தலாமா?  
  <sub>tools: `read_back_order`</sub>
- Retailer: ஆம், தயவுசெய்து உறுதிப்படுத்துங்கள்.
- **Agent**: நன்றி Patel ji. உங்கள் ஆர்டர் உறுதி செய்யப்பட்டது, விநியோகஸ்தர் விரைவில் டெலிவரி செய்வார். வணக்கம்! நன்றி Patel ji. உங்கள் ஆர்டர் உறுதி செய்யப்பட்டது, விநியோகஸ்தர் விரைவில் டெலிவரி செய்வார். வணக்கம்!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### UP1 · Upsell accepted (R047) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Royal General Store से हो रही है?
- Retailer: हाँ, मैं Royal General Store का मालिक हूँ, बताइए क्या चाहिए?
- **Agent**: शुक्रिया जी! क्या आपके पास दो मिनट हैं, ऑर्डर नोट करवाने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं, बताइए।
- **Agent**: पिछली बार आपने Parachute 500 ml के 17 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: ठीक है, इस बार 6 pieces Parachute 500 ml भेज दीजिए।
- **Agent**: आपके यहाँ महीने में करीब 16 बिकते हैं, 6 अगले order से पहले खत्म हो जाएँगे - 12 कर दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: हां, 12 pieces Parachute 500 ml भेज दीजिए।
- **Agent**: और कुछ चाहिए? वैसे आपके जैसी 58% दुकानें Nihar Naturals Coconut Oil 500 ml रखती हैं, एक piece पर 37 रुपये margin है - 4 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस Parachute 500 ml ही चाहिए।
- **Agent**: तो आपका ऑर्डर है: Parachute Coconut Oil 500 ml के 12 pieces, कुल 2,112 रुपये। क्या इसे पक्का करूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पक्का करिए।
- **Agent**: आपका ऑर्डर पक्का हो गया है! डिस्ट्रीब्यूटर द्वारा आपका ऑर्डर जल्द ही डिलीवर कर दिया जाएगा। शुक्रिया, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: upsell_offered, upsell_accepted · Outcome: None

### UP2 · Upsell declined (R047) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Royal General Store से हो रही है?
- Retailer: हाँ, यह Royal General Store है, मैं बात कर रहा हूँ।
- **Agent**: शुक्रिया जी! क्या आपके पास ऑर्डर के लिए दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं, बताइए।
- **Agent**: पिछली बार आपने Parachute Coconut Oil 500 ml के 17 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute 500 ml के 6 pieces भेज दीजिए, बस यही चाहिए।
- **Agent**: Parachute Coconut Oil 500 ml के 6 pieces जोड़ दिए हैं। आपके यहाँ महीने में 16 बिकते हैं, 6 जल्दी खत्म हो जाएँगे — क्या 12 pieces कर दूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, इस बार 6 ही पर्याप्त हैं।
- **Agent**: ठीक है, 6 pieces ही रहने देते हैं। 

आपका ऑर्डर है: Parachute Coconut Oil 500 ml के 6 pieces, कुल 1,056 रुपये। क्या मैं इसे कन्फर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, कन्फर्म कर दीजिए।
- **Agent**: आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर जल्द ही डिलीवरी कर देंगे। धन्यवाद और आपका दिन शुभ हो!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: upsell_offered · Outcome: order_placed

### MEM1 · Remembers an order placed earlier (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store है, मैं ही हूँ।
- **Agent**: शुक्रिया जी! आज जो Saffola Oats और Nihar का order दिया था, वो रास्ते में है। क्या आपके पास दो मिनट हैं?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट हैं।
- **Agent**: पिछली बार आपने Saffola Peanut Butter 340 g के 3 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: नहीं, मैं सिर्फ Parachute Advansed Aloe Vera 200 ml के 10 pieces चाहता हूँ।
- **Agent**: Parachute Advansed Aloe Vera 200 ml के 10 pieces add कर दिए हैं। और कुछ चाहिए? वैसे आपके जैसी कई दुकानें Livon Serum 50 ml रखती हैं, इस पर 21 रुपये margin है - 5 pieces ट्राई करेंगे?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस वही 10 pieces Parachute Advansed Aloe Vera चाहिए, धन्यवाद।
- **Agent**: Parachute Advansed Aloe Vera 200 ml के 10 pieces, total 1,000 रुपये हो गए। क्या यह ठीक है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, ठीक है।
- **Agent**: आपका order confirm हो गया है! distributor जल्दी ही deliver कर देगा। धन्यवाद, नमस्कार! धन्यवाद!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### MEM2 · Called before the agreed callback time (R004) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Traders से हो रही है?
- Retailer: हाँ, Anand Traders है, अभी व्यस्त हूँ, कृपया 5 बजे बाद कॉल करें।
- **Agent**: ठीक है आनंद जी, मैं आपको आज शाम 5 बजे के बाद कॉल करता हूँ। धन्यवाद! The call is ended. जी, धन्यवाद।  
  <sub>tools: `schedule_callback`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### MEM3 · Follows up an earlier complaint (R041) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, Ganesh Provision Store है, पिछली डिलीवरी में Parachute 500 ml के 8 पैकेट मिले थे, क्या हुआ?
- **Agent**: आपकी शॉर्ट डिलीवरी की शिकायत (ticket number TKT-C58492) सेल्स ऑफिसर के पास है, वो 24 घंटे में आपको कॉल करेंगे। क्या ऑर्डर के लिए 2 मिनट समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट ठीक है।
- **Agent**: धन्यवाद जी! पिछली बार आपने Saffola Oats 500 g के 11 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute Coconut Oil 500 ml के 10 पैकेट चाहिए, बाकी कुछ नहीं।
- **Agent**: Parachute Coconut Oil 500 ml के 10 pieces हैं, जिनका कुल मूल्य 1,760 रुपये है। क्या मैं यह ऑर्डर कन्फर्म कर दूँ?  
  <sub>tools: `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: हां, ठीक है।
- **Agent**: धोखा न दें, ऑर्डर कन्फर्म हो गया है। आपका ऑर्डर नंबर ORD-20261120-R041-D93D है। डिस्ट्रीब्यूटर जल्द ही डिलीवर कर देगा। शुक्रिया, नमस्कार!  
  <sub>tools: `confirm_order`</sub>

Events: none · Outcome: None
