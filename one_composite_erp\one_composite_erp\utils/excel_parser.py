# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import re
from datetime import date, datetime
import openpyxl

# ---------- Helpers ----------

def _normalize(val):
	if val is None:
		return None
	s = str(val).strip()
	return s if s else None

def _to_int(val):
	try:
		return int(float(val))
	except (TypeError, ValueError):
		return 0

def _to_float(val):
	try:
		return round(float(val), 4)
	except (TypeError, ValueError):
		return 0.0

def _to_date(val):
	if isinstance(val, datetime):
		return val.date()
	if isinstance(val, date):
		return val
	if isinstance(val, (int, float)) and 35000 < val < 65000:
		from datetime import timedelta
		return date(1899, 12, 30) + timedelta(days=int(val))
	if isinstance(val, str):
		val = val.strip()
		try:
			f_val = float(val)
			if 35000 < f_val < 65000:
				from datetime import timedelta
				return date(1899, 12, 30) + timedelta(days=int(f_val))
		except ValueError:
			pass
		for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%m/%d/%Y", "%d-%m-%Y"):
			try:
				return datetime.strptime(val, fmt).date()
			except ValueError:
				continue
	return None


# ---------- Header Scanner ----------

TEMPLATE_SIGNATURES = {
	"Merchandising Master Sheet (KA)": ["season", "cust group", "confirmed qty", "ex-fty", "fabric#1"],
	"Fabric Library (KNT list)": ["code#", "fabrication", "fafa dia"],
	"Weekly Shipment Plan": ["sl", "style", "mr", "fab: mill", "g. t."],
	"Yusen Vessel Booking": ["k-erp bulk#", "pcs per ctn", "wt per ctn", "cbms"],
	"Commercial Invoice & Packing List": ["manufacturing", "component style", "hts_code", "packing slip"],
}

def find_header_row(sheet, signature_columns, max_scan=35):
	for row_idx in range(1, min(max_scan + 1, sheet.max_row + 1)):
		cell_values = [str(c.value or "").strip().lower() for c in sheet[row_idx]]
		joined = " | ".join(cell_values)
		matches = sum(1 for sig in signature_columns if sig in joined)
		if matches >= min(3, len(signature_columns)):
			return row_idx
	return None

def _build_col_map(sheet, header_row):
	col_map = {}
	for cell in sheet[header_row]:
		val = _normalize(cell.value)
		if val:
			col_map[val.lower()] = cell.column - 1  # 0-based index
	return col_map

def _get_col(row_cells, col_map, *keys):
	for k in keys:
		idx = col_map.get(k.lower())
		if idx is not None and idx < len(row_cells):
			return row_cells[idx].value
	return None


# ---------- Template Detector ----------

def detect_template_type(wb):
	for sheet_name in wb.sheetnames:
		sheet = wb[sheet_name]
		for tpl_type, sigs in TEMPLATE_SIGNATURES.items():
			hr = find_header_row(sheet, sigs)
			if hr is not None:
				return tpl_type, sheet, hr
	return None, None, None


def load_any_workbook(file_path):
	if str(file_path).lower().endswith(".xls"):
		import xlrd
		rb = xlrd.open_workbook(file_path)
		wb = openpyxl.Workbook()
		wb.remove(wb.active)
		for sheet_idx in range(rb.nsheets):
			rs = rb.sheet_by_index(sheet_idx)
			ws = wb.create_sheet(title=rs.name.strip())
			for r in range(rs.nrows):
				row_vals = rs.row_values(r)
				ws.append(row_vals)
		return wb
	else:
		return openpyxl.load_workbook(file_path, data_only=True)


# ---------- Main Entry Point ----------

