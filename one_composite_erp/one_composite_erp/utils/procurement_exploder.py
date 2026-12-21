"""
Prompt 13: 1-Click "Sync & Explode from Master Sheet" engine.

Turns active Master Sheet rows (Sales Order Items, seasons KA / SP25 /
SP27) into Head Office Purchase Requisitions (Material Requests) and —
when Head Office Excel data already carries a Supplier PI # + mill —
groups lines into Purchase Orders, pre-populating ETD / ETA / pipeline
stage. Fully idempotent: re-running updates quantities in place instead
of duplicating documents.
"""
import math

import frappe
from frappe.utils import cint, flt, getdate, nowdate

from one_composite_erp.one_composite_erp.utils.mill_registry import (
    get_fabric_gsm,
    get_finish_dia_for_mill,
    resolve_supplier_for_mill,
)

# Default fabric consumption norms by garment type (Kg per dozen)
CONSUMPTION_NORMS = {
    "tee": 2.2,
    "polo": 2.8,
    "sweatshirt": 5.4,
    "hoody": 5.4,
    "bodysuit": 1.1,
    "rib": 0.45,
}
DEFAULT_CONSUMPTION = 2.2  # Tee norm

FABRIC_SLOTS = ["Fabric #1 (Body)", "Fabric #2 (Rib/Contrast)", "Fabric #3 (Trim Fabric)"]

# Master Sheet fabric placeholders that must be skipped
SKIP_FABRIC_VALUES = {"", "NONE", "-", "N/A", "NA"}


def _clean_fabric(value):
    return (value or "").strip().upper()


def _is_skip_fabric(value):
    return _clean_fabric(value) in SKIP_FABRIC_VALUES


def get_consumption_norm(fabric_code=None, fabric_slot=None, product_type=None):
    """
    Default consumption norms by garment type / fabric slot:
    Tee=2.2, Polo=2.8, Sweatshirt/Hoody=5.4, Bodysuit=1.1, Rib=0.45 Kg/Dz.
    The exploded line keeps the value editable on the PR/PO row.
    """
    fabric_code = (fabric_code or "").upper()
    product_type = (product_type or "").upper()
    slot = fabric_slot or ""

    if "Rib" in slot or fabric_code.startswith("RIB"):
        return CONSUMPTION_NORMS["rib"]

    fabric_category = frappe.db.get_value("Fabric Master", fabric_code, "fabric_category") if fabric_code else None
    if (fabric_category or "").lower() in ("fleece",) or fabric_code.startswith("FLC"):
        return CONSUMPTION_NORMS["sweatshirt"]

    for token, norm in [
        ("TEE", "tee"), ("T-SHIRT", "tee"), ("TSHIRT", "tee"),
        ("POLO", "polo"), ("SWEAT", "sweatshirt"), ("HOOD", "hoody"),
        ("FLEECE", "sweatshirt"), ("BODY", "bodysuit"),
    ]:
        if token in product_type:
            return CONSUMPTION_NORMS[norm]

    return DEFAULT_CONSUMPTION


def compute_required_kg(garment_qty_pcs, consumption_kg_per_dz, wastage_pct=5.0):
    """
    required_kg = ceil((qty_pcs / 12) * consumption_kg_per_dz * (1 + wastage%))
    Includes 5% process wastage per the sourcing norm.

    The value is rounded to 6 decimal places before ceil so IEEE-754
    noise (e.g. 231.00000000000003) never inflates the requirement by 1 Kg.
    """
    dozens = flt(garment_qty_pcs) / 12.0
    wastage = 1.0 + (flt(wastage_pct) / 100.0)
    return math.ceil(round(dozens * flt(consumption_kg_per_dz) * wastage, 6))


def _get_fabric_uom():
    return "Kg" if frappe.db.exists("UOM", "Kg") else "Nos"


