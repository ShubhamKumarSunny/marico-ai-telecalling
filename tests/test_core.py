"""Deterministic guard-rail tests: no LLM involved. Each test names the Call_Scenario it protects."""
import pytest

from app import session as session_mod
from app.catalog import search_products, to_units
from app.data import get_store
from app.planner import build_brief, build_queue, salutation
from app.session import CallSession
from app.tools import run_tool

R = "R002"  # Modern Kirana Store, Lucknow, Hindi, distributor D001


@pytest.fixture(autouse=True)
def _tmp_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(session_mod, "OUTPUT_DIR", tmp_path)


@pytest.fixture
def store():
    return get_store()


def verified(store, rid=R):
    s = CallSession(store, rid)
    assert run_tool(s, "verify_identity", {"is_correct_person": True})["verified"]
    return s


def test_data_as_of_date_is_snapshot(store):
    assert store.as_of.isoformat() == "2026-11-20" and store.as_of_consistent


def test_dnc_retailers_never_queued(store):
    q = {e.retailer_id: e for e in build_queue(store)}
    for rid in ("R001", "R025", "R082"):
        assert q[rid].action == "skip"
    assert sum(e.action == "call" for e in q.values()) == 97


def confirm_with(s, words):
    """The retailer answers the read-back with `words`; then the model calls confirm_order."""
    s.hear(words + " ")
    return run_tool(s, "confirm_order", {"retailer_words": words})


def test_cs01_happy_path_structured_order(store):
    s = verified(store)
    assert "error" not in run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 15, "unit": "pieces"})
    assert "error" not in run_tool(s, "read_back_order", {})
    res = confirm_with(s, "haan confirm kar dijiye")
    assert res["ok"]
    rec = s.order_record
    assert rec["retailer_id"] == R and rec["distributor_id"] == "D001"
    assert rec["lines"][0]["sku_id"] == "P001" and rec["lines"][0]["quantity_units"] == 15
    assert rec["order_value_inr"] == 15 * 176          # billing price, not MRP
    assert rec["confirmation_status"] == "CONFIRMED"


def test_cs03_out_of_stock_sku_cannot_be_added(store):
    s = verified(store)
    res = run_tool(s, "set_order_item", {"sku_id": "P012", "quantity": 2, "unit": "pieces"})  # D001 P012 = 0
    assert "OUT_OF_STOCK" in res["error"]
    alts = run_tool(s, "check_stock", {"sku_id": "P012"})["alternatives_in_stock"]
    assert len(alts) == 1 and alts[0]["sku_id"] == "P013"   # Livon Serum 50 ml: same product, other pack
    assert s.lines == {}


def test_cs04_quantity_change_keeps_latest_only(store):
    s = verified(store)
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 10, "unit": "pieces"})
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 15, "unit": "pieces"})
    run_tool(s, "read_back_order", {})
    confirm_with(s, "haan")
    assert s.order_record["lines"][0]["quantity_units"] == 15
    assert [c["to"] for c in s.order_record["change_log"]] == [10, 15]


def test_cs07_boxes_are_not_converted(store):
    s = verified(store)
    res = run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 2, "unit": "boxes"})
    assert "UNIT_CONVERSION_UNKNOWN" in res["error"] and not s.lines


def test_cs12_small_bottle_is_ambiguous(store):
    m = search_products(store, "Parachute small bottle")
    assert m.status == "ambiguous" and {p.sku_id for p in m.candidates} == {"P002", "P004", "P005"}


def test_saffola_gold_10_litres_is_ambiguous_between_packs(store):
    m = search_products(store, "Saffola Gold 10 litre")
    assert m.status == "ambiguous" and {p.sku_id for p in m.candidates} == {"P006", "P007"}
    assert to_units(store.products["P006"], 10, "litre").units == 10
    assert to_units(store.products["P007"], 10, "litre").units == 2


def test_cs13_quantity_above_stock_refused(store):
    s = verified(store)
    res = run_tool(s, "set_order_item", {"sku_id": "P007", "quantity": 10, "unit": "pieces"})  # D001 P007 = 7
    assert "STOCK_LIMIT" in res["error"] and "only 7" in res["error"]
    assert "error" not in run_tool(s, "set_order_item", {"sku_id": "P007", "quantity": 7, "unit": "pieces"})


def test_cs15_wrong_person_gets_nothing(store):
    s = CallSession(store, R)
    res = run_tool(s, "verify_identity", {"is_correct_person": False, "note": "not this shop"})
    assert res["verified"] is False and "brief" not in res
    assert "IDENTITY_NOT_VERIFIED" in run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 1, "unit": "pieces"})["error"]
    found = run_tool(s, "search_products", {"query": "Parachute 500 ml"})
    assert all("retailer_last_qty" not in c for c in found["candidates"])


