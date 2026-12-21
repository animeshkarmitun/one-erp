# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import re
import frappe
from frappe.utils import now_datetime


def ensure_customer_group(group_name):
	"""Auto-create Customer Group if missing. Returns the name."""
	if not group_name:
		return None
	if frappe.db.exists("Customer Group", group_name):
		return group_name
	doc = frappe.get_doc({
		"doctype": "Customer Group",
		"customer_group_name": group_name,
		"parent_customer_group": "All Customer Groups",
		"is_group": 0,
	})
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_customer(customer_name, customer_group=None):
	"""Auto-create Customer if missing. Returns the name."""
	if not customer_name:
		return None
	if frappe.db.exists("Customer", customer_name):
		return customer_name

	actual_name = customer_name
	if not frappe.db.exists("Customer", actual_name) and frappe.db.exists("Customer Group", actual_name):
		actual_name = f"{customer_name} (Buyer)"
		if frappe.db.exists("Customer", actual_name):
			return actual_name

	cg = None
	if customer_group:
		cg = ensure_customer_group(customer_group)
	if not cg:
		cg = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
	if not cg:
		cg = ensure_customer_group("Commercial")

	territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"

	doc = frappe.get_doc({
		"doctype": "Customer",
		"customer_name": actual_name,
		"customer_group": cg,
		"territory": territory,
		"customer_type": "Company",
	})
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_supplier(supplier_name):
	"""Auto-create Supplier if missing. Returns the name."""
	if not supplier_name:
		return None
	if frappe.db.exists("Supplier", supplier_name):
		return supplier_name
	doc = frappe.get_doc({
		"doctype": "Supplier",
		"supplier_name": supplier_name,
		"supplier_group": "Raw Material",
		"supplier_type": "Company",
	})
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_fabric_master(fabric_ref):
	"""
	Auto-create Fabric Master if missing.
	Accepts raw string like 'KNT1357 (100 POLYESTER CLOSED HOLE MICRO MESH 145 GSM)'
	or just the code like 'KNT1357'.
	Returns the fabric_code (name).
	"""
	if not fabric_ref:
		return None

	fabric_ref = str(fabric_ref).strip()

	# Extract code: first word matching pattern like KNT1234, FLC001, RIB456
	code_match = re.match(r"([A-Z]{2,5}\d{1,5})", fabric_ref.upper())
	if code_match:
		fabric_code = code_match.group(1)
	else:
		fabric_code = fabric_ref.split()[0].upper() if fabric_ref else fabric_ref

	if frappe.db.exists("Fabric Master", fabric_code):
		return fabric_code

	# Extract description (everything after the code)
	desc = fabric_ref[len(fabric_code):].strip().strip("()")

	# Extract GSM from description
	gsm = 0
	gsm_match = re.search(r"(\d+)\s*GSM", desc, re.IGNORECASE)
	if gsm_match:
		gsm = int(gsm_match.group(1))

	# Determine category from code prefix
	prefix = fabric_code[:3].upper()
	cat_map = {"KNT": "Knit", "FLC": "Fleece", "RIB": "Rib", "WVN": "Woven", "BRN": "Burnout"}
	category = cat_map.get(prefix, "Knit")

	doc = frappe.get_doc({
		"doctype": "Fabric Master",
		"fabric_code": fabric_code,
		"fabrication_description": desc or fabric_code,
		"fabric_category": category,
		"gsm": gsm,
		"composition": desc or fabric_code,
		"source_type": "Import",
	})
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_item(item_code, description=None, product_type_4digit=None,
				style_5digit=None, brand=None, gender=None):
	"""Auto-create Item if missing. Returns the item_code (name)."""
	if not item_code:
		return None

	item_code = str(item_code).strip()
	if frappe.db.exists("Item", item_code):
		return item_code

	doc = frappe.get_doc({
		"doctype": "Item",
		"item_code": item_code,
		"item_name": item_code,
		"item_group": "Products",
		"stock_uom": "Nos",
		"is_stock_item": 0,
		"description": description or item_code,
		"custom_4_digit_product_type": product_type_4digit or "",
		"custom_5_digit_style": style_5digit or "",
		"custom_kerp_style_code": item_code,
		"custom_brand_name": brand or "",
		"custom_sub_gender": gender or "",
	})
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_employee(person_name):
	"""Auto-create Employee if missing. Returns the employee name."""
	if not person_name:
		return None
	person_name = str(person_name).strip()
	# Check if Employee exists by name
	existing = frappe.db.get_value("Employee", {"employee_name": person_name}, "name")
	if existing:
		return existing

	company = frappe.defaults.get_defaults().get("company") or frappe.db.get_single_value("Global Defaults", "default_company")
	if not company:
		comps = frappe.get_all("Company", limit=1)
		company = comps[0].name if comps else "One ERP"

	doc = frappe.get_doc({
		"doctype": "Employee",
		"employee_name": person_name,
		"first_name": person_name.split()[0] if person_name else person_name,
		"company": company,
		"status": "Active",
		"date_of_birth": "1990-01-01",
		"date_of_joining": str(now_datetime().date()),
		"gender": "Male",
	})
	doc.insert(ignore_permissions=True)
	return doc.name


