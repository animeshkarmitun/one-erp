# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

from collections import defaultdict
import frappe
from frappe.utils import flt, cint, getdate, formatdate

def execute(filters=None):
    filters = filters or {}
    columns = get_columns(filters)
    data, summary, chart, message = get_data(filters, columns)
    return columns, data, message, chart, summary

def get_columns(filters):
    cols = [
        {"label": "SL", "fieldname": "sl", "fieldtype": "Int", "width": 50},
        {"label": "STYLE", "fieldname": "style", "fieldtype": "Data", "width": 90},
        {"label": "MR", "fieldname": "merchandiser", "fieldtype": "Data", "width": 110},
        {"label": "U", "fieldname": "factory_unit", "fieldtype": "Data", "width": 80},
        {"label": "Description", "fieldname": "description", "fieldtype": "Data", "width": 140},
        {"label": "FAB: MILL", "fieldname": "fabric_mill", "fieldtype": "Data", "width": 90},
        {"label": "Fabrication", "fieldname": "fabrication", "fieldtype": "Data", "width": 160}
    ]

    # Dynamically find distinct cutoff dates in the database
    cutoff_dates = get_distinct_cutoff_dates(filters)
    for dt in cutoff_dates:
        col_label = formatdate(dt, "dd/MM/yy")
        col_name = f"col_{dt.strftime('%Y%m%d')}"
        cols.append({
            "label": col_label,
            "fieldname": col_name,
            "fieldtype": "Int",
            "width": 100
        })

    cols.append({"label": "TBA", "fieldname": "tba", "fieldtype": "Int", "width": 90})
    cols.append({"label": "G. T.", "fieldname": "grand_total", "fieldtype": "Int", "width": 110})
    return cols

def get_distinct_cutoff_dates(filters):
    conditions = ["so.docstatus < 2", "co.cutoff_date IS NOT NULL", "co.is_tba = 0"]
    values = {}
    if filters.get("season"):
        conditions.append("so.custom_season = %(season)s")
        values["season"] = filters["season"]
    if filters.get("from_date"):
        conditions.append("co.cutoff_date >= %(from_date)s")
        values["from_date"] = filters["from_date"]
    if filters.get("to_date"):
        conditions.append("co.cutoff_date <= %(to_date)s")
        values["to_date"] = filters["to_date"]

    where_clause = " AND ".join(conditions)
    sql = f"""
        SELECT DISTINCT co.cutoff_date
        FROM `tabGarment Weekly Cutoff Allocation` co
        JOIN `tabSales Order` so ON so.name = co.parent
        WHERE {where_clause}
        ORDER BY co.cutoff_date ASC
    """
    rows = frappe.db.sql(sql, values, as_dict=True)
    return [getdate(r.cutoff_date) for r in rows]

