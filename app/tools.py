"""Tool surface exposed to the LLM (text agent and live voice agent share this exact set).

Specs are plain JSON-schema dicts so they can be handed to any provider.
"""
from __future__ import annotations

import re
from typing import Any

from .catalog import search_products, to_units
from .session import CallSession, ToolError, alternatives

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "verify_identity",
        "description": "Call right after the person answers. Records whether you are speaking with the named shop. "
                       "Returns the private call brief (history, recommendations) ONLY if verified.",
        "parameters": {"type": "object", "properties": {
            "is_correct_person": {"type": "boolean", "description": "True only if they confirmed this is the named shop."},
            "note": {"type": "string", "description": "What they said, briefly."}},
            "required": ["is_correct_person"]},
    },
    {
        "name": "search_products",
        "description": "Find Marico SKUs matching what the retailer said (brand, product, pack size, e.g. "
                       "'Parachute 200 ml', 'Saffola Gold', 'Parachute small bottle'). Write the query in English. "
                       "If status is 'ambiguous', ask the retailer which one - never pick for them.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"}}, "required": ["query"]},
    },
    {
        "name": "check_stock",
        "description": "Distributor stock for one SKU (at this retailer's mapped distributor), with alternatives if it is out.",
        "parameters": {"type": "object", "properties": {"sku_id": {"type": "string"}}, "required": ["sku_id"]},
    },
    {
        "name": "set_order_item",
        "description": "Add a SKU to the order or change its quantity. 'quantity' is the NEW TOTAL for that SKU "
                       "(if they say 'make it 15', send 15). 'unit' is the unit word the retailer used: pieces, "
                       "bottles, packets, dozen, litre, kg, box, carton, peti... Boxes/cartons have no known "
                       "conversion and will be refused - ask for pieces instead.",
        "parameters": {"type": "object", "properties": {
            "sku_id": {"type": "string"},
            "quantity": {"type": "number"},
            "unit": {"type": "string", "description": "Unit word as spoken; 'pieces' if none was said."},
            "spoken_as": {"type": "string", "description": "The retailer's words for this item."}},
            "required": ["sku_id", "quantity", "unit"]},
    },
    {
        "name": "remove_order_item",
        "description": "Remove a SKU from the order - only when the retailer asks to drop that item. Never to make "
                       "room for a new item (new items are added alongside), and never because they said 'no other "
                       "items'. Tell them clearly which item was removed.",
        "parameters": {"type": "object", "properties": {"sku_id": {"type": "string"}}, "required": ["sku_id"]},
    },
    {
        "name": "read_back_order",
        "description": "Get the full current order to read back to the retailer before confirmation. Must be called "
                       "again after ANY change.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "confirm_order",
        "description": "Finalise the order ONLY after you read back the latest order, asked, and the retailer then "
                       "clearly said yes. Never in the same turn as the read-back: wait for their answer. Code checks "
                       "the retailer's own words since the read-back.",
        "parameters": {"type": "object", "properties": {
            "retailer_words": {"type": "string", "description": "The retailer's exact confirmation words."}},
            "required": ["retailer_words"]},
    },
    {
        "name": "schedule_callback",
        "description": "Create a callback task when the retailer is busy or asks to be called later.",
        "parameters": {"type": "object", "properties": {
            "day": {"type": "string", "description": "As the retailer said it: 'today', 'tomorrow', 'parso', a "
                                                     "weekday ('Monday', 'somvar') or 'next week'. Code works out the "
                                                     "date; say back the date it returns (say_it_as)."},
            "time": {"type": "string", "description": "24h HH:MM if they gave a time, e.g. 'after 5 PM' -> '17:00'. "
                                                      "Omit to use their preferred calling window."},
            "reason": {"type": "string"}}, "required": ["day", "reason"]},
    },
    {
        "name": "log_complaint",
        "description": "Record a complaint (wrong/short/damaged delivery, billing issue...). Creates a ticket and "
                       "escalates to a human. Never ignore a complaint.",
        "parameters": {"type": "object", "properties": {
            "issue": {"type": "string", "description": "Short category, e.g. 'wrong quantity delivered'"},
            "details": {"type": "string"},
            "related_to_previous_order": {"type": "boolean"}},
            "required": ["issue", "details", "related_to_previous_order"]},
    },
    {
        "name": "escalate_to_human",
        "description": "Hand over to a human sales representative: the retailer asks for a person, a request is "
                       "outside your authority (discounts, credit, returns), or you cannot understand them after "
                       "two attempts.",
        "parameters": {"type": "object", "properties": {
            "reason": {"type": "string"},
            "urgency": {"type": "string", "enum": ["normal", "high"]}}, "required": ["reason"]},
    },
    {
        "name": "record_do_not_call",
        "description": "The retailer asked not to be called again. Records the do-not-call preference.",
        "parameters": {"type": "object", "properties": {"reason": {"type": "string"}}, "required": ["reason"]},
    },
    {
        "name": "log_note",
        "description": "Record useful information for the sales team without creating an order: competitor "
                       "promotions or prices, demand signals, discount requests, product feedback.",
        "parameters": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["market_insight", "discount_request", "product_feedback", "other"]},
            "details": {"type": "string"}}, "required": ["kind", "details"]},
    },
    {
        "name": "end_call",
        "description": "End the call after your goodbye line.",
        "parameters": {"type": "object", "properties": {
            "outcome": {"type": "string", "enum": ["order_placed", "callback_scheduled", "no_order",
                                                   "escalated", "do_not_call", "wrong_person"]},
            "summary": {"type": "string", "description": "One-line call summary for the CRM."}},
            "required": ["outcome", "summary"]},
    },
]

