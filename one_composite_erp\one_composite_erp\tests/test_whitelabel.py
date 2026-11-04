"""
Prompt 11 Verification: OneERP White-Labeling Test Suite.

Tests that the white-labeling engine has correctly replaced 'ERPNext'
with 'OneERP' in Workspaces, Website Settings, and Translations.
"""
import frappe
from frappe.tests.utils import FrappeTestCase

from one_composite_erp.one_composite_erp.utils.whitelabel import apply_oneerp_whitelabel


class TestWhitelabel(FrappeTestCase):

	def setUp(self):
		# Ensure whitelabel has been applied before assertions
		apply_oneerp_whitelabel()

	def test_workspace_titles_rebranded(self):
		"""Verify that Workspace records originally containing 'ERPNext'
		now have title and label set to 'OneERP ...'."""
		# Check that no workspace title still contains "ERPNext"
		erpnext_workspaces = frappe.get_all(
			"Workspace",
			or_filters=[
				["title", "like", "%ERPNext%"],
				["label", "like", "%ERPNext%"],
			],
			fields=["name", "title", "label"],
		)
		self.assertEqual(
			len(erpnext_workspaces), 0,
			f"Found workspaces still containing 'ERPNext': {erpnext_workspaces}",
		)

		# Verify specific known workspaces have OneERP labels
		for ws_name in ["ERPNext Settings", "ERPNext Integrations"]:
			if frappe.db.exists("Workspace", ws_name):
				ws = frappe.get_doc("Workspace", ws_name)
				if ws.title:
					self.assertNotIn("ERPNext", ws.title)
					self.assertIn("OneERP", ws.title)
				if ws.label:
					self.assertNotIn("ERPNext", ws.label)
					self.assertIn("OneERP", ws.label)

	def test_website_settings_rebranded(self):
		"""Verify Website Settings has app_name set to 'OneERP'."""
		ws = frappe.get_doc("Website Settings")
		self.assertEqual(ws.app_name, "OneERP")
		self.assertEqual(ws.disable_signup, 1)
		self.assertIn("oneerp-logo", ws.app_logo or "")

	def test_translations_seeded(self):
		"""Verify that Translation records exist for 'ERPNext' -> 'OneERP'."""
		expected = {
			"ERPNext": "OneERP",
			"ERPNext Settings": "OneERP Settings",
			"ERPNext Integrations": "OneERP Integrations",
		}

		for source, translated in expected.items():
			stored = frappe.db.get_value(
				"Translation",
				{"source_text": source, "language": "en"},
				"translated_text",
			)
			self.assertEqual(
				stored, translated,
				f"Translation for '{source}' expected '{translated}', got '{stored}'",
			)

	def test_frappe_translate_returns_oneerp(self):
		"""Verify that frappe._('ERPNext Settings') returns 'OneERP Settings'
		after translations are loaded."""
		# Clear translation cache so freshly-seeded records are picked up
		frappe.cache.delete_key("lang_en")
		frappe.cache.delete_key("translation_assets:en")

		# frappe._ uses get_all translations; after clear_cache the
		# Translation records we seeded should take effect
		result = frappe._("ERPNext Settings")
		self.assertEqual(result, "OneERP Settings")
