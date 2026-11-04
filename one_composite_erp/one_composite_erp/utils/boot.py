"""
Boot session override: apply OneERP branding at runtime in the Desk boot payload.
"""
import frappe


def boot_session(bootinfo):
	"""Called via extend_bootinfo hook. Patches the boot payload so the
	Desk sidebar, navbar, and browser tab all show 'OneERP' instead of 'ERPNext'.
	"""
	# Override app_name in system defaults
	if hasattr(bootinfo, "sysdefaults") and isinstance(bootinfo.sysdefaults, dict):
		bootinfo.sysdefaults["app_name"] = "OneERP"

	# Replace "ERPNext" in allowed_workspaces (drives sidebar labels)
	if hasattr(bootinfo, "allowed_workspaces") and bootinfo.allowed_workspaces:
		for ws in bootinfo.allowed_workspaces:
			if isinstance(ws, dict):
				for key in ("title", "label"):
					val = ws.get(key)
					if val and isinstance(val, str) and "ERPNext" in val:
						ws[key] = val.replace("ERPNext", "OneERP")

	# Set custom logo URL
	bootinfo["app_logo_url"] = "/assets/one_composite_erp/images/oneerp-logo.svg"
