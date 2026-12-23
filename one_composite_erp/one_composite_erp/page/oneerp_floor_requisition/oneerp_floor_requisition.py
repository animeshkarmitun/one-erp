# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 16: Cutting / Production Floor Material Request APIs
(`/app/oneerp-floor-requisition`).

  - Today's Cutting & Sewing Plan pulled from active Sales Order styles
  - Single 1-tap "Request from Store" -> Material Request (Material Issue)
    with live status (⏳ Waiting Store -> ✅ Issued to Cutting)
"""
import math

import frappe
from frappe.utils import flt, cint, today

from one_composite_erp.setup.store_setup import get_store_warehouse
from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
    FABRIC_SLOTS,
    get_consumption_norm,
    compute_required_kg,
    _is_skip_fabric,
)


@frappe.whitelist()
def get_floor_requisition_data():
    """Today's Cutting & Sewing Plan with live store status per style."""
    rows = frappe.get_all(
        "Sales Order Item",
        filters={"docstatus": ["<", 2]},
        fields=[
            "name", "parent", "item_code", "qty", "custom_4_digit_style",
            "custom_5_digit_style", "custom_fabric_1", "custom_fabric_2",
            "custom_fabric_3", "custom_kerp_bulk_no", "custom_ex_fty_date",
        ],
        order_by="parent desc, idx asc",
        limit_page_length=0,
    )
    so_customers = {
        r.name: r.customer for r in frappe.get_all(
            "Sales Order", fields=["name", "customer"], limit_page_length=0
        )
    }

    # Existing Material Issue MRs per SO item (live status source)
    mr_rows = frappe.get_all(
        "Material Request Item",
        filters={"parenttype": "Material Request", "custom_sales_order_item": ["is", "set"]},
        fields=["parent", "custom_sales_order_item", "item_code", "qty"],
    )
    mr_headers = {
        m.name: m for m in frappe.get_all(
            "Material Request",
            filters={"material_request_type": "Material Issue"},
            fields=["name", "docstatus", "title"],
        )
    }
    issued_mr_names = {
        d.material_request for d in frappe.get_all(
            "Stock Entry Detail",
            filters={"material_request": ["is", "set"]},
            fields=["parent", "material_request"],
        )
        if frappe.db.get_value("Stock Entry", d.parent, "docstatus") == 1
    }

    mr_by_so_item = {}
    for r in mr_rows:
        header = mr_headers.get(r.parent)
        if not header or header.docstatus != 0:
            continue
        mr_by_so_item.setdefault(r.custom_sales_order_item, {"mr": r.parent, "lines": []})
        mr_by_so_item[r.custom_sales_order_item]["lines"].append(r)

    plan = []
    for row in rows:
        fabrics = [
            (row.custom_fabric_1, FABRIC_SLOTS[0]),
            (row.custom_fabric_2, FABRIC_SLOTS[1]),
            (row.custom_fabric_3, FABRIC_SLOTS[2]),
        ]
        fabric_lines = []
        for fabric_value, slot in fabrics:
            if _is_skip_fabric(fabric_value):
                continue
            fabric_code = (fabric_value or "").strip().upper()
            if not fabric_code:
                continue
            consumption = get_consumption_norm(
                fabric_code=fabric_code, fabric_slot=slot, product_type=row.custom_4_digit_style
            )
            fabric_lines.append({
                "fabric_code": fabric_code,
                "slot": slot,
                "required_kg": compute_required_kg(row.qty, consumption),
                "consumption": consumption,
            })
        if not fabric_lines:
            continue

        status = "new"
        mr_link = None
        pending = mr_by_so_item.get(row.name)
        if pending:
            status = "waiting_store"
            mr_link = pending["mr"]
            if pending["mr"] in issued_mr_names:
                status = "issued"

        plan.append({
            "so_item": row.name,
            "sales_order": row.parent,
            "customer": so_customers.get(row.parent, ""),
            "style_code": row.custom_5_digit_style or row.custom_4_digit_style or row.item_code,
            "item_code": row.item_code,
            "qty_pcs": cint(row.qty),
            "bulk_no": row.custom_kerp_bulk_no or "",
            "ex_fty": str(row.custom_ex_fty_date) if row.custom_ex_fty_date else None,
            "fabrics": fabric_lines,
            "total_required_kg": sum(f["required_kg"] for f in fabric_lines),
            "status": status,  # new / waiting_store / issued
            "mr": mr_link,
        })

    return {"plan": plan, "today": today()}


