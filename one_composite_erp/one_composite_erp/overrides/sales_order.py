# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import flt, cint, getdate

def validate(doc, method=None):
    """
    Controller hook for Sales Order validation per AGENT.md & Prompt 2.
    Computes deterministic line balances, fabric source types, header rollups,
    and enforces Prompt 9 RBAC / merchandiser row-level permission guardrails.
    """
    check_row_level_permissions(doc)

    if doc.delivery_date:
        doc.delivery_date = getdate(doc.delivery_date)

    total_confirmed = 0
    total_shipped = 0
    total_balance = 0
    total_local = 0
    total_import = 0

    for item in doc.get("items", []):
        if item.delivery_date:
            item.delivery_date = getdate(item.delivery_date)
        qty = flt(item.qty)
        shipped = flt(item.custom_shipped_qty or 0)
        balance = qty - shipped
        item.custom_balance_qty = max(0, cint(balance))

        # Auto fabric source classification
        mill = (item.custom_fabric_mill or "").strip().upper()
        if mill == "ONE":
            item.custom_fabric_source_type = "Local"
            total_local += cint(qty)
        else:
            item.custom_fabric_source_type = "Import"
            total_import += cint(qty)

        # Auto-fetch styles from Item if not explicitly set
        if item.item_code and (not item.custom_4_digit_style or not item.custom_5_digit_style):
            item_data = frappe.db.get_value(
                "Item",
                item.item_code,
                ["custom_4_digit_product_type", "custom_5_digit_style"],
                as_dict=True
            )
            if item_data:
                if not item.custom_4_digit_style:
                    item.custom_4_digit_style = item_data.get("custom_4_digit_product_type")
                if not item.custom_5_digit_style:
                    item.custom_5_digit_style = item_data.get("custom_5_digit_style")

        total_confirmed += cint(qty)
        total_shipped += cint(shipped)
        total_balance += cint(item.custom_balance_qty)

    # Rollup to header fields
    doc.custom_total_confirmed_qty = total_confirmed
    doc.custom_total_shipped_qty = total_shipped
    doc.custom_total_balance_qty = total_balance
    doc.custom_total_local_fabric_qty = total_local
    doc.custom_total_import_fabric_qty = total_import


def check_row_level_permissions(doc):
    """
    Enforces Prompt 9 RBAC:
    - Factory Merchandiser cannot change FOB rate / amount.
    - Factory Merchandiser cannot delete order lines.
    - Factory Merchandiser can only modify orders assigned to them.
    - Unauthorized attempts are logged to Garment Master Audit Log.
    """
    if getattr(frappe.flags, "ignore_permission_checks", False):
        return

    user = frappe.session.user if hasattr(frappe, "session") else None
    if not user or user in ("Administrator", "Guest"):
        return

    roles = frappe.get_roles(user)
    is_manager = any(r in roles for r in ["Administrator", "System Manager", "Garment Merchandising Manager", "Commercial GM"])

    if not is_manager and "Factory Merchandiser" in roles:
        from one_composite_erp.one_composite_erp.utils.audit_logger import log_audit_entry

        doc_before = doc.get_doc_before_save()
        if not doc_before:
            return

        # 1. Prevent rate changes
        old_items = {r.name: r for r in doc_before.items}
        for item in doc.items:
            if item.name in old_items:
                old_row = old_items[item.name]
                if flt(old_row.rate) != flt(item.rate):
                    log_audit_entry(
                        action_type="UNAUTHORIZED_ATTEMPT",
                        reference_doctype="Sales Order Item",
                        reference_docname=item.name,
                        fieldname="rate",
                        old_value=old_row.rate,
                        new_value=item.rate,
                        row_identifier=f"Style: {item.item_code} | Bulk#: {item.custom_kerp_bulk_no}",
                        source_channel=getattr(frappe.flags, "source_channel", "Standard Form UI")
                    )
                    frappe.throw(
                        frappe._("Factory Merchandisers are not allowed to change FOB rate / pricing."),
                        exc=frappe.PermissionError
                    )

        # 2. Prevent row deletion
        new_item_names = {r.name for r in doc.items if r.name}
        for old_name, old_row in old_items.items():
            if old_name not in new_item_names:
                log_audit_entry(
                    action_type="UNAUTHORIZED_ATTEMPT",
                    reference_doctype="Sales Order Item",
                    reference_docname=old_name,
                    old_value=f"Deleted item {old_row.item_code}",
                    row_identifier=f"Style: {old_row.item_code} | Bulk#: {old_row.custom_kerp_bulk_no}",
                    source_channel=getattr(frappe.flags, "source_channel", "Standard Form UI")
                )
                frappe.throw(
                    frappe._("Factory Merchandisers are not allowed to delete order lines."),
                    exc=frappe.PermissionError
                )

        # 3. Merchandiser assignment verification
        assigned_mercd = (doc.custom_factory_merchandiser or "").strip()
        if assigned_mercd:
            user_employee = frappe.db.get_value("Employee", {"user_id": user}, "name")
            user_emp_name = frappe.db.get_value("Employee", {"user_id": user}, "employee_name")
            user_full_name = frappe.db.get_value("User", user, "full_name") or user

            user_identifiers = [u.lower() for u in [user, user_employee, user_emp_name, user_full_name] if u]
            assigned_lower = assigned_mercd.lower()

            matches = any(uid in assigned_lower or assigned_lower in uid for uid in user_identifiers)
            if not matches:
                log_audit_entry(
                    action_type="UNAUTHORIZED_ATTEMPT",
                    reference_doctype="Sales Order",
                    reference_docname=doc.name,
                    fieldname="custom_factory_merchandiser",
                    row_identifier=f"Sales Order: {doc.name} | Merchandiser: {assigned_mercd}",
                    source_channel=getattr(frappe.flags, "source_channel", "Standard Form UI")
                )
                frappe.throw(
                    frappe._("You are only permitted to update orders assigned to your merchandiser account ({0}).").format(assigned_mercd),
                    exc=frappe.PermissionError
                )
