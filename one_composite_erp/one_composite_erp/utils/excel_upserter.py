# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import json
import frappe
from frappe.utils import flt, cint, getdate

from one_composite_erp.one_composite_erp.utils.master_auto_creator import (
	auto_create_masters_for_row,
	ensure_customer,
	ensure_customer_group,
)


# ---------- Field Mapping: Excel row key -> Sales Order Item fieldname ----------

_KA_FIELD_MAP = {
	"bulk_no": "custom_kerp_bulk_no",
	"hbi_po": "custom_hbi_po_no",
	"confirmed_qty": "qty",
	"ex_fty_date": "custom_ex_fty_date",
	"fabric_mill": "custom_fabric_mill",
	"fabric_1": "custom_fabric_1",
	"fabric_2": "custom_fabric_2",
	"fabric_3": "custom_fabric_3",
	"supplier_pi_no": "custom_supplier_pi_no",
	"fabric_etd": "custom_fabric_etd",
	"fabric_eta": "custom_fabric_eta",
	"embellishment": "custom_embellishment",
	"art_code": "custom_art_code",
	"rate": "rate",
	"scale": "custom_scale",
	"shipped_qty": "custom_shipped_qty",
}

_DATE_FIELDS = {"custom_ex_fty_date", "custom_fabric_etd", "custom_fabric_eta"}
_INT_FIELDS = {"qty", "custom_shipped_qty"}
_FLOAT_FIELDS = {"rate"}
_FABRIC_FIELDS = {"custom_fabric_1", "custom_fabric_2", "custom_fabric_3"}


def _clean_fabric_code(val):
	if not val:
		return ""
	val = str(val).strip()
	import re
	m = re.match(r"([A-Z]{2,5}\d{1,5})", val.upper())
	if m:
		return m.group(1)
	return val.split()[0].upper() if val else val


def _clean_factory_unit(val):
	if not val:
		return "ONE - Unit 1"
	val_str = str(val).strip().upper()
	if "1" in val_str and "2" in val_str:
		return "Unit 1+2"
	if "2" in val_str:
		return "ONE - Unit 2"
	return "ONE - Unit 1"


def _normalize_val(val, fieldname):
	"""Normalize a value for comparison."""
	if val is None:
		return None
	if fieldname in _DATE_FIELDS:
		d = getdate(val) if val else None
		return str(d) if d else None
	if fieldname in _INT_FIELDS:
		return cint(val)
	if fieldname in _FLOAT_FIELDS:
		return flt(val, 4)
	if fieldname in _FABRIC_FIELDS:
		return _clean_fabric_code(val)
	return str(val).strip() if val else None


def _vals_differ(excel_val, db_val, fieldname):
	"""Check if excel value differs from db value, treating blanks as 'no change'."""
	norm_excel = _normalize_val(excel_val, fieldname)
	if norm_excel is None or norm_excel == "" or norm_excel == "0" and fieldname not in _INT_FIELDS:
		return False  # Excel cell blank -> preserve DB value
	norm_db = _normalize_val(db_val, fieldname)
	return str(norm_excel) != str(norm_db) if norm_db else True


def _get_default_company():
	comp = frappe.defaults.get_defaults().get("company") or frappe.db.get_single_value("Global Defaults", "default_company")
	if not comp:
		comps = frappe.get_all("Company", limit=1)
		comp = comps[0].name if comps else "One ERP"
	return comp


# ---------- Merchandising (KA) Upsert ----------

def _find_sales_order_for_customer_season(customer, season):
	"""Find or identify the Sales Order for a customer+season combo."""
	so_name = frappe.db.get_value(
		"Sales Order",
		{"customer": customer, "custom_season": season, "docstatus": ["<", 2]},
		"name"
	)
	return so_name


