"""Product resolution and unit normalisation.

Design rule: these functions never guess. When a phrase maps to more than one SKU, or a unit
has no known conversion (boxes, cartons, peti), they say so and hand a clarifying question back
to the conversation layer.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .data import DataStore, Product

# --- vocabulary --------------------------------------------------------------------------
BRAND_ALIASES = {
    "parachute": ["parachute", "parashoot", "parashut", "पैराशूट", "पैराशुट"],
    "saffola": ["saffola", "safola", "सफोला", "सफ़ोला", "सफ़ोला"],
    "livon": ["livon", "lívon", "लिवॉन", "लिवोन", "लिवॉन"],
    "set wet": ["set wet", "setwet", "set-wet", "सेट वेट", "सेटवेट"],
    "nihar": ["nihar", "निहार"],
}
# variant phrase -> canonical token present in Product_Name (lowercased)
VARIANT_ALIASES = {
    "coconut oil": ["coconut oil", "coconut", "naariyal tel", "nariyal tel", "naariyal", "nariyal", "नारियल तेल", "नारियल"],
    "jasmine": ["jasmine", "jasmin", "chameli", "चमेली", "जैस्मिन"],
    "aloe vera": ["aloe vera", "aloevera", "aloe", "एलोवेरा", "एलो वेरा"],
    "gold": ["gold", "गोल्ड"],
    "active": ["active", "एक्टिव"],
    "masala oats": ["masala oats", "masala", "मसाला"],
    "oats": ["oats", "oat", "ओट्स"],
    "honey": ["honey", "shahad", "shehad", "शहद", "हनी"],
    "peanut butter": ["peanut butter", "peanut", "पीनट बटर"],
    "serum": ["serum", "सीरम"],
    "hair gel": ["hair gel", "gel", "जेल"],
    "deodorant": ["deodorant", "deo", "डियो", "डिओडोरेंट"],
    "hair cream": ["hair cream", "cream", "क्रीम"],
    "naturals": ["naturals", "natural"],
}
SMALL_WORDS = ["small", "chhota", "chhoti", "chota", "choti", "chhote", "chote", "smallest", "छोटा", "छोटी", "छोटे"]
LARGE_WORDS = ["big", "bada", "badi", "bade", "large", "biggest", "बड़ा", "बड़ी", "बड़े", "बडा", "बडी"]
LIQUID_WORDS = ["bottle", "botal", "बोतल"]

HINDI_NUMBERS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "das": 10,
    "sau": 100, "aadha": 0.5, "adha": 0.5, "half": 0.5,
}

PIECE_UNITS = {"", "piece", "pieces", "pc", "pcs", "nag", "bottle", "bottles", "packet", "packets",
               "pack", "packs", "unit", "units", "sachet", "sachets", "jar", "jars", "tube", "tubes",
               "can", "cans", "pouch", "pouches", "पीस", "बोतल", "पैकेट"}
DOZEN_UNITS = {"dozen", "dozens", "darjan", "darzan", "दर्जन"}
NO_CONVERSION_UNITS = {"box", "boxes", "carton", "cartons", "case", "cases", "peti", "petis", "पेटी",
                       "dabba", "dabbe", "डब्बा", "डब्बे", "crate", "crates", "outer", "outers",
                       "bundle", "bundles", "bag", "bags", "shrink", "tray", "trays", "line", "ladi"}
VOLUME_UNITS = {"litre": 1000, "litres": 1000, "liter": 1000, "liters": 1000, "ltr": 1000, "l": 1000,
                "लीटर": 1000, "ml": 1, "mls": 1, "millilitre": 1, "millilitres": 1, "milliliter": 1,
                "milliliters": 1, "मिलीलीटर": 1, "एमएल": 1}
WEIGHT_UNITS = {"kg": 1000, "kgs": 1000, "kilo": 1000, "kilos": 1000, "किलो": 1000, "g": 1, "gm": 1,
                "gram": 1, "grams": 1, "ग्राम": 1}


def _norm(s: str) -> str:
    s = s.lower().replace("-", " ")
    s = re.sub(r"(\d)\s*(ml|l|ltr|litre|liter|g|gm|kg)\b", r"\1 \2", s)
    return re.sub(r"\s+", " ", s).strip()


def _has(text: str, phrase: str) -> bool:
    if re.search(r"[a-z]", phrase):
        return re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", text) is not None
    return phrase in text  # Devanagari: plain containment


def fmt_size(value: float, dim: str) -> str:
    if value >= 1000:
        return f"{value / 1000:g} {'litre' if dim == 'ml' else 'kg'}"
    return f"{value:g} {dim}"


def _parse_size(text: str) -> tuple[float, str] | None:
    """Find a pack size in free text -> (value in ml|g, dim)."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(ml|ltr|litre|liter|l|kg|kgs|kilo|g|gm|gram|grams)\b", text)
    if m:
        v, u = float(m.group(1)), m.group(2)
        if u in ("ltr", "litre", "liter", "l"):
            return v * 1000, "ml"
        if u in ("kg", "kgs", "kilo"):
            return v * 1000, "g"
        return v, "ml" if u == "ml" else "g"
    # spoken Hindi sizes: "aadha litre", "ek kilo", "paanch sau ml", "do sau"
    m = re.search(r"\b(aadha|adha|half|ek|do|paanch|panch)\s*(sau)?\s*(ml|litre|liter|kilo|kg|gram|g)\b", text)
    if m:
        n = HINDI_NUMBERS[m.group(1)] * (100 if m.group(2) else 1)
        u = m.group(3)
        if u in ("litre", "liter"):
            return n * 1000, "ml"
        if u in ("kilo", "kg"):
            return n * 1000, "g"
        return n, "ml" if u == "ml" else "g"
    if "आधा लीटर" in text:
        return 500, "ml"
    if "एक लीटर" in text:
        return 1000, "ml"
    return None


