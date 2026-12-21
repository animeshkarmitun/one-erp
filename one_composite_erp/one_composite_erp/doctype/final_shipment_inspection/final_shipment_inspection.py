# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
Final Shipment Inspection (FR-7.1) — Ground Floor Buyer Final Inspection Gate.

- Supports AQL 1.0 / 1.5 / 2.5 (`Total = Major + Minor <= Max Allowed -> PASSED`).
- On `FAILED`, assigns `rework_warehouse` (Rework Hold) and requires a
  Rectification Note before submitting.
- Unlocks Export `Delivery Note` submission when `verdict == PASSED`.
"""
import frappe
from frappe.model.document import Document
from frappe.utils import cint, today

from one_composite_erp.setup.store_setup import get_warehouse_by_zone


class FinalShipmentInspection(Document):
    def validate(self):
        if not self.company:
            self.company = frappe.defaults.get_global_default("company")
        if not self.inspection_date:
            self.inspection_date = today()
        if not self.inspector:
            self.inspector = frappe.session.user
        if self.sales_order and not self.customer:
            self.customer = frappe.db.get_value("Sales Order", self.sales_order, "customer")

        total_defects = cint(self.major_defects) + cint(self.minor_defects)
        if total_defects <= cint(self.max_allowed_defects):
            self.verdict = "PASSED"
        else:
            self.verdict = "FAILED"
            if not self.rework_warehouse and self.company:
                self.rework_warehouse = get_warehouse_by_zone("Rework Hold", company=self.company)

    def before_submit(self):
        if self.verdict == "FAILED" and not (self.rectification_note or "").strip():
            frappe.throw(
                frappe._(
                    "A Rectification Note is required when Buyer Final Inspection "
                    "fails, so goods can route to Rework Hold."
                )
            )