def get_data(filters, columns):
    conditions = ["so.docstatus < 2"]
    values = {}
    if filters.get("season"):
        conditions.append("so.custom_season = %(season)s")
        values["season"] = filters["season"]
    if filters.get("customer_group"):
        conditions.append("so.custom_customer_group_division = %(customer_group)s")
        values["customer_group"] = filters["customer_group"]

    where_clause = " AND ".join(conditions)

    sql = f"""
        SELECT
            so.name as so_name,
            so.custom_season as season,
            so.custom_factory_merchandiser as merchandiser,
            so.custom_factory_unit as factory_unit,
            so_item.item_code as item_code,
            COALESCE(so_item.custom_4_digit_style, item.custom_4_digit_product_type) as style,
            item.custom_garment_product_type as description,
            item.custom_is_garment_dye as is_gdye,
            so_item.custom_fabric_mill as fabric_mill,
            COALESCE(fm.fabrication_description, so_item.custom_fabric_1) as fabrication,
            co.cutoff_date as cutoff_date,
            co.is_tba as is_tba,
            COALESCE(co.allocated_qty, so_item.qty) as qty
        FROM `tabSales Order Item` so_item
        JOIN `tabSales Order` so ON so.name = so_item.parent
        LEFT JOIN `tabItem` item ON item.name = so_item.item_code
        LEFT JOIN `tabFabric Master` fm ON fm.name = so_item.custom_fabric_1
        LEFT JOIN `tabGarment Weekly Cutoff Allocation` co ON co.parent = so.name AND (co.style_code = so_item.custom_4_digit_style OR co.so_item_row = so_item.name)
        WHERE {where_clause}
    """

    records = frappe.db.sql(sql, values, as_dict=True)

    # Group records by (style, merchandiser, factory_unit, description, fabric_mill, fabrication)
    grouped = {}
    date_col_map = {}
    for col in columns:
        if col["fieldname"].startswith("col_"):
            date_col_map[col["fieldname"].replace("col_", "")] = col["fieldname"]

    for r in records:
        style = r.style or r.item_code or "TBD"
        key = (
            style,
            r.merchandiser or "Unassigned",
            r.factory_unit or "",
            r.description or "",
            r.fabric_mill or "",
            r.fabrication or "",
            r.is_gdye or 0
        )
        if key not in grouped:
            grouped[key] = {
                "style": style,
                "merchandiser": r.merchandiser or "Unassigned",
                "factory_unit": r.factory_unit or "",
                "description": r.description or "",
                "fabric_mill": r.fabric_mill or "",
                "fabrication": r.fabrication or "",
                "is_gdye": r.is_gdye or 0,
                "tba": 0,
                "grand_total": 0
            }
            for fn in date_col_map.values():
                grouped[key][fn] = 0

        qty = cint(r.qty)
        if r.is_tba or not r.cutoff_date:
            grouped[key]["tba"] += qty
        else:
            d_str = getdate(r.cutoff_date).strftime("%Y%m%d")
            fn = date_col_map.get(d_str)
            if fn:
                grouped[key][fn] += qty
            else:
                grouped[key]["tba"] += qty

        grouped[key]["grand_total"] += qty

    data = []
    sl = 1
    total_qty = 0
    local_qty = 0
    import_qty = 0
    styles_count = len(grouped)
    local_styles = set()
    import_styles = set()

    prod_type_map = defaultdict(lambda: {"styles": set(), "qty": 0})
    merchandiser_map = defaultdict(lambda: {"local_styles": set(), "local_qty": 0, "import_styles": set(), "import_qty": 0})
    gdye_styles = []

    for key, row in sorted(grouped.items(), key=lambda x: x[0][0]):
        row["sl"] = sl
        sl += 1
        data.append(row)

        q = row["grand_total"]
        total_qty += q
        mill = (row["fabric_mill"] or "").strip().upper()
        if mill == "ONE":
            local_qty += q
            local_styles.add(row["style"])
            merchandiser_map[row["merchandiser"]]["local_styles"].add(row["style"])
            merchandiser_map[row["merchandiser"]]["local_qty"] += q
        else:
            import_qty += q
            import_styles.add(row["style"])
            merchandiser_map[row["merchandiser"]]["import_styles"].add(row["style"])
            merchandiser_map[row["merchandiser"]]["import_qty"] += q

        ptype = row["description"] or "OTHER"
        prod_type_map[ptype]["styles"].add(row["style"])
        prod_type_map[ptype]["qty"] += q

        if row.get("is_gdye"):
            gdye_styles.append({"style": row["style"], "qty": q})

    # Build the 4 Executive Summary Blocks in HTML
    block_a_html = f"""
    <div style="margin-top: 20px; font-family: sans-serif;">
        <h5 style="color: #1e293b; font-weight: 700; border-bottom: 2px solid #cbd5e1; padding-bottom: 4px;">Block A: Fabrication & Source Breakdown</h5>
        <table class="table table-bordered table-sm" style="width: 50%; font-size: 0.85rem;">
            <thead class="thead-light"><tr><th>Source</th><th>Style Count</th><th style="text-align: right;">Total Qty (Pcs)</th><th style="text-align: right;">% Share</th></tr></thead>
            <tbody>
                <tr><td><strong>Local (ONE Composite)</strong></td><td>{len(local_styles)}</td><td style="text-align: right;">{local_qty:,}</td><td style="text-align: right;">{(local_qty/total_qty*100 if total_qty else 0):.1f}%</td></tr>
                <tr><td><strong>Import (FAFA / UDT)</strong></td><td>{len(import_styles)}</td><td style="text-align: right;">{import_qty:,}</td><td style="text-align: right;">{(import_qty/total_qty*100 if total_qty else 0):.1f}%</td></tr>
                <tr class="font-weight-bold" style="background: #f1f5f9;"><td>Total</td><td>{styles_count}</td><td style="text-align: right;">{total_qty:,}</td><td style="text-align: right;">100.0%</td></tr>
            </tbody>
        </table>
    </div>
    """

    # Block B: Product Type
    b_rows = "".join([f"<tr><td>{pt}</td><td>{len(vals['styles'])}</td><td style='text-align: right;'>{vals['qty']:,}</td></tr>" for pt, vals in sorted(prod_type_map.items())])
    block_b_html = f"""
    <div style="margin-top: 15px;">
        <h5 style="color: #1e293b; font-weight: 700; border-bottom: 2px solid #cbd5e1; padding-bottom: 4px;">Block B: Product Type Breakdown</h5>
        <table class="table table-bordered table-sm" style="width: 50%; font-size: 0.85rem;">
            <thead class="thead-light"><tr><th>Product Type</th><th>Style Count</th><th style="text-align: right;">Total Qty (Pcs)</th></tr></thead>
            <tbody>{b_rows}</tbody>
        </table>
    </div>
    """

    # Block C: Merchandiser Workload
    c_rows = "".join([f"<tr><td>{m}</td><td>{len(v['local_styles'])}</td><td style='text-align:right;'>{v['local_qty']:,}</td><td>{len(v['import_styles'])}</td><td style='text-align:right;'>{v['import_qty']:,}</td><td style='text-align:right; font-weight:bold;'>{(v['local_qty']+v['import_qty']):,}</td></tr>" for m, v in sorted(merchandiser_map.items())])
    block_c_html = f"""
    <div style="margin-top: 15px;">
        <h5 style="color: #1e293b; font-weight: 700; border-bottom: 2px solid #cbd5e1; padding-bottom: 4px;">Block C: Merchandiser Wise Local vs. Import Fabric Order Summary</h5>
        <table class="table table-bordered table-sm" style="width: 70%; font-size: 0.85rem;">
            <thead class="thead-light"><tr><th>Merchandiser</th><th>Local Styles</th><th style="text-align: right;">Local Qty</th><th>Import Styles</th><th style="text-align: right;">Import Qty</th><th style="text-align: right;">Total Qty</th></tr></thead>
            <tbody>{c_rows}</tbody>
        </table>
    </div>
    """

    # Block D: Garment Dye Styles
    d_rows = "".join([f"<tr><td>{g['style']}</td><td style='text-align: right;'>{g['qty']:,}</td></tr>" for g in gdye_styles]) or "<tr><td colspan='2'>No Garment Dye styles scheduled</td></tr>"
    block_d_html = f"""
    <div style="margin-top: 15px; margin-bottom: 25px;">
        <h5 style="color: #1e293b; font-weight: 700; border-bottom: 2px solid #cbd5e1; padding-bottom: 4px;">Block D: Garment Dye (G/DYE) Special Styles Tracker</h5>
        <table class="table table-bordered table-sm" style="width: 40%; font-size: 0.85rem;">
            <thead class="thead-light"><tr><th>Style</th><th style="text-align: right;">Total Qty (Pcs)</th></tr></thead>
            <tbody>{d_rows}</tbody>
        </table>
    </div>
    """

    message = block_a_html + block_b_html + block_c_html + block_d_html

    report_summary = [
        {"label": "Total Styles", "value": styles_count, "datatype": "Int"},
        {"label": "Total Quantity", "value": total_qty, "datatype": "Int"},
        {"label": "Local Fabric Qty", "value": local_qty, "datatype": "Int"},
        {"label": "Import Fabric Qty", "value": import_qty, "datatype": "Int"}
    ]

    return data, report_summary, None, message
