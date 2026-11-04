# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from one_composite_erp.setup.install import seed_buyer_approved_supplier_matrix


class TestBuyerApprovedSupplierMatrix(FrappeTestCase):
	def test_matrix_seeded_with_mills(self):
		"""Prompt 13 seed: FAFA / UDT / Marbtex / ONE / YKK scorecards exist."""
		seed_buyer_approved_supplier_matrix()

		fabric_rows = frappe.get_all(
			"Buyer Approved Supplier Matrix",
			filters={"material_category": "Fabric"},
			fields=["supplier", "star_rating", "on_time_delivery_pct", "quality_score_pct"],
		)
		self.assertEqual(len(fabric_rows), 4)

		by_supplier = {r.supplier: r for r in fabric_rows}
		# FAFA Textiles: 4.2 stars, 89% on-time, 95% quality
		self.assertAlmostEqual(by_supplier["FAFA"].star_rating, 4.2, places=1)
		self.assertEqual(by_supplier["FAFA"].on_time_delivery_pct, 89)
		self.assertEqual(by_supplier["FAFA"].quality_score_pct, 95)

		# UDT Industries: 3.8 / 76 / 92
		self.assertAlmostEqual(by_supplier["UDT"].star_rating, 3.8, places=1)
		self.assertEqual(by_supplier["UDT"].on_time_delivery_pct, 76)
		self.assertEqual(by_supplier["UDT"].quality_score_pct, 92)

		# ONE In-House Knitting: 4.8 / 96 / 98
		self.assertAlmostEqual(by_supplier["ONE"].star_rating, 4.8, places=1)
		self.assertEqual(by_supplier["ONE"].on_time_delivery_pct, 96)
		self.assertEqual(by_supplier["ONE"].quality_score_pct, 98)

		# Trims: YKK Bangladesh
		ykk = frappe.db.get_value(
			"Buyer Approved Supplier Matrix",
			{"material_category": "Trims & Accessories"},
			["supplier", "approval_status"],
			as_dict=True,
		)
		self.assertEqual(ykk.supplier, "YKK Bangladesh")
		self.assertEqual(ykk.approval_status, "Approved")
