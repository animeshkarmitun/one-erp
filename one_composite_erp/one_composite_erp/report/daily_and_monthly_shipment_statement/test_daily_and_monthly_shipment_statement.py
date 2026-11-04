# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from one_composite_erp.one_composite_erp.report.daily_and_monthly_shipment_statement.daily_and_monthly_shipment_statement import execute

class TestDailyAndMonthlyShipmentStatement(FrappeTestCase):
	def test_seven_point_realization_summary(self):
		"""
		Verifies the 7-point Short/Excess shipment summary math from Export - 2015.xlsx:
		1. Order Qty
		2. Shipped Qty
		3. Short Qty
		4. Excess Qty
		5. Net Short/Excess Qty
		6. Net Short/Excess Value US$
		7. Net % Excess/Short Shipment
		"""
		customer_name = "TEST-BUYER-HBI"
		if not frappe.db.exists("Customer", customer_name):
			c_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "All Customer Groups"
			terr = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"
			doc_c = frappe.new_doc("Customer")
			doc_c.customer_name = customer_name
			doc_c.customer_group = c_group
			doc_c.territory = terr
			doc_c.save(ignore_permissions=True)

		item_code = "TEST-RPT-ITEM"
		if not frappe.db.exists("Item", item_code):
			doc_i = frappe.new_doc("Item")
			doc_i.item_code = item_code
			doc_i.item_name = "Test Report Item"
			doc_i.item_group = "All Item Groups"
			doc_i.is_stock_item = 0
			doc_i.save(ignore_permissions=True)

		# Short Shipment Invoice: Order 10,000, Shipped 9,500
		inv1 = frappe.new_doc("Sales Invoice")
		inv1.customer = customer_name
		inv1.posting_date = "2026-10-01"
		inv1.custom_ex_factory_date = "2026-10-01"
		inv1.custom_order_qty_total = 10000
		inv1.append("items", {
			"item_code": item_code,
			"qty": 9500,
			"rate": 10.0,
			"amount": 95000.0
		})
		inv1.save(ignore_permissions=True)

		# Excess Shipment Invoice: Order 10,000, Shipped 10,800
		inv2 = frappe.new_doc("Sales Invoice")
		inv2.customer = customer_name
		inv2.posting_date = "2026-10-02"
		inv2.custom_ex_factory_date = "2026-10-02"
		inv2.custom_order_qty_total = 10000
		inv2.append("items", {
			"item_code": item_code,
			"qty": 10800,
			"rate": 10.0,
			"amount": 108000.0
		})
		inv2.save(ignore_permissions=True)

		columns, data, message, chart, summary = execute({"customer": customer_name})

		summary_dict = {s["label"]: s["value"] for s in summary}
		self.assertEqual(summary_dict["1. Order Qty (Pcs)"], 20000)
		self.assertEqual(summary_dict["2. Shipped Qty (Pcs)"], 20300)
		self.assertEqual(summary_dict["3. Short Qty (Pcs)"], 500)
		self.assertEqual(summary_dict["4. Excess Qty (Pcs)"], 800)
		self.assertEqual(summary_dict["5. Net Short/Excess Qty"], 300)
		self.assertEqual(summary_dict["7. Net % Excess/Short"], "+1.50%")
