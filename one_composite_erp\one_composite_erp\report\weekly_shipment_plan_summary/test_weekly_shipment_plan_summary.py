# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from one_composite_erp.one_composite_erp.report.weekly_shipment_plan_summary.weekly_shipment_plan_summary import execute

class TestWeeklyShipmentPlanSummary(FrappeTestCase):
	def test_weekly_shipment_report_execution(self):
		"""
		Verifies the 4 Executive Summary blocks and dynamic date pivot columns
		in the Weekly Shipment Plan Summary report.
		"""
		customer_name = "TEST-WEEKLY-CUSTOMER"
		if not frappe.db.exists("Customer", customer_name):
			c_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "All Customer Groups"
			terr = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"
			doc_c = frappe.new_doc("Customer")
			doc_c.customer_name = customer_name
			doc_c.customer_group = c_group
			doc_c.territory = terr
			doc_c.save(ignore_permissions=True)

		item_code = "TEST-W-ITEM"
		if not frappe.db.exists("Item", item_code):
			doc_i = frappe.new_doc("Item")
			doc_i.item_code = item_code
			doc_i.item_name = "Test Weekly Item"
			doc_i.item_group = "All Item Groups"
			doc_i.is_stock_item = 0
			doc_i.custom_4_digit_product_type = "FD30"
			doc_i.save(ignore_permissions=True)

		so = frappe.new_doc("Sales Order")
		so.customer = customer_name
		so.transaction_date = "2026-09-15"
		so.delivery_date = "2026-10-30"
		so.custom_season = "SP27"
		so.custom_factory_merchandiser = "Mr. Arif"

		so.append("items", {
			"item_code": item_code,
			"qty": 5000,
			"rate": 10.0,
			"custom_fabric_mill": "ONE"
		})

		so.append("custom_weekly_cutoffs", {
			"style_code": "FD30",
			"cutoff_date": "2026-09-25",
			"allocated_qty": 3000,
			"is_tba": 0
		})

		so.append("custom_weekly_cutoffs", {
			"style_code": "FD30",
			"allocated_qty": 2000,
			"is_tba": 1
		})

		so.save(ignore_permissions=True)

		columns, data, message, chart, summary = execute({"season": "SP27"})

		self.assertTrue(any(c["fieldname"] == "col_20260925" for c in columns))
		self.assertTrue("Block A: Fabrication & Source Breakdown" in message)
		self.assertTrue("Block B: Product Type Breakdown" in message)
		self.assertTrue("Block C: Merchandiser Wise Local vs. Import Fabric Order Summary" in message)
		self.assertTrue("Block D: Garment Dye (G/DYE) Special Styles Tracker" in message)

		summary_map = {s["label"]: s["value"] for s in summary}
		self.assertGreaterEqual(summary_map["Total Quantity"], 5000)
		self.assertGreaterEqual(summary_map["Local Fabric Qty"], 5000)
