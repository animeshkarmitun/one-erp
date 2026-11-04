# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 16 Verification: QC Panel page APIs (pending GRNs + 4-point calculator).
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today, add_days

from one_composite_erp.setup.store_setup import setup_stores
from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
    explode_master_sheet_to_procurement,
)
from one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops import (
    receive_goods_from_po,
)
from one_composite_erp.one_composite_erp.page.oneerp_qc_panel.oneerp_qc_panel import (
    get_qc_panel_data,
    submit_qc_inspection,
)

CUSTOMER = "TEST-QC-BUYER"
GARMENT_ITEM = "TEST-QC-TEE"
FABRIC_KNT = "TEST-QC-KNT"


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
        item.custom_5_digit_style = "MQCPN"
        item.insert(ignore_permissions=True)
    if not frappe.db.exists("Fabric Master", FABRIC_KNT):
        doc = frappe.new_doc("Fabric Master")
        doc.fabric_code = FABRIC_KNT
        doc.gsm = 145
        doc.fabric_category = "Knit"
        doc.append("mill_diameter_specs", {"mill_supplier": "FAFA", "finish_dia": '58/60"'})
        doc.insert(ignore_permissions=True)


def _cleanup():
    from one_composite_erp.one_composite_erp.doctype.garment_qc_inspection.garment_qc_inspection import GarmentQCInspection  # noqa

    for q in frappe.get_all(
        "Garment QC Inspection", filters={"inspection_date": today()}, pluck="name"
    ):
        frappe.delete_doc("Garment QC Inspection", q, force=True, ignore_permissions=True)
    # Cancel consuming Material Issues BEFORE the GRNs they drew stock from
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


def _grn_with_roll():
    so = frappe.new_doc("Sales Order")
    so.customer = CUSTOMER
    so.delivery_date = add_days(today(), 60)
    so.custom_season = "SPQC"
    so.append("items", {
        "item_code": GARMENT_ITEM,
        "qty": 6000,
        "rate": 5.0,
        "delivery_date": add_days(today(), 60),
        "custom_fabric_1": FABRIC_KNT,
        "custom_fabric_mill": "FAFA",
        "custom_supplier_pi_no": "WY-QC-001",
        "custom_fabric_etd": add_days(today(), -5),
        "custom_fabric_eta": today(),
        "custom_ex_fty_date": add_days(today(), 40),
        "custom_4_digit_style": "TEE1",
        "custom_5_digit_style": "MQCPN",
    })
    so.insert(ignore_permissions=True)
    result = explode_master_sheet_to_procurement(
        season="SPQC", customer=CUSTOMER, auto_create_po=True
    )
    po_name = result["purchase_orders"][0]
    resp = receive_goods_from_po(po_name, received_rolls=[{
        "item_code": FABRIC_KNT, "qty": 400, "roll_no": "R001",
        "shade_lot": "SH-001", "actual_gsm": 145, "actual_dia_inch": 59,
    }])
    return resp["grn"]


class TestOneERPQCPanel(FrappeTestCase):
    def setUp(self):
        _setup()
        _cleanup()

    def test_pending_inspections_from_grn(self):
        """Received GRN rolls appear as pending 4-point inspections."""
        grn = _grn_with_roll()

        data = get_qc_panel_data()
        pending = [p for p in data["pending_inspections"] if p["grn"] == grn]
        self.assertEqual(len(pending), 1)
        row = pending[0]
        self.assertEqual(row["fabric_code"], FABRIC_KNT)
        self.assertEqual(row["roll_no"], "R001")
        self.assertEqual(row["shade_lot"], "SH-001")
        self.assertEqual(row["standard_gsm"], 145)
        self.assertTrue(row["barcoded_roll_id"])

    def test_submit_inspection_verdict_and_today_results(self):
        """Calculator save -> PASSED/FAILED verdict; roll leaves pending list."""
        grn = _grn_with_roll()
        data = get_qc_panel_data()
        pending_row = next(p for p in data["pending_inspections"] if p["grn"] == grn)

        # PASSED inspection (12 points / 100 sq yd)
        resp = submit_qc_inspection({
            "inspection_type": "4-Point Fabric System",
            "purchase_receipt": grn,
            "purchase_receipt_item": pending_row["grn_item"],
            "supplier": pending_row["supplier"],
            "fabric_code": FABRIC_KNT,
            "roll_no": "R001",
            "shade_lot": "SH-001",
            "gsm_standard": 145,
            "gsm_actual": 145,
            "roll_length_yd": 100,
            "roll_width_inch": 36,
            "defect_points_1": 8,
            "defect_points_2": 2,
        })
        self.assertEqual(resp["verdict"], "PASSED")
        self.assertEqual(resp["defect_points_total"], 12)
        self.assertEqual(resp["score_per_100_sq_yd"], 12.0)

        # Inspected roll no longer pending
        data = get_qc_panel_data()
        self.assertEqual([p for p in data["pending_inspections"] if p["grn"] == grn], [])

        # Today's results carry the PASSED record
        self.assertEqual(data["today"]["passed"], 1)
        self.assertIn(resp["inspection"], [r["name"] for r in data["today_results"]])

        # FAILED inspection (45 points)
        resp2 = submit_qc_inspection({
            "inspection_type": "4-Point Fabric System",
            "supplier": pending_row["supplier"],
            "fabric_code": FABRIC_KNT,
            "roll_no": "R002",
            "roll_length_yd": 100,
            "roll_width_inch": 36,
            "defect_points_1": 10,
            "defect_points_2": 5,
            "defect_points_3": 3,
            "defect_points_4": 4,
        })
        self.assertEqual(resp2["verdict"], "FAILED")

        data = get_qc_panel_data()
        self.assertEqual(data["today"]["passed"], 1)
        self.assertEqual(data["today"]["failed"], 1)
