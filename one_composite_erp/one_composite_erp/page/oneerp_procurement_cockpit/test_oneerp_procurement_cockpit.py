# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 14 Verification: OneERP Procurement Cockpit page APIs.

Covers:
  - get_cockpit_data payload: KPI cards, Kanban columns, Gantt, requisitions
  - Category tab filtering (Fabric / Trims)
  - update_po_from_cockpit drawer save + Master Sheet sync via Phase 15 hook
  - 1-Click convert_requisitions_to_po (idempotency, stage, metadata)

Assertions are membership-based because the production site already carries
live SP25 procurement documents from the Phase 15 explode run.
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

from one_composite_erp.one_composite_erp.page.oneerp_procurement_cockpit.oneerp_procurement_cockpit import (
    get_cockpit_data,
    update_po_from_cockpit,
    convert_requisitions_to_po,
)
from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
    explode_master_sheet_to_procurement,
)

CUSTOMER = "TEST-COCKPIT-BUYER"
GARMENT_ITEM = "TEST-COCKPIT-TEE"
FABRIC_KNT = "TEST-CKPT-KNT-11"
FABRIC_RIB = "TEST-CKPT-RIB-07"
PI_NO = "WY-CKPT-001"
ETD = "2026-12-01"
ETA = "2026-12-20"
EX_FTY = "2027-01-04"  # buffer = 15 days < 21 -> critical


def _ensure_customer():
    if not frappe.db.exists("Customer", CUSTOMER):
        c = frappe.new_doc("Customer")
        c.customer_name = CUSTOMER
        c.customer_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "Commercial"
        c.territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "Bangladesh"
        c.insert(ignore_permissions=True)


def _ensure_item():
    if not frappe.db.exists("Item", GARMENT_ITEM):
        item = frappe.new_doc("Item")
        item.item_code = GARMENT_ITEM
        item.item_group = "All Item Groups"
        item.stock_uom = "Nos"
        item.is_stock_item = 0
        item.custom_4_digit_product_type = "TEE1"
        item.custom_5_digit_style = "MCKPT"
        item.insert(ignore_permissions=True)


def _ensure_fabric(code, gsm, category, specs):
    if frappe.db.exists("Fabric Master", code):
        doc = frappe.get_doc("Fabric Master", code)
    else:
        doc = frappe.new_doc("Fabric Master")
        doc.fabric_code = code
    doc.gsm = gsm
    doc.fabric_category = category
    doc.set("mill_diameter_specs", [])
    for mill_supplier, finish_dia in specs:
        doc.append("mill_diameter_specs", {"mill_supplier": mill_supplier, "finish_dia": finish_dia})
    doc.save(ignore_permissions=True)


def _ensure_supplier(name):
    if not frappe.db.exists("Supplier", name):
        s = frappe.new_doc("Supplier")
        s.supplier_name = name
        s.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
        s.insert(ignore_permissions=True)


def _setup_fixtures():
    _ensure_supplier("FAFA")
    _ensure_supplier("ONE")
    _ensure_supplier("One Composite Mills Ltd.")
    _ensure_customer()
    _ensure_item()
    _ensure_fabric(FABRIC_KNT, 160, "Knit", [("FAFA", '58/60"')])
    _ensure_fabric(FABRIC_RIB, 200, "Rib", [("One Composite Mills Ltd.", '32/34"')])


def _cleanup():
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


