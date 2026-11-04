# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import math
import frappe
from frappe.utils import flt, cint

def validate_sales_invoice(doc, method=None):
	"""
	Enforces export carton/CBM computations, US Customs Collegiate Hologram
	valuation math (5-line declaration), and export realization net FOB calculation.
	Strictly preserves core ledger integrity per AGENT.md.
	"""
	total_cartons = 0
	total_cbm = 0.0

	# 1. Line-level carton and CBM math
	for item in doc.items:
		pcs = cint(item.custom_pcs_per_ctn) or 24
		if not item.custom_cartons_shipped and pcs > 0:
			item.custom_cartons_shipped = math.ceil(flt(item.qty) / pcs)

		ctns = cint(item.custom_cartons_shipped)
		l = flt(item.custom_ctn_l) or 27.0
		w = flt(item.custom_ctn_w) or 15.0
		h = flt(item.custom_ctn_h) or 16.0

		row_cbm = ((l * w * h) / 1728.0 / 35.32) * ctns
		item.custom_row_cbm = flt(row_cbm, 3)

		total_cartons += ctns
		total_cbm += row_cbm

	doc.custom_total_cartons = total_cartons
	doc.custom_total_cbm = flt(total_cbm, 3)

	# 2. Hologram 5-line Customs Valuation Math
	subtotal_finished_goods = sum(flt(item.amount) for item in doc.items)
	if not subtotal_finished_goods and doc.net_total:
		subtotal_finished_goods = flt(doc.net_total)

	subtotal_holograms = 0.0
	if hasattr(doc, "custom_hologram_items") and doc.custom_hologram_items:
		for h_item in doc.custom_hologram_items:
			h_qty = cint(h_item.qty_pieces)
			h_val = flt(h_item.value_per_pc) or 0.065
			h_total = round(h_qty * h_val, 2)
			h_item.total_hologram_usd = h_total
			subtotal_holograms += h_total

	total_customs_declaration = round(subtotal_finished_goods + subtotal_holograms, 2)
	line_item_reduction = round(-1.0 * subtotal_holograms, 2)
	net_invoice_total = round(total_customs_declaration + line_item_reduction, 2)

	doc.custom_subtotal_finished_goods_usd = flt(subtotal_finished_goods, 2)
	doc.custom_subtotal_holograms_usd = flt(subtotal_holograms, 2)
	doc.custom_total_customs_declaration_usd = flt(total_customs_declaration, 2)
	doc.custom_line_item_reduction_holograms_usd = flt(line_item_reduction, 2)
	doc.custom_net_invoice_total_usd = flt(net_invoice_total, 2)

	# 3. Export Realization Net FOB Math (Prompt 7)
	less_lc_discount = flt(doc.custom_less_lc_trade_discount_usd)
	agent_comm = flt(doc.custom_local_agent_commission_usd)
	gross_amt = flt(doc.custom_subtotal_finished_goods_usd or doc.net_total or doc.grand_total)
	inv_exp_amt = gross_amt - less_lc_discount
	doc.custom_net_fob_amount_usd = flt(inv_exp_amt - agent_comm, 2)

validate = validate_sales_invoice
