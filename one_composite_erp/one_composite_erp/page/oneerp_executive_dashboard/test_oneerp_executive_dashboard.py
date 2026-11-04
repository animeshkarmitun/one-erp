# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 15 Verification: Multi-Tier PO Approval & Executive Dashboard.

Covers:
  - Threshold engine: BDT tier assignment (Tier 1-4) incl. USD conversion
  - Dashboard payload: 4 KPI cards, spend breakdown, approvals queue,
    inventory health, Top-5 supplier scorecard, entity demo scaling
  - 1-Click Approve (submit) & Reject-with-comment + audit trail
  - Tier permission enforcement (role-based)
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

from one_composite_erp.one_composite_erp.overrides.purchase_order import (
    TIER_1,
    TIER_2,
    TIER_3,
    TIER_4,
    can_approve_tier,
    get_po_amount_in_bdt,
    get_tier_for_amount,
)
from one_composite_erp.one_composite_erp.page.oneerp_executive_dashboard.oneerp_executive_dashboard import (
    approve_po_from_dashboard,
    get_executive_dashboard,
    reject_po_from_dashboard,
)
from one_composite_erp.one_composite_erp.utils.procurement_exploder import (
    explode_master_sheet_to_procurement,
)

CUSTOMER = "TEST-EXEC-BUYER"
GARMENT_ITEM = "TEST-EXEC-TEE"
FABRIC_KNT = "TEST-EXEC-KNT-01"
PI_NO = "WY-EXEC-001"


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
        item.is_stock_item = 0  # non-stock -> no warehouse needed on PO rows
        item.custom_4_digit_product_type = "TEE1"
        item.custom_5_digit_style = "MEXEC"
        item.insert(ignore_permissions=True)


def _ensure_fabric(code):
    if not frappe.db.exists("Fabric Master", code):
        doc = frappe.new_doc("Fabric Master")
        doc.fabric_code = code
        doc.gsm = 160
        doc.fabric_category = "Knit"
        doc.append("mill_diameter_specs", {"mill_supplier": "FAFA", "finish_dia": '58/60"'})
        doc.insert(ignore_permissions=True)


def _ensure_supplier(name):
    if not frappe.db.exists("Supplier", name):
        s = frappe.new_doc("Supplier")
        s.supplier_name = name
        s.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
        s.insert(ignore_permissions=True)


def _setup():
    _ensure_supplier("FAFA")
    _ensure_customer()
    _ensure_item()
    _ensure_fabric(FABRIC_KNT)


def _cleanup():
    for po_name in frappe.get_all(
        "Purchase Order", filters={"custom_buyer_customer": CUSTOMER}, pluck="name"
    ):
        if frappe.db.get_value("Purchase Order", po_name, "docstatus") == 1:
            frappe.get_doc("Purchase Order", po_name).cancel()
        frappe.delete_doc("Purchase Order", po_name, force=True, ignore_permissions=True)
    for mr_name in frappe.get_all(
        "Material Request", filters={"custom_buyer_customer": CUSTOMER}, pluck="name"
    ):
        frappe.delete_doc("Material Request", mr_name, force=True, ignore_permissions=True)
    for so_name in frappe.get_all("Sales Order", filters={"customer": CUSTOMER}, pluck="name"):
        frappe.delete_doc("Sales Order", so_name, force=True, ignore_permissions=True)


def _make_po(qty, rate, currency=None):
    """Draft PO with a deterministic total (qty x rate)."""
    po = frappe.new_doc("Purchase Order")
    po.supplier = "FAFA"
    po.custom_buyer_customer = CUSTOMER
    po.transaction_date = getdate("2026-10-28")
    if currency:
        po.currency = currency
        po.conversion_rate = 120
    po.append("items", {
        "item_code": GARMENT_ITEM,  # non-stock: no warehouse required
        "qty": qty,
        "rate": rate,
        "schedule_date": "2026-11-30",
    })
    po.insert(ignore_permissions=True)
    return po


