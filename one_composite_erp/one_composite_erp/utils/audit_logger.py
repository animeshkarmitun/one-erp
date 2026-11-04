import json
import frappe
from frappe.utils import now_datetime, cstr

EXCLUDED_FIELDS = {
    "modified", "creation", "modified_by", "owner", "idx",
    "parent", "parenttype", "parentfield", "doctype", "__islocal",
    "docstatus", "_user_tags", "_comments", "_assign", "_liked_by"
}

def log_audit_entry(
    action_type,
    reference_doctype,
    reference_docname,
    fieldname=None,
    field_label=None,
    old_value=None,
    new_value=None,
    row_identifier=None,
    source_channel=None,
    excel_sync_log_ref=None,
    user=None,
    ip_address=None
):
    try:
        user = user or getattr(frappe.session, "user", "Administrator")
        user_full_name = frappe.db.get_value("User", user, "full_name") or user
        user_roles = ", ".join(frappe.get_roles(user)) if user else ""
        ip_addr = ip_address or getattr(frappe.local, "request_ip", None) or "127.0.0.1"

        channel = (
            source_channel
            or getattr(frappe.flags, "source_channel", None)
            or ("Excel Upload Sync" if getattr(frappe.flags, "excel_sync_log_ref", None) else None)
            or ("Master Grid Inline Edit" if getattr(frappe.flags, "master_grid_edit", None) else None)
            or ("Standard Form UI" if getattr(frappe, "request", None) else "API")
        )

        sync_ref = excel_sync_log_ref or getattr(frappe.flags, "excel_sync_log_ref", None)
        if sync_ref and not frappe.db.exists("Garment Excel Sync Log", sync_ref):
            sync_ref = None

        frappe.flags.in_audit_logger = True
        audit_doc = frappe.get_doc({
            "doctype": "Garment Master Audit Log",
            "timestamp": now_datetime(),
            "user": user,
            "user_full_name": user_full_name,
            "user_roles": user_roles,
            "ip_address": ip_addr,
            "action_type": action_type,
            "source_channel": channel,
            "excel_sync_log_ref": sync_ref,
            "reference_doctype": reference_doctype,
            "reference_docname": reference_docname,
            "row_identifier": row_identifier,
            "fieldname": fieldname,
            "field_label": field_label or fieldname,
            "old_value": cstr(old_value) if old_value is not None else None,
            "new_value": cstr(new_value) if new_value is not None else None
        })
        audit_doc.insert(ignore_permissions=True)
    except Exception as e:
        frappe.log_error(f"Failed to write Garment Master Audit Log: {str(e)}", "Audit Logger Error")
    finally:
        frappe.flags.in_audit_logger = False


def handle_before_save(doc, method=None):
    # Cache before-save snapshot if not already cached
    if not getattr(doc, "_doc_before_save_cached", False):
        before = doc.get_doc_before_save()
        if before:
            doc._doc_before_save_cached = True
            doc._audit_before_save_dict = before.as_dict()


def _row_to_dict(row):
    if hasattr(row, "as_dict") and callable(getattr(row, "as_dict", None)):
        return row.as_dict()
    elif isinstance(row, dict):
        return row
    return dict(row)