def _create_sales_order():
    so = frappe.new_doc("Sales Order")
    so.customer = CUSTOMER
    so.delivery_date = "2027-01-31"
    so.custom_season = "SPCKPT"
    so.append("items", {
        "item_code": GARMENT_ITEM,
        "qty": 6000,  # -> 1155 Kg on FAFA body fabric
        "rate": 5.0,
        "delivery_date": "2027-01-31",
        "custom_fabric_1": FABRIC_KNT,
        "custom_fabric_mill": "FAFA",
        "custom_supplier_pi_no": PI_NO,
        "custom_fabric_etd": ETD,
        "custom_fabric_eta": ETA,
        "custom_ex_fty_date": EX_FTY,
        "custom_kerp_bulk_no": "CKPT-01",
        "custom_hbi_po_no": "CKPT-HBI-1",
        "custom_4_digit_style": "TEE1",
        "custom_5_digit_style": "MCKPT",
    })
    so.append("items", {
        "item_code": GARMENT_ITEM,
        "qty": 1200,  # -> 231 Kg body + 48 Kg rib on ONE mill (no PI -> PR only)
        "rate": 5.0,
        "delivery_date": "2027-01-31",
        "custom_fabric_1": FABRIC_KNT,
        "custom_fabric_2": FABRIC_RIB,
        "custom_fabric_mill": "ONE",
        "custom_ex_fty_date": "2026-12-30",
        "custom_kerp_bulk_no": "CKPT-02",
        "custom_4_digit_style": "TEE1",
        "custom_5_digit_style": "MCKPT",
    })
    so.insert(ignore_permissions=True)
    return so


def _explode_test_data():
    return explode_master_sheet_to_procurement(
        season="SPCKPT", customer=CUSTOMER, auto_create_po=True
    )


