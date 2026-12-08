"""What the agent remembers about a shop from earlier calls.

Every finished call is saved to outputs/calls/<call_id>.json. Before the next call to the same shop those records are
read back and summarised into the call brief, the way a regular salesman remembers a shop:
  * items ordered through an earlier call this cycle are not pitched again
  * an upsell the shop declined is not offered again
  * an open complaint ticket, a requested callback, or an order left unconfirmed when a call dropped is mentioned
  * a do-not-call request holds after a server restart
The agent sees this only after identity is verified, like the rest of the brief. "Start a clean demo" moves the
records to the archive, which also clears this memory.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

RECENT_CALLS = 3        # earlier calls passed to the agent, newest first
SUMMARY_CHARS = 200

_cache: dict = {}


def load_calls(out_dir: Path) -> dict[str, list[dict]]:
    """Saved call records by retailer, oldest first. Re-read only when the calls folder changes."""
    d = Path(out_dir) / "calls"
    if not d.is_dir():
        return {}
    files = sorted(d.glob("*.json"))
    key = (str(d), d.stat().st_mtime_ns, len(files))
    if _cache.get("key") == key:
        return _cache["calls"]
    by_shop: dict[str, list[tuple]] = {}
    for f in files:
        try:
            c = json.loads(f.read_text())
            saved = f.stat().st_mtime_ns
        except (OSError, ValueError):
            continue
        if c.get("retailer_id"):    # real start time, then save time: two calls can start in the same second
            by_shop.setdefault(c["retailer_id"], []).append((c.get("recorded_at") or "", saved, c))
    by_shop = {rid: [c for *_, c in sorted(rows, key=lambda x: x[:2])] for rid, rows in by_shop.items()}
    _cache.update(key=key, calls=by_shop)
    return by_shop


@dataclass
class Recall:
    earlier_calls: list[dict] = field(default_factory=list)   # newest first, at most RECENT_CALLS
    ordered: dict[str, dict] = field(default_factory=dict)    # sku_id -> what earlier calls this cycle ordered
    declined_upsells: set[str] = field(default_factory=set)   # sku_ids: not offered again this cycle
    pending_callback: dict | None = None
    dnc_requested: bool = False
    note: str = ""          # short label for the dialling queue
    detail: str = ""        # one line for the queue tooltip and "why call now"


def _when(days_ago: int) -> str:
    return "earlier today" if days_ago == 0 else ("yesterday" if days_ago == 1 else f"{days_ago} days ago")


def _item(l: dict) -> dict:
    return {"sku_id": l["sku_id"], "product": f"{l['product_name']} {l['pack_size']}", "qty": l["quantity_units"]}


def _events(c: dict, type_: str) -> list[dict]:
    return [e["data"] for e in c.get("events", []) if e["type"] == type_]


def _declined(c: dict) -> list[dict]:
    accepted = {d["sku_id"] for d in _events(c, "upsell_accepted")}
    return [d for d in _events(c, "upsell_offered") if d["sku_id"] not in accepted]


def _summary(c: dict, products: dict, days_ago: int) -> dict:
    """One earlier call, as the agent and the console see it. Only keys with something to say."""
    out: dict = {"when": _when(days_ago), "outcome": c.get("outcome") or "call dropped"}
    if c.get("identity_verified") is False:
        out["reached_wrong_person"] = True
        return out
    if c.get("order"):
        o = c["order"]
        out["order_placed"] = {"order_id": o["order_id"], "items": [_item(l) for l in o["lines"]],
                               "value_inr": o["order_value_inr"]}
    elif c.get("order_status") == "abandoned" and c.get("cart", {}).get("lines"):
        out["left_unconfirmed"] = [_item(l) for l in c["cart"]["lines"]]
    if tickets := _events(c, "complaint"):
        out["complaints"] = [{"ticket_id": t["ticket_id"], "issue": t["issue"], "details": t.get("details", "")}
                             for t in tickets]
    if cbs := _events(c, "callback"):
        out["callback_requested_for"] = _say_when(cbs[-1]["scheduled_for"])
    if declined := _declined(c):
        out["upsell_declined"] = [{"product": products[d["sku_id"]].display if d["sku_id"] in products else d["sku_id"],
                                   "asked": d["asked"], "suggested": d["suggested"]} for d in declined]
    if notes := _events(c, "note"):
        out["notes"] = [f"{n.get('kind', 'note')}: {n.get('details', '')}"[:SUMMARY_CHARS] for n in notes]
    if esc := [e["reason"] for e in _events(c, "escalation") if not e.get("ticket_id")]:
        out["escalated"] = esc
    if _events(c, "do_not_call"):
        out["asked_not_to_be_called"] = True
    if (s := (c.get("summary") or "").strip()) and s != "Call disconnected.":
        out["agent_summary"] = s[:SUMMARY_CHARS]
    return out


def _say_when(iso: str) -> str:
    t = datetime.fromisoformat(iso)
    return f"{t:%A} {t.day} {t:%B}, {t:%H:%M}"


def recall(calls: list[dict], products: dict, today: date, cycle_days: int) -> Recall:
    """Summarise a shop's earlier calls (oldest first) as of the call date."""
    r = Recall()
    if not calls:
        return r
    rows = []
    for c in calls:
        started = datetime.fromisoformat(c.get("started_at") or c["recorded_at"])
        days_ago = max(0, (today - started.date()).days)
        rows.append((c, days_ago, _summary(c, products, days_ago)))
        r.dnc_requested |= bool(_events(c, "do_not_call"))
        if c.get("identity_verified") is False:
            continue
        this_cycle = days_ago < max(cycle_days, 1)
        if c.get("order") and this_cycle:
            for l in c["order"]["lines"]:
                o = r.ordered.setdefault(l["sku_id"], {**_item(l), "qty": 0, "order_ids": [], "when": _when(days_ago),
                                                       "days_ago": days_ago})
                o["qty"] += l["quantity_units"]
                o["order_ids"].append(c["order"]["order_id"])
        if this_cycle:
            r.declined_upsells |= {d["sku_id"] for d in _declined(c)}
        # A callback stands until a later call comes at or after that time (honoured), places an order, sets another
        # time, or the shop opts out.
        if r.pending_callback and started >= datetime.fromisoformat(r.pending_callback["scheduled_for"]):
            r.pending_callback = None
        if cbs := _events(c, "callback"):
            r.pending_callback = {"scheduled_for": cbs[-1]["scheduled_for"],
                                  "say_it_as": _say_when(cbs[-1]["scheduled_for"]),
                                  "reason": cbs[-1].get("reason", ""), "asked": _when(days_ago)}
        elif c.get("order") or _events(c, "do_not_call"):
            r.pending_callback = None
    r.earlier_calls = [s for _, _, s in reversed(rows)][:RECENT_CALLS]

    last = r.earlier_calls[0]
    open_tickets = [t["ticket_id"] for s in r.earlier_calls for t in s.get("complaints", [])]
    if r.dnc_requested:
        r.note, r.detail = "Opted out", "asked not to be called again in an earlier call"
    elif r.pending_callback:
        t = datetime.fromisoformat(r.pending_callback["scheduled_for"])
        r.note = f"Callback {t:%a %H:%M}"
        r.detail = f"asked {r.pending_callback['asked']} to be called back on {r.pending_callback['say_it_as']}"
    elif open_tickets:
        r.note, r.detail = "Complaint", f"complaint {', '.join(open_tickets)} logged in an earlier call"
    elif r.ordered:
        r.note = "Ordered"
        r.detail = "already ordered this cycle: " + ", ".join(f"{o['product']} x {o['qty']}" for o in r.ordered.values())
    elif "left_unconfirmed" in last:
        r.note, r.detail = "Call dropped", f"last call ({last['when']}) dropped before the order was confirmed"
    else:
        r.note, r.detail = "Called", f"called {last['when']}: {last['outcome'].replace('_', ' ')}"
    return r


