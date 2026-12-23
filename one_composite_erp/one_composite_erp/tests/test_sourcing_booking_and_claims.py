# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""Phase B Verification: Fabric Booking Sheet (OCML-QR-178) & Source Routing."""

import frappe
from frappe.tests.utils import FrappeTestCase


class TestSourcingBookingAndClaims(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def _ensure_fabric(self, code="KNT-BOOK-01"):
        if not frappe.db.exists("Fabric Master", code):
            fm = frappe.new_doc("Fabric Master")
            fm.fabric_code = code
            fm.fabric_category = "Knit"
            fm.gsm = 160
            fm.insert(ignore_permissions=True)
        return code

    def test_part_wise_bulk_sample_autosum_and_import_route(self):
        company = frappe.defaults.get_global_default("company")
        fabric = self._ensure_fabric()
        doc = frappe.new_doc("Fabric Booking Sheet")
        doc.company = company
        doc.order_classification = "BUYER"
        doc.source_route = "Import (LC)"
        doc.append("part_items", {
            "color": "Navy",
            "garment_part": "Body / Sleeve / Hood",
            "fabric_code": fabric,
            "bulk_kg": 1200,
            "sample_kg": 25,
        })
        doc.append("part_items", {
            "color": "Navy",
            "garment_part": "Cuff",
            "fabric_code": fabric,
            "bulk_kg": 150,
            "sample_kg": 5,
        })
        doc.insert(ignore_permissions=True)
        self.assertEqual(doc.total_bulk_kg, 1350.0)
        self.assertEqual(doc.total_sample_kg, 30.0)
        self.assertEqual(doc.grand_total_kg, 1380.0)
        self.assertEqual(doc.part_items[0].total_kg, 1225.0)
        doc.submit()
        self.assertEqual(doc.status, "Routed to Incoming QC")
        self.assertTrue(doc.name.startswith("FBS-20"))
        self.assertNotIn(".YYYY.", doc.name)

    def test_explode_booking_to_procurement_creates_pr(self):
        from one_composite_erp.one_composite_erp.doctype.fabric_booking_sheet.fabric_booking_sheet import (
            explode_booking_to_procurement,
        )

        company = frappe.defaults.get_global_default("company")
        fabric = self._ensure_fabric("KNT-BOOK-EXP-01")
        doc = frappe.new_doc("Fabric Booking Sheet")
        doc.company = company
        doc.order_classification = "SUB"
        doc.source_route = "In-House Mill"
        doc.append("part_items", {
            "color": "Black",
            "garment_part": "Body / Sleeve / Hood",
            "fabric_code": fabric,
            "bulk_kg": 400,
            "sample_kg": 10,
        })
        doc.insert(ignore_permissions=True)
        res = explode_booking_to_procurement(doc.name, auto_create_po=0)
        self.assertEqual(res["status"], "Exploded to PR/PO")
        self.assertEqual(res["total_kg"], 410.0)
        self.assertTrue(frappe.db.exists("Material Request", res["material_request"]))
        # Re-running updates in place (idempotent)
        res2 = explode_booking_to_procurement(doc.name, auto_create_po=0)
        self.assertEqual(res2["material_request"], res["material_request"])
        self.assertFalse(res2["pr_created"])

    def test_inter_company_cannot_self_source(self):
        company = frappe.defaults.get_global_default("company")
        fabric = self._ensure_fabric()
        doc = frappe.new_doc("Fabric Booking Sheet")
        doc.company = company
        doc.source_route = "Inter-Company"
        doc.inter_company_supplier = company
        doc.append("part_items", {
            "garment_part": "Rib",
            "fabric_code": fabric,
            "bulk_kg": 100,
            "sample_kg": 2,
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)
