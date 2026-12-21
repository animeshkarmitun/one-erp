# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
OneERP Stock Entry Control-Zone Guardrail.

Enforces SAP QM/MM-style Inventory Status Segregation:
  - Direct `Material Issue` or `Material Consumption` from any warehouse
    flagged `custom_is_hold_warehouse = 1` (Incoming QC Hold, Quarantine,
    Non-Conforming, Dehumidifying Room, Rework Hold, Subcontract Transit)
    is hard-blocked unless explicitly released via an authorized Usage Decision
    (`Material Transfer` out of the hold zone).
"""
import frappe

from one_composite_erp.setup.store_setup import is_hold_warehouse


def validate(doc, method=None):
    if getattr(frappe.flags, "ignore_hold_warehouse_check", False):
        return

    entry_type = (doc.stock_entry_type or doc.purpose or "").strip()
    if entry_type not in ("Material Issue", "Material Consumption for Manufacture", "Manufacture"):
        return

    for row in doc.get("items", []):
        if row.s_warehouse and is_hold_warehouse(row.s_warehouse):
            frappe.throw(
                frappe._(
                    "Row {0}: Cannot issue/consume stock directly from hold zone "
                    "warehouse '{1}'. Complete the required QC / Moisture release "
                    "transfer to an available store first."
                ).format(row.idx, row.s_warehouse),
                title=frappe._("Hold Zone Stock Blocked"),
            )
