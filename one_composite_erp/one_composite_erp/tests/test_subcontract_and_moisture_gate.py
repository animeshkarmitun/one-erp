# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""Phase D Verification: Subcontract Challan (P/E) & Packing Room Humidity SOP."""

import frappe
from frappe.tests.utils import FrappeTestCase

from one_composite_erp.one_composite_erp.doctype.packing_room_humidity_log.packing_room_humidity_log import (
    is_packing_humidity_safe,
)


class TestSubcontractAndMoistureGate(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def test_subcontract_challan_balance_and_qa_gate(self):
        sc = frappe.new_doc("Subcontract Challan")
        sc.company = frappe.defaults.get_global_default("company")
        sc.style_code = "M5G8O"
        sc.sent_qty = 1000
        sc.returned_qty = 700
        sc.rejected_qty = 20
        sc.first_qa_passed = 0
        sc.insert(ignore_permissions=True)
        self.assertEqual(sc.balance_qty, 280.0)

        with self.assertRaises(frappe.ValidationError):
            sc.submit()

        sc.reload()
        sc.first_qa_passed = 1
        sc.save(ignore_permissions=True)
        sc.submit()
        self.assertEqual(sc.docstatus, 1)
        self.assertTrue(sc.name.startswith("SC-20"))
        self.assertNotIn(".YYYY.", sc.name)

    def test_humidity_sop_thresholds(self):
        company = frappe.defaults.get_global_default("company")

        ok_log = frappe.new_doc("Packing Room Humidity Log")
        ok_log.company = company
        ok_log.zone = "Packing Room"
        ok_log.humidity_pct = 62
        ok_log.insert(ignore_permissions=True)
        self.assertEqual(ok_log.status_action, "OK for Packing")
        self.assertTrue(is_packing_humidity_safe(company))

        hold_log = frappe.new_doc("Packing Room Humidity Log")
        hold_log.company = company
        hold_log.zone = "Packing Room"
        hold_log.humidity_pct = 71
        hold_log.insert(ignore_permissions=True)
        self.assertEqual(hold_log.status_action, "Hold - Move to Dehumidifying Room")
        self.assertFalse(is_packing_humidity_safe(company))

        dehum = frappe.new_doc("Packing Room Humidity Log")
        dehum.company = company
        dehum.zone = "Dehumidifying Room"
        dehum.humidity_pct = 42
        dehum.insert(ignore_permissions=True)
        self.assertEqual(dehum.status_action, "Dehumidifying Active (<45%)")

        rel = frappe.new_doc("Packing Room Humidity Log")
        rel.company = company
        rel.zone = "Dehumidifying Room"
        rel.humidity_pct = 55
        rel.dwell_hours = 2.5
        rel.insert(ignore_permissions=True)
        self.assertEqual(rel.status_action, "Released for Packing (<60%)")
        self.assertTrue(ok_log.name.startswith("HUM-20"))
        self.assertNotIn(".YYYY.", ok_log.name)
