# Copyright (c) 2026, One Composite Mills Ltd. and Contributors
# See license.txt

import json
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate, add_days

from one_composite_erp.one_composite_erp.page.garment_master_sheet.garment_master_sheet import (
    update_master_sheet_cell,
    get_cell_audit_history
)
from one_composite_erp.setup.install import setup_roles

class TestGarmentMasterAuditLog(FrappeTestCase):
    def setUp(self):
        super().setUp()
        setup_roles()

        # Create test item
        if not frappe.db.exists("Item", "TEST_AUDIT_STYLE_01"):
            item = frappe.new_doc("Item")
            item.item_code = "TEST_AUDIT_STYLE_01"
            item.item_name = "Test Audit Garment Style"
            item.item_group = "All Item Groups"
            item.stock_uom = "Nos"
            item.is_stock_item = 0
            item.custom_season = "SP25"
            item.custom_4_digit_product_type = "TEST"
            item.custom_5_digit_style = "MTEST"
            item.insert(ignore_permissions=True)

        # Create test customer
        if not frappe.db.exists("Customer", "TEST_AUDIT_BUYER"):
            cust = frappe.new_doc("Customer")
            cust.customer_name = "TEST_AUDIT_BUYER"
            cust.customer_group = "Commercial"
            cust.territory = "All Territories"
            cust.insert(ignore_permissions=True)

        # Create test Factory Merchandiser user
        if not frappe.db.exists("User", "test_mrcd@onecomposite.com"):
            u = frappe.new_doc("User")
            u.email = "test_mrcd@onecomposite.com"
            u.first_name = "Mr. Mamun"
            u.send_welcome_email = 0
            u.insert(ignore_permissions=True)
            u.add_roles("Factory Merchandiser")

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.flags.ignore_permission_checks = False
        super().tearDown()

    def test_audit_and_permissions(self):
        print("\n--- Running Prompt 9 RBAC & Audit Trail Verification ---")

        # 1. Create a baseline Sales Order
        so = frappe.new_doc("Sales Order")
        so.customer = "TEST_AUDIT_BUYER"
        so.transaction_date = nowdate()
        so.delivery_date = add_days(nowdate(), 30)
        so.custom_season = "SP25"
        so.custom_factory_unit = "ONE - Unit 1"
        so.custom_factory_merchandiser = "Mr. Mamun"
        so.append("items", {
            "item_code": "TEST_AUDIT_STYLE_01",
            "qty": 500,
            "rate": 12.50,
            "custom_kerp_bulk_no": "1362001",
            "custom_supplier_pi_no": "PI-INITIAL-01",
            "delivery_date": add_days(nowdate(), 30)
        })
        so.append("items", {
            "item_code": "TEST_AUDIT_STYLE_01",
            "qty": 200,
            "rate": 12.50,
            "custom_kerp_bulk_no": "1362002",
            "custom_supplier_pi_no": "PI-INITIAL-02",
            "delivery_date": add_days(nowdate(), 30)
        })
        so.insert(ignore_permissions=True)
        frappe.db.commit()

        so_item_1 = so.items[0].name
        so_item_2 = so.items[1].name

        # --- STEP 1: Verify Master Grid Inline Edit Audit Logging ---
        res = update_master_sheet_cell(so_item_1, "custom_supplier_pi_no", "PI-UPDATED-999")
        self.assertEqual(res.get("status"), "success")

        # Verify entry in Garment Master Audit Log
        logs = frappe.db.get_all(
            "Garment Master Audit Log",
            filters={
                "reference_docname": so_item_1,
                "fieldname": "custom_supplier_pi_no"
            },
            fields=["name", "action_type", "source_channel", "old_value", "new_value"]
        )
        self.assertTrue(len(logs) > 0, "Audit log not created for Master Grid Inline Edit")
        latest_log = logs[0]
        self.assertEqual(latest_log.action_type, "UPDATE")
        self.assertEqual(latest_log.source_channel, "Master Grid Inline Edit")
        self.assertEqual(latest_log.old_value, "PI-INITIAL-01")
        self.assertEqual(latest_log.new_value, "PI-UPDATED-999")

        # Test cell history API
        history = get_cell_audit_history(so_item_1, "custom_supplier_pi_no")
        self.assertTrue(len(history) > 0)
        self.assertEqual(history[0]["source_channel"], "Master Grid Inline Edit")
        print("  [PASSED] 1. Master Grid inline edit logged with exact old/new value and source channel.")

        # --- STEP 2: Verify Excel Upload Sync Audit Logging ---
        sync_log = frappe.new_doc("Garment Excel Sync Log")
        sync_log.template_type = "Merchandising Master Sheet (KA)"
        sync_log.sync_mode = "Commit (Insert & Update)"
        sync_log.excel_file = "/files/test_sync.xlsx"
        sync_log.insert(ignore_permissions=True)
        frappe.db.commit()

        sync_log_ref = sync_log.name
        frappe.flags.source_channel = "Excel Upload Sync"
        frappe.flags.excel_sync_log_ref = sync_log_ref

        so_reload = frappe.get_doc("Sales Order", so.name)
        so_reload.items[0].custom_fabric_eta = "2026-11-20"
        so_reload.save(ignore_permissions=True)
        frappe.db.commit()

        frappe.flags.source_channel = None
        frappe.flags.excel_sync_log_ref = None

        excel_logs = frappe.db.get_all(
            "Garment Master Audit Log",
            filters={
                "reference_docname": so_item_1,
                "fieldname": "custom_fabric_eta"
            },
            fields=["name", "source_channel", "excel_sync_log_ref", "new_value"]
        )
        self.assertTrue(len(excel_logs) > 0, "Audit log not created for Excel Upload Sync")
        self.assertEqual(excel_logs[0].source_channel, "Excel Upload Sync")
        self.assertEqual(excel_logs[0].excel_sync_log_ref, sync_log_ref)
        print("  [PASSED] 2. Excel upload sync logged with excel_sync_log_ref.")

        # --- STEP 3: Verify Child Row Deletion Audit Logging ---
        so_reload2 = frappe.get_doc("Sales Order", so.name)
        # Remove second row
        del so_reload2.items[1]
        so_reload2.save(ignore_permissions=True)
        frappe.db.commit()

        del_logs = frappe.db.get_all(
            "Garment Master Audit Log",
            filters={
                "reference_docname": so_item_2,
                "action_type": "DELETE"
            },
            fields=["name", "action_type", "old_value", "row_identifier"]
        )
        self.assertTrue(len(del_logs) > 0, "Audit log not created for deleted child row")
        self.assertIn("1362002", del_logs[0].old_value)
        print("  [PASSED] 3. Child row deletion logged with action_type=DELETE and JSON snapshot.")

        # --- STEP 4: Verify Factory Merchandiser RBAC & Permission Restrictions ---
        frappe.set_user("test_mrcd@onecomposite.com")

        # 4a: Attempt to update FOB rate -> MUST RAISE PermissionError
        with self.assertRaises(frappe.PermissionError):
            update_master_sheet_cell(so_item_1, "rate", 19.99)

        # Verify unauthorized attempt logged
        unauth_rate_logs = frappe.db.get_all(
            "Garment Master Audit Log",
            filters={
                "reference_docname": so_item_1,
                "action_type": "UNAUTHORIZED_ATTEMPT",
                "fieldname": "rate"
            }
        )
        self.assertTrue(len(unauth_rate_logs) > 0, "Unauthorized rate edit attempt not logged")
        print("  [PASSED] 4a. Factory Merchandiser blocked from changing FOB rate (PermissionError).")

        # 4b: Attempt to update another merchandiser's order -> MUST RAISE PermissionError
        so_other = frappe.new_doc("Sales Order")
        so_other.customer = "TEST_AUDIT_BUYER"
        so_other.transaction_date = nowdate()
        so_other.delivery_date = add_days(nowdate(), 30)
        so_other.custom_season = "SP25"
        so_other.custom_factory_merchandiser = "Mr. Arif"  # Different merchandiser!
        so_other.append("items", {
            "item_code": "TEST_AUDIT_STYLE_01",
            "qty": 100,
            "rate": 10.0,
            "delivery_date": add_days(nowdate(), 30)
        })
        frappe.set_user("Administrator")
        so_other.insert(ignore_permissions=True)
        frappe.db.commit()

        so_other_item = so_other.items[0].name

        frappe.set_user("test_mrcd@onecomposite.com")
        with self.assertRaises(frappe.PermissionError):
            update_master_sheet_cell(so_other_item, "custom_supplier_pi_no", "HACKED_PI")

        unauth_mrcd_logs = frappe.db.get_all(
            "Garment Master Audit Log",
            filters={
                "reference_docname": so_other_item,
                "action_type": "UNAUTHORIZED_ATTEMPT"
            }
        )
        self.assertTrue(len(unauth_mrcd_logs) > 0, "Unauthorized merchandiser edit attempt not logged")
        print("  [PASSED] 4b. Factory Merchandiser blocked from editing another merchandiser's row.")

        # Cleanup
        frappe.set_user("Administrator")
        frappe.delete_doc("Sales Order", so.name, force=1)
        frappe.delete_doc("Sales Order", so_other.name, force=1)
        frappe.delete_doc("Garment Excel Sync Log", sync_log.name, force=1)
        frappe.db.commit()
        print("All Prompt 9 RBAC & Audit Trail validations PASSED successfully!")
