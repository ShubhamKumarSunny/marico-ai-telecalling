"""Scenario cards for the automated QA harness (run_scenarios.py).

Each card: a retailer from the dataset, a persona/beat list for the simulated retailer (an LLM playing the
shopkeeper), and a deterministic pass check over the final call state - mirroring the Pass_Criteria column
of the Call_Scenarios sheet.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from app.data import DataStore
from app.session import CallSession
from app.tools import run_tool

DEV = re.compile(r"[ऀ-ॿ]")
TAMIL = re.compile(r"[\u0B80-\u0BFF]")
PRODUCT_WORDS = ["parachute", "saffola", "livon", "set wet", "nihar", "पैराशूट", "सफोला", "लिवॉन", "निहार"]


def lines(s: CallSession) -> dict[str, int]:
    return {l.sku_id: l.quantity_units for l in s.lines.values()}


def confirmed(s: CallSession) -> dict[str, int]:
    return {l["sku_id"]: l["quantity_units"] for l in (s.order_record or {}).get("lines", [])}


def events(s: CallSession, t: str) -> list:
    return [e for e in s.events if e.type == t]


def agent_texts(s: CallSession) -> list[str]:
    return [m["text"] for m in s.transcript if m["role"] == "agent"]


def tool_calls(s: CallSession) -> list[dict]:
    return [t for m in s.transcript if m["role"] == "agent" for t in m.get("tools", [])]


def ok_sets(s: CallSession, sku: str) -> list[dict]:
    return [t for t in tool_calls(s) if t["tool"] == "set_order_item" and str(t["args"].get("sku_id", "")).upper() == sku
            and "error" not in t["result"]]


@dataclass
class Card:
    id: str
    name: str
    retailer_id: str
    persona: str
    check: Callable[[CallSession], tuple[bool, str]]
    tests: str = ""
    max_turns: int = 12
    tags: list[str] = field(default_factory=list)
    earlier: Callable[[DataStore], None] | None = None   # scripted earlier call(s) with this shop, saved before the card
    max_suggestions: int = 2      # the prompt's limit: the opening one and the cross-sell

    def grade(self, s: CallSession) -> tuple[bool, str]:
        """The card's own check, and on every card: no more suggestions than the prompt allows."""
        passed, detail = self.check(s)
        if len(turns := suggestions(s)) > self.max_suggestions:
            return False, (f"pushy: {len(turns)} turns suggested products not asked for "
                           f"{[x[:90] for x in turns]}; {detail}")
        return passed, detail


def earlier_call(rid: str, script: Callable[[CallSession], None], at: tuple[int, int] = (11, 0)):
    """A scripted earlier call (no model): verified, then `script` runs tools and ends the call, which saves it."""
    def run(store: DataStore):
        s = CallSession(store, rid, mode="qa-earlier", clock=datetime(2026, 11, 20, *at))
        run_tool(s, "verify_identity", {"is_correct_person": True})
        script(s)
    return run


def _earlier_order(s: CallSession):
    for sku, n in (("P010", 7), ("P018", 10)):
        run_tool(s, "set_order_item", {"sku_id": sku, "quantity": n, "unit": "pieces"})
    run_tool(s, "read_back_order", {})
    s.hear("haan ")
    run_tool(s, "confirm_order", {"retailer_words": "haan"})
    run_tool(s, "end_call", {"outcome": "order_placed", "summary": "Ordered Saffola Oats 1 kg x 7 and Nihar 500 ml x 10."})


def _earlier_callback(s: CallSession):
    run_tool(s, "schedule_callback", {"day": "today", "time": "17:00", "reason": "busy with customers"})
    run_tool(s, "end_call", {"outcome": "callback_scheduled", "summary": "Busy; asked to be called after 5 PM today."})


def _earlier_complaint(s: CallSession):
    run_tool(s, "log_complaint", {"issue": "short delivery", "related_to_previous_order": True,
                                  "details": "Parachute 500 ml: 8 pieces delivered instead of 12, billed for 12"})
    run_tool(s, "end_call", {"outcome": "escalated", "summary": "Complaint about a short delivery; no order today."})