@frappe.whitelist()
def request_materials_from_store(so_item_name, overcut_pct=0):
    """
    1-tap '[Request from Store]' per style: auto-creates a Material Request
    (Material Issue) for the style's fabrics. Idempotent — returns the
    existing pending requisition when one is already open.
    Supports configurable `overcut_pct` (0%–2% FR-4.3 Overcut Buffer).
    """
    if not so_item_name:
        frappe.throw(frappe._("Sales Order Item is required."))

    # Idempotency: existing pending Material Issue MR for this SO item
    existing = frappe.get_all(
        "Material Request Item",
        filters={"custom_sales_order_item": so_item_name, "parenttype": "Material Request"},
        pluck="parent",
    )
    for mr_name in existing:
        header = frappe.db.get_value(
            "Material Request", mr_name,
            ["name", "docstatus", "material_request_type"], as_dict=True,
        )
        if header and header.docstatus == 0 and header.material_request_type == "Material Issue":
            return {"status": "exists", "mr": mr_name}

    so_item = frappe.db.get_value(
        "Sales Order Item", so_item_name,
        ["parent", "item_code", "qty", "custom_fabric_1", "custom_fabric_2",
         "custom_fabric_3", "custom_4_digit_style", "custom_5_digit_style",
         "custom_ex_fty_date", "custom_kerp_bulk_no"],
        as_dict=True,
    )
    if not so_item:
        frappe.throw(frappe._("Sales Order Item {0} not found.").format(so_item_name))
    so = frappe.db.get_value(
        "Sales Order", so_item.parent,
        ["customer", "company", "custom_season"], as_dict=True,
    )

    overcut = max(0.0, min(flt(overcut_pct), 2.0))

    mr = frappe.new_doc("Material Request")
    mr.material_request_type = "Material Issue"
    mr.transaction_date = today()
    mr.company = so.company or frappe.defaults.get_global_default("company")
    mr.custom_buyer_customer = so.customer
    mr.custom_season = so.custom_season
    if frappe.get_meta("Material Request").has_field("custom_overcut_buffer_pct"):
        mr.custom_overcut_buffer_pct = overcut
    mr.title = f"Cutting Floor Requisition - {so_item.custom_5_digit_style or so_item.item_code}"

    fabrics = [
        (so_item.custom_fabric_1, FABRIC_SLOTS[0]),
        (so_item.custom_fabric_2, FABRIC_SLOTS[1]),
        (so_item.custom_fabric_3, FABRIC_SLOTS[2]),
    ]
    added = 0
    for fabric_value, slot in fabrics:
        if _is_skip_fabric(fabric_value):
            continue
        fabric_code = (fabric_value or "").strip().upper()
        if not frappe.db.exists("Fabric Master", fabric_code):
            continue
        consumption = get_consumption_norm(
            fabric_code=fabric_code, fabric_slot=slot,
            product_type=so_item.custom_4_digit_style,
        )
        required_kg = compute_required_kg(so_item.qty, consumption)
        if overcut > 0:
            required_kg = math.ceil(round(required_kg * (1.0 + overcut / 100.0), 6))
        if required_kg <= 0:
            continue
        # Ensure the fabric exists as a stock Item
        from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
            _ensure_fabric_item,
        )
        item_code = _ensure_fabric_item(fabric_code)
        uom = frappe.db.get_value("Item", item_code, "stock_uom") or "Kg"
        mr.append("items", {
            "item_code": item_code,
            "qty": flt(required_kg),
            "uom": uom,
            "warehouse": get_store_warehouse("fabric"),
            "schedule_date": so_item.custom_ex_fty_date or today(),
            "custom_sales_order_item": so_item_name,
            "custom_fabric_code": fabric_code,
            "custom_fabric_slot": slot,
            "custom_style_code": so_item.custom_5_digit_style or so_item.custom_4_digit_style,
            "custom_kerp_bulk_no": so_item.custom_kerp_bulk_no,
            "custom_garment_qty_pcs": cint(so_item.qty),
            "custom_consumption_kg_per_dz": consumption,
        })
        added += 1

    if not added:
        frappe.throw(frappe._("No valid fabrics found to request for this style."))

    mr.insert(ignore_permissions=True)
    return {"status": "created", "mr": mr.name, "lines": added}
