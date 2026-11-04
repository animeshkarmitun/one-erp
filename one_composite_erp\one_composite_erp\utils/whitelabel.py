"""
White-Labeling Engine: Replace "ERPNext" with "OneERP" across the system.

Idempotent — safe to run multiple times (after_migrate hook, manual execute).
Follows AGENT.md: NO raw SQL writes, all changes via Frappe ORM.
"""
import frappe


def apply_oneerp_whitelabel():
	"""Master entry point: apply all OneERP branding changes."""
	_rename_workspaces()
	_rename_onboarding_and_shortcuts()
	_configure_website_settings()
	_configure_navbar_settings()
	_seed_translations()

	frappe.db.commit()
	frappe.clear_cache()
	frappe.logger().info("OneERP white-labeling applied successfully.")


def _rename_workspaces():
	"""Update title and label on Workspace records containing 'ERPNext'.
	Never touches `name` (primary key / URL slug) to avoid breaking references.
	"""
	workspaces = frappe.get_all(
		"Workspace",
		or_filters=[
			["title", "like", "%ERPNext%"],
			["label", "like", "%ERPNext%"],
		],
		fields=["name", "title", "label"],
	)

	for ws in workspaces:
		updates = {}
		if ws.title and "ERPNext" in ws.title:
			updates["title"] = ws.title.replace("ERPNext", "OneERP")
		if ws.label and "ERPNext" in ws.label:
			updates["label"] = ws.label.replace("ERPNext", "OneERP")
		if updates:
			for field, value in updates.items():
				frappe.db.set_value("Workspace", ws.name, field, value, update_modified=False)


def _rename_onboarding_and_shortcuts():
	"""Update titles/labels in Module Onboarding, Onboarding Step,
	Workspace Shortcut, and Workspace Link containing 'ERPNext'.
	"""
	targets = [
		("Module Onboarding", "title"),
		("Onboarding Step", "title"),
		("Workspace Shortcut", "label"),
		("Workspace Link", "label"),
	]

	for dt, field in targets:
		try:
			records = frappe.get_all(
				dt,
				filters=[[field, "like", "%ERPNext%"]],
				fields=["name", field],
			)
			for rec in records:
				old_val = rec.get(field)
				if old_val and "ERPNext" in old_val:
					frappe.db.set_value(
						dt, rec.name, field,
						old_val.replace("ERPNext", "OneERP"),
						update_modified=False,
					)
		except Exception:
			# DocType may not exist in minimal installs
			pass


def _configure_website_settings():
	"""Set app_name, title_prefix, disable_signup, app_logo, and favicon."""
	ws = frappe.get_doc("Website Settings")
	ws.app_name = "OneERP"

	if hasattr(ws, "title_prefix"):
		ws.title_prefix = "OneERP"

	ws.disable_signup = 1

	logo_path = "/assets/one_composite_erp/images/oneerp-logo.svg"
	ws.app_logo = logo_path

	if hasattr(ws, "favicon"):
		ws.favicon = logo_path

	if hasattr(ws, "splash_image"):
		ws.splash_image = logo_path

	ws.flags.ignore_permissions = True
	ws.save()


def _configure_navbar_settings():
	"""Remove default ERPNext help dropdown links from Navbar Settings,
	and set the custom app logo.
	"""
	try:
		navbar = frappe.get_doc("Navbar Settings")

		# Set custom app logo
		if hasattr(navbar, "app_logo"):
			navbar.app_logo = "/assets/one_composite_erp/images/oneerp-logo.svg"

		# Remove ERPNext-branded help dropdown items
		remove_keywords_label = [
			"ERPNext", "Documentation", "User Forum", "Report an Issue",
		]
		remove_keywords_url = [
			"erpnext.com", "discuss.erpnext.com", "github.com/frappe/erpnext",
		]

		indices_to_remove = []
		for i, item in enumerate(navbar.get("help_dropdown") or []):
			label = item.get("item_label") or ""
			url = item.get("item_url") or ""
			if any(kw in label for kw in remove_keywords_label):
				indices_to_remove.append(i)
			elif any(kw in url for kw in remove_keywords_url):
				indices_to_remove.append(i)

		for i in sorted(indices_to_remove, reverse=True):
			navbar.help_dropdown.pop(i)

		navbar.flags.ignore_permissions = True
		navbar.save()
	except Exception:
		pass


def _seed_translations():
	"""Insert or update Translation records for language 'en'."""
	translations = {
		"ERPNext": "OneERP",
		"ERPNext Settings": "OneERP Settings",
		"ERPNext Integrations": "OneERP Integrations",
		"Welcome to ERPNext": "Welcome to OneERP",
		"Login to ERPNext": "Login to OneERP",
		"Powered by ERPNext": "Powered by OneERP",
	}

	for source, translated in translations.items():
		existing = frappe.db.get_value(
			"Translation",
			{"source_text": source, "language": "en"},
			"name",
		)
		if existing:
			frappe.db.set_value(
				"Translation", existing,
				"translated_text", translated,
				update_modified=False,
			)
		else:
			doc = frappe.new_doc("Translation")
			doc.language = "en"
			doc.source_text = source
			doc.translated_text = translated
			doc.flags.ignore_permissions = True
			doc.insert()