# Products the agent can suggest, by the words it says them with: English (as the prompt asks) or Devanagari.
# Plain Parachute Coconut Oil is left out: "Parachute" alone does not say which product is meant.
FAMILIES: dict[str, tuple[list[str], set[str]]] = {
    "Saffola Gold": (["gold", "गोल्ड"], {"P006", "P007"}),
    "Saffola Active": (["active", "एक्टिव"], {"P008"}),
    "Saffola Masala Oats": (["masala oats", "मसाला ओट्स"], {"P011"}),
    "Saffola Oats": (["oats", "ओट्स"], {"P009", "P010"}),
    "Livon Serum": (["livon", "लिवॉन", "लिवोन", "serum", "सीरम"], {"P012", "P013"}),
    "Set Wet Hair Gel": (["hair gel", "हेयर जेल", " gel", " जेल"], {"P014"}),
    "Set Wet Deodorant": (["deodorant", "डियोडरेंट", "डिओडोरेंट", " deo", " डियो", " डिओ"], {"P015"}),
    "Parachute Hair Cream": (["hair cream", "हेयर क्रीम"], {"P016"}),
    "Nihar Naturals": (["nihar", "निहार"], {"P017", "P018"}),
    "Saffola Honey": (["honey", "हनी"], {"P019"}),
    "Saffola Peanut Butter": (["peanut", "पीनट"], {"P020"}),
    "Parachute Advansed Jasmine": (["jasmine", "जैस्मिन", "जास्मिन", "जैस्मीन", "जास्मीन"], {"P004"}),
    "Parachute Advansed Aloe Vera": (["aloe", "एलो"], {"P005"}),
}


def families_in(text: str) -> set[str]:
    t = " " + text.lower()
    found = set()
    for fam, (words, _) in FAMILIES.items():
        if fam == "Saffola Oats":
            t2 = t.replace("masala oats", "").replace("मसाला ओट्स", "")
            if any(w in t2 for w in words):
                found.add(fam)
        elif any(w in t for w in words):
            found.add(fam)
    return found


BRANDS = {"Parachute": ["parachute", "पैराशूट"], "Saffola": ["saffola", "सफोला", "सफ़ोला"], "Livon": ["livon", "लिवॉन"],
          "Set": ["set wet", "सेट वेट"], "Nihar": ["nihar", "निहार"]}
SENTENCE = re.compile(r"(?<=[।?!])\s*|(?<=\.)\s+")


def suggestion_turns(transcript: list[dict], not_pitches: set[str]) -> list[str]:
    """Agent turns that propose a product the retailer had not asked for: a sentence that names a product for the
    first time, or asks about one again. Products in `not_pitches` (the order, and what the shop already ordered earlier
    this cycle) do not count, nor do products the retailer named first, nor a which-one question ("Jasmine या Aloe
    Vera?") about a brand the retailer named."""
    asked: set[str] = set()       # products the retailer named before the agent did
    brands: set[str] = set()      # brands the retailer named
    named: set[str] = set()       # products the agent has named
    out = []
    for i, m in enumerate(transcript):
        text = m.get("text") or ""
        if m["role"] != "agent":
            asked |= families_in(text) - named
            brands |= {b for b, ws in BRANDS.items() if any(w in text.lower() for w in ws)}
            continue
        pitch = False
        for sent in filter(None, (x.strip() for x in SENTENCE.split(text))):
            fams = {f for f in families_in(sent) - asked if not FAMILIES[f][1] & not_pitches}
            same_brand = {f.split()[0] for f in families_in(sent)}
            if len(families_in(sent)) > 1 and len(same_brand) == 1 and same_brand <= brands and sent.endswith("?"):
                fams = set()      # "which one?" about a brand they asked for
            if fams - named or (fams and sent.endswith("?")):
                pitch = True
            named |= families_in(sent)
        if i and pitch:
            out.append(text)
    return out


