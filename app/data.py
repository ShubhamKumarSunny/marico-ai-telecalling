"""Load the synthetic workbook into typed, indexed in-memory records.

Everything downstream (planner, order engine, agent tools) reads from a single
`DataStore` so there is exactly one interpretation of the data.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import openpyxl

DEFAULT_WORKBOOK = Path(__file__).resolve().parent.parent / "data" / "Marico_Synthetic_Data.xlsx"


@dataclass(frozen=True)
class Product:
    sku_id: str
    brand: str
    product_name: str
    pack_size: str          # as written, e.g. "500 ml", "1 litre"
    category: str
    mrp: int
    price: int              # Distributor_Billing_Price_INR, the only price used for order value
    selling_unit: str       # "piece", "1-litre pack", "sachet", ...
    moq: int
    size_value: float       # pack size normalised to ml or g
    size_dim: str           # "ml" | "g"

    @property
    def display(self) -> str:
        return f"{self.product_name} {self.pack_size}"

    @property
    def margin_per_unit(self) -> int:
        return self.mrp - self.price


@dataclass(frozen=True)
class HistoryRow:
    transaction_id: str
    retailer_id: str
    sku_id: str
    order_date: date
    last_qty: int
    prev_qty: int
    avg_monthly_qty: int
    days_since: int


@dataclass(frozen=True)
class StockRow:
    distributor_id: str
    sku_id: str
    available: int
    status: str
    last_updated: date


@dataclass
class Retailer:
    retailer_id: str
    name: str
    city: str
    state: str
    language: str
    outlet_type: str
    segment: str
    distributor_id: str
    contact_id: str
    monthly_sales: int
    # Retailer_Preferences
    calling_window: str = ""
    preferred_brands: list[str] = field(default_factory=list)
    purchase_frequency_days: int = 0
    typical_order_value: int = 0
    cross_sell_label: str = ""
    do_not_call: bool = False

    @property
    def window(self) -> tuple[int, int]:
        """Calling window as minutes-from-midnight (start, end)."""
        a, b = self.calling_window.split("-")
        h1, m1 = map(int, a.split(":"))
        h2, m2 = map(int, b.split(":"))
        return h1 * 60 + m1, h2 * 60 + m2


def _parse_size(pack: str) -> tuple[float, str]:
    m = re.match(r"\s*([\d.]+)\s*(ml|litre|liter|l|g|kg)\s*$", pack.strip().lower())
    if not m:
        raise ValueError(f"Unparseable pack size: {pack!r}")
    v, u = float(m.group(1)), m.group(2)
    if u in ("litre", "liter", "l"):
        return v * 1000, "ml"
    if u == "kg":
        return v * 1000, "g"
    return v, u


def _d(v) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return datetime.strptime(str(v).strip(), "%Y-%m-%d").date()


def _rows(ws):
    it = ws.iter_rows(values_only=True)
    header = [str(h).strip() for h in next(it)]
    for r in it:
        if r is None or all(c is None for c in r):
            continue
        yield dict(zip(header, r))


class DataStore:
    def __init__(self, path: Path | str = DEFAULT_WORKBOOK):
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        self.products: dict[str, Product] = {}
        for r in _rows(wb["Product_Master"]):
            sv, sd = _parse_size(r["Pack_Size"])
            p = Product(
                sku_id=r["SKU_ID"], brand=r["Brand"], product_name=r["Product_Name"],
                pack_size=r["Pack_Size"], category=r["Category"], mrp=int(r["MRP_INR"]),
                price=int(r["Distributor_Billing_Price_INR"]), selling_unit=r["Selling_Unit"],
                moq=int(r["MOQ_Units"] or 1), size_value=sv, size_dim=sd,
            )
            self.products[p.sku_id] = p

        self.retailers: dict[str, Retailer] = {}
        for r in _rows(wb["Retailer_Master"]):
            self.retailers[r["Retailer_ID"]] = Retailer(
                retailer_id=r["Retailer_ID"], name=r["Retailer_Name"], city=r["City"], state=r["State"],
                language=r["Preferred_Language"], outlet_type=r["Outlet_Type"], segment=r["Retailer_Segment"],
                distributor_id=r["Distributor_ID"], contact_id=r["Synthetic_Contact_ID"],
                monthly_sales=int(r["Estimated_Monthly_Sales_INR"]),
            )
        for r in _rows(wb["Retailer_Preferences"]):
            ret = self.retailers.get(r["Retailer_ID"])
            if ret is None:
                continue
            ret.calling_window = r["Preferred_Calling_Window"]
            ret.preferred_brands = [b.strip() for b in str(r["Preferred_Brands"]).split(",") if b.strip()]
            ret.purchase_frequency_days = int(r["Purchase_Frequency_Days"])
            ret.typical_order_value = int(r["Typical_Order_Value_INR"])
            ret.cross_sell_label = r["Cross_Sell_Opportunity"]
            ret.do_not_call = str(r["Do_Not_Call_Flag"]).strip().lower() == "yes"
            # Master and Preferences agree on language for all 100 rows; Preferences wins if they ever differ.
            if r.get("Preferred_Language"):
                ret.language = r["Preferred_Language"]

        # the workbook's own flags; a DNC asked for during a call is added in memory and undone by the demo reset
        self.dnc_in_data: set[str] = {rid for rid, r in self.retailers.items() if r.do_not_call}

        self.history: dict[str, list[HistoryRow]] = {}
        for r in _rows(wb["Purchase_History"]):
            h = HistoryRow(
                transaction_id=r["Transaction_ID"], retailer_id=r["Retailer_ID"], sku_id=r["SKU_ID"],
                order_date=_d(r["Order_Date"]), last_qty=int(r["Last_Order_Quantity_Units"]),
                prev_qty=int(r["Previous_Order_Quantity_Units"]),
                avg_monthly_qty=int(r["Average_Monthly_Quantity_Units"]),
                days_since=int(r["Days_Since_Last_Order"]),
            )
            self.history.setdefault(h.retailer_id, []).append(h)

        self.stock: dict[tuple[str, str], StockRow] = {}
        for r in _rows(wb["Distributor_Inventory"]):
            s = StockRow(
                distributor_id=r["Distributor_ID"], sku_id=r["SKU_ID"],
                available=int(r["Available_Stock_Units"]), status=r["Stock_Status"],
                last_updated=_d(r["Last_Updated"]),
            )
            self.stock[(s.distributor_id, s.sku_id)] = s

        self.scenarios = list(_rows(wb["Call_Scenarios"]))
        wb.close()

        # The data's "today": Order_Date + Days_Since_Last_Order is the same date on every row,
        # and it matches the inventory snapshot date. Derive it rather than hard-code it.
        refs = {h.order_date + timedelta(days=h.days_since) for rows in self.history.values() for h in rows}
        self.as_of: date = max(refs) if refs else max(s.last_updated for s in self.stock.values())
        self.as_of_consistent = len(refs) == 1

    # ---- lookups -------------------------------------------------------
    def retailer(self, retailer_id: str) -> Retailer:
        return self.retailers[retailer_id]

    def by_contact(self, contact_id: str) -> Retailer | None:
        return next((r for r in self.retailers.values() if r.contact_id == contact_id), None)

    def stock_for(self, retailer_id: str, sku_id: str) -> StockRow:
        """Stock is always read at the retailer's mapped distributor (data-use principle)."""
        return self.stock[(self.retailers[retailer_id].distributor_id, sku_id)]

    def history_for(self, retailer_id: str) -> dict[str, HistoryRow]:
        return {h.sku_id: h for h in self.history.get(retailer_id, [])}


@lru_cache(maxsize=1)
def get_store() -> DataStore:
    return DataStore()
