# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 14: Head Office "Procurement Cockpit" page APIs.

One-call payload for the cockpit UI (`/app/oneerp-procurement-cockpit`):
  - 4 interactive Task Queue KPI cards
  - 5-column Active PO Pipeline Kanban board
  - Delivery Timeline vs. EX-FTY Gantt view
  - Slide-over drawer save (PI # / LC # / ETD / ETA / pipeline stage)
  - 1-Click Purchase Requisition -> Purchase Order conversion

All reads use frappe.get_all / frappe.qb and all writes use the ORM per AGENT.md.
"""
import json

import frappe
from frappe.utils import cint, flt, getdate, date_diff, today

from one_composite_erp.one_composite_erp.utils.mill_registry import mill_code_from_supplier
from one_composite_erp.one_composite_erp.utils.procurement_exploder import _upsert_po_group

# Category tabs -> Material Request / Purchase Order custom_procurement_category
CATEGORY_MAP = {
    "fabric": "Fabric",
    "trims": "Trims & Accessories",
    "packing": "Packing Materials",
}

# custom_pipeline_stage -> Kanban column
PIPELINE_TO_COLUMN = {
    "": "draft",
    "Draft": "draft",
    "Sent to Mill": "sent",
    "PI Received & Confirmed": "pi_confirmed",
    "LC Opened": "pi_confirmed",
    "In Transit": "in_transit",
    "Partially Received": "received",
    "Delivered to Store": "received",
}

KANBAN_COLUMNS = [
    {"key": "draft", "label": "Draft", "color": "#6b7280"},
    {"key": "sent", "label": "Sent to Mill", "color": "#3b82f6"},
    {"key": "pi_confirmed", "label": "PI Confirmed (WY240717O / H24158)", "color": "#f59e0b"},
    {"key": "in_transit", "label": "In Transit (ETD → ETA)", "color": "#6366f1"},
    {"key": "received", "label": "Received at Factory Store", "color": "#10b981"},
]

ETA_RISK_BUFFER_DAYS = 21  # matches the Master Sheet alert logic


def _category_filter(category):
    return CATEGORY_MAP.get(category or "") if category and category != "all" else None


def _stage_column(stage):
    return PIPELINE_TO_COLUMN.get(stage or "", "draft")


def _mill_matches(card_mill, mill):
    """Mill filter match: FAFA / UDT / ONE / MARBTEX / KCTEX tokens."""
    if not mill or mill == "all":
        return True
    return (card_mill or "").strip().upper() == mill.strip().upper()


def _build_po_cards(category_value=None, company=None):
    """All active POs with rolled-up item totals for Kanban + Gantt."""
    po_filters = {"docstatus": ["<", 2]}
    if category_value:
        po_filters["custom_procurement_category"] = category_value
    if company:
        po_filters["company"] = company

    pos = frappe.get_all(
        "Purchase Order",
        filters=po_filters,
        fields=[
            "name", "supplier", "custom_supplier_pi_no", "custom_lc_number",
            "custom_source_type", "custom_pipeline_stage", "custom_fabric_etd",
            "custom_fabric_eta", "currency", "grand_total",
            "custom_procurement_category", "transaction_date", "company",
        ],
        order_by="modified desc",
    )
    if not pos:
        return []

    items = frappe.get_all(
        "Purchase Order Item",
        filters={"parent": ["in", [p.name for p in pos]]},
        fields=[
            "parent", "qty", "custom_garment_qty_pcs", "custom_ex_fty_date",
            "custom_fabric_code", "custom_style_code",
        ],
    )
    items_by_po = {}
    for it in items:
        items_by_po.setdefault(it.parent, []).append(it)

    cards = []
    for po in pos:
        rows = items_by_po.get(po.name, [])
        total_kg = sum(flt(r.qty) for r in rows)
        total_pcs = sum(cint(r.custom_garment_qty_pcs or 0) for r in rows)
        ex_fty_dates = [r.custom_ex_fty_date for r in rows if r.custom_ex_fty_date]
        ex_fty = min(ex_fty_dates) if ex_fty_dates else None
        fabrics = [r.custom_fabric_code for r in rows if r.custom_fabric_code]

        eta = getdate(po.custom_fabric_eta) if po.custom_fabric_eta else None
        buffer_days = None
        warning = False
        reason = ""

        if eta and getdate(today()) > eta:
            warning = True
            reason = f"Fabric ETA {eta} is past due"
            buffer_days = date_diff(ex_fty, eta) if ex_fty else None
        elif eta and ex_fty:
            buffer_days = date_diff(ex_fty, eta)
            if buffer_days < ETA_RISK_BUFFER_DAYS:
                warning = True
                reason = f"Only {buffer_days} days buffer to EX-FTY (<{ETA_RISK_BUFFER_DAYS})"

        cards.append({
            "po": po.name,
            "supplier": po.supplier,
            "mill": mill_code_from_supplier(po.supplier) or po.supplier,
            "pi_no": po.custom_supplier_pi_no or "",
            "lc_no": po.custom_lc_number or "",
            "source_type": po.custom_source_type or "",
            "stage": po.custom_pipeline_stage or "Draft",
            "column": _stage_column(po.custom_pipeline_stage),
            "etd": str(getdate(po.custom_fabric_etd)) if po.custom_fabric_etd else None,
            "eta": str(eta) if eta else None,
            "ex_fty": str(getdate(ex_fty)) if ex_fty else None,
            "buffer_days": buffer_days,
            "warning": warning,
            "warning_reason": reason,
            "total_kg": flt(total_kg),
            "total_pcs": total_pcs,
            "amount": flt(po.grand_total),
            "currency": po.currency,
            "fabrics": fabrics,
            "first_fabric": fabrics[0] if fabrics else "",
        })
    return cards


def _requisitions_awaiting_po(category_value=None, mill=None):
    """Pending Material Request lines that have no matching PO line yet."""
    mr_filters = {"docstatus": 0, "material_request_type": "Purchase"}
    if category_value:
        mr_filters["custom_procurement_category"] = category_value
        # mill filter note: mill lives on the linked Sales Order Item, applied below

    mr_lines = frappe.get_all(
        "Material Request Item",
        filters={
            "parenttype": "Material Request",
            "docstatus": 0,
        },
        fields=[
            "name", "parent", "item_code", "qty",
            "custom_sales_order_item", "custom_fabric_code",
            "custom_fabric_slot", "custom_finish_dia", "custom_gsm",
            "custom_consumption_kg_per_dz", "custom_kerp_bulk_no",
            "custom_hbi_po_no", "custom_style_code", "custom_garment_qty_pcs",
            "custom_ex_fty_date",
        ],
    )

    mr_names = {l.parent for l in mr_lines}
    if not mr_names:
        return []
    mr_headers = frappe.get_all(
        "Material Request",
        filters={"name": ["in", list(mr_names)]},
        fields=["name", "title", "custom_season", "custom_buyer_customer", "company",
                "custom_procurement_category", "material_request_type", "docstatus"],
    )
    mr_by_name = {m.name: m for m in mr_headers}

    po_keys = {
        (r.parent, r.custom_sales_order_item, (r.custom_fabric_code or "").upper())
        for r in frappe.get_all(
            "Purchase Order Item",
            filters={"parenttype": "Purchase Order"},
            fields=["parent", "custom_sales_order_item", "custom_fabric_code"],
        )
    }

    pending = []
    # Mill filter resolution: mill token lives on the linked Sales Order Item
    soi_names = [l.custom_sales_order_item for l in mr_lines if l.custom_sales_order_item]
    soi_mill_map = {}
    if soi_names:
        for r in frappe.get_all(
            "Sales Order Item",
            filters={"name": ["in", soi_names]},
            fields=["name", "custom_fabric_mill"],
        ):
            soi_mill_map[r.name] = r.custom_fabric_mill or ""
    for line in mr_lines:
        header = mr_by_name.get(line.parent)
        if not header or header.docstatus != 0:
            continue
        if header.material_request_type != "Purchase":
            continue
        if category_value and header.custom_procurement_category != category_value:
            continue
        if mill and not _mill_matches(
            soi_mill_map.get(line.custom_sales_order_item, ""), mill
        ):
            continue
        # converted once ANY PO references the same SO item + fabric
        already = any(
            po_key[1] == line.custom_sales_order_item
            and po_key[2] == (line.custom_fabric_code or "").upper()
            for po_key in po_keys
            if line.custom_sales_order_item and line.custom_fabric_code
        )
        if already:
            continue
        pending.append({
            "mr": line.parent,
            "mr_line": line.name,
            "item_code": line.item_code,
            "fabric_code": line.custom_fabric_code or line.item_code,
            "qty_kg": flt(line.qty),
            "slot": line.custom_fabric_slot or "",
            "finish_dia": line.custom_finish_dia or "",
            "gsm": line.custom_gsm,
            "bulk_no": line.custom_kerp_bulk_no or "",
            "hbi_po": line.custom_hbi_po_no or "",
            "style_code": line.custom_style_code or "",
            "ex_fty": str(getdate(line.custom_ex_fty_date)) if line.custom_ex_fty_date else None,
            "season": header.custom_season or "",
            "buyer": header.custom_buyer_customer or "",
        })
    return pending


@frappe.whitelist()
def get_cockpit_data(category=None, season=None, mill=None, entity=None):
    """
    One-call payload for the Procurement Cockpit page:
    KPI cards + Kanban pipeline + Gantt timeline + pending requisitions.
    """
    from one_composite_erp.setup.company_setup import get_company_for_key, get_one_group_entities

    company = get_company_for_key(entity) if entity and entity != "all" else None
    category_value = _category_filter(category)
    cards = _build_po_cards(category_value, company=company)
    if mill and mill != "all":
        cards = [c for c in cards if _mill_matches(c["mill"], mill)]

    # ---- KPI 1: Requisitions Awaiting PO ----
    pending_reqs = _requisitions_awaiting_po(category_value, mill)

    # ---- KPI 2: Awaiting PI / LC Opening ----
    awaiting_pi = [
        c for c in cards
        if c["stage"] == "Sent to Mill"
        or not c["pi_no"]
        or (c["source_type"] == "Import (LC)" and not c["lc_no"])
    ]

    # ---- KPI 3: Overdue / Critical ETA Risk ----
    overdue = [c for c in cards if c["warning"]]

    # ---- KPI 4: Factory GRNs Pending Verification ----
    # (Gazipur Store submits Purchase Receipts; HO verifies. Category tabs do
    # not apply to GRNs yet — custom fields land with Prompt 16.)
    grns_pending = frappe.db.count("Purchase Receipt", {"docstatus": 1})
    if mill and mill != "all":
        from one_composite_erp.one_composite_erp.utils.mill_registry import (
            resolve_supplier_for_mill,
        )
        sup = resolve_supplier_for_mill(mill, create_if_missing=False)
        grns_pending = (
            frappe.db.count("Purchase Receipt", {"docstatus": 1, "supplier": sup})
            if sup else 0
        )

    # ---- Kanban board ----
    kanban = {col["key"]: [] for col in KANBAN_COLUMNS}
    for card in cards:
        kanban.setdefault(card["column"], []).append(card)

    # ---- Gantt timeline (active POs carrying ETD/ETA) ----
    gantt = []
    for card in cards:
        if not card["etd"] and not card["eta"]:
            continue
        gantt.append({
            "po": card["po"],
            "label": f"PO-{card['mill'] or card['supplier']} {card['pi_no'] or ''} - {card['first_fabric']}".strip(),
            "etd": card["etd"],
            "eta": card["eta"],
            "ex_fty": card["ex_fty"],
            "buffer_days": card["buffer_days"],
            "stage": card["stage"],
            "critical": bool(
                card["warning"]
                and card["buffer_days"] is not None
                and card["buffer_days"] < ETA_RISK_BUFFER_DAYS
            ),
        })

    qc_filters = {"quarantine_status": ["in", ["Quarantined", "Return to Mill"]]}
    if company:
        qc_filters["company"] = company
    quarantined_count = frappe.db.count("Garment QC Inspection", qc_filters)

    return {
        "entities": get_one_group_entities(include_all=True),
        "kpis": {
            "requisitions_awaiting_po": {
                "count": len(pending_reqs),
                "total_kg": flt(sum(r["qty_kg"] for r in pending_reqs)),
            },
            "awaiting_pi_lc": {"count": len(awaiting_pi), "pos": [c["po"] for c in awaiting_pi]},
            "overdue_eta_risk": {"count": len(overdue), "pos": [c["po"] for c in overdue]},
            "grns_pending_verification": {"count": grns_pending},
            "quarantined_claims": {"count": quarantined_count},
        },
        "kanban": {"columns": KANBAN_COLUMNS, "cards": kanban},
        "gantt": gantt,
        "requisitions": pending_reqs,
        "supplier_options": frappe.get_all(
            "Supplier", filters={"disabled": 0}, pluck="name", order_by="name"
        ),
    }


@frappe.whitelist()
def update_po_from_cockpit(po_name, updates=None):
    """
    Slide-over drawer save: PI #, LC #, Fabric ETD/ETA or pipeline stage.
    Saving triggers the Prompt 13 bi-directional sync hook, propagating the
    exact values back to the linked Master Sheet rows automatically.
    """
    if isinstance(updates, str):
        updates = json.loads(updates or "{}")
    updates = updates or {}

    allowed = {
        "custom_supplier_pi_no": str,
        "custom_lc_number": str,
        "custom_fabric_etd": getdate,
        "custom_fabric_eta": getdate,
        "custom_pipeline_stage": str,
    }
    filtered = {}
    for fieldname, caster in allowed.items():
        if fieldname in updates and updates[fieldname] is not None:
            value = updates[fieldname]
            if caster is getdate and value:
                value = getdate(value)
            elif caster is str:
                value = str(value).strip()
            filtered[fieldname] = value

    if not filtered:
        frappe.throw(frappe._("Nothing to update on {0}.").format(po_name))

    doc = frappe.get_doc("Purchase Order", po_name)
    for fieldname, value in filtered.items():
        setattr(doc, fieldname, value)
    doc.save(ignore_permissions=True)

    return {"status": "success", "po": po_name, "updated_fields": sorted(filtered)}


@frappe.whitelist()
def convert_requisitions_to_po(
    material_request, supplier=None, pi_no=None, fabric_etd=None, fabric_eta=None
):
    """
    1-Click PO Conversion drawer: turn the pending fabric requisition lines
    of a Material Request into a grouped draft Purchase Order (ORM only).
    Reuses the Prompt 13 explosion helpers so mill metadata, ETD/ETA and
    pipeline stage are populated exactly like Master Sheet explosions.
    """
    if not material_request:
        frappe.throw(frappe._("Material Request is required."))

    mr = frappe.get_doc("Material Request", material_request)
    if mr.docstatus != 0:
        frappe.throw(frappe._("Only draft requisitions can be converted to POs."))

    # Lines not yet carried on any PO (matched via SO item + fabric code)
    po_keys = {
        (r.custom_sales_order_item, (r.custom_fabric_code or "").upper())
        for r in frappe.get_all(
            "Purchase Order Item",
            filters={"parenttype": "Purchase Order"},
            fields=["custom_sales_order_item", "custom_fabric_code"],
        )
    }

    lines = []
    for row in mr.get("items", []):
        key = (row.custom_sales_order_item, (row.custom_fabric_code or "").upper())
        if row.custom_sales_order_item and key in po_keys:
            continue
        mill = frappe.db.get_value(
            "Sales Order Item", row.custom_sales_order_item, "custom_fabric_mill"
        ) if row.custom_sales_order_item else None
        lines.append({
            "so_item_name": row.custom_sales_order_item,
            "fabric_code": row.custom_fabric_code or row.item_code,
            "fabric_slot": row.custom_fabric_slot,
            "mill": mill or "",
            "pi_no": pi_no or "",
            "etd": fabric_etd or mr.custom_fabric_etd,
            "eta": fabric_eta or mr.custom_fabric_eta,
            "qty_pcs": cint(row.custom_garment_qty_pcs or 0),
            "bulk_no": row.custom_kerp_bulk_no,
            "hbi_po": row.custom_hbi_po_no,
            "style_code": row.custom_style_code,
            "ex_fty": row.custom_ex_fty_date,
            "consumption": flt(row.custom_consumption_kg_per_dz or 2.2),
            "required_kg": flt(row.qty),
            "finish_dia": row.custom_finish_dia,
            "gsm": row.custom_gsm,
        })

    if not lines:
        frappe.throw(frappe._("All requisition lines already have Purchase Orders."))

    resolved_supplier = supplier
    if not resolved_supplier:
        from one_composite_erp.one_composite_erp.utils.mill_registry import (
            resolve_supplier_for_mill,
        )
        mill = lines[0]["mill"]
        resolved_supplier = resolve_supplier_for_mill(mill)
        if not resolved_supplier:
            frappe.throw(frappe._("Could not resolve a Supplier for mill {0}.").format(mill))

    row = frappe._dict({
        "so_company": mr.company,
        "so_season": mr.custom_season,
        "so_customer": mr.custom_buyer_customer,
        "so_merchandiser": None,  # MR header already resolved Employee name
    })

    po, is_new = _upsert_po_group(
        resolved_supplier, pi_no, lines, row
    )
    if mr.custom_merchandiser:
        po.custom_merchandiser = mr.custom_merchandiser
        po.flags.ignore_permissions = True
        po.save(ignore_permissions=True)

    if not pi_no and is_new:
        # No Supplier PI yet -> keep the draft at the earliest stage
        po.custom_pipeline_stage = "Sent to Mill"
        po.flags.ignore_permissions = True
        po.save(ignore_permissions=True)

    return {
        "status": "success",
        "po": po.name,
        "created": is_new,
        "lines": len(po.items),
        "supplier": resolved_supplier,
    }
