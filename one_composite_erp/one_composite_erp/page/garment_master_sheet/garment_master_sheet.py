# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import io
import json
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import frappe
from frappe.utils import flt, cint, getdate, date_diff

@frappe.whitelist()
def get_master_sheet_data(filters=None):
    """
    Returns Sales Order Item lines joined with Sales Order metadata,
    computing the pinned grand totals and 21-day warning flags.
    """
    if isinstance(filters, str):
        filters = json.loads(filters)
    filters = filters or {}

    conditions = ["so.docstatus < 2"]
    values = {}

    if filters.get("season"):
        conditions.append("so.custom_season = %(season)s")
        values["season"] = filters["season"]
    if filters.get("factory_unit"):
        conditions.append("so.custom_factory_unit = %(factory_unit)s")
        values["factory_unit"] = filters["factory_unit"]
    if filters.get("account_holder"):
        conditions.append("so.custom_account_holder = %(account_holder)s")
        values["account_holder"] = filters["account_holder"]
    if filters.get("factory_merchandiser"):
        conditions.append("so.custom_factory_merchandiser = %(factory_merchandiser)s")
        values["factory_merchandiser"] = filters["factory_merchandiser"]
    if filters.get("customer_group"):
        conditions.append("so.custom_customer_group_division = %(customer_group)s")
        values["customer_group"] = filters["customer_group"]
    if filters.get("fabric_mill"):
        conditions.append("so_item.custom_fabric_mill = %(fabric_mill)s")
        values["fabric_mill"] = filters["fabric_mill"]
    if filters.get("order_classification"):
        conditions.append("COALESCE(NULLIF(so.custom_order_classification, ''), 'BUYER') = %(order_classification)s")
        values["order_classification"] = filters["order_classification"]

    where_clause = " AND ".join(conditions)

    sql = f"""
        SELECT
            so_item.name as so_item_name,
            so.name as sales_order,
            so.custom_season as season,
            so.custom_factory_unit as factory_unit,
            so.custom_account_holder as account_holder,
            so.custom_customer_group_division as customer_group,
            so.customer as customer,
            COALESCE(NULLIF(so.custom_order_classification, ''), 'BUYER') as order_classification,
            so_item.custom_kerp_bulk_no as bulk_no,
            so_item.custom_hbi_po_no as hbi_po,
            so_item.item_code as item_code,
            COALESCE(so_item.custom_4_digit_style, item.custom_4_digit_product_type) as product_type_4digit,
            COALESCE(so_item.custom_5_digit_style, item.custom_5_digit_style) as style_5digit,
            so_item.qty as confirmed_qty,
            so_item.custom_ex_fty_date as ex_fty_date,
            so_item.custom_fabric_mill as fabric_mill,
            so_item.custom_fabric_source_type as source_type,
            so_item.custom_fabric_1 as fabric_1,
            so_item.custom_fabric_2 as fabric_2,
            so_item.custom_fabric_3 as fabric_3,
            so_item.custom_supplier_pi_no as supplier_pi_no,
            so_item.custom_fabric_etd as fabric_etd,
            so_item.custom_fabric_eta as fabric_eta,
            so_item.custom_embellishment as embellishment,
            so_item.custom_art_code as art_code,
            so_item.rate as rate,
            so_item.custom_scale as scale,
            so.custom_factory_merchandiser as factory_merchandiser,
            COALESCE(so_item.custom_shipped_qty, 0) as shipped_qty,
            COALESCE(so_item.custom_balance_qty, so_item.qty) as balance_qty
        FROM `tabSales Order Item` so_item
        JOIN `tabSales Order` so ON so.name = so_item.parent
        LEFT JOIN `tabItem` item ON item.name = so_item.item_code
        WHERE {where_clause}
        ORDER BY so.transaction_date DESC, so_item.idx ASC
    """

    records = frappe.db.sql(sql, values, as_dict=True)

    total_confirmed = 0
    total_shipped = 0
    total_balance = 0
    total_local = 0
    total_import = 0
    total_buyer_qty = 0
    total_sub_qty = 0
    buyer_lines = 0
    sub_lines = 0

    for r in records:
        confirmed = flt(r.confirmed_qty)
        shipped = flt(r.shipped_qty)
        balance = flt(r.balance_qty)

        total_confirmed += confirmed
        total_shipped += shipped
        total_balance += balance

        mill = (r.fabric_mill or "").strip().upper()
        if mill == "ONE":
            total_local += confirmed
        else:
            total_import += confirmed

        if (r.order_classification or "BUYER").upper() == "SUB":
            total_sub_qty += confirmed
            sub_lines += 1
        else:
            total_buyer_qty += confirmed
            buyer_lines += 1

        # Check soft-red danger conditions:
        # 1. HBI_PO is missing / empty
        # 2. Fabric ETA is within 21 days of EX-FTY
        r["is_warning"] = False
        r["warning_reason"] = ""

        if not r.get("hbi_po"):
            r["is_warning"] = True
            r["warning_reason"] = "HBI PO Missing"

        if r.get("fabric_eta") and r.get("ex_fty_date"):
            days = date_diff(r["ex_fty_date"], r["fabric_eta"])
            if days < 21:
                r["is_warning"] = True
                r["warning_reason"] = f"Fabric ETA within {days} days of EX-FTY (<21 days)"

    return {
        "data": records,
        "summary": {
            "total_confirmed_qty": total_confirmed,
            "total_shipped_qty": total_shipped,
            "total_balance_qty": total_balance,
            "total_local_qty": total_local,
            "total_import_qty": total_import,
            "total_buyer_qty": total_buyer_qty,
            "total_sub_qty": total_sub_qty,
            "buyer_lines": buyer_lines,
            "sub_lines": sub_lines,
            "total_lines": len(records)
        }
    }

