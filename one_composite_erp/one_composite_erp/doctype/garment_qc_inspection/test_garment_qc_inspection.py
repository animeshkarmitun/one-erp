# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""Phase C Verification: OCML ASTM 4-Point Grading + Legacy compatibility."""

import frappe
from frappe.tests.utils import FrappeTestCase


class TestGarmentQCInspection(FrappeTestCase):
    def _make_inspection(self, **kwargs):
        doc = frappe.new_doc("Garment QC Inspection")
        doc.inspection_type = kwargs.pop("inspection_type", "4-Point Fabric System")
        doc.fabric_code = kwargs.pop("fabric_code", "KNT1001")
        doc.update(kwargs)
        doc.insert(ignore_permissions=True)
        return doc

    def test_4_point_pass_math(self):
        """100 sq yd roll with 12 total points -> score 12 -> Grade A / PASSED."""
        doc = self._make_inspection(
            roll_length_yd=100,
            roll_width_inch=36,
            defect_points_1=8,
            defect_points_2=2,
            gsm_standard=145,
            gsm_actual=145,
        )
        self.assertEqual(doc.area_sq_yd, 100.0)
        self.assertEqual(doc.defect_points_total, 12)
        self.assertEqual(doc.score_per_100_sq_yd, 12.0)
        self.assertEqual(doc.qc_grade, "Grade A")
        self.assertEqual(doc.verdict, "PASSED")
        self.assertEqual(doc.status, "Completed")
        self.assertEqual(doc.gsm_pass, 1)

    def test_4_point_grade_b_hold(self):
        """23 points over 100 sq yd -> Grade B / GRADE B HOLD (requires Q.A.M)."""
        doc = self._make_inspection(
            roll_length_yd=100,
            roll_width_inch=36,
            defect_points_1=15,
            defect_points_2=4,  # 15 + 8 = 23
            gsm_standard=145,
            gsm_actual=142,  # -2.07% within +/-5%
        )
        self.assertEqual(doc.score_per_100_sq_yd, 23.0)
        self.assertEqual(doc.qc_grade, "Grade B")
        self.assertEqual(doc.verdict, "GRADE B HOLD")

    def test_4_point_fail_math(self):
        """45 points over 100 sq yd -> 45 > 25 -> Fail / FAILED + escalated."""
        doc = self._make_inspection(
            roll_length_yd=100,
            roll_width_inch=36,
            defect_points_1=10,
            defect_points_2=5,
            defect_points_3=3,
            defect_points_4=4,  # 45
            gsm_standard=145,
            gsm_actual=138,  # -4.83% within +/-5%
        )
        self.assertEqual(doc.defect_points_total, 45)
        self.assertEqual(doc.score_per_100_sq_yd, 45.0)
        self.assertEqual(doc.qc_grade, "Fail")
        self.assertEqual(doc.verdict, "FAILED")
        self.assertAlmostEqual(doc.gsm_variance_pct, -4.83, places=2)

    def test_gsm_out_of_tolerance_fails(self):
        """Even with 0 defect points, GSM variance > +/-5% fails."""
        doc = self._make_inspection(
            roll_length_yd=100,
            roll_width_inch=36,
            defect_points_1=0,
            gsm_standard=150,
            gsm_actual=135,  # -10%
        )
        self.assertEqual(doc.gsm_pass, 0)
        self.assertEqual(doc.verdict, "FAILED")
        self.assertEqual(doc.qc_grade, "Fail")

    def test_aql_verdict(self):
        """AQL: defects 4 <= max allowed 5 -> PASSED; 7 > 5 -> FAILED."""
        doc = self._make_inspection(
            inspection_type="AQL Trim/Packing Inspection",
            aql_sample_size=125,
            aql_defects_found=4,
            aql_max_allowed=5,
        )
        self.assertEqual(doc.verdict, "PASSED")

        doc2 = self._make_inspection(
            inspection_type="AQL Trim/Packing Inspection",
            aql_sample_size=125,
            aql_defects_found=7,
            aql_max_allowed=5,
        )
        self.assertEqual(doc2.verdict, "FAILED")

    def test_legacy_threshold_compatibility(self):
        """Legacy (<=28) mode preserves pre-visit 27.93 -> PASSED behavior."""
        doc = self._make_inspection(
            grading_standard="Legacy (<=28)",
            roll_length_yd=120,
            roll_width_inch=58,  # 193.33 sq yd
            defect_points_1=54,  # 27.93 pts
        )
        self.assertAlmostEqual(doc.area_sq_yd, 193.33, places=2)
        self.assertAlmostEqual(doc.score_per_100_sq_yd, 27.93, places=2)
        self.assertEqual(doc.verdict, "PASSED")
