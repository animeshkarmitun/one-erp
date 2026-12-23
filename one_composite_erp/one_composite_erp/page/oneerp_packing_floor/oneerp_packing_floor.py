# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 17 Gap 1: Finishing & Packing Floor console
(`/app/oneerp-packing-floor`).

  - Packing plan built from Sales Order Item shipped / balance geometry
  - Ready-to-Ship flags mirror the export desk pipeline
"""

import frappe
from frappe.utils import date_diff, getdate, today


@frappe.whitelist()
def get_packing_floor_data():
    """Per-UPC-line packing plan: sliced by DOS style / buyer / EX-FTY."""
    rows = frappe.get_all(
        "Sales Order Item",
        filters={"docstatus": ["<", 2]},
        fields=[
            "name", "parent", "item_code", "qty",
            "custom_4_digit_style", "custom_5_digit_style",
            "custom_kerp_bulk_no", "custom_hbi_po_no",
            "custom_ex_fty_date", "custom_shipped_qty", "custom_balance_qty",
        ],
        order_by="custom_ex_fty_date asc, parent desc",
        limit_page_length=0,
    )
    so_map = {
        r.name: r for r in frappe.get_all(
            "Sales Order",
            fields=["name", "customer", "custom_factory_merchandiser"],
            limit_page_length=0,
        )
    }

    plan = []
    for r in rows:
        so = so_map.get(r.parent)
        if not so:
            continue
        confirmed = frappe.utils.flt(r.qty)
        packed = frappe.utils.flt(r.custom_shipped_qty)
        balance = frappe.utils.flt(r.custom_balance_qty if r.custom_balance_qty is not None else confirmed) 
        ex_fty = r.custom_ex_fty_date
        days_left = date_diff(ex_fty, getdate(today())) if ex_fty else None

        plan.append({
            "sales_order": r.parent,
            "so_item": r.name,
            "customer": so.customer,
            "merchandiser": so.custom_factory_merchandiser or "",
            "bulk_no": r.custom_kerp_bulk_no or "",
            "hbi_po": r.custom_hbi_po_no or "",
            "style_5digit": r.custom_5_digit_style or r.custom_4_digit_style or r.item_code,
            "confirmed": confirmed,
            "packed": min(packed, confirmed),
            "balance": max(balance, 0),
            "ex_fty": ex_fty,
            "days_to_ex_fty": days_left,
            "urgent": bool(balance > 0 and days_left is not None and days_left <= 10),
        })

    def _latest_rh(zone):
        recs = frappe.get_all(
            "Packing Room Humidity Log",
            filters={"zone": zone},
            fields=["name", "humidity_pct", "dwell_hours", "status_action", "recorded_at"],
            order_by="recorded_at desc, creation desc",
            limit=1,
        )
        return recs[0] if recs else None

    humidity = {
        "packing_room": _latest_rh("Packing Room"),
        "dehumidifying_room": _latest_rh("Dehumidifying Room"),
    }

    packing_slips = frappe.get_all(
        "Packing Slip",
        fields=[
            "name",
            "delivery_note",
            "docstatus",
            "custom_polybag_airholes_verified",
            "custom_team_size_breakdown",
            "custom_humidity_log_ref",
        ],
        order_by="modified desc",
        limit=50,
    )

    awaiting = [p for p in plan if p["balance"] > 0]
    return {
        "kpis": {
            "lines_awaiting": len(awaiting),
            "pcs_awaiting": round(sum(p["balance"] for p in awaiting), 0),
            "pcs_packed": round(max(sum(p["packed"] for p in plan), 0), 0),
            "urgent_10d": len([p for p in awaiting if p["days_to_ex_fty"] is not None and p["days_to_ex_fty"] <= 10]),
        },
        "humidity": humidity,
        "packing_slips": packing_slips,
        "rows": awaiting,
    }


@frappe.whitelist()
def log_packing_humidity(zone, humidity_pct, dwell_hours=0, remarks=""):
    """Quick tablet log entry into Packing Room Humidity Log (FR-6.3)."""
    doc = frappe.new_doc("Packing Room Humidity Log")
    doc.company = frappe.defaults.get_global_default("company")
    doc.zone = zone or "Packing Room"
    doc.humidity_pct = frappe.utils.flt(humidity_pct)
    doc.dwell_hours = frappe.utils.flt(dwell_hours)
    doc.remarks = remarks or ""
    doc.insert(ignore_permissions=True)
    return {
        "name": doc.name,
        "zone": doc.zone,
        "humidity_pct": doc.humidity_pct,
        "status_action": doc.status_action,
    }


@frappe.whitelist()
def save_packing_spec_log(packing_slip, airholes_verified=1, team_size_breakdown="", humidity_log_ref=""):
    """Update polybag air-holes, team/color/size matrix & RH ref on a Packing Slip."""
    if not packing_slip or not frappe.db.exists("Packing Slip", packing_slip):
        frappe.throw(frappe._("Select a valid Packing Slip to save polybag & size matrix details."))
    doc = frappe.get_doc("Packing Slip", packing_slip)
    doc.check_permission("write")
    doc.custom_polybag_airholes_verified = 1 if frappe.utils.cint(airholes_verified) else 0
    doc.custom_team_size_breakdown = (team_size_breakdown or "").strip()
    doc.custom_humidity_log_ref = (humidity_log_ref or "").strip()
    doc.save(ignore_permissions=True)
    return {
        "name": doc.name,
        "airholes_verified": doc.custom_polybag_airholes_verified,
        "team_size_breakdown": doc.custom_team_size_breakdown,
        "humidity_log_ref": doc.custom_humidity_log_ref,
    }
