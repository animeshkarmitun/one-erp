# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import getdate

def execute(filters=None):
    filters = filters or {}
    columns = get_columns()
    data = get_data(filters)
    return columns, data


def get_columns():
    return [
        {
            "label": "Timestamp",
            "fieldname": "timestamp",
            "fieldtype": "Datetime",
            "width": 150
        },
        {
            "label": "User",
            "fieldname": "user",
            "fieldtype": "Link",
            "options": "User",
            "width": 120
        },
        {
            "label": "User Name",
            "fieldname": "user_full_name",
            "fieldtype": "Data",
            "width": 140
        },
        {
            "label": "Action",
            "fieldname": "action_type",
            "fieldtype": "Data",
            "width": 120
        },
        {
            "label": "Source Channel",
            "fieldname": "source_channel",
            "fieldtype": "Data",
            "width": 160
        },
        {
            "label": "Sync Log Ref",
            "fieldname": "excel_sync_log_ref",
            "fieldtype": "Link",
            "options": "Garment Excel Sync Log",
            "width": 130
        },
        {
            "label": "DocType",
            "fieldname": "reference_doctype",
            "fieldtype": "Data",
            "width": 130
        },
        {
            "label": "DocName",
            "fieldname": "reference_docname",
            "fieldtype": "Data",
            "width": 140
        },
        {
            "label": "Style / Bulk#",
            "fieldname": "row_identifier",
            "fieldtype": "Data",
            "width": 200
        },
        {
            "label": "Field",
            "fieldname": "fieldname",
            "fieldtype": "Data",
            "width": 130
        },
        {
            "label": "Old Value",
            "fieldname": "old_value",
            "fieldtype": "Text",
            "width": 180
        },
        {
            "label": "New Value",
            "fieldname": "new_value",
            "fieldtype": "Text",
            "width": 180
        },
        {
            "label": "IP Address",
            "fieldname": "ip_address",
            "fieldtype": "Data",
            "width": 110
        }
    ]


def get_data(filters):
    conditions = []
    values = {}

    if filters.get("from_date"):
        conditions.append("timestamp >= %(from_date)s")
        values["from_date"] = f"{filters['from_date']} 00:00:00"

    if filters.get("to_date"):
        conditions.append("timestamp <= %(to_date)s")
        values["to_date"] = f"{filters['to_date']} 23:59:59"

    if filters.get("user"):
        conditions.append("user = %(user)s")
        values["user"] = filters["user"]

    if filters.get("action_type"):
        conditions.append("action_type = %(action_type)s")
        values["action_type"] = filters["action_type"]

    if filters.get("source_channel"):
        conditions.append("source_channel = %(source_channel)s")
        values["source_channel"] = filters["source_channel"]

    if filters.get("row_identifier"):
        conditions.append("row_identifier LIKE %(row_identifier)s")
        values["row_identifier"] = f"%{filters['row_identifier']}%"

    if filters.get("fieldname"):
        conditions.append("fieldname = %(fieldname)s")
        values["fieldname"] = filters["fieldname"]

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT
            timestamp,
            user,
            user_full_name,
            action_type,
            source_channel,
            excel_sync_log_ref,
            reference_doctype,
            reference_docname,
            row_identifier,
            fieldname,
            old_value,
            new_value,
            ip_address
        FROM `tabGarment Master Audit Log`
        {where_clause}
        ORDER BY timestamp DESC
        LIMIT 1000
    """

    return frappe.db.sql(query, values, as_dict=True)
