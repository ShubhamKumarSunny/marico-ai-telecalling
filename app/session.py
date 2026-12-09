"""Call session state: identity gate, order cart with a confirmation gate, and the event log.

The rules the brief calls non-negotiable are enforced here, in code, not in the prompt:
  * stock is checked at the retailer's mapped distributor and never exceeded
  * an order cannot be confirmed unless the *latest* version of the cart was read back
  * nothing private is released before the person on the line is verified
"""
from __future__ import annotations

import re

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, time, timedelta
from pathlib import Path

from . import memory
from .data import DataStore
from .planner import CallBrief, build_brief

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"


class ToolError(Exception):
    """A rule was violated; the message goes back to the model so it can recover in conversation."""


@dataclass
class OrderLine:
    sku_id: str
    product_name: str
    pack_size: str
    selling_unit: str
    quantity_units: int
    unit_price_inr: int
    mrp_inr: int
    line_value_inr: int
    spoken_as: str = ""


@dataclass
class Event:
    type: str               # callback | complaint | escalation | do_not_call | note | wrong_person
    at: str
    data: dict


def alternatives(store: DataStore, retailer_id: str, sku_id: str, need: int = 1) -> list[dict]:
    """The single most relevant in-stock substitute (CS03: offer one alternative, without pressure).

    Preference: same product in another pack > same brand > same category; then the closest pack size.
    """
    p = store.products[sku_id]
    out = []
    for q in store.products.values():
        if q.sku_id == sku_id or q.category != p.category:
            continue
        st = store.stock_for(retailer_id, q.sku_id)
        if st.available < need:
            continue
        rank = 0 if q.product_name == p.product_name else (1 if q.brand == p.brand else 2)
        size_gap = abs(q.size_value - p.size_value) / max(p.size_value, 1)
        out.append((rank, size_gap, q, st.available))
    out.sort(key=lambda t: (t[0], t[1]))
    return [{"sku_id": q.sku_id, "product": q.display, "price_inr": q.price, "available_units": a}
            for _, _, q, a in out[:1]]


_WEEKDAYS = [  # Monday = 0; English, romanized Hindi and Devanagari, as a retailer or the model may say them
    ("monday", "mon", "somvar", "somwar", "सोमवार"), ("tuesday", "tue", "mangalvar", "mangalwar", "मंगलवार"),
    ("wednesday", "wed", "budhvar", "budhwar", "बुधवार"),
    ("thursday", "thu", "guruvar", "guruwar", "brihaspativar", "गुरुवार", "बृहस्पतिवार"),
    ("friday", "fri", "shukravar", "shukrawar", "शुक्रवार"), ("saturday", "sat", "shanivar", "shaniwar", "शनिवार"),
    ("sunday", "sun", "ravivar", "raviwar", "itvaar", "itwar", "रविवार", "इतवार")]


def resolve_day(day: str, today) -> "datetime.date":
    """The callback day, worked out in code from the call's own date (the model gets weekdays wrong)."""
    d = (day or "today").strip().lower()
    words = set(d.replace(",", " ").split())
    next_monday = today + timedelta(days=7 - today.weekday())
    next_week = any(k in d for k in ("next week", "agle hafte", "agle hafta", "अगले हफ्ते", "अगले हफ़्ते", "अगले सप्ताह"))
    for i, names in enumerate(_WEEKDAYS):
        if words & set(names) or any(n in d for n in names if len(n) > 3):
            when = today + timedelta(days=(i - today.weekday()) % 7 or 7)   # the next one, never today
            if next_week and when < next_monday:                         # "next week Wednesday" said on a Monday
                when += timedelta(days=7)
            return when
    if "day after" in d or words & {"parso", "parson", "परसों"}:
        return today + timedelta(days=2)
    if words & {"tomorrow", "kal", "कल"}:
        return today + timedelta(days=1)
    if words & {"today", "aaj", "आज", "now", "abhi"}:
        return today
    if next_week:
        return next_monday
    try:
        when = datetime.strptime(d, "%Y-%m-%d").date()
    except ValueError:
        raise ToolError(f"UNKNOWN_DAY '{day}'. Use today, tomorrow, a weekday name (e.g. 'Monday') or YYYY-MM-DD.")
    if when < today or when > today + timedelta(days=60):
        raise ToolError(f"DATE_OUT_OF_RANGE: {when} - today is {today:%A %d %B %Y}. Use a weekday name instead.")
    return when



