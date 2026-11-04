# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 16 Verification: Tablet Store Operations page APIs.

Covers the receive -> QC -> issue loop end to end:
  - Receive Modal -> Purchase Receipt (GRN) with roll/barcode tracking
  - Store payload: expected deliveries, activity feed, low stock alerts
  - 1-Tap Issue to Cutting -> Stock Entry (Material Issue)
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today, add_days

from one_composite_erp.setup.store_setup import setup_stores, get_store_warehouse
from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
    explode_master_sheet_to_procurement,
)
from one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops import (
    get_store_ops_data,
    receive_goods_from_po,
    issue_requisition_to_cutting,
)

CUSTOMER = "TEST-STORE-BUYER"
GARMENT_ITEM = "TEST-STORE-TEE"
FABRIC_KNT = "TEST-STORE-KNT"
PI_NO = "WY-STORE-001"


def _setup():
    setup_stores()
    if not frappe.db.exists("Supplier", "FAFA"):
        s = frappe.new_doc("Supplier")
        s.supplier_name = "FAFA"
        s.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
        s.insert(ignore_permissions=True)
    if not frappe.db.exists("Customer", CUSTOMER):
        c = frappe.new_doc("Customer")
        c.customer_name = CUSTOMER
        c.customer_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "Commercial"
        c.territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "Bangladesh"
        c.insert(ignore_permissions=True)
    if not frappe.db.exists("Item", GARMENT_ITEM):
        item = frappe.new_doc("Item")
        item.item_code = GARMENT_ITEM
        item.item_group = "All Item Groups"
        item.stock_uom = "Nos"
        item.is_stock_item = 0
        item.custom_4_digit_product_type = "TEE1"
        item.custom_5_digit_style = "MSTORE"
        item.insert(ignore_permissions=True)
    if not frappe.db.exists("Fabric Master", FABRIC_KNT):
        doc = frappe.new_doc("Fabric Master")
        doc.fabric_code = FABRIC_KNT
        doc.gsm = 145
        doc.fabric_category = "Knit"
        doc.append("mill_diameter_specs", {"mill_supplier": "FAFA", "finish_dia": '58/60"'})
        doc.insert(ignore_permissions=True)


def _cleanup():
    for se_name in frappe.get_all(
        "Stock Entry", filters={"stock_entry_type": "Material Issue"}, pluck="name"
    ):
        if frappe.db.get_value("Stock Entry", se_name, "docstatus") == 1:
            frappe.get_doc("Stock Entry", se_name).cancel()
        frappe.delete_doc("Stock Entry", se_name, force=True, ignore_permissions=True)
    for pr_name in frappe.get_all(
        "Purchase Receipt", filters={"supplier": "FAFA", "posting_date": today()}, pluck="name"
    ):
        if frappe.db.get_value("Purchase Receipt", pr_name, "docstatus") == 1:
            frappe.get_doc("Purchase Receipt", pr_name).cancel()
        frappe.delete_doc("Purchase Receipt", pr_name, force=True, ignore_permissions=True)
    for po_name in frappe.get_all(
        "Purchase Order", filters={"custom_buyer_customer": CUSTOMER}, pluck="name"
    ):
        frappe.delete_doc("Purchase Order", po_name, force=True, ignore_permissions=True)
    for mr_name in frappe.get_all(
        "Material Request", filters={"custom_buyer_customer": CUSTOMER}, pluck="name"
    ):
        frappe.delete_doc("Material Request", mr_name, force=True, ignore_permissions=True)
    for so_name in frappe.get_all("Sales Order", filters={"customer": CUSTOMER}, pluck="name"):
        frappe.delete_doc("Sales Order", so_name, force=True, ignore_permissions=True)


def _create_exploded_po():
    """SO -> explode -> draft PO (FAFA + PI) ready for receiving."""
    so = frappe.new_doc("Sales Order")
    so.customer = CUSTOMER
    so.delivery_date = add_days(today(), 60)
    so.custom_season = "SPSTORE"
    so.append("items", {
        "item_code": GARMENT_ITEM,
        "qty": 6000,
        "rate": 5.0,
        "delivery_date": add_days(today(), 60),
        "custom_fabric_1": FABRIC_KNT,
        "custom_fabric_mill": "FAFA",
        "custom_supplier_pi_no": PI_NO,
        "custom_fabric_etd": add_days(today(), -5),
        "custom_fabric_eta": today(),
        "custom_ex_fty_date": add_days(today(), 40),
        "custom_4_digit_style": "TEE1",
        "custom_5_digit_style": "MSTORE",
    })
    so.insert(ignore_permissions=True)
    result = explode_master_sheet_to_procurement(
        season="SPSTORE", customer=CUSTOMER, auto_create_po=True
    )
    return so, result


