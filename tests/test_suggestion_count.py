"""The scenario harness's pushiness check (tests/scenarios.py: suggestion_turns), on lines taken from real test calls.
It fails a card whose agent suggests more products than the prompt allows, so it must not count what is not a pitch."""
from tests.scenarios import suggestion_turns


def call(*turns: str) -> list[dict]:
    """Alternate agent / retailer turns, starting with the agent's opening line."""
    return [{"role": "agent" if i % 2 == 0 else "retailer", "text": t} for i, t in enumerate(turns)]


OPEN = "नमस्ते! मैं Marico से अर्जुन बोल रहा हूँ। क्या मेरी बात Modern Kirana Store से हो रही है?"


def test_pitch_after_pitch_is_counted():
    # MEM1, 8 Dec: four products pitched to a retailer who kept saying "only this"
    t = call(OPEN, "हाँ, दो मिनट ठीक है।",
             "बताइए, इस बार दुकान में किस चीज़ की कमी है? Saffola Peanut Butter 340 g भेज दूँ?",
             "नहीं, हमें पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 पीस चाहिए।",
             "Parachute Advansed Aloe Vera 200 ml के 10 pieces मैंने ऐड कर दिए हैं। और बताइए, क्या ले लूँ?",
             "हाँ, वही ठीक है।",
             "ठीक है। Saffola Active 1 litre के 5 pieces भेज दूँ?",
             "नहीं, सिर्फ पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 पीस ही चाहिए।",
             "ठीक है, मैंने समझ लिया।क्या मैं Saffola गोल्ड 1 litre के 5 pieces भेज दूँ? काफी अच्छे मार्जिन पर है।",
             "नहीं, सिर्फ पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 पीस ही चाहिए।",
             "कोई बात नहीं। क्या आप Livon Serum 50 ml ट्राई करना चाहेंगे?",
             "नहीं, बस पैराशूट एडवांस्ड एलोवेरा 200 मिलीलीटर के 10 पीस ही चाहिए।",
             "आपके ऑर्डर में हैं Parachute Advansed Aloe Vera 200 ml के 10 pieces, कुल 1000 रुपये। कन्फर्म कर दूँ?")
    assert len(suggestion_turns(t, {"P005"})) == 4


def test_the_same_product_asked_again_is_counted():
    t = call(OPEN, "हाँ जी।",
             "पिछली बार आपने Saffola Oats 1 kg के 7 pieces लिए थे, इस बार कितने भेज दूँ?",
             "नहीं, Parachute 500 ml के 10 दे दो।",
             "Parachute Coconut Oil 500 ml के 10 pieces जोड़ दिए हैं जी। और बताइए, Saffola Oats 1 kg के कितने भेज दूँ?")
    assert len(suggestion_turns(t, {"P001"})) == 2


def test_not_pitches():
    t = call(OPEN, "हाँ, Parachute 200 ml के 14 भेज दो।",
             # which one, about a brand the retailer named
             "Parachute 200 ml में कौन सा वाला चाहिए—नॉर्मल नारियल तेल, जैस्मीन या एलोवेरा?",
             "नॉर्मल वाला। और Saffola Gold है क्या?",
             # a product the retailer asked about first
             "जी, Saffola Gold 1 litre के 40 pieces हैं। कितने भेज दूँ?",
             "नहीं, रहने दो।",
             # taking a no gracefully, without asking again
             "ठीक है जी, Saffola Gold रहने देते हैं।",
             "ठीक है।",
             # the read-back, and what the shop ordered earlier today
             "आज जो Saffola Oats और Nihar का order दिया था, वो रास्ते में है। आपके ऑर्डर में Parachute Coconut Oil 200 ml के 14 pieces हैं।")
    assert suggestion_turns(t, {"P002", "P010", "P018"}) == []


def test_a_suggestion_taken_is_not_counted():
    t = call(OPEN, "हाँ जी।",
             "और कुछ चाहिए? वैसे बहुत सी दुकानें Livon Serum 50 ml रखती हैं, 5 pieces ट्राई करेंगे?",
             "हाँ, भेज दो।")
    assert suggestion_turns(t, {"P013"}) == []
    assert len(suggestion_turns(t, set())) == 1