def detect_and_parse(file_path):
	wb = load_any_workbook(file_path)
	tpl_type, sheet, header_row = detect_template_type(wb)

	if tpl_type is None:
		return {"template_type": None, "rows": [], "sheet_name": None, "header_row": None,
				"error": "Could not auto-detect template type from any sheet."}

	parsers = {
		"Merchandising Master Sheet (KA)": parse_merchandising_sheet,
		"Fabric Library (KNT list)": parse_fabric_library,
		"Weekly Shipment Plan": parse_weekly_shipment,
		"Yusen Vessel Booking": parse_vessel_booking,
		"Commercial Invoice & Packing List": parse_commercial_invoice,
	}

	rows = parsers[tpl_type](sheet, header_row)
	return {
		"template_type": tpl_type,
		"rows": rows,
		"sheet_name": sheet.title,
		"header_row": header_row,
	}


# ---------- Merchandising Master Sheet (KA) ----------

_KA_MAP = {
	"season": ["season"],
	"factory_unit": ["factory", "unit"],
	"account_holder": ["account"],
	"customer_group": ["cust group", "customer group"],
	"customer": ["customer"],
	"bulk_no": ["bulk#", "bulk no", "k-erp bulk#"],
	"hbi_po": ["hbi_po", "hbi po", "po#"],
	"product_type_4digit": ["product type", "4 digit"],
	"style_5digit": ["5 digit st#", "5 digit style", "5 digit"],
	"kerp_style": ["style #", "style#", "k-erp style"],
	"confirmed_qty": ["confirmed qty", "confirmed"],
	"ex_fty_date": ["ex-fty", "ex fty"],
	"fabric_mill": ["mill"],
	"fabric_1": ["fabric#1", "fabric 1"],
	"fabric_2": ["fabric#2", "fabric 2"],
	"fabric_3": ["fabric#3", "fabric 3"],
	"supplier_pi_no": ["pi #", "pi#", "pi no"],
	"fabric_etd": ["fabric etd", "etd"],
	"fabric_eta": ["fabric eta", "eta"],
	"embellishment": ["embellishment"],
	"art_code": ["art"],
	"rate": ["final price", "price", "rate"],
	"scale": ["scale"],
	"merchandiser": ["fty mrcd", "merchandiser"],
	"shipped_qty": ["shipped"],
}

def _resolve_col(col_map, aliases):
	for alias in aliases:
		for key in col_map:
			if alias in key:
				return col_map[key]
	return None

def parse_merchandising_sheet(sheet, header_row):
	col_map = _build_col_map(sheet, header_row)

	field_col = {}
	for field, aliases in _KA_MAP.items():
		idx = _resolve_col(col_map, aliases)
		field_col[field] = idx

	rows = []
	for row_idx in range(header_row + 1, sheet.max_row + 1):
		cells = list(sheet[row_idx])
		qty_idx = field_col.get("confirmed_qty")
		style_idx = field_col.get("kerp_style") or field_col.get("style_5digit")

		qty_val = cells[qty_idx].value if qty_idx is not None and qty_idx < len(cells) else None
		style_val = cells[style_idx].value if style_idx is not None and style_idx < len(cells) else None

		if not _to_int(qty_val) and not _normalize(style_val):
			continue

		def _g(field):
			idx = field_col.get(field)
			if idx is not None and idx < len(cells):
				return cells[idx].value
			return None

		row = {
			"_row_num": row_idx,
			"season": _normalize(_g("season")),
			"factory_unit": _normalize(_g("factory_unit")),
			"account_holder": _normalize(_g("account_holder")),
			"customer_group": _normalize(_g("customer_group")),
			"customer": _normalize(_g("customer")),
			"bulk_no": _normalize(_g("bulk_no")),
			"hbi_po": _normalize(_g("hbi_po")),
			"product_type_4digit": _normalize(_g("product_type_4digit")),
			"style_5digit": _normalize(_g("style_5digit")),
			"kerp_style": _normalize(_g("kerp_style")),
			"confirmed_qty": _to_int(_g("confirmed_qty")),
			"ex_fty_date": _to_date(_g("ex_fty_date")),
			"fabric_mill": _normalize(_g("fabric_mill")),
			"fabric_1": _normalize(_g("fabric_1")),
			"fabric_2": _normalize(_g("fabric_2")),
			"fabric_3": _normalize(_g("fabric_3")),
			"supplier_pi_no": _normalize(_g("supplier_pi_no")),
			"fabric_etd": _to_date(_g("fabric_etd")),
			"fabric_eta": _to_date(_g("fabric_eta")),
			"embellishment": _normalize(_g("embellishment")),
			"art_code": _normalize(_g("art_code")),
			"rate": _to_float(_g("rate")),
			"scale": _normalize(_g("scale")),
			"merchandiser": _normalize(_g("merchandiser")),
			"shipped_qty": _to_int(_g("shipped_qty")),
		}
		rows.append(row)

	return rows


