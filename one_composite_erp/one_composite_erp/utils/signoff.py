# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
OneERP Digital Sign-Off, Segregation of Duties (SoD) & Immutability Helper.

Implements 21 CFR Part 11-style timestamped electronic approvals and
Maker-Checker-Approver SoD rules for QC, Quarantine, Moisture Release,
Final Inspection, and Dispatch Gate Passes.
"""
import frappe
from frappe.utils import now_datetime

from one_composite_erp.one_composite_erp.utils.audit_logger import log_audit_entry

OVERRIDE_ROLES = {"System Manager", "Administrator", "Factory GM"}


def get_request_ip():
    try:
        return getattr(frappe.local, "request_ip", None) or ""
    except Exception:
        return ""


def user_has_any_role(required_roles, user=None):
    user = user or frappe.session.user
    if user == "Administrator":
        return True
    roles = set(frappe.get_roles(user) or [])
    if roles & {"System Manager", "Administrator"}:
        return True
    return bool(roles & set(required_roles or []))


def assert_segregation_of_duties(maker_user, action_label, user=None):
    """Block a user from approving/releasing their own record (except Admin in tests if flagged)."""
    if getattr(frappe.flags, "ignore_sod_checks", False):
        return
    user = user or frappe.session.user
    if user == "Administrator":
        return
    if maker_user and user == maker_user:
        frappe.throw(
            frappe._(
                "Segregation of Duties violation: the user who created/received this "
                "record ({0}) cannot perform '{1}'."
            ).format(maker_user, action_label),
            exc=frappe.PermissionError,
        )


def append_digital_signoff(doc, table_field, step_code, required_roles, decision="Approved", remarks="", user=None):
    """
    Append an immutable electronic sign-off row to `doc.<table_field>` and
    record an audit trail entry.
    """
    user = user or frappe.session.user
    if isinstance(required_roles, str):
        role_list = [required_roles]
    else:
        role_list = list(required_roles or [])

    if role_list and not user_has_any_role(role_list, user=user):
        log_audit_entry(
            action_type="UNAUTHORIZED_ATTEMPT",
            reference_doctype=doc.doctype,
            reference_docname=doc.name,
            fieldname=table_field,
            new_value=f"Unauthorized signoff attempt for {step_code} ({decision})",
            source_channel="Digital Signoff Gate",
        )
        frappe.throw(
            frappe._("Your role is not authorized to sign off '{0}'. Required: {1}").format(
                step_code, ", ".join(role_list)
            ),
            exc=frappe.PermissionError,
        )

    row = doc.append(table_field, {
        "step_code": step_code,
        "required_role": ", ".join(role_list),
        "decision": decision,
        "signed_by": user,
        "signed_at": now_datetime(),
        "ip_address": get_request_ip(),
        "remarks": remarks or "",
    })

    log_audit_entry(
        action_type="SUBMIT" if decision in ("Approved", "Concession Approved") else "UPDATE",
        reference_doctype=doc.doctype,
        reference_docname=doc.name,
        fieldname=table_field,
        new_value=f"[{step_code}] {decision} by {user}" + (f" | {remarks}" if remarks else ""),
        source_channel="Digital Signoff Gate",
    )
    return row


def has_approved_signoff(doc, table_field, step_code):
    for row in doc.get(table_field) or []:
        if row.step_code == step_code and row.decision in ("Approved", "Concession Approved", "Override"):
            return True
    return False
