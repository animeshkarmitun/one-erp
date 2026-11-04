# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from one_composite_erp.one_composite_erp.page.garment_master_sheet.garment_master_sheet import (
	get_master_sheet_data,
	update_master_sheet_cell
)

class TestGarmentMasterSheet(FrappeTestCase):
	def test_master_sheet_api_and_inline_cell_update(self):
		"""
		Tests get_master_sheet_data query and update_master_sheet_cell API.
		Verifies pinned totals calculation and 21-day warning logic.
		"""
		customer_name = "TEST-GRID-CUSTOMER"
		if not frappe.db.exists("Customer", customer_name):
			c_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "All Customer Groups"
			terr = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"
			doc_c = frappe.new_doc("Customer")
			doc_c.customer_name = customer_name
			doc_c.customer_group = c_group
			doc_c.territory = terr
			doc_c.save(ignore_permissions=True)

		item_code = "TEST-GRID-ITEM"
		if not frappe.db.exists("Item", item_code):
			doc_i = frappe.new_doc("Item")
			doc_i.item_code = item_code
			doc_i.item_name = "Test Grid Item"
			doc_i.item_group = "All Item Groups"
			doc_i.is_stock_item = 0
			doc_i.save(ignore_permissions=True)

		so = frappe.new_doc("Sales Order")
		so.customer = customer_name
		so.transaction_date = "2026-10-10"
		so.delivery_date = "2026-11-30"
		so.custom_season = "SP25"

		# Row 1: Local mill, 1000 pcs, warning: missing HBI PO
		so.append("items", {
			"item_code": item_code,
			"qty": 1000,
			"rate": 10.0,
			"custom_fabric_mill": "ONE",
			"custom_ex_fty_date": "2026-11-20",
			"custom_hbi_po_no": ""
		})

		# Row 2: Import mill, 2000 pcs, warning: ETA within 21 days of EX-FTY
		so.append("items", {
			"item_code": item_code,
			"qty": 2000,
			"rate": 12.0,
			"custom_fabric_mill": "FAFA",
			"custom_ex_fty_date": "2026-11-20",
			"custom_fabric_eta": "2026-11-05",  # 15 days diff (< 21 days)
			"custom_hbi_po_no": "PO12345"
		})

		so.save(ignore_permissions=True)

		# 1. Test get_master_sheet_data
		res = get_master_sheet_data({"season": "SP25"})
		data = res["data"]
		summary = res["summary"]

		self.assertGreaterEqual(summary["total_confirmed_qty"], 3000)
		
		# Find the created rows
		target_row1 = next((r for r in data if r["so_item_name"] == so.items[0].name), None)
		target_row2 = next((r for r in data if r["so_item_name"] == so.items[1].name), None)

		self.assertIsNotNone(target_row1)
		self.assertIsNotNone(target_row2)
		self.assertTrue(target_row1["is_warning"])  # Missing HBI PO
		self.assertTrue(target_row2["is_warning"])  # ETA < 21 days

		# 2. Test update_master_sheet_cell inline editing
		update_res = update_master_sheet_cell(so.items[0].name, "custom_shipped_qty", 400)
		self.assertEqual(update_res["status"], "success")
		self.assertEqual(update_res["balance_qty"], 600)  # 1000 - 400
