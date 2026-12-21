# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""Phase C Verification: Batch Card Weight Loss %, Escalation & Quarantine SOP."""

import frappe
from frappe.tests.utils import FrappeTestCase

from one_composite_erp.one_composite_erp.doctype.garment_qc_inspection.garment_qc_inspection import (
    dispose_quarantine_lot,
    mark_reinhouse_for_retest,
    record_escalation_failure,
)


class TestQuarantineAnd4PointSOP(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def _ensure_fabric(self, code="KNT-QC-01"):
        if not frappe.db.exists("Fabric Master", code):
            fm = frappe.new_doc("Fabric Master")
            fm.fabric_code = code
            fm.fabric_category = "Knit"
            fm.gsm = 150
            fm.insert(ignore_permissions=True)
        return code

    def test_batch_card_weight_loss_and_barcodes(self):
        fabric = self._ensure_fabric()
        card = frappe.new_doc("Fabric Batch Card")
        card.lot_no = "LOT-TEST-99"
        card.fabric_code = fabric
        card.append("rolls", {"roll_no": "R1", "grey_weight_kg": 500, "finished_weight_kg": 465})
        card.append("rolls", {"roll_no": "R2", "grey_weight_kg": 500, "finished_weight_kg": 465})
        card.insert(ignore_permissions=True)
        self.assertEqual(card.roll_count, 2)
        self.assertEqual(card.grey_weight_kg, 1000.0)
        self.assertEqual(card.finished_weight_kg, 930.0)
        self.assertAlmostEqual(card.weight_loss_pct, 7.0, places=2)
        self.assertTrue(card.rolls[0].barcoded_roll_id.startswith("OCM-LOT-LOT-TEST-99"))

    def test_escalation_and_quarantine_return_to_mill(self):
        fabric = self._ensure_fabric()
        qc = frappe.new_doc("Garment QC Inspection")
        qc.inspection_type = "4-Point Fabric System"
        qc.fabric_code = fabric
        qc.roll_length_yd = 100
        qc.roll_width_inch = 36
        qc.defect_points_4 = 10  # 40 pts -> FAIL
        qc.insert(ignore_permissions=True)
        self.assertEqual(qc.verdict, "FAILED")

        # 2nd failure locks lot into Stage 3 Quarantine
        res = record_escalation_failure(qc.name, remarks="2nd sample failed")
        self.assertEqual(res["sampling_stage"], "Stage 3: 100% Quarantine")
        self.assertEqual(res["quarantine_status"], "Quarantined")

        # Return to Mill must fail without email + return challan attachments
        with self.assertRaises(frappe.ValidationError):
            dispose_quarantine_lot(qc.name, "Return to Mill", remarks="No docs")

        # Attach both docs -> succeeds
        frappe.db.set_value("Garment QC Inspection", qc.name, {
            "supplier_email_trail": "/files/email_trail.pdf",
            "return_challan_file": "/files/return_challan.pdf",
        })
        res2 = dispose_quarantine_lot(qc.name, "Return to Mill", remarks="Approved return")
        self.assertEqual(res2["quarantine_status"], "Return to Mill")

        # Re-inhouse forces re-test
        res3 = mark_reinhouse_for_retest(qc.name, "/files/reinhouse_challan.pdf")
        self.assertEqual(res3["quarantine_status"], "Re-Test Required")
