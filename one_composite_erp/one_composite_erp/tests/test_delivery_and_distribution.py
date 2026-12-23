# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""Phase E Verification: Final Shipment Inspection & Covered-Truck Dispatch Gate."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today

from one_composite_erp.one_composite_erp.overrides.delivery_note import validate as dn_validate


class TestDeliveryAndDistribution(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def test_final_inspection_fail_requires_rectification_note(self):
        fsi = frappe.new_doc("Final Shipment Inspection")
        fsi.company = frappe.defaults.get_global_default("company")
        fsi.aql_level = "2.5"
        fsi.sample_size = 125
        fsi.major_defects = 6
        fsi.minor_defects = 2
        fsi.max_allowed_defects = 5
        fsi.insert(ignore_permissions=True)
        self.assertEqual(fsi.verdict, "FAILED")
        self.assertTrue(fsi.rework_warehouse)

        with self.assertRaises(frappe.ValidationError):
            fsi.submit()

        fsi.reload()
        fsi.rectification_note = "Re-press and remove loose threads"
        fsi.save(ignore_permissions=True)
        fsi.submit()
        self.assertEqual(fsi.docstatus, 1)

        # Delivery Note linked to FAILED Final Inspection must be blocked
        dn = frappe.new_doc("Delivery Note")
        dn.company = fsi.company
        dn.posting_date = today()
        dn.custom_distribution_channel = "Export Shipment"
        dn.custom_final_inspection_ref = fsi.name
        dn.custom_is_covered_truck = 1
        with self.assertRaises(frappe.ValidationError):
            dn_validate(dn)

    def test_final_inspection_pass_allows_covered_export_validation(self):
        fsi = frappe.new_doc("Final Shipment Inspection")
        fsi.company = frappe.defaults.get_global_default("company")
        fsi.aql_level = "2.5"
        fsi.sample_size = 125
        fsi.major_defects = 2
        fsi.minor_defects = 1
        fsi.max_allowed_defects = 5
        fsi.insert(ignore_permissions=True)
        fsi.submit()
        self.assertEqual(fsi.verdict, "PASSED")

        dn = frappe.new_doc("Delivery Note")
        dn.company = fsi.company
        dn.posting_date = today()
        dn.custom_distribution_channel = "Export Shipment"
        dn.custom_final_inspection_ref = fsi.name
        dn.custom_is_covered_truck = 1
        dn_validate(dn)  # should not raise
        self.assertTrue(fsi.name.startswith("FSI-20"))
        self.assertNotIn(".YYYY.", fsi.name)

    def test_residual_closeout_transfer_splits_stock_lot_and_leftover(self):
        from one_composite_erp.one_composite_erp.page.oneerp_export_desk.oneerp_export_desk import (
            create_residual_closeout_transfer,
        )

        company = frappe.defaults.get_global_default("company")
        item_code = frappe.db.get_value("Item", {"is_stock_item": 1, "disabled": 0}, "name")
        if not item_code:
            item = frappe.new_doc("Item")
            item.item_code = "TEST-RESIDUAL-TEE"
            item.item_name = "Test Residual Tee"
            item.item_group = frappe.db.get_value("Item Group", {"is_group": 0}, "name") or "All Item Groups"
            item.stock_uom = "Nos"
            item.is_stock_item = 1
            item.insert(ignore_permissions=True)
            item_code = item.name

        res = create_residual_closeout_transfer(
            item_code=item_code,
            stock_lot_qty=35,
            leftover_qty=12,
            company=company,
            remarks="Unit test closeout",
        )
        self.assertTrue(frappe.db.exists("Stock Entry", res["name"]))
        se = frappe.get_doc("Stock Entry", res["name"])
        self.assertEqual(len(se.items), 2)
        self.assertEqual(se.items[0].qty, 35)
        self.assertEqual(se.items[1].qty, 12)
        self.assertIn("Stock Lot", se.items[0].t_warehouse)
        self.assertIn("Leftover", se.items[1].t_warehouse)
