# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

class TestVesselBookingRequest(FrappeTestCase):
	def test_carton_cbm_calculation(self):
		"""
		Verifies the exact Yusen logistics formula:
		13,704 pcs @ 24 pcs/ctn = 571 cartons
		27 x 15 x 16 inches = 60.624 CBM
		"""
		customer_name = "Knights Apparel LLC"
		if not frappe.db.exists("Customer", customer_name):
			c_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "All Customer Groups"
			terr = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"
			doc_c = frappe.new_doc("Customer")
			doc_c.customer_name = customer_name
			doc_c.customer_group = c_group
			doc_c.territory = terr
			doc_c.save(ignore_permissions=True)

		supplier_name = "Yusen Logistics (BD) Ltd"
		if not frappe.db.exists("Supplier", supplier_name):
			s_group = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
			doc_s = frappe.new_doc("Supplier")
			doc_s.supplier_name = supplier_name
			doc_s.supplier_group = s_group
			doc_s.save(ignore_permissions=True)

		vbr = frappe.new_doc("Vessel Booking Request")
		vbr.booking_date = "2026-10-19"
		vbr.vessel_cutoff_date = "2026-10-19"
		vbr.destination_dc_code = "WAX"
		vbr.freight_forwarder = supplier_name
		vbr.consignee = customer_name

		vbr.append("items", {
			"four_digit_style": "FF1L",
			"kerp_style": "C4MFF1LCOS",
			"qty_units": 13704,
			"pcs_per_ctn": 24,
			"wt_per_ctn_kg": 16.50,
			"net_wt_per_ctn_kg": 15.00,
			"ctn_length_in": 27.0,
			"ctn_width_in": 15.0,
			"ctn_height_in": 16.0,
			"draft_invoice_group": "Inv # 03"
		})

		vbr.save(ignore_permissions=True)

		item = vbr.items[0]
		self.assertEqual(item.cartons, 571)
		self.assertEqual(vbr.total_cartons, 571)
		self.assertEqual(vbr.total_qty_units, 13704)
		self.assertAlmostEqual(item.cbm, 60.624, places=2)
		self.assertAlmostEqual(vbr.total_cbm, 60.624, places=2)
		self.assertEqual(item.utw_po_no, "PO Missing")
		self.assertEqual(item.online_ebooking_no, "PO Missing")
		self.assertEqual(item.total_weight_kg, 571 * 16.50)