@frappe.whitelist()
def get_my_merchandiser_default():
    """
    Resolves the logged-in Factory Merchandiser to the merchandiser label
    used on their assigned Sales Orders (same identity-matching strategy as
    the update_master_sheet_cell RBAC checks). Empty string = no mapping,
    caller falls back to the unfiltered view.
    """
    user = frappe.session.user
    if user in ("Administrator", "Guest"):
        return ""
    if "Factory Merchandiser" not in frappe.get_roles(user):
        return ""

    user_employee_name = frappe.db.get_value("Employee", {"user_id": user}, "employee_name")
    user_employee = frappe.db.get_value("Employee", {"user_id": user}, "name")
    user_full_name = frappe.db.get_value("User", user, "full_name") or user

    # Same identifier strategy as the edit-permission check in update_master_sheet_cell
    user_identifiers = [u.lower() for u in [user, user_employee, user_employee_name, user_full_name] if u]

    from collections import Counter
    assigned = [
        (v or "").strip()
        for v in frappe.get_all("Sales Order", pluck="custom_factory_merchandiser")
        if (v or "").strip()
    ]
    if not assigned:
        return ""

    counts = Counter(assigned)
    best = []
    for val, cnt in counts.items():
        lv = val.lower()
        for uid in user_identifiers:
            if uid in lv or lv in uid:
                best.append((cnt, val))
                break

    if not best:
        return ""
    best.sort(key=lambda x: x[0], reverse=True)
    return best[0][1]


@frappe.whitelist()
def update_master_sheet_cell(so_item_name, fieldname, value):
    """
    Inline cell editing API strictly utilizing Frappe ORM per AGENT.md.
    Updates the child row, triggers parent validate hooks, and returns recalculated row data.
    Enforces Prompt 9 RBAC checks and writes to Garment Master Audit Log.
    """
    if not so_item_name or not fieldname:
        frappe.throw("Invalid cell update arguments.")

    # Find parent Sales Order
    parent = frappe.db.get_value("Sales Order Item", so_item_name, "parent")
    if not parent:
        frappe.throw(f"Sales Order Item {so_item_name} not found.")

    doc = frappe.get_doc("Sales Order", parent)
    target_row = None
    for row in doc.items:
        if row.name == so_item_name:
            target_row = row
            break

    if not target_row:
        frappe.throw("Target row not found on Sales Order.")

    # RBAC verification for Factory Merchandisers
    user = frappe.session.user if hasattr(frappe, "session") else None
    if user and user not in ("Administrator", "Guest"):
        roles = frappe.get_roles(user)
        is_manager = any(r in roles for r in ["Administrator", "System Manager", "Garment Merchandising Manager", "Commercial GM"])
        if not is_manager and "Factory Merchandiser" in roles:
            from one_composite_erp.one_composite_erp.utils.audit_logger import log_audit_entry

            if fieldname in ["rate", "amount"]:
                log_audit_entry(
                    action_type="UNAUTHORIZED_ATTEMPT",
                    reference_doctype="Sales Order Item",
                    reference_docname=so_item_name,
                    fieldname=fieldname,
                    old_value=getattr(target_row, fieldname, None),
                    new_value=value,
                    row_identifier=f"Style: {target_row.item_code} | Bulk#: {target_row.custom_kerp_bulk_no}",
                    source_channel="Master Grid Inline Edit"
                )
                frappe.throw(
                    frappe._("Factory Merchandisers are not permitted to change FOB price rates."),
                    exc=frappe.PermissionError
                )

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
                        reference_doctype="Sales Order Item",
                        reference_docname=so_item_name,
                        fieldname=fieldname,
                        old_value=getattr(target_row, fieldname, None),
                        new_value=value,
                        row_identifier=f"Style: {target_row.item_code} | Merchandiser: {assigned_mercd}",
                        source_channel="Master Grid Inline Edit"
                    )
                    frappe.throw(
                        frappe._("You are only permitted to update rows assigned to your merchandiser account ({0}).").format(assigned_mercd),
                        exc=frappe.PermissionError
                    )

    # Cast values appropriately
    if fieldname in ["qty", "custom_shipped_qty", "rate"]:
        value = flt(value)
    elif fieldname in ["custom_ex_fty_date", "custom_fabric_etd", "custom_fabric_eta"]:
        if value:
            value = getdate(value)
        else:
            value = None

    frappe.flags.source_channel = "Master Grid Inline Edit"
    frappe.flags.master_grid_edit = True
    try:
        setattr(target_row, fieldname, value)
        doc.save(ignore_permissions=True)
        frappe.db.commit()
    finally:
        frappe.flags.source_channel = None
        frappe.flags.master_grid_edit = False

    return {
        "status": "success",
        "so_item_name": so_item_name,
        "balance_qty": target_row.custom_balance_qty,
        "source_type": target_row.custom_fabric_source_type,
        "total_confirmed_qty": doc.custom_total_confirmed_qty,
        "total_shipped_qty": doc.custom_total_shipped_qty,
        "total_balance_qty": doc.custom_total_balance_qty
    }