TOOL_NAMES = {t["name"] for t in TOOL_SPECS}

# The model sometimes says an item is "noted" without calling set_order_item. Code checks the claim against the cart.
# Only completed actions count: "ऐड कर दूँ?" / "shall I add" is an offer, not a claim.
_DONE_HI = r"(?:कर |हो )?(?:लिया|लिए|ली|दिया|दिए|दी|गया|गए|गई)"
_DONE_EN = r"(?:kar |ho )?(?:liya|liye|li|diya|diye|di|gaya|gaye|gayi)\b"
_ADD_CLAIM = re.compile(
    r"\b(?:added|adding|noted|put (?:it|that|them) down|written (?:it|that|them) down)\b"
    rf"|(?:नोट|जोड़|ऐड|add|लिख) {_DONE_HI}|\b(?:note|add|likh|jod) {_DONE_EN}", re.I)
# Turns that record something other than an order line may legitimately say "noted".
_OTHER_RECORDS = {"read_back_order", "confirm_order", "schedule_callback", "log_complaint", "escalate_to_human",
                  "record_do_not_call", "log_note", "end_call", "remove_order_item"}
UNRECORDED_ADD_CHECK = (
    "[System check, not from the retailer: nothing was added to the order in your last turn - the cart did not "
    "change. If the retailer asked for an item, call set_order_item for it now and then tell them in a few words "
    "that it is added; if the item or quantity is unclear, ask. Do not mention this check.]")


def claims_add(text: str) -> bool:
    """The agent says an item is added or noted (a completed action, not an offer)."""
    return bool(_ADD_CLAIM.search(text or ""))


def unrecorded_add(text: str, tools: list[dict]) -> bool:
    """True when the agent says it took an item but no order line changed in that turn."""
    if not _ADD_CLAIM.search(text or ""):
        return False
    if any(t["tool"] in _OTHER_RECORDS for t in tools):
        return False
    return not any(t["tool"] == "set_order_item" and t["result"].get("ok") for t in tools)


# The agent reads the order and its total aloud without calling read_back_order, so the yes that follows cannot
# confirm it. Seen 9 Dec on the voice path (UP2): "... 6 पीस हैं। कुल बिल हुआ 1,056 रुपये। क्या मैं इसे कंफर्म कर दूँ?"
# with no tool; the retailer said yes, confirm_order was refused and the agent still said "confirmed".
READBACK_CHECK = (
    "[System check, not from the retailer: you read the order out without calling read_back_order, so it cannot be "
    "confirmed yet. Call read_back_order now. If you already read every line and the total, do not read it all "
    "again: wait for their answer, and on a clear yes call confirm_order. Do not mention this check.]")