def test_cs16_do_not_call_recorded(store):
    s = verified(store, "R003")
    run_tool(s, "record_do_not_call", {"reason": "asked not to be called"})
    assert any(e.type == "do_not_call" for e in s.events) and store.retailer("R003").do_not_call
    store.retailer("R003").do_not_call = False   # restore shared store


def test_cs17_confirm_requires_readback_of_latest_version(store):
    s = verified(store)
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 12, "unit": "pieces"})
    assert "READ_BACK_REQUIRED" in run_tool(s, "confirm_order", {"retailer_words": "haan"})["error"]
    run_tool(s, "read_back_order", {})
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 10, "unit": "pieces"})   # correction
    assert "READ_BACK_REQUIRED" in run_tool(s, "confirm_order", {"retailer_words": "haan"})["error"]
    run_tool(s, "read_back_order", {})
    assert confirm_with(s, "haan sahi hai")["ok"]
    assert s.order_record["lines"][0]["quantity_units"] == 10


def test_order_cannot_end_as_placed_without_confirmation(store):
    s = verified(store)
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 5, "unit": "pieces"})
    assert "ORDER_NOT_CONFIRMED" in run_tool(s, "end_call", {"outcome": "order_placed", "summary": "x"})["error"]
    assert "ORDER_OPEN" in run_tool(s, "end_call", {"outcome": "no_order", "summary": "declined"})["error"]
    assert run_tool(s, "end_call", {"outcome": "no_order", "summary": "declined"})["ok"]   # asked once; a no stands
    assert s.order_status == "abandoned" and s.order_record is None


def test_an_open_order_is_offered_once_before_the_call_ends(store):
    """CS08 text run, 9 Dec: on a second discount push the model escalated and hung up over 10 Parachute."""
    s = verified(store)
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 10, "unit": "pieces"})
    r = run_tool(s, "end_call", {"outcome": "escalated", "summary": "Insists on 5% discount."})
    assert not r["ok"] and "ORDER_OPEN" in r["error"] and "Parachute" in r["error"] and not s.ended
    assert s.changes[-1]["action"] == "guard"
    run_tool(s, "read_back_order", {})
    s.hear("haan theek hai ")
    assert run_tool(s, "confirm_order", {"retailer_words": "haan theek hai"})["ok"]
    assert run_tool(s, "end_call", {"outcome": "order_placed", "summary": "Normal price."})["ok"]


def test_ending_is_not_held_up_when_there_is_nothing_to_offer(store):
    for outcome in ("callback_scheduled", "wrong_person", "do_not_call"):      # never held up
        s = verified(store)
        run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 5, "unit": "pieces"})
        assert run_tool(s, "end_call", {"outcome": outcome, "summary": "x"})["ok"]
    s = verified(store)                                                       # empty cart
    assert run_tool(s, "end_call", {"outcome": "escalated", "summary": "Wants a person."})["ok"]
    s = verified(store)                                                       # a dropped line, ended by the relay
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 5, "unit": "pieces"})
    s.end_call("no_order", "Call disconnected.")
    assert s.ended and s.order_status == "abandoned"


def test_cs02_callback_after_5pm(store):
    from datetime import datetime
    s = CallSession(store, R, clock=datetime(2026, 11, 20, 11, 0))
    res = run_tool(s, "schedule_callback", {"day": "today", "time": "17:00", "reason": "busy"})
    assert res["callback"]["scheduled_for"] == "2026-11-20T17:00"


def test_cs06_complaint_creates_ticket_and_escalation(store):
    s = verified(store)
    res = run_tool(s, "log_complaint", {"issue": "wrong quantity delivered", "details": "got 8 not 12",
                                        "related_to_previous_order": True})
    assert res["ticket_id"].startswith("TKT-")
    assert {e.type for e in s.events} >= {"complaint", "escalation"}


def test_recommendations_respect_stock_and_history(store):
    for rid in list(store.retailers)[:40]:
        b = build_brief(store, rid)
        for x in b.core + b.also_due:
            assert 0 < x.suggested_qty <= x.stock_available
        if b.cross_sell:
            assert b.cross_sell.sku_id not in store.history_for(rid)
            assert b.cross_sell.suggested_qty <= b.cross_sell.stock_available


