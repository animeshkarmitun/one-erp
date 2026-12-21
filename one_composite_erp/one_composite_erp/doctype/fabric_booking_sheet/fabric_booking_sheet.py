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
from frappe.utils import flt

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