class TestOneERPProcurementCockpit(FrappeTestCase):
    def setUp(self):
        _setup_fixtures()
        _cleanup()

    def test_cockpit_payload_kpis_kanban_gantt(self):
        """Full cockpit payload: KPI membership, Kanban columns, Gantt buffer."""
        so = _create_sales_order()
        result = _explode_test_data()
        our_mr = result["material_requests"][0]
        our_po = result["purchase_orders"][0]

        data = get_cockpit_data(category="all")

        # --- KPI 1: our MR's un-converted lines are awaiting PO ---
        pending = [r for r in data["requisitions"] if r["mr"] == our_mr]
        self.assertEqual(len(pending), 2)  # ONE-mill body + rib lines
        self.assertAlmostEqual(sum(r["qty_kg"] for r in pending), 279.0)  # 231 + 48
        self.assertTrue(
            data["kpis"]["requisitions_awaiting_po"]["count"] >= len(pending)
        )

        # --- KPI 2: our import PO without LC is awaiting PI/LC ---
        self.assertIn(our_po, data["kpis"]["awaiting_pi_lc"]["pos"])

        # --- KPI 3: our PO is critical (15-day buffer < 21) ---
        self.assertIn(our_po, data["kpis"]["overdue_eta_risk"]["pos"])

        # --- Kanban: our PO lands in the PI Confirmed column ---
        cards = data["kanban"]["cards"]
        column_keys = {c["key"] for c in data["kanban"]["columns"]}
        self.assertEqual(
            column_keys, {"draft", "sent", "pi_confirmed", "in_transit", "received"}
        )
        our_card = next(c for c in cards["pi_confirmed"] if c["po"] == our_po)
        self.assertEqual(our_card["mill"], "FAFA")
        self.assertEqual(our_card["pi_no"], PI_NO)
        self.assertEqual(int(our_card["total_kg"]), 1155)
        self.assertEqual(our_card["total_pcs"], 6000)
        self.assertEqual(our_card["ex_fty"], EX_FTY)
        self.assertEqual(our_card["buffer_days"], 15)
        self.assertTrue(our_card["warning"])

        # --- Gantt: our PO row carries the ETD->ETA bar + buffer flag ---
        gantt_row = next(g for g in data["gantt"] if g["po"] == our_po)
        self.assertEqual(gantt_row["etd"], ETD)
        self.assertEqual(gantt_row["eta"], ETA)
        self.assertEqual(gantt_row["ex_fty"], EX_FTY)
        self.assertEqual(gantt_row["buffer_days"], 15)
        self.assertTrue(gantt_row["critical"])

        # --- supplier options for the conversion drawer ---
        self.assertIn("FAFA", data["supplier_options"])

        # --- Category tab: fabric keeps our PO, trims drops it ---
        fabric_data = get_cockpit_data(category="fabric")
        self.assertIn(our_po, [c["po"] for c in fabric_data["kanban"]["cards"]["pi_confirmed"]])
        trims_data = get_cockpit_data(category="trims")
        all_trims_cards = [c for col in trims_data["kanban"]["cards"].values() for c in col]
        self.assertNotIn(our_po, [c["po"] for c in all_trims_cards])

    def test_update_po_from_cockpit_drawer_syncs_master_sheet(self):
        """Drawer save updates PO + propagates PI/ETA to Master Sheet rows."""
        so = _create_sales_order()
        result = _explode_test_data()
        our_po = result["purchase_orders"][0]
        item1 = so.items[0]

        update_po_from_cockpit(our_po, updates={
            "custom_supplier_pi_no": "H24158",
            "custom_lc_number": "0411010000123",
            "custom_fabric_eta": "2026-12-25",
            "custom_pipeline_stage": "LC Opened",
        })

        po = frappe.get_doc("Purchase Order", our_po)
        self.assertEqual(po.custom_supplier_pi_no, "H24158")
        self.assertEqual(po.custom_lc_number, "0411010000123")
        self.assertEqual(getdate(po.custom_fabric_eta), getdate("2026-12-25"))
        self.assertEqual(po.custom_pipeline_stage, "LC Opened")

        # Phase 15 bi-directional sync -> Master Sheet row updated
        so_item = frappe.db.get_value(
            "Sales Order Item", item1.name,
            ["custom_supplier_pi_no", "custom_fabric_eta", "custom_fabric_mill"],
            as_dict=True,
        )
        self.assertEqual(so_item.custom_supplier_pi_no, "H24158")
        self.assertEqual(getdate(so_item.custom_fabric_eta), getdate("2026-12-25"))

        # Kanban column re-maps (LC Opened stays in the PI Confirmed column)
        data = get_cockpit_data(category="fabric")
        card = next(c for c in data["kanban"]["cards"]["pi_confirmed"] if c["po"] == our_po)
        self.assertEqual(card["stage"], "LC Opened")

    def test_one_click_convert_requisitions_to_po(self):
        """KPI Card 1 drawer: pending MR lines convert into a grouped draft PO."""
        so = _create_sales_order()
        result = _explode_test_data()
        our_mr = result["material_requests"][0]  # 3 lines, 1 already on a PO

        res = convert_requisitions_to_po(
            our_mr, supplier="ONE", pi_no="ONE-PI-77",
            fabric_etd="2026-12-10", fabric_eta="2026-12-28",
        )
        self.assertEqual(res["status"], "success")
        self.assertTrue(res["created"])
        self.assertEqual(res["supplier"], "ONE")
        self.assertEqual(res["lines"], 2)  # the 2 un-converted ONE-mill lines

        po = frappe.get_doc("Purchase Order", res["po"])
        self.assertEqual(po.supplier, "ONE")
        self.assertEqual(po.custom_supplier_pi_no, "ONE-PI-77")
        self.assertEqual(po.custom_source_type, "Local (In-House ONE)")
        self.assertEqual(po.custom_pipeline_stage, "PI Received & Confirmed")
        self.assertEqual(getdate(po.custom_fabric_etd), getdate("2026-12-10"))
        self.assertEqual(getdate(po.custom_fabric_eta), getdate("2026-12-28"))
        self.assertEqual(len(po.items), 2)
        fabric_codes = {i.custom_fabric_code for i in po.items}
        self.assertEqual(fabric_codes, {FABRIC_KNT, FABRIC_RIB})
        total_kg = sum(i.qty for i in po.items)
        self.assertAlmostEqual(total_kg, 279.0)  # 231 + 48

        # Requisition queue is now empty for our MR
        data = get_cockpit_data(category="all")
        self.assertEqual([r for r in data["requisitions"] if r["mr"] == our_mr], [])

        # Idempotency: second conversion attempt has nothing to convert
        with self.assertRaises(frappe.ValidationError):
            convert_requisitions_to_po(our_mr, supplier="ONE", pi_no="ONE-PI-77")