@frappe.whitelist()
def get_cell_audit_history(so_item_name, fieldname):
    """
    Returns cell audit history timeline modal data.
    """
    from one_composite_erp.one_composite_erp.utils.audit_logger import get_cell_audit_history as _get_history
    return _get_history(so_item_name, fieldname)


@frappe.whitelist()
def export_master_sheet_excel(filters=None):
    """
    Exports active ERP database records into the exact multi-header Merchandising Master Sheet format.
    Matches the signature columns: Season, Cust group, Confirmed qty, EX-FTY, Fabric#1, etc.
    """
    result = get_master_sheet_data(filters)
    records = result.get("data", [])
    summary = result.get("summary", {})

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "KA"

    # Styles
    font_grand = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    font_header = Font(name="Arial", size=9, bold=True, color="FFFFFF")
    font_regular = Font(name="Arial", size=9)
    font_warning = Font(name="Arial", size=9, color="990000", bold=True)

    fill_grand = PatternFill(start_color="B91C1C", end_color="B91C1C", fill_type="solid")
    fill_header = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    fill_warning = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")

    border_thin = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    # Row 1: Grand Summary Header
    ws.cell(row=1, column=1, value=f"GRAND TOTAL CONFIRMED: {summary.get('total_confirmed_qty', 0):,} PCS | SHIPPED: {summary.get('total_shipped_qty', 0):,} PCS | BALANCE: {summary.get('total_balance_qty', 0):,} PCS | LOCAL (ONE): {summary.get('total_local_qty', 0):,} | IMPORT: {summary.get('total_import_qty', 0):,}").font = font_grand
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=26)
    for c in range(1, 27):
        cell = ws.cell(row=1, column=c)
        cell.fill = fill_grand
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 24

    # Row 2: Header Columns
    headers = [
        "Season", "Factory", "Account", "Cust group", "Customer", "Bulk#",
        "HBI_PO", "Product Type", "5 Digit Style", "Confirmed qty", "EX-FTY",
        "Fabric Mill", "Source", "Fabric#1", "Fabric#2", "Fabric#3", "PI #",
        "Fabric ETD", "Fabric ETA", "Embellishment", "Art Code", "Final Price",
        "Scale", "Merchandiser", "Shipped", "Balance"
    ]

    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=2, column=col_idx, value=h)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border_thin
    ws.row_dimensions[2].height = 22

    # Data Rows
    for row_idx, r in enumerate(records, start=3):
        is_warn = r.get("is_warning", False)
        row_vals = [
            r.get("season") or "",
            r.get("factory_unit") or "",
            r.get("account_holder") or "",
            r.get("customer_group") or "",
            r.get("customer") or "",
            r.get("bulk_no") or "",
            r.get("hbi_po") or "",
            r.get("product_type_4digit") or "",
            r.get("style_5digit") or "",
            r.get("confirmed_qty") or 0,
            str(r.get("ex_fty_date") or ""),
            r.get("fabric_mill") or "",
            r.get("source_type") or "",
            r.get("fabric_1") or "",
            r.get("fabric_2") or "",
            r.get("fabric_3") or "",
            r.get("supplier_pi_no") or "",
            str(r.get("fabric_etd") or ""),
            str(r.get("fabric_eta") or ""),
            r.get("embellishment") or "",
            r.get("art_code") or "",
            flt(r.get("rate")),
            r.get("scale") or "",
            r.get("factory_merchandiser") or "",
            r.get("shipped_qty") or 0,
            r.get("balance_qty") or 0,
        ]

        for col_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = font_warning if is_warn else font_regular
            if is_warn:
                cell.fill = fill_warning
            cell.border = border_thin
            if isinstance(val, (int, float)) and col_idx in [10, 22, 25, 26]:
                cell.alignment = Alignment(horizontal="right")

    for col in ws.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 12)

    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)

    frappe.response['filename'] = f"Master_Sheet_{frappe.utils.today()}.xlsx"
    frappe.response['filecontent'] = bio.getvalue()
    frappe.response['type'] = 'binary'
