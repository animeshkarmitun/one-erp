# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
Garment QC Inspection — ASTM D5430 4-Point + OCML Escalation & Quarantine SOP.

OCML ASTM 4-Point Grading:
  - 0–20.0   points / 100 sq yd  -> Grade A  (PASSED)
  - 20.01–25 points / 100 sq yd  -> Grade B  (GRADE B HOLD — requires Q.A.M sign-off)
  - > 25.0   points / 100 sq yd  -> Fail     (FAILED -> Escalation: 10% -> +10% -> 100% Quarantine)

GSM Tolerance: +/- 5% (configurable via `gsm_tolerance_pct`).
Lab Failure (Color Fastness = Fail) or GSM out-of-tolerance triggers FAILED verdict.
"""
import frappe
from frappe.model.document import Document
from frappe.utils import flt, cint, today

from one_composite_erp.one_composite_erp.utils.signoff import (
    append_digital_signoff,
    assert_segregation_of_duties,
)


class GarmentQCInspection(Document):
    def validate(self):
        if not self.inspection_date:
            self.inspection_date = today()
        if not self.inspected_by:
            self.inspected_by = frappe.session.user
        if not self.company:
            self.company = frappe.defaults.get_global_default("company")

        if self.inspection_type == "4-Point Fabric System":
            self.compute_4_point_score()
        else:
            self.compute_aql_verdict()

        if self.verdict == "FAILED":
            if not cint(self.failure_count):
                self.failure_count = 1
            if self.sampling_stage == "Stage 3: 100% Quarantine" or cint(self.failure_count) >= 2:
                self.status = "Quarantined"
                if self.quarantine_status in (None, "", "None"):
                    self.quarantine_status = "Quarantined"
            else:
                self.status = "Escalated (+10%)"
        elif self.verdict == "GRADE B HOLD":
            self.status = "Completed"
        elif self.verdict:
            self.status = "Completed"

    def compute_4_point_score(self):
        """
        4-Point Fabric Inspection System:
          area (sq yd) = roll_length_yd x roll_width_inch / 36
          total points = 1xp1 + 2xp2 + 3xp3 + 4xp4
          score = total / area x 100
        """
        self.area_sq_yd = round(flt(self.roll_length_yd) * flt(self.roll_width_inch) / 36.0, 2)
        self.defect_points_total = (
            flt(self.defect_points_1) * 1
            + flt(self.defect_points_2) * 2
            + flt(self.defect_points_3) * 3
            + flt(self.defect_points_4) * 4
        )

        if self.area_sq_yd and self.area_sq_yd > 0:
            self.score_per_100_sq_yd = round(
                flt(self.defect_points_total) / flt(self.area_sq_yd) * 100.0, 2
            )
        else:
            self.score_per_100_sq_yd = 0

        # GSM variance & +/- tolerance check (default +/- 5%)
        tolerance = flt(self.gsm_tolerance_pct) if self.gsm_tolerance_pct is not None else 5.0
        if self.gsm_standard and self.gsm_actual:
            self.gsm_variance_pct = round(
                (flt(self.gsm_actual) - flt(self.gsm_standard)) / flt(self.gsm_standard) * 100.0, 2
            )
            self.gsm_pass = 1 if abs(self.gsm_variance_pct) <= tolerance else 0
        else:
            self.gsm_variance_pct = 0
            self.gsm_pass = 1

        lab_failed = (
            self.color_fastness_wash == "Fail"
            or self.color_fastness_rubbing == "Fail"
            or not bool(self.gsm_pass)
        )

        if (self.grading_standard or "OCML ASTM 4-Point") == "Legacy (<=28)":
            self.qc_grade = "Grade A" if self.score_per_100_sq_yd <= 28 else "Fail"
            self.verdict = "PASSED" if (self.score_per_100_sq_yd <= 28 and not lab_failed) else "FAILED"
            return

        # OCML ASTM 4-Point SOP: 1-20 = Grade A, 21-25 = Grade B, >25 = Fail
        if lab_failed or self.score_per_100_sq_yd > 25:
            self.qc_grade = "Fail"
            self.verdict = "FAILED"
        elif self.score_per_100_sq_yd > 20:
            self.qc_grade = "Grade B"
            self.verdict = "GRADE B HOLD"
        else:
            self.qc_grade = "Grade A"
            self.verdict = "PASSED"

    def compute_aql_verdict(self):
        """AQL Trim/Packing: PASSED when defects found <= AQL max allowed."""
        self.area_sq_yd = 0
        self.score_per_100_sq_yd = 0
        self.defect_points_total = flt(self.aql_defects_found)
        self.gsm_pass = 1
        if self.aql_max_allowed:
            passed = flt(self.aql_defects_found) <= flt(self.aql_max_allowed)
            self.verdict = "PASSED" if passed else "FAILED"
            self.qc_grade = "Grade A" if passed else "Fail"
        else:
            self.verdict = "PASSED"
            self.qc_grade = "Grade A"


@frappe.whitelist()
def record_escalation_failure(qc_name, remarks=""):
    """
    SOP Escalation Rule:
      1st failure -> Stage 2 (+10% lot check)
      2nd failure -> Stage 3 (100% Inspection & Quarantine Room lock)
    """
    doc = frappe.get_doc("Garment QC Inspection", qc_name)
    doc.failure_count = cint(doc.failure_count) + 1
    if doc.failure_count == 1:
        doc.sampling_stage = "Stage 2: +10%"
        doc.status = "Escalated (+10%)"
        doc.quarantine_status = "None"
    else:
        doc.sampling_stage = "Stage 3: 100% Quarantine"
        doc.status = "Quarantined"
        doc.quarantine_status = "Quarantined"
    if remarks:
        doc.qc_remarks = (doc.qc_remarks + "\n" if doc.qc_remarks else "") + remarks
    doc.save(ignore_permissions=True)
    return {
        "name": doc.name,
        "failure_count": doc.failure_count,
        "sampling_stage": doc.sampling_stage,
        "quarantine_status": doc.quarantine_status,
    }


@frappe.whitelist()
def dispose_quarantine_lot(qc_name, disposition, remarks=""):
    """
    QA Manager Sign-Off Gate for Grade B Concession / Return to Mill /
    Non-Conforming Disposition.
    - Enforces SoD (QC Inspector cannot self-approve Q.A.M concession).
    - `Return to Mill` requires BOTH `supplier_email_trail` and `return_challan_file`.
    """
    doc = frappe.get_doc("Garment QC Inspection", qc_name)
    assert_segregation_of_duties(doc.inspected_by, f"Quarantine Disposition: {disposition}")

    if disposition == "Return to Mill":
        if not doc.supplier_email_trail or not doc.return_challan_file:
            frappe.throw(
                frappe._(
                    "Return to Mill requires both 'Supplier Email Trail' and "
                    "'Return Challan' attachments before disposal."
                )
            )
        doc.quarantine_status = "Return to Mill"
        decision = "Approved"
    elif disposition == "Non-Conforming":
        doc.quarantine_status = "Non-Conforming"
        decision = "Rejected"
    elif disposition == "Grade B Release":
        doc.quarantine_status = "Released"
        doc.verdict = "PASSED"
        doc.status = "Completed"
        decision = "Concession Approved"
    else:
        frappe.throw(frappe._("Invalid disposition: {0}").format(disposition))

    append_digital_signoff(
        doc,
        "digital_signoffs",
        step_code=f"QAM-{disposition}",
        required_roles=["Factory QA Manager"],
        decision=decision,
        remarks=remarks,
    )
    doc.save(ignore_permissions=True)
    return {
        "name": doc.name,
        "quarantine_status": doc.quarantine_status,
        "verdict": doc.verdict,
    }


@frappe.whitelist()
def mark_reinhouse_for_retest(qc_name, reinhouse_challan_file):
    """Force returned-to-mill fabric back into mandatory re-testing."""
    if not reinhouse_challan_file:
        frappe.throw(frappe._("Re-Inhouse Challan file is required to trigger re-test."))
    doc = frappe.get_doc("Garment QC Inspection", qc_name)
    doc.reinhouse_challan_file = reinhouse_challan_file
    doc.quarantine_status = "Re-Test Required"
    doc.sampling_stage = "Stage 1: 10%"
    doc.status = "Pending"
    doc.save(ignore_permissions=True)
    return {"name": doc.name, "quarantine_status": doc.quarantine_status}
