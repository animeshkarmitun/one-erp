# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 16 Verification: Demo Seed Data (sourcing demo records from the
Head Office Excel sheets).
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today

from one_composite_erp.one_composite_erp.utils.seed_sourcing_demo import seed_sourcing_demo_data


class TestSourcingDemoSeed(FrappeTestCase):
    def test_seed_sourcing_demo_data(self):
        """Seed populates fabrics, styles, tier POs, GRN + QC results."""
        result = seed_sourcing_demo_data()
        self.assertEqual(result["status"], "success")

        # Fabric masters from the KNT list
        for code in ("KNT1357", "KNT1684", "KNT1971", "FLC562", "RIB072"):
            self.assertTrue(frappe.db.exists("Fabric Master", code), f"missing {code}")

        # Buyers from the Excel sheets
        for buyer in ("GFS", "ACADEMY, LTD.", "Knights Apparel LLC"):
            self.assertTrue(frappe.db.exists("Customer", buyer), f"missing buyer {buyer}")

        # Sales Orders with the demo styles (SP27)
        styles = frappe.get_all(
            "Sales Order Item",
            filters={"custom_5_digit_style": ["in", ["M5G8O", "MFF1L", "MEC3Y"]]},
            pluck="parent",
        )
        self.assertTrue(styles)

        # Draft POs carry multi-tier assignments incl. the USD PO
        tiers = {
            frappe.db.get_value("Purchase Order", p, "custom_approval_tier")
            for p in frappe.get_all(
                "Purchase Order", filters={"docstatus": 0}, pluck="name"
            )
        }
        self.assertIn(result["usd_po"], frappe.get_all("Purchase Order", pluck="name"))
        self.assertTrue(any("Tier 4" in t for t in tiers if t))   # 1.05 Cr M5G8O PO
        self.assertTrue(any("Tier 3" in t for t in tiers if t))   # 35.9 L + USD PO
        self.assertTrue(any("Tier 2" in t for t in tiers if t))   # 15.9 L EC3Y

        # Supplier PI #s from the Excel data
        pis = {
            frappe.db.get_value("Purchase Order", p, "custom_supplier_pi_no")
            for p in frappe.get_all("Purchase Order", filters={"docstatus": 0}, pluck="name")
        }
        self.assertIn("WY240717O", pis)
        self.assertIn("H24158", pis)

        # GRN received into the Fabric Store + QC results today
        self.assertTrue(result["grn"])
        grn_item = frappe.get_all(
            "Purchase Receipt Item",
            filters={"parent": result["grn"], "custom_barcoded_roll_id": ["is", "set"]},
            pluck="name",
        )
        self.assertTrue(grn_item)

        qc_today = frappe.get_all(
            "Garment QC Inspection", filters={"inspection_date": today()}, pluck="name"
        )
        self.assertGreaterEqual(len(qc_today), 2)

        # Cutting floor: one requisition waiting / issued
        self.assertTrue(result["floor_mr"])

        # Idempotency: re-run does not duplicate Sales Orders
        so_before = frappe.get_all(
            "Sales Order", filters={"custom_season": "SP27"}, pluck="name"
        )
        seed_sourcing_demo_data()
        so_after = frappe.get_all(
            "Sales Order", filters={"custom_season": "SP27"}, pluck="name"
        )
        self.assertEqual(len(so_before), len(so_after))
