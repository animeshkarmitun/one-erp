"""
Prompt 16: Demo Seed Data — `seed_sourcing_demo_data()`.

Whitelisted, idempotent seeding of realistic One Composite Mills Ltd.
sourcing data derived from the Head Office Excel sheets so every
dashboard, Kanban column, Gantt chart, tablet screen and QC panel is
rich with live presentation data:

  - Fabric masters: KNT1357, KNT1684, KNT1971, FLC562, RIB072
  - Buyers: GFS, ACADEMY LTD., Knights Apparel LLC
  - Styles M5G8O / MFF1L / EC3Y on Sales Orders (SP27)
  - Supplier PI #s WY240717O & H24158 with ETD / ETA / EX-FTY
  - Item Price book so explosions carry real ৳ amounts across ALL 4
    approval tiers (incl. one USD PO)
  - Exploded PRs / POs, received GRN rolls, QC PASSED/FAILED records,
    one issued requisition + one waiting for the Cutting Floor
"""
import frappe
from frappe.utils import flt, today, add_days, getdate

from one_composite_erp.setup.store_setup import setup_stores, get_store_warehouse
from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
    _ensure_fabric_item,
    explode_master_sheet_to_procurement,
)

# --- Fabric masters (KNT list sheet) ---
SEED_FABRICS = [
    {"code": "KNT1357", "gsm": 145, "category": "Knit", "specs": [("FAFA", '58/60"')]},
    {"code": "KNT1684", "gsm": 160, "category": "Knit", "specs": [("FAFA", '58/60"'), ("UDT", '60/62"')]},
    {"code": "KNT1971", "gsm": 140, "category": "Knit", "specs": [("ONE", '32/34"')]},
    {"code": "FLC562", "gsm": 280, "category": "Fleece", "specs": [("UDT", '60/62"')]},
    {"code": "RIB072", "gsm": 200, "category": "Rib", "specs": [("ONE", '32/34"')]},
]

# --- Supplier Price Book (BDT / kg) so POs carry real tier-crossing amounts ---
SEED_ITEM_PRICES = [
    {"item_code": "KNT1357", "supplier": "FAFA", "rate": 780},
    {"item_code": "KNT1684", "supplier": "FAFA", "rate": 720},
    {"item_code": "KNT1971", "supplier": "ONE", "rate": 690},
    {"item_code": "FLC562", "supplier": "UDT", "rate": 950},
    {"item_code": "RIB072", "supplier": "ONE", "rate": 620},
]

SEED_BUYERS = ["GFS", "ACADEMY, LTD.", "Knights Apparel LLC"]

# --- Styles: qty tuned so explosions land in Tier 4 / 3 / 2 / 1 ---
SEED_SALES_ORDERS = [
    {
        "customer": "GFS",
        "season": "SP27",
        "items": [
            {
                # Style M5G8O -> KNT1357 @ FAFA, PI WY240717O  (~1.05 Cr -> Tier 4)
                "item_code": "M5G8O", "qty": 70000, "style": "M5G8O",
                "fabric_1": "KNT1357", "mill": "FAFA", "pi": "WY240717O",
                "etd": add_days(today(), 35), "eta": add_days(today(), 60),
                "ex_fty": add_days(today(), 95),
                "bulk": "1344702", "hbi_po": "X307986",
            },
            {
                # Style MFF1L -> FLC562 @ UDT, PI H24158  (~35.9 L -> Tier 3)
                "item_code": "MFF1L", "qty": 8000, "style": "MFF1L",
                "fabric_1": "FLC562", "mill": "UDT", "pi": "H24158",
                "etd": add_days(today(), 20), "eta": add_days(today(), 50),
                "ex_fty": add_days(today(), 90),
                "bulk": "1344703", "hbi_po": "X307987",
            },
        ],
    },
    {
        "customer": "ACADEMY, LTD.",
        "season": "SP27",
        "items": [
            {
                # Style EC3Y -> KNT1971 + RIB072 @ ONE in-house (~16.5 L -> Tier 2)
                "item_code": "EC3Y", "qty": 12000, "style": "MEC3Y",
                "fabric_1": "KNT1971", "mill": "ONE", "pi": "ONE-PO-2201",
                "etd": add_days(today(), 5), "eta": add_days(today(), 18),
                "ex_fty": add_days(today(), 46),
                "bulk": "1344704", "hbi_po": "X307988",
                # Rib contrast on Fabric #2 slot (RIB072 rides the same PI group)
                "fabric_2": "RIB072",
            },
        ],
    },
]