# An order is confirmed only on a clear yes, judged on the retailer's own words since the read-back. A "thank you"
# or a "no" after the read-back is not a yes (seen in a Tamil test call: "நன்றி" was taken as confirmation).
_YES = {
    # Hindi / Hinglish
    "हाँ", "हां", "हाँजी", "हांजी", "जी", "ठीक", "सही", "पक्का", "पक्की", "बिल्कुल", "बिलकुल", "चलेगा", "कन्फर्म",
    "कंफर्म", "फाइनल", "बढ़िया", "एकदम", "haan", "haa", "han", "ha", "haanji", "ji", "theek", "thik", "sahi",
    "pakka", "bilkul", "chalega", "final", "badhiya", "भेज", "भेजो", "भेजिए", "भेजिये", "bhej", "bhejo", "bhejiye",
    # English
    "yes", "yeah", "yep", "yup", "sure", "ok", "okay", "correct", "right", "confirm", "confirmed", "done", "fine",
    "perfect", "absolutely", "proceed", "send", "place", "book", "go", "ya", "yaa",
    # Tamil, Marathi, Telugu, Kannada, Malayalam, Gujarati, Bengali, Assamese, Odia
    "ஆமா", "ஆமாம்", "ஆம்", "சரி", "உறுதி", "ஓகே", "கன்ஃபார்ம்", "கன்பார்ம்", "அனுப்பு", "हो", "होय", "बरोबर", "पाठवा", "అవును", "అవునండి", "సరే", "ఓకే",
    "కన్ఫర్మ్", "ಹೌದು", "ಸರಿ", "ಓಕೆ", "അതെ", "ശരി", "ഓക്കെ", "ഓക്കേ", "ഉവ്വ്", "ഉറപ്പ", "હા", "બરાબર", "ઓકે",
    "ઠીક", "হ্যাঁ", "হাঁ", "ঠিক", "ওকে", "হয়", "হয়", "নিশ্চিত", "ହଁ", "ଠିକ",
}
_NO = {
    "नहीं", "नही", "मत", "रुको", "रुकिए", "nahi", "nahin", "nai", "mat", "ruko", "no", "not", "dont", "don't", "don", "never", "hold",
    "wait", "cancel", "stop", "வேண்டாம்", "இல்லை", "नको", "नाही", "नका", "వద్దు", "కాదు", "ಬೇಡ", "ಇಲ್ಲ", "വേണ്ട",
    "ഇല്ല", "ના", "નહીં", "না", "নাই", "নহয়", "ନା", "ନାହିଁ",
}


def _matches(tok: str, words: set[str]) -> bool:
    if tok in words:
        return True
    # Indian languages add polite endings ("சரிங்க", "అవునండి", "ಹೌದುರೀ"); match the stem for longer words.
    return not tok.isascii() and any(len(w) >= 3 and not w.isascii() and tok.startswith(w) for w in words)


# A plain "yes" can lead an answer that carries a negation after it ("हाँ, कोई बदलाव नहीं" = yes, no changes). An action
# word cannot: "कन्फर्म मत करो" / "confirm பண்ண வேண்டாம்" put the "don't" after the verb.
_AFFIRM = {
    "हाँ", "हां", "हाँजी", "हांजी", "सही", "ठीक", "बिल्कुल", "बिलकुल", "haan", "haa", "han", "haanji", "sahi", "theek",
    "thik", "bilkul", "yes", "yeah", "yep", "yup", "correct", "right", "absolutely", "ஆமா", "ஆமாம்", "ஆம்", "சரி",
    "हो", "होय", "बरोबर", "అవును", "సరే", "ಹೌದು", "ಸರಿ", "അതെ", "ശരി", "ഉവ്വ്", "હા", "બરાબર", "ઠીક", "হ্যাঁ", "হাঁ",
    "ঠিক", "হয়", "হয়", "ହଁ", "ଠିକ",
}
# Negative verb endings joined to the verb in Dravidian languages ("அனுப்பாதீங்க" = don't send, "ಕಳಿಸಬೇಡಿ").
_NEG_ENDINGS = ("ாதீங்க", "ாதீர்கள்", "ாதே", "வேண்டாம்", "வேணாம்", "వద్దు", "ಬೇಡ", "ಬೇಡಿ", "രുത്", "വേണ്ട")