def _find_so_item(so_name, row):
	"""
	Find existing Sales Order Item by composite key.
	Key: (season, customer, bulk_no, item_code) — or (season, customer, item_code, ex_fty_date) when bulk is blank.
	"""
	item_code = row.get("kerp_style") or row.get("style_5digit")
	bulk_no = row.get("bulk_no")

	filters = {"parent": so_name, "item_code": item_code}
	if bulk_no:
		filters["custom_kerp_bulk_no"] = bulk_no
	else:
		ex_fty = row.get("ex_fty_date")
		if ex_fty:
			filters["custom_ex_fty_date"] = str(ex_fty)

	items = frappe.get_all("Sales Order Item", filters=filters, fields=["name"], limit=1)
	return items[0].name if items else None


def upsert_merchandising(rows, commit=False):
	"""
	Process parsed Merchandising Master Sheet (KA) rows.
	Returns (diff_rows, stats) where stats = {created, updated, unchanged, masters_created}.
	"""
	diff_rows = []
	stats = {"created": 0, "updated": 0, "unchanged": 0, "masters_created": 0}

	# Pre-resolve customer and customer_group to ensure valid ERPNext Customer documents
	for row in rows:
		if row.get("customer_group"):
			ensure_customer_group(row["customer_group"])
		if row.get("customer"):
			c_name = ensure_customer(row["customer"], row.get("customer_group"))
			if c_name:
				row["customer"] = c_name

	# Group rows by (customer, season)
	groups = {}
	for row in rows:
		key = (row.get("customer"), row.get("season"))
		groups.setdefault(key, []).append(row)

	for (customer, season), group_rows in groups.items():
		if not customer or not season:
			for row in group_rows:
				diff_rows.append({
					"row_num": row.get("_row_num"),
					"style": row.get("kerp_style") or row.get("style_5digit"),
					"bulk_no": row.get("bulk_no"),
					"action": "SKIPPED",
					"changes": {},
					"auto_created": [],
					"error": "Missing customer or season",
				})
			continue

		# Auto-create masters for all rows in this group
		for row in group_rows:
			created_list = auto_create_masters_for_row(row, "Merchandising Master Sheet (KA)")
			stats["masters_created"] += len(created_list)

			item_code = row.get("kerp_style") or row.get("style_5digit")
			diff_entry = {
				"row_num": row.get("_row_num"),
				"style": item_code,
				"bulk_no": row.get("bulk_no"),
				"action": "UNCHANGED",
				"changes": {},
				"auto_created": created_list,
			}

			so_name = _find_sales_order_for_customer_season(customer, season)

			if so_name:
				so_item_name = _find_so_item(so_name, row)
			else:
				so_item_name = None

			if so_item_name:
				# UPDATE path: compare fields
				existing = frappe.get_doc("Sales Order Item", so_item_name)
				changes = {}
				for excel_key, erp_field in _KA_FIELD_MAP.items():
					excel_val = row.get(excel_key)
					db_val = getattr(existing, erp_field, None)
					if _vals_differ(excel_val, db_val, erp_field):
						changes[erp_field] = {
							"old": str(db_val) if db_val is not None else "",
							"new": str(_normalize_val(excel_val, erp_field)),
						}

				if changes:
					diff_entry["action"] = "UPDATE"
					diff_entry["changes"] = changes
					stats["updated"] += 1

					if commit:
						so_doc = frappe.get_doc("Sales Order", so_name)
						if so_doc.docstatus == 1:
							so_doc.flags.ignore_validate_update_after_submit = True

						for item in so_doc.items:
							if item.name == so_item_name:
								for erp_field, change in changes.items():
									val_to_set = change["new"]
									if erp_field in _DATE_FIELDS:
										val_to_set = getdate(val_to_set) if val_to_set else None
									setattr(item, erp_field, val_to_set)
								break
						for it in so_doc.items:
							if it.delivery_date and getdate(so_doc.transaction_date) > getdate(it.delivery_date):
								so_doc.transaction_date = getdate(it.delivery_date)
						so_doc.save(ignore_permissions=True)
				else:
					stats["unchanged"] += 1

			else:
				# CREATE path
				diff_entry["action"] = "NEW"
				stats["created"] += 1

				if commit:
					company = _get_default_company()
					default_wh = frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name") or frappe.db.get_value("Warehouse", {"is_group": 0}, "name")

					if not so_name:
						# Create new Sales Order
						ex_date = getdate(row.get("ex_fty_date") or frappe.utils.today())
						so_init = {
							"doctype": "Sales Order",
							"customer": customer,
							"custom_season": season,
							"custom_factory_unit": _clean_factory_unit(row.get("factory_unit")),
							"custom_account_holder": row.get("account_holder") or "",
							"custom_customer_group_division": row.get("customer_group") or "",
							"custom_factory_merchandiser": row.get("merchandiser") or "",
							"company": company,
							"transaction_date": ex_date,
							"delivery_date": ex_date,
							"items": [],
						}
						if default_wh:
							so_init["set_warehouse"] = default_wh
						so_doc = frappe.get_doc(so_init)
					else:
						so_doc = frappe.get_doc("Sales Order", so_name)
						if so_doc.docstatus == 1:
							so_doc.flags.ignore_validate_update_after_submit = True

					item_data = {
						"item_code": item_code,
						"qty": cint(row.get("confirmed_qty")) or 1,
						"rate": flt(row.get("rate")),
						"delivery_date": getdate(row.get("ex_fty_date") or frappe.utils.today()),
						"custom_kerp_bulk_no": row.get("bulk_no") or "",
						"custom_hbi_po_no": row.get("hbi_po") or "",
						"custom_4_digit_style": row.get("product_type_4digit") or "",
						"custom_5_digit_style": row.get("style_5digit") or "",
						"custom_ex_fty_date": getdate(row.get("ex_fty_date")) if row.get("ex_fty_date") else None,
						"custom_fabric_mill": row.get("fabric_mill") or "",
						"custom_fabric_1": _clean_fabric_code(row.get("fabric_1")),
						"custom_fabric_2": _clean_fabric_code(row.get("fabric_2")),
						"custom_fabric_3": _clean_fabric_code(row.get("fabric_3")),
						"custom_supplier_pi_no": row.get("supplier_pi_no") or "",
						"custom_fabric_etd": getdate(row.get("fabric_etd")) if row.get("fabric_etd") else None,
						"custom_fabric_eta": getdate(row.get("fabric_eta")) if row.get("fabric_eta") else None,
						"custom_embellishment": row.get("embellishment") or "",
						"custom_art_code": row.get("art_code") or "",
						"custom_scale": row.get("scale") or "",
						"custom_shipped_qty": cint(row.get("shipped_qty")),
					}
					if default_wh:
						item_data["warehouse"] = default_wh
					if so_doc.transaction_date and item_data["delivery_date"] and getdate(so_doc.transaction_date) > getdate(item_data["delivery_date"]):
						so_doc.transaction_date = getdate(item_data["delivery_date"])
					so_doc.append("items", item_data)
					so_doc.save(ignore_permissions=True)

			diff_rows.append(diff_entry)

	return diff_rows, stats