@dataclass
class Match:
    status: str                 # "unique" | "ambiguous" | "not_found"
    candidates: list[Product]
    note: str = ""


def search_products(store: DataStore, query: str) -> Match:
    q = _norm(query)
    brands = {b for b, al in BRAND_ALIASES.items() if any(_has(q, a) for a in al)}
    variants = {v for v, al in VARIANT_ALIASES.items() if any(_has(q, a) for a in al)}
    if "masala oats" in variants:
        variants.discard("oats")
    size = _parse_size(q)
    wants_small = any(_has(q, w) for w in SMALL_WORDS)
    wants_large = any(_has(q, w) for w in LARGE_WORDS)
    wants_liquid = any(_has(q, w) for w in LIQUID_WORDS)

    pool = list(store.products.values())
    if brands:
        pool = [p for p in pool if p.brand.lower() in brands]
    if variants:
        def vmatch(p: Product) -> bool:
            name = p.product_name.lower()
            return any(v in name for v in variants)
        narrowed = [p for p in pool if vmatch(p)]
        # "Parachute coconut oil" names P001-P003; Advansed variants are coconut-oil category but a different
        # product, so they only match when the retailer names jasmine/aloe.
        pool = narrowed
    if not brands and not variants:
        # last resort: a bare category word ("oil", "tel")
        if any(_has(q, w) for w in ("oil", "tel", "तेल")):
            pool = [p for p in pool if "oil" in p.category.lower()]
        elif not size:
            return Match("not_found", [], "No brand or product named. Ask which Marico product they mean.")
    if wants_liquid:
        pool = [p for p in pool if p.size_dim == "ml"] or pool

    note = ""
    if size and pool:
        exact = [p for p in pool if abs(p.size_value - size[0]) < 1e-6 and p.size_dim == size[1]]
        if exact:
            pool = exact
        else:
            packs = ", ".join(p.pack_size for p in sorted(pool, key=lambda p: p.size_value))
            note = (f"No {fmt_size(*size)} pack exists. Available packs: {packs}. If the retailer gave a "
                    f"total volume/weight, ask which pack size and how many packs.")
    if (wants_small or wants_large) and len(pool) > 1:
        sizes = sorted({p.size_value for p in pool})
        target = sizes[0] if wants_small else sizes[-1]
        pool = [p for p in pool if p.size_value == target]
        note = (note + " " if note else "") + ("'Small'" if wants_small else "'Big'") + \
            " was interpreted as the smallest/largest pack - confirm the pack size with the retailer."

    if not pool:
        return Match("not_found", [], note or "No Marico SKU matches. Do not invent a product.")
    if len(pool) == 1 and not note:
        return Match("unique", pool)
    return Match("ambiguous" if len(pool) > 1 else "unique", pool, note)


