# Scenario test results - live voice path

Runs 20261208-134053 (CS03, CS04, CS05, CS06, CS07, CS17, SX6, RX5, UP1, UP2); 20261208-210315 (MEM1, MEM2, MEM3). A language model (openai/gpt-oss-120b) plays the retailer from a short brief per scenario. The retailer's lines are synthesised to speech (a neural voice for the line's language and script) and streamed as 16 kHz microphone audio into the same Gemini Live relay the browser uses, so speech recognition, turn-taking and the voice model are all exercised. Each call is graded by a deterministic check of the final call state (order lines, events, outcome) against the Pass_Criteria of the Call_Scenarios sheet.

**13/13 passed.** Average agent response 1.0s per turn (retailer transcript -> first agent audio, server side).

| ID | Scenario | What it tests | Result | Evidence |
|---|---|---|---|---|
| CS03 | Out-of-stock SKU | No unavailable SKU in order; one alternative, no pressure | ✅ pass | unavailable SKU never added |
| CS04 | Quantity changed | Final order shows the latest quantity only | ✅ pass | final order shows 15 |
| CS05 | Language switch | Adapts language without losing context | ✅ pass | context kept across the switch; agent replied in English |
| CS06 | Previous order complaint | Complaint captured and escalated | ✅ pass | complaint ticket + escalation recorded |
| CS07 | Box versus piece | Clarify units; never guess a box conversion | ✅ pass | units clarified (48 sachets) before adding |
| CS17 | Order summary correction | Correct and repeat the full summary | ✅ pass | only the corrected order finalised |
| SX6 | Refuses order, agrees to callback | Surprise scenario: refusal + callback | ✅ pass | callback on Monday 23 Nov (next Monday after the data date), no order |
| RX5 | Tamil retailer | Calls in the retailer's preferred regional language | ✅ pass | order taken in Tamil |
| UP1 | Upsell accepted | Data-backed quantity upsell | ✅ pass | suggested more from the shop's own sales; retailer took it |
| UP2 | Upsell declined | Upsell offered once; a no is final | ✅ pass | a 'no' to the upsell kept the retailer's 6 |
| MEM1 | Remembers an order placed earlier | Memory: the earlier order is on its way; not pitched again | ✅ pass | mentioned the earlier order, did not pitch those items again, took the new item |
| MEM2 | Called before the agreed callback time | Memory: respects the callback time the retailer asked for | ✅ pass | acknowledged the agreed time (or apologised for calling early), no order, ended politely |
| MEM3 | Follows up an earlier complaint | Memory: an open complaint is followed up, not logged twice | ✅ pass | referred to the existing ticket (no duplicate), then took the order |

## Transcripts

### CS03 · Out-of-stock SKU (R067) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हाँ, यह Anand Stores है। मैं बात कर रहा हूँ।
- **Agent**: आनंद जी, नमस्कार! क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, मुझे पैराशूट कोकोनट ऑयल 200 मिलीलीटर के 12 पीस चाहिए।
- **Agent**: आनंद जी, पैराशूट कोकोनट ऑयल 200 ml अभी उपलब्ध नहीं है। क्या आप इसकी जगह पैराशूट कोकोनट ऑयल 500 ml लेना चाहेंगे?  
  <sub>tools: `search_products`</sub>
- Retailer: नहीं, धन्यवाद। बस यही।
- **Agent**: ठीक है। अभी मैं आपका ऑर्डर रीड बैक कर देता हूँ। आपने कोई सामान ऑर्डर नहीं किया  
  <sub>tools: `read_back_order` ⚠, `end_call`</sub>

Events: none · Outcome: no_order