def test_salutation_avoids_deity_names(store):
    names = {r.name: salutation(r) for r in store.retailers.values()}
    assert names["Sharma Traders"] == "Sharma ji"
    assert names["Ganesh Kirana Store"] is None and names["Friends Provisions"] is None


def test_selling_unit_and_sized_pack_phrases_are_pieces():
    from app.catalog import to_units
    st = get_store()
    gold1 = st.products["P006"]                       # selling unit "1-litre pack"
    for unit in ("1-litre pack", "1-litre packs", "1 litre pack", "1l packs", "packs"):
        r = to_units(gold1, 4, unit)
        assert r.ok and r.units == 4, unit
    r = to_units(gold1, 4, "5 litre pack")            # a different pack size is a question, not a guess
    assert not r.ok and "does not match" in r.error


def test_interrupted_readback_blocks_confirmation(tmp_path):
    s = CallSession(get_store(), "R039", mode="test")
    s.verify_identity(True, "test")
    s.set_item("P001", 10, "pieces")
    s.read_back()
    s.invalidate_readback("retailer interrupted the read-back")
    with pytest.raises(session_mod.ToolError, match="READ_BACK_REQUIRED"):
        s.confirm("haan")
    s.read_back()
    s.hear("haan ")
    assert s.confirm("haan")["ok"]


def test_callback_day_is_worked_out_from_the_call_date(store):
    """SX6: 'call me next week, Monday' on Friday 20 Nov 2026 is Monday 23 Nov, not a date from the real calendar."""
    from datetime import datetime
    s = CallSession(store, "R062", clock=datetime(2026, 11, 20, 12, 30))
    for said in ("next week Monday", "सोमवार", "agle hafte somvar"):
        r = run_tool(s, "schedule_callback", {"day": said, "reason": "no order today"})
        assert r["callback"]["scheduled_for"].startswith("2026-11-23"), (said, r)
    assert run_tool(s, "schedule_callback", {"day": "kal", "time": "17:00", "reason": "busy"})["callback"][
        "scheduled_for"] == "2026-11-21T17:00"
    past = run_tool(s, "schedule_callback", {"day": "2026-11-01", "reason": "x"})
    assert past["ok"] is False and "DATE_OUT_OF_RANGE" in past["error"]


def test_next_week_weekday_is_never_this_week():
    from datetime import date
    from app.session import resolve_day
    monday = date(2026, 11, 23)
    assert resolve_day("agle hafte budhvar", monday) == date(2026, 12, 2)
    assert resolve_day("Wednesday", monday) == date(2026, 11, 25)
    assert resolve_day("next week", monday) == date(2026, 11, 30)


def test_record_times_run_on_the_call_date(store):
    """order_date is the data date (20 Nov); confirmed_at and event times must not jump to the real calendar."""
    from datetime import datetime
    s = CallSession(store, "R023", clock=datetime(2026, 11, 20, 12, 30))
    run_tool(s, "verify_identity", {"is_correct_person": True})
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 5, "unit": "pieces"})
    run_tool(s, "read_back_order", {})
    assert confirm_with(s, "haan confirm")["ok"]
    o = s.order_record
    assert o["order_date"] == "2026-11-20"
    assert o["confirmation_evidence"]["confirmed_at"].startswith("2026-11-20T12:3")
    assert all(e.at.startswith("2026-11-20") for e in s.events)
    assert s.record()["started_at"] == "2026-11-20T12:30:00"


def test_confirmation_needs_a_clear_yes(store):
    """A 'thank you' after the read-back is not a yes (a Tamil test call confirmed on "நன்றி")."""
    from app.session import is_clear_yes
    for yes in ("हाँ जी, बिल्कुल पक्का कर दो।", "Yes, please confirm the order.", "धन्यवाद अर्जुन, सही है।",
                "சரிங்க, கன்ஃபார்ம் பண்ணுங்க", "అవునండి", "হ্যাঁ, ঠিক আছে", "होय, बरोबर आहे", "हाँ, कोई बदलाव नहीं"):
        assert is_clear_yes(yes), yes
    for yes in ("भेज दो", "Go ahead", "அனுப்புங்க", "ஆம், உறுதியாக இருக்கிறது.", "ஆம், தயவுசெய்து உறுதிப்படுத்துங்கள்.",
                "Yes, nothing else.", "ஆமா, வேற எதுவும் வேண்டாம்"):
        assert is_clear_yes(yes), yes
    # the "don't" comes after the verb: an action word first is not a yes (RX5 voice run found the missing "ஆம்")
    for not_yes in ("कन्फर्म मत करो", "भेज मत देना", "confirm नहीं करना", "Confirm nahi karna abhi", "जी नहीं",
                    "கன்ஃபார்ம் பண்ணாதீங்க", "அனுப்ப வேண்டாம்", "पाठवू नका", "ಕಳಿಸಬೇಡಿ"):
        assert not is_clear_yes(not_yes), not_yes
    for not_yes in ("நன்றி", "धन्यवाद", "Thank you", "नहीं, रुको", "No, wait", "नहीं, कन्फर्म मत करो", "",
                    "मत भेजो", "Don't send it", "Parachute 10 कर दो"):
        assert not is_clear_yes(not_yes), not_yes
    s = CallSession(store, "R023")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 5, "unit": "pieces"})
    run_tool(s, "read_back_order", {})
    r = confirm_with(s, "நன்றி")
    assert r["ok"] is False and "NOT_A_CLEAR_YES" in r["error"] and s.order_status != "confirmed"
    assert confirm_with(s, "ஆமாம், சரி")["ok"]