def auto_create_masters_for_row(row, template_type):
	"""
	Inspect a parsed row dict and auto-create any missing master records.
	Returns a list of strings describing what was created.
	"""
	created = []

	if template_type == "Merchandising Master Sheet (KA)":
		if row.get("customer_group"):
			if not frappe.db.exists("Customer Group", row["customer_group"]):
				ensure_customer_group(row["customer_group"])
				created.append(f"Customer Group: {row['customer_group']}")

		if row.get("customer"):
			if not frappe.db.exists("Customer", row["customer"]):
				ensure_customer(row["customer"], row.get("customer_group"))
				created.append(f"Customer: {row['customer']}")

		if row.get("fabric_mill"):
			if not frappe.db.exists("Supplier", row["fabric_mill"]):
				ensure_supplier(row["fabric_mill"])
				created.append(f"Supplier: {row['fabric_mill']}")

		for fab_key in ("fabric_1", "fabric_2", "fabric_3"):
			fab_val = row.get(fab_key)
			if fab_val and not frappe.db.exists("Fabric Master", fab_val.split()[0].upper() if fab_val else None):
				name = ensure_fabric_master(fab_val)
				if name:
					created.append(f"Fabric Master: {name}")

		item_code = row.get("kerp_style") or row.get("style_5digit")
		if item_code and not frappe.db.exists("Item", item_code):
			ensure_item(
				item_code,
				description=row.get("kerp_style"),
				product_type_4digit=row.get("product_type_4digit"),
				style_5digit=row.get("style_5digit"),
			)
			created.append(f"Item: {item_code}")

		if row.get("merchandiser"):
			existing = frappe.db.get_value("Employee", {"employee_name": row["merchandiser"]}, "name")
			if not existing:
				ensure_employee(row["merchandiser"])
				created.append(f"Employee: {row['merchandiser']}")

	elif template_type == "Fabric Library (KNT list)":
		code = row.get("fabric_code")
		if code and not frappe.db.exists("Fabric Master", code):
			ensure_fabric_master(f"{code} ({row.get('fabrication_description', '')})")
			created.append(f"Fabric Master: {code}")

	elif template_type == "Weekly Shipment Plan":
		if row.get("fabric_mill"):
			if not frappe.db.exists("Supplier", row["fabric_mill"]):
				ensure_supplier(row["fabric_mill"])
				created.append(f"Supplier: {row['fabric_mill']}")

		if row.get("merchandiser"):
			existing = frappe.db.get_value("Employee", {"employee_name": row["merchandiser"]}, "name")
			if not existing:
				ensure_employee(row["merchandiser"])
				created.append(f"Employee: {row['merchandiser']}")

	elif template_type in ("Yusen Vessel Booking", "Commercial Invoice & Packing List"):
		item_code = row.get("kerp_style") or row.get("kerp_plm_style")
		if item_code and not frappe.db.exists("Item", item_code):
			ensure_item(item_code)
			created.append(f"Item: {item_code}")

	return created