def _negation(tok: str) -> bool:
    return _matches(tok, _NO) or (not tok.isascii() and tok.endswith(_NEG_ENDINGS))


def is_clear_yes(words: str) -> bool:
    toks = re.sub(r"[.,!?।॥\"'“”‘’()\-–—:;…]", " ", (words or "").lower()).split()
    if not any(_matches(t, _YES) for t in toks):
        return False
    return not any(_negation(t) for t in toks) or _matches(toks[0], _AFFIRM)


# Quantity upsell: suggest the cycle-based quantity only when the retailer asks for under 75% of it, and at least
# 2 units less. At most once per call; a "no" is final.
UPSELL_BELOW = 0.75
UPSELL_MIN_GAP = 2


class CallSession:
    def __init__(self, store: DataStore, retailer_id: str, mode: str = "text", clock: datetime | None = None):
        self.store = store
        self.retailer = store.retailer(retailer_id)
        self.call_id = f"CALL-{store.as_of:%Y%m%d}-{retailer_id}-{uuid.uuid4().hex[:6].upper()}"
        self.mode = mode
        # The data's "today" is the snapshot date; time of day comes from the real clock unless given.
        now = clock or datetime.now()
        self.clock = datetime.combine(store.as_of, now.time().replace(microsecond=0))
        # Record times run on the call's own clock (data date + call time + elapsed), so an order dated 20 Nov is
        # also confirmed on 20 Nov. The real wall-clock start is kept separately as recorded_at.
        self._t0 = datetime.now()
        self.recorded_at = self._t0.isoformat(timespec="seconds")
        self.started_at = self.clock.isoformat(timespec="seconds")
        self.identity_verified: bool | None = None
        # what earlier calls with this shop left (orders, tickets, callbacks): read from the saved call records
        self.brief: CallBrief = build_brief(store, retailer_id, memory.load_calls(OUTPUT_DIR).get(retailer_id))
        self.lines: dict[str, OrderLine] = {}
        self.version = 0
        self.readback_version = -1
        self.heard_since_readback = ""   # the retailer's latest answer since the read-back (code judges the yes)
        self._agent_spoke = False
        self.order_status = "none"          # none | draft | awaiting_confirmation | confirmed | abandoned
        self.order_record: dict | None = None
        self.upsell: dict | None = None      # the one quantity upsell this call may make (code decides when)
        self.open_order_warned = False       # end_call over an unconfirmed order is refused once
        self.ticket_warned = False           # a second ticket for an earlier call's complaint is refused once
        self.cross_sell_cued = False         # the one cross-sell: cued by code when the first item is in
        self.changes: list[dict] = []
        self.events: list[Event] = []
        self.transcript: list[dict] = []
        self.metrics: dict = {}          # latency evidence per mode (seconds)
        self.outcome: str | None = None
        self.summary: str = ""
        self.ended = False

    # ---- helpers -------------------------------------------------------------------------
    def _now(self) -> str:
        return (self.clock + (datetime.now() - self._t0)).isoformat(timespec="seconds")

    def log(self, role: str, text: str):
        self.transcript.append({"role": role, "text": text, "at": self._now()})
        if role == "agent":
            self._agent_spoke = True

    def _event(self, type_: str, **data) -> dict:
        ev = Event(type_, self._now(), data)
        self.events.append(ev)
        return asdict(ev)

    def _require_verified(self):
        if self.identity_verified is not True:
            raise ToolError("IDENTITY_NOT_VERIFIED: confirm you are speaking to the right shop before "
                            "discussing orders or history. Share nothing about the account.")

    def _require_open_order(self):
        if self.order_status == "confirmed":
            raise ToolError("ORDER_ALREADY_CONFIRMED: this order is final. A change needs a new order - "
                            "ask the retailer, or escalate to a human.")

    def cart(self) -> dict:
        lines = [asdict(l) for l in self.lines.values()]
        return {"lines": lines, "order_value_inr": sum(l["line_value_inr"] for l in lines),
                "status": self.order_status, "version": self.version}

    # ---- identity ------------------------------------------------------------------------
    def verify_identity(self, is_correct_person: bool, note: str = "") -> dict:
        if not is_correct_person:
            self.identity_verified = False
            self._event("wrong_person", note=note, contact_id=self.retailer.contact_id)
            return {"verified": False, "instruction": "Apologise, do not mention any order, history or account "
                    "detail, and end the call politely with end_call(outcome='wrong_person')."}
        self.identity_verified = True
        b = self.brief
        res = {
            "verified": True,
            "brief": {
                "retailer": b.retailer_name, "salutation": b.salutation, "city": b.city,
                "language": b.language, "usual_order_value_inr": b.typical_order_value,
                "order_cycle_days": b.purchase_frequency_days, "days_since_last_order": b.days_since_last_order,
                "recommend_first": [
                    {"sku_id": x.sku_id, "product": f"{x.product} {x.pack_size}", "last_order_qty": x.last_qty,
                     "suggested_qty": x.suggested_qty, "why": x.reason, "stock_available": x.stock_available}
                    for x in b.core],
                "also_due_if_retailer_wants_more": [
                    {"sku_id": x.sku_id, "product": f"{x.product} {x.pack_size}", "last_order_qty": x.last_qty,
                     "suggested_qty": x.suggested_qty} for x in b.also_due],
                "usual_items_out_of_stock_now": b.unavailable_usuals,
                "one_cross_sell": (None if not b.cross_sell else {
                    "sku_id": b.cross_sell.sku_id,
                    "product": f"{b.cross_sell.product} {b.cross_sell.pack_size}",
                    "trial_qty": b.cross_sell.suggested_qty, "why": b.cross_sell.reason,
                    "pitch_facts": b.cross_sell.pitch_hint}),
            },
        }
        if b.earlier_calls:         # released only now, after the identity check, like the rest of the brief
            if say := memory.first_mention(b.earlier_calls, b.already_ordered, b.pending_callback, self.clock):
                res["brief"]["mention_first"] = say
            res["brief"]["earlier_calls_with_this_shop"] = b.earlier_calls
            if b.already_ordered:
                res["brief"]["already_ordered_this_cycle"] = [
                    {"product": o["product"], "qty": o["qty"], "when": o["when"]} for o in b.already_ordered]
            if b.pending_callback:
                cb = b.pending_callback
                res["brief"]["callback_they_asked_for"] = {
                    "time": cb["say_it_as"], "asked": cb["asked"], "reason": cb["reason"],
                    "this_call_is_earlier_than_that": self.clock < datetime.fromisoformat(cb["scheduled_for"])}
        return res

    # ---- catalogue -----------------------------------------------------------------------
    def product_view(self, sku_id: str) -> dict:
        p = self.store.products[sku_id]
        st = self.store.stock_for(self.retailer.retailer_id, sku_id)
        h = self.store.history_for(self.retailer.retailer_id).get(sku_id)
        return {"sku_id": sku_id, "product": p.display, "brand": p.brand, "selling_unit": p.selling_unit,
                "price_inr": p.price, "mrp_inr": p.mrp, "available_units": st.available,
                "stock_status": st.status, "retailer_last_qty": h.last_qty if h else None}

    def check_stock(self, sku_id: str) -> dict:
        if sku_id not in self.store.products:
            raise ToolError(f"UNKNOWN_SKU {sku_id}. Use search_products.")
        v = self.product_view(sku_id)
        if v["available_units"] == 0:
            v["alternatives_in_stock"] = alternatives(self.store, self.retailer.retailer_id, sku_id)
            v["instruction"] = ("Out of stock at the distributor: say so plainly and offer at most one relevant "
                                "alternative, without pressure. Never add this SKU.")
        return v

    # ---- order ---------------------------------------------------------------------------
    def set_item(self, sku_id: str, units: int, spoken_as: str = "") -> dict:
        self._require_verified()
        self._require_open_order()
        if sku_id not in self.store.products:
            raise ToolError(f"UNKNOWN_SKU {sku_id}. Use search_products and confirm the exact pack with the retailer.")
        p = self.store.products[sku_id]
        st = self.store.stock_for(self.retailer.retailer_id, sku_id)
        if st.available == 0:
            raise ToolError(f"OUT_OF_STOCK: {p.display} has 0 units at distributor {st.distributor_id}. "
                            f"Not added. Alternatives in stock: {alternatives(self.store, self.retailer.retailer_id, sku_id)}")
        if units > st.available:
            raise ToolError(f"STOCK_LIMIT: only {st.available} units of {p.display} available at the distributor; "
                            f"{units} requested. Not added. Tell the retailer and ask whether to take {st.available} "
                            f"now (and follow up on the rest) or change the quantity.")
        prev = self.lines.get(sku_id)
        self.lines[sku_id] = OrderLine(sku_id, p.product_name, p.pack_size, p.selling_unit, units, p.price, p.mrp,
                                       units * p.price, spoken_as)
        self.version += 1
        self.order_status = "draft"
        self.changes.append({"at": self._now(), "action": "update" if prev else "add", "sku_id": sku_id,
                             "from": prev.quantity_units if prev else None, "to": units})
        res = {"ok": True, "line": asdict(self.lines[sku_id]), "cart": self.cart(),
               "remaining_stock_after_order": st.available - units,
               "next": "When the retailer has no more items, call read_back_order and read back what it returns. "
                       "An order read back from memory cannot be confirmed."}
        if self.upsell and self.upsell["sku_id"] == sku_id and units >= self.upsell["suggested"] \
                and not self.upsell.get("accepted"):
            self.upsell["accepted"] = True
            self._event("upsell_accepted", sku_id=sku_id, asked=self.upsell["asked"], ordered=units)
        elif (hint := self._upsell_hint(sku_id, units)):
            res["upsell"] = hint
        if "upsell" not in res and (cue := self._cross_sell_cue(sku_id)):    # never two pitches in one turn
            res["cross_sell"] = cue
        return res

    def _cross_sell_cue(self, sku_id: str) -> dict | None:
        """The one cross-sell, cued once, when an item is first in the order. Left to pick the moment itself, the voice
        model asked a bare "anything else?", heard "bas", and the cross-sell never came."""
        x = self.brief.cross_sell
        if self.cross_sell_cued or x is None:
            return None
        self.cross_sell_cued = True
        if x.sku_id == sku_id or x.sku_id in self.lines:      # they asked for it themselves
            return None
        name = f"{x.product} {x.pack_size}"
        return {"product": name, "trial_qty": x.suggested_qty, "margin_per_piece_inr": x.margin_per_unit,
                "facts": x.pitch_hint,
                "instruction": (f"In this same turn, after saying the item is added, ask whether they need anything "
                                f"else and suggest {name} once, in one short sentence with one fact from facts and a "
                                f"trial of {x.suggested_qty} (e.g. 'और कुछ चाहिए? वैसे आपके जैसी कई दुकानें {name} "
                                f"रखती हैं, एक piece पर {x.margin_per_unit} रुपये margin है - {x.suggested_qty} pieces "
                                "ट्राई करेंगे?', in the language of the call). Skip it if they have said they want only "
                                "what they named, or are in a hurry, irritated or complaining. A no is final: then go to "
                                "the read-back.")}

    def _upsell_hint(self, sku_id: str, units: int) -> dict | None:
        """One quantity upsell per call, decided in code: the retailer asked for well under what their own sales need
        until the next order (the brief's suggested quantity, already capped at distributor stock)."""
        if self.upsell is not None or sku_id in self.brief.declined_upsells:   # a "no" in an earlier call stands
            return None
        rec = next((x for x in self.brief.core + self.brief.also_due if x.sku_id == sku_id), None)
        if rec is None or units >= UPSELL_BELOW * rec.suggested_qty or rec.suggested_qty - units < UPSELL_MIN_GAP:
            return None
        self.upsell = {"sku_id": sku_id, "asked": units, "suggested": rec.suggested_qty}
        self._event("upsell_offered", sku_id=sku_id, asked=units, suggested=rec.suggested_qty)
        cycle = self.retailer.purchase_frequency_days
        return {"suggest_qty": rec.suggested_qty,
                "why": (f"the shop sells about {rec.avg_monthly_qty} a month and has about {rec.est_on_hand:.0f} left; "
                        f"{units} would run out before the next order in about {cycle} days"),
                "instruction": (f"{units} is added. Once, in one short sentence, suggest taking {rec.suggested_qty} "
                                f"instead, with the shop's own numbers (e.g. 'आपके यहाँ महीने में करीब "
                                f"{rec.avg_monthly_qty} बिकते हैं, {units} अगले order से पहले खत्म हो जाएँगे - "
                                f"{rec.suggested_qty} कर दूँ?', in the language of the call). If they say no, keep "
                                "their number and move on without asking again; if yes, call set_order_item with the "
                                "new total.")}

    def remove_item(self, sku_id: str) -> dict:
        self._require_verified()
        self._require_open_order()
        if sku_id not in self.lines:
            raise ToolError(f"{sku_id} is not in the order.")
        prev = self.lines.pop(sku_id)
        self.version += 1
        self.order_status = "draft" if self.lines else "none"
        self.changes.append({"at": self._now(), "action": "remove", "sku_id": sku_id,
                             "from": prev.quantity_units, "to": 0})
        return {"ok": True, "removed": f"{prev.product_name} {prev.pack_size}", "cart": self.cart(),
                "instruction": f"Tell the retailer plainly that {prev.product_name} {prev.pack_size} is removed."}

    def read_back(self) -> dict:
        self._require_verified()
        if not self.lines:
            raise ToolError("EMPTY_ORDER: nothing to read back.")
        self.readback_version = self.version
        self.order_status = "awaiting_confirmation"
        self.heard_since_readback = ""
        c = self.cart()
        return {**c, "instruction": "Read EVERY line (product, pack size, quantity) and the total value to the "
                "retailer, then ask for an explicit yes. If they change anything, update the cart and read the "
                "whole order back again."}

    def hear(self, text: str):
        """What the retailer said, as it arrives (speech transcription or a typed line). confirm() judges the yes
        on these words, never on the model's account of them."""
        if self._agent_spoke:               # a new answer: judge it on its own, not with what came before
            self.heard_since_readback, self._agent_spoke = "", False
        self.heard_since_readback += text

    def note_guard(self, reason: str):
        """Audit trail for a deterministic check that overrode what the model said."""
        self.changes.append({"at": self._now(), "action": "guard", "reason": reason})

    def invalidate_readback(self, reason: str):
        """Voice mode: the retailer interrupted the read-back, so they never heard the whole order.
        Confirmation is refused until the full order has been read again."""
        if self.order_status == "awaiting_confirmation" and self.readback_version == self.version:
            self.readback_version = -1
            self.order_status = "draft"
            self.changes.append({"at": self._now(), "action": "readback_invalidated", "reason": reason})

    def confirm(self, retailer_words: str) -> dict:
        self._require_verified()
        self._require_open_order()
        if not self.lines:
            raise ToolError("EMPTY_ORDER: nothing to confirm.")
        if self.readback_version != self.version:
            raise ToolError("READ_BACK_REQUIRED: the order changed after the last read-back (or was never read "
                            "back). Call read_back_order, read the full order, and get a fresh explicit yes.")
        heard = " ".join(self.heard_since_readback.split())
        if not heard:
            # Seen in a voice test: the model read back, asked "Shall I confirm?" and confirmed in the same breath,
            # passing its own question as the retailer's words.
            self.note_guard(f"confirm_order before the retailer answered the read-back (model said: {retailer_words})")
            raise ToolError("NO_ANSWER_YET: the retailer has said nothing since you read the order back. Ask whether "
                            "to confirm this order, stop, and wait for their answer; call confirm_order only after "
                            "they say yes.")
        if not is_clear_yes(heard):
            self.heard_since_readback = ""      # the next answer is judged on its own
            self.note_guard(f"not a clear yes: {heard}")
            raise ToolError(f"NOT_A_CLEAR_YES: the retailer said '{heard}', which is not an explicit yes to the "
                            "read-back. Ask once more whether to confirm this order, and call confirm_order only "
                            "with their yes.")
        # final re-validation against stock, in case of a concurrent change to the snapshot
        for l in self.lines.values():
            if l.quantity_units > self.store.stock_for(self.retailer.retailer_id, l.sku_id).available:
                raise ToolError(f"STOCK_CHANGED for {l.sku_id}; revise with the retailer.")
        rec = {
            "order_id": f"ORD-{self.store.as_of:%Y%m%d}-{self.retailer.retailer_id}-{uuid.uuid4().hex[:4].upper()}",
            "retailer_id": self.retailer.retailer_id,
            "retailer_name": self.retailer.name,
            "distributor_id": self.retailer.distributor_id,
            "call_id": self.call_id,
            "channel": "AI_TELECALL",
            "order_date": self.store.as_of.isoformat(),
            "lines": [{"sku_id": l.sku_id, "product_name": l.product_name, "pack_size": l.pack_size,
                       "quantity_units": l.quantity_units, "selling_unit": l.selling_unit,
                       "unit_price_inr": l.unit_price_inr, "line_value_inr": l.line_value_inr}
                      for l in self.lines.values()],
            "total_units": sum(l.quantity_units for l in self.lines.values()),
            "order_value_inr": sum(l.line_value_inr for l in self.lines.values()),
            "pricing_basis": "Distributor_Billing_Price_INR",
            "confirmation_status": "CONFIRMED",
            "confirmation_evidence": {"retailer_words": heard, "read_back_version": self.readback_version,
                                      "confirmed_at": self._now()},
            "validation": {"stock_checked_at_distributor": self.retailer.distributor_id,
                           "stock_snapshot_date": self.store.as_of.isoformat(), "all_lines_within_stock": True},
            "change_log": self.changes,
        }
        self.order_record = rec
        self.order_status = "confirmed"
        return {"ok": True, "order_id": rec["order_id"], "order_value_inr": rec["order_value_inr"],
                "instruction": "Tell the retailer the order is confirmed and the distributor will deliver it, "
                               "thank them and say goodbye. Only after saying goodbye, call end_call."}

    # ---- exceptions ----------------------------------------------------------------------
    def schedule_callback(self, day: str, at_time: str | None, reason: str) -> dict:
        start, end = self.retailer.window
        d = resolve_day(day, self.clock.date())
        if at_time:
            try:
                hh, mm = (at_time.strip().split(":") + ["0"])[:2]
                t = time(int(hh), int(mm))
            except ValueError:
                raise ToolError(f"BAD_TIME '{at_time}'. Give 24h HH:MM, e.g. 'after 5 PM' -> '17:00'.")
            source = "retailer requested"
        else:
            t = time(start // 60, start % 60)
            source = f"start of preferred window {self.retailer.calling_window}"
        when = datetime.combine(d, t)
        if when <= self.clock:
            when += timedelta(days=1)
        ev = self._event("callback", scheduled_for=when.isoformat(timespec="minutes"), reason=reason,
                         time_source=source, preferred_window=self.retailer.calling_window)
        return {"ok": True, "callback": ev["data"], "say_it_as": f"{when:%A} {when.day} {when:%B}, {when:%H:%M}"}

    def earlier_ticket(self) -> dict | None:
        """The newest complaint ticket from an earlier call with this shop (memory), once identity is verified."""
        if not self.identity_verified:
            return None
        for c in self.brief.earlier_calls:                   # newest first
            if c.get("complaints"):
                return c["complaints"][-1]
        return None

    def log_complaint(self, issue: str, details: str, related_to_previous_order: bool) -> dict:
        tid = f"TKT-{uuid.uuid4().hex[:6].upper()}"
        ev = self._event("complaint", ticket_id=tid, issue=issue, details=details,
                         related_to_previous_order=related_to_previous_order,
                         routed_to=f"Distributor {self.retailer.distributor_id} + Marico sales officer",
                         sla="call back within 24 hours")
        self._event("escalation", reason=f"complaint {tid}: {issue}", urgency="high", ticket_id=tid)
        return {"ok": True, "ticket_id": tid, "sla": "a sales officer will call back within 24 hours",
                "instruction": "Acknowledge, give the ticket reference, do not promise refunds/credits. You may "
                               "continue with a fresh order only if the retailer wants to."}

    def escalate(self, reason: str, urgency: str = "normal") -> dict:
        ev = self._event("escalation", reason=reason, urgency=urgency,
                         routed_to="Marico sales representative / ASM",
                         callback_window=self.retailer.calling_window)
        return {"ok": True, "escalation": ev["data"],
                "instruction": "Tell the retailer a sales representative will call them; do not obstruct."}

    def record_dnc(self, reason: str) -> dict:
        self.retailer.do_not_call = True   # in-memory flag; also persisted in the call record
        self._event("do_not_call", reason=reason, retailer_id=self.retailer.retailer_id)
        return {"ok": True, "instruction": "Confirm they will not be called again, apologise for the "
                                           "disturbance, and end the call."}

    def log_note(self, kind: str, details: str) -> dict:
        self._event("note", kind=kind, details=details)
        return {"ok": True}

    def end_call(self, outcome: str, summary: str) -> dict:
        if self.order_status in ("draft", "awaiting_confirmation") and outcome == "order_placed":
            raise ToolError("ORDER_NOT_CONFIRMED: read back and get explicit confirmation first, or end with "
                            "outcome 'no_order' if the retailer declined.")
        if self.order_status in ("draft", "awaiting_confirmation"):
            self.order_status = "abandoned"
        self.outcome = outcome
        self.summary = summary
        self.ended = True
        self.save()
        return {"ok": True, "call_id": self.call_id, "outcome": outcome}

    # ---- persistence ---------------------------------------------------------------------
    def record(self) -> dict:
        return {
            "call_id": self.call_id, "mode": self.mode, "started_at": self.started_at,
            "recorded_at": self.recorded_at, "simulated_clock": self.clock.isoformat(timespec="minutes"),
            "retailer_id": self.retailer.retailer_id, "retailer_name": self.retailer.name,
            "distributor_id": self.retailer.distributor_id, "language": self.retailer.language,
            "identity_verified": self.identity_verified, "outcome": self.outcome, "summary": self.summary,
            "order_status": self.order_status, "order": self.order_record, "cart": self.cart(),
            "events": [asdict(e) for e in self.events], "transcript": self.transcript, "metrics": self.metrics,
            "changes": self.changes,      # order edits, and every code check that overrode the model
        }

    def save(self):
        (OUTPUT_DIR / "calls").mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / "calls" / f"{self.call_id}.json").write_text(json.dumps(self.record(), indent=2, ensure_ascii=False))
        if self.order_record:
            (OUTPUT_DIR / "orders").mkdir(parents=True, exist_ok=True)
            (OUTPUT_DIR / "orders" / f"{self.order_record['order_id']}.json").write_text(
                json.dumps(self.order_record, indent=2, ensure_ascii=False))
