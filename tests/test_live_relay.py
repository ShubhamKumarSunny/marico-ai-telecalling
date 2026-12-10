"""Voice relay guard rails, driven by a scripted stand-in for the Gemini Live session (no network, no model)."""
import asyncio
import json
from types import SimpleNamespace as NS

import pytest

from app import live
from app import session as session_mod
from app.data import get_store
from app.session import CallSession
from app.tools import UNRECORDED_ADD_CHECK, run_tool, unrecorded_add


@pytest.fixture(autouse=True)
def _tmp_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(session_mod, "OUTPUT_DIR", tmp_path)


def said(text, done=False):
    return NS(tool_call=None, server_content=NS(
        input_transcription=None, output_transcription=NS(text=text),
        model_turn=NS(parts=[NS(inline_data=NS(data=b"\0\0" * 240))]),
        interrupted=None, generation_complete=None, turn_complete=done or None))


def heard(text):
    return NS(tool_call=None, server_content=NS(input_transcription=NS(text=text), output_transcription=None,
                                                 model_turn=None, interrupted=None, generation_complete=None,
                                                 turn_complete=None))


def tool(name, **args):
    return NS(tool_call=NS(function_calls=[NS(id="t1", name=name, args=args)]), server_content=None)


class FakeSession:
    def __init__(self, script):
        self.script, self.sent, self.done = script, [], asyncio.Event()

    async def send_realtime_input(self, **kw):
        self.sent.append(kw)

    async def send_tool_response(self, **kw):
        pass

    async def receive(self):
        if self.done.is_set():
            await asyncio.sleep(3600)
        for m in self.script:
            yield m
            await asyncio.sleep(0)
        self.done.set()


class FakeWS:
    def __init__(self, sess):
        self.sess, self.out = sess, []

    async def accept(self):
        pass

    async def receive(self):
        await self.sess.done.wait()
        await asyncio.sleep(0.05)
        return {"type": "websocket.disconnect"}

    async def send_text(self, t):
        self.out.append(json.loads(t))

    async def send_bytes(self, b):
        self.out.append({"type": "audio"})

    async def close(self):
        pass


def run_relay(monkeypatch, s, script):
    sess = FakeSession(script)

    class Conn:
        async def __aenter__(self):
            return sess

        async def __aexit__(self, *a):
            return False

    client = NS(aio=NS(live=NS(connect=lambda **kw: Conn())))
    monkeypatch.setattr(live, "live_client", lambda: client)
    ws = FakeWS(sess)
    asyncio.run(live.relay(ws, s, lambda: {}))
    return sess, ws


def test_claim_without_order_line_gets_corrected(monkeypatch):
    """CS05 regression: the model said 'noted five packs' after only searching; code catches it."""
    s = CallSession(get_store(), "R039")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    sess, _ = run_relay(monkeypatch, s, [
        heard("I also need five packs of Saffola Gold 1 litre."),
        tool("search_products", query="Saffola Gold 1 litre"),
        said("Sure, I have noted five packs of Saffola Gold 1 litre. "),
        said("What else can I add?", done=True),
    ])
    assert any(m.get("text") == UNRECORDED_ADD_CHECK for m in sess.sent)
    assert any(c["action"] == "guard" for c in s.changes)


def test_real_add_is_not_second_guessed(monkeypatch):
    s = CallSession(get_store(), "R039")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    sess, _ = run_relay(monkeypatch, s, [
        heard("पैराशूट 500 का आठ पीस भेजो"),
        tool("set_order_item", sku_id="P001", quantity=8, unit="pieces"),
        said("जी, Parachute 500 ml के 8 pieces मैंने नोट कर लिए हैं। और क्या चाहिए?", done=True),
    ])
    assert s.lines["P001"].quantity_units == 8
    assert not any(m.get("text") == UNRECORDED_ADD_CHECK for m in sess.sent)


def test_repeated_generation_is_dropped(monkeypatch):
    """Gemini Live sometimes speaks its last reply twice with no new input; the repeat must not reach the phone."""
    s = CallSession(get_store(), "R039")
    line = "जी Anand ji, नमस्कार! और बताइए, दुकान के लिए और क्या-क्या सामान चाहिए?"
    _, ws = run_relay(monkeypatch, s, [
        heard("हाँ, Anand Stores बोल रहा हूँ।"),
        said(line, done=True),
        said("जी Anand ji, "), said("नमस्कार! और बताइए,"), said(" दुकान के लिए और"), said(" क्या-क्या सामान चाहिए?", done=True),
    ])
    agent = [t["text"] for t in s.transcript if t["role"] == "agent"]
    assert agent == [line]
    assert any(m["type"] == "flush_audio" for m in ws.out)
    assert any(c["action"] == "guard" and "repeated" in c["reason"] for c in s.changes)


