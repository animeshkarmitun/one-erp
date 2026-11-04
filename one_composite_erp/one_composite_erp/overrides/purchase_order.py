"""
Prompt 13: Bi-Directional Procurement Sync Hook.
Prompt 15: Multi-Tier PO Approval Threshold Engine.

When a Purchase Order is saved/updated in the Procurement Cockpit
(supplier, Supplier PI #, Fabric ETD, Fabric ETA or pipeline stage
changes), the exact values are propagated back to all linked Sales Order
Item rows on the garment-master-sheet and each change is logged in the
Garment Master Audit Log.
"""
from frappe.utils import cstr, flt

import frappe
from one_composite_erp.one_composite_erp.utils.audit_logger import log_audit_entry
from one_composite_erp.one_composite_erp.utils.mill_registry import mill_code_from_supplier

# ---------------------------------------------------------------------------
# Prompt 15: Multi-tier approval thresholds (BDT)
# ---------------------------------------------------------------------------
USD_TO_BDT = 120.0

TIER_1 = "Tier 1 (<= 5L BDT - Proc Mgr)"
TIER_2 = "Tier 2 (5L-25L BDT - Factory GM)"
TIER_3 = "Tier 3 (25L-1Cr BDT - Group Director)"
TIER_4 = "Tier 4 (> 1Cr BDT - MD/CEO)"

# (upper bound BDT, tier label) — checked in order
TIER_THRESHOLDS = [
    (5_00_000, TIER_1),
    (25_00_000, TIER_2),
    (1_00_00_000, TIER_3),
    (None, TIER_4),
]

# Roles allowed to approve each tier (Administrators always allowed)
TIER_APPROVER_ROLES = {
    "Tier 1": {"HO Procurement Manager", "HO Group Procurement Director"},
    "Tier 2": {"HO Group Procurement Director", "Commercial GM"},  # Factory GM / Head of Sourcing
    "Tier 3": {"HO Group Procurement Director"},
    "Tier 4": {"HO Group Procurement Director"},  # MD / CEO approval
}

ALWAYS_ALLOWED_ROLES = {"System Manager", "Administrator"}

# PO fields that trigger propagation back to the Master Sheet
WATCHED_SYNC_FIELDS = [
    "supplier",
    "custom_supplier_pi_no",
    "custom_fabric_etd",
    "custom_fabric_eta",
    "custom_pipeline_stage",
]

# PO field -> Sales Order Item field mapping
SO_ITEM_SYNC_MAP = [
    ("custom_supplier_pi_no", "custom_supplier_pi_no"),
    ("custom_fabric_etd", "custom_fabric_etd"),
    ("custom_fabric_eta", "custom_fabric_eta"),
    ("supplier", "custom_fabric_mill"),
]

SYNC_SOURCE_CHANNEL = "Procurement Cockpit Sync"


# ---------------------------------------------------------------------------
# Tier engine (Prompt 15)
# ---------------------------------------------------------------------------
def get_po_amount_in_bdt(po):
    """
    Approval amount in BDT: USD POs convert at the fixed 1 USD = 120 BDT
    sourcing rate; other currencies use base_grand_total (company BDT).
    """
    if (po.get("currency") or "").upper() == "USD":
        return flt(po.get("grand_total")) * USD_TO_BDT
    return flt(po.get("base_grand_total") or po.get("grand_total"))


def get_tier_for_amount(amount_bdt):
    amount_bdt = flt(amount_bdt)
    for upper_bound, tier in TIER_THRESHOLDS:
        if upper_bound is None or amount_bdt <= upper_bound:
            return tier
    return TIER_4


def handle_validate(doc, method=None):
    """PO validate hook: auto-assign the approval tier per BDT thresholds."""
    assign_approval_tier(doc)


def assign_approval_tier(doc):
    amount_bdt = get_po_amount_in_bdt(doc)
    tier = get_tier_for_amount(amount_bdt)
    doc.custom_approval_tier = tier
    if hasattr(doc, "custom_approval_amount_bdt"):
        doc.custom_approval_amount_bdt = round(flt(amount_bdt), 2)
    return tier


def tier_key(tier_label):
    """'Tier 2 (5L-25L BDT - Factory GM)' -> 'Tier 2'"""
    return (tier_label or "").split(" ")[0]


def can_approve_tier(tier_label, user=None):
    """Permission check: role-based approval authority per tier."""
    user = user or frappe.session.user
    if user == "Administrator":
        return True

    roles = set(frappe.get_roles(user) or [])
    if roles & ALWAYS_ALLOWED_ROLES:
        return True

    approver_roles = TIER_APPROVER_ROLES.get(tier_key(tier_label), set())
    return bool(roles & approver_roles)


def handle_before_save(doc, method=None):
    """Cache the before-save snapshot for change detection."""
    if not getattr(doc, "_po_sync_snapshot_cached", False):
        before = doc.get_doc_before_save()
        if before:
            doc._po_sync_snapshot_cached = True
            doc._po_sync_before_dict = before.as_dict()


def _get_changed_watch_fields(doc):
    before_dict = getattr(doc, "_po_sync_before_dict", None)
    if not before_dict:
        before = doc.get_doc_before_save()
        if before:
            before_dict = before.as_dict()
    if not before_dict:
        return set()

    return {
        fieldname
        for fieldname in WATCHED_SYNC_FIELDS
        if cstr(before_dict.get(fieldname)) != cstr(doc.get(fieldname))
    }


def handle_on_update(doc, method=None):
    """
    Propagate watched PO changes to every linked Master Sheet row
    (Sales Order Item) and log each cell change in the audit trail.
    """
    changed = _get_changed_watch_fields(doc)
    if not changed:
        return

    linked_rows = [
        row for row in doc.get("items", []) if getattr(row, "custom_sales_order_item", None)
    ]
    if not linked_rows:
        return

    mill_code = mill_code_from_supplier(doc.supplier) if "supplier" in changed else None

    for row in linked_rows:
        so_item_name = row.custom_sales_order_item
        updates = {}

        for po_field, so_item_field in SO_ITEM_SYNC_MAP:
            if po_field not in changed:
                continue
            if po_field == "supplier":
                if mill_code:
                    updates[so_item_field] = mill_code
            else:
                new_value = doc.get(po_field)
                if new_value:
                    updates[so_item_field] = new_value

        if not updates:
            continue

        old_values = {
            field: frappe.db.get_value("Sales Order Item", so_item_name, field)
            for field in updates
        }

        filtered = {
            field: value
            for field, value in updates.items()
            if cstr(old_values.get(field)) != cstr(value)
        }
        if not filtered:
            continue

        frappe.db.set_value(
            "Sales Order Item", so_item_name, filtered, update_modified=False
        )

        for fieldname, new_value in filtered.items():
            log_audit_entry(
                action_type="UPDATE",
                reference_doctype="Sales Order Item",
                reference_docname=so_item_name,
                fieldname=fieldname,
                field_label=fieldname.replace("custom_", "").replace("_", " ").title(),
                old_value=old_values.get(fieldname),
                new_value=new_value,
                row_identifier=(
                    f"PO: {doc.name} | Style: {row.custom_style_code} | "
                    f"Bulk#: {row.custom_kerp_bulk_no}"
                ),
                source_channel=SYNC_SOURCE_CHANNEL,
            )