def test_call_opens_in_the_retailers_language(store):
    """Every preferred language in the data has an opening line in its own script (half the callable retailers
    prefer a language other than Hindi)."""
    from app.prompts import OPENING, opening_line, system_prompt
    langs = {r.language for r in store.retailers.values()}
    assert langs <= set(OPENING), langs - set(OPENING)
    tamil = CallSession(store, "R010")                       # Patel Provisions, Chennai
    assert opening_line(tamil).startswith("வணக்கம்") and "Patel Provisions" in opening_line(tamil)
    assert "Speak Tamil" in system_prompt(tamil) and "switch to that" in system_prompt(tamil)


def test_confirm_judges_the_retailers_words_not_the_models(store):
    """CS05 voice run: the model read back, asked "Shall I confirm this order?" and confirmed in the same breath,
    passing its own question as the retailer's words. Code judges what the retailer said after the read-back."""
    s = verified(store)
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 8, "unit": "pieces"})
    s.hear("ठीक है, बस इतना ही। ")                  # said before the read-back: not an answer to it
    run_tool(s, "read_back_order", {})
    r = run_tool(s, "confirm_order", {"retailer_words": "Shall I confirm this order?"})
    assert r["ok"] is False and "NO_ANSWER_YET" in r["error"] and s.order_status != "confirmed"
    s.hear("नहीं रुको, ")
    assert "NOT_A_CLEAR_YES" in run_tool(s, "confirm_order", {"retailer_words": "haan"})["error"]
    s.hear("हाँ जी, confirm कर दो। ")                # a fresh answer is judged on its own
    assert run_tool(s, "confirm_order", {"retailer_words": "yes"})["ok"]
    assert s.order_record["confirmation_evidence"]["retailer_words"] == "हाँ जी, confirm कर दो।"


def test_each_answer_after_the_read_back_is_judged_on_its_own(store):
    """CS17 voice run: "नहीं, बस वही चार पैक" (to "anything else?") and then "हाँ, पक्का कर दो" were judged together,
    so the "no" spoiled the yes. Only the retailer's latest answer counts."""
    s = verified(store)
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 4, "unit": "pieces"})
    run_tool(s, "read_back_order", {})
    s.log("agent", "Parachute 500 ml के 4 पीस। और कुछ?")
    s.hear("नहीं, बस वही चार पैक ही चाहिए। ")
    s.log("agent", "ठीक है, confirm कर दूँ?")
    s.hear("हाँ, ठीक है, पक्का कर दीजिए। ")
    assert run_tool(s, "confirm_order", {"retailer_words": "haan"})["ok"]
    assert s.order_record["confirmation_evidence"]["retailer_words"] == "हाँ, ठीक है, पक्का कर दीजिए।"


def test_upsell_is_decided_in_code_and_offered_once(store):
    """R047 sells ~16 Parachute 500 ml a month; the brief suggests 12. Asking for 6 earns one suggestion, never two."""
    s = verified(store, "R047")
    r = run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 6, "unit": "pieces"})
    assert r["upsell"]["suggest_qty"] == 12 and "16 a month" in r["upsell"]["why"]
    assert [e.type for e in s.events if "upsell" in e.type] == ["upsell_offered"]
    assert "upsell" not in run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 6, "unit": "pieces"})
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 12, "unit": "pieces"})
    assert [e.type for e in s.events if "upsell" in e.type] == ["upsell_offered", "upsell_accepted"]


