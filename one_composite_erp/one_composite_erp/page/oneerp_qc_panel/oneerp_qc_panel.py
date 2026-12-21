# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

"""
Prompt 16: QC 4-Point Fabric & AQL Inspection Panel APIs (`/app/oneerp-qc-panel`).

  - Pending GRN Inspections (submitted GRN fabric rolls without QC)
  - 1-screen 4-Point defect-scoring calculator (+1/+2/+3/+4 tablet taps)
    -> creates a completed Garment QC Inspection with auto verdict
  - Today's QC Results (PASSED vs FAILED)
"""
import frappe
from frappe.utils import flt, today, getdate

from one_composite_erp.one_composite_erp.doctype.garment_qc_inspection.garment_qc_inspection import (
    GarmentQCInspection,
)


@frappe.whitelist()
def get_qc_panel_data():
    """One-call payload for the tablet QC panel."""

    # ---- Pending GRN inspections: submitted GRN rolls without a QC record ----
    grns = frappe.get_all(
        "Purchase Receipt",
        filters={"docstatus": 1},
        fields=["name", "supplier", "posting_date"],
        order_by="posting_date desc",
        limit=30,
    )
    inspected_keys = {
        (q.purchase_receipt, q.purchase_receipt_item)
        for q in frappe.get_all(
            "Garment QC Inspection",
            filters={"purchase_receipt": ["is", "set"]},
            fields=["purchase_receipt", "purchase_receipt_item"],
        )
    }

    pending = []
    for grn in grns:
        for item in frappe.get_all(
            "Purchase Receipt Item",
            filters={"parent": grn.name, "custom_barcoded_roll_id": ["is", "set"]},
            fields=[
                "name", "item_code", "qty", "uom", "warehouse",
                "custom_roll_no", "custom_shade_lot", "custom_actual_gsm",
                "custom_actual_dia_inch", "custom_barcoded_roll_id",
            ],
        ):
            if (grn.name, item.name) in inspected_keys:
                continue
            fabric = item.item_code
            fabric_meta = frappe.db.get_value(
                "Fabric Master", fabric, ["gsm", "fabrication_description"], as_dict=True
            )
            pending.append({
                "grn": grn.name,
                "grn_item": item.name,
                "supplier": grn.supplier,
                "item_code": item.item_code,
                "fabric_code": fabric,
                "qty": flt(item.qty),
                "roll_no": item.custom_roll_no or "",
                "shade_lot": item.custom_shade_lot or "",
                "actual_gsm": item.custom_actual_gsm,
                "actual_dia_inch": item.custom_actual_dia_inch,
                "barcoded_roll_id": item.custom_barcoded_roll_id,
                "standard_gsm": fabric_meta.gsm if fabric_meta else None,
                "fabrication": fabric_meta.fabrication_description if fabric_meta else "",
            })

    # ---- Today's QC results ----
    results = frappe.get_all(
        "Garment QC Inspection",
        filters={"inspection_date": today()},
        fields=[
            "name", "inspection_type", "fabric_code", "roll_no", "verdict",
            "qc_grade", "sampling_stage", "d65_shade_band", "quarantine_status",
            "score_per_100_sq_yd", "defect_points_total", "gsm_variance_pct", "supplier",
        ],
        order_by="creation desc",
        limit_page_length=0,
    )
    passed = sum(1 for r in results if r.verdict == "PASSED")
    grade_b = sum(1 for r in results if r.verdict == "GRADE B HOLD")
    failed = sum(1 for r in results if r.verdict == "FAILED")
    quarantined = sum(1 for r in results if r.quarantine_status == "Quarantined")

    return {
        "pending_inspections": pending,
        "today_results": results,
        "today": {
            "passed": passed,
            "grade_b": grade_b,
            "failed": failed,
            "quarantined": quarantined,
            "total": len(results),
        },
    }


@frappe.whitelist()
def submit_qc_inspection(inspection=None):
    """
    Calculator modal save: creates a completed Garment QC Inspection with
    the auto-computed 4-point score / AQL verdict (ORM only).
    """
    if isinstance(inspection, str):
        inspection = frappe.parse_json(inspection)
    inspection = inspection or {}

    fields = {
        "inspection_type", "purchase_receipt", "purchase_receipt_item", "supplier",
        "fabric_code", "roll_no", "shade_lot", "d65_shade_band",
        "gsm_standard", "gsm_actual", "gsm_tolerance_pct",
        "dia_standard", "dia_actual_inch", "roll_length_yd", "roll_width_inch",
        "defect_points_1", "defect_points_2", "defect_points_3", "defect_points_4",
        "color_fastness_wash", "color_fastness_rubbing",
        "aql_sample_size", "aql_defects_found", "aql_max_allowed", "qc_remarks",
    }
    payload = {k: inspection.get(k) for k in fields if inspection.get(k) is not None}

    doc = frappe.new_doc("Garment QC Inspection")
    doc.update(payload)
    doc.inspection_date = today()
    doc.inspected_by = frappe.session.user
    doc.status = "Completed"
    doc.insert(ignore_permissions=True)

    return {
        "status": "success",
        "inspection": doc.name,
        "verdict": doc.verdict,
        "score_per_100_sq_yd": doc.score_per_100_sq_yd,
        "defect_points_total": doc.defect_points_total,
        "gsm_variance_pct": doc.gsm_variance_pct,
    }