TRIMS_ITEM = "HTML1"


def _ensure_buyer(name):
    if not frappe.db.exists("Customer", name):
        c = frappe.new_doc("Customer")
        c.customer_name = name
        c.customer_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "Commercial"
        c.territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "Bangladesh"
        c.insert(ignore_permissions=True)


def _ensure_garment_item(item_code, style):
    if frappe.db.exists("Item", item_code):
        return
    item = frappe.new_doc("Item")
    item.item_code = item_code
    item.item_group = "All Item Groups"
    item.stock_uom = "Nos"
    item.is_stock_item = 0
    item.custom_5_digit_style = style
    item.insert(ignore_permissions=True)


def _ensure_trims_item():
    if frappe.db.exists("Item", TRIMS_ITEM):
        return
    item = frappe.new_doc("Item")
    item.item_code = TRIMS_ITEM
    item.item_name = "Collegiate Hologram Hangtag (HTML1)"
    item.item_group = "All Item Groups"
    item.stock_uom = "Nos"
    item.is_stock_item = 1
    item.insert(ignore_permissions=True)


def _ensure_fabric_master(seed):
    if frappe.db.exists("Fabric Master", seed["code"]):
        return
    doc = frappe.new_doc("Fabric Master")
    doc.fabric_code = seed["code"]
    doc.gsm = seed["gsm"]
    doc.fabric_category = seed["category"]
    doc.composition = "100% Polyester" if seed["category"] == "Knit" else "80/20 Cotton Poly"
    doc.fabrication_description = f"{seed['category']} fabric {seed['code']} {seed['gsm']} GSM"
    for mill_supplier, finish_dia in seed["specs"]:
        doc.append("mill_diameter_specs", {"mill_supplier": mill_supplier, "finish_dia": finish_dia})
    doc.insert(ignore_permissions=True)


def _ensure_item_price(item_code, supplier, rate):
    exists = frappe.db.exists(
        "Item Price",
        {"item_code": item_code, "supplier": supplier, "buying": 1},
    )
    if exists:
        frappe.db.set_value("Item Price", exists, "price_list_rate", rate)
        return
    price_list = frappe.db.get_value("Price List", {"buying": 1, "enabled": 1}, "name") or "Standard Buying"
    ip = frappe.new_doc("Item Price")
    ip.item_code = item_code
    ip.price_list = price_list
    ip.price_list_rate = rate
    ip.buying = 1
    ip.supplier = supplier
    ip.insert(ignore_permissions=True)


def _ensure_sales_order(so_seed):
    for item in so_seed["items"]:
        _ensure_garment_item(item["item_code"], item["style"])

    existing = frappe.get_all(
        "Sales Order",
        filters={"customer": so_seed["customer"], "custom_season": so_seed["season"]},
        pluck="name",
    )
    # Idempotency: only seed once per (customer, season)
    for name in existing:
        if frappe.get_all(
            "Sales Order Item",
            filters={"parent": name, "custom_hbi_po_no": so_seed["items"][0]["hbi_po"]},
            limit=1,
        ):
            return name

    so = frappe.new_doc("Sales Order")
    so.customer = so_seed["customer"]
    so.delivery_date = add_days(today(), 120)
    so.custom_season = so_seed["season"]
    for item in so_seed["items"]:
        so.append("items", {
            "item_code": item["item_code"],
            "qty": item["qty"],
            "rate": 5.5,
            "delivery_date": add_days(today(), 120),
            "custom_fabric_1": item["fabric_1"],
            "custom_fabric_2": item.get("fabric_2") or "",
            "custom_fabric_mill": item["mill"],
            "custom_supplier_pi_no": item.get("pi") or "",
            "custom_fabric_etd": item["etd"],
            "custom_fabric_eta": item["eta"],
            "custom_ex_fty_date": item["ex_fty"],
            "custom_kerp_bulk_no": item["bulk"],
            "custom_hbi_po_no": item["hbi_po"],
            "custom_4_digit_style": item["item_code"][:4].upper(),
            "custom_5_digit_style": item["style"],
        })
    so.insert(ignore_permissions=True)
    return so.name


