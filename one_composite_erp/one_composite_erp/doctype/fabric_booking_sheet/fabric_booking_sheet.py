# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
Fabric Booking Sheet (OCML-QR-178) — Pillar 1 Sourcing Demand Intake.

- Auto-sums Bulk Kg, Sample Kg, and Grand Total Kg across garment parts.
- Source Routing Gate:
    * Import (LC) / Local Supplier -> routes to Incoming QC Hold on receipt.
    * In-House Mill                -> routes to Mill (Batch Card OCML-QR-125).
    * Inter-Company (opt-in)       -> records sister-company supplier link.
"""
import frappe
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, nowdate

from one_composite_erp.setup.store_setup import get_warehouse_by_zone


class FabricBookingSheet(Document):
    def validate(self):
        if not self.company:
            self.company = frappe.defaults.get_global_default("company")

        if self.sales_order and not self.customer:
            self.customer = frappe.db.get_value("Sales Order", self.sales_order, "customer")
        if self.sales_order and not self.season:
            self.season = frappe.db.get_value("Sales Order", self.sales_order, "custom_season")

        total_bulk = 0.0
        total_sample = 0.0
        for row in self.get("part_items", []):
            row.bulk_kg = max(0.0, flt(row.bulk_kg))
            row.sample_kg = max(0.0, flt(row.sample_kg))
            row.total_kg = round(row.bulk_kg + row.sample_kg, 3)
            total_bulk += row.bulk_kg
            total_sample += row.sample_kg

        self.total_bulk_kg = round(total_bulk, 3)
        self.total_sample_kg = round(total_sample, 3)
        self.grand_total_kg = round(total_bulk + total_sample, 3)

        if self.source_route == "Inter-Company" and self.inter_company_supplier == self.company:
            frappe.throw(frappe._("Sister Company Supplier cannot be the same as the booking Company."))

        if not self.target_qc_hold_warehouse and self.company:
            self.target_qc_hold_warehouse = get_warehouse_by_zone("Incoming QC Hold", company=self.company)

    def on_submit(self):
        if self.source_route == "Import (LC)":
            next_status = "Routed to Incoming QC"
        else:
            next_status = "Routed to Mill"
        frappe.db.set_value(self.doctype, self.name, "status", next_status)
        self.status = next_status


@frappe.whitelist()
def explode_booking_to_procurement(docname, auto_create_po=0):
    """
    Direct trigger from Fabric Booking Sheet (OCML-QR-178) to procurement_exploder.py.
    1. Idempotently creates/updates a Purchase Material Request (PR) from this
       booking's part_items (using procurement_exploder item/uom/warehouse helpers).
    2. When auto_create_po=1 and season/customer context exists, also runs
       explode_master_sheet_to_procurement(auto_create_po=True) to refresh POs.
    """
    from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
        _clamp_schedule_date,
        _ensure_fabric_item,
        _get_default_warehouse,
        _get_fabric_uom,
        explode_master_sheet_to_procurement,
    )

    doc = frappe.get_doc("Fabric Booking Sheet", docname)
    doc.check_permission("read")
    if not doc.get("part_items"):
        frappe.throw(frappe._("Add at least one Part Item before exploding to PR/PO."))

    pr_title = f"Fabric Booking PR - {doc.name}"
    existing_mr = frappe.db.get_value(
        "Material Request",
        {"title": pr_title, "docstatus": 0},
        "name",
    )
    if existing_mr:
        mr = frappe.get_doc("Material Request", existing_mr)
        mr.set("items", [])
        pr_created = False
    else:
        mr = frappe.new_doc("Material Request")
        mr.material_request_type = "Purchase"
        mr.transaction_date = getdate(nowdate())
        mr.company = doc.company or frappe.defaults.get_global_default("company")
        mr.custom_procurement_category = "Fabric"
        mr.custom_season = doc.season
        mr.custom_buyer_customer = doc.customer
        mr.title = pr_title
        pr_created = True

    uom = _get_fabric_uom()
    target_wh = doc.target_qc_hold_warehouse or _get_default_warehouse(mr.company)
    sched_date = _clamp_schedule_date(doc.delivery_deadline, mr.transaction_date)

    # Aggregate Kg per (fabric_code, garment_part) to avoid redundant rows
    aggregated = {}
    for row in doc.part_items:
        qty = flt(row.total_kg or (flt(row.bulk_kg) + flt(row.sample_kg)))
        if qty <= 0 or not row.fabric_code:
            continue
        key = (row.fabric_code, row.garment_part or "")
        aggregated[key] = aggregated.get(key, 0.0) + qty

    if not aggregated:
        frappe.throw(frappe._("Part items have zero total Kg. Enter Bulk or Sample Kg first."))

    for (fabric_code, part), qty in aggregated.items():
        mr.append("items", {
            "item_code": _ensure_fabric_item(fabric_code),
            "qty": round(qty, 3),
            "uom": uom,
            "warehouse": target_wh,
            "schedule_date": sched_date,
            "description": f"{doc.name} · {doc.order_classification or 'BUYER'} · {part}",
            "custom_style_code": doc.style_code or "",
            "custom_fabric_code": fabric_code,
        })

    mr.flags.ignore_permissions = True
    mr.save(ignore_permissions=True)

    exploder_result = None
    if cint(auto_create_po) and (doc.season or doc.customer):
        exploder_result = explode_master_sheet_to_procurement(
            season=doc.season or None,
            customer=doc.customer or None,
            auto_create_po=True,
        )

    frappe.db.set_value(doc.doctype, doc.name, "status", "Exploded to PR/PO")
    return {
        "status": "Exploded to PR/PO",
        "material_request": mr.name,
        "pr_created": pr_created,
        "total_kg": round(sum(aggregated.values()), 3),
        "lines_count": len(aggregated),
        "purchase_orders": (exploder_result or {}).get("purchase_orders", []),
        "exploder_summary": exploder_result,
    }
