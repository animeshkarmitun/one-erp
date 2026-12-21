# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
Subcontract Challan (FR-4.2) — Outbound P/E (Print/Embroidery) & Job-Work Tracker.

- Enforces 1st QA Check before sending cut panels out.
- Auto-calculates Balance Qty = Sent - Returned - Rejected.
- Tracks 2nd QA Check upon return before releasing to sewing/store.
"""
import frappe
from frappe.model.document import Document
from frappe.utils import flt

from one_composite_erp.setup.store_setup import get_warehouse_by_zone


class SubcontractChallan(Document):
    def validate(self):
        if not self.company:
            self.company = frappe.defaults.get_global_default("company")
        if not self.transit_warehouse and self.company:
            self.transit_warehouse = get_warehouse_by_zone("Subcontract Transit", company=self.company)

        self.balance_qty = max(
            0.0,
            round(flt(self.sent_qty) - flt(self.returned_qty) - flt(self.rejected_qty), 3),
        )

    def before_submit(self):
        if not bool(self.first_qa_passed):
            frappe.throw(
                frappe._(
                    "1st QA Check must be passed before submitting an outward "
                    "Print/Embroidery Subcontract Challan."
                )
            )
