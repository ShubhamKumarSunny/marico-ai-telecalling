"""Pre-call intelligence: who to call, when, what to recommend, how much, and the one cross-sell.

Everything here is deterministic and explainable - the LLM receives the result as a call brief,
it never computes quantities, stock or prices itself.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import asdict, dataclass, field

from .data import DataStore, HistoryRow, Product, Retailer
from .memory import recall

LEAD_TIME_DAYS = 2          # distributor delivery after order
SAFETY_FACTOR = 1.10        # 10% buffer on the order-up-to level
BASKET_CAP_X_TYPICAL = 1.25  # the core pitch stays close to the retailer's usual order value
MAX_CORE_SKUS = 4           # a 2-3 minute call can comfortably cover ~4 lines

PERSON_NAMES = {"sharma", "gupta", "patel", "kumar", "mohammed", "anand"}
# Ganesh, Krishna, Balaji, Sai, Om, Mahalaxmi, Sri Lakshmi are deity names: "Ganesh ji" would address the
# god, not the shopkeeper. A1/City/Friends/Modern/National/New Bharat/Royal are not names at all.


def salutation(r: Retailer) -> str | None:
    first = r.name.split()[0]
    return f"{first} ji" if first.lower() in PERSON_NAMES else None


@dataclass
class SkuReco:
    sku_id: str
    product: str
    pack_size: str
    brand: str
    last_qty: int
    prev_qty: int
    avg_monthly_qty: int
    days_since: int
    est_on_hand: float
    days_of_cover: float
    suggested_qty: int
    stock_available: int
    stock_status: str
    capped_by_stock: bool
    unit_price: int
    line_value: int
    reason: str


@dataclass
class CrossSell:
    sku_id: str
    product: str
    pack_size: str
    suggested_qty: int
    unit_price: int
    margin_per_unit: int
    stock_available: int
    reason: str
    pitch_hint: str
    source: str             # which signal produced it


@dataclass
class CallBrief:
    retailer_id: str
    retailer_name: str
    salutation: str | None
    city: str
    language: str
    distributor_id: str
    segment: str
    outlet_type: str
    calling_window: str
    do_not_call: bool
    purchase_frequency_days: int
    days_since_last_order: int
    typical_order_value: int
    core: list[SkuReco] = field(default_factory=list)          # lead with these
    also_due: list[SkuReco] = field(default_factory=list)      # mention only if the retailer is open to more
    unavailable_usuals: list[dict] = field(default_factory=list)  # usual SKUs that are out of stock now
    cross_sell: CrossSell | None = None
    cross_sell_label: str = ""
    cross_sell_label_check: str = ""
    core_value: int = 0
    priority_score: float = 0.0
    priority_reason: str = ""
    # memory of earlier calls with this shop (app/memory.py)
    earlier_calls: list[dict] = field(default_factory=list)      # newest first
    already_ordered: list[dict] = field(default_factory=list)    # ordered through an earlier call this cycle
    declined_upsells: list[str] = field(default_factory=list)    # sku_ids: not offered again this cycle
    pending_callback: dict | None = None
    dnc_requested: bool = False
    memory_note: str = ""                                       # short queue badge
    memory_detail: str = ""                                     # one line: what earlier calls left open

    def to_dict(self) -> dict:
        return asdict(self)


def _sku_reco(store: DataStore, r: Retailer, h: HistoryRow, p: Product) -> SkuReco:
    rate = max(h.avg_monthly_qty, 1) / 30.0
    on_hand = max(0.0, h.last_qty - rate * h.days_since)
    cover = on_hand / rate
    horizon = r.purchase_frequency_days + LEAD_TIME_DAYS
    order_up_to = rate * horizon * SAFETY_FACTOR
    need = max(0, math.ceil(order_up_to - on_hand))
    # never push beyond what this retailer has historically bought in one go (+25%)
    hist_cap = math.ceil(max(h.last_qty, h.prev_qty, h.avg_monthly_qty) * 1.25)
    need = min(need, hist_cap)
    st = store.stock_for(r.retailer_id, p.sku_id)
    capped = need > st.available
    qty = min(need, st.available)
    if qty and qty < p.moq:
        qty = p.moq if st.available >= p.moq else 0
    if on_hand <= 0.5:
        why = f"likely out of stock at the shop now (bought {h.last_qty} {h.days_since} days ago, sells ~{h.avg_monthly_qty}/month)"
    else:
        why = f"~{on_hand:.0f} left, lasts ~{cover:.0f} more days; next order cycle is {horizon} days away"
    if capped:
        why += f"; capped at distributor stock {st.available}"
    return SkuReco(
        sku_id=p.sku_id, product=p.product_name, pack_size=p.pack_size, brand=p.brand,
        last_qty=h.last_qty, prev_qty=h.prev_qty, avg_monthly_qty=h.avg_monthly_qty, days_since=h.days_since,
        est_on_hand=round(on_hand, 1), days_of_cover=round(cover, 1), suggested_qty=qty,
        stock_available=st.available, stock_status=st.status, capped_by_stock=capped,
        unit_price=p.price, line_value=qty * p.price, reason=why,
    )


def _peers(store: DataStore, r: Retailer) -> list[Retailer]:
    return [x for x in store.retailers.values()
            if x.retailer_id != r.retailer_id and x.outlet_type == r.outlet_type]


def _penetration(store: DataStore, peers: list[Retailer]) -> dict[str, float]:
    c = Counter(h.sku_id for x in peers for h in store.history.get(x.retailer_id, []))
    n = max(len(peers), 1)
    return {sku: c[sku] / n for sku in store.products}


def _intro_qty(store: DataStore, sku: str, peers: list[Retailer]) -> int:
    q = sorted(h.last_qty for x in peers for h in store.history.get(x.retailer_id, []) if h.sku_id == sku)
    base = q[len(q) // 2] if q else 3
    return max(2, min(6, math.ceil(base / 2)))   # trial quantity: half of what peers usually take, 2-6 units


def _pick_cross_sell(store: DataStore, r: Retailer, hist: dict[str, HistoryRow],
                     also_bought: set[str] = frozenset()) -> tuple[CrossSell | None, str]:
    bought = set(hist) | set(also_bought)
    peers = _peers(store, r)
    pen = _penetration(store, peers)
    label = r.cross_sell_label
    check = ""
    cands: list[tuple[float, str, str, str]] = []   # (score, sku, source, reason)

    def add(sku: str, score: float, source: str, reason: str):
        if sku in bought:
            return
        st = store.stock_for(r.retailer_id, sku)
        if st.available < 2:
            return
        cands.append((score + pen.get(sku, 0) * 2, sku, source, reason))

    if label == "Saffola Gold replenishment":
        if bought & {"P006", "P007"}:
            check = "Label says Saffola Gold replenishment and history confirms it - handled as a replenishment line, not a cross-sell."
        else:
            check = "Label says Saffola Gold replenishment but the retailer has never bought Saffola Gold - treated as a first-time cross-sell."
            add("P006", 3, "label (validated)", "tagged Saffola Gold opportunity; never stocked it")
    elif label == "Parachute 200 ml to 500 ml trade-up":
        if "P002" in bought and "P001" not in bought:
            check = "Trade-up label validated: buys Parachute 200 ml, not 500 ml."
            add("P001", 3.5, "label (validated)", "buys Parachute 200 ml regularly; 500 ml gives better value per ml")
        elif "P001" in bought:
            check = "Trade-up label ignored: retailer already stocks Parachute 500 ml."
        else:
            check = "Trade-up label ignored: retailer does not buy Parachute 200 ml."
    elif label == "Saffola Oats cross-sell":
        oats = bought & {"P009", "P010", "P011"}
        if oats:
            check = "Label says Oats cross-sell, but the retailer already buys oats - looking for the missing oats pack instead."
        for sku in ("P011", "P010", "P009"):
            add(sku, 2.5, "label (adjusted)", "extends the Saffola Oats range already on the shelf")
    elif label == "Livon / Set Wet personal care cross-sell":
        check = "Personal-care label: recommending a Livon/Set Wet SKU the retailer does not stock yet."
        for sku in ("P012", "P013", "P014", "P015"):
            add(sku, 2.5, "label (validated)", "personal-care range gap (Livon / Set Wet)")
    else:
        check = "No cross-sell label - relying on preferred brands and peer patterns."

    bought_brands = {store.products[s].brand for s in bought}
    for brand in r.preferred_brands:
        if brand not in bought_brands:
            for sku, p in store.products.items():
                if p.brand == brand:
                    add(sku, 2.0, "preferred brand never bought", f"{brand} is a preferred brand but has never been ordered")
    for sku in store.products:
        add(sku, 0.5, "peer pattern", f"stocked by {pen.get(sku, 0):.0%} of similar {r.outlet_type.lower()} outlets")

    if not cands:
        return None, check or "No in-stock cross-sell candidate."
    cands.sort(key=lambda c: -c[0])
    score, sku, source, reason = cands[0]
    p = store.products[sku]
    st = store.stock_for(r.retailer_id, sku)
    qty = min(_intro_qty(store, sku, peers), st.available)
    share = pen.get(sku, 0)
    pitch = (f"{share:.0%} of other {r.outlet_type.lower()} outlets in our network (similar shops, not "
             f"necessarily nearby) stock {p.product_name} {p.pack_size}; the retailer earns {p.margin_per_unit} "
             f"rupees margin per unit (MRP {p.mrp}, billing price {p.price}). Suggest a trial of {qty}.")
    return CrossSell(sku_id=sku, product=p.product_name, pack_size=p.pack_size, suggested_qty=qty,
                     unit_price=p.price, margin_per_unit=p.margin_per_unit, stock_available=st.available,
                     reason=reason, pitch_hint=pitch, source=source), check


def build_brief(store: DataStore, retailer_id: str, earlier: list[dict] | None = None) -> CallBrief:
    """earlier: this shop's saved call records, oldest first (app/memory.load_calls)."""
    r = store.retailer(retailer_id)
    hist = store.history_for(retailer_id)
    mem = recall(earlier or [], store.products, store.as_of, r.purchase_frequency_days)
    recos, unavailable = [], []
    for sku, h in hist.items():
        if sku in mem.ordered:      # ordered through an earlier call this cycle: on its way, not pitched again
            continue
        p = store.products[sku]
        st = store.stock_for(retailer_id, sku)
        if st.available == 0:
            unavailable.append({"sku_id": sku, "product": f"{p.product_name} {p.pack_size}", "last_qty": h.last_qty,
                                "note": "out of stock at distributor - do not offer; mention only if asked"})
            continue
        rec = _sku_reco(store, r, h, p)
        if rec.suggested_qty > 0:
            recos.append(rec)
    recos.sort(key=lambda x: (x.days_of_cover, -x.line_value))
    core, also, total = [], [], 0
    cap = r.typical_order_value * BASKET_CAP_X_TYPICAL
    for rec in recos:
        if len(core) < MAX_CORE_SKUS and (total + rec.line_value <= cap or not core):
            core.append(rec)
            total += rec.line_value
        else:
            also.append(rec)
    cross, check = _pick_cross_sell(store, r, hist, set(mem.ordered))
    last_order_days = min([h.days_since for h in hist.values()] + [o["days_ago"] for o in mem.ordered.values()],
                          default=999)

    overdue = last_order_days / max(r.purchase_frequency_days, 1)
    urgency = 1.0 if overdue >= 1 else 0.6 + 0.4 * overdue
    stockouts = sum(1 for x in recos if x.est_on_hand <= 0.5)
    priority = round(min(total, cap) * urgency * (1 + 0.05 * stockouts), 1)
    why = (f"last order {last_order_days} days ago vs usual cycle {r.purchase_frequency_days} days; "
           f"{stockouts} SKUs likely out at the shop; core basket Rs {total:,}")

    return CallBrief(
        retailer_id=r.retailer_id, retailer_name=r.name, salutation=salutation(r), city=r.city,
        language=r.language, distributor_id=r.distributor_id, segment=r.segment, outlet_type=r.outlet_type,
        calling_window=r.calling_window, do_not_call=r.do_not_call,
        purchase_frequency_days=r.purchase_frequency_days, days_since_last_order=last_order_days,
        typical_order_value=r.typical_order_value, core=core, also_due=also, unavailable_usuals=unavailable,
        cross_sell=cross, cross_sell_label=r.cross_sell_label, cross_sell_label_check=check,
        core_value=total, priority_score=priority, priority_reason=why,
        earlier_calls=mem.earlier_calls, already_ordered=list(mem.ordered.values()),
        declined_upsells=sorted(mem.declined_upsells), pending_callback=mem.pending_callback,
        dnc_requested=mem.dnc_requested, memory_note=mem.note, memory_detail=mem.detail,
    )


