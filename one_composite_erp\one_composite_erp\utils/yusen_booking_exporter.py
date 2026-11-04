# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import io
from collections import defaultdict
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import frappe
from frappe.utils import flt, cint

@frappe.whitelist()
def export_yusen_booking_excel(docname):
	"""
	Generates formatted Turnkey Vendor Booking Form Excel matching Yusen Logistics (BD) Ltd layout.
	Includes legal notices, red alert text for missing POs, invoice group subtotals, and signature block.
	"""
	doc = frappe.get_doc("Vessel Booking Request", docname)

	wb = openpyxl.Workbook()
	ws = wb.active
	ws.title = "Turnkey Booking Form"

	# Styles
	font_title = Font(name="Arial", size=14, bold=True, color="002060")
	font_header = Font(name="Arial", size=10, bold=True, color="FFFFFF")
	font_sub = Font(name="Arial", size=9, bold=True)
	font_regular = Font(name="Arial", size=9)
	font_missing = Font(name="Arial", size=9, bold=True, color="FF0000")
	font_subtotal = Font(name="Arial", size=9, bold=True, color="002060")
	font_grand = Font(name="Arial", size=10, bold=True, color="FFFFFF")

	fill_header = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
	fill_subtotal = PatternFill(start_color="DCE6F1", end_color="DCE6F1", fill_type="solid")
	fill_grand = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")

	border_thin = Border(
		left=Side(style='thin', color='D9D9D9'),
		right=Side(style='thin', color='D9D9D9'),
		top=Side(style='thin', color='D9D9D9'),
		bottom=Side(style='thin', color='D9D9D9')
	)

	# 1. Title & Notice Block
	ws.merge_cells("A1:T1")
	ws["A1"] = "YUSEN LOGISTICS (BD) LTD. — TURNKEY VENDOR BOOKING FORM"
	ws["A1"].font = font_title
	ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
	ws.row_dimensions[1].height = 25

	ws.merge_cells("A2:T2")
	ws["A2"] = "NOTICE: Complete all required fields. Any missing PO or E-Booking number must be rectified prior to cargo handover."
	ws["A2"].font = Font(name="Arial", size=8, italic=True, color="595959")
	ws["A2"].alignment = Alignment(horizontal="center", vertical="center")

	# 2. Header Metadata Info Block
	meta_fields = [
		("Vendor Name:", doc.vendor_name, "Vessel Cut-off:", str(doc.vessel_cutoff_date or "")),
		("Vendor Contact:", doc.vendor_contact_details, "Port of Loading:", doc.port_of_loading or "Chittagong, BD"),
		("Consignee:", doc.consignee, "Port of Entry:", doc.port_of_entry or "Houston, TX, USA"),
		("Forwarder:", doc.freight_forwarder, "Destination DC:", doc.destination_dc_code or "WAX"),
		("Business Unit:", doc.business_unit, "Ship Mode:", doc.ship_mode or "By Sea")
	]

	r_idx = 4
	for left_lbl, left_val, right_lbl, right_val in meta_fields:
		ws.cell(row=r_idx, column=1, value=left_lbl).font = font_sub
		ws.merge_cells(start_row=r_idx, start_column=2, end_row=r_idx, end_column=7)
		ws.cell(row=r_idx, column=2, value=left_val).font = font_regular

		ws.cell(row=r_idx, column=9, value=right_lbl).font = font_sub
		ws.merge_cells(start_row=r_idx, start_column=10, end_row=r_idx, end_column=15)
		ws.cell(row=r_idx, column=10, value=right_val).font = font_regular
		r_idx += 1

	r_idx += 1

	# 3. Table Column Headers
	headers = [
		"SL", "Draft Inv", "Bulk #", "Style (4D)", "KERP Style", "UTW / HBI PO #",
		"Packing Slip ASN", "Color", "Size", "Qty (Pcs)", "UOM", "Pcs/Ctn",
		"Cartons", "Wt/Ctn (kg)", "Gross Wt (kg)", "Ctn L (in)", "Ctn W (in)",
		"Ctn H (in)", "CBM", "E-Booking #", "DC"
	]

	header_row = r_idx
	for c_idx, h_text in enumerate(headers, 1):
		cell = ws.cell(row=header_row, column=c_idx, value=h_text)
		cell.font = font_header
		cell.fill = fill_header
		cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
		cell.border = border_thin
	ws.row_dimensions[header_row].height = 24

	r_idx += 1

	# Group items by draft_invoice_group
	grouped = defaultdict(list)
	for item in doc.items:
		group_key = item.draft_invoice_group or "Ungrouped"
		grouped[group_key].append(item)

	sl = 1
	for grp_name, items in grouped.items():
		grp_qty = 0
		grp_ctns = 0
		grp_wt = 0.0
		grp_cbm = 0.0

		for it in items:
			ws.cell(row=r_idx, column=1, value=sl).font = font_regular
			ws.cell(row=r_idx, column=2, value=it.draft_invoice_group or "").font = font_regular
			ws.cell(row=r_idx, column=3, value=it.kerp_bulk_no or "").font = font_regular
			ws.cell(row=r_idx, column=4, value=it.four_digit_style or "").font = font_regular
			ws.cell(row=r_idx, column=5, value=it.kerp_style or "").font = font_regular

			# PO Missing in bold red
			po_cell = ws.cell(row=r_idx, column=6, value=it.utw_po_no or "PO Missing")
			if "MISSING" in str(it.utw_po_no or "").upper():
				po_cell.font = font_missing
			else:
				po_cell.font = font_regular

			ws.cell(row=r_idx, column=7, value=it.packing_slip_id or "").font = font_regular
			ws.cell(row=r_idx, column=8, value=it.color_code or "ASST").font = font_regular
			ws.cell(row=r_idx, column=9, value=it.size_code or "ASST").font = font_regular

			qty = cint(it.qty_units)
			ws.cell(row=r_idx, column=10, value=qty).font = font_regular
			ws.cell(row=r_idx, column=11, value=it.uom_type or "EA").font = font_regular
			ws.cell(row=r_idx, column=12, value=cint(it.pcs_per_ctn)).font = font_regular

			ctns = cint(it.cartons)
			ws.cell(row=r_idx, column=13, value=ctns).font = font_regular
			ws.cell(row=r_idx, column=14, value=flt(it.wt_per_ctn_kg)).font = font_regular

			wt = flt(it.total_weight_kg)
			ws.cell(row=r_idx, column=15, value=wt).font = font_regular
			ws.cell(row=r_idx, column=16, value=flt(it.ctn_length_in)).font = font_regular
			ws.cell(row=r_idx, column=17, value=flt(it.ctn_width_in)).font = font_regular
			ws.cell(row=r_idx, column=18, value=flt(it.ctn_height_in)).font = font_regular

			cbm = flt(it.cbm)
			ws.cell(row=r_idx, column=19, value=cbm).font = font_regular

			# E-booking missing alert
			eb_cell = ws.cell(row=r_idx, column=20, value=it.online_ebooking_no or "PO Missing")
			if "MISSING" in str(it.online_ebooking_no or "").upper():
				eb_cell.font = font_missing
			else:
				eb_cell.font = font_regular

			ws.cell(row=r_idx, column=21, value=it.dc_code or "WAX").font = font_regular

			for col in range(1, 22):
				ws.cell(row=r_idx, column=col).border = border_thin
				if col in [1, 8, 9, 11, 21]:
					ws.cell(row=r_idx, column=col).alignment = Alignment(horizontal="center")
				elif col in [10, 12, 13, 14, 15, 16, 17, 18, 19]:
					ws.cell(row=r_idx, column=col).alignment = Alignment(horizontal="right")

			grp_qty += qty
			grp_ctns += ctns
			grp_wt += wt
			grp_cbm += cbm
			sl += 1
			r_idx += 1

		# Subtotal Row for Group
		ws.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=9)
		sub_cell = ws.cell(row=r_idx, column=1, value=f"Subtotal — {grp_name}")
		sub_cell.font = font_subtotal
		sub_cell.alignment = Alignment(horizontal="right", vertical="center")

		ws.cell(row=r_idx, column=10, value=grp_qty).font = font_subtotal
		ws.cell(row=r_idx, column=13, value=grp_ctns).font = font_subtotal
		ws.cell(row=r_idx, column=15, value=round(grp_wt, 2)).font = font_subtotal
		ws.cell(row=r_idx, column=19, value=round(grp_cbm, 3)).font = font_subtotal

		for col in range(1, 22):
			c = ws.cell(row=r_idx, column=col)
			c.fill = fill_subtotal
			c.border = border_thin

		r_idx += 1

	# Grand Total Row
	ws.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=9)
	gt_cell = ws.cell(row=r_idx, column=1, value="GRAND TOTAL")
	gt_cell.font = font_grand
	gt_cell.alignment = Alignment(horizontal="right", vertical="center")

	ws.cell(row=r_idx, column=10, value=cint(doc.total_qty_units)).font = font_grand
	ws.cell(row=r_idx, column=13, value=cint(doc.total_cartons)).font = font_grand
	ws.cell(row=r_idx, column=15, value=round(flt(doc.total_gross_weight_kg), 2)).font = font_grand
	ws.cell(row=r_idx, column=19, value=round(flt(doc.total_cbm), 3)).font = font_grand

	for col in range(1, 22):
		c = ws.cell(row=r_idx, column=col)
		c.fill = fill_grand
		c.border = border_thin

	r_idx += 3

	# Signature / Company Chop Block
	ws.cell(row=r_idx, column=2, value="Prepared By:").font = font_sub
	ws.cell(row=r_idx, column=6, value="Verified By:").font = font_sub
	ws.cell(row=r_idx, column=14, value="Authorized Signatory & Seal:").font = font_sub

	r_idx += 2
	ws.cell(row=r_idx, column=2, value="____________________").font = font_regular
	ws.cell(row=r_idx, column=6, value="____________________").font = font_regular
	ws.cell(row=r_idx, column=14, value="For ONE COMPOSITE MILLS LTD.").font = font_sub

	# Column widths
	for col in ws.columns:
		max_len = max(len(str(cell.value or '')) for cell in col)
		col_letter = get_column_letter(col[0].column)
		ws.column_dimensions[col_letter].width = max(max_len + 3, 10)

	bio = io.BytesIO()
	wb.save(bio)
	bio.seek(0)

	frappe.response['filename'] = f"Yusen_Booking_{doc.name}.xlsx"
	frappe.response['filecontent'] = bio.getvalue()
	frappe.response['type'] = 'binary'