def _get_default_warehouse(company=None):
    """ERPNext requires a warehouse on stock item MR rows."""
    filters = {"is_group": 0, "disabled": 0}
    company = company or frappe.defaults.get_global_default("company")
    if company:
        filters["company"] = company
    return frappe.db.get_value("Warehouse", filters, "name")


def _clamp_schedule_date(date_value, reference=None):
    """
    ERPNext: 'Reqd by Date cannot be before Transaction Date'. In-flight
    seasons (SP25) carry Excel ETD/ETA dates that are already in the past —
    clamp those to the transaction date (need it ASAP).
    """
    base = getdate(reference or nowdate())
    if not date_value:
        return base
    d = getdate(date_value)
    return d if d >= base else base


def _ensure_fabric_item(fabric_code):
    """Fabric Master codes must exist as stock Items (Kg) for PR/PO lines."""
    if frappe.db.exists("Item", fabric_code):
        return fabric_code

    fabric = frappe.db.get_value(
        "Fabric Master",
        fabric_code,
        ["fabrication_description", "gsm", "fabric_category"],
        as_dict=True,
    )
    item = frappe.new_doc("Item")
    item.item_code = fabric_code
    item.item_name = fabric_code
    item.item_group = frappe.db.get_value("Item Group", {"is_group": 0}, "name") or "All Item Groups"
    item.stock_uom = _get_fabric_uom()
    item.is_stock_item = 1
    item.description = (fabric.fabrication_description if fabric else None) or fabric_code
    item.insert(ignore_permissions=True)
    return item.item_code


def _resolve_merchandiser_employee(merchandiser_name):
    """SO.custom_factory_merchandiser (Data, e.g. 'Mr. Razzak') -> Employee name."""
    if not merchandiser_name:
        return None
    employee = frappe.db.get_value(
        "Employee", {"employee_name": merchandiser_name.strip()}, "name"
    )
    if not employee:
        employee = frappe.db.get_value(
            "Employee", {"user_id": merchandiser_name.strip()}, "name"
        )
    return employee


def _get_item_rate(item_code, supplier):
    """Pull the Supplier Price Book rate (Item Price) when available."""
    if not item_code:
        return 0
    rate = frappe.db.get_value(
        "Item Price",
        {"item_code": item_code, "supplier": supplier, "buying": 1},
        "price_list_rate",
    )
    return flt(rate)


def _fetch_master_sheet_rows(season=None, mill=None, customer=None):
    """Read active Master Sheet rows (Sales Order Items) with SO context."""
    so_item = frappe.qb.DocType("Sales Order Item")
    so = frappe.qb.DocType("Sales Order")

    item_fields = (
        so_item.name, so_item.parent, so_item.item_code, so_item.qty,
        so_item.custom_fabric_1, so_item.custom_fabric_2, so_item.custom_fabric_3,
        so_item.custom_fabric_mill, so_item.custom_supplier_pi_no,
        so_item.custom_fabric_etd, so_item.custom_fabric_eta,
        so_item.custom_kerp_bulk_no, so_item.custom_hbi_po_no,
        so_item.custom_4_digit_style, so_item.custom_5_digit_style,
        so_item.custom_ex_fty_date,
    )

    query = (
        frappe.qb.from_(so_item)
        .inner_join(so)
        .on(so.name == so_item.parent)
        .select(*item_fields)
        .select(
            so.customer.as_("so_customer"),
            so.custom_season.as_("so_season"),
            so.company.as_("so_company"),
            so.custom_factory_merchandiser.as_("so_merchandiser"),
        )
        .where(so.docstatus < 2)
    )

    if season:
        query = query.where(so.custom_season == season)
    if customer:
        query = query.where(so.customer == customer)
    if mill:
        query = query.where(so_item.custom_fabric_mill == mill)

    return query.run(as_dict=True) or []


