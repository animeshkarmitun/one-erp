# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import math
import frappe
from frappe.model.document import Document
from frappe.utils import flt, cint

class VesselBookingRequest(Document):
	def validate(self):
		self.calculate_totals()

	def calculate_totals(self):
		total_qty = 0
		total_cartons = 0
		total_gross_wt = 0.0
		total_net_wt = 0.0
		total_cbm = 0.0

		for item in self.items:
			qty = cint(item.qty_units)
			pcs_ctn = cint(item.pcs_per_ctn) or 24

			# Cartons = ceil(qty / pcs_per_ctn)
			cartons = math.ceil(qty / pcs_ctn) if pcs_ctn > 0 else 0
			item.cartons = cartons

			# Weight calculations
			wt_per_ctn = flt(item.wt_per_ctn_kg)
			item.total_weight_kg = flt(cartons * wt_per_ctn, 2)

			net_wt_per_ctn = flt(item.net_wt_per_ctn_kg)
			item.total_net_weight_kg = flt(cartons * net_wt_per_ctn, 2)

			# Exact CBM formula: ((L * W * H) / 1728 / 35.32) * cartons
			length = flt(item.ctn_length_in) or 27.0
			width = flt(item.ctn_width_in) or 15.0
			height = flt(item.ctn_height_in) or 16.0

			item_cbm = ((length * width * height) / 1728.0 / 35.32) * cartons
			item.cbm = flt(item_cbm, 3)

			# Auto-flag PO Missing
			if not item.utw_po_no:
				item.utw_po_no = "PO Missing"
			if not item.online_ebooking_no:
				item.online_ebooking_no = "PO Missing"

			total_qty += qty
			total_cartons += cartons
			total_gross_wt += item.total_weight_kg
			total_net_wt += item.total_net_weight_kg
			total_cbm += item.cbm

		self.total_qty_units = total_qty
		self.total_cartons = total_cartons
		self.total_gross_weight_kg = flt(total_gross_wt, 2)
		self.total_net_weight_kg = flt(total_net_wt, 2)
		self.total_cbm = flt(total_cbm, 3)