def test_offer_is_not_a_claim():
    assert not unrecorded_add("क्या मैं 6 पीस ऐड कर दूँ?", [])
    assert not unrecorded_add("Shall I add six pieces of Parachute 200 ml?", [])
    assert unrecorded_add("ठीक है, 5 पैक नोट कर लिया।", [{"tool": "search_products", "result": {}}])
    assert not unrecorded_add("आपकी शिकायत नोट कर ली है", [{"tool": "log_complaint", "result": {}}])


def _audio_after_tools(ws):
    i = next(k for k, m in enumerate(ws.out) if m["type"] == "tools")
    return sum(m["type"] == "audio" for m in ws.out[i:])


def test_add_said_again_after_the_tool_is_dropped(monkeypatch):
    """Seen in a voice test: "I have added five packs…", then set_order_item, then "I have successfully added five
    packs…" again. The second one must not reach the phone."""
    s = CallSession(get_store(), "R039")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    pre = "Sure, I have added five packs of Saffola Gold 1 litre to your order. What else can I get for you?"
    _, ws = run_relay(monkeypatch, s, [
        heard("Add five packs of Saffola Gold 1 litre."),
        said(pre),
        tool("set_order_item", sku_id="P006", quantity=5, unit="packs"),
        said("I have successfully added five packs "), said("of Saffola Gold 1 litre.", done=True),
    ])
    assert s.lines["P006"].quantity_units == 5
    assert [t["text"] for t in s.transcript if t["role"] == "agent"] == [pre]
    assert _audio_after_tools(ws) == 0
    assert any(c["action"] == "guard" and "before the tool call" in c["reason"] for c in s.changes)


def test_new_words_after_the_tool_are_played(monkeypatch):
    s = CallSession(get_store(), "R039")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    _, ws = run_relay(monkeypatch, s, [
        heard("पैराशूट 500 का आठ पीस भेजो"),
        said("जी, Parachute 500 ml के 8 pieces जोड़ दिए हैं। "),
        tool("set_order_item", sku_id="P001", quantity=8, unit="pieces"),
        said("Saffola Gold भी देख लें इस बार?", done=True),
    ])
    agent = [t["text"] for t in s.transcript if t["role"] == "agent"]
    assert len(agent) == 1 and "Saffola Gold भी" in agent[0]
    assert _audio_after_tools(ws) == 1


def test_correction_after_a_refused_add_is_played(monkeypatch):
    """Said "added 20" but only 11 are in stock: the correction that follows must be heard."""
    s = CallSession(get_store(), "R023")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    _, ws = run_relay(monkeypatch, s, [
        heard("Parachute 500 ml के 20 पीस भेज दो।"),
        said("ठीक है, Parachute 500 ml के 20 पीस जोड़ दिए। "),
        tool("set_order_item", sku_id="P001", quantity=20, unit="pieces"),
        said("माफ़ कीजिए, Parachute 500 ml के 20 पीस जोड़ नहीं पाए, सिर्फ 11 पीस हैं। 11 भेज दूँ?", done=True),
    ])
    assert "P001" not in s.lines
    assert _audio_after_tools(ws) == 1


def test_tool_called_mid_sentence_is_not_held(monkeypatch):
    """The model often calls end_call or log_complaint while still talking; that speech streams straight through."""
    s = CallSession(get_store(), "R039")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    _, ws = run_relay(monkeypatch, s, [
        heard("Yes, that is all."),
        said("Thank you, Anand ji. The distributor "),
        tool("end_call", outcome="no_order", summary="nothing today"),
        said("will call again next week. Goodbye!", done=True),
    ])
    assert _audio_after_tools(ws) == 1
    assert "Goodbye" in s.transcript[-1]["text"]


def _tool_errors(s, name):
    return [t["result"].get("error", "") for m in s.transcript for t in m.get("tools", []) if t["tool"] == name]