def _explode_row_lines(row):
    """
    Expand one Master Sheet row into fabric lines (fabric #1/#2/#3),
    skipping 'NONE' / '-' placeholders, with norms & mill dia lookup.
    """
    lines = []
    fabric_mill = (row.custom_fabric_mill or "").strip()

    product_type = row.custom_4_digit_style or ""
    fabric_pairs = [
        (row.custom_fabric_1, FABRIC_SLOTS[0]),
        (row.custom_fabric_2, FABRIC_SLOTS[1]),
        (row.custom_fabric_3, FABRIC_SLOTS[2]),
    ]

    for fabric_value, slot in fabric_pairs:
        if _is_skip_fabric(fabric_value):
            continue
        fabric_code = _clean_fabric(fabric_value)
        if not frappe.db.exists("Fabric Master", fabric_code):
            continue

        consumption = get_consumption_norm(
            fabric_code=fabric_code,
            fabric_slot=slot,
            product_type=product_type,
        )
        lines.append({
            "so_item_name": row.name,
            "fabric_code": fabric_code,
            "fabric_slot": slot,
            "mill": fabric_mill,
            "pi_no": (row.custom_supplier_pi_no or "").strip(),
            "etd": row.custom_fabric_etd,
            "eta": row.custom_fabric_eta,
            "qty_pcs": cint(row.qty),
            "bulk_no": row.custom_kerp_bulk_no,
            "hbi_po": row.custom_hbi_po_no,
            "style_code": row.custom_5_digit_style or row.custom_4_digit_style,
            "ex_fty": row.custom_ex_fty_date,
            "consumption": consumption,
            "required_kg": compute_required_kg(row.qty, consumption),
            "finish_dia": get_finish_dia_for_mill(fabric_code, fabric_mill),
            "gsm": get_fabric_gsm(fabric_code),
        })
    return lines


def _find_mr_for_so(so_name):
    """Idempotency: the draft MR holding lines linked to this Sales Order."""
    so_item_names = frappe.get_all(
        "Sales Order Item", filters={"parent": so_name}, pluck="name"
    )
    if not so_item_names:
        return None
    parents = frappe.get_all(
        "Material Request Item",
        filters={"custom_sales_order_item": ["in", so_item_names]},
        pluck="parent",
    )
    for mr_name in parents:
        if frappe.db.get_value("Material Request", mr_name, "docstatus") == 0:
            return mr_name
    return None


def _upsert_mr_line(mr, line):
    """Append or update (idempotent) a fabric line on the Sales Order's MR."""
    for row in mr.get("items", []):
        if (
            row.custom_sales_order_item == line["so_item_name"]
            and (row.custom_fabric_code or "").upper() == line["fabric_code"]
        ):
            row.qty = flt(line["required_kg"])
            row.custom_garment_qty_pcs = line["qty_pcs"]
            row.custom_ex_fty_date = line["ex_fty"]
            row.custom_finish_dia = line["finish_dia"]
            row.custom_gsm = line["gsm"]
            row.custom_consumption_kg_per_dz = line["consumption"]
            return False  # updated existing line

    mr.append("items", {
        "item_code": _ensure_fabric_item(line["fabric_code"]),
        "qty": flt(line["required_kg"]),
        "uom": _get_fabric_uom(),
        "warehouse": _get_default_warehouse(getattr(mr, "company", None)),
        "schedule_date": _clamp_schedule_date(line["ex_fty"], getattr(mr, "transaction_date", None)),
        "custom_sales_order_item": line["so_item_name"],
        "custom_kerp_bulk_no": line["bulk_no"],
        "custom_hbi_po_no": line["hbi_po"],
        "custom_style_code": line["style_code"],
        "custom_garment_qty_pcs": line["qty_pcs"],
        "custom_ex_fty_date": line["ex_fty"],
        "custom_fabric_code": line["fabric_code"],
        "custom_fabric_slot": line["fabric_slot"],
        "custom_finish_dia": line["finish_dia"],
        "custom_gsm": line["gsm"],
        "custom_consumption_kg_per_dz": line["consumption"],
    })
    return True  # new line


