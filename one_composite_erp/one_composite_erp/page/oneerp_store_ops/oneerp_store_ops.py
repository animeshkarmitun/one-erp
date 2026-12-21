# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 16: Tablet Store Operations APIs (`/app/oneerp-store-ops`).

Gazipur Factory Store Keeper flows (ORM only):
  - Expected Deliveries pulled from Head Office Purchase Orders
  - 1-screen Receive Modal -> Purchase Receipt (GRN) + roll barcodes
  - Issue Materials to Cutting -> Stock Entry (Material Issue)
  - Physical Stock Count lookup + variance adjustment (Stock Reconciliation)
  - Real-time Store Activity Feed + Low Stock Alerts
"""
import json

import frappe
from frappe.utils import flt, cint, today, add_days, getdate

from one_composite_erp.one_composite_erp.utils.mill_registry import mill_code_from_supplier
from one_composite_erp.setup.store_setup import get_store_warehouse


def _fabric_store():
    """Actual Fabric Store warehouse name (ERPNext appends the company abbr)."""
    return get_store_warehouse("fabric")


def _store_tabs():
    return [
        {"key": "fabric", "label": "Fabric Store", "label_bn": "ফ্যাব্রিক স্টোর", "locked": False},
        {"key": "trims", "label": "Trims Store", "label_bn": "ট্রিমস স্টোর", "locked": False},
        {"key": "packing", "label": "Packing Store", "label_bn": "প্যাকিং স্টোর", "locked": False},
        {"key": "finished_goods", "label": "Finished Goods", "label_bn": "ফিনিশড গুডস", "locked": False},
        {"key": "qc_hold", "label": "🔒 Incoming QC Hold", "label_bn": "🔒 ইনকামিং কিউসি হোল্ড", "locked": True},
        {"key": "quarantine", "label": "🔒 Quarantine Room", "label_bn": "🔒 কোয়ারেন্টাইন রুম", "locked": True},
    ]


def _stock_qty(item_codes, warehouse):
    """Current stock per item in a warehouse (Bin read)."""
    if not item_codes:
        return {}
    bins = frappe.get_all(
        "Bin",
        filters={"item_code": ["in", item_codes], "warehouse": warehouse},
        fields=["item_code", "actual_qty"],
    )
    return {b.item_code: flt(b.actual_qty) for b in bins}


@frappe.whitelist()
def get_store_ops_data():
    """One-call payload for the tablet Store Operations screen."""
    # ---- Expected Deliveries: POs with fabric ETA landing this week ----
    horizon = add_days(getdate(today()), 14)
    pos = frappe.get_all(
        "Purchase Order",
        filters={
            "docstatus": ["<", 2],
            "custom_fabric_eta": ["is", "set"],
        },
        fields=[
            "name", "supplier", "custom_supplier_pi_no", "custom_fabric_eta",
            "custom_fabric_etd", "custom_approval_tier", "grand_total", "currency",
        ],
        order_by="custom_fabric_eta asc",
        limit=30,
    )
    po_items = {}
    if pos:
        for it in frappe.get_all(
            "Purchase Order Item",
            filters={"parent": ["in", [p.name for p in pos]]},
            fields=["parent", "item_code", "custom_fabric_code", "qty",
                    "custom_finish_dia", "custom_gsm", "custom_garment_qty_pcs"],
        ):
            po_items.setdefault(it.parent, []).append(it)

    expected = []
    for po in pos:
        eta = getdate(po.custom_fabric_eta)
        if eta <= horizon:  # overdue arrivals + deliveries landing within 14 days
            expected.append({
                "po": po.name,
                "supplier": po.supplier,
                "mill": mill_code_from_supplier(po.supplier) or po.supplier,
                "pi_no": po.custom_supplier_pi_no or "",
                "etd": str(po.custom_fabric_etd) if po.custom_fabric_etd else None,
                "eta": str(eta),
                "eta_today": eta == getdate(today()),
                "amount": flt(po.grand_total),
                "currency": po.currency,
                "tier": po.custom_approval_tier or "",
                "items": [
                    {
                        "item_code": i.item_code,
                        "fabric_code": i.custom_fabric_code or i.item_code,
                        "qty_kg": flt(i.qty),
                        "finish_dia": i.custom_finish_dia or "",
                        "gsm": i.custom_gsm,
                        "qty_pcs": cint(i.custom_garment_qty_pcs or 0),
                    }
                    for i in po_items.get(po.name, [])
                ],
            })

    # ---- Pending Cutting/Sewing requisitions (Material Issue MRs) ----
    mrs = frappe.get_all(
        "Material Request",
        filters={"docstatus": 0, "material_request_type": "Material Issue"},
        fields=["name", "custom_buyer_customer", "custom_season", "title", "transaction_date"],
        order_by="creation desc",
        limit=15,
    )
    requisitions = []
    if mrs:
        mr_items = frappe.get_all(
            "Material Request Item",
            filters={"parent": ["in", [m.name for m in mrs]]},
            fields=["parent", "item_code", "qty", "custom_fabric_code", "custom_style_code"],
        )
        issued_mr_names = {
            d.material_request for d in frappe.get_all(
                "Stock Entry Detail",
                filters={"material_request": ["is", "set"]},
                fields=["parent", "material_request"],
            )
            if frappe.db.get_value("Stock Entry", d.parent, "docstatus") == 1
        }
        for mr in mrs:
            lines = [i for i in mr_items if i.parent == mr.name]
            requisitions.append({
                "mr": mr.name,
                "title": mr.title or mr.name,
                "buyer": mr.custom_buyer_customer or "",
                "season": mr.custom_season or "",
                "lines": [
                    {
                        "item_code": i.item_code,
                        "fabric_code": i.custom_fabric_code or i.item_code,
                        "qty": flt(i.qty),
                        "style": i.custom_style_code or "",
                    }
                    for i in lines
                ],
                "issued": mr.name in issued_mr_names,
            })

    # ---- Today's Real-Time Store Activity Feed ----
    feed = []

    for grn in frappe.get_all(
        "Purchase Receipt",
        filters={"docstatus": 1, "posting_date": today()},
        fields=["name", "supplier", "creation"],
        order_by="creation desc",
        limit=6,
    ):
        total_qty = flt(frappe.db.get_value("Purchase Receipt", grn.name, "total_qty") or 0)
        feed.append({
            "kind": "received",
            "icon": "📥",
            "text": f"GRN {grn.name} received from {grn.supplier} ({total_qty} units)",
            "time": str(grn.creation.time() if grn.creation else ""),
        })

    for se in frappe.get_all(
        "Stock Entry",
        filters={"docstatus": 1, "stock_entry_type": "Material Issue", "posting_date": today()},
        fields=["name", "creation", "from_warehouse"],
        order_by="creation desc",
        limit=6,
    ):
        feed.append({
            "kind": "issued",
            "icon": "📤",
            "text": f"Material Issue {se.name} issued to Cutting from {se.from_warehouse or _fabric_store()}",
            "time": str(se.creation.time() if se.creation else ""),
        })

    for qc in frappe.get_all(
        "Garment QC Inspection",
        filters={"inspection_date": today(), "verdict": "FAILED"},
        fields=["name", "fabric_code", "roll_no", "creation"],
        order_by="creation desc",
        limit=6,
    ):
        feed.append({
            "kind": "qc_rejected",
            "icon": "🔴",
            "text": f"QC {qc.name} FAILED — {qc.fabric_code or ''} roll {qc.roll_no or ''} rejected",
            "time": str(qc.creation.time() if qc.creation else ""),
        })

    feed.sort(key=lambda f: f.get("time") or "", reverse=True)

    # ---- Low Stock Alerts: fabrics needed by active SOs with no store stock ----
    needed_fabrics = {
        f for f in frappe.get_all(
            "Sales Order Item",
            filters={"docstatus": ["<", 2]},
            pluck="custom_fabric_1",
        ) if f
    }
    needed_fabrics.update(
        f for f in frappe.get_all(
            "Sales Order Item", filters={"docstatus": ["<", 2]}, pluck="custom_fabric_2"
        ) if f
    )
    store_qty = _stock_qty(list(needed_fabrics), _fabric_store())
    alerts = [
        {"item_code": code, "qty": store_qty.get(code, 0), "warehouse": _fabric_store()}
        for code in sorted(needed_fabrics)
        if store_qty.get(code, 0) <= 0
    ][:6]

    return {
        "stores": _store_tabs(),
        "expected_deliveries": expected,
        "pending_requisitions": requisitions,
        "activity_feed": feed[:15],
        "low_stock_alerts": alerts,
        "today": today(),
    }


@frappe.whitelist()
def receive_goods_from_po(po_name, received_rolls=None, route_to_qc_hold=False):
    """
    1-screen Receive Modal: create a submitted Purchase Receipt (GRN) for
    the expected PO with roll # / shade lot / actual GSM / dia and a
    scannable barcoded Roll ID per line.
    When `route_to_qc_hold` is truthy, lands rolls in `Incoming QC Hold`
    until QC Usage Decision release.
    """
    if isinstance(received_rolls, str):
        received_rolls = json.loads(received_rolls or "[]")
    received_rolls = received_rolls or []

    if not received_rolls:
        frappe.throw(frappe._("Nothing to receive — roll data is empty."))

    po = frappe.get_doc("Purchase Order", po_name)
    if po.docstatus == 2:
        frappe.throw(frappe._("Cannot receive goods against a cancelled PO."))

    from one_composite_erp.setup.store_setup import get_warehouse_by_zone

    target_wh = _fabric_store()
    if cint(route_to_qc_hold):
        qc_hold = get_warehouse_by_zone("Incoming QC Hold", company=po.company)
        if qc_hold:
            target_wh = qc_hold

    grn = frappe.new_doc("Purchase Receipt")
    grn.supplier = po.supplier
    grn.company = po.company
    grn.posting_date = today()
    grn.set_warehouse = target_wh
    grn.currency = po.currency
    grn.conversion_rate = flt(po.conversion_rate) or 1.0
    grn.custom_procurement_category = po.custom_procurement_category
    grn.custom_buyer_customer = po.custom_buyer_customer

    seq = 0
    for roll in received_rolls:
        po_row = next(
            (r for r in po.items if r.item_code == roll.get("item_code")), None
        )
        if not po_row:
            continue
        seq += 1
        barcoded_roll_id = roll.get("barcoded_roll_id") or (
            f"OCM-ROLL-{po.name.split('-')[-1]}-{seq:03d}-{today().replace('-', '')}"
        )
        grn.append("items", {
            "item_code": po_row.item_code,
            "qty": flt(roll.get("qty") or 0),
            "received_qty": flt(roll.get("qty") or 0),
            "uom": po_row.uom,
            "rate": flt(po_row.rate) or 0,
            "warehouse": target_wh,
            "purchase_order": po.name,
            "po_detail": po_row.name,
            "schedule_date": po_row.schedule_date,
            "custom_roll_no": roll.get("roll_no") or f"R{seq:03d}",
            "custom_shade_lot": roll.get("shade_lot") or "",
            "custom_actual_gsm": cint(roll.get("actual_gsm") or 0) or None,
            "custom_actual_dia_inch": flt(roll.get("actual_dia_inch") or 0) or None,
            "custom_barcoded_roll_id": barcoded_roll_id,
        })

    if not grn.get("items"):
        frappe.throw(frappe._("No matching PO items to receive."))

    grn.insert(ignore_permissions=True)
    grn.submit()

    # Roll the pipeline forward on the source PO
    frappe.db.set_value(
        "Purchase Order", po.name, "custom_pipeline_stage", "Partially Received",
        update_modified=True,
    )

    return {
        "status": "success",
        "grn": grn.name,
        "rolls": [
            {
                "item_code": i.item_code,
                "roll_no": i.custom_roll_no,
                "shade_lot": i.custom_shade_lot,
                "qty": flt(i.qty),
                "barcoded_roll_id": i.custom_barcoded_roll_id,
            }
            for i in grn.items
        ],
    }


@frappe.whitelist()
def issue_requisition_to_cutting(material_request):
    """1-tap Stock Entry (Material Issue) from the Fabric Store to Cutting."""
    mr = frappe.get_doc("Material Request", material_request)
    if mr.docstatus != 0 or mr.material_request_type != "Material Issue":
        frappe.throw(frappe._("Only draft Material Issue requisitions can be issued."))

    se = frappe.new_doc("Stock Entry")
    se.stock_entry_type = "Material Issue"
    se.company = mr.company
    se.posting_date = today()
    se.from_warehouse = _fabric_store()
    se.set("items", [])
    for row in mr.get("items", []):
        se.append("items", {
            "item_code": row.item_code,
            "qty": flt(row.qty),
            "s_warehouse": _fabric_store(),
            "uom": row.uom or "Nos",
            "material_request": mr.name,
            "material_request_item": row.name,
            "basic_rate": flt(
                frappe.db.get_value("Bin", {"item_code": row.item_code, "warehouse": _fabric_store()}, "valuation_rate")
            ) or 1.0,
        })

    se.insert(ignore_permissions=True)
    se.submit()

    return {"status": "success", "stock_entry": se.name, "mr": mr.name}


@frappe.whitelist()
def lookup_item_stock(query=None):
    """Physical Stock Count: quick barcode / item lookup across stores."""
    filters = {}
    if query:
        filters["item_code"] = ["like", f"%{query}%"]
    rows = frappe.get_all(
        "Bin",
        filters=filters,
        fields=["item_code", "warehouse", "actual_qty", "valuation_rate"],
        order_by="item_code",
        limit=40,
    )
    return {"items": rows}


@frappe.whitelist()
def adjust_stock_variance(item_code, warehouse, counted_qty, valuation_rate=None):
    """Physical variance adjustment via Stock Reconciliation (ORM)."""
    if not item_code or not warehouse:
        frappe.throw(frappe._("Item and Warehouse are required."))

    sr = frappe.new_doc("Stock Reconciliation")
    sr.company = frappe.db.get_value("Warehouse", warehouse, "company") or frappe.defaults.get_global_default("company")
    sr.posting_date = today()
    sr.append("items", {
        "item_code": item_code,
        "warehouse": warehouse,
        "qty": flt(counted_qty),
        "valuation_rate": flt(valuation_rate) if valuation_rate else None,
    })
    sr.insert(ignore_permissions=True)
    sr.submit()
    return {"status": "success", "stock_reconciliation": sr.name}
