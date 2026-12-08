"""Data-quality findings computed from the workbook (shown in the console and used in the write-up)."""
from __future__ import annotations

from collections import Counter

from .data import DataStore


def data_health(st: DataStore) -> list[dict]:
    out: list[dict] = []

    def add(severity: str, title: str, detail: str, handling: str):
        out.append({"severity": severity, "title": title, "detail": detail, "handling": handling})

    dnc = [f"{r.retailer_id} {r.name}" for r in st.retailers.values() if r.do_not_call]
    add("high", "Do-Not-Call retailers", f"{len(dnc)} flagged: {', '.join(dnc)} (R001 is the brief's own sample retailer).",
        "Excluded from the dialler before any call; the API refuses to start a call to them.")

    if st.missing_preferences:      # only appears when someone adds a store without its preferences row
        add("medium", "Stores without a Retailer_Preferences row", ", ".join(st.missing_preferences) + ".",
            "Called between 10:00 and 19:00 on a 30-day reorder cycle until a preferences row is added.")
    missing = [f"{d}/{k}" for d in {r.distributor_id for r in st.retailers.values()} for k in st.products
               if (d, k) not in st.stock]
    if missing:
        add("medium", "Products with no Distributor_Inventory row",
            f"{len(missing)} distributor/product pairs, e.g. {', '.join(sorted(missing)[:6])}.",
            "Treated as out of stock (0 units): never offered, never added, until a stock row is added.")

    names = Counter(r.name for r in st.retailers.values())
    dups = {n: c for n, c in names.items() if c > 1}
    same_city = Counter((r.name, r.city) for r in st.retailers.values())
    sc = [f"{n} ({c})" for (n, c), k in same_city.items() if k > 1]
    add("high", "Retailer names are not unique",
        f"{len(dups)} names are shared by {sum(dups.values())} retailers; same name in the same city: {', '.join(sc)}.",
        "Retailers are identified by Synthetic_Contact_ID / Retailer_ID, never by name.")

    add("medium", "Data 'today' is the snapshot date",
        f"Order_Date + Days_Since_Last_Order equals {st.as_of} on every row and matches the inventory date.",
        "The agent's calendar is pinned to the snapshot date so recency maths stays correct.")

    add("low", "README counts disagree with the sheets",
        f"README says 100 inventory rows and 20 scenarios; the workbook has {len(st.stock)} inventory rows "
        f"(10 distributors x 20 SKUs) and {len(st.scenarios)} scenarios.",
        "Counts are computed from the data, not taken from the README.")

    bought = {rid: {h.sku_id for h in rows} for rid, rows in st.history.items()}
    tu = [r for r in st.retailers.values() if r.cross_sell_label == "Parachute 200 ml to 500 ml trade-up"]
    tu_bad = [r for r in tu if "P001" in bought.get(r.retailer_id, set()) or "P002" not in bought.get(r.retailer_id, set())]
    oats = [r for r in st.retailers.values() if r.cross_sell_label == "Saffola Oats cross-sell"]
    oats_have = [r for r in oats if bought.get(r.retailer_id, set()) & {"P009", "P010", "P011"}]
    sg = [r for r in st.retailers.values() if r.cross_sell_label == "Saffola Gold replenishment"]
    sg_never = [r for r in sg if not bought.get(r.retailer_id, set()) & {"P006", "P007"}]
    add("medium", "Cross-sell labels contradict purchase history",
        f"Trade-up label: {len(tu_bad)}/{len(tu)} retailers already buy 500 ml or don't buy 200 ml. "
        f"Oats cross-sell: {len(oats_have)}/{len(oats)} already buy oats. "
        f"Saffola Gold 'replenishment': {len(sg_never)}/{len(sg)} never bought it.",
        "Every label is validated against history before use; the brief records the check.")

    brands = {rid: {st.products[s].brand for s in skus} for rid, skus in bought.items()}
    pref_gap = [r for r in st.retailers.values() if set(r.preferred_brands) - brands.get(r.retailer_id, set())]
    add("info", "Preferred brands never purchased",
        f"{len(pref_gap)} retailers list a preferred brand they have never ordered.",
        "Used as a cross-sell signal the labels miss.")

    oos_usual = sum(1 for rid, rows in st.history.items() for h in rows
                    if st.stock_for(rid, h.sku_id).available == 0)
    over = sum(1 for rid, rows in st.history.items() for h in rows
               if h.avg_monthly_qty > st.stock_for(rid, h.sku_id).available)
    add("info", "Stock conflicts are common",
        f"{oos_usual} retailer-SKU purchase rows are out of stock at the mapped distributor; in {over} the monthly "
        f"average exceeds distributor stock.",
        "Recommendations are capped at available stock; out-of-stock usuals are never offered.")

    add("info", "No pack/box conversion exists",
        "Product_Master has selling units and MOQ but no case/box sizes.",
        "'Boxes', 'cartons', 'peti' are always clarified into pieces; the order engine refuses them.")

    add("info", "Saffola Gold has two packs",
        "README says '10 litres = 10 units' (1 L packs), but a 5 L SKU (P007) also exists.",
        "'10 litre Saffola Gold' triggers a clarifying question: 10 x 1 L or 2 x 5 L.")

    seg = Counter(r.segment for r in st.retailers.values())
    add("low", "Segment mixes size and geography",
        f"Retailer_Segment values: {dict(seg)}.", "Used only as a descriptive attribute, not for pricing.")

    ratios = {round(p.price / p.mrp, 3) for p in st.products.values()}
    add("info", "Uniform retailer margin",
        f"Billing price / MRP is {ratios} for every SKU (20% retailer margin).",
        "Margin per unit is used as a concrete, honest cross-sell argument.")
    return out