def handle_on_update(doc, method=None):
    before_dict = getattr(doc, "_audit_before_save_dict", None)
    if not before_dict:
        before = doc.get_doc_before_save()
        if before:
            before_dict = before.as_dict()

    if not before_dict:
        # Brand new document creation
        log_audit_entry(
            action_type="CREATE",
            reference_doctype=doc.doctype,
            reference_docname=doc.name,
            row_identifier=f"{doc.doctype}: {doc.name}",
            new_value=f"Created {doc.doctype} {doc.name}"
        )
        return

    # Check parent field changes
    for fieldname, new_val in doc.as_dict().items():
        if fieldname in EXCLUDED_FIELDS:
            continue
        if isinstance(new_val, list):
            continue  # child tables handled separately

        old_val = before_dict.get(fieldname)
        if cstr(old_val) != cstr(new_val):
            log_audit_entry(
                action_type="UPDATE",
                reference_doctype=doc.doctype,
                reference_docname=doc.name,
                fieldname=fieldname,
                old_value=old_val,
                new_value=new_val,
                row_identifier=f"{doc.doctype}: {doc.name}"
            )

    # Check child table changes
    meta = frappe.get_meta(doc.doctype)
    table_fields = [df.fieldname for df in meta.get_table_fields()]

    for table_field in table_fields:
        old_rows = {r.get("name"): r for r in before_dict.get(table_field, []) if r.get("name")}
        new_rows = {r.name: r for r in getattr(doc, table_field, []) if getattr(r, "name", None)}

        # 1. Added child rows
        for name, new_row in new_rows.items():
            if name not in old_rows:
                row_id = get_row_identifier(doc.doctype, table_field, new_row)
                log_audit_entry(
                    action_type="CREATE",
                    reference_doctype=new_row.doctype if hasattr(new_row, "doctype") else table_field,
                    reference_docname=name,
                    row_identifier=row_id,
                    new_value=json.dumps(_row_to_dict(new_row), default=str)
                )

        # 2. Deleted child rows
        for name, old_row in old_rows.items():
            if name not in new_rows:
                row_id = get_row_identifier(doc.doctype, table_field, old_row)
                log_audit_entry(
                    action_type="DELETE",
                    reference_doctype=old_row.get("doctype") or table_field,
                    reference_docname=name,
                    row_identifier=row_id,
                    old_value=json.dumps(_row_to_dict(old_row), default=str)
                )

        # 3. Modified child rows
        for name, new_row in new_rows.items():
            if name in old_rows:
                old_row = old_rows[name]
                row_id = get_row_identifier(doc.doctype, table_field, new_row)
                new_dict = _row_to_dict(new_row)
                for f_name, n_val in new_dict.items():
                    if f_name in EXCLUDED_FIELDS:
                        continue
                    o_val = old_row.get(f_name)
                    if cstr(o_val) != cstr(n_val):
                        log_audit_entry(
                            action_type="UPDATE",
                            reference_doctype=new_row.doctype if hasattr(new_row, "doctype") else table_field,
                            reference_docname=name,
                            fieldname=f_name,
                            old_value=o_val,
                            new_value=n_val,
                            row_identifier=row_id
                        )


def handle_on_trash(doc, method=None):
    log_audit_entry(
        action_type="DELETE",
        reference_doctype=doc.doctype,
        reference_docname=doc.name,
        row_identifier=f"{doc.doctype}: {doc.name}",
        old_value=json.dumps(doc.as_dict(), default=str)
    )


def handle_on_submit(doc, method=None):
    log_audit_entry(
        action_type="SUBMIT",
        reference_doctype=doc.doctype,
        reference_docname=doc.name,
        row_identifier=f"{doc.doctype}: {doc.name}",
        new_value=f"Submitted {doc.doctype} {doc.name}"
    )


def handle_on_cancel(doc, method=None):
    log_audit_entry(
        action_type="CANCEL",
        reference_doctype=doc.doctype,
        reference_docname=doc.name,
        row_identifier=f"{doc.doctype}: {doc.name}",
        new_value=f"Cancelled {doc.doctype} {doc.name}"
    )


def get_row_identifier(parent_doctype, table_field, row):
    r = _row_to_dict(row)
    if parent_doctype == "Sales Order":
        if table_field == "items":
            style = r.get("item_code") or r.get("custom_5_digit_style") or ""
            bulk = r.get("custom_kerp_bulk_no") or ""
            season = r.get("custom_season") or ""
            return f"Style: {style} | Bulk#: {bulk} | Season: {season}".strip()
        elif table_field == "custom_weekly_cutoffs":
            return f"Cutoff: {r.get('cutoff_date')} | Style: {r.get('style_code')}"
    elif parent_doctype == "Sales Invoice":
        if table_field == "items":
            style = r.get("item_code") or r.get("custom_component_style") or ""
            bulk = r.get("custom_selling_bulk_no") or ""
            return f"Style: {style} | Bulk#: {bulk}".strip()
        elif table_field == "custom_hologram_items":
            return f"Part: {r.get('part_id')} | Style: {r.get('kerp_style')}"
    elif parent_doctype == "Vessel Booking Request":
        if table_field == "items":
            style = r.get("four_digit_style") or r.get("kerp_style") or ""
            bulk = r.get("kerp_bulk_no") or ""
            return f"Style: {style} | Bulk#: {bulk}".strip()

    return f"Row: {r.get('name') or ''}"


@frappe.whitelist()
def get_cell_audit_history(so_item_name, fieldname):
    """
    Returns audit history timeline for a specific cell:
    Date/Time | User | Source (UI vs Excel File) | Old Value -> New Value
    """
    if not so_item_name or not fieldname:
        return []

    logs = frappe.db.get_all(
        "Garment Master Audit Log",
        filters={
            "reference_docname": so_item_name,
            "fieldname": fieldname
        },
        fields=[
            "name",
            "timestamp",
            "user",
            "user_full_name",
            "action_type",
            "source_channel",
            "excel_sync_log_ref",
            "old_value",
            "new_value"
        ],
        order_by="timestamp desc",
        limit=50
    )

    return logs
