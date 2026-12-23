# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 17 Gap 3: Production Progress Board (/app/oneerp-production-board).

Closes the sewing/production visibility gap by Comrposing per-style progress:
    Planned (SO qty) -> Fabric Issued (live Material Issue MRs)
    -> Shipped (SO custom_shipped_qty) -> EX-FTY clock
"""

from collections import defaultdict, OrderedDict

import frappe
from frappe.utils import add_months, date_diff, getdate, today


@frappe.whitelist()
def get_production_board_data():
    rows = frappe.get_all(
        "Sales Order Item",
        filters={"docstatus": ["<", 2]},
        fields=[
            "name", "parent", "item_code", "qty",
            "custom_4_digit_style", "custom_5_digit_style",
            "custom_kerp_bulk_no", "custom_ex_fty_date",
            "custom_shipped_qty", "custom_balance_qty",
        ],
        order_by="custom_ex_fty_date asc, parent desc",
        limit_page_length=0,
    )
    so_map = {
        r.name: r for r in frappe.get_all(
            "Sales Order", fields=["name", "customer", "custom_factory_merchandiser", "custom_order_classification"],
            limit_page_length=0,
        )
    }

    # Live issued-to-cutting fabric lines per SO item
    mr_rows = frappe.get_all(
        "Material Request Item",
        filters={"parenttype": "Material Request"},
        fields=["parent", "custom_sales_order_item", "qty"],
    )
    mr_status = {
        m.name: m.status for m in frappe.get_all(
            "Material Request", fields=["name", "status"], limit_page_length=0
        )
    }
    issued_by_so_item = defaultdict(float)
    for m in mr_rows:
        status = mr_status.get(m.parent)
        if status in ("Issued", "Received", "Ordered"):
            issued_by_so_item[m.custom_sales_order_item] += frappe.utils.flt(m.qty)

    board = []
    for r in rows:
        so = so_map.get(r.parent)
        if not so:
            continue
        planned = frappe.utils.flt(r.qty)
        shipped = frappe.utils.flt(r.custom_shipped_qty)
        balance = frappe.utils.flt(r.custom_balance_qty if r.custom_balance_qty is not None else planned)
        fabric_kg = issued_by_so_item.get(r.name, 0.0)
        fabric_state = "Issued" if fabric_kg > 0 else "Not Requested"

        ex_fty = r.custom_ex_fty_date
        days = date_diff(ex_fty, getdate(today())) if ex_fty else None
        sewn_frac = min(shipped / planned, 1.0) if planned else 0

        board.append({
            "sales_order": r.parent,
            "customer": so.customer,
            "order_classification": (so.custom_order_classification or "BUYER").upper(),
            "merchandiser": so.custom_factory_merchandiser or "",
            "bulk_no": r.custom_kerp_bulk_no or "",
            "style": r.custom_5_digit_style or r.custom_4_digit_style or r.item_code,
            "planned": planned,
            "shipped": shipped,
            "balance": balance,
            "fabric_kg": round(fabric_kg, 1),
            "fabric_state": fabric_state,
            "progress_pct": round(sewn_frac * 100, 0),
            "ex_fty": ex_fty,
            "days_to_ex_fty": days,
            "at_risk": bool(balance > 0 and days is not None and days <= 21),
        })

    with_data = [b for b in board if b["planned"] > 0]
    shipped_pct = sum(min(b["shipped"], b["planned"]) for b in with_data) / max(sum(b["planned"] for b in with_data), 1) * 100

    # ---- P3: 6-month shipped-vs-planned trend by EX-FTY month ----
    month_start = getdate(today()).replace(day=1)
    buckets = OrderedDict()
    for i in range(5, -1, -1):
        m = add_months(month_start, -i)
        buckets[m.strftime("%Y-%m")] = {
            "label": m.strftime("%b %y"),
            "planned": 0.0,
            "shipped": 0.0,
        }
    for b in board:
        if not b.get("ex_fty"):
            continue
        key = str(b["ex_fty"])[:7]
        if key in buckets:
            buckets[key]["planned"] += b["planned"]
            buckets[key]["shipped"] += b["shipped"]
    trend = [
        {**v, "planned": round(v["planned"], 0), "shipped": round(v["shipped"], 0)}
        for v in buckets.values()
    ]

    return {
        "kpis": {
            "styles": len(with_data),
            "buyer_styles": len([b for b in with_data if b["order_classification"] != "SUB"]),
            "sub_styles": len([b for b in with_data if b["order_classification"] == "SUB"]),
            "at_risk": len([b for b in with_data if b["at_risk"]]),
            "avg_progress_pct": round(shipped_pct, 0),
            "fabric_issued_styles": len([b for b in with_data if b["fabric_state"] == "Issued"]),
        },
        "rows": with_data,
        "trend": trend,
    }
