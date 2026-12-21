# Copyright (c) 2026, One Composite Mills Ltd. and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

class TestGarmentWeeklyCutoffAllocation(FrappeTestCase):
    def test_sales_order_garment_calculations(self):
        # Create test customer if not exists
        cust_name = "_Test One Composite Buyer"
        if not frappe.db.exists("Customer", cust_name):
            leaf_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
            leaf_territory = frappe.db.get_value("Territory", {"is_group": 0}, "name")
            c = frappe.new_doc("Customer")
            c.customer_name = cust_name
            c.customer_group = leaf_group or "Commercial"
            c.territory = leaf_territory or "Bangladesh"
            c.save(ignore_permissions=True)

        # Create test items if not exists
        for item_code, p_type, st_5 in [("TEST-FD30", "FD30", "MFD30"), ("TEST-FF1L", "FF1L", "MFF1L")]:
            if not frappe.db.exists("Item", item_code):
                item = frappe.new_doc("Item")
                item.item_code = item_code
                item.item_group = "All Item Groups"
                item.stock_uom = "Nos"
                item.is_stock_item = 0
                item.custom_4_digit_product_type = p_type
                item.custom_5_digit_style = st_5
                item.save(ignore_permissions=True)
            else:
                frappe.db.set_value("Item", item_code, "is_stock_item", 0)

        # Create Sales Order (use future date relative to today so test never rots)
        future_date = add_days(today(), 30)
        so = frappe.new_doc("Sales Order")
        so.customer = cust_name
        so.delivery_date = future_date
        so.custom_season = "SP27"
        so.custom_factory_unit = "ONE - Unit 1"
        so.append("items", {
            "item_code": "TEST-FD30",
            "qty": 1000,
            "rate": 5.0,
            "delivery_date": future_date,
            "custom_shipped_qty": 200,
            "custom_fabric_mill": "ONE"
        })
        so.append("items", {
            "item_code": "TEST-FF1L",
            "qty": 2000,
            "rate": 6.5,
            "delivery_date": future_date,
            "custom_shipped_qty": 500,
            "custom_fabric_mill": "FAFA"
        })
        so.append("custom_weekly_cutoffs", {
            "style_code": "FD30",
            "cutoff_date": "2026-09-25",
            "allocated_qty": 1000
        })
        so.save(ignore_permissions=True)
        frappe.db.commit()

        # Reload and assert deterministic calculations
        reloaded = frappe.get_doc("Sales Order", so.name)
        self.assertEqual(reloaded.items[0].custom_balance_qty, 800)
        self.assertEqual(reloaded.items[0].custom_fabric_source_type, "Local")
        self.assertEqual(reloaded.items[0].custom_4_digit_style, "FD30")

        self.assertEqual(reloaded.items[1].custom_balance_qty, 1500)
        self.assertEqual(reloaded.items[1].custom_fabric_source_type, "Import")
        self.assertEqual(reloaded.items[1].custom_5_digit_style, "MFF1L")

        self.assertEqual(reloaded.custom_total_confirmed_qty, 3000)
        self.assertEqual(reloaded.custom_total_shipped_qty, 700)
        self.assertEqual(reloaded.custom_total_balance_qty, 2300)
        self.assertEqual(reloaded.custom_total_local_fabric_qty, 1000)
        self.assertEqual(reloaded.custom_total_import_fabric_qty, 2000)

        # Cleanup test SO
        reloaded.delete(force=True)
        frappe.db.commit()