class TestOneERPStoreOps(FrappeTestCase):
    def setUp(self):
        _setup()
        _cleanup()

    def test_receive_goods_creates_grn_with_roll_barcode(self):
        """Receive Modal -> submitted GRN with roll/shade/GSM/barcode fields."""
        so, result = _create_exploded_po()
        po_name = result["purchase_orders"][0]

        resp = receive_goods_from_po(po_name, received_rolls=[{
            "item_code": FABRIC_KNT,
            "qty": 500,
            "roll_no": "R001",
            "shade_lot": "SH-001",
            "actual_gsm": 145,
            "actual_dia_inch": 59,
        }])
        self.assertEqual(resp["status"], "success")
        grn_name = resp["grn"]
        self.assertTrue(grn_name)

        grn = frappe.get_doc("Purchase Receipt", grn_name)
        self.assertEqual(grn.docstatus, 1)
        self.assertEqual(grn.set_warehouse, get_store_warehouse("fabric"))
        row = grn.items[0]
        self.assertEqual(row.custom_roll_no, "R001")
        self.assertEqual(row.custom_shade_lot, "SH-001")
        self.assertEqual(row.custom_actual_gsm, 145)
        self.assertEqual(row.custom_actual_dia_inch, 59)
        self.assertTrue(row.custom_barcoded_roll_id.startswith("OCM-ROLL-"))
        self.assertEqual(resp["rolls"][0]["barcoded_roll_id"], row.custom_barcoded_roll_id)

        # PO pipeline rolled forward
        self.assertEqual(
            frappe.db.get_value("Purchase Order", po_name, "custom_pipeline_stage"),
            "Partially Received",
        )

        # Fabric Store now holds stock (Stock Ledger via ORM GRN submit)
        bin_qty = frappe.db.get_value(
            "Bin", {"item_code": FABRIC_KNT, "warehouse": get_store_warehouse("fabric")}, "actual_qty"
        )
        self.assertEqual(bin_qty, 500)

    def test_store_ops_payload_feed_and_alerts(self):
        """Payload: expected deliveries include our PO; feed shows the GRN."""
        so, result = _create_exploded_po()
        po_name = result["purchase_orders"][0]

        data = get_store_ops_data()
        self.assertIn(po_name, [d["po"] for d in data["expected_deliveries"]])
        self.assertTrue(all(
            d["eta"] and d["items"] for d in data["expected_deliveries"] if d["po"] == po_name
        ))

        # After receiving, today's activity feed carries the green GRN entry
        receive_goods_from_po(po_name, received_rolls=[{
            "item_code": FABRIC_KNT, "qty": 300, "roll_no": "R001", "shade_lot": "SH-001",
        }])

        data = get_store_ops_data()
        received_feed = [f for f in data["activity_feed"] if f["kind"] == "received"]
        self.assertTrue(received_feed)

        # Low stock alerts list fabric codes needed by active SOs w/o stock
        self.assertIsInstance(data["low_stock_alerts"], list)

    def test_issue_requisition_to_cutting(self):
        """1-Tap Issue -> submitted Stock Entry moves stock out of Fabric Store."""
        so, result = _create_exploded_po()
        po_name = result["purchase_orders"][0]
        receive_goods_from_po(po_name, received_rolls=[{
            "item_code": FABRIC_KNT, "qty": 1000, "roll_no": "R001", "shade_lot": "SH-001",
        }])

        # Cutting floor raises a requisition for the same fabric
        mr = frappe.new_doc("Material Request")
        mr.material_request_type = "Material Issue"
        mr.transaction_date = today()
        mr.company = frappe.db.get_value("Purchase Order", po_name, "company")
        mr.custom_buyer_customer = CUSTOMER
        mr.title = "Cutting Floor Test"
        mr.append("items", {
            "item_code": FABRIC_KNT,
            "qty": 400,
            "uom": "Kg",
            "warehouse": get_store_warehouse("fabric"),
            "schedule_date": today(),
            "custom_fabric_code": FABRIC_KNT,
        })
        mr.insert(ignore_permissions=True)

        resp = issue_requisition_to_cutting(mr.name)
        se = frappe.get_doc("Stock Entry", resp["stock_entry"])
        self.assertEqual(se.docstatus, 1)
        self.assertEqual(se.stock_entry_type, "Material Issue")
        self.assertEqual(se.from_warehouse, get_store_warehouse("fabric"))
        self.assertEqual(se.items[0].material_request, mr.name)

        # Stock reduced: 1000 received - 400 issued = 600
        bin_qty = frappe.db.get_value(
            "Bin", {"item_code": FABRIC_KNT, "warehouse": get_store_warehouse("fabric")}, "actual_qty"
        )
        self.assertEqual(bin_qty, 600)

        # Feed shows the yellow issue entry
        data = get_store_ops_data()
        issued_feed = [f for f in data["activity_feed"] if f["kind"] == "issued"]
        self.assertTrue(issued_feed)