def spoken_readback(text: str, tools: list[dict], s: CallSession) -> bool:
    """True when the agent says the order's current total (a read-back) but this version was never read back."""
    if not s.lines or s.order_status == "confirmed" or s.readback_version == s.version:
        return False
    if any(t["tool"] == "read_back_order" for t in tools):
        return False
    total = str(s.cart()["order_value_inr"])
    digits = re.sub(r"(?<=\d),(?=\d)", "", text or "")              # 1,056 / 1,05,600 -> plain digits
    return re.search(rf"(?<!\d){total}(?!\d)", digits) is not None


# The agent tells the retailer their request has gone to the sales team, but nothing was recorded, so the team never
# sees it. Seen 9 Dec on the voice path (CS08): "मैंने आपकी रिक्वेस्ट सेल्स टीम को भेज दी है" with no log_note.
# A promise to pass it on counts too ("सेल्स टीम तक पहुँचा देता हूँ"): it must be recorded in that turn.
_HANDOFF = re.compile(
    r"(?:sales|सेल्स)\s*(?:team|टीम).{0,40}?(?:भेज|पहुँचा|पहुंचा|फॉरवर्ड|forward|pass|पास)\s*(?:कर\s*)?"
    r"(?:दी|दिया|दिए|दूँगा|दूंगा|देता|देती|देंगे|दूँ|दूं|diya|di|dunga|deta)"
    r"|(?:passed|forwarded|sent|shared|conveyed|pass|forward|send|share)\s+(?:it|this|that|your\s+\w+)\s+"
    r"(?:on\s+)?to\s+(?:the|our)\s+sales\s+team", re.I)
_HANDOFF_RECORDS = {"log_note", "escalate_to_human", "log_complaint", "schedule_callback", "record_do_not_call"}
UNLOGGED_HANDOFF_CHECK = (
    "[System check, not from the retailer: you told the retailer their request goes to the sales team, but nothing "
    "was recorded, so the team will never see it. Call log_note now (kind discount_request for a discount or scheme, "
    "otherwise other) with what they asked, then carry on. Do not mention this check.]")


def unlogged_handoff(text: str, tools: list[dict], s: CallSession) -> bool:
    """True when the agent says a request is passed to the sales team and nothing in the call recorded one."""
    if not _HANDOFF.search(text or ""):
        return False
    if any(t["tool"] in _HANDOFF_RECORDS for t in tools):
        return False
    return not any(e.type in ("note", "escalation", "complaint") for e in s.events)


# The agent tells the retailer the order is confirmed, but confirm_order has not succeeded. Seen 8 Dec on the voice path:
# confirm_order was refused (no read-back) and the agent still said "आपका ऑर्डर कंफर्म हो गया है!".
_ORDER_WORD = re.compile(r"order|ऑर्डर|आर्डर|ஆர்டர்", re.I)
_CONFIRM_DONE = re.compile(
    r"(?:confirm|कंफर्म|कन्फर्म|पक्का|book|बुक|place|प्लेस|lock|लॉक)\w*\s*(?:हो\s*(?:गया|गई|चुका|चुकी)|कर\s*(?:दिया|दी))"
    r"|\b(?:is|has been|was)\s+(?:now\s+)?(?:confirmed|placed|booked)\b|\border\s+confirmed\b"
    r"|\b(?:confirmed|placed|booked)\s+(?:your|the)\s+order\b|உறுதி\s*(?:செய்யப்பட்டது|ஆகிவிட்டது|ஆனது)", re.I)
UNCONFIRMED_CHECK = (
    "[System check, not from the retailer: the order is NOT confirmed - confirm_order did not succeed, so nothing was "
    "placed. Tell the retailer in a few words that you will read the order out once more, call read_back_order, read "
    "the full order and total, and ask for their yes. Do not mention this check.]")


def unconfirmed_claim(text: str, s: CallSession) -> bool:
    """The agent says the order is confirmed or placed while it is not."""
    t = text or ""
    return (bool(s.lines) and s.order_status != "confirmed"
            and bool(_CONFIRM_DONE.search(t)) and bool(_ORDER_WORD.search(t)))