def _make_exploded_po():
    """Real explosion flow: SO -> explode -> draft PO with mill metadata."""
    so = frappe.new_doc("Sales Order")
    so.customer = CUSTOMER
    so.delivery_date = "2027-01-31"
    so.custom_season = "SPEXEC"
    so.append("items", {
        "item_code": GARMENT_ITEM,
        "qty": 6000,
        "rate": 5.0,
        "delivery_date": "2027-01-31",
        "custom_fabric_1": FABRIC_KNT,
        "custom_fabric_mill": "FAFA",
        "custom_supplier_pi_no": PI_NO,
        "custom_fabric_etd": "2026-12-01",
        "custom_fabric_eta": "2026-12-20",
        "custom_ex_fty_date": "2027-01-04",
        "custom_4_digit_style": "TEE1",
        "custom_5_digit_style": "MEXEC",
    })
    so.insert(ignore_permissions=True)
    result = explode_master_sheet_to_procurement(
        season="SPEXEC", customer=CUSTOMER, auto_create_po=True
    )
    return so, result


class TestOneERPExecutiveDashboard(FrappeTestCase):
    def setUp(self):
        _setup()
        _cleanup()

    def test_multi_tier_threshold_engine(self):
        """Tier assignment per BDT thresholds + USD conversion at 120."""
        # Pure threshold math
        self.assertEqual(get_tier_for_amount(5_00_000), TIER_1)
        self.assertEqual(get_tier_for_amount(4_99_999), TIER_1)
        self.assertEqual(get_tier_for_amount(5_00_001), TIER_2)
        self.assertEqual(get_tier_for_amount(25_00_000), TIER_2)
        self.assertEqual(get_tier_for_amount(25_00_001), TIER_3)
        self.assertEqual(get_tier_for_amount(1_00_00_000), TIER_3)
        self.assertEqual(get_tier_for_amount(1_00_00_001), TIER_4)
        self.assertEqual(get_tier_for_amount(99_00_00_000), TIER_4)

        # PO validate hook assigns tiers automatically (BDT company currency)
        po1 = _make_po(4_000, 100)        # 4,00,000 BDT -> Tier 1
        self.assertEqual(po1.custom_approval_tier, TIER_1)
        self.assertAlmostEqual(po1.custom_approval_amount_bdt, 4_00_000)

        po2 = _make_po(15_000, 100)       # 15,00,000 BDT -> Tier 2
        self.assertEqual(po2.custom_approval_tier, TIER_2)

        po3 = _make_po(40_000, 200)       # 80,00,000 BDT (80L) -> Tier 3
        self.assertEqual(po3.custom_approval_tier, TIER_3)

        po4 = _make_po(12_000, 10_000)    # 12,00,00,000 BDT -> Tier 4
        self.assertEqual(po4.custom_approval_tier, TIER_4)

        # USD PO converts at 1 USD = 120 BDT: $5,000 -> 6,00,000 BDT -> Tier 2
        po_usd = _make_po(100, 50, currency="USD")
        self.assertAlmostEqual(get_po_amount_in_bdt(po_usd), 6_00_000)
        self.assertEqual(po_usd.custom_approval_tier, TIER_2)

        # Tier permission matrix
        self.assertTrue(can_approve_tier(TIER_1, "Administrator"))
        self.assertFalse(can_approve_tier(TIER_2, "nobody-exec@nowhere.test"))

    def test_executive_dashboard_payload(self):
        """Full payload: KPIs, spend breakdown, approvals queue, scorecard."""
        so, result = _make_exploded_po()
        our_po = result["purchase_orders"][0]

        data = get_executive_dashboard(entity="all")

        # ---- KPI 1: Open POs (count + value) ----
        self.assertTrue(data["kpis"]["open_pos"]["count"] >= 1)
        self.assertIn(our_po, data["kpis"]["pending_my_approval"]["pos"])

        # ---- Pending approvals queue rows carry PO/supplier/PI/value/tier ----
        row = next(r for r in data["pending_approvals"] if r["po"] == our_po)
        self.assertEqual(row["supplier"], "FAFA")
        self.assertEqual(row["pi_no"], PI_NO)
        self.assertEqual(row["buyer"], CUSTOMER)
        self.assertEqual(row["tier"], TIER_1)
        self.assertIn("\u09f3", row["amount_display"])  # taka sign formatted

        # ---- Spend breakdown: 4 buckets, pct sums to ~100 ----
        buckets = {b["key"]: b for b in data["spend_breakdown"]}
        self.assertEqual(set(buckets), {"local_one", "import_fabric", "trims", "packing"})
        self.assertAlmostEqual(sum(b["pct"] for b in data["spend_breakdown"]), 100.0, delta=0.5)
        self.assertTrue(buckets["import_fabric"]["amount"] > 0)

        # ---- Inventory health: 4 factory stores ----
        inv = data["inventory_health"]
        for key in ("fabric_store", "trims_store", "packing_store", "finished_goods"):
            self.assertIn(key, inv)
            self.assertTrue(inv[key]["value"])

        # ---- Top 5 Supplier Scorecard (FAFA/UDT/Marbtex/ONE/YKK) ----
        scorecard_names = [s["supplier"] for s in data["supplier_scorecard"]]
        for expected in ("FAFA", "UDT", "Marbtex", "ONE"):
            self.assertIn(expected, scorecard_names)
        self.assertEqual(len(scorecard_names), 5)
        top = data["supplier_scorecard"][0]
        self.assertEqual(top["supplier"], "ONE")  # highest star rating 4.8
        self.assertAlmostEqual(top["star_rating"], 4.8)

        # ---- Entity demo scaling ----
        group_value = data["kpis"]["open_pos"]["value_bdt"]
        spinning = get_executive_dashboard(entity="one_spinning")
        self.assertAlmostEqual(
            spinning["kpis"]["open_pos"]["value_bdt"], round(group_value * 0.32, 2), delta=2
        )
        self.assertFalse(spinning["entity"]["real"])

    def test_one_click_approve_and_reject(self):
        """Approve submits the PO; Reject keeps draft + comment + audit."""
        so, result = _make_exploded_po()
        our_po = result["purchase_orders"][0]
        po_tier2 = _make_po(15_000, 100)  # 15L BDT Tier 2 draft

        # Approve: PO submitted (docstatus 1) + audit SUBMIT entry
        res = approve_po_from_dashboard(our_po)
        self.assertEqual(res["status"], "success")
        self.assertEqual(frappe.db.get_value("Purchase Order", our_po, "docstatus"), 1)

        audit_submit = frappe.get_all(
            "Garment Master Audit Log",
            filters={
                "reference_docname": our_po,
                "action_type": "SUBMIT",
                "source_channel": "Executive Dashboard",
            },
            pluck="name",
        )
        self.assertTrue(audit_submit)

        # Approved PO leaves the pending queue
        data = get_executive_dashboard(entity="all")
        self.assertNotIn(our_po, data["kpis"]["pending_my_approval"]["pos"])

        # Reject with comment: draft kept + Comment + audit UPDATE entry
        res2 = reject_po_from_dashboard(po_tier2.name, comment="Price above market benchmark")
        self.assertEqual(res2["status"], "success")
        self.assertTrue(res2["rejected"])
        self.assertEqual(frappe.db.get_value("Purchase Order", po_tier2.name, "docstatus"), 0)

        comments = frappe.get_all(
            "Comment",
            filters={
                "reference_doctype": "Purchase Order",
                "reference_name": po_tier2.name,
            },
            pluck="content",
        )
        self.assertTrue(any("Price above market benchmark" in (c or "") for c in comments))

        audit_reject = frappe.get_all(
            "Garment Master Audit Log",
            filters={
                "reference_docname": po_tier2.name,
                "source_channel": "Executive Dashboard",
                "new_value": ["like", "%Price above market benchmark%"],
            },
            pluck="name",
        )
        self.assertTrue(audit_reject)

        # Reject without comment is refused
        with self.assertRaises(frappe.ValidationError):
            reject_po_from_dashboard(po_tier2.name)

    def test_tier_permission_enforcement(self):
        """A user without tier authority cannot approve; audit logs the attempt."""
        # User with no procurement role
        email = "p15.noperm@onegroup.test"
        if not frappe.db.exists("User", email):
            user = frappe.get_doc({
                "doctype": "User",
                "email": email,
                "first_name": "P15",
                "last_name": "NoPerm",
                "enabled": 1,
            }).insert(ignore_permissions=True)
            user.add_roles("Employee")

        po = _make_po(15_000, 100)  # Tier 2
        self.assertEqual(po.custom_approval_tier, TIER_2)

        original_user = frappe.session.user
        try:
            frappe.set_user(email)
            self.assertFalse(can_approve_tier(po.custom_approval_tier, email))
            with self.assertRaises(frappe.PermissionError):
                approve_po_from_dashboard(po.name)
        finally:
            frappe.set_user(original_user)

        unauthorized = frappe.get_all(
            "Garment Master Audit Log",
            filters={
                "reference_docname": po.name,
                "action_type": "UNAUTHORIZED_ATTEMPT",
                "source_channel": "Executive Dashboard",
            },
            pluck="name",
        )
        self.assertTrue(unauthorized)