# ---------- Fabric Library (KNT list) ----------

def parse_fabric_library(sheet, header_row):
	col_map = _build_col_map(sheet, header_row)

	rows = []
	for row_idx in range(header_row + 1, sheet.max_row + 1):
		cells = list(sheet[row_idx])

		code_idx = _resolve_col(col_map, ["code#", "code", "fabric code"])
		desc_idx = _resolve_col(col_map, ["fabrication", "description"])

		if code_idx is None:
			continue

		code_val = _normalize(cells[code_idx].value) if code_idx < len(cells) else None
		if not code_val:
			continue

		desc_val = _normalize(cells[desc_idx].value) if desc_idx is not None and desc_idx < len(cells) else ""

		gsm = 0
		m = re.search(r"(\d+)\s*GSM", desc_val or "", re.IGNORECASE)
		if m:
			gsm = int(m.group(1))

		prefix = code_val[:3].upper()
		cat_map = {"KNT": "Knit", "FLC": "Fleece", "RIB": "Rib", "WVN": "Woven", "BRN": "Burnout"}
		category = cat_map.get(prefix, "Knit")

		old_code_idx = _resolve_col(col_map, ["old code", "replaced"])
		comp_idx = _resolve_col(col_map, ["composition", "fiber"])
		fafa_idx = _resolve_col(col_map, ["fafa dia", "fafa"])
		marb_idx = _resolve_col(col_map, ["marbtex dia", "marbtex"])
		udt_idx = _resolve_col(col_map, ["udt dia", "udt"])
		kctex_idx = _resolve_col(col_map, ["kctex dia", "kctex"])

		def _cv(idx):
			return _normalize(cells[idx].value) if idx is not None and idx < len(cells) else None

		row = {
			"_row_num": row_idx,
			"fabric_code": code_val,
			"fabrication_description": desc_val,
			"fabric_category": category,
			"gsm": gsm,
			"composition": _cv(comp_idx) or desc_val,
			"old_fabric_code": _cv(old_code_idx),
			"fafa_dia": _cv(fafa_idx),
			"marbtex_dia": _cv(marb_idx),
			"udt_dia": _cv(udt_idx),
			"kctex_dia": _cv(kctex_idx),
		}
		rows.append(row)

	return rows


# ---------- Weekly Shipment Plan ----------