# Gemini Live sometimes writes a function call into its speech ("<call:read_back_order/>") instead of making it.
_LEAKED_CALL = re.compile(r"<\s*/?\s*call\s*:\s*([a-z_]+)[^>]*>?", re.I)


def open_order(s, outcome: str) -> bool:
    """The model may end a call over items the retailer asked for but never confirmed (a discount push, a request
    for a person). Code refuses that once, so the order is offered before it is dropped. A dropped line, a callback,
    a wrong number or do-not-call are never held up; code's own end_call (disconnect) does not come through here."""
    return (outcome in ("escalated", "no_order") and bool(s.lines) and not s.open_order_warned
            and s.order_status in ("draft", "awaiting_confirmation"))


def leaked_calls(text: str) -> list[str]:
    """Tool names the agent wrote as text instead of calling. They did not run."""
    names = {t["name"] for t in TOOL_SPECS}
    return [n for n in dict.fromkeys(_LEAKED_CALL.findall(text or "")) if n in names]


_EMOJI = re.compile("[\u2600-\u27bf\U0001f000-\U0001faff\ufe0f]")   # a voice cannot say these; the live transcript sometimes has one


def strip_leaked_calls(text: str) -> str:
    """The words the agent actually said: no tool calls written as text, no emoji."""
    return re.sub(r"  +", " ", _EMOJI.sub("", _LEAKED_CALL.sub("", text or "")))


def leaked_call_check(names: list[str]) -> str:
    return (f"[System check, not from the retailer: you wrote {', '.join(names)} into your speech as text, so it did "
            "NOT run. Make the real function call now and carry on from its result. Never put tool calls in what you "
            "say. Do not mention this check.]")


# Refusals the agent must talk through with the retailer anyway; any other refusal means the call itself was wrong
_DISCUSSED = ("OUT_OF_STOCK", "STOCK_LIMIT", "UNIT_CONVERSION_UNKNOWN", "IDENTITY_NOT_VERIFIED", "ORDER_ALREADY")


def dropped_items(text: str, tools: list[dict], s: CallSession) -> list[str]:
    """The agent says items are added, but one set_order_item of this turn was refused (e.g. a pack size sent as the
    unit) and that product is not in the order. Seen 8 Dec: two items asked for, one refused, both called added."""
    if not _ADD_CLAIM.search(text or ""):
        return []
    out = []
    for t in tools:
        err = str(t["result"].get("error") or "")
        sku = str(t["args"].get("sku_id", "")).upper()
        if (t["tool"] == "set_order_item" and err and not err.startswith(_DISCUSSED)
                and sku in s.store.products and sku not in s.lines and s.store.products[sku].display not in out):
            out.append(s.store.products[sku].display)
    return out


def dropped_items_check(names: list[str]) -> str:
    return (f"[System check, not from the retailer: {', '.join(names)} did NOT go into the order - set_order_item "
            "refused it; its error says why. Fix it now with set_order_item if the error says how, otherwise ask the "
            "retailer. Then tell them correctly what is in the order. Do not mention this check.]")


def _search(s: CallSession, query: str) -> dict:
    m = search_products(s.store, query)
    cands = [s.product_view(p.sku_id) for p in m.candidates]
    if s.identity_verified is not True:
        for c in cands:
            c.pop("retailer_last_qty", None)
    usual = [c for c in cands if c.get("retailer_last_qty")]
    out: dict = {"status": m.status, "candidates": cands, "order_changed": False,
                 "next": "Searching adds nothing. If the retailer asked for a quantity, call set_order_item before "
                         "you reply; never say it is added or noted until set_order_item returns ok."}
    if m.note:
        out["note"] = m.note
    if m.status == "ambiguous":
        out["instruction"] = "Ask the retailer which one they mean (e.g. by pack size/variant). Do not choose for them."
        if len(usual) == 1:
            out["hint"] = (f"The retailer usually buys {usual[0]['product']} (last {usual[0]['retailer_last_qty']}). "
                           f"You may ask 'wahi wala?' but must get a yes.")
    oos = [c for c in cands if c["available_units"] == 0]
    if oos:
        out["stock_warning"] = "Some candidates are out of stock at the distributor; never add those."
        for c in oos:
            alt = alternatives(s.store, s.retailer.retailer_id, c["sku_id"])
            c["if_requested_offer_only"] = alt[0] if alt else None
        out["instruction"] = (out.get("instruction", "") + " If the retailer wants an out-of-stock item, say it "
                              "is unavailable and offer ONLY its 'if_requested_offer_only' alternative, once, "
                              "without pressure.").strip()
    return out