# ---------- Fabric Library (KNT) Upsert ----------

def upsert_fabric_library(rows, commit=False):
	"""Process parsed Fabric Library rows."""
	diff_rows = []
	stats = {"created": 0, "updated": 0, "unchanged": 0, "masters_created": 0}

	for row in rows:
		code = row.get("fabric_code")
		if not code:
			continue

		created_list = auto_create_masters_for_row(row, "Fabric Library (KNT list)")
		diff_entry = {
			"row_num": row.get("_row_num"),
			"style": code,
			"bulk_no": "",
			"action": "UNCHANGED",
			"changes": {},
			"auto_created": created_list,
		}

		if frappe.db.exists("Fabric Master", code):
			existing = frappe.get_doc("Fabric Master", code)
			changes = {}
			field_map = {
				"fabrication_description": "fabrication_description",
				"gsm": "gsm",
				"composition": "composition",
				"fabric_category": "fabric_category",
				"old_fabric_code": "old_fabric_code",
			}
			for excel_key, erp_field in field_map.items():
				excel_val = row.get(excel_key)
				db_val = getattr(existing, erp_field, None)
				if excel_val and str(excel_val).strip() and str(excel_val).strip() != str(db_val or ""):
					changes[erp_field] = {"old": str(db_val or ""), "new": str(excel_val).strip()}

			if changes:
				diff_entry["action"] = "UPDATE"
				diff_entry["changes"] = changes
				stats["updated"] += 1
				if commit:
					for field, change in changes.items():
						setattr(existing, field, change["new"])
					existing.save(ignore_permissions=True)
			else:
				stats["unchanged"] += 1
		else:
			diff_entry["action"] = "NEW"
			stats["created"] += 1
			stats["masters_created"] += 1
			if commit:
				from one_composite_erp.one_composite_erp.utils.master_auto_creator import ensure_fabric_master
				ensure_fabric_master(f"{code} ({row.get('fabrication_description', '')})")

		diff_rows.append(diff_entry)

	return diff_rows, stats