def test_confirm_in_the_same_breath_as_the_read_back_is_refused(monkeypatch):
    """CS05 voice run: read-back, "Shall I confirm?", confirm_order, all before the retailer said a word."""
    s = CallSession(get_store(), "R039")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 8, "unit": "pieces"})
    run_relay(monkeypatch, s, [
        heard("हाँ, बस इतना ही।"),
        tool("read_back_order"),
        said("Parachute 500 ml के 8 पीस. Shall I confirm this order? "),
        tool("confirm_order", retailer_words="Shall I confirm this order?"),
        said("Your order has been confirmed.", done=True),
    ])
    assert s.order_status != "confirmed"
    assert any("NO_ANSWER_YET" in e for e in _tool_errors(s, "confirm_order"))


def test_confirm_after_the_retailers_yes_goes_through(monkeypatch):
    s = CallSession(get_store(), "R039")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 8, "unit": "pieces"})
    run_relay(monkeypatch, s, [
        heard("हाँ, बस इतना ही।"),
        tool("read_back_order"),
        said("Parachute 500 ml के 8 पीस, कुल 1,376 रुपये। Confirm कर दूँ?", done=True),
        heard("हाँ जी, confirm कर दो।"),
        tool("confirm_order", retailer_words="haan"),
        said("आपका ऑर्डर confirm हो गया।", done=True),
    ])
    assert s.order_status == "confirmed"
    assert s.order_record["confirmation_evidence"]["retailer_words"] == "हाँ जी, confirm कर दो।"


def test_said_confirmed_when_it_was_not_gets_corrected(monkeypatch):
    """PD01, 8 Dec: confirm_order was refused (never read back) and the agent still said 'order confirmed'."""
    from app.tools import UNCONFIRMED_CHECK
    s = CallSession(get_store(), "R023")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    run_tool(s, "set_order_item", {"sku_id": "P002", "quantity": 10, "unit": "pieces"})
    sess, _ = run_relay(monkeypatch, s, [
        heard("हां, ऑर्डर पक्का है।"),
        tool("confirm_order", retailer_words="हां, ऑर्डर पक्का है।"),
        said("आपका ऑर्डर कंफर्म हो गया है! धन्यवाद।", done=True),
    ])
    assert s.order_status != "confirmed" and not s.order_record
    assert any(m.get("text") == UNCONFIRMED_CHECK for m in sess.sent)


def test_tool_call_written_as_text_gets_corrected(monkeypatch):
    """PD01, 8 Dec: '<call:read_back_order/>' came out in the speech; the read-back never ran."""
    s = CallSession(get_store(), "R023")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    sess, _ = run_relay(monkeypatch, s, [
        heard("1 लीटर के 10 पैक भेज दें।"),
        tool("set_order_item", sku_id="P006", quantity=10, unit="pieces"),
        said("मैंने Saffola Gold 1 litre के 10 पैक लगा दिए हैं।<call:read_back_order/>", done=True),
    ])
    assert any("read_back_order into your speech" in (m.get("text") or "") for m in sess.sent)
    assert not any("<call" in t["text"] for t in s.transcript)


def test_a_refused_item_called_added_gets_corrected(monkeypatch):
    """RX4, 8 Dec: two items in one breath; the second was sent as '10 millilitres' and refused, both called added."""
    s = CallSession(get_store(), "R027")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    sess, _ = run_relay(monkeypatch, s, [
        heard("Saffola Gold 1 litre के 5 और Parachute 200 ml के 10 भेज दो"),
        tool("set_order_item", sku_id="P006", quantity=5, unit="litre"),
        tool("set_order_item", sku_id="P002", quantity=10, unit="millilitres"),
        said("Saffola Gold के 5 और Parachute 200 ml के 10 मैंने लिख लिए हैं।", done=True),
    ])
    assert "P006" in s.lines and "P002" not in s.lines
    assert any("Parachute Coconut Oil 200 ml did NOT go into the order" in (m.get("text") or "") for m in sess.sent)