def run_tool(s: CallSession, name: str, args: dict | None) -> dict:
    args = dict(args or {})
    try:
        if name == "verify_identity":
            return s.verify_identity(bool(args.get("is_correct_person")), args.get("note", ""))
        if name == "search_products":
            return _search(s, str(args.get("query", "")))
        if name == "check_stock":
            return s.check_stock(str(args["sku_id"]).upper())
        if name == "set_order_item":
            sku = str(args["sku_id"]).upper()
            if sku not in s.store.products:
                raise ToolError(f"UNKNOWN_SKU {sku}. Use search_products.")
            q = to_units(s.store.products[sku], float(args["quantity"]), args.get("unit"))
            if not q.ok:
                raise ToolError(q.error)
            res = s.set_item(sku, q.units, args.get("spoken_as", ""))
            if q.note:
                res["conversion"] = q.note + " - say this back to the retailer."
            return res
        if name == "remove_order_item":
            return s.remove_item(str(args["sku_id"]).upper())
        if name == "read_back_order":
            return s.read_back()
        if name == "confirm_order":
            return s.confirm(str(args.get("retailer_words", "")))
        if name == "schedule_callback":
            return s.schedule_callback(str(args.get("day", "today")), args.get("time"), str(args.get("reason", "")))
        if name == "log_complaint":
            if (t := s.earlier_ticket()) and not s.ticket_warned:
                s.ticket_warned = True
                s.note_guard(f"agent logged a complaint while ticket {t['ticket_id']} from an earlier call is open")
                raise ToolError(
                    f"TICKET_EXISTS: an earlier call already logged ticket {t['ticket_id']} ({t['issue']}: "
                    f"{t.get('details', '')}). If this is the same problem, do not log it again: tell the retailer "
                    f"the sales officer has ticket {t['ticket_id']} and will call back within 24 hours. Only if it "
                    "is a different problem, call log_complaint again.")
            return s.log_complaint(str(args.get("issue", "")), str(args.get("details", "")),
                                   bool(args.get("related_to_previous_order", True)))
        if name == "escalate_to_human":
            return s.escalate(str(args.get("reason", "")), str(args.get("urgency", "normal")))
        if name == "record_do_not_call":
            return s.record_dnc(str(args.get("reason", "")))
        if name == "log_note":
            return s.log_note(str(args.get("kind", "other")), str(args.get("details", "")))
        if name == "end_call":
            outcome = str(args.get("outcome", "no_order"))
            if open_order(s, outcome):
                s.open_order_warned = True
                s.note_guard("agent tried to end the call over an order that was never confirmed")
                items = ", ".join(f"{l.product_name} {l.pack_size} x {l.quantity_units}" for l in s.lines.values())
                raise ToolError(
                    f"ORDER_OPEN: the call is NOT ended. The order still holds {items} and was never confirmed. "
                    "Unless the retailer clearly said they do not want it, ask them once, in a few words, whether to "
                    "place it at the normal price, and if yes call read_back_order. If they said no or want to stop, "
                    "say goodbye and call end_call again.")
            return s.end_call(outcome, str(args.get("summary", "")))
        return {"error": f"Unknown tool {name}"}
    except ToolError as e:
        return {"ok": False, "error": str(e), "order_changed": False, "cart": s.cart(),
                "instruction": "This did NOT happen. Do not tell the retailer it was done; follow the error message."}
    except (KeyError, ValueError, TypeError) as e:
        return {"ok": False, "error": f"Bad arguments for {name}: {e}", "order_changed": False,
                "instruction": "This did NOT happen. Retry with correct arguments or ask the retailer."}
