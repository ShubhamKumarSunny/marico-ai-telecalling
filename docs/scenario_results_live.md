# Scenario test results - live voice path

Run 20261208-100012. A language model (openai/gpt-oss-120b) plays the retailer from a short brief per scenario. The retailer's lines are synthesised to speech (a neural voice for the line's language and script) and streamed as 16 kHz microphone audio into the same Gemini Live relay the browser uses, so speech recognition, turn-taking and the voice model are all exercised. Each call is graded by a deterministic check of the final call state (order lines, events, outcome) against the Pass_Criteria of the Call_Scenarios sheet.

**8/8 passed.** Average agent response 1.2s per turn (retailer transcript -> first agent audio, server side).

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

## Transcripts

### CS03 · Out-of-stock SKU (R067) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हाँ, मैं Anand Stores से बोल रहा हूँ।
- **Agent**: बढ़िया, आनंद जी! क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, Anand Stores है। कृपया 12 पीस पैराशूट कोकोनट ऑयल 200 मिलीलीटर भेजिए।
- **Agent**: आनंद जी, Parachute 200 ml अभी स्टॉक में नहीं है। क्या मैं इसकी जगह आपको Parachute 500 ml भेज दूँ?  
  <sub>tools: `search_products`</sub>

Events: none · Outcome: no_order

### CS04 · Quantity changed (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हां, Modern Kirana Store है। मैं हूँ।
- **Agent**: जी, नमस्कार! क्या आपके पास ऑर्डर देने के लिए अभी दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट है। बताइए।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg लिए थे, इस बार कितने भेज दूँ?
- Retailer: Parachute 500 ml के 10 पीस भेज दें।
- **Agent**: Parachute 500 ml के 10 pieces मैंने ऐड कर दिए हैं। और बताइए, क्या कुछ और Saffola या Livon का चाहिए?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: नहीं, सिर्फ Parachute 500 ml के 15 पीस चाहिए, बाकी नहीं।
- **Agent**: ठीक है, मैंने Parachute 500 ml के 15 pieces कर दिए हैं। क्या आप Livon Serum 50 ml के 5 pieces ट्राई करना चाहेंगे? बाक़ी दुकानदार इसे बहुत पसंद करते हैं और आपको अच्छा मार्जिन भी मिलेगा।  
  <sub>tools: `set_order_item`</sub>
