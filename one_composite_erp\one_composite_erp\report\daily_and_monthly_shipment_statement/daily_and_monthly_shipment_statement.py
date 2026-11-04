# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import flt, cint, getdate, formatdate

def execute(filters=None):
	filters = filters or {}
	columns = get_columns()
	data, summary, chart, message = get_data(filters)
	return columns, data, message, chart, summary

def get_columns():
	return [
		{"label": "SL No.", "fieldname": "sl_no", "fieldtype": "Int", "width": 60},
		{"label": "Buyer's Name", "fieldname": "buyer_name", "fieldtype": "Data", "width": 130},
		{"label": "Invoice No.", "fieldname": "invoice_no", "fieldtype": "Link", "options": "Sales Invoice", "width": 120},
		{"label": "Ex. Fact. Dt.", "fieldname": "ex_fact_date", "fieldtype": "Date", "width": 100},
		{"label": "Order/Style No.", "fieldname": "order_style_no", "fieldtype": "Data", "width": 150},
		{"label": "Order Qty.", "fieldname": "order_qty", "fieldtype": "Int", "width": 95},
		{"label": "Shipt Qty.", "fieldname": "shipped_qty", "fieldtype": "Int", "width": 95},
		{"label": "Unit-P US$.", "fieldname": "unit_price_usd", "fieldtype": "Currency", "width": 90},
		{"label": "TTL Gr. /Amt. US$.", "fieldname": "ttl_gross_amt_usd", "fieldtype": "Currency", "width": 125},
		{"label": "Less LC Trade Discount $.", "fieldname": "less_lc_trade_discount_usd", "fieldtype": "Currency", "width": 130},
		{"label": "Inv./Exp Amt. US$.", "fieldname": "inv_exp_amt_usd", "fieldtype": "Currency", "width": 125},
		{"label": "Local Agent Comm. $.", "fieldname": "local_agent_comm_usd", "fieldtype": "Currency", "width": 125},
		{"label": "Net Fob/Amt. Inv. US$.", "fieldname": "net_fob_amt_usd", "fieldtype": "Currency", "width": 135},
		{"label": "Shrt/Exc. Qty.", "fieldname": "short_excess_qty", "fieldtype": "Int", "width": 100},
		{"label": "Short/Exc. Value $.", "fieldname": "short_excess_value_usd", "fieldtype": "Currency", "width": 120}
	]