# ---------- Weekly Shipment Plan Upsert ----------

def upsert_weekly_shipment(rows, commit=False):
	"""Process parsed Weekly Shipment Plan rows into Garment Weekly Cutoff Allocation child tables."""
	diff_rows = []
	stats = {"created": 0, "updated": 0, "unchanged": 0, "masters_created": 0}

	for row in rows:
		style = row.get("style")
		if not style:
			continue

		created_list = auto_create_masters_for_row(row, "Weekly Shipment Plan")
		stats["masters_created"] += len(created_list)

		diff_entry = {
			"row_num": row.get("_row_num"),
			"style": style,
			"bulk_no": "",
			"action": "UNCHANGED",
			"changes": {},
			"auto_created": created_list,
		}

		# Find Sales Order by style (4-digit) and merchandiser
		merchandiser = row.get("merchandiser")
		filters = {"custom_weekly_cutoffs.custom_4_digit_style": style}
		if merchandiser:
			filters["custom_factory_merchandiser"] = merchandiser

		so_name = frappe.db.get_value("Sales Order", filters, "name")

		if so_name:
			diff_entry["action"] = "UPDATE"
			stats["updated"] += 1
			allocs = row.get("weekly_allocations", [])
			if allocs:
				diff_entry["changes"]["weekly_allocations"] = {
					"old": "existing cutoffs",
					"new": f"{len(allocs)} weekly slots",
				}
			if commit and allocs:
				so_doc = frappe.get_doc("Sales Order", so_name)
				if so_doc.docstatus == 1:
					so_doc.flags.ignore_validate_update_after_submit = True
				for alloc in allocs:
					if alloc.get("is_tba"):
						continue
					existing_cutoff = None
					for c in so_doc.get("custom_weekly_cutoffs", []):
						if str(c.cutoff_date) == alloc["date"]:
							existing_cutoff = c
							break
					if existing_cutoff:
						existing_cutoff.allocated_qty = alloc["qty"]
					else:
						so_doc.append("custom_weekly_cutoffs", {
							"cutoff_date": alloc["date"],
							"allocated_qty": alloc["qty"],
						})
				so_doc.save(ignore_permissions=True)
		else:
			diff_entry["action"] = "NEW"
			diff_entry["changes"]["info"] = {"old": "", "new": "No matching Sales Order found — will be created on commit"}
			stats["created"] += 1

		diff_rows.append(diff_entry)

	return diff_rows, stats


# ---------- Vessel Booking Upsert ----------