def parse_weekly_shipment(sheet, header_row):
	col_map = _build_col_map(sheet, header_row)
	header_cells = list(sheet[header_row])

	static_fields = {
		"sl": _resolve_col(col_map, ["sl"]),
		"style": _resolve_col(col_map, ["style"]),
		"merchandiser": _resolve_col(col_map, ["mr", "merchandiser"]),
		"factory_unit": _resolve_col(col_map, ["u", "unit"]),
		"description": _resolve_col(col_map, ["description"]),
		"fabric_mill": _resolve_col(col_map, ["fab: mill", "fab:mill", "mill"]),
		"fabrication": _resolve_col(col_map, ["fabrication"]),
	}

	tba_idx = _resolve_col(col_map, ["tba"])
	gt_idx = _resolve_col(col_map, ["g. t.", "g.t.", "grand total", "gt"])

	date_columns = []
	for cell in header_cells:
		val = cell.value
		idx = cell.column - 1
		skip_idxs = set(v for v in static_fields.values() if v is not None)
		if tba_idx is not None:
			skip_idxs.add(tba_idx)
		if gt_idx is not None:
			skip_idxs.add(gt_idx)
		if idx in skip_idxs:
			continue
		d = _to_date(val)
		if d:
			date_columns.append((idx, d))

	stop_words = {"local", "import", "total", "product type", "merchandiser", "garment dye", "g/dye"}

	rows = []
	for row_idx in range(header_row + 1, sheet.max_row + 1):
		cells = list(sheet[row_idx])

		sl_idx = static_fields.get("sl")
		sl_val = cells[sl_idx].value if sl_idx is not None and sl_idx < len(cells) else None

		first_text = ""
		for sf_idx in [static_fields.get("style"), static_fields.get("description"), static_fields.get("fabrication")]:
			if sf_idx is not None and sf_idx < len(cells):
				t = _normalize(cells[sf_idx].value)
				if t:
					first_text = t.lower()
					break

		if not _to_int(sl_val) and any(sw in first_text for sw in stop_words):
			break

		style_idx = static_fields.get("style")
		style_val = _normalize(cells[style_idx].value) if style_idx is not None and style_idx < len(cells) else None
		if not style_val:
			continue

		def _cv(key):
			idx = static_fields.get(key)
			return _normalize(cells[idx].value) if idx is not None and idx < len(cells) else None

		allocs = []
		for dc_idx, dc_date in date_columns:
			qty = _to_int(cells[dc_idx].value) if dc_idx < len(cells) else 0
			if qty:
				allocs.append({"date": str(dc_date), "qty": qty})

		tba_qty = _to_int(cells[tba_idx].value) if tba_idx is not None and tba_idx < len(cells) else 0
		if tba_qty:
			allocs.append({"date": "TBA", "qty": tba_qty, "is_tba": True})

		row = {
			"_row_num": row_idx,
			"style": style_val,
			"merchandiser": _cv("merchandiser"),
			"factory_unit": _cv("factory_unit"),
			"description": _cv("description"),
			"fabric_mill": _cv("fabric_mill"),
			"fabrication": _cv("fabrication"),
			"grand_total": _to_int(cells[gt_idx].value) if gt_idx is not None and gt_idx < len(cells) else 0,
			"weekly_allocations": allocs,
		}
		rows.append(row)

	return rows


# ---------- Yusen Vessel Booking ----------

def parse_vessel_booking(sheet, header_row):
	col_map = _build_col_map(sheet, header_row)

	field_aliases = {
		"kerp_bulk_no": ["k-erp bulk#", "bulk#", "bulk"],
		"four_digit_style": ["4 digit", "style", "4-digit"],
		"kerp_style": ["k-erp style", "kerp style"],
		"utw_po_no": ["utw po", "po#", "po no"],
		"packing_slip_id": ["packing slip", "asn"],
		"color_code": ["color"],
		"size_code": ["size"],
		"qty_units": ["qty", "quantity", "pcs"],
		"uom_type": ["uom"],
		"pcs_per_ctn": ["pcs per ctn", "pcs/ctn"],
		"wt_per_ctn_kg": ["wt per ctn", "gross wt/ctn"],
		"net_wt_per_ctn_kg": ["net wt", "net wt/ctn"],
		"ctn_length_in": ["length", "ctn l"],
		"ctn_width_in": ["width", "ctn w"],
		"ctn_height_in": ["height", "ctn h"],
		"online_ebooking_no": ["e-booking", "ebooking", "online"],
		"dc_code": ["dc", "dc code"],
		"draft_invoice_group": ["inv #", "invoice", "draft inv"],
	}

	field_col = {}
	for field, aliases in field_aliases.items():
		field_col[field] = _resolve_col(col_map, aliases)

	rows = []
	for row_idx in range(header_row + 1, sheet.max_row + 1):
		cells = list(sheet[row_idx])

		qty_idx = field_col.get("qty_units")
		qty_val = _to_int(cells[qty_idx].value) if qty_idx is not None and qty_idx < len(cells) else 0
		if not qty_val:
			style_idx = field_col.get("kerp_bulk_no") or field_col.get("four_digit_style")
			sv = _normalize(cells[style_idx].value) if style_idx is not None and style_idx < len(cells) else None
			if not sv or any(kw in (sv or "").lower() for kw in ["total", "subtotal", "grand"]):
				continue

		def _g(field):
			idx = field_col.get(field)
			if idx is not None and idx < len(cells):
				return cells[idx].value
			return None

		row = {
			"_row_num": row_idx,
			"kerp_bulk_no": _normalize(_g("kerp_bulk_no")),
			"four_digit_style": _normalize(_g("four_digit_style")),
			"kerp_style": _normalize(_g("kerp_style")),
			"utw_po_no": _normalize(_g("utw_po_no")),
			"packing_slip_id": _normalize(_g("packing_slip_id")),
			"color_code": _normalize(_g("color_code")) or "ASST",
			"size_code": _normalize(_g("size_code")) or "ASST",
			"qty_units": qty_val or _to_int(_g("qty_units")),
			"uom_type": _normalize(_g("uom_type")) or "EA",
			"pcs_per_ctn": _to_int(_g("pcs_per_ctn")) or 24,
			"wt_per_ctn_kg": _to_float(_g("wt_per_ctn_kg")),
			"net_wt_per_ctn_kg": _to_float(_g("net_wt_per_ctn_kg")),
			"ctn_length_in": _to_float(_g("ctn_length_in")) or 27.0,
			"ctn_width_in": _to_float(_g("ctn_width_in")) or 15.0,
			"ctn_height_in": _to_float(_g("ctn_height_in")) or 16.0,
			"online_ebooking_no": _normalize(_g("online_ebooking_no")),
			"dc_code": _normalize(_g("dc_code")) or "WAX",
			"draft_invoice_group": _normalize(_g("draft_invoice_group")),
		}
		rows.append(row)

	return rows