def test_no_upsell_when_the_ask_is_close_to_the_need(store):
    s = verified(store, "R047")
    assert "upsell" not in run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 10, "unit": "pieces"})
    s2 = verified(store, "R039")       # asks 8 where the brief suggests 7: they already cover their need
    assert "upsell" not in run_tool(s2, "set_order_item", {"sku_id": "P001", "quantity": 8, "unit": "pieces"})
    assert not s.upsell and not s2.upsell


def test_cross_sell_is_cued_by_code_once(store):
    """CS14: the one cross-sell comes back with the first item added, once a call."""
    s = verified(store, "R047")
    r = run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 10, "unit": "pieces"})
    xs = s.brief.cross_sell
    assert r["cross_sell"]["product"] == f"{xs.product} {xs.pack_size}" and r["cross_sell"]["trial_qty"] == xs.suggested_qty
    assert "cross_sell" not in run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 12, "unit": "pieces"})


def test_cross_sell_never_in_the_same_turn_as_the_upsell(store):
    s = verified(store, "R047")
    r = run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 6, "unit": "pieces"})
    assert "upsell" in r and "cross_sell" not in r
    assert "cross_sell" in run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 12, "unit": "pieces"})


def test_no_cross_sell_cue_for_a_product_they_asked_for(store):
    s = verified(store, "R047")
    assert "cross_sell" not in run_tool(s, "set_order_item", {"sku_id": s.brief.cross_sell.sku_id, "quantity": 2,
                                                              "unit": "pieces"})
    assert "cross_sell" not in run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 12, "unit": "pieces"})


def test_a_mistyped_unit_is_read_but_boxes_are_still_refused(store):
    from app.catalog import to_units
    p = store.products["P001"]
    assert to_units(p, 5, "paacks").units == 5 and to_units(p, 5, "bottless").units == 5
    assert not to_units(p, 5, "boxx").ok and "UNIT_CONVERSION_UNKNOWN" in to_units(p, 5, "boxx").error
    assert not to_units(p, 5, "crates").ok and not to_units(p, 5, "xyz").ok



def test_stores_and_products_added_to_the_workbook(tmp_path):
    """Adding rows by hand: a store with no orders, one with no preferences row, one on a distributor with no stock rows,
    and a product with no stock row. Nothing crashes; missing stock is 0, never guessed; missing preferences get shop
    hours; a store with no orders is called for a first order; the Data health tab says what was assumed."""
    import openpyxl
    from app.data import DEFAULT_WORKBOOK, DataStore
    from app.data_health import data_health
    wb = openpyxl.load_workbook(DEFAULT_WORKBOOK)
    wb["Retailer_Master"].append(["R101", "New Kirana", "Pune", "Maharashtra", "Marathi", "Kirana", "Medium", "D001", "TEST-0101", 60000])
    wb["Retailer_Preferences"].append(["R101", "10:00-20:00", "Marathi", "Parachute", 30, 3000, "", "No"])
    wb["Retailer_Master"].append(["R103", "No Prefs Store", "Delhi", "Delhi", "Hindi", "Kirana", "Low", "D002", "TEST-0103", None])
    wb["Retailer_Master"].append(["R104", "New Distributor Shop", "Agra", "Uttar Pradesh", "Hindi", "Kirana", "Low", "D011", "TEST-0104", 20000])
    wb["Retailer_Preferences"].append(["R104", "15-17", "Hindi", None, None, None, None, None])
    wb["Product_Master"].append(["P021", "Parachute", "Parachute Gold Coconut Oil", "250 ml", "Hair Oil", 120, 96, "piece", 1])
    wb.save(tmp_path / "w.xlsx")
    st = DataStore(tmp_path / "w.xlsx")

    assert st.retailers["R103"].window == (600, 1140) and st.retailers["R103"].purchase_frequency_days == 30
    assert st.retailers["R104"].window == (900, 1020)
    assert st.stock_for("R104", "P001").available == 0 and st.stock_for("R101", "P021").available == 0
    q = {e.retailer_id: e for e in build_queue(st)}
    assert q["R101"].action == "call" and q["R101"].badge == "New store"
    s = CallSession(st, "R101")
    run_tool(s, "verify_identity", {"is_correct_person": True})
    assert "OUT_OF_STOCK" in run_tool(s, "set_order_item", {"sku_id": "P021", "quantity": 2, "unit": "pieces"})["error"]
    run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 5, "unit": "pieces"})
    run_tool(s, "read_back_order", {})
    s.hear("haan ")
    assert run_tool(s, "confirm_order", {"retailer_words": "haan"})["ok"]
    titles = {f["title"] for f in data_health(st)}
    assert {"Stores without a Retailer_Preferences row", "Products with no Distributor_Inventory row"} <= titles
