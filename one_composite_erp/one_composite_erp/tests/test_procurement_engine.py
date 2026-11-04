"""
Prompt 13 Verification: Head Office Sourcing & Procurement Engine.

Covers:
  - Material Request / Purchase Order custom field installation
  - Mill registry: finish dia lookup + supplier resolution
  - Consumption norms & 5%-wastage Kg math
  - Master Sheet -> PR/PO explosion (grouping, idempotency, updates)
  - Bi-directional PO -> Master Sheet sync + audit logging
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

from one_composite_erp.one_composite_erp.overrides.purchase_order import (
    handle_on_update,
)
from one_composite_erp.one_composite_erp.utils.mill_registry import (
    get_finish_dia_for_mill,
    mill_code_from_supplier,
)
from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
    _is_skip_fabric,
    compute_required_kg,
    explode_master_sheet_to_procurement,
    get_consumption_norm,
)

CUSTOMER = "TEST-HO-SOURCING"
GARMENT_ITEM = "TEST-TEE-01"
FABRIC_KNT = "TEST-KNT-1301"
FABRIC_RIB = "TEST-RIB-0701"
PI_NO = "WY240717O"
ETD = "2026-11-01"
ETA = "2026-11-20"
EX_FTY = "2026-12-15"


def _ensure_customer():
    if not frappe.db.exists("Customer", CUSTOMER):
        group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
        territory = frappe.db.get_value("Territory", {"is_group": 0}, "name")
        c = frappe.new_doc("Customer")
        c.customer_name = CUSTOMER
        c.customer_group = group or "Commercial"
        c.territory = territory or "Bangladesh"
        c.insert(ignore_permissions=True)


def _ensure_item():
    if not frappe.db.exists("Item", GARMENT_ITEM):
        item = frappe.new_doc("Item")
        item.item_code = GARMENT_ITEM
        item.item_group = "All Item Groups"
        item.stock_uom = "Nos"
        item.is_stock_item = 0
        item.custom_4_digit_product_type = "TEE1"
        item.custom_5_digit_style = "MTEE1"
        item.insert(ignore_permissions=True)


def _ensure_fabric(code, gsm, category, specs):
    if frappe.db.exists("Fabric Master", code):
        doc = frappe.get_doc("Fabric Master", code)
    else:
        doc = frappe.new_doc("Fabric Master")
        doc.fabric_code = code
    doc.gsm = gsm
    doc.fabric_category = category
    doc.fabrication_description = f"Test fabric {code}"
    doc.set("mill_diameter_specs", [])
    for mill_supplier, finish_dia in specs:
        doc.append("mill_diameter_specs", {
            "mill_supplier": mill_supplier,
            "finish_dia": finish_dia,
        })
    doc.save(ignore_permissions=True)


def _ensure_supplier(name):
    if not frappe.db.exists("Supplier", name):
        group = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
        s = frappe.new_doc("Supplier")
        s.supplier_name = name
        s.supplier_group = group or "All Supplier Groups"
        s.insert(ignore_permissions=True)


def _setup_fixtures():
    # Suppliers first: Fabric Mill Diameter.mill_supplier is a Link -> Supplier
    _ensure_supplier("FAFA")
    _ensure_supplier("UDT")
    _ensure_supplier("One Composite Mills Ltd.")
    _ensure_customer()
    _ensure_item()
    _ensure_fabric(FABRIC_KNT, 160, "Knit", [("FAFA", '58/60"'), ("UDT", '60/62"')])
    _ensure_fabric(FABRIC_RIB, 200, "Rib", [("One Composite Mills Ltd.", '32/34"')])


def _create_sales_order():
    """SO with 3 rows: FAFA+PI (PR+PO), ONE dual-fabric (PR only), placeholders (skip)."""
    so = frappe.new_doc("Sales Order")
    so.customer = CUSTOMER
    so.delivery_date = "2026-12-31"
    so.custom_season = "SP25"
    so.custom_factory_merchandiser = "Mr. Test Razzak"
    so.append("items", {
        "item_code": GARMENT_ITEM,
        "qty": 6000,
        "rate": 5.0,
        "delivery_date": "2026-12-31",
        "custom_fabric_1": FABRIC_KNT,
        "custom_fabric_mill": "FAFA",
        "custom_supplier_pi_no": PI_NO,
        "custom_fabric_etd": ETD,
        "custom_fabric_eta": ETA,
        "custom_ex_fty_date": EX_FTY,
        "custom_kerp_bulk_no": "1344702",
        "custom_hbi_po_no": "X307986",
        "custom_4_digit_style": "TEE1",
        "custom_5_digit_style": "MTEE1",
    })
    so.append("items", {
        "item_code": GARMENT_ITEM,
        "qty": 1200,
        "rate": 5.0,
        "delivery_date": "2026-12-31",
        "custom_fabric_1": FABRIC_KNT,
        "custom_fabric_2": FABRIC_RIB,
        "custom_fabric_mill": "ONE",
        "custom_ex_fty_date": "2026-12-20",
        "custom_kerp_bulk_no": "1344703",
        "custom_4_digit_style": "TEE1",
        "custom_5_digit_style": "MTEE1",
    })
    so.append("items", {
        "item_code": GARMENT_ITEM,
        "qty": 500,
        "rate": 5.0,
        "delivery_date": "2026-12-31",
        # Link fields must stay empty in the UI; the engine additionally
        # tolerates raw Excel placeholders ('NONE' / '-') — see skip test.
        "custom_fabric_1": "",
        "custom_fabric_2": "",
        "custom_fabric_3": "",
        "custom_fabric_mill": "",
    })
    so.insert(ignore_permissions=True)
    return so


def _cleanup_test_data():
    """
    FrappeTestCase rolls back the whole class at the end, not each test —
    so later tests would see earlier tests' documents. Delete this suite's
    artifacts (dependency order: PO -> MR -> SO) before every test.
    """
    for po_name in frappe.get_all(
        "Purchase Order",
        filters={"custom_supplier_pi_no": ["in", [PI_NO, "H24158"]]},
        pluck="name",
    ):
        frappe.delete_doc("Purchase Order", po_name, force=True, ignore_permissions=True)
    for mr_name in frappe.get_all(
        "Material Request", filters={"title": ["like", "HO Sourcing PR%"]}, pluck="name"
    ):
        frappe.delete_doc("Material Request", mr_name, force=True, ignore_permissions=True)
    for so_name in frappe.get_all(
        "Sales Order", filters={"customer": CUSTOMER}, pluck="name"
    ):
        frappe.delete_doc("Sales Order", so_name, force=True, ignore_permissions=True)


class TestProcurementEngine(FrappeTestCase):
    def setUp(self):
        _setup_fixtures()
        _cleanup_test_data()

    def test_procurement_custom_fields_installed(self):
        """All Prompt 13 custom fields exist on MR / PO headers & items."""
        mr_meta = frappe.get_meta("Material Request")
        for fieldname in (
            "custom_procurement_category", "custom_source_type", "custom_season",
            "custom_buyer_customer", "custom_merchandiser", "custom_supplier_pi_no",
            "custom_pi_date", "custom_lc_number", "custom_lc_open_date",
            "custom_lc_expiry_date", "custom_issuing_bank", "custom_fabric_etd",
            "custom_fabric_eta", "custom_pipeline_stage", "custom_approval_tier",
        ):
            self.assertTrue(mr_meta.has_field(fieldname), f"Material Request missing {fieldname}")

        po_meta = frappe.get_meta("Purchase Order")
        self.assertTrue(po_meta.has_field("custom_pipeline_stage"))
        self.assertTrue(po_meta.has_field("custom_supplier_pi_no"))
        self.assertTrue(po_meta.has_field("custom_approval_tier"))

        mr_item_meta = frappe.get_meta("Material Request Item")
        for fieldname in (
            "custom_sales_order_item", "custom_kerp_bulk_no", "custom_hbi_po_no",
            "custom_style_code", "custom_garment_qty_pcs", "custom_ex_fty_date",
            "custom_fabric_code", "custom_fabric_slot", "custom_finish_dia",
            "custom_gsm", "custom_consumption_kg_per_dz",
        ):
            self.assertTrue(mr_item_meta.has_field(fieldname), f"MR Item missing {fieldname}")

        po_item_meta = frappe.get_meta("Purchase Order Item")
        self.assertTrue(po_item_meta.has_field("custom_fabric_code"))
        self.assertTrue(po_item_meta.has_field("custom_consumption_kg_per_dz"))
        self.assertTrue(po_item_meta.has_field("custom_sales_order_item"))

        # Issuing bank default per spec
        default_bank = frappe.db.get_value(
            "Custom Field", "Purchase Order-custom_issuing_bank", "default"
        )
        self.assertEqual(default_bank, "Janata Bank PLC, Corporate Branch, Dhaka")

    def test_consumption_norms_and_kg_math(self):
        """Tee=2.2, Rib=0.45 Kg/Dz norms + ceil(qty/12 * norm * 1.05) math."""
        # Raw Excel fabric placeholders are ignored by the explosion engine
        self.assertTrue(_is_skip_fabric("NONE"))
        self.assertTrue(_is_skip_fabric("-"))
        self.assertTrue(_is_skip_fabric(" "))
        self.assertFalse(_is_skip_fabric(FABRIC_KNT))

        # Norms
        self.assertEqual(get_consumption_norm(fabric_code=FABRIC_KNT, product_type="TEE1"), 2.2)
        self.assertEqual(get_consumption_norm(fabric_code=FABRIC_RIB, fabric_slot="Fabric #2 (Rib/Contrast)"), 0.45)
        self.assertEqual(get_consumption_norm(product_type="SWEAT"), 5.4)

        # Kg math (5% process wastage included, float-noise safe)
        self.assertEqual(compute_required_kg(6000, 2.2), 1155)   # 500 dz * 2.2 * 1.05
        self.assertEqual(compute_required_kg(1200, 2.2), 231)   # 100 dz * 2.2 * 1.05
        self.assertEqual(compute_required_kg(1200, 0.45), 48)   # ceil(47.25)
        self.assertEqual(compute_required_kg(7200, 2.2), 1386)  # 600 dz * 2.2 * 1.05

    def test_mill_registry_lookups(self):
        """Finish dia exact + ONE containment matching; supplier <-> mill mapping."""
        self.assertEqual(get_finish_dia_for_mill(FABRIC_KNT, "FAFA"), '58/60"')
        self.assertEqual(get_finish_dia_for_mill(FABRIC_KNT, "UDT"), '60/62"')
        # ONE token must match 'One Composite Mills Ltd.' mill supplier row
        self.assertEqual(get_finish_dia_for_mill(FABRIC_RIB, "ONE"), '32/34"')
        self.assertIsNone(get_finish_dia_for_mill(FABRIC_KNT, "YKK"))

        self.assertEqual(mill_code_from_supplier("FAFA"), "FAFA")
        self.assertEqual(mill_code_from_supplier("FAFA Textiles"), "FAFA")
        self.assertEqual(mill_code_from_supplier("One Composite Mills Ltd."), "ONE")
        self.assertEqual(mill_code_from_supplier("UDT"), "UDT")

    def test_explode_master_sheet_to_procurement(self):
        """Full 1-click explosion: PR lines + grouped PO + ETD/ETA pre-population."""
        so = _create_sales_order()

        result = explode_master_sheet_to_procurement(
            season="SP25", customer=CUSTOMER, auto_create_po=True
        )

        # ---- Summary shape ----
        self.assertEqual(result["rows_scanned"], 3)
        self.assertEqual(result["rows_with_fabric"], 2)
        self.assertEqual(result["skipped_rows"], 1)
        self.assertEqual(result["mr_lines_created"], 3)
        self.assertEqual(result["prs_created"], 1)
        self.assertEqual(result["pos_created"], 1)
        self.assertEqual(result["po_lines_created"], 1)
        self.assertEqual(result["total_required_kg"], 1434.0)  # 1155 + 231 + 48

        # ---- Material Request (Purchase Requisition) ----
        mr_name = result["material_requests"][0]
        mr = frappe.get_doc("Material Request", mr_name)
        self.assertEqual(mr.material_request_type, "Purchase")
        self.assertEqual(mr.docstatus, 0)
        self.assertEqual(mr.custom_procurement_category, "Fabric")
        self.assertEqual(mr.custom_season, "SP25")
        self.assertEqual(mr.custom_buyer_customer, CUSTOMER)
        self.assertEqual(len(mr.items), 3)

        item1 = so.items[0]
        body_fafa = next(
            r for r in mr.items
            if r.custom_sales_order_item == item1.name and r.custom_fabric_code == FABRIC_KNT
        )
        self.assertEqual(int(body_fafa.qty), 1155)
        self.assertEqual(body_fafa.custom_finish_dia, '58/60"')
        self.assertEqual(body_fafa.custom_gsm, 160)
        self.assertEqual(body_fafa.custom_consumption_kg_per_dz, 2.2)
        self.assertEqual(body_fafa.custom_garment_qty_pcs, 6000)
        self.assertEqual(getdate(body_fafa.custom_ex_fty_date), getdate(EX_FTY))
        self.assertEqual(body_fafa.custom_kerp_bulk_no, "1344702")
        self.assertEqual(body_fafa.custom_hbi_po_no, "X307986")
        self.assertEqual(body_fafa.custom_fabric_slot, "Fabric #1 (Body)")
        self.assertEqual(body_fafa.item_code, FABRIC_KNT)  # fabric Item auto-created

        item2 = so.items[1]
        rib_line = next(
            r for r in mr.items
            if r.custom_sales_order_item == item2.name and r.custom_fabric_code == FABRIC_RIB
        )
        self.assertEqual(int(rib_line.qty), 48)
        self.assertEqual(rib_line.custom_fabric_slot, "Fabric #2 (Rib/Contrast)")
        self.assertEqual(rib_line.custom_consumption_kg_per_dz, 0.45)
        self.assertEqual(rib_line.custom_finish_dia, '32/34"')  # mill ONE lookup

        # ---- Purchase Order grouped by (mill FAFA, PI WY240717O) ----
        po_name = result["purchase_orders"][0]
        po = frappe.get_doc("Purchase Order", po_name)
        self.assertEqual(po.supplier, "FAFA")
        self.assertEqual(po.custom_supplier_pi_no, PI_NO)
        self.assertEqual(po.custom_source_type, "Import (LC)")
        self.assertEqual(po.custom_pipeline_stage, "PI Received & Confirmed")
        self.assertEqual(po.custom_procurement_category, "Fabric")
        self.assertEqual(getdate(po.custom_fabric_etd), getdate(ETD))
        self.assertEqual(getdate(po.custom_fabric_eta), getdate(ETA))
        self.assertEqual(len(po.items), 1)
        po_line = po.items[0]
        self.assertEqual(po_line.custom_fabric_code, FABRIC_KNT)
        self.assertEqual(po_line.custom_sales_order_item, item1.name)
        self.assertEqual(int(po_line.qty), 1155)
        self.assertEqual(po_line.custom_finish_dia, '58/60"')

        # No PO for the ONE-mill row without a PI # (group only created for PI rows)
        self.assertEqual(
            frappe.db.count("Purchase Order", {"custom_supplier_pi_no": PI_NO, "docstatus": 0}), 1
        )

        # ---- Idempotency: re-run updates in place, never duplicates ----
        result2 = explode_master_sheet_to_procurement(
            season="SP25", customer=CUSTOMER, auto_create_po=True
        )
        self.assertEqual(result2["prs_created"], 0)
        self.assertEqual(result2["prs_updated"], 1)
        self.assertEqual(result2["mr_lines_created"], 0)
        self.assertEqual(result2["mr_lines_updated"], 3)
        self.assertEqual(result2["pos_created"], 0)
        self.assertEqual(result2["pos_updated"], 1)
        self.assertEqual(
            len(frappe.get_all("Material Request", filters={"title": ["like", "HO Sourcing PR%"]}, pluck="name")), 1
        )
        mr_again = frappe.get_doc("Material Request", mr_name)
        self.assertEqual(len(mr_again.items), 3)

        # ---- Quantity update flows through on next explode ----
        frappe.db.set_value("Sales Order Item", item1.name, "qty", 7200)
        explode_master_sheet_to_procurement(
            season="SP25", customer=CUSTOMER, auto_create_po=True
        )
        mr_final = frappe.get_doc("Material Request", mr_name)
        body_final = next(
            r for r in mr_final.items
            if r.custom_sales_order_item == item1.name and r.custom_fabric_code == FABRIC_KNT
        )
        self.assertEqual(int(body_final.qty), 1386)  # 600 dz * 2.2 * 1.05

    def test_bi_directional_po_sync_to_master_sheet(self):
        """PO edits propagate PI#/ETD/ETA/mill back to linked Master Sheet rows."""
        so = _create_sales_order()
        result = explode_master_sheet_to_procurement(
            season="SP25", customer=CUSTOMER, auto_create_po=True
        )
        po = frappe.get_doc("Purchase Order", result["purchase_orders"][0])
        item1 = so.items[0]

        # Head Office updates the PO in the Procurement Cockpit
        po.custom_supplier_pi_no = "H24158"
        po.custom_fabric_eta = "2026-11-25"
        po.supplier = "UDT"
        po.save(ignore_permissions=True)
        handle_on_update(po)  # on_update hook (invoked here for test determinism)

        so_item = frappe.db.get_value(
            "Sales Order Item", item1.name,
            ["custom_supplier_pi_no", "custom_fabric_eta", "custom_fabric_mill"],
            as_dict=True,
        )
        self.assertEqual(so_item.custom_supplier_pi_no, "H24158")
        self.assertEqual(getdate(so_item.custom_fabric_eta), getdate("2026-11-25"))
        self.assertEqual(so_item.custom_fabric_mill, "UDT")

        # Every propagated cell change is written to the audit trail
        audit = frappe.get_all(
            "Garment Master Audit Log",
            filters={
                "reference_docname": item1.name,
                "source_channel": "Procurement Cockpit Sync",
            },
            fields=["fieldname", "old_value", "new_value", "action_type"],
        )
        changed_fields = {a.fieldname for a in audit}
        self.assertIn("custom_supplier_pi_no", changed_fields)
        self.assertIn("custom_fabric_eta", changed_fields)
        self.assertIn("custom_fabric_mill", changed_fields)

        pi_log = next(a for a in audit if a.fieldname == "custom_supplier_pi_no")
        self.assertEqual(pi_log.action_type, "UPDATE")
        self.assertEqual(pi_log.old_value, PI_NO)
        self.assertEqual(pi_log.new_value, "H24158")
