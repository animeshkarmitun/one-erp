# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

class TestCommercialInvoiceHologramItem(FrappeTestCase):
	def test_hologram_valuation_and_reduction_math(self):
		"""
		Verifies the exact 5-line US Customs Collegiate Hologram math from AGENT.md:
		- Sub Total Finished Goods: $547,908.48
		- Sub Total Holograms: 61,632 pcs @ $0.065 = $4,006.08
		- Total Customs Declaration: $551,914.56
		- Line Item Reduction Holograms: -$4,006.08
		- Net Invoice Total Payable: $547,908.48
		"""
		# Ensure test customer
		customer_name = "Knights Apparel LLC"
		if not frappe.db.exists("Customer", customer_name):
			c_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "All Customer Groups"
			terr = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"
			doc_c = frappe.new_doc("Customer")
			doc_c.customer_name = customer_name
			doc_c.customer_group = c_group
			doc_c.territory = terr
			doc_c.save(ignore_permissions=True)

		# Ensure test item
		item_code = "TEST-MFF1L"
		if not frappe.db.exists("Item", item_code):
			doc_i = frappe.new_doc("Item")
			doc_i.item_code = item_code
			doc_i.item_name = "MFF1L Sweatshirt"
			doc_i.item_group = "All Item Groups"
			doc_i.is_stock_item = 0
			doc_i.save(ignore_permissions=True)

		si = frappe.new_doc("Sales Invoice")
		si.customer = customer_name
		si.posting_date = "2026-02-26"
		si.custom_exp_no = "0132-000352-26"
		si.custom_sales_contract_no = "UTW-2027-01-ON"

		# Garment item line
		si.append("items", {
			"item_code": item_code,
			"qty": 61632,
			"rate": 8.89,
			"amount": 547908.48,
			"custom_component_style": "MFF1L",
			"custom_pcs_per_ctn": 24,
			"custom_ctn_l": 27.0,
			"custom_ctn_w": 15.0,
			"custom_ctn_h": 16.0
		})

		# Hologram line
		si.append("custom_hologram_items", {
			"part_id": "HTML1",
			"kerp_style": "MFF1L",
			"hts_code": "6110.20.2041",
			"qty_pieces": 61632,
			"value_per_pc": 0.065
		})

		# Prompt 7 discounts
		si.custom_less_lc_trade_discount_usd = 1000.00
		si.custom_local_agent_commission_usd = 500.00

		si.save(ignore_permissions=True)

		# Assert exact 5-line Hologram customs math
		self.assertAlmostEqual(si.custom_subtotal_finished_goods_usd, 547908.48, places=2)
		self.assertAlmostEqual(si.custom_subtotal_holograms_usd, 4006.08, places=2)
		self.assertAlmostEqual(si.custom_total_customs_declaration_usd, 551914.56, places=2)
		self.assertAlmostEqual(si.custom_line_item_reduction_holograms_usd, -4006.08, places=2)
		self.assertAlmostEqual(si.custom_net_invoice_total_usd, 547908.48, places=2)

		# Assert Cartons and Net FOB (Prompt 7)
		# 61632 / 24 = 2568 cartons
		self.assertEqual(si.custom_total_cartons, 2568)
		# Net FOB = 547,908.48 - 1,000 - 500 = 546,408.48
		self.assertAlmostEqual(si.custom_net_fob_amount_usd, 546408.48, places=2)