@dataclass
class QueueEntry:
    retailer_id: str
    retailer_name: str
    city: str
    language: str
    calling_window: str
    action: str              # "call" | "skip"
    reason: str
    priority_score: float
    core_value: int
    due_skus: int
    badge: str = ""          # DNC / memory of earlier calls (Ordered, Callback Mon 17:30, Complaint ...)


def build_queue(store: DataStore, calls: dict[str, list[dict]] | None = None) -> list[QueueEntry]:
    """Today's dialling plan. DNC retailers are excluded before any call is attempted.

    calls: saved call records by retailer (app/memory.load_calls), so earlier calls shape the plan."""
    calls = calls or {}
    out = []
    for rid, r in store.retailers.items():
        if r.do_not_call:
            out.append(QueueEntry(rid, r.name, r.city, r.language, r.calling_window, "skip",
                                  "Do-Not-Call flag set - never dialled", 0, 0, 0, "DNC"))
            continue
        b = build_brief(store, rid, calls.get(rid))
        if b.dnc_requested:
            out.append(QueueEntry(rid, r.name, r.city, r.language, r.calling_window, "skip",
                                  "Asked not to be called again in an earlier call - never dialled", 0, 0, 0, "DNC"))
            continue
        memo = f"{b.memory_detail}; " if b.memory_detail else ""
        due = len(b.core) + len(b.also_due)
        if not store.history.get(rid):           # a store added with no orders on record: call for a first order
            out.append(QueueEntry(rid, r.name, r.city, r.language, r.calling_window, "call",
                                  f"{memo}new store, no orders on record yet - call for a first order", 0, 0, 0,
                                  b.memory_note or "New store"))
            continue
        if due == 0:
            out.append(QueueEntry(rid, r.name, r.city, r.language, r.calling_window, "skip",
                                  f"{memo}nothing due this cycle", 0, 0, 0, b.memory_note or "Nothing due"))
            continue
        out.append(QueueEntry(rid, r.name, r.city, r.language, r.calling_window, "call",
                              memo + b.priority_reason, b.priority_score, b.core_value, due, b.memory_note))
    # call order: by calling-window start, then highest priority first inside the window
    out.sort(key=lambda e: (e.action != "call", store.retailers[e.retailer_id].window[0], -e.priority_score))
    return out

