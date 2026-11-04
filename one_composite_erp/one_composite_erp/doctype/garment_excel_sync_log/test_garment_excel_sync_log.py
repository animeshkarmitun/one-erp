# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import os
import openpyxl
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

from one_composite_erp.one_composite_erp.doctype.garment_excel_sync_log.garment_excel_sync_log import process_sync


class TestGarmentExcelSyncLog(FrappeTestCase):
	def _create_mock_merchandising_excel(self, file_path, row1_pi="", row2_eta="2026-10-20", row2_po="PO-1002"):
		wb = openpyxl.Workbook()
		ws = wb.active
		ws.title = "KA"

		# Row 1: Grand total / summary (messy legacy sheet header to be ignored)
		ws.append(["389590", "60768", "36772", "0", "44278", "141818"])

		# Row 2: Signature header columns
		ws.append([
			"Season", "Factory", "Account", "Cust group", "Customer", "Bulk#",
			"HBI_PO", "Product Type", "5 Digit Style", "Confirmed qty", "EX-FTY",
			"Fabric Mill", "Source", "Fabric#1", "Fabric#2", "Fabric#3", "PI #",
			"Fabric ETD", "Fabric ETA", "Embellishment", "Art Code", "Final Price",
			"Scale", "Merchandiser", "Shipped", "Balance"
		])

		# 5 Rows of merchandising data
		rows = [
			["SP25", "ONE", "Dipok", "KA/GFS", "TEST-CUST-KA", "BLK001", "PO-1001", "4D01", "5D001", 5000, "2026-11-01", "ONE", "Local", "KNT1001 (100 COTTON 180 GSM)", "", "", row1_pi, "2026-10-01", "2026-10-15", "None", "ART01", 4.50, "S-XL", "Dipok", 0, 5000],
			["SP25", "ONE", "Dipok", "KA/GFS", "TEST-CUST-KA", "BLK002", row2_po, "4D02", "5D002", 3000, "2026-11-10", "FAFA", "Import", "KNT1002 (100 POLY 140 GSM)", "", "", "PI-INIT-02", "2026-10-05", row2_eta, "Print", "ART02", 5.20, "S-XXL", "Munir", 0, 3000],
			["SP25", "ONE", "Dipok", "KA/GFS", "TEST-CUST-KA", "BLK003", "PO-1003", "4D03", "5D003", 2500, "2026-11-15", "UDT", "Import", "FLC2001 (80 COTTON 20 POLY 280 GSM)", "", "", "PI-INIT-03", "2026-10-10", "2026-10-25", "Embroidery", "ART03", 6.80, "M-XL", "Mr. Razzak", 0, 2500],
			["SP25", "ONE", "Dipok", "KA/GFS", "TEST-CUST-KA", "BLK004", "PO-1004", "4D04", "5D004", 4200, "2026-11-20", "ONE", "Local", "RIB3001 (95 COTTON 5 SPANDEX 200 GSM)", "", "", "PI-INIT-04", "2026-10-12", "2026-10-28", "None", "ART04", 3.90, "XS-L", "Mr. Mamun", 0, 4200],
			["SP25", "ONE", "Dipok", "KA/GFS", "TEST-CUST-KA", "BLK005", "PO-1005", "4D05", "5D005", 6000, "2026-11-25", "ONE", "Local", "KNT1001 (100 COTTON 180 GSM)", "", "", "PI-INIT-05", "2026-10-15", "2026-10-30", "G/Dye", "ART05", 5.00, "S-XXL", "Mr. Arif", 0, 6000],
		]
		for r in rows:
			ws.append(r)

		wb.save(file_path)

	def test_bidirectional_excel_sync_and_upsert(self):
		"""
		Prompt 8 Verification Flow:
		1) Imports 5 rows from Master sheet-SP25 (creating new Items, Fabrics, and Sales Orders).
		2) Simulates a manual UI edit in ERPNext (updating custom_supplier_pi_no on Row 1).
		3) Re-uploads the Excel sheet with an updated Fabric ETA and HBI_PO on Row 2,
		   and verifies that Row 2 is updated in-place without creating duplicate Sales Order Items
		   and without overwriting the UI edit on Row 1.
		"""
		# Clean up any leftover test records from prior runs
		frappe.db.delete("Sales Order Item", {"item_code": ["in", ["5D001", "5D002", "5D003", "5D004", "5D005"]]})
		frappe.db.delete("Sales Order", {"customer": "TEST-CUST-KA"})
		frappe.db.delete("Item", {"item_code": ["in", ["5D001", "5D002", "5D003", "5D004", "5D005"]]})
		frappe.db.delete("Fabric Master", {"fabric_code": ["in", ["KNT1001", "KNT1002", "FLC2001", "RIB3001"]]})
		frappe.db.delete("Customer", {"name": "TEST-CUST-KA"})
		frappe.db.commit()

		temp_dir = os.path.abspath(frappe.get_site_path("public", "files"))
		os.makedirs(temp_dir, exist_ok=True)
		file1_path = os.path.join(temp_dir, "test_sp25_upload_1.xlsx")
		self._create_mock_merchandising_excel(file1_path)

		# 1) First Upload: Commit mode
		sync_log = frappe.get_doc({
			"doctype": "Garment Excel Sync Log",
			"excel_file": file1_path,
			"template_type": "Auto-Detect",
			"sync_mode": "Commit (Insert & Update)"
		})
		sync_log.insert(ignore_permissions=True)

		res = process_sync(sync_log.name)
		sync_log.reload()

		self.assertIn(sync_log.status, ["Completed", "Completed with Warnings"])
		self.assertEqual(sync_log.rows_created, 5)
		self.assertEqual(sync_log.template_type, "Merchandising Master Sheet (KA)")

		# Verify Auto-created Masters
		self.assertTrue(frappe.db.exists("Customer", "TEST-CUST-KA"))
		self.assertTrue(frappe.db.exists("Item", "5D001"))
		self.assertTrue(frappe.db.exists("Item", "5D002"))
		self.assertTrue(frappe.db.exists("Fabric Master", "KNT1001"))
		self.assertTrue(frappe.db.exists("Fabric Master", "FLC2001"))

		# Verify Sales Order created with 5 items
		so_name = frappe.db.get_value("Sales Order", {"customer": "TEST-CUST-KA", "custom_season": "SP25"}, "name")
		self.assertIsNotNone(so_name, "Sales Order was not created for customer and season")
		so_doc = frappe.get_doc("Sales Order", so_name)
		self.assertEqual(len(so_doc.items), 5)

		# 2) Simulate Manual UI Edit in ERPNext on Row 1 (BLK001)
		row1_item = None
		for item in so_doc.items:
			if item.custom_kerp_bulk_no == "BLK001":
				row1_item = item
				break
		self.assertIsNotNone(row1_item, "Row 1 (BLK001) not found in Sales Order items")

		manual_pi_val = "PI-MANUAL-EDIT-999"
		row1_item.custom_supplier_pi_no = manual_pi_val
		so_doc.save(ignore_permissions=True)

		# Verify UI edit persisted
		so_doc.reload()
		row1_refreshed = next(i for i in so_doc.items if i.custom_kerp_bulk_no == "BLK001")
		self.assertEqual(row1_refreshed.custom_supplier_pi_no, manual_pi_val)

		# 3) Create Modified Excel: Row 2 has updated ETA and PO#
		file2_path = os.path.join(temp_dir, "test_sp25_upload_2.xlsx")
		updated_eta = "2026-11-05"
		updated_po = "PO-UPDATED-9999"
		self._create_mock_merchandising_excel(file2_path, row2_eta=updated_eta, row2_po=updated_po)

		# Re-upload the Excel sheet in Commit mode
		sync_log2 = frappe.get_doc({
			"doctype": "Garment Excel Sync Log",
			"excel_file": file2_path,
			"template_type": "Auto-Detect",
			"sync_mode": "Commit (Insert & Update)"
		})
		sync_log2.insert(ignore_permissions=True)

		res2 = process_sync(sync_log2.name)
		sync_log2.reload()

		self.assertIn(sync_log2.status, ["Completed", "Completed with Warnings"])
		self.assertGreaterEqual(sync_log2.rows_updated, 1, "At least Row 2 should be updated")

		# 4) Verify Idempotent UPSERT & Preservation of Manual UI Edit
		so_doc.reload()
		# Must STILL have exactly 5 items (no duplicates!)
		self.assertEqual(len(so_doc.items), 5, "Duplicate items were incorrectly created on re-upload!")

		# Row 2 (BLK002) must be updated in-place
		row2_updated = next((i for i in so_doc.items if i.custom_kerp_bulk_no == "BLK002"), None)
		self.assertIsNotNone(row2_updated, "Row 2 (BLK002) not found in Sales Order")
		self.assertEqual(row2_updated.custom_hbi_po_no, updated_po)
		self.assertEqual(str(getdate(row2_updated.custom_fabric_eta)), updated_eta)

		# Row 1 (BLK001) must PRESERVE the manual UI edit
		row1_final = next(i for i in so_doc.items if i.custom_kerp_bulk_no == "BLK001")
		self.assertEqual(
			row1_final.custom_supplier_pi_no,
			manual_pi_val,
			"Manual UI edit on Row 1 was overwritten by re-upload!"
		)
