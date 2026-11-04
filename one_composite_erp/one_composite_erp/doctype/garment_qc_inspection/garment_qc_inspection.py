# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt, today


class GarmentQCInspection(Document):
	def validate(self):
		if not self.inspection_date:
			self.inspection_date = today()
		if not self.inspected_by:
			self.inspected_by = frappe.session.user

		if self.inspection_type == "4-Point Fabric System":
			self.compute_4_point_score()
		else:
			self.compute_aql_verdict()

		if self.verdict:
			self.status = "Completed"

	def compute_4_point_score(self):
		"""
		4-Point Fabric Inspection System:
		  area (sq yd) = roll_length_yd x roll_width_inch / 36
		  total points = 1xp1 + 2xp2 + 3xp3 + 4xp4
		  score = total / area x 100  ->  PASSED if <= 28 points/100 sq yd
		Also checks GSM variance against the fabric standard.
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

		self.verdict = "PASSED" if self.score_per_100_sq_yd <= 28 else "FAILED"

		# GSM variance check
		if self.gsm_standard and self.gsm_actual:
			self.gsm_variance_pct = round(
				(flt(self.gsm_actual) - flt(self.gsm_standard)) / flt(self.gsm_standard) * 100.0, 2
			)
		else:
			self.gsm_variance_pct = 0

	def compute_aql_verdict(self):
		"""AQL Trim/Packing: PASSED when defects found <= AQL max allowed."""
		self.area_sq_yd = 0
		self.score_per_100_sq_yd = 0
		self.defect_points_total = flt(self.aql_defects_found)
		if self.aql_max_allowed:
			self.verdict = "PASSED" if flt(self.aql_defects_found) <= flt(self.aql_max_allowed) else "FAILED"
		else:
			self.verdict = "PASSED"