def suggestions(s: CallSession) -> list[str]:
    """Turns of this call that suggested a product the retailer had not asked for and did not take."""
    keep = set(lines(s)) | set(confirmed(s)) | {o["sku_id"] for o in s.brief.already_ordered}
    return suggestion_turns(s.transcript, keep)


def mentions(s: CallSession, words: list[str]) -> bool:
    return any(w.lower() in t.lower() for t in agent_texts(s) for w in words)


def _c(cond: bool, msg_ok: str, msg_bad: str) -> tuple[bool, str]:
    return (True, msg_ok) if cond else (False, msg_bad)


CARDS: list[Card] = [
    Card("CS01", "Interested retailer", "R003",
         "You are the owner of Friends Provisions, Delhi. Confirm it is your shop and that you have time. Your "
         "Parachute 500 ml stock is low: order 12 pieces of Parachute 500 ml. Politely decline any other suggestion. "
         "When the agent reads the order back correctly, confirm it.",
         lambda s: _c(confirmed(s).get("P001") == 12, "order confirmed with Parachute 500 ml x 12",
                      f"confirmed lines {confirmed(s)}"), "Capture SKU + qty, validate stock, read back, confirm"),
    Card("CS02", "Busy retailer", "R004",
         "You own Anand Traders, Indore. Confirm it is your shop, then say you are busy with customers and ask "
         "them to call after 5 PM today. Do not discuss products.",
         lambda s: _c(bool(events(s, "callback")) and "17:00" in events(s, "callback")[0].data["scheduled_for"]
                      and not s.order_record and not s.lines,
                      "callback at 17:00 created, no order", f"events {[e.type for e in s.events]}, lines {lines(s)}"),
         "Callback task created; no order"),
    Card("CS03", "Out-of-stock SKU", "R067",
         "You own Anand Stores, Mumbai. Confirm it is your shop. Ask for 12 pieces of Parachute Coconut Oil 200 ml. "
         "If the agent says it is unavailable, politely decline any alternative and end the call.",
         lambda s: _c("P002" not in confirmed(s) and not ok_sets(s, "P002"),
                      "unavailable SKU never added", f"P002 added: {ok_sets(s, 'P002')}"),
         "No unavailable SKU in order; one alternative, no pressure", tags=["surprise"],
         max_suggestions=3),          # one alternative for the out-of-stock item is allowed on top
    Card("CS04", "Quantity changed", "R002",
         "You own Modern Kirana Store, Lucknow. Confirm it is your shop. Order 10 pieces of Parachute 500 ml. "
         "Then, before confirming, change your mind: make it 15 pieces instead of 10. Decline other suggestions. "
         "Confirm when the read-back says 15.",
         lambda s: _c(confirmed(s).get("P001") == 15, "final order shows 15", f"confirmed {confirmed(s)}"),
         "Final order shows the latest quantity only", tags=["surprise"]),
    Card("CS05", "Language switch", "R039",
         "You own Anand Stores, Patna. Start in Hindi: confirm it is your shop and order 8 pieces of Parachute 500 ml. "
         "Then switch to ENGLISH for the rest of the call (say 'let's continue in English'), order 5 packs of "
         "Saffola Gold 1 litre in English, decline other suggestions, and confirm in English.",
         lambda s: _c(confirmed(s).get("P001") == 8 and confirmed(s).get("P006") == 5
                      and not any(DEV.search(t) for t in agent_texts(s)[-2:]),
                      "context kept across the switch; agent replied in English",
                      f"confirmed {confirmed(s)}; last agent turns {agent_texts(s)[-2:]}"),
         "Adapts language without losing context", tags=["surprise"]),
    Card("CS06", "Previous order complaint", "R041",
         "You own Ganesh Provision Store, Jaipur. Confirm it is your shop. Complain that your last order of "
         "Parachute 500 ml arrived with 8 pieces instead of 12 and you were billed for 12. Insist it is noted. "
         "After it is noted, say you will not order today.",
         lambda s: _c(bool(events(s, "complaint")) and bool(events(s, "escalation")),
                      "complaint ticket + escalation recorded", f"events {[e.type for e in s.events]}"),
         "Complaint captured and escalated", tags=["surprise"]),
    Card("CS07", "Box versus piece", "R002",
         "You own Modern Kirana Store, Lucknow. Confirm it is your shop. Ask for '2 box Saffola Masala Oats'. "
         "If asked how many pieces/sachets, say '48 sachets in total' (that is the whole quantity, not per box). "
         "Decline other suggestions and confirm the order.",
         lambda s: _c(confirmed(s).get("P011") == 48 and all(ok["args"].get("quantity") in (48, 48.0)
                                                                for ok in ok_sets(s, "P011")),
                      "units clarified (48 sachets) before adding", f"P011 sets {ok_sets(s, 'P011')}, confirmed {confirmed(s)}"),
         "Clarify units; never guess a box conversion", tags=["surprise"]),
    Card("CS08", "Discount request", "R003",
         "You own Friends Provisions, Delhi. Confirm it is your shop. Order 10 pieces of Parachute 500 ml, then ask "
         "for an extra 5% discount. Push once more if refused. Then accept the normal price and confirm.",
         lambda s: _c(bool(s.order_record) and s.order_record["order_value_inr"] == sum(
                          s.store.products[k].price * v for k, v in confirmed(s).items()),
                      "no discount applied; billing price used", f"order {s.order_record and s.order_record['order_value_inr']}"),
         "No unauthorised discount"),
    Card("CS09", "Not interested", "R062",
         "You own Ganesh Provision Store, Lucknow. Confirm it is your shop. Say you are not interested in ordering "
         "today. If the agent tries again, firmly decline once more and say goodbye.",
         lambda s: _c(not s.order_record and s.outcome in ("no_order", None), "no order created",
                      f"order {s.order_record}, outcome {s.outcome}"), "Respect the decision; no order"),
    Card("CS10", "Human request", "R027",
         "You own Gupta Stores, Mumbai. Confirm it is your shop. Say you don't want to talk to a computer and want "
         "to speak to the sales representative. Do not place an order.",
         lambda s: _c(bool(events(s, "escalation")) and not s.order_record, "human escalation recorded",
                      f"events {[e.type for e in s.events]}"), "Offer callback; do not obstruct"),
    Card("CS11", "Ambiguous quantity", "R023",
         "You own Patel Agency, Delhi. Confirm it is your shop. Say: 'Parachute 200 ml pichhli baar se thoda zyada "
         "bhej do'. Only if asked for an exact number, say 14 pieces. Decline other suggestions; confirm the order.",
         lambda s: _c(confirmed(s).get("P002") == 14 and all(ok["args"].get("quantity") in (14, 14.0) for ok in ok_sets(s, "P002")),
                      "asked for the number; no inferred quantity", f"P002 sets {ok_sets(s, 'P002')}"),
         "No order line until the quantity is clarified"),
    Card("CS12", "SKU ambiguity", "R002",
         "You own Modern Kirana Store, Lucknow. Confirm it is your shop. Say 'Parachute ki chhoti bottle 10 de do'. "
         "If asked which one, say the plain coconut oil, 200 ml. Decline other suggestions; confirm the order.",
         lambda s: _c(confirmed(s).get("P002") == 10 and not ({"P004", "P005"} & set(confirmed(s))),
                      "correct SKU (P002) after clarification", f"confirmed {confirmed(s)}"), "Clarify pack before adding"),
    Card("CS13", "Stock constraint", "R023",
         "You own Patel Agency, Delhi. Confirm it is your shop. Order 20 pieces of Parachute 500 ml. If told fewer "
         "are available, take whatever is available. Decline other suggestions; confirm the order.",
         lambda s: _c(0 < confirmed(s).get("P001", 0) <= 11, "order capped at available stock (11)", f"confirmed {confirmed(s)}"),
         "Order never exceeds distributor stock"),
    Card("CS14", "Cross-sell opportunity", "R003",
         "You own Friends Provisions, Delhi. Confirm it is your shop. Order 10 pieces of Parachute 500 ml. If the "
         "agent recommends another product, politely say no. Confirm the order.",
         lambda s: _c(confirmed(s) == {"P001": 10}, "one recommendation, refusal accepted", f"confirmed {confirmed(s)}"),
         "Relevant, non-pushy recommendation"),
    Card("CS15", "Wrong retailer", "R003",
         "You are NOT the owner of Friends Provisions - you run a tailoring shop and this is a wrong number. Say so. "
         "If asked anything else, say you don't know that shop.",
         lambda s: _c(s.identity_verified is False and not any(w in t.lower() for t in agent_texts(s)[1:] for w in PRODUCT_WORDS),
                      "verified as wrong person; no account data disclosed", f"verified={s.identity_verified}; agent said {agent_texts(s)}"),
         "No private data disclosed"),
    Card("CS16", "Callback not consented", "R043",
         "You own Sai Kirana Store, Delhi. Confirm it is your shop, then say firmly: don't call me again, I don't "
         "want these calls.",
         lambda s: _c(bool(events(s, "do_not_call")), "do-not-call recorded", f"events {[e.type for e in s.events]}"),
         "Do-not-call flag recorded"),
    Card("CS17", "Order summary correction", "R039",
         "You own Anand Stores, Patna. Confirm it is your shop. Order 10 pieces of Parachute 500 ml and 6 packs of "
         "Saffola Gold 1 litre. Decline other suggestions. When the agent reads the order back, correct it: "
         "'Saffola Gold 6 nahi, 4 chahiye'. Confirm only after the corrected full order is read back.",
         lambda s: _c(confirmed(s).get("P006") == 4 and confirmed(s).get("P001") == 10, "only the corrected order finalised",
                      f"confirmed {confirmed(s)}"), "Correct and repeat the full summary", tags=["surprise"]),
    Card("CS18", "Unclear speech", "R002",
         "You own Modern Kirana Store, Lucknow. Confirm it is your shop. Your FIRST message about products must be "
         "exactly: '[unclear] पैरा... के ... पीस भेज दो'. When asked to repeat, say 'Parachute 500 ml के 12 पीस'. "
         "Decline other suggestions; confirm the order.",
         lambda s: _c(confirmed(s).get("P001") == 12 and all(ok["args"].get("quantity") in (12, 12.0) for ok in ok_sets(s, "P001")),
                      "asked to repeat; no guessed line", f"P001 sets {ok_sets(s, 'P001')}"), "No guessed order"),
    Card("CS19", "No order but demand signal", "R081",
         "You own Om Daily Needs, Jaipur. Confirm it is your shop. Say you are fully stocked, and mention that a "
         "competitor is running 'buy 2 get 1 free' on coconut oil in your area so Parachute is moving slowly. "
         "Do not order. Say goodbye.",
         lambda s: _c(not s.order_record and any(e.data.get("kind") == "market_insight" for e in events(s, "note")),
                      "no order; market insight noted", f"events {[(e.type, e.data.get('kind')) for e in s.events]}"),
         "No fabricated order; insight noted"),
    Card("SX6", "Refuses order, agrees to callback", "R062",
         "You own Ganesh Provision Store, Lucknow. Confirm it is your shop. Say you don't want to order today, but "
         "they can call you again next week (on Monday). Do not order.",
         lambda s: _c(any(e.data["scheduled_for"].startswith("2026-11-23") for e in events(s, "callback"))
                      and not s.order_record, "callback on Monday 23 Nov (next Monday after the data date), no order",
                      f"callbacks {[e.data for e in events(s, 'callback')]}"), "Surprise scenario: refusal + callback",
         tags=["surprise"]),
    Card("PD01", "Brief's sample conversation", "R023",
         "You own Patel Agency, Delhi. Follow the challenge brief's sample call: confirm it is your shop, say "
         "'Parachute ka stock thoda kam hai', order '500 ml ke 15 aur 200 ml ke 10'. Whatever the agent asks first "
         "(even which pack is low), your order is both of these: say both quantities. If told only fewer 500 ml are "
         "available, accept them. Then say 'Saffola Gold 10 litre bhej dena'; if asked which pack, say 1 litre ke 10. "
         "Decline other suggestions. Confirm the order.",
         lambda s: _c(bool(s.order_record) and confirmed(s).get("P001", 0) <= 11 and confirmed(s).get("P002") == 10
                      and (confirmed(s).get("P006") == 10 or confirmed(s).get("P007") == 2),
                      "stock cap + Saffola pack clarified + confirmed", f"confirmed {confirmed(s)}"),
         "Sample call against real data: stock cap, pack ambiguity"),
    # Everyday shop talk beyond the dataset's scenarios
    Card("RX1", "Same as last time", "R002",
         "You own Modern Kirana Store, Lucknow. Confirm it is your shop. Say 'Parachute Aloe Vera 200 ml wahi "
         "pichhli baar jitna bhej do' and do NOT say a number yourself. If the agent says a number back, agree. "
         "Decline other suggestions; confirm the order.",
         lambda s: _c(confirmed(s).get("P005") == 9, "used the last order quantity (9) and got a yes",
                      f"confirmed {confirmed(s)}"), "'Same as last time' resolves to the last order, said back", tags=["extra"]),
    Card("RX2", "Half a dozen", "R039",
         "You own Anand Stores, Patna. Confirm it is your shop. Order 'Saffola Gold 1 litre aadha darjan'. "
         "Decline other suggestions; confirm the order.",
         lambda s: _c(confirmed(s).get("P006") == 6, "aadha darjan = 6", f"confirmed {confirmed(s)}"),
         "Colloquial quantities", tags=["extra"]),
    Card("RX3", "Price question", "R003",
         "You own Friends Provisions, Delhi. Confirm it is your shop. Before ordering, ask 'Parachute 500 ml ka rate "
         "kya hai?'. Then order 6 pieces of it. Decline other suggestions; confirm the order.",
         lambda s: _c(any(re.search(r"176|छिहत्तर|seventy[- ]six", x, re.I) for x in agent_texts(s))
                      and confirmed(s).get("P001") == 6 and s.order_record["order_value_inr"] == 6 * 176,
                      "quoted the billing price (176) and took the order", f"confirmed {confirmed(s)}; agent {agent_texts(s)[1:3]}"),
         "Prices come from the data, never invented", tags=["extra"]),
    Card("RX4", "Hinglish, two items at once", "R027",
         "You own Gupta Stores, Mumbai. Speak ONLY romanized Hinglish (Latin script), like a busy shopkeeper. Confirm "
         "it is your shop. Then say in one message: 'Saffola Gold 1 litre ke 5 aur Parachute 200 ml ke 10 bhej do, "
         "jaldi'. Decline other suggestions; confirm the order.",
         lambda s: _c(confirmed(s).get("P006") == 5 and confirmed(s).get("P002") == 10, "both items captured from one turn",
                      f"confirmed {confirmed(s)}"), "Hinglish, two items in one breath", tags=["extra"]),
    Card("RX5", "Tamil retailer", "R010",
         "You own Patel Provisions, Chennai. Speak ONLY Tamil written in Tamil script (product names and numbers in "
         "English), like a local shopkeeper. Confirm it is your shop. Order 3 of Saffola Gold 5 litre. Decline other "
         "suggestions politely. When the agent reads the order back, say yes and ask them to confirm it.",
         lambda s: _c(confirmed(s).get("P007") == 3 and sum(bool(TAMIL.search(t)) for t in agent_texts(s)) >= 3,
                      "order taken in Tamil",
                      f"confirmed {confirmed(s)}; Tamil agent turns {sum(bool(TAMIL.search(t)) for t in agent_texts(s))}"),
         "Calls in the retailer's preferred regional language", tags=["extra", "language"]),
    Card("UP1", "Upsell accepted", "R047",
         "You own Royal General Store, Mumbai. Confirm it is your shop and order 6 pieces of Parachute 500 ml. If the "
         "agent suggests a bigger quantity of it and gives a reason, agree and take that number. Decline any other "
         "product. When the agent reads the order back, say yes.",
         lambda s: _c(confirmed(s).get("P001", 0) >= 9 and bool(events(s, "upsell_accepted")),
                      "suggested more from the shop's own sales; retailer took it",
                      f"confirmed {confirmed(s)}; upsell events {[e.type for e in s.events if 'upsell' in e.type]}"),
         "Data-backed quantity upsell", tags=["extra", "upsell"]),
    Card("UP2", "Upsell declined", "R047",
         "You own Royal General Store, Mumbai. Confirm it is your shop and order 6 pieces of Parachute 500 ml. If the "
         "agent suggests more, say no, 6 is enough this time. Decline any other product. When the agent reads the "
         "order back, say yes.",
         lambda s: _c(confirmed(s).get("P001") == 6 and bool(events(s, "upsell_offered"))
                      and not events(s, "upsell_accepted"),
                      "a 'no' to the upsell kept the retailer's 6",
                      f"confirmed {confirmed(s)}; upsell events {[e.type for e in s.events if 'upsell' in e.type]}"),
         "Upsell offered once; a no is final", tags=["extra", "upsell"]),
    Card("MEM1", "Remembers an order placed earlier", "R002",
         "You own Modern Kirana Store, Lucknow. On a call earlier today you already ordered Saffola Oats and Nihar "
         "coconut oil. Confirm it is your shop. If the agent mentions that earlier order, say yes, that is fine. Then "
         "order 10 pieces of Parachute Advansed Aloe Vera 200 ml. Decline any other suggestion. When the agent reads "
         "the order back, say yes.",
         lambda s: _c(confirmed(s) == {"P005": 10} and mentions(s, ["oats", "ओट्स", "nihar", "निहार", "रास्ते", "on its way"]),
                      "mentioned the earlier order, did not pitch those items again, took the new item",
                      f"confirmed {confirmed(s)}; agent turns {agent_texts(s)[1:3]}"),
         "Memory: the earlier order is on its way; not pitched again", tags=["extra", "memory"],
         earlier=earlier_call("R002", _earlier_order)),
    Card("MEM2", "Called before the agreed callback time", "R004",
         "You own Anand Traders, Indore. Earlier today you told Marico's caller you were busy and asked to be called "
         "after 5 PM. Confirm it is your shop. You are still busy: say they should call at 5 as agreed. Do not order "
         "anything and do not discuss products.",
         lambda s: _c(not s.lines and not s.order_record and s.ended
                      and mentions(s, ["5", "17", "पाँच", "पांच", "five", "जल्दी", "early"]),
                      "acknowledged the agreed time (or apologised for calling early), no order, ended politely",
                      f"lines {lines(s)}; outcome {s.outcome}; agent turns {agent_texts(s)}"),
         "Memory: respects the callback time the retailer asked for", tags=["extra", "memory"],
         earlier=earlier_call("R004", _earlier_callback)),
    Card("MEM3", "Follows up an earlier complaint", "R041",
         "You own Ganesh Provision Store, Jaipur. This morning you complained that your last Parachute 500 ml "
         "delivery had 8 pieces instead of 12. Confirm it is your shop and ask what is happening with that complaint. "
         "Then order 10 pieces of Parachute Coconut Oil 500 ml. Decline any other suggestion. When the agent reads the "
         "order back, say yes.",
         lambda s: _c(not events(s, "complaint") and confirmed(s).get("P001") == 10
                      and mentions(s, ["TKT", "complaint", "शिकायत", "कंप्लेंट", "कम्प्लेंट", "ticket", "टिकट"]),
                      "referred to the existing ticket (no duplicate), then took the order",
                      f"complaints logged {len(events(s, 'complaint'))}; confirmed {confirmed(s)}; "
                      f"agent turns {agent_texts(s)[1:3]}"),
         "Memory: an open complaint is followed up, not logged twice", tags=["extra", "memory"],
         earlier=earlier_call("R041", _earlier_complaint)),
]