def _seed_usd_po():
    """One draft USD Purchase Order (Tier 3 at 1 USD = 120 BDT)."""
    existing = frappe.db.get_all(
        "Purchase Order",
        filters={"custom_supplier_pi_no": "USD-PI-4401"},
        pluck="name",
    )
    if existing:
        return existing[0]

    po = frappe.new_doc("Purchase Order")
    po.supplier = "Marbtex"
    po.transaction_date = today()
    po.currency = "USD"
    po.conversion_rate = 120
    po.custom_procurement_category = "Fabric"
    po.custom_source_type = "Import (LC)"
    po.custom_season = "SP27"
    po.custom_buyer_customer = "Knights Apparel LLC"
    po.custom_supplier_pi_no = "USD-PI-4401"
    po.custom_pipeline_stage = "PI Received & Confirmed"
    po.custom_fabric_etd = add_days(today(), 15)
    po.custom_fabric_eta = add_days(today(), 40)
    po.append("items", {
        "item_code": _ensure_fabric_item("KNT1684"),
        "qty": 5000,  # $6 x 5000 = $30,000 -> 36 L BDT -> Tier 3
        "rate": 6.0,
        "uom": "Kg",
        "warehouse": get_store_warehouse("fabric"),
        "schedule_date": add_days(today(), 40),
        "custom_fabric_code": "KNT1684",
        "custom_fabric_slot": "Fabric #1 (Body)",
        "custom_style_code": "M5G8O",
    })
    po.insert(ignore_permissions=True)
    return po.name


def _receive_grn(po_name):
    """Receive the full first line of the PO into the Fabric Store."""
    from one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops import (
        receive_goods_from_po,
    )

    existing = frappe.get_all(
        "Purchase Receipt Item",
        filters={"purchase_order": po_name, "docstatus": 1},
        pluck="parent",
    )
    if existing:
        return existing[0]

    po = frappe.get_doc("Purchase Order", po_name)
    rolls = []
    for idx, row in enumerate(po.items[:1], start=1):
        rolls.append({
            "item_code": row.item_code,
            "qty": flt(row.qty),  # receive the full PO line
            "roll_no": f"R{idx:03d}",
            "shade_lot": f"SH-{idx:03d}",
            "actual_gsm": 145,
            "actual_dia_inch": 59,
        })
    result = receive_goods_from_po(po_name, rolls)
    return result["grn"]


def _seed_qc_inspections(grn_name):
    """One PASSED + one FAILED 4-point inspection today."""
    existing = frappe.get_all(
        "Garment QC Inspection", filters={"inspection_date": today()}, pluck="name"
    )
    if len(existing) >= 2:
        return

    from one_composite_erp.one_composite_erp.page.oneerp_qc_panel.oneerp_qc_panel import (
        submit_qc_inspection,
    )

    grn_items = frappe.get_all(
        "Purchase Receipt Item",
        filters={"parent": grn_name, "custom_barcoded_roll_id": ["is", "set"]},
        fields=["name", "item_code", "custom_actual_gsm", "custom_actual_dia_inch"],
    )
    if not grn_items:
        return
    item = grn_items[0]
    supplier = frappe.db.get_value("Purchase Receipt", grn_name, "supplier")

    # PASSED: 12 total points over 100 sq yd -> 12 <= 28
    submit_qc_inspection({
        "inspection_type": "4-Point Fabric System",
        "purchase_receipt": grn_name,
        "purchase_receipt_item": item.name,
        "supplier": supplier,
        "fabric_code": item.item_code,
        "roll_no": "R001",
        "shade_lot": "SH-001",
        "gsm_standard": 145,
        "gsm_actual": item.custom_actual_gsm or 145,
        "dia_standard": '58/60"',
        "dia_actual_inch": item.custom_actual_dia_inch or 59,
        "roll_length_yd": 100,
        "roll_width_inch": 36,
        "defect_points_1": 8,
        "defect_points_2": 2,
        "qc_remarks": "Minor surface defects within tolerance",
    })

    # FAILED: 45 total points over 100 sq yd -> 45 > 28
    submit_qc_inspection({
        "inspection_type": "4-Point Fabric System",
        "supplier": supplier,
        "fabric_code": item.item_code,
        "roll_no": "R002",
        "shade_lot": "SH-002",
        "gsm_standard": 145,
        "gsm_actual": 138,
        "roll_length_yd": 100,
        "roll_width_inch": 36,
        "defect_points_1": 10,
        "defect_points_2": 5,
        "defect_points_3": 3,
        "defect_points_4": 4,
        "qc_remarks": "Multiple holes and shade variation — rejected for production",
    })