def _create_mr_for_so(row, line):
    """Create the Head Office Purchase Requisition for a Sales Order."""
    mr = frappe.new_doc("Material Request")
    mr.material_request_type = "Purchase"
    mr.transaction_date = getdate(nowdate())
    mr.company = row.so_company or frappe.db.get_value(
        "Sales Order", row.parent, "company"
    ) or frappe.defaults.get_global_default("company")
    mr.custom_procurement_category = "Fabric"
    mr.custom_season = row.so_season
    mr.custom_buyer_customer = row.so_customer
    mr.custom_merchandiser = _resolve_merchandiser_employee(row.so_merchandiser)
    mr.title = f"HO Sourcing PR - {row.parent}"
    _upsert_mr_line(mr, line)
    mr.insert(ignore_permissions=True)
    return mr


def _find_po_for_group(supplier, pi_no):
    """Idempotency: the draft PO already carrying this (mill, PI #) pair."""
    if not (supplier and pi_no):
        return None
    po_name = frappe.db.get_value(
        "Purchase Order",
        {"supplier": supplier, "custom_supplier_pi_no": pi_no, "docstatus": 0},
        "name",
    )
    return po_name


def _upsert_po_group(supplier, pi_no, lines, row):
    """Generate/upsert the Purchase Order for a (mill, Supplier PI #) group."""
    po_name = _find_po_for_group(supplier, pi_no)

    if po_name:
        po = frappe.get_doc("Purchase Order", po_name)
        is_new = False
    else:
        po = frappe.new_doc("Purchase Order")
        is_new = True

    mill_token = (lines[0]["mill"] or "").strip().upper()
    first = lines[0]

    if is_new:
        po.supplier = supplier
        po.transaction_date = getdate(nowdate())
        po.company = row.so_company or frappe.defaults.get_global_default("company")
        po.custom_procurement_category = "Fabric"
        po.custom_source_type = (
            "Local (In-House ONE)" if mill_token == "ONE" else "Import (LC)"
        )
        po.custom_season = row.so_season
        po.custom_buyer_customer = row.so_customer
        po.custom_merchandiser = _resolve_merchandiser_employee(row.so_merchandiser)
        po.custom_supplier_pi_no = pi_no
        po.custom_pi_date = getdate(nowdate())
        po.custom_pipeline_stage = "PI Received & Confirmed"

    # Keep ETD / ETA / schedule aligned with the latest Master Sheet Excel
    if first["etd"]:
        po.custom_fabric_etd = first["etd"]
    if first["eta"]:
        po.custom_fabric_eta = first["eta"]
        po.schedule_date = _clamp_schedule_date(first["eta"], getattr(po, "transaction_date", None))

    for line in lines:
        item_code = _ensure_fabric_item(line["fabric_code"])
        matched = None
        for row_item in po.get("items", []):
            if (
                row_item.custom_sales_order_item == line["so_item_name"]
                and (row_item.custom_fabric_code or "").upper() == line["fabric_code"]
            ):
                matched = row_item
                break
        if matched:
            matched.qty = flt(line["required_kg"])
            continue
        po.append("items", {
            "item_code": item_code,
            "qty": flt(line["required_kg"]),
            "uom": _get_fabric_uom(),
            "warehouse": _get_default_warehouse(getattr(po, "company", None)),
            "schedule_date": _clamp_schedule_date(
                line["eta"] or line["ex_fty"], getattr(po, "transaction_date", None)
            ),
            "rate": _get_item_rate(item_code, supplier),
            "custom_sales_order_item": line["so_item_name"],
            "custom_kerp_bulk_no": line["bulk_no"],
            "custom_hbi_po_no": line["hbi_po"],
            "custom_style_code": line["style_code"],
            "custom_garment_qty_pcs": line["qty_pcs"],
            "custom_ex_fty_date": line["ex_fty"],
            "custom_fabric_code": line["fabric_code"],
            "custom_fabric_slot": line["fabric_slot"],
            "custom_finish_dia": line["finish_dia"],
            "custom_gsm": line["gsm"],
            "custom_consumption_kg_per_dz": line["consumption"],
        })

    # Clear orphan links to deleted/stale Sales Order Items
    for row_item in po.get("items", []):
        if row_item.custom_sales_order_item and not frappe.db.exists("Sales Order Item", row_item.custom_sales_order_item):
            row_item.custom_sales_order_item = None

    po.flags.ignore_permissions = True
    po.save(ignore_permissions=True)
    return po, is_new