def upsert_vessel_booking(rows, commit=False):
	"""Process parsed Vessel Booking rows."""
	diff_rows = []
	stats = {"created": 0, "updated": 0, "unchanged": 0, "masters_created": 0}

	for row in rows:
		bulk_no = row.get("kerp_bulk_no")
		style = row.get("kerp_style") or row.get("four_digit_style")
		if not bulk_no and not style:
			continue

		created_list = auto_create_masters_for_row(row, "Yusen Vessel Booking")
		stats["masters_created"] += len(created_list)

		diff_entry = {
			"row_num": row.get("_row_num"),
			"style": style,
			"bulk_no": bulk_no,
			"action": "UNCHANGED",
			"changes": {},
			"auto_created": created_list,
		}

		# Find existing Vessel Booking Request by composite key
		filters = {}
		if bulk_no:
			filters["custom_kerp_bulk_no"] = bulk_no
		if row.get("utw_po_no"):
			filters["custom_utw_po_no"] = row["utw_po_no"]

		vb_name = frappe.db.get_value("Vessel Booking Request", filters, "name") if filters else None

		if vb_name:
			diff_entry["action"] = "UPDATE"
			stats["updated"] += 1
			if commit:
				vb_doc = frappe.get_doc("Vessel Booking Request", vb_name)
				if row.get("online_ebooking_no"):
					vb_doc.custom_online_ebooking_no = row["online_ebooking_no"]
				vb_doc.save(ignore_permissions=True)
		else:
			diff_entry["action"] = "NEW"
			stats["created"] += 1

		diff_rows.append(diff_entry)

	return diff_rows, stats


# ---------- Commercial Invoice Upsert ----------

def upsert_commercial_invoice(rows, commit=False):
	"""Process parsed Commercial Invoice rows."""
	diff_rows = []
	stats = {"created": 0, "updated": 0, "unchanged": 0, "masters_created": 0}

	for row in rows:
		style = row.get("component_style") or row.get("kerp_plm_style")
		if not style:
			continue

		created_list = auto_create_masters_for_row(row, "Commercial Invoice & Packing List")
		stats["masters_created"] += len(created_list)

		diff_entry = {
			"row_num": row.get("_row_num"),
			"style": style,
			"bulk_no": row.get("selling_bulk_no"),
			"action": "UNCHANGED",
			"changes": {},
			"auto_created": created_list,
		}

		# Try to find matching Sales Invoice Item
		item_code = row.get("kerp_plm_style")
		packing_slip = row.get("packing_slip_asn")

		filters = {"item_code": item_code}
		if packing_slip:
			filters["custom_packing_slip_id"] = packing_slip

		si_item = frappe.db.get_value("Sales Invoice Item", filters, ["name", "parent"], as_dict=True)

		if si_item:
			diff_entry["action"] = "UPDATE"
			stats["updated"] += 1
		else:
			diff_entry["action"] = "NEW"
			stats["created"] += 1

		diff_rows.append(diff_entry)

	return diff_rows, stats


# ---------- Main Dispatcher ----------

def run_upsert(parsed_data, commit=False):
	"""
	Main entry point. Takes output of detect_and_parse() and runs upsert.
	Returns (template_type, diff_rows, stats).
	"""
	tpl = parsed_data.get("template_type")
	rows = parsed_data.get("rows", [])

	dispatchers = {
		"Merchandising Master Sheet (KA)": upsert_merchandising,
		"Fabric Library (KNT list)": upsert_fabric_library,
		"Weekly Shipment Plan": upsert_weekly_shipment,
		"Yusen Vessel Booking": upsert_vessel_booking,
		"Commercial Invoice & Packing List": upsert_commercial_invoice,
	}

	handler = dispatchers.get(tpl)
	if not handler:
		return tpl, [], {"created": 0, "updated": 0, "unchanged": 0, "masters_created": 0,
						 "error": f"No upsert handler for template: {tpl}"}

	frappe.flags.source_channel = "Excel Upload Sync"
	if parsed_data.get("sync_log_name"):
		frappe.flags.excel_sync_log_ref = parsed_data.get("sync_log_name")

	try:
		if commit:
			frappe.db.savepoint("excel_sync_upsert")
			try:
				diff_rows, stats = handler(rows, commit=True)
			except Exception:
				frappe.db.rollback(save_point="excel_sync_upsert")
				raise
		else:
			diff_rows, stats = handler(rows, commit=False)
	finally:
		frappe.flags.source_channel = None
		frappe.flags.excel_sync_log_ref = None

	return tpl, diff_rows, stats