def get_data(filters):
	conditions = ["si.docstatus < 2"]
	values = {}

	if filters.get("from_date"):
		conditions.append("COALESCE(si.custom_ex_factory_date, si.posting_date) >= %(from_date)s")
		values["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conditions.append("COALESCE(si.custom_ex_factory_date, si.posting_date) <= %(to_date)s")
		values["to_date"] = filters["to_date"]
	if filters.get("customer"):
		conditions.append("si.customer = %(customer)s")
		values["customer"] = filters["customer"]

	where_clause = " AND ".join(conditions)

	sql = f"""
		SELECT
			si.name as invoice_no,
			si.customer_name as buyer_name,
			COALESCE(si.custom_ex_factory_date, si.posting_date) as ex_fact_date,
			COALESCE(si.custom_order_qty_total, 0) as custom_order_qty,
			COALESCE(si.custom_subtotal_finished_goods_usd, si.net_total, si.grand_total, 0) as gross_amt,
			COALESCE(si.custom_less_lc_trade_discount_usd, 0) as lc_discount,
			COALESCE(si.custom_local_agent_commission_usd, 0) as agent_comm,
			COALESCE(si.custom_net_fob_amount_usd, 0) as net_fob
		FROM `tabSales Invoice` si
		WHERE {where_clause}
		ORDER BY ex_fact_date ASC, si.name ASC
	"""

	invoices = frappe.db.sql(sql, values, as_dict=True)

	data = []
	sl = 1

	tot_order_qty = 0
	tot_shipped_qty = 0
	tot_short_qty = 0
	tot_excess_qty = 0
	tot_short_excess_value = 0.0

	for inv in invoices:
		# Fetch style items and quantities
		items = frappe.get_all(
			"Sales Invoice Item",
			filters={"parent": inv.invoice_no},
			fields=["qty", "custom_component_style", "custom_selling_bulk_no", "item_code", "amount"]
		)

		styles = list(set([it.custom_component_style or it.item_code for it in items if (it.custom_component_style or it.item_code)]))
		order_style_str = ", ".join(styles) if styles else (inv.invoice_no)

		shipped_qty = sum(cint(it.qty) for it in items)
		order_qty = cint(inv.custom_order_qty) or shipped_qty

		gross_amt = flt(inv.gross_amt)
		unit_price = round(gross_amt / shipped_qty, 4) if shipped_qty > 0 else 0.0

		lc_discount = flt(inv.lc_discount)
		inv_exp_amt = round(gross_amt - lc_discount, 2)
		agent_comm = flt(inv.agent_comm)
		net_fob = flt(inv.net_fob) or round(inv_exp_amt - agent_comm, 2)

		diff_qty = shipped_qty - order_qty
		diff_val = round(diff_qty * unit_price, 2)

		row = {
			"sl_no": sl,
			"buyer_name": inv.buyer_name,
			"invoice_no": inv.invoice_no,
			"ex_fact_date": inv.ex_fact_date,
			"order_style_no": order_style_str,
			"order_qty": order_qty,
			"shipped_qty": shipped_qty,
			"unit_price_usd": unit_price,
			"ttl_gross_amt_usd": gross_amt,
			"less_lc_trade_discount_usd": lc_discount,
			"inv_exp_amt_usd": inv_exp_amt,
			"local_agent_comm_usd": agent_comm,
			"net_fob_amt_usd": net_fob,
			"short_excess_qty": diff_qty,
			"short_excess_value_usd": diff_val
		}

		data.append(row)

		tot_order_qty += order_qty
		tot_shipped_qty += shipped_qty
		if diff_qty < 0:
			tot_short_qty += abs(diff_qty)
		elif diff_qty > 0:
			tot_excess_qty += diff_qty

		tot_short_excess_value += diff_val
		sl += 1

	net_short_excess_qty = tot_excess_qty - tot_short_qty
	pct_excess = (flt(net_short_excess_qty) / flt(tot_order_qty) * 100.0) if tot_order_qty > 0 else 0.0

	# 7-Point Grand Summary
	summary = [
		{"value": tot_order_qty, "label": "1. Order Qty (Pcs)", "datatype": "Int"},
		{"value": tot_shipped_qty, "label": "2. Shipped Qty (Pcs)", "datatype": "Int"},
		{"value": tot_short_qty, "label": "3. Short Qty (Pcs)", "datatype": "Int"},
		{"value": tot_excess_qty, "label": "4. Excess Qty (Pcs)", "datatype": "Int"},
		{"value": net_short_excess_qty, "label": "5. Net Short/Excess Qty", "datatype": "Int", "indicator": "Green" if net_short_excess_qty >= 0 else "Red"},
		{"value": round(tot_short_excess_value, 2), "label": "6. Net Short/Exc. Value (USD)", "datatype": "Currency"},
		{"value": f"{pct_excess:+.2f}%", "label": "7. Net % Excess/Short", "datatype": "Data"}
	]

	# Formatted Grand Summary HTML Block matching Export - 2015.xlsx rows 90-98
	sign_str = "+" if net_short_excess_qty >= 0 else "-"
	message = f"""
		<div style="margin-top: 25px; padding: 15px; border: 2px solid #002060; border-radius: 6px; background-color: #f8fafc;">
			<h4 style="margin: 0 0 12px 0; color: #002060; font-weight: bold; border-bottom: 2px solid #002060; padding-bottom: 6px;">
				★ GRAND REALIZATION SUMMARY (EXPORT - 2015 STATEMENT)
			</h4>
			<table class="table table-bordered" style="width: 100%; max-width: 650px; font-size: 13px; background: white;">
				<tbody>
					<tr><td style="width: 65%;"><b>1. Order Qty (Pcs/sets)</b></td><td style="text-align: right; font-weight: bold;">{tot_order_qty:,}</td></tr>
					<tr><td><b>2. Shipped Qty (Pcs/sets)</b></td><td style="text-align: right; font-weight: bold;">{tot_shipped_qty:,}</td></tr>
					<tr style="color: #b91c1c;"><td><b>3. Short Qty (Pcs/sets)</b></td><td style="text-align: right; font-weight: bold;">{tot_short_qty:,}</td></tr>
					<tr style="color: #15803d;"><td><b>4. Excess Qty (Pcs/sets)</b></td><td style="text-align: right; font-weight: bold;">{tot_excess_qty:,}</td></tr>
					<tr style="background-color: #e0f2fe; font-size: 14px;">
						<td><b>5. Net Short/Excess Qty: ({tot_excess_qty:,} - {tot_short_qty:,})</b></td>
						<td style="text-align: right; font-weight: bold;">{sign_str} {abs(net_short_excess_qty):,} Pcs</td>
					</tr>
					<tr style="background-color: #e0f2fe; font-size: 14px;">
						<td><b>6. Net Short/Exc. Value in US$</b></td>
						<td style="text-align: right; font-weight: bold;">${tot_short_excess_value:,.2f}</td>
					</tr>
					<tr style="background-color: #1e293b; color: white; font-size: 14px;">
						<td><b>7. Net % Excess/Short Shipment</b></td>
						<td style="text-align: right; font-weight: bold;">{pct_excess:+.2f}%</td>
					</tr>
				</tbody>
			</table>
		</div>
	"""

	return data, summary, None, message