@frappe.whitelist()
def explode_master_sheet_to_procurement(
    season=None, mill=None, customer=None, auto_create_po=False
):
    """
    Prompt 13 core engine:
    - Scan active Master Sheet rows (KA / SP25 / SP27).
    - Explode fabric #1/#2/#3 into Material Request (Purchase Requisition)
      lines with 5%-wastage Kg math, mill finish dia & GSM lookups.
    - Where Excel already carries (custom_fabric_mill, custom_supplier_pi_no),
      group lines into/upsert Purchase Orders with ETD / ETA pre-populated.

    Idempotent: safe to re-run ("Sync & Explode" button).
    """
    rows = _fetch_master_sheet_rows(season=season, mill=mill, customer=customer)

    result = {
        "rows_scanned": len(rows),
        "rows_with_fabric": 0,
        "mr_lines_created": 0,
        "mr_lines_updated": 0,
        "prs_created": 0,
        "prs_updated": 0,
        "po_lines_created": 0,
        "po_lines_updated": 0,
        "pos_created": 0,
        "pos_updated": 0,
        "total_required_kg": 0.0,
        "skipped_rows": 0,
        "purchase_orders": [],
        "material_requests": [],
    }

    # SO -> exploded fabric lines
    lines_by_so = {}
    for row in rows:
        lines = _explode_row_lines(row)
        if lines:
            result["rows_with_fabric"] += 1
            lines_by_so.setdefault(row.parent, {"row": row, "lines": []})["lines"].extend(lines)
        else:
            result["skipped_rows"] += 1

    # 1. Material Requests (Purchase Requisitions) per Sales Order
    for so_name, payload in lines_by_so.items():
        row = payload["row"]
        lines = payload["lines"]

        mr_name = _find_mr_for_so(so_name)
        if mr_name:
            mr = frappe.get_doc("Material Request", mr_name)
            created_any = False
            for line in lines:
                if _upsert_mr_line(mr, line):
                    created_any = True
                    result["mr_lines_created"] += 1
                else:
                    result["mr_lines_updated"] += 1
            mr.flags.ignore_permissions = True
            mr.save(ignore_permissions=True)
            result["prs_updated"] += 1
        else:
            mr = _create_mr_for_so(row, lines[0])
            result["mr_lines_created"] += 1
            for line in lines[1:]:
                if _upsert_mr_line(mr, line):
                    result["mr_lines_created"] += 1
            mr.flags.ignore_permissions = True
            mr.save(ignore_permissions=True)
            result["prs_created"] += 1

        result["material_requests"].append(mr.name)
        result["total_required_kg"] += flt(sum(l["required_kg"] for l in lines))

    # 2. Purchase Orders grouped by (mill, Supplier PI #) when provided
    if auto_create_po:
        groups = {}
        for so_name, payload in lines_by_so.items():
            for line in payload["lines"]:
                if line["pi_no"] and line["mill"]:
                    supplier = resolve_supplier_for_mill(line["mill"])
                    if supplier:
                        groups.setdefault((supplier, line["pi_no"]), []).append(
                            (line, payload["row"])
                        )

        for (supplier, pi_no), entries in groups.items():
            lines = [e[0] for e in entries]
            row = entries[0][1]
            po, is_new = _upsert_po_group(supplier, pi_no, lines, row)
            if is_new:
                result["pos_created"] += 1
                result["po_lines_created"] += len(po.items)
            else:
                result["pos_updated"] += 1
                result["po_lines_updated"] += len(po.items)
            result["purchase_orders"].append(po.name)

    result["total_required_kg"] = round(result["total_required_kg"], 2)
    return result
