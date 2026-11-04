# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import json
import frappe
from frappe.model.document import Document


class GarmentExcelSyncLog(Document):
	pass


@frappe.whitelist()
def process_sync(docname):
	"""
	Whitelisted method to process an Excel sync.
	Downloads file -> parses -> auto-creates masters -> runs upsert (dry/commit).
	Updates the Garment Excel Sync Log document with results.
	"""
	doc = frappe.get_doc("Garment Excel Sync Log", docname)
	doc.status = "Processing"
	doc.save(ignore_permissions=True)
	frappe.db.commit()

	try:
		# Get the file path
		file_url = doc.excel_file
		if not file_url:
			frappe.throw("No Excel file attached.")

		file_path = _resolve_file_path(file_url)

		# Parse
		from one_composite_erp.one_composite_erp.utils.excel_parser import detect_and_parse
		parsed = detect_and_parse(file_path)

		if parsed.get("error"):
			doc.status = "Failed"
			doc.error_and_warning_log = parsed["error"]
			doc.save(ignore_permissions=True)
			return {"status": "Failed", "error": parsed["error"]}

		# Override template type if user explicitly selected one
		if doc.template_type and doc.template_type != "Auto-Detect":
			parsed["template_type"] = doc.template_type
		else:
			doc.template_type = parsed["template_type"]

		# Run upsert
		commit = doc.sync_mode == "Commit (Insert & Update)"
		parsed["sync_log_name"] = doc.name
		from one_composite_erp.one_composite_erp.utils.excel_upserter import run_upsert
		tpl_type, diff_rows, stats = run_upsert(parsed, commit=commit)

		# Update doc
		doc.rows_processed = len(parsed.get("rows", []))
		doc.rows_created = stats.get("created", 0)
		doc.rows_updated = stats.get("updated", 0)
		doc.masters_auto_created = stats.get("masters_created", 0)
		doc.diff_preview_json = json.dumps(diff_rows, default=str, indent=2)

		warnings = []
		for d in diff_rows:
			if d.get("error"):
				warnings.append(f"Row {d.get('row_num')}: {d['error']}")

		if commit:
			doc.status = "Completed with Warnings" if warnings else "Completed"
		else:
			doc.status = "Preview Ready"

		doc.error_and_warning_log = "\n".join(warnings) if warnings else ""
		doc.save(ignore_permissions=True)

		if commit:
			frappe.db.commit()

		return {
			"status": doc.status,
			"template_type": tpl_type,
			"rows_processed": doc.rows_processed,
			"rows_created": doc.rows_created,
			"rows_updated": doc.rows_updated,
			"masters_auto_created": doc.masters_auto_created,
		}

	except Exception as e:
		frappe.db.rollback()
		doc.reload()
		doc.status = "Failed"
		doc.error_and_warning_log = str(e)
		doc.save(ignore_permissions=True)
		frappe.db.commit()
		frappe.log_error(title="Excel Sync Error", message=frappe.get_traceback())
		return {"status": "Failed", "error": str(e)}


def _resolve_file_path(file_url):
	"""Resolve an attached file URL to an absolute file system path."""
	import os

	# 1. If path exists directly (whether absolute or relative to bench working directory)
	if os.path.exists(file_url):
		return os.path.abspath(file_url)

	# 2. Standard Frappe file paths
	if file_url.startswith("/private/files/") or file_url.startswith("/files/"):
		from frappe.utils.file_manager import get_file_path
		return get_file_path(file_url)

	# 3. Public or private site files
	cleaned = file_url.lstrip("/")
	site_pub = frappe.get_site_path("public", cleaned)
	if os.path.exists(site_pub):
		return site_pub

	site_priv = frappe.get_site_path("private", cleaned)
	if os.path.exists(site_priv):
		return site_priv

	site_direct = frappe.get_site_path(cleaned)
	if os.path.exists(site_direct):
		return site_direct

	return site_pub
