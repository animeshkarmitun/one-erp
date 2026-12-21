# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
OneERP Delivery Note Dispatch & Outbound Gate Pass Guardrail.

Enforces:
  1. No outbound dispatch from any `custom_is_hold_warehouse = 1` zone.
  2. Rain & Covered-Truck Protocol (`Blueprint §7.2`):
       - When `custom_weather_condition == 'Rain'`, `custom_is_covered_truck`
         must be checked before submitting.
       - For `Export Shipment` dispatches, `custom_is_covered_truck` must be
         checked before submitting.
  3. Buyer Final Inspection Gate (`FR-7.1`):
       - If `custom_final_inspection_ref` is linked on an Export Shipment,
         the referenced `Final Shipment Inspection` must have verdict `PASSED`.
"""
import frappe

from one_composite_erp.setup.store_setup import is_hold_warehouse


def validate(doc, method=None):
    if getattr(frappe.flags, "ignore_dispatch_gate_checks", False):
        return

    # 1. Block dispatch from hold/quarantine/dehumidifying warehouses
    for row in doc.get("items", []):
        if row.warehouse and is_hold_warehouse(row.warehouse):
            frappe.throw(
                frappe._(
                    "Row {0}: Cannot dispatch directly from hold warehouse '{1}'. "
                    "Release items to Finished Goods Store first."
                ).format(row.idx, row.warehouse),
                title=frappe._("Hold Zone Dispatch Blocked"),
            )

    # 2. Covered-truck protocol
    channel = (doc.get("custom_distribution_channel") or "").strip()
    weather = (doc.get("custom_weather_condition") or "Dry").strip()
    is_covered = bool(doc.get("custom_is_covered_truck"))

    if weather == "Rain" and not is_covered:
        frappe.throw(
            frappe._(
                "Rain Protocol: Dispatch during Rain requires a covered truck. "
                "Verify and check 'Covered Truck Verified' before submitting."
            ),
            title=frappe._("Covered Truck Required"),
        )
    if channel == "Export Shipment" and not is_covered and doc.docstatus == 1:
        frappe.throw(
            frappe._(
                "Export Shipment Protocol: 'Covered Truck Verified' must be "
                "checked before submitting an Export Dispatch."
            ),
            title=frappe._("Covered Truck Required"),
        )

    # 3. Final Shipment Inspection gate (when linked)
    insp_ref = doc.get("custom_final_inspection_ref")
    if insp_ref and frappe.db.exists("DocType", "Final Shipment Inspection"):
        verdict = frappe.db.get_value("Final Shipment Inspection", insp_ref, "verdict")
        if verdict != "PASSED":
            frappe.throw(
                frappe._(
                    "Final Shipment Inspection '{0}' is '{1}'. Export dispatch "
                    "requires a PASSED Buyer Final Inspection."
                ).format(insp_ref, verdict or "Pending"),
                title=frappe._("Final Inspection Gate Blocked"),
            )


def before_submit(doc, method=None):
    # Re-verify strict export rules at submit time
    if getattr(frappe.flags, "ignore_dispatch_gate_checks", False):
        return
    channel = (doc.get("custom_distribution_channel") or "").strip()
    if channel == "Export Shipment" and not bool(doc.get("custom_is_covered_truck")):
        frappe.throw(
            frappe._(
                "Export Shipment Protocol: 'Covered Truck Verified' must be "
                "checked before submitting an Export Dispatch."
            ),
            title=frappe._("Covered Truck Required"),
        )
