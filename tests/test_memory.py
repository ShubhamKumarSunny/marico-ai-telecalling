"""Memory of earlier calls: the next call to a shop knows what the earlier ones left. No LLM involved."""
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import memory, server
from app import session as session_mod
from app.data import get_store
from app.planner import build_queue
from app.prompts import system_prompt
from app.session import CallSession
from app.tools import run_tool


@pytest.fixture(autouse=True)
def _tmp_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(session_mod, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(server, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(server, "CALLS", {})


@pytest.fixture
def store():
    return get_store()


def call(store, rid, at="15:30"):
    """A new call on the data date at `at`; returns the session and the brief released after the identity check."""
    s = CallSession(store, rid, clock=datetime(2026, 11, 20, *map(int, at.split(":"))))
    return s, run_tool(s, "verify_identity", {"is_correct_person": True})["brief"]


def place_order(s, items):
    for sku, n in items.items():
        assert run_tool(s, "set_order_item", {"sku_id": sku, "quantity": n, "unit": "pieces"})["ok"]
    run_tool(s, "read_back_order", {})
    s.hear("haan ")
    assert run_tool(s, "confirm_order", {"retailer_words": "haan"})["ok"]
    run_tool(s, "end_call", {"outcome": "order_placed", "summary": "Ordered the usual items."})


def queue_entry(store, rid):
    return next(e for e in build_queue(store, memory.load_calls(session_mod.OUTPUT_DIR)) if e.retailer_id == rid)


def test_a_first_call_has_no_memory(store):
    s, b = call(store, "R002")
    assert "earlier_calls_with_this_shop" not in b and "Earlier calls" not in system_prompt(s)
    assert queue_entry(store, "R002").badge == ""


def test_items_ordered_earlier_are_not_pitched_again(store):
    s, _ = call(store, "R002")
    place_order(s, {"P010": 7, "P018": 10})
    s2, b = call(store, "R002", "17:30")
    earlier = b["earlier_calls_with_this_shop"][0]
    assert earlier["when"] == "earlier today" and earlier["outcome"] == "order_placed"
    assert {i["sku_id"]: i["qty"] for i in earlier["order_placed"]["items"]} == {"P010": 7, "P018": 10}
    assert {o["qty"] for o in b["already_ordered_this_cycle"]} == {7, 10}
    assert b["mention_first"] == ("Their order from earlier today (Saffola Oats 1 kg x 7, Nihar Naturals Coconut Oil "
                                  "500 ml x 10) is on its way to them.")
    pitched = {x["sku_id"] for x in b["recommend_first"] + b["also_due_if_retailer_wants_more"]}
    assert not pitched & {"P010", "P018"} and "P005" in pitched
    # the prompt carries the rules for using memory, never the memory itself (that waits for the identity check)
    assert "# Earlier calls with this shop" in system_prompt(s2)
    assert earlier["order_placed"]["order_id"] not in system_prompt(s2)
    # the retailer can still ask for more of an item already ordered
    assert run_tool(s2, "set_order_item", {"sku_id": "P010", "quantity": 2, "unit": "pieces"})["ok"]
    e = queue_entry(store, "R002")
    assert e.badge == "Ordered" and "already ordered this cycle" in e.reason


def test_an_upsell_declined_earlier_is_not_offered_again_and_a_dropped_order_is_remembered(store):
    s, _ = call(store, "R047")
    assert run_tool(s, "set_order_item", {"sku_id": "P001", "quantity": 6, "unit": "pieces"})["upsell"]
    s.end_call("no_order", "Call disconnected.")   # the line dropped: the relay ends the call itself
    s2, b = call(store, "R047")
    earlier = b["earlier_calls_with_this_shop"][0]
    assert earlier["left_unconfirmed"] == [{"sku_id": "P001", "product": "Parachute Coconut Oil 500 ml", "qty": 6}]
    assert earlier["upsell_declined"][0]["suggested"] == 12
    assert b["mention_first"].startswith("The last call (earlier today) dropped before the order was confirmed")
    assert "upsell" not in run_tool(s2, "set_order_item", {"sku_id": "P001", "quantity": 6, "unit": "pieces"})
    assert not [e for e in s2.events if e.type == "upsell_offered"]
    assert queue_entry(store, "R047").badge == "Call dropped"


def test_a_requested_callback_is_remembered_until_a_call_at_that_time(store):
    s, _ = call(store, "R004")
    run_tool(s, "schedule_callback", {"day": "today", "time": "17:00", "reason": "busy with customers"})
    run_tool(s, "end_call", {"outcome": "callback_scheduled", "summary": "Busy, call after 5."})

    s2, b = call(store, "R004", "16:00")          # called back too early
    cb = b["callback_they_asked_for"]
    assert cb["time"] == "Friday 20 November, 17:00" and cb["this_call_is_earlier_than_that"] is True
    assert "this call is earlier than that" in b["mention_first"] and "call at 17:00 as agreed" in b["mention_first"]
    run_tool(s2, "end_call", {"outcome": "no_order", "summary": "Still busy; keeps the 17:00 time."})
    assert queue_entry(store, "R004").badge == "Callback Fri 17:00"

    s3, b = call(store, "R004", "17:30")          # the callback the retailer asked for
    assert b["callback_they_asked_for"]["this_call_is_earlier_than_that"] is False
    assert b["mention_first"].endswith("say you are calling back as they asked.")
    run_tool(s3, "end_call", {"outcome": "no_order", "summary": "Nothing needed today."})
    _, b = call(store, "R004", "18:00")
    assert "callback_they_asked_for" not in b and queue_entry(store, "R004").badge == "Called"


def test_an_order_placed_before_the_callback_time_clears_it(store):
    s, _ = call(store, "R004")
    run_tool(s, "schedule_callback", {"day": "Monday", "reason": "stock is full"})
    run_tool(s, "end_call", {"outcome": "callback_scheduled", "summary": "Call on Monday."})
    s2, b = call(store, "R004", "16:00")
    assert b["callback_they_asked_for"]["time"].startswith("Monday 23 November")
    place_order(s2, {"P013": 10})
    _, b = call(store, "R004", "16:30")
    assert "callback_they_asked_for" not in b and queue_entry(store, "R004").badge == "Ordered"


def test_calling_before_the_agreed_time_warns_in_the_console(store):
    s, _ = call(store, "R004")
    run_tool(s, "schedule_callback", {"day": "today", "time": "17:00", "reason": "busy"})
    run_tool(s, "end_call", {"outcome": "callback_scheduled", "summary": "Busy."})
    c = TestClient(server.app)
    early = c.post("/api/calls", json={"retailer_id": "R004", "mode": "live", "clock": "16:00"}).json()
    assert "to be called back on Friday 20 November, 17:00" in early["window_warning"]
    on_time = c.post("/api/calls", json={"retailer_id": "R004", "mode": "live", "clock": "17:05"}).json()
    assert "called back" not in (on_time["window_warning"] or "")


def test_a_complaint_ticket_is_remembered(store):
    s, _ = call(store, "R041")
    t = run_tool(s, "log_complaint", {"issue": "short delivery", "details": "8 of 12 delivered, billed 12",
                                      "related_to_previous_order": True})["ticket_id"]
    run_tool(s, "end_call", {"outcome": "escalated", "summary": "Complaint logged."})
    _, b = call(store, "R041")
    assert b["earlier_calls_with_this_shop"][0]["complaints"][0]["ticket_id"] == t
    assert t in b["mention_first"] and "within 24 hours" in b["mention_first"]
    assert queue_entry(store, "R041").badge == "Complaint"


def test_the_same_complaint_is_not_logged_twice(store):
    """MEM3 text run, 9 Dec: the model verified and logged the complaint in one step, before it saw the ticket."""
    s, _ = call(store, "R041")
    t = run_tool(s, "log_complaint", {"issue": "short delivery", "details": "8 of 12 delivered",
                                      "related_to_previous_order": True})["ticket_id"]
    run_tool(s, "end_call", {"outcome": "escalated", "summary": "Complaint logged."})
    s2, _ = call(store, "R041")
    r = run_tool(s2, "log_complaint", {"issue": "short quantity", "details": "got 8 Parachute",
                                       "related_to_previous_order": True})
    assert not r["ok"] and "TICKET_EXISTS" in r["error"] and t in r["error"]
    assert not [e for e in s2.events if e.type == "complaint"]
    r = run_tool(s2, "log_complaint", {"issue": "damaged bottles", "details": "2 leaking",   # a different problem
                                       "related_to_previous_order": True})
    assert r["ok"] and r["ticket_id"] != t
    s3 = CallSession(store, "R041")                                  # before the identity check: nothing revealed
    assert run_tool(s3, "log_complaint", {"issue": "x", "details": "y", "related_to_previous_order": True})["ok"]


def test_the_agent_says_it_is_an_ai_and_never_claims_to_be_a_person(store):
    """CS10 text run, 9 Dec: asked for 'a real sales rep, not a computer', the model said it was the sales rep."""
    p = system_prompt(call(store, "R027")[0])
    assert "Marico's AI sales assistant" in p and "Never claim to be human" in p
    assert "a Marico sales representative on" not in p


def test_a_wrong_number_call_is_remembered_as_nothing_more(store):
    s = CallSession(store, "R003")
    run_tool(s, "verify_identity", {"is_correct_person": False})
    run_tool(s, "end_call", {"outcome": "wrong_person", "summary": "Not the shop."})
    _, b = call(store, "R003")
    assert b["earlier_calls_with_this_shop"] == [
        {"when": "earlier today", "outcome": "wrong_person", "reached_wrong_person": True}]


def test_a_do_not_call_request_survives_a_restart_and_the_reset_clears_it(store):
    s, _ = call(store, "R003")
    run_tool(s, "record_do_not_call", {"reason": "asked not to be called"})
    run_tool(s, "end_call", {"outcome": "do_not_call", "summary": "Opted out."})
    store.retailer("R003").do_not_call = False          # a server restart reloads the workbook's flag
    c = TestClient(server.app)
    assert c.post("/api/calls", json={"retailer_id": "R003", "mode": "live"}).status_code == 403
    assert c.get("/api/retailers/R003").json()["retailer"]["do_not_call"]
    q = {e["retailer_id"]: e for e in c.get("/api/queue").json()}
    assert q["R003"]["action"] == "skip" and q["R003"]["badge"] == "DNC"

    store.retailer("R003").do_not_call = True           # as the live server holds it after the call
    assert c.post("/api/reset").json()["archived_calls"] == 1
    assert not store.retailer("R003").do_not_call and store.retailer("R001").do_not_call   # workbook flags only
    q = {e["retailer_id"]: e for e in c.get("/api/queue").json()}
    assert q["R003"]["action"] == "call" and q["R003"]["badge"] == ""
    assert c.get("/api/retailers/R003").json()["brief"]["earlier_calls"] == []
