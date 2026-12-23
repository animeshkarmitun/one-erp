# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 17 Gap 2: Export & Shipment Desk console (/app/oneerp-export-desk).

  - Vessel booking pipeline (Yusen-style Sea / Air bookings) at a glance
  - Ready-to-Ship backlog sliced off the master sheet shipped/balance data
"""

from collections import OrderedDict
from datetime import timedelta

import frappe
from frappe.utils import date_diff, flt, getdate, today

from one_composite_erp.setup.store_setup import get_warehouse_by_zone


@frappe.whitelist()
def get_export_desk_data():
    bookings = frappe.get_all(
        "Vessel Booking Request",
        fields=[
            "name", "booking_date", "vendor_name", "consignee", "business_unit",
            "ship_mode", "port_of_loading", "port_of_entry",
            "vessel_cutoff_date", "cargo_ready_date",
            "total_qty_units", "total_cartons", "total_cbm", "docstatus",
        ],
        order_by="vessel_cutoff_date asc, booking_date asc",
        limit_page_length=0,
    )

    def cutoff_state(b):
        if not b.get("vessel_cutoff_date"):
            return None
        return date_diff(b.get("vessel_cutoff_date"), getdate(today()))

    for b in bookings:
        b["cutoff_in_days"] = cutoff_state(b)

    open_bookings = [b for b in bookings if b.docstatus == 0]
    booked = [b for b in bookings if b.docstatus == 1]

    now = getdate(today())
    next_cutoff = None
    upcoming = sorted([b["cutoff_in_days"] for b in bookings if b["cutoff_in_days"] is not None and b["cutoff_in_days"] >= 0])
    next_cutoff = upcoming[0] if upcoming else None

    # ---- P3: 8-week booking horizon by vessel cut-off week ----
    week_start = now
    while week_start.weekday() != 0:  # roll back to Monday
        week_start = week_start - timedelta(days=1)
    horizon = OrderedDict()
    for i in range(8):
        ws = week_start + timedelta(weeks=i)
        horizon[ws.strftime("%Y-%m-%d")] = {
            "label": ws.strftime("W%d %b"),
            "bookings": 0,
            "qty": 0.0,
        }
    for b in bookings:
        if not b.get("vessel_cutoff_date"):
            continue
        key = str(b["vessel_cutoff_date"])[:10]
        if key in horizon:
            horizon[key]["bookings"] += 1
            horizon[key]["qty"] += frappe.utils.flt(b.get("total_qty_units"))
    horizon_rows = [
        {**v, "qty": round(v["qty"], 0)} for v in horizon.values()
    ]

    # Ready-to-ship backlog (packing balance is the export dependency)
    backlog_rows = frappe.get_all(
        "Sales Order Item",
        filters={"docstatus": ["<", 2]},
        fields=["name", "parent", "item_code", "qty", "custom_5_digit_style",
                "custom_4_digit_style", "custom_ex_fty_date",
                "custom_shipped_qty", "custom_balance_qty"],
        order_by="custom_ex_fty_date asc",
        limit_page_length=0,
    )
    so_map = {
        r.name: r for r in frappe.get_all("Sales Order", fields=["name", "customer"], limit_page_length=0)
    }
    ready = []
    for r in backlog_rows:
        so = so_map.get(r.parent)
        if not so:
            continue
        confirmed = frappe.utils.flt(r.qty)
        balance = frappe.utils.flt(r.custom_balance_qty if r.custom_balance_qty is not None else confirmed)
        if balance <= 0:
            continue
        ready.append({
            "sales_order": r.parent,
            "customer": so.customer,
            "style": r.custom_5_digit_style or r.custom_4_digit_style or r.item_code,
            "balance": balance,
            "ex_fty": r.custom_ex_fty_date,
        })

    companies = frappe.get_all("Company", filters={"is_group": 0}, pluck="name", order_by="name asc")
    default_company = frappe.defaults.get_global_default("company") or (companies[0] if companies else "")
    closeout_warehouses = {}
    for comp in companies:
        closeout_warehouses[comp] = {
            "finished_goods": get_warehouse_by_zone("Finished Goods", company=comp) or "",
            "stock_lot": get_warehouse_by_zone("Stock Lot", company=comp) or "",
            "leftover": get_warehouse_by_zone("Leftover", company=comp) or "",
        }

    return {
        "kpis": {
            "open_bookings": len(open_bookings),
            "booked_bookings": len(booked),
            "next_cutoff_in_days": next_cutoff,
            "pcs_to_ship": round(sum(r["balance"] for r in ready), 0),
        },
        "bookings": bookings,
        "ready_rows": ready,
        "horizon": horizon_rows,
        "default_company": default_company,
        "companies": companies,
        "closeout_warehouses": closeout_warehouses,
    }


@frappe.whitelist()
def create_residual_closeout_transfer(item_code, stock_lot_qty=0, leftover_qty=0, company=None, sales_order=None, remarks=""):
    """
    1-Click Closeout Wizard (FR-7.2):
    Creates a draft Material Transfer Stock Entry moving post-shipment residual
    garments from Finished Goods Store into:
      - Stock Lot Warehouse  (Showroom / Bulk sale)
      - Leftover Warehouse   (Local Market / Banglabazar)
    """
    company = company or frappe.defaults.get_global_default("company")
    if not item_code or not frappe.db.exists("Item", item_code):
        frappe.throw(frappe._("Select a valid Item Code."))

    sl_qty = max(0.0, flt(stock_lot_qty))
    lo_qty = max(0.0, flt(leftover_qty))
    if sl_qty <= 0 and lo_qty <= 0:
        frappe.throw(frappe._("Enter a positive quantity for Stock Lot or Leftover."))

    fg_wh = get_warehouse_by_zone("Finished Goods", company=company)
    sl_wh = get_warehouse_by_zone("Stock Lot", company=company)
    lo_wh = get_warehouse_by_zone("Leftover", company=company)

    if not fg_wh:
        frappe.throw(frappe._("Finished Goods warehouse not configured for {0}.").format(company))
    if sl_qty > 0 and not sl_wh:
        frappe.throw(frappe._("Stock Lot warehouse not configured for {0}.").format(company))
    if lo_qty > 0 and not lo_wh:
        frappe.throw(frappe._("Leftover warehouse not configured for {0}.").format(company))

    uom = frappe.db.get_value("Item", item_code, "stock_uom") or "Nos"
    se = frappe.new_doc("Stock Entry")
    se.stock_entry_type = "Material Transfer"
    se.purpose = "Material Transfer"
    se.company = company
    se.posting_date = today()

    note_parts = ["Residual Closeout (FR-7.2)"]
    if sales_order:
        note_parts.append(f"SO: {sales_order}")
    if sl_qty > 0:
        note_parts.append(f"Stock Lot (Showroom/Bulk): {sl_qty}")
    if lo_qty > 0:
        note_parts.append(f"Leftover (Local Market/Banglabazar): {lo_qty}")
    if remarks:
        note_parts.append(remarks.strip())
    se.remarks = " | ".join(note_parts)

    if sl_qty > 0:
        se.append("items", {
            "item_code": item_code,
            "qty": sl_qty,
            "uom": uom,
            "s_warehouse": fg_wh,
            "t_warehouse": sl_wh,
            "allow_zero_valuation_rate": 1,
        })
    if lo_qty > 0:
        se.append("items", {
            "item_code": item_code,
            "qty": lo_qty,
            "uom": uom,
            "s_warehouse": fg_wh,
            "t_warehouse": lo_wh,
            "allow_zero_valuation_rate": 1,
        })

    se.flags.ignore_permissions = True
    se.insert(ignore_permissions=True)
    return {
        "name": se.name,
        "company": company,
        "fg_warehouse": fg_wh,
        "stock_lot_warehouse": sl_wh if sl_qty > 0 else "",
        "leftover_warehouse": lo_wh if lo_qty > 0 else "",
        "stock_lot_qty": sl_qty,
        "leftover_qty": lo_qty,
    }
