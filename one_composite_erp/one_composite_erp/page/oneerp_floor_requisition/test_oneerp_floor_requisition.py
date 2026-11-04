# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 16 Verification: Cutting / Production Floor Material Request page.
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today, add_days

from one_composite_erp.setup.store_setup import get_store_warehouse
from one_composite_erp.one_composite_erp.page.oneerp_floor_requisition.oneerp_floor_requisition import (
    get_floor_requisition_data,
    request_materials_from_store,
)
from one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops import (
    receive_goods_from_po,
    issue_requisition_to_cutting,
)
from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
    explode_master_sheet_to_procurement,
)

CUSTOMER = "TEST-FLOOR-BUYER"
GARMENT_ITEM = "TEST-FLOOR-TEE"
FABRIC_KNT = "TEST-FLOOR-KNT"
FABRIC_RIB = "TEST-FLOOR-RIB"


def _setup():
    if not frappe.db.exists("Supplier", "FAFA"):
        s = frappe.new_doc("Supplier")
        s.supplier_name = "FAFA"
        s.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
        s.insert(ignore_permissions=True)
    if not frappe.db.exists("Supplier", "One Composite Mills Ltd."):
        s = frappe.new_doc("Supplier")
        s.supplier_name = "One Composite Mills Ltd."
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
        item.custom_5_digit_style = "MFLOOR"
        item.insert(ignore_permissions=True)
    for code, gsm, cat, mill in [
        (FABRIC_KNT, 145, "Knit", "FAFA"),
        (FABRIC_RIB, 200, "Rib", "One Composite Mills Ltd."),
    ]:
        if not frappe.db.exists("Fabric Master", code):
            doc = frappe.new_doc("Fabric Master")
            doc.fabric_code = code
            doc.gsm = gsm
            doc.fabric_category = cat
            doc.append("mill_diameter_specs", {"mill_supplier": mill, "finish_dia": '32/34"'})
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
    for mr_name in frappe.get_all(
        "Material Request", filters={"custom_buyer_customer": CUSTOMER}, pluck="name"
    ):
        frappe.delete_doc("Material Request", mr_name, force=True, ignore_permissions=True)
    for po_name in frappe.get_all(
        "Purchase Order", filters={"custom_buyer_customer": CUSTOMER}, pluck="name"
    ):
        frappe.delete_doc("Purchase Order", po_name, force=True, ignore_permissions=True)
    for so_name in frappe.get_all("Sales Order", filters={"customer": CUSTOMER}, pluck="name"):
        frappe.delete_doc("Sales Order", so_name, force=True, ignore_permissions=True)


def _receive_stock_direct(item_code, qty):
    """Standalone GRN so the Fabric Store holds stock for issuing."""
    grn = frappe.new_doc("Purchase Receipt")
    grn.supplier = "FAFA"
    grn.company = frappe.defaults.get_global_default("company")
    grn.posting_date = today()
    grn.set_warehouse = get_store_warehouse("fabric")
    grn.append("items", {
        "item_code": item_code,
        "qty": qty,
        "received_qty": qty,
        "rate": 1,
        "warehouse": get_store_warehouse("fabric"),
        "custom_roll_no": "R-DIRECT",
    })
    grn.insert(ignore_permissions=True)
    grn.submit()
    return grn.name


def _create_so_with_styles():
    so = frappe.new_doc("Sales Order")
    so.customer = CUSTOMER
    so.delivery_date = add_days(today(), 60)
    so.custom_season = "SPFLOOR"
    so.append("items", {
        "item_code": GARMENT_ITEM,
        "qty": 2400,  # 200 dz -> body 462 Kg / rib 210... ceil math below
        "rate": 5.0,
        "delivery_date": add_days(today(), 60),
        "custom_fabric_1": FABRIC_KNT,
        "custom_fabric_2": FABRIC_RIB,
        "custom_fabric_mill": "FAFA",
        "custom_ex_fty_date": add_days(today(), 40),
        "custom_kerp_bulk_no": "FLR-01",
        "custom_4_digit_style": "TEE1",
        "custom_5_digit_style": "MFLOOR",
    })
    so.insert(ignore_permissions=True)
    return so


class TestOneERPFloorRequisition(FrappeTestCase):
    def setUp(self):
        _setup()
        _cleanup()

    def test_floor_plan_payload(self):
        """Cutting plan lists style rows with fabric requirements."""
        so = _create_so_with_styles()
        data = get_floor_requisition_data()

        row = next(r for r in data["plan"] if r["so_item"] == so.items[0].name)
        self.assertEqual(row["style_code"], "MFLOOR")
        self.assertEqual(row["qty_pcs"], 2400)
        self.assertEqual(row["status"], "new")
        self.assertEqual(len(row["fabrics"]), 2)

        body = next(f for f in row["fabrics"] if f["slot"] == "Fabric #1 (Body)")
        rib = next(f for f in row["fabrics"] if f["slot"] == "Fabric #2 (Rib/Contrast)")
        self.assertEqual(body["fabric_code"], FABRIC_KNT)
        self.assertEqual(body["required_kg"], 462)  # ceil(200 dz * 2.2 * 1.05)
        self.assertEqual(rib["required_kg"], 95)    # ceil(200 dz * 0.45 * 1.05)
        self.assertEqual(row["total_required_kg"], 557)

    def test_one_tap_request_and_status_flow(self):
        """[Request from Store] -> MR created; second tap idempotent; then issued."""
        so = _create_so_with_styles()
        so_item = so.items[0].name

        resp = request_materials_from_store(so_item)
        self.assertEqual(resp["status"], "created")
        mr_name = resp["mr"]
        self.assertEqual(resp["lines"], 2)

        mr = frappe.get_doc("Material Request", mr_name)
        self.assertEqual(mr.material_request_type, "Material Issue")
        self.assertEqual(mr.docstatus, 0)
        self.assertEqual(len(mr.items), 2)
        fabrics = {i.custom_fabric_code for i in mr.items}
        self.assertEqual(fabrics, {FABRIC_KNT, FABRIC_RIB})

        # Live status flips to Waiting Store
        data = get_floor_requisition_data()
        row = next(r for r in data["plan"] if r["so_item"] == so_item)
        self.assertEqual(row["status"], "waiting_store")
        self.assertEqual(row["mr"], mr_name)

        # Second tap is idempotent (returns existing MR, no duplicate)
        resp2 = request_materials_from_store(so_item)
        self.assertEqual(resp2["status"], "exists")
        self.assertEqual(resp2["mr"], mr_name)

        # Store issues it -> status becomes Issued to Cutting
        _receive_stock_direct(FABRIC_KNT, 600)
        _receive_stock_direct(FABRIC_RIB, 120)
        issue_requisition_to_cutting(mr_name)
        data = get_floor_requisition_data()
        row = next(r for r in data["plan"] if r["so_item"] == so_item)
        self.assertEqual(row["status"], "issued")