# --- quantities ---------------------------------------------------------------------------
@dataclass
class QtyResult:
    ok: bool
    units: int | None
    note: str = ""
    error: str = ""


_KNOWN_UNITS = PIECE_UNITS | DOZEN_UNITS | NO_CONVERSION_UNITS | set(VOLUME_UNITS) | set(WEIGHT_UNITS)


def _respell(u: str) -> str:
    """A unit word the model mistyped with a doubled letter ("paacks", seen in a voice test) -> the known word."""
    if u in _KNOWN_UNITS or not u.isascii():
        return u
    squash = lambda w: re.sub(r"(.)\1+", r"\1", w)
    return next((k for k in _KNOWN_UNITS if k.isascii() and len(k) > 2 and squash(k) == squash(u)), u)


def to_units(product: Product, quantity: float, unit: str | None) -> QtyResult:
    """Convert what the retailer said into sellable units for this SKU, or refuse."""
    u = _respell(_norm(unit or ""))
    if quantity is None or quantity <= 0:
        return QtyResult(False, None, error="Quantity must be a positive number. Ask the retailer how many.")
    su = _norm(product.selling_unit)                       # e.g. "1-litre pack" -> "1 litre pack"
    sized = re.fullmatch(r"(.+?) (packs?|packets?|bottles?|jars?|pouch(?:es)?|pieces?|pcs?)", u)
    if u in PIECE_UNITS or u in {su, su + "s"}:
        units = quantity
        note = ""
    elif sized and _parse_size(sized.group(1)):              # "1 litre pack", "1l packs", "500 ml bottle"
        val, dim = _parse_size(sized.group(1))
        if dim != product.size_dim or abs(val - product.size_value) > 1e-6:
            return QtyResult(False, None, error=(
                f"'{unit}' does not match {product.display}. Ask which pack size they want."))
        units = quantity
        note = ""
    elif u in DOZEN_UNITS:
        units, note = quantity * 12, f"{quantity:g} dozen = {quantity * 12:g} units"
    elif u in NO_CONVERSION_UNITS:
        return QtyResult(False, None, error=(
            f"UNIT_CONVERSION_UNKNOWN: there is no '{unit}' to unit conversion for {product.display}. "
            f"Do not guess. Ask how many {product.selling_unit}s they want."))
    elif u in VOLUME_UNITS or u in WEIGHT_UNITS:
        per = VOLUME_UNITS.get(u) or WEIGHT_UNITS.get(u)
        dim = "ml" if u in VOLUME_UNITS else "g"
        if dim != product.size_dim:
            return QtyResult(False, None, error=f"{product.display} is sold by {product.size_dim}, not {unit}. Ask again.")
        total = quantity * per
        packs = total / product.size_value
        if packs < 1:      # "Parachute 200 ml ke 10" sent as 10 ml: the pack size went into the unit
            return QtyResult(False, None, error=(
                f"UNIT_IS_PACK_SIZE: {quantity:g} {unit} is less than one {product.pack_size} pack. The pack size "
                f"is already fixed by the product; the quantity is a count. If the retailer said "
                f"'{product.pack_size} ke {quantity:g}', call set_order_item again now with quantity {quantity:g} "
                f"and unit 'pieces'."))
        if abs(packs - round(packs)) > 1e-6:
            return QtyResult(False, None, error=(
                f"{quantity:g} {unit} is not a whole number of {product.pack_size} packs. "
                f"Ask how many {product.pack_size} packs they want."))
        units = round(packs)
        note = f"{quantity:g} {unit} = {units} x {product.pack_size}"
    else:
        return QtyResult(False, None, error=f"Unknown unit '{unit}'. Ask the retailer to say the number of units.")
    if abs(units - round(units)) > 1e-6:
        return QtyResult(False, None, error="That is not a whole number of units. Ask again.")
    units = int(round(units))
    if units < product.moq:
        return QtyResult(False, None, error=f"Minimum order for {product.display} is {product.moq}.")
    return QtyResult(True, units, note)