def test_what_the_new_checks_must_not_flag():
    from app.catalog import to_units
    from app.tools import dropped_items, leaked_calls, strip_leaked_calls, unconfirmed_claim
    st = get_store()
    s = CallSession(st, "R023")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    assert not unconfirmed_claim("आपका ऑर्डर कंफर्म हो गया है!", s)                    # nothing in the order
    run_tool(s, "set_order_item", {"sku_id": "P002", "quantity": 10, "unit": "pieces"})
    assert unconfirmed_claim("आपका ऑर्डर कंफर्म हो गया है!", s)
    assert unconfirmed_claim("Your order is confirmed.", s)
    assert not unconfirmed_claim("क्या मैं ऑर्डर कंफर्म कर दूँ?", s)                   # a question
    assert not unconfirmed_claim("आपका callback 5 बजे का पक्का हो गया है।", s)         # not about the order
    assert leaked_calls("ठीक है <call:end_call{outcome:order_placed}> नमस्ते") == ["end_call"]
    assert leaked_calls("<call:not_a_tool/>") == [] and strip_leaked_calls("a<call:read_back_order/>b") == "ab"
    assert strip_leaked_calls("ग़लत नंबर लग गया। ❌") == "ग़लत नंबर लग गया। " and strip_leaked_calls("₹880, हाँ") == "₹880, हाँ"
    stock = [{"tool": "set_order_item", "args": {"sku_id": "P001"}, "result": {"error": "STOCK_LIMIT: only 11"}}]
    assert dropped_items("200 ml के 10 लिख लिए हैं, 500 ml के 11 ही हैं", stock, s) == []   # told the retailer
    p002, p001 = st.products["P002"], st.products["P001"]
    assert to_units(p002, 10, "millilitres").error.startswith("UNIT_IS_PACK_SIZE")
    assert to_units(p001, 1000, "ml").units == 2 and to_units(st.products["P006"], 5, "litre").units == 5


def test_said_the_sales_team_has_it_when_nothing_was_recorded_gets_corrected(monkeypatch):
    """CS08 voice run, 9 Dec: "मैंने आपकी रिक्वेस्ट सेल्स टीम को भेज दी है" with no log_note, so no one would see it."""
    s = CallSession(get_store(), "R003")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    sess, _ = run_relay(monkeypatch, s, [
        heard("क्या 5% छूट मिल सकती है?"),
        said("छूट देना मेरे अधिकार में नहीं है। मैंने आपकी रिक्वेस्ट सेल्स टीम को भेज दी है।", done=True),
    ])
    assert any("nothing was recorded" in (m.get("text") or "") for m in sess.sent)
    assert s.changes[-1]["action"] == "guard"


def test_a_recorded_handoff_is_not_flagged():
    from app.tools import unlogged_handoff
    s = CallSession(get_store(), "R003")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    line = "मैंने आपकी रिक्वेस्ट सेल्स टीम को भेज दी है।"
    assert unlogged_handoff(line, [], s)
    note = {"tool": "log_note", "args": {}, "result": {"ok": True}}
    assert not unlogged_handoff(line, [note], s)                                         # recorded in that turn
    assert not unlogged_handoff("हमारे sales officer आपसे 24 घंटे में बात कर लेंगे।", [], s)  # not a hand-off claim
    run_tool(s, "log_note", {"kind": "discount_request", "details": "5% off"})
    assert not unlogged_handoff(line, [], s)                                             # recorded earlier


def test_a_read_back_spoken_without_the_tool_gets_corrected(monkeypatch):
    """UP2 voice run, 9 Dec: the order and total read aloud with no read_back_order, so the yes could not confirm."""
    s = CallSession(get_store(), "R047")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 6, "unit": "pieces"})
    sess, _ = run_relay(monkeypatch, s, [
        heard("नहीं, बस वही 6 पीस चाहिए।"),
        said("आपके ऑर्डर में Parachute 500 ml के 6 पीस हैं। कुल बिल हुआ 1,056 रुपये। क्या मैं इसे कंफर्म कर दूँ?", done=True),
    ])
    assert any("without calling read_back_order" in (m.get("text") or "") for m in sess.sent)


def test_what_the_read_back_check_must_not_flag():
    from app.tools import spoken_readback
    s = CallSession(get_store(), "R047")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    line = "कुल बिल हुआ 1,056 रुपये। क्या मैं इसे कंफर्म कर दूँ?"
    assert not spoken_readback(line, [], s)                                  # nothing in the order yet
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 6, "unit": "pieces"})
    assert spoken_readback(line, [], s) and spoken_readback("total 1056 rupees", [], s)
    assert not spoken_readback("कुल 11,056 रुपये", [], s)                    # another number
    assert not spoken_readback("Parachute 500 ml के 6 pieces ऐड कर दिए हैं।", [], s)   # no total said
    rb = {"tool": "read_back_order", "args": {}, "result": {"ok": True}}
    assert not spoken_readback(line, [rb], s)                                # read back in that turn
    run_tool(s, "read_back_order", {})
    assert not spoken_readback(line, [], s)                                  # this version was read back