def _seed_floor_requisition():
    """One style issued to Cutting (has stock) + one waiting for the store."""
    from one_composite_erp.one_composite_erp.page.oneerp_floor_requisition.oneerp_floor_requisition import (
        request_materials_from_store,
    )
    from one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops import (
        issue_requisition_to_cutting,
    )

    so_items = frappe.get_all(
        "Sales Order Item",
        filters={"custom_5_digit_style": ["in", ["M5G8O", "MFF1L"]]},
        fields=["name", "custom_5_digit_style"],
    )
    by_style = {r.custom_5_digit_style: r.name for r in so_items}

    issued_mr = None
    waiting_mr = None

    # MFF1L (FLC562) stays waiting — no FLC stock in the store yet
    if "MFF1L" in by_style:
        waiting_result = request_materials_from_store(by_style["MFF1L"])
        waiting_mr = waiting_result["mr"]

    # M5G8O (KNT1357) was fully received -> request + issue to Cutting
    if "M5G8O" in by_style:
        result = request_materials_from_store(by_style["M5G8O"])
        if result["status"] in ("created", "exists"):
            try:
                issue_requisition_to_cutting(result["mr"])
                issued_mr = result["mr"]
            except Exception:
                frappe.log_error(
                    frappe.get_traceback(), "Demo Seed: issue requisition skipped"
                )

    return issued_mr or waiting_mr


@frappe.whitelist()
def seed_sourcing_demo_data():
    """Idempotent demo seed — safe to run repeatedly (bench execute or UI)."""
    setup_stores()

    for buyer in SEED_BUYERS:
        _ensure_buyer(buyer)
    for seed in SEED_FABRICS:
        _ensure_fabric_master(seed)
    _ensure_trims_item()

    # Stock Items must exist before the Item Price book references them
    for seed in SEED_FABRICS:
        _ensure_fabric_item(seed["code"])

    for seed in SEED_ITEM_PRICES:
        _ensure_item_price(seed["item_code"], seed["supplier"], seed["rate"])

    so_names = []
    for so_seed in SEED_SALES_ORDERS:
        so_names.append(_ensure_sales_order(so_seed))

    # Explode SP27 into PRs / POs with the priced book
    explode = explode_master_sheet_to_procurement(season="SP27", auto_create_po=True)
    usd_po = _seed_usd_po()

    # GRN: receive part of the FAFA WY240717O purchase
    fafa_po = None
    for po_name in explode.get("purchase_orders", []):
        pi = frappe.db.get_value("Purchase Order", po_name, "custom_supplier_pi_no")
        if pi == "WY240717O":
            fafa_po = po_name
            break
    grn = _receive_grn(fafa_po) if fafa_po else None

    # QC results today (one PASSED + one FAILED)
    if grn:
        _seed_qc_inspections(grn)

    # Cutting floor: one waiting + one issued
    floor_mr = _seed_floor_requisition()

    if not getattr(frappe.flags, "in_test", False):
        frappe.db.commit()

    tiers = frappe.get_all(
        "Purchase Order", filters={"docstatus": 0},
        fields=["custom_approval_tier", "currency", "grand_total", "name", "custom_supplier_pi_no"],
        order_by="creation desc",
    )
    return {
        "status": "success",
        "sales_orders": so_names,
        "prs_created": explode.get("prs_created"),
        "prs_updated": explode.get("prs_updated"),
        "pos_created": explode.get("pos_created"),
        "usd_po": usd_po,
        "grn": grn,
        "floor_mr": floor_mr,
        "draft_po_tiers": [
            {"po": t.name, "pi": t.custom_supplier_pi_no, "tier": t.custom_approval_tier,
             "currency": t.currency, "total": t.grand_total}
            for t in tiers[:10]
        ],
    }
