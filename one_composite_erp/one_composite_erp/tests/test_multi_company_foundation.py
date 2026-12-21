# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
Phase A Verification Suite:
  - 5 One Group operational companies under 'One Group' parent
  - Profile-driven warehouse trees (Input / Hold / Output)
  - Existing 4 '- OCM' warehouses preserved intact
  - Hold-warehouse Stock Entry Material Issue blocker
  - Delivery Note hold-warehouse & Covered-Truck Rain Protocol blocker
  - 5 new Gate Roles exist alongside 14 legacy roles
  - Executive Dashboard returns 5 real companies + 'All One Group' (no fake scaling)
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today

from one_composite_erp.setup.company_setup import (
    ONE_GROUP_COMPANIES,
    get_one_group_entities,
    setup_one_group_companies,
)
from one_composite_erp.setup.store_setup import (
    get_store_warehouse,
    get_warehouse_by_zone,
    is_hold_warehouse,
    setup_stores,
)
from one_composite_erp.one_composite_erp.page.oneerp_executive_dashboard.oneerp_executive_dashboard import (
    get_executive_dashboard,
)


class TestMultiCompanyFoundation(FrappeTestCase):
    def setUp(self):
        setup_one_group_companies()
        setup_stores()

    def tearDown(self):
        frappe.db.rollback()

    def test_five_companies_and_parent_exist(self):
        self.assertTrue(frappe.db.exists("Company", "One Group"))
        self.assertEqual(frappe.db.get_value("Company", "One Group", "is_group"), 1)

        entities = get_one_group_entities(include_all=False)
        self.assertEqual(len(entities), 5)
        for e in entities:
            self.assertTrue(e["exists"], f"Missing company for {e['key']}")
            self.assertTrue(e["real"])
            self.assertEqual(
                frappe.db.get_value("Company", e["company"], "parent_company"),
                "One Group",
            )

    def test_ocm_legacy_stores_preserved_and_hold_zones_created(self):
        for key in ("fabric", "trims", "packing", "finished_goods"):
            wh = get_store_warehouse(key)
            self.assertTrue(frappe.db.exists("Warehouse", wh), f"Legacy store missing: {wh}")
            self.assertFalse(is_hold_warehouse(wh))

        ocm = get_one_group_entities(include_all=False)[0]["company"]
        for zone in ("Incoming QC Hold", "Quarantine", "Non-Conforming", "Dehumidifying Hold"):
            wh = get_warehouse_by_zone(zone, company=ocm)
            self.assertTrue(wh, f"Missing hold zone '{zone}' for {ocm}")
            self.assertTrue(is_hold_warehouse(wh), f"{wh} must be flagged as hold zone")

        precast = [e["company"] for e in get_one_group_entities(include_all=False) if e["short_code"] == "OPL"][0]
        self.assertTrue(get_warehouse_by_zone("Incoming QC Hold", company=precast))
        self.assertTrue(get_warehouse_by_zone("Finished Goods", company=precast))

    def test_stock_entry_blocks_material_issue_from_hold_zone(self):
        ocm = get_one_group_entities(include_all=False)[0]["company"]
        hold_wh = get_warehouse_by_zone("Quarantine", company=ocm)
        item_code = frappe.db.get_value("Item", {"is_stock_item": 1}, "name")
        if not item_code:
            item = frappe.new_doc("Item")
            item.item_code = "TEST-HOLD-ITEM"
            item.item_group = "All Item Groups"
            item.stock_uom = "Nos"
            item.is_stock_item = 1
            item.insert(ignore_permissions=True)
            item_code = item.name

        se = frappe.new_doc("Stock Entry")
        se.stock_entry_type = "Material Issue"
        se.company = ocm
        se.posting_date = today()
        se.append("items", {
            "item_code": item_code,
            "qty": 1,
            "s_warehouse": hold_wh,
            "basic_rate": 10,
        })
        with self.assertRaises(frappe.ValidationError):
            se.validate()

    def test_delivery_note_blocks_rain_without_covered_truck(self):
        ocm = get_one_group_entities(include_all=False)[0]["company"]
        fg_wh = get_store_warehouse("finished_goods", company=ocm)
        dn = frappe.new_doc("Delivery Note")
        dn.company = ocm
        dn.posting_date = today()
        dn.custom_weather_condition = "Rain"
        dn.custom_is_covered_truck = 0
        dn.append("items", {"warehouse": fg_wh, "qty": 1})
        with self.assertRaises(frappe.ValidationError):
            from one_composite_erp.one_composite_erp.overrides.delivery_note import validate as dn_validate
            dn_validate(dn)

    def test_gate_roles_installed(self):
        for role in (
            "Factory GM",
            "Factory QA Manager",
            "Final Shipment Inspector",
            "Dispatch & Gate Security Officer",
            "HO Procurement Officer - General & Industrial",
        ):
            self.assertTrue(frappe.db.exists("Role", role), f"Missing role: {role}")

    def test_executive_dashboard_real_five_entities(self):
        data = get_executive_dashboard(entity="one_precast")
        self.assertEqual(len(data["entities"]), 6)  # 5 companies + All One Group
        self.assertTrue(data["entity"]["real"])
        # Precast has no fabricated POs from fake scaling multipliers
        self.assertEqual(data["kpis"]["open_pos"]["count"], 0)
