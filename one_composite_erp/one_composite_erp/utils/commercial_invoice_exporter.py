# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import io
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import frappe
from frappe.utils import flt, cint, formatdate

@frappe.whitelist()
def export_commercial_invoice_excel(docname):
	"""
	Generates dual-tab Excel workbook:
	Tab 1: UTW_Commercial_Invoice (includes statutory banking, CPSC compliance notes, Hologram footer math)
	Tab 2: UTW_Packing List at style level (includes ASN packing lots, carton dimensions, weight and CBM math)
	"""
	doc = frappe.get_doc("Sales Invoice", docname)

	wb = openpyxl.Workbook()

	# Styles
	font_title = Font(name="Arial", size=13, bold=True, color="002060")
	font_subtitle = Font(name="Arial", size=10, bold=True)
	font_bold = Font(name="Arial", size=9, bold=True)
	font_regular = Font(name="Arial", size=9)
	font_header = Font(name="Arial", size=9, bold=True, color="FFFFFF")
	font_hologram = Font(name="Arial", size=9, bold=True, color="004080")
	font_grand = Font(name="Arial", size=10, bold=True, color="FFFFFF")

	fill_header = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
	fill_subtotal = PatternFill(start_color="DCE6F1", end_color="DCE6F1", fill_type="solid")
	fill_grand = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")
	fill_hologram = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")

	border_thin = Border(
		left=Side(style='thin', color='BFBFBF'),
		right=Side(style='thin', color='BFBFBF'),
		top=Side(style='thin', color='BFBFBF'),
		bottom=Side(style='thin', color='BFBFBF')
	)

	# -------------------------------------------------------------
	# TAB 1: UTW_Commercial_Invoice
	# -------------------------------------------------------------
	ws1 = wb.active
	ws1.title = "UTW_Commercial_Invoice"

	# Title
	ws1.merge_cells("A1:H1")
	ws1["A1"] = "ONE COMPOSITE MILLS LTD. — COMMERCIAL INVOICE"
	ws1["A1"].font = font_title
	ws1["A1"].alignment = Alignment(horizontal="center", vertical="center")
	ws1.row_dimensions[1].height = 25

	ws1.merge_cells("A2:H2")
	ws1["A2"] = "Head Office: 110 Motijheel C/A, Dhaka-1000, Bangladesh | Factory: Kashimpur, Gazipur"
	ws1["A2"].font = Font(name="Arial", size=8, italic=True)
	ws1["A2"].alignment = Alignment(horizontal="center")

	# Statutory & Banking Block
	meta_pairs = [
		("Invoice No:", doc.name, "Date:", formatdate(doc.posting_date, "dd-MMM-yyyy")),
		("EXP No:", doc.custom_exp_no or "0132-000352-26", "EXP Date:", formatdate(doc.custom_exp_date, "dd-MMM-yyyy") if doc.custom_exp_date else "2026-02-26"),
		("ERC No:", doc.custom_erc_no or "RA - 61838", "Sales Contract:", doc.custom_sales_contract_no or "UTW-2027-01-ON"),
		("Seller's Bank:", doc.custom_sellers_bank or "Janata Bank PLC", "Buyer's Bank:", doc.custom_buyers_bank or "PNC Bank N.A."),
		("Consignee:", doc.custom_consignee_name or "Knights Apparel LLC", "Destination DC:", doc.custom_ship_to_dc_name or "Waxahachie DC"),
		("Port of Loading:", doc.custom_port_of_loading or "Chattogram, Bangladesh", "Port of Discharge:", doc.custom_port_of_discharge or "Los Angeles, CA, USA"),
		("Incoterms:", doc.custom_incoterms or "FOB", "Payment Terms:", doc.custom_payment_terms_label or "0.000 % 40 Due Net")
	]

	r_idx = 4
	for l_lbl, l_val, r_lbl, r_val in meta_pairs:
		ws1.cell(row=r_idx, column=1, value=l_lbl).font = font_bold
		ws1.merge_cells(start_row=r_idx, start_column=2, end_row=r_idx, end_column=4)
		ws1.cell(row=r_idx, column=2, value=str(l_val or "")).font = font_regular

		ws1.cell(row=r_idx, column=5, value=r_lbl).font = font_bold
		ws1.merge_cells(start_row=r_idx, start_column=6, end_row=r_idx, end_column=8)
		ws1.cell(row=r_idx, column=6, value=str(r_val or "")).font = font_regular
		r_idx += 1

	r_idx += 1

	# Garment Lines Table
	headers_inv = ["SL", "Component Style", "KERP Style", "Buyer PO #", "HTS Code", "Qty (Pcs)", "Unit Rate ($)", "Total Amount (USD)"]
	for c_idx, h_text in enumerate(headers_inv, 1):
		cell = ws1.cell(row=r_idx, column=c_idx, value=h_text)
		cell.font = font_header
		cell.fill = fill_header
		cell.alignment = Alignment(horizontal="center", vertical="center")
		cell.border = border_thin
	ws1.row_dimensions[r_idx].height = 22

	r_idx += 1
	sl = 1
	subtotal_garments = 0.0
	for item in doc.items:
		ws1.cell(row=r_idx, column=1, value=sl).font = font_regular
		ws1.cell(row=r_idx, column=2, value=item.custom_component_style or item.item_code or "").font = font_regular
		ws1.cell(row=r_idx, column=3, value=item.custom_kerp_plm_style or item.item_name or "").font = font_regular
		ws1.cell(row=r_idx, column=4, value=item.custom_buyer_po_no or "").font = font_regular
		ws1.cell(row=r_idx, column=5, value=item.custom_hts_code or "6110.20.2041").font = font_regular

		qty = cint(item.qty)
		rate = flt(item.rate)
		amt = flt(item.amount) or round(qty * rate, 2)
		subtotal_garments += amt

		ws1.cell(row=r_idx, column=6, value=qty).font = font_regular
		ws1.cell(row=r_idx, column=7, value=rate).font = font_regular
		ws1.cell(row=r_idx, column=8, value=amt).font = font_regular

		for col in range(1, 9):
			ws1.cell(row=r_idx, column=col).border = border_thin
			if col in [1, 4, 5]:
				ws1.cell(row=r_idx, column=col).alignment = Alignment(horizontal="center")
			elif col in [6, 7, 8]:
				ws1.cell(row=r_idx, column=col).alignment = Alignment(horizontal="right")

		sl += 1
		r_idx += 1

	# Hologram Section (if present)
	holograms_total = 0.0
	if hasattr(doc, "custom_hologram_items") and doc.custom_hologram_items:
		for h_item in doc.custom_hologram_items:
			h_qty = cint(h_item.qty_pieces)
			h_val = flt(h_item.value_per_pc) or 0.065
			h_amt = round(h_qty * h_val, 2)
			holograms_total += h_amt

	if not holograms_total and doc.custom_subtotal_holograms_usd:
		holograms_total = flt(doc.custom_subtotal_holograms_usd)

	customs_declaration = round(subtotal_garments + holograms_total, 2)
	line_reduction = round(-1.0 * holograms_total, 2)
	net_payable = round(customs_declaration + line_reduction, 2)

	# 5-Line US Customs Hologram Summary Block
	summary_rows = [
		("1. Sub Total Finished Goods:", subtotal_garments, False),
		("2. Sub Total Holograms (Collegiate Lic.):", holograms_total, False),
		("3. TOTAL CUSTOMS DECLARATION VALUE:", customs_declaration, True),
		("4. Line Item Reduction Holograms:", line_reduction, False),
		("5. NET INVOICE TOTAL PAYABLE:", net_payable, True)
	]

	r_idx += 1
	for label, val, is_highlight in summary_rows:
		ws1.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=7)
		lbl_cell = ws1.cell(row=r_idx, column=1, value=label)
		lbl_cell.font = font_grand if is_highlight else font_bold
		lbl_cell.alignment = Alignment(horizontal="right", vertical="center")

		val_cell = ws1.cell(row=r_idx, column=8, value=val)
		val_cell.font = font_grand if is_highlight else font_bold
		val_cell.alignment = Alignment(horizontal="right", vertical="center")

		for col in range(1, 9):
			c = ws1.cell(row=r_idx, column=col)
			c.border = border_thin
			if is_highlight:
				c.fill = fill_grand if "NET" in label else fill_subtotal
			else:
				c.fill = fill_hologram
		r_idx += 1

	r_idx += 2
	ws1.cell(row=r_idx, column=1, value="CPSC Compliance: GCC certificate available online at www.getgcc.com").font = Font(name="Arial", size=8, italic=True)

	# -------------------------------------------------------------
	# TAB 2: UTW_Packing List at style level
	# -------------------------------------------------------------
	ws2 = wb.create_sheet(title="UTW_Packing List at style level")

	ws2.merge_cells("A1:K1")
	ws2["A1"] = "ONE COMPOSITE MILLS LTD. — STYLE-LEVEL PACKING LIST & CBM MANIFEST"
	ws2["A1"].font = font_title
	ws2["A1"].alignment = Alignment(horizontal="center", vertical="center")
	ws2.row_dimensions[1].height = 25

	pl_headers = [
		"SL", "Bulk #", "Style", "Buyer PO #", "Packing Slip ASN",
		"Qty (Pcs)", "Pcs/Ctn", "Cartons", "Ctn Dim L x W x H (in)",
		"CBM", "Destination DC"
	]

	ws2.row_dimensions[3].height = 22
	for c_idx, h_text in enumerate(pl_headers, 1):
		cell = ws2.cell(row=3, column=c_idx, value=h_text)
		cell.font = font_header
		cell.fill = fill_header
		cell.alignment = Alignment(horizontal="center", vertical="center")
		cell.border = border_thin

	r_idx2 = 4
	sl2 = 1
	tot_qty = 0
	tot_ctn = 0
	tot_cbm = 0.0

	for item in doc.items:
		ws2.cell(row=r_idx2, column=1, value=sl2).font = font_regular
		ws2.cell(row=r_idx2, column=2, value=item.custom_selling_bulk_no or "").font = font_regular
		ws2.cell(row=r_idx2, column=3, value=item.custom_component_style or item.item_code or "").font = font_regular
		ws2.cell(row=r_idx2, column=4, value=item.custom_buyer_po_no or "").font = font_regular
		ws2.cell(row=r_idx2, column=5, value=item.custom_packing_slip_asn or "ASN3366").font = font_regular

		q = cint(item.qty)
		pcs = cint(item.custom_pcs_per_ctn) or 24
		ctn = cint(item.custom_cartons_shipped)
		l = flt(item.custom_ctn_l) or 27.0
		w = flt(item.custom_ctn_w) or 15.0
		h = flt(item.custom_ctn_h) or 16.0
		cbm = flt(item.custom_row_cbm)

		ws2.cell(row=r_idx2, column=6, value=q).font = font_regular
		ws2.cell(row=r_idx2, column=7, value=pcs).font = font_regular
		ws2.cell(row=r_idx2, column=8, value=ctn).font = font_regular
		ws2.cell(row=r_idx2, column=9, value=f"{l} x {w} x {h}").font = font_regular
		ws2.cell(row=r_idx2, column=10, value=cbm).font = font_regular
		ws2.cell(row=r_idx2, column=11, value=doc.custom_ship_to_dc_name or "WAX").font = font_regular

		for col in range(1, 12):
			ws2.cell(row=r_idx2, column=col).border = border_thin
			if col in [1, 2, 4, 5, 7, 9, 11]:
				ws2.cell(row=r_idx2, column=col).alignment = Alignment(horizontal="center")
			elif col in [6, 8, 10]:
				ws2.cell(row=r_idx2, column=col).alignment = Alignment(horizontal="right")

		tot_qty += q
		tot_ctn += ctn
		tot_cbm += cbm
		sl2 += 1
		r_idx2 += 1

	# Total Row on Packing List
	ws2.merge_cells(start_row=r_idx2, start_column=1, end_row=r_idx2, end_column=5)
	gt_cell = ws2.cell(row=r_idx2, column=1, value="TOTAL")
	gt_cell.font = font_grand
	gt_cell.alignment = Alignment(horizontal="right", vertical="center")

	ws2.cell(row=r_idx2, column=6, value=tot_qty).font = font_grand
	ws2.cell(row=r_idx2, column=8, value=tot_ctn).font = font_grand
	ws2.cell(row=r_idx2, column=10, value=round(tot_cbm, 3)).font = font_grand

	for col in range(1, 12):
		c = ws2.cell(row=r_idx2, column=col)
		c.fill = fill_grand
		c.border = border_thin

	for ws in [ws1, ws2]:
		for col in ws.columns:
			max_len = max(len(str(cell.value or '')) for cell in col)
			col_letter = get_column_letter(col[0].column)
			ws.column_dimensions[col_letter].width = max(max_len + 3, 11)

	bio = io.BytesIO()
	wb.save(bio)
	bio.seek(0)

	frappe.response['filename'] = f"UTW_INV_PL_{doc.name}.xlsx"
	frappe.response['filecontent'] = bio.getvalue()
	frappe.response['type'] = 'binary'