def first_mention(earlier_calls: list[dict], already_ordered: list[dict], pending_callback: dict | None,
                  now: datetime) -> str | None:
    """The one thing from earlier calls the agent says right after verification, chosen in code (the model, left to
    itself, said only "thanks for your previous order")."""
    if not earlier_calls:
        return None
    items = lambda xs: ", ".join(f"{i['product']} x {i['qty']}" for i in xs)
    if pending_callback:
        t = pending_callback["say_it_as"]
        if now < datetime.fromisoformat(pending_callback["scheduled_for"]):
            at = datetime.fromisoformat(pending_callback["scheduled_for"])
            return (f"They asked {pending_callback['asked']} to be called back on {t}, and this call is earlier than "
                    f"that: apologise for calling before the agreed time. Unless they have already said they are busy, "
                    f"ask whether now is fine; if not, say you will call at {at:%H:%M} as agreed, and end politely.")
        return f"They asked {pending_callback['asked']} to be called back on {t}: say you are calling back as they asked."
    for c in earlier_calls:
        if c.get("complaints"):
            k = c["complaints"][-1]
            return (f"Their complaint from {c['when']} ({k['issue']}, ticket {k['ticket_id']}) is with the sales "
                    f"officer, who will call them back within 24 hours.")
    last = earlier_calls[0]
    if last.get("left_unconfirmed"):
        return (f"The last call ({last['when']}) dropped before the order was confirmed: {items(last['left_unconfirmed'])}. "
                f"Ask whether to place that order now.")
    if already_ordered:
        return f"Their order from {already_ordered[0]['when']} ({items(already_ordered)}) is on its way to them."
    return None