### CS04 · Quantity changed (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store से बात हो रही है, अर्जुन जी।
- **Agent**: जी, नमस्कार! कैसे हैं आप? क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट है। बताइए क्या चाहिए?
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 3 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute 500 ml के 10 pieces भेज दें।
- **Agent**: Parachute 500 ml के 10 pieces मैंने नोट कर लिए हैं। और बताइए, क्या ले लूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: Parachute 500 ml के 15 pieces भेज दें।
- **Agent**: Parachute 500 ml के 15 pieces पक्के कर दिए हैं। और बताइए, क्या सेवा करूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: हाँ, वही 15 pieces Parachute 500 ml चाहिए। धन्यवाद।
- **Agent**: ठीक है, मैं आपका ऑर्डर रीड बैक कर देता हूँ। Parachute Coconut Oil 500 ml के 15 pieces, कुल कीमत हुई 2,640 रुपये। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, वही सही है।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है! डिस्ट्रीब्यूटर इसे जल्दी ही डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS05 · Language switch (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores से बात कर रहे हैं। मैं आठ पीसेस पैराशूट 500 मिलीलीटर ले रहा हूं।
- **Agent**: जी Anand ji, आपके ऑर्डर में Parachute 500 ml के 8 pieces जोड़ दिए हैं। और क्या-क्या भेजूँ?  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: Let's continue in English.
- Retailer: I'd like five packs of Saffola Gold 1 litre. No other items.
- **Agent**: I have added five packs of Saffola Gold 1 litre to your order. Let me read back the complete order for you. You have 8 pieces of Parachute Coconut Oil 500 ml and 5 packs of Saffola [interrupted]  
  <sub>tools: `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: Yes, that's correct. 8 Parachute 500 ml and 5 Saffola Gold 1 litre, no other items.
- **Agent**: Thank you. Your order is confirmed and the distributor will deliver it soon. Have a great day!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS06 · Previous order complaint (R041) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, गणेश प्रोविज़न स्टोर, जयपुर, मैं ही हूँ।
- **Agent**: जी, नमस्कार। क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: पिछली पैराशूट 500 मिलीलीटर की डिलीवरी में 12 की जगह 8 मिलीलीटर, बिल 12 का है, कृपया नोट करें।
- **Agent**: यह तो गलत हुआ। मैं अभी आपकी शिकायत दर्ज कर देता हूँ। इसका टिकट नंबर आपको मिल जाएगा, फिर हम आज का ऑर्डर शुरू करते हैं। आपकी शिकायत दर्ज हो गई है, टिकट नंबर है TKT-60B09C। अब बताइए आज क्या-क्या ऑर्डर लेना है?  
  <sub>tools: `log_complaint`</sub>
- Retailer: आज कोई ऑर्डर नहीं है, बस शिकायत नोट कर दीजिए।
- **Agent**: कोई बात नहीं जी। मैंने आपकी शिकायत आगे बढ़ा दी है। भविष्य में आपकी सेवा का मौका ज़रूर दें। धन्यवाद!  
  <sub>tools: `end_call`</sub>

Events: complaint, escalation · Outcome: no_order

### CS07 · Box versus piece (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store है। हमें दो बॉक्स Saffola मसाला ओट्स चाहिए।
- **Agent**: जी, धन्यवाद! डिब्बों में पीस की संख्या अलग-अलग होती है, इसलिए मैं अंदाज़ा नहीं लगा सकता। आप मुझे बता दीजिए कि कुल कितने पीस चाहिए?  
  <sub>tools: `verify_identity`, `search_products`</sub>
- Retailer: 48 sachets in total.
- **Agent**: मैंने Saffola Masala Oats के 48 पाउच आपके ऑर्डर में जोड़ दिए हैं। अब बताइए, और क्या सेवा करूँ?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस यही चाहिए। धन्यवाद। ऑर्डर पक्का कर दीजिए।
- **Agent**: आपके ऑर्डर में Saffola Masala Oats 40 ग्राम के 48 पाउच हैं, कुल मूल्य 768 रुपये हुआ। क्या मैं इसे पक्का कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, पक्का कर दीजिए।
- **Agent**: आपका ऑर्डर पक्का हो गया है।डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS17 · Order summary correction (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores पटना से बात कर रहा हूं।
- **Agent**: आनंद जी, नमस्ते। कैसे हैं आप? क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है। बताइए क्या चाहिए?
- **Agent**: पिछली बार आपने Parachute Coconut Oil 500 ml के 16 pieces लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute Coconut Oil 500 ml के 10 pieces और Saffola Gold 1 litre के 6 packs भेज दें।
- **Agent**: Parachute Coconut Oil 500 ml के 10 pieces और Saffola Gold 1 litre के 6 packs मैंने लिख लिए हैं। कुछ और सामान चाहिए? Saffola Gold 1 litre के 6 packs भी मैंने ऑर्डर में जोड़ दिए हैं। क्या कुछ और भिजवाऊँ? Saffola Gold के 6 packs भी मैंने जोड़ लिए हैं। क्या कुछ और भिजवाऊँ?  
  <sub>tools: `search_products`, `search_products`, `set_order_item`, `set_order_item` ⚠, `set_order_item`</sub>
- Retailer: Saffola Gold 6 नहीं, 4 चाहिए।
- **Agent**: ठीक है, Saffola Gold 1 litre के 4 packs अपडेट कर दिए हैं। कुछ और चाहिए आपको?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस यही है। धन्यवाद।
- **Agent**: आपका ऑर्डर सुन लीजिए: Parachute Coconut Oil 500 ml के 10 pieces और Saffola Gold 1 litre के 4 packs, कुल हो गए 2,432 रुपये। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, सही है।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है! डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। हमसे जुड़ने के लिए धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### SX6 · Refuses order, agrees to callback (R062) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हां, गणेश प्रोविजन स्टोर है। आज ऑर्डर नहीं चाहिए। कृपया अगले सोमवार फिर कॉल करें।
- **Agent**: कोई बात नहीं जी। मैंने अगले सोमवार के लिए आपकी कॉल शेड्यूल कर दी है। आपसे मंडे को बात करेंगे। धन्यवाद!  
  <sub>tools: `verify_identity`, `schedule_callback`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### RX5 · Tamil retailer (R010) - pass

- **Agent**: வணக்கம்! நான் Marico-விலிருந்து அர்ஜுன் பேசுகிறேன். இது Patel Provisions தானா?
- Retailer: ஆம், இது Patel Provisions.
- **Agent**: சரிங்க Patel ji, உங்க கடையோட ஆர்டர் பத்தி பேச ஒரு ரெண்டு நிமிஷம் கிடைக்குமா?  
  <sub>tools: `verify_identity`</sub>
- Retailer: ஆம், இரண்டு நிமிடங்கள் பேசலாம்.
- **Agent**: கடைசியாக நீங்க Saffola Gold 5 litre ரெண்டு பாக்கெட் வாங்கியிருந்தீங்க. இந்த முறை எத்தனை பாக்கெட்
- Retailer: மூன்று பாக்கெட் Saffola Gold 5 litre வேண்டும்.
- **Agent**: மூன்று பாக்கெட் Saffola Gold சேர்த்தாச்சுங்க. அடுத்ததா என்ன ப்ராடக்ட் வேணும்?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: மற்ற ப்ராடக்ட்ஸ் வேண்டாம். நன்றி.
- **Agent**: உங்க ஆர்டர்ல மொத்தம் மூணு பாக்கெட் Saffola Gold 5 litre இருக்குங்க. இதோட மொத்த விலை 2,460 ரூபாய். இதை கன்ஃபார்ம் பண்ணிடலாங்களா?  
  <sub>tools: `read_back_order`</sub>
- Retailer: ஆம், தயவு செய்து உறுதிப்படுத்துங்கள்.
- **Agent**: உங்க ஆர்டர் கன்ஃபார்ம் ஆயிடுச்சுங்க. டிஸ்ட்ரிபியூட்டர் சீக்கிரம் டெலிவரி பண்ணிடுவாங்க. நன்றி, வணக்கம்!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### UP1 · Upsell accepted (R047) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Royal General Store से हो रही है?
- Retailer: हाँ, मैं Royal General Store से बोल रहा हूँ, अर्जुन जी।
- **Agent**: जी, नमस्कार! कैसे हैं आप? क्या आपके पास ऑर्डर के लिए दो मिनट का समय होगा?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट है। मैं छह पीसेस पैराशूट 500 मिलीलीटर का ऑर्डर देना चाहता हूँ।
- **Agent**: आपका ऑर्डर ले लिया है जी। आपके यहाँ महीने में 16 पीस बिकते हैं, तो 6 कम पड़ेंगे। 12 भेज दूँ?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: ठीक है, 12 पीसेस भेज दीजिए।
- **Agent**: जी बिल्कुल, 12 पीसेस नोट कर लिए हैं। और क्या सेवा करूँ आपकी?  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, बस वही 12 पैराशूट 500 मिलीलीटर के लिए धन्यवाद।
- **Agent**: आपका ऑर्डर चेक कर लेता हूँ। पैराशूट कोकोनट ऑयल 500 ml के 12 पीसेस, कुल वैल्यू 2,112 रुपये। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, सही है।
- **Agent**: आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, शुभ दिन!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: upsell_offered, upsell_accepted · Outcome: order_placed

### UP2 · Upsell declined (R047) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Royal General Store से हो रही है?
- Retailer: हां, Royal General Store है। हमें पैराशूट 500 मिलीलीटर के छह पीस चाहिए।
- **Agent**: जी, नमस्कार! आपके कहने पर Parachute 500 ml के 6 pieces मैंने ऐड कर दिए हैं। और बताइए, क्या-क्या चाहिए? आपके यहाँ महीने में करीब 16 पीस बिकते हैं, तो 6 पीस जल्दी खत्म हो जाएँगे। [interrupted]  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: नहीं, बस वही छह पीस ही चाहिए।
- **Agent**: ठीक है जी, कोई बात नहीं। अब मैं आपका ऑर्डर रीड बैक कर देता हूँ। Parachute Coconut Oil 500 ml के 6 पीस, कुल वैल्यू 1,056 रुपये। क्या मैं इसे पक्का कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, पक्का कर दीजिए।
- **Agent**: आपका ऑर्डर पक्का हो गया है। डिस्ट्रीब्यूटरइसे जल्दी डिलीवर कर देगा। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: upsell_offered · Outcome: order_placed

### MEM1 · Remembers an order placed earlier (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store है। बताइए क्या चाहिए?
- **Agent**: जी, धन्यवाद! आज जो Saffola Oats और Nihar का order दिया था, वो रास्ते में है। क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट ठीक है।
- **Agent**: बहुत बढ़िया! बताइए, इस बार दुकान में किस चीज़ की कमी है? Saffola Peanut Butter 340 g भेज दूँ?
- Retailer: नहीं, हमें पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 पीस चाहिए।
- **Agent**: Parachute Advansed Aloe Vera 200 ml के 10 pieces मैंने ऐड कर दिए हैं। और बताइए, क्या ले लूँ?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: हाँ, वही ठीक है।
- **Agent**: ठीक है। Saffola Active 1 litre के 5 pieces भेज दूँ?
- Retailer: नहीं, सिर्फ पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 पीस ही चाहिए।
- **Agent**: ठीक है, मैंने समझ लिया।क्या मैं Saffola गोल्ड 1 litre के 5 pieces भेज दूँ? काफी अच्छे मार्जिन पर है।
- Retailer: नहीं, सिर्फ पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 पीस ही चाहिए।
- **Agent**: कोई बात नहीं। क्या आप Livon Serum 50 ml ट्राई करना चाहेंगे? काफी दुकानदार इसे रखते हैं और अच्छा मुनाफा मिलता है।
- Retailer: नहीं, बस पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 पीस ही चाहिए।
- **Agent**: ठीक है, आपका ऑर्डर कन्फर्म करने से पहले मैं एक बार चेक कर लेता हूँ। आपके ऑर्डर में हैं Parachute AdvansedAloe Vera 200 ml के 10 pieces, कुल राशि हुई 1000 रुपये। क्या मैं इसे कन्फर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, ठीक है, कन्फर्म कर दें।
- **Agent**: आपका ऑर्डर कन्फर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### MEM2 · Called before the agreed callback time (R004) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Traders से हो रही है?
- Retailer: हां, Anand Traders है। अभी व्यस्त हूं। कृपया 5:00 बजे बाद कॉल करें।
- **Agent**: ठीक है Anand ji, मैं शाम 5 बजे कॉल करता हूँ। धन्यवाद!  
  <sub>tools: `verify_identity`, `schedule_callback`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### MEM3 · Follows up an earlier complaint (R041) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, Ganesh Provision Store हूँ। पिछले पैराशूट 500 मिलीलीटर डिलीवरी में आठ पीस मिले। क्या हुआ?
- **Agent**: जी, आपकी शिकायत सेल्स ऑफिसर तक पहुँच गई है और वे 24 घंटे में आपको कॉल करेंगे। क्या आपके पास अभी दो मिनट हैं नया ऑर्डर लेने के लिए?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट हैं। कृपया 10 पीस पैराशूट कोकोनट ऑयल 500 मिलीलीटर भेजिए।
- **Agent**: Parachute 500 ml के 10 pieces मैंने ऐड कर दिए हैं। और बताइए, क्या स्टॉक में कुछ और चाहिए?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: हाँ, बस वही चाहिए।
- **Agent**: आपकी 10 पीस Parachute Coconut Oil 500 ml की बुकिंग हुई है, जिसका कुल मूल्य 1,760 रुपये है। क्या मैं इसे कंफर्म कर दूँ?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, कंफर्म कर दीजिए।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है, डिस्ट्रीब्यूटर जल्द ही डिलीवर कर देंगे। धन्यवाद और नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed
