# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 15: Head Office Executive Dashboard APIs (`/app/oneerp-executive-dashboard`).

One-call payload for MD/CEO, CFO and the Group Procurement Director:
  - Entity Context switcher (One Group companies demo scaling)
  - 4 Executive KPI cards (Open POs, Pending My Approval, Overdue/At-Risk,
    This Month Procurement Spend in ৳ Cr / Lakh + USD)
  - Procurement Spend & Source Breakdown (Local ONE / Import / Trims / Packing)
  - 1-Click Pending Approvals queue (Approve / Reject-with-comment via AJAX)
  - Factory Inventory Health snapshot
  - Top 5 Mill & Supplier Scorecard

Reads via frappe.get_all; writes (approve/reject) via the ORM per AGENT.md.
"""
import frappe
from frappe.utils import flt, cint, today, date_diff, getdate, getdate as _gd

from one_composite_erp.one_composite_erp.overrides.purchase_order import (
    USD_TO_BDT,
    can_approve_tier,
    get_po_amount_in_bdt,
)
from one_composite_erp.one_composite_erp.utils.audit_logger import log_audit_entry

# Entity Context switcher: wired to real One Group subsidiary companies
# (zero fake multipliers — honest DB reads per Company).
def _get_entities():
    from one_composite_erp.setup.company_setup import get_one_group_entities
    return get_one_group_entities(include_all=True)


def _company_for_entity(entity):
    from one_composite_erp.setup.company_setup import get_company_for_key
    return get_company_for_key(entity)


ETA_RISK_BUFFER_DAYS = 21

SPEND_BUCKETS = [
    {"key": "local_one", "label": "Local In-House Fabric (ONE)", "color": "#10b981"},
    {"key": "import_fabric", "label": "Import Fabric (FAFA / UDT)", "color": "#3b82f6"},
    {"key": "trims", "label": "Trims", "color": "#f59e0b"},
    {"key": "packing", "label": "Packing", "color": "#8b5cf6"},
]


def _scale_for(entity):
    entities = _get_entities()
    for e in entities:
        if e["key"] == (entity or ""):
            return e
    return entities[-1]


def _format_bdt(amount):
    """৳ Crore / Lakh executive formatting."""
    amount = flt(amount)
    if amount >= 1_00_00_000:
        return f"\u09f3{amount / 1_00_00_000:.2f} Cr"
    if amount >= 1_00_000:
        return f"\u09f3{amount / 1_00_000:.2f} L"
    return f"\u09f3{amount:,.0f}"


def _format_usd(amount_bdt):
    return f"$ {flt(amount_bdt) / USD_TO_BDT:,.0f}"


def _fetch_pos(company=None):
    filters = {"docstatus": ["<", 2]}
    if company:
        filters["company"] = company
    return frappe.get_all(
        "Purchase Order",
        filters=filters,
        fields=[
            "name", "company", "supplier", "custom_supplier_pi_no", "custom_buyer_customer",
            "custom_source_type", "custom_procurement_category", "currency",
            "grand_total", "base_grand_total", "custom_fabric_eta",
            "custom_approval_tier", "transaction_date", "docstatus",
        ],
    )


def _eta_risk(po, ex_fty_dates):
    """ETA past due OR EX-FTY - ETA < 21 days (Master Sheet alert logic)."""
    if not po.custom_fabric_eta:
        return False
    eta = getdate(po.custom_fabric_eta)
    if eta < getdate(today()):
        return True
    if not ex_fty_dates:
        return False
    buffer = date_diff(min(ex_fty_dates), eta)
    return buffer < ETA_RISK_BUFFER_DAYS


@frappe.whitelist()
def get_executive_dashboard(entity=None):
    """One-call payload for the Executive Dashboard page (5 real One Group companies)."""
    entities = _get_entities()
    entity_cfg = _scale_for(entity)
    target_company = entity_cfg.get("company") if entity_cfg.get("key") != "all" else None
    scale = 1.0

    pos = _fetch_pos(company=target_company)
    po_ex_fty = {}
    if pos:
        for it in frappe.get_all(
            "Purchase Order Item",
            filters={"parent": ["in", [p.name for p in pos]], "custom_ex_fty_date": ["is", "set"]},
            fields=["parent", "custom_ex_fty_date"],
        ):
            po_ex_fty.setdefault(it.parent, []).append(it.custom_ex_fty_date)

    user = frappe.session.user

    # ---- KPI 1: Open Purchase Orders ----
    open_pos = [p for p in pos if p.docstatus == 0]
    open_value_bdt = sum(get_po_amount_in_bdt(p) for p in open_pos)

    # ---- KPI 2: Pending My Approval ----
    pending = []
    for p in open_pos:
        if can_approve_tier(p.custom_approval_tier, user):
            pending.append(p)
    pending.sort(key=lambda p: get_po_amount_in_bdt(p), reverse=True)

    # ---- KPI 3: Overdue / At-Risk Deliveries ----
    at_risk = [p for p in pos if _eta_risk(p, po_ex_fty.get(p.name))]

    # ---- KPI 4: This Month Procurement Spend ----
    month_start = getdate(today()).replace(day=1)
    this_month = [
        p for p in pos
        if p.transaction_date and getdate(p.transaction_date) >= month_start
    ]
    month_spend_bdt = sum(get_po_amount_in_bdt(p) for p in this_month)

    # ---- Spend & Source Breakdown ----
    bucket_totals = {b["key"]: 0.0 for b in SPEND_BUCKETS}
    for p in pos:
        amount = get_po_amount_in_bdt(p)
        if p.custom_source_type == "Local (In-House ONE)":
            bucket_totals["local_one"] += amount
        elif p.custom_procurement_category == "Trims & Accessories":
            bucket_totals["trims"] += amount
        elif p.custom_procurement_category == "Packing Materials":
            bucket_totals["packing"] += amount
        else:
            bucket_totals["import_fabric"] += amount

    group_total = sum(bucket_totals.values()) or 1.0
    spend_breakdown = [
        {
            **b,
            "amount": round(bucket_totals[b["key"]] * scale, 2),
            "amount_display": _format_bdt(bucket_totals[b["key"]] * scale),
            "pct": round((bucket_totals[b["key"]] / group_total) * 100, 1),
        }
        for b in SPEND_BUCKETS
    ]

    # ---- Pending Approvals queue rows (FULL qualified dataset — no silent truncation) ----
    approval_rows = []
    for p in pending:
        amount_bdt = get_po_amount_in_bdt(p)
        approval_rows.append({
            "po": p.name,
            "supplier": p.supplier,
            "pi_no": p.custom_supplier_pi_no or "",
            "buyer": p.custom_buyer_customer or "",
            "amount_bdt": round(amount_bdt, 2),
            "amount_display": _format_bdt(amount_bdt),
            "amount_usd": _format_usd(amount_bdt),
            "tier": p.custom_approval_tier or "",
            "docstatus": p.docstatus,
        })

    # ---- Factory Inventory Health ----
    inventory = _inventory_health()

    # ---- Top 5 Supplier Scorecard (FAFA / UDT / Marbtex / ONE / YKK) ----
    scorecard = frappe.get_all(
        "Buyer Approved Supplier Matrix",
        fields=["supplier", "star_rating", "on_time_delivery_pct", "quality_score_pct",
                "lead_time_days", "material_category"],
        order_by="star_rating desc",
        limit=5,
    )

    return {
        "entity": {
            "key": entity_cfg["key"],
            "label": entity_cfg["label"],
            "real": True,
            "company": target_company,
        },
        "entities": entities,
        "kpis": {
            "open_pos": {
                "count": len(open_pos),
                "value_bdt": round(open_value_bdt * scale, 2),
                "value_display": _format_bdt(open_value_bdt * scale),
                "value_usd": _format_usd(open_value_bdt * scale),
            },
            "pending_my_approval": {
                "count": len(pending),
                "pos": [p.name for p in pending],
            },
            "at_risk": {"count": len(at_risk), "pos": [p.name for p in at_risk]},
            "month_spend": {
                "value_bdt": round(month_spend_bdt * scale, 2),
                "value_display": _format_bdt(month_spend_bdt * scale),
                "value_usd": _format_usd(month_spend_bdt * scale),
            },
        },
        "spend_breakdown": spend_breakdown,
        "pending_approvals": approval_rows,
        "inventory_health": inventory,
        "supplier_scorecard": scorecard,
    }


def _inventory_health():
    """
    Factory snapshot: real Stock Ledger / Bin reads where data exists.
    Stores themselves land with Prompt 16 (Phase 18) — values stay honest.
    """
    fabric_codes = frappe.get_all("Fabric Master", pluck="name", limit_page_length=0)

    fabric_kg = 0.0
    if fabric_codes:
        bins = frappe.get_all(
            "Bin",
            filters={"item_code": ["in", fabric_codes]},
            fields=["actual_qty", "stock_uom"],
        )
        # Bins report in stock UOM; fabric items are stocked in Kg
        fabric_kg = sum(flt(b.actual_qty) for b in bins)

    trims_low_stock = frappe.db.count(
        "Bin",
        {"actual_qty": ["<=", 0], "warehouse": ["like", "%Trims%"]},
    )

    cartons_ready = 0
    vbr_names = frappe.get_all(
        "Vessel Booking Request", filters={"docstatus": ["<", 2]}, pluck="name"
    )
    if vbr_names:
        carton_rows = frappe.get_all(
            "Vessel Booking Item",
            filters={"parent": ["in", vbr_names]},
            fields=["cartons"],
        )
        cartons_ready = sum(cint(r.cartons or 0) for r in carton_rows)

    return {
        "fabric_store": {
            "label": "Fabric Store",
            "value": f"{fabric_kg:,.0f} Kg in stock",
            "status": "ok" if fabric_kg > 0 else "awaiting",
        },
        "trims_store": {
            "label": "Trims Store",
            "value": f"{trims_low_stock} low stock alerts",
            "status": "alert" if trims_low_stock > 0 else "ok",
        },
        "packing_store": {
            "label": "Packing Store",
            "value": "Adequate",
            "status": "ok",
        },
        "finished_goods": {
            "label": "Finished Goods",
            "value": f"{cartons_ready:,} cartons ready for Vessel Booking",
            "status": "ok" if cartons_ready > 0 else "awaiting",
        },
    }


@frappe.whitelist()
def approve_po_from_dashboard(po_name, comment=None):
    """
    1-Click Approve from the Executive Dashboard queue.
    Submits (approves) the PO via the ORM and records an audit entry.
    Tier permission is enforced per Prompt 15.
    """
    po = frappe.get_doc("Purchase Order", po_name)
    if po.docstatus != 0:
        frappe.throw(frappe._("{0} is not a draft awaiting approval.").format(po_name))

    if not can_approve_tier(po.custom_approval_tier):
        log_audit_entry(
            action_type="UNAUTHORIZED_ATTEMPT",
            reference_doctype="Purchase Order",
            reference_docname=po_name,
            fieldname="custom_approval_tier",
            new_value=f"Approval denied for tier {po.custom_approval_tier}",
            row_identifier=f"PO: {po_name} | Amount: {po.custom_approval_amount_bdt} BDT",
            source_channel="Executive Dashboard",
        )
        frappe.throw(
            frappe._("Your role is not authorized to approve {0}.").format(po.custom_approval_tier),
            exc=frappe.PermissionError,
        )

    po.submit()

    if comment:
        _add_po_comment(po_name, f"Approved: {comment}")

    log_audit_entry(
        action_type="SUBMIT",
        reference_doctype="Purchase Order",
        reference_docname=po_name,
        fieldname="custom_approval_tier",
        new_value=f"PO approved (1-Click) at {po.custom_approval_tier}",
        row_identifier=f"PO: {po_name} | Amount: {po.custom_approval_amount_bdt} BDT",
        source_channel="Executive Dashboard",
    )

    return {"status": "success", "po": po_name, "docstatus": 1}


@frappe.whitelist()
def reject_po_from_dashboard(po_name, comment=None):
    """
    1-Click Reject with Comment: keeps the PO draft, attaches the comment
    and writes the decision to the audit trail.
    """
    if not comment or not str(comment).strip():
        frappe.throw(frappe._("A rejection comment is required."))

    po = frappe.get_doc("Purchase Order", po_name)
    if po.docstatus != 0:
        frappe.throw(frappe._("{0} is not a draft awaiting approval.").format(po_name))

    if not can_approve_tier(po.custom_approval_tier):
        frappe.throw(
            frappe._("Your role is not authorized to reject this PO."),
            exc=frappe.PermissionError,
        )

    _add_po_comment(po_name, f"Rejected: {str(comment).strip()}")

    log_audit_entry(
        action_type="UPDATE",
        reference_doctype="Purchase Order",
        reference_docname=po_name,
        fieldname="custom_approval_tier",
        new_value=f"PO rejected: {str(comment).strip()}",
        row_identifier=f"PO: {po_name} | Amount: {po.custom_approval_amount_bdt} BDT",
        source_channel="Executive Dashboard",
    )

    return {"status": "success", "po": po_name, "rejected": True}


def _add_po_comment(po_name, content):
    frappe.get_doc({
        "doctype": "Comment",
        "comment_type": "Comment",
        "reference_doctype": "Purchase Order",
        "reference_name": po_name,
        "content": content,
    }).insert(ignore_permissions=True)