# ---------- Commercial Invoice & Packing List ----------

def parse_commercial_invoice(sheet, header_row):
	col_map = _build_col_map(sheet, header_row)

	field_aliases = {
		"component_style": ["component style", "manufacturing", "style"],
		"selling_bulk_no": ["bulk#", "bulk", "selling bulk"],
		"kerp_plm_style": ["kerp", "plm style", "k-erp style"],
		"cpsc_id": ["cpsc", "cpsc id"],
		"buyer_po_no": ["po#", "buyer po", "po no"],
		"packing_slip_asn": ["packing slip", "asn"],
		"hts_code": ["hts", "hts_code", "hts code"],
		"qty": ["qty", "quantity", "shipped qty"],
		"rate": ["unit rate", "rate", "price"],
		"pcs_per_ctn": ["pcs per ctn", "pcs/ctn"],
		"ctn_l": ["length", "ctn l"],
		"ctn_w": ["width", "ctn w"],
		"ctn_h": ["height", "ctn h"],
	}

	field_col = {}
	for field, aliases in field_aliases.items():
		field_col[field] = _resolve_col(col_map, aliases)

	rows = []
	for row_idx in range(header_row + 1, sheet.max_row + 1):
		cells = list(sheet[row_idx])

		qty_idx = field_col.get("qty")
		qty_val = _to_int(cells[qty_idx].value) if qty_idx is not None and qty_idx < len(cells) else 0
		if not qty_val:
			continue

		def _g(field):
			idx = field_col.get(field)
			if idx is not None and idx < len(cells):
				return cells[idx].value
			return None

		row = {
			"_row_num": row_idx,
			"component_style": _normalize(_g("component_style")),
			"selling_bulk_no": _normalize(_g("selling_bulk_no")),
			"kerp_plm_style": _normalize(_g("kerp_plm_style")),
			"cpsc_id": _normalize(_g("cpsc_id")),
			"buyer_po_no": _normalize(_g("buyer_po_no")),
			"packing_slip_asn": _normalize(_g("packing_slip_asn")),
			"hts_code": _normalize(_g("hts_code")),
			"qty": qty_val,
			"rate": _to_float(_g("rate")),
			"pcs_per_ctn": _to_int(_g("pcs_per_ctn")) or 24,
			"ctn_l": _to_float(_g("ctn_l")) or 27.0,
			"ctn_w": _to_float(_g("ctn_w")) or 15.0,
			"ctn_h": _to_float(_g("ctn_h")) or 16.0,
		}
		rows.append(row)

	return rows