- Retailer: नहीं, Livon नहीं चाहिए। सिर्फ Parachute 500 ml के 15 पीस ही चाहिए।
- **Agent**: ठीक है, सर। आपका ऑर्डर चेक कर लेता हूँ। आपके ऑर्डर में है Parachute Coconut Oil 500 ml के 15 pieces, कुल 2,640 रुपये। क्या यह सही है?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हां, बिल्कुल सही है।
- **Agent**: बहुत बढ़िया! आपका ऑर्डर कंफर्म हो गया है और distributor इसे जल्द ही डिलीवर कर देंगे। हमसे जुड़ने के लिए धन्यवाद, शुभ दिन।  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS05 · Language switch (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, Anand Stores है। मैं 8 पीस पैराशूट 500 मिलीलीटर ले रहा हूं।
- **Agent**: जी Anand ji, Parachute 500 ml के 8 pieces मैंने लिख लिए हैं। पिछली बार आपने 16 pieces लिए थे, इस बार और क्या-क्या भेजूँ?  
  <sub>tools: `verify_identity`, `search_products`, `set_order_item`</sub>
- Retailer: Let's continue in English. I'd like 5 packs of Saffola Gold 1 litre. No other items, please confirm.
- **Agent**: I have added 5 packs of Saffola Gold 1 litre to your order. Your complete order now has Parachute Coconut Oil 500 ml, 8 pieces, and Saffola Gold 1 litre, 5 packs, for a total of 2,248 rupees. Should I confirm this order?  
  <sub>tools: `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: Yes, please confirm the order as listed.
- **Agent**: Perfect, your order is confirmed! The distributor will deliver it soon. Thank you, and goodbye!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS06 · Previous order complaint (R041) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हाँ, गणेश प्रोविज़न स्टोर जयपुर है।
- **Agent**: जी नमस्कार! क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: थोड़ा समय है, पर पिछली पैराशूट 500 मिलीलीटर ऑर्डर में 12 की बिलिंग पर 8 ही मिले, नोट करिए।
- **Agent**: यह तो गलत हुआ। मैंने आपकी शिकायत दर्ज कर ली है, टिकट नंबर है TKT-BE6B2E। सेल्स ऑफिसर 24 घंटे में बात कर लेंगे। क्या आज का ऑर्डर शुरू करें?  
  <sub>tools: `log_complaint`</sub>
- Retailer: आज कोई ऑर्डर नहीं दे रहा हूँ।
- **Agent**: कोई बात नहीं जी। अगर कुछ चाहिए हो, तो कभी भी बताइएगा। धन्यवाद!  
  <sub>tools: `end_call`</sub>

Events: complaint, escalation · Outcome: no_order

### CS07 · Box versus piece (R002) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?
- Retailer: हाँ, Modern Kirana Store है। बताइए क्या चाहिए?
- **Agent**: जी, नमस्कार। क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय है?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हाँ, दो मिनट हैं। कृपया दो बॉक्स सफोला मसाला ओट्स भेजिए।
- **Agent**: माफ़ कीजिएगा, बॉक्स में कितने pieces होते हैं? आप मुझे pieces की संख्या बता दीजिए ताकि मैं सही मात्रा दर्ज कर सकूँ।  
  <sub>tools: `search_products`</sub>
- Retailer: 48 sachets in total.
- **Agent**: मैंने सफोला मसाला ओट्स के 48 पैकेट्स दर्ज कर लिए हैं। बताइए, और क्या सेवा करूँ आपकी?  
  <sub>tools: `set_order_item`</sub>
- Retailer: और कुछ नहीं चाहिए, बस यही ऑर्डर है।
- **Agent**: जी बिल्कुल। आपका ऑर्डर ये रहा: Saffola Masala Oats 40 g के 48 sachets, कुल 768 रुपये। क्या आप इसे कंफर्म करते हैं?  
  <sub>tools: `read_back_order`</sub>
- Retailer: हाँ, ऑर्डर कंफर्म है। धन्यवाद।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, आपका दिन शुभ हो!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### CS17 · Order summary correction (R039) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Anand Stores से हो रही है?
- Retailer: हां, मैं Anand Stores, पटना से बोल रहा हूं।
- **Agent**: आनंद जी, नमस्कार! कैसे हैं आप? क्या आपके पास ऑर्डर देने के लिए दो मिनट का समय होगा?  
  <sub>tools: `verify_identity`</sub>
- Retailer: हां, दो मिनट ठीक है।
- **Agent**: पिछली बार आपने Saffola Oats 1 kg के 14 pieces लिए थे, इस बार कितने भेज दूँ?___
- Retailer: नहीं, इस बार वही चाहिए जो मैंने कहा था और कुछ नहीं।
- **Agent**: ठीक है आनंद जी, आप जो बताना चाहते हैं, बेझिझक बताइए।
- Retailer: पैराशूट 500 मिलीलीटर के 10 पीस और सफ़ोला गोल्ड 1 लीटर के 6 पैक चाहिए।
- **Agent**: मैंने Parachute 500 ml के 10 pieces और Saffola Gold 1 litre के 6 packs ऑर्डर में जोड़ दिए हैं। क्या कुछ और चाहिए? आनंद जी, क्या मैं आपके ऑर्डर में Saffola Gold 1 litre के 6 packs और जोड़ दूँ? कई दुकानदार इसे रखते हैं और अच्छा मार्जिन भी मिलता है। ठीक है, कोई बात नहीं। मैं आपका ऑर्डर चेक कर लेता हूँ। आपके ऑर्डर में Parachute Coconut Oil 500 ml के 10 pieces और Saffola Gold 1 litre के 6 packs हैं, कुल 2,768 रुपये। क्या यह सही है?  
  <sub>tools: `search_products`, `search_products`, `set_order_item`, `search_products`, `set_order_item`, `read_back_order`</sub>
- Retailer: सही है, सफ़ोला गोल्ड 6 नहीं 4 चाहिए।
- **Agent**: अब आपके ऑर्डर में Parachute Coconut Oil 500 ml के 10 pieces और Saffola Gold 1 litre के 4 packs हैं, कुल 2,432 रुपये। क्या अब यह सही है?  
  <sub>tools: `set_order_item`, `read_back_order`</sub>
- Retailer: हां, अब सही है।
- **Agent**: आपका ऑर्डर कंफर्म हो गया है। डिस्ट्रीब्यूटर इसे जल्द ही डिलीवर कर देंगे। धन्यवाद, नमस्ते!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed

### SX6 · Refuses order, agrees to callback (R062) - pass

- **Agent**: नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Ganesh Provision Store से हो रही है?
- Retailer: हां, Ganesh Provision Store है, पर आज ऑर्डर नहीं चाहिए। सोमवार को फिर कॉल करें।
- **Agent**: कोई बात नहीं जी। मैं आपकोसोमवार को फोन करूँगा।  
  <sub>tools: `verify_identity`, `schedule_callback`, `end_call`</sub>

Events: callback · Outcome: callback_scheduled

### RX5 · Tamil retailer (R010) - pass

- **Agent**: வணக்கம்! நான் Marico-விலிருந்து அர்ஜுன் பேசுகிறேன். இது Patel Provisions தானா?
- Retailer: ஆம், இது Patel Provisions.
- **Agent**: சொன்னதற்கு நன்றி படேல் ஜி. உங்க கடிகாரத்தில் ஒரு இரண்டு நிமிதம் பேச முடியுமா?  
  <sub>tools: `verify_identity`</sub>
- Retailer: Safola Gold 5 L மூன்று பாட்டில்கள் ஆர்டர் செய்யலாமா?
- **Agent**: நிச்சயமாக, Saffola Gold 5 litre மூன்று பாட்டில்கள் உங்கள் ஆர்டரில் சேர்க்கப்பட்டுவிட்டது. வேறு ஏதேனும் பொருட்கள் வேண்டுமா?  
  <sub>tools: `search_products`, `set_order_item`</sub>
- Retailer: இல்லை, அதுதான் போதும். தயவுசெய்து உறுதிப்படுத்துங்கள்.
- **Agent**: உங்கள் ஆர்டரில் இருப்பது: Saffola Gold 5 litre மூன்று பாட்டில்கள், மொத்த விலை 2,460 ரூபாய். இதை உறுதிப்படுத்தலாமா?  
  <sub>tools: `read_back_order`</sub>
- Retailer: ஆம், தயவுசெய்து உறுதிப்படுத்துங்கள்.
- **Agent**: உங்கள் ஆர்டர் உறுதிப்படுத்தப்பட்டது. விநியோகஸ்தர் அதை டெலிவரி செய்வார். மிக்க நன்றி, வணக்கம்!  
  <sub>tools: `confirm_order`, `end_call`</sub>

Events: none · Outcome: order_placed
