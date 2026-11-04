# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import re
import openpyxl
import frappe
from frappe.utils import flt, cint

@frappe.whitelist()
def import_knt_list(file_path):
    """
    Imports or updates 385+ fabric specifications from the 'KNT list' tab of the
    Merchandising Master Sheet workbook into the Fabric Master DocType.
    Strictly uses Frappe ORM (frappe.get_doc / frappe.new_doc) per AGENT.md.
    """
    if not file_path:
        frappe.throw("Please provide a valid file_path to the Excel workbook.")

    wb = openpyxl.load_workbook(file_path, data_only=True)
    sheet_name = None
    for name in wb.sheetnames:
        if "KNT" in name.upper() or "FABRIC" in name.upper():
            sheet_name = name
            break

    if not sheet_name:
        sheet_name = wb.sheetnames[0]

    sheet = wb[sheet_name]
    
    # Identify headers in top 5 rows
    header_row_idx = 1
    headers = {}
    for r in range(1, 6):
        row_vals = [str(cell.value or "").strip().lower() for cell in sheet[r]]
        if any("fabric" in v or "code" in v or "knt" in v for v in row_vals):
            header_row_idx = r
            for c_idx, val in enumerate(row_vals):
                if val:
                    headers[val] = c_idx + 1
            break

    count_created = 0
    count_updated = 0

    gsm_regex = re.compile(r'(\d{2,3})\s*(?:GSM|G/M2|G)', re.IGNORECASE)

    for row_idx in range(header_row_idx + 1, sheet.max_row + 1):
        # Read fabric code
        code_cell = sheet.cell(row=row_idx, column=headers.get("fabric code", headers.get("code", 1))).value
        if not code_cell:
            continue
        fabric_code = str(code_cell).strip().upper()
        if not fabric_code or fabric_code in ["TOTAL", "SUBTOTAL", "SL"]:
            continue

        desc = ""
        for k in ["fabrication description", "fabrication", "description", "fabric description"]:
            if k in headers:
                desc = str(sheet.cell(row=row_idx, column=headers[k]).value or "").strip()
                break

        comp = ""
        for k in ["composition", "fiber content", "content"]:
            if k in headers:
                comp = str(sheet.cell(row=row_idx, column=headers[k]).value or "").strip()
                break

        # Category detection
        category = "Knit"
        if fabric_code.startswith("FLC"):
            category = "Fleece"
        elif fabric_code.startswith("RIB"):
            category = "Rib"
        elif fabric_code.startswith("WVN"):
            category = "Woven"
        elif fabric_code.startswith("BRN"):
            category = "Burnout"

        # GSM extraction
        gsm = 0
        if "gsm" in headers:
            gsm = cint(sheet.cell(row=row_idx, column=headers["gsm"]).value or 0)
        if not gsm and desc:
            match = gsm_regex.search(desc)
            if match:
                gsm = cint(match.group(1))

        # Old code replacement check
        old_code = ""
        for k in ["old code", "old fabric code", "replaced code"]:
            if k in headers:
                old_code = str(sheet.cell(row=row_idx, column=headers[k]).value or "").strip()
                break

        # Mill finish diameters
        mill_specs = []
        for mill in ["FAFA", "MARBTEX", "UDT", "KCTEX", "ONE"]:
            for k in headers:
                if mill.lower() in k and "dia" in k:
                    val = sheet.cell(row=row_idx, column=headers[k]).value
                    if val:
                        mill_specs.append({
                            "mill_supplier": mill if mill != "ONE" else "One Composite Mills Ltd.",
                            "finish_dia": str(val).strip()
                        })

        # ORM Upsert per AGENT.md
        if frappe.db.exists("Fabric Master", fabric_code):
            doc = frappe.get_doc("Fabric Master", fabric_code)
            is_new = False
        else:
            doc = frappe.new_doc("Fabric Master")
            doc.fabric_code = fabric_code
            is_new = True

        doc.fabric_category = category
        if desc:
            doc.fabrication_description = desc
        if comp:
            doc.composition = comp
        if gsm:
            doc.gsm = gsm
        if old_code:
            doc.old_fabric_code = old_code

        # Populate mill diameters if provided
        if mill_specs:
            doc.set("mill_diameter_specs", [])
            for spec in mill_specs:
                doc.append("mill_diameter_specs", spec)

        doc.save(ignore_permissions=True)
        if is_new:
            count_created += 1
        else:
            count_updated += 1

    frappe.db.commit()
    return {
        "status": "success",
        "created": count_created,
        "updated": count_updated,
        "total": count_created + count_updated
    }
