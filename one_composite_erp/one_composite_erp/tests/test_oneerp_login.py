"""
Prompt 12 Verification: Custom OneERP Login Experience Test Suite.

Covers:
  - 8 new Sourcing / Procurement / Store / QC roles installed
  - Dual login identifier resolution (Email / Employee ID)
  - Role-based post-login workspace routing (incl. priority + fallback)
  - on_session_creation hook cache mechanism
  - Persona / home-route APIs
"""
import unittest

import frappe
from frappe.tests.utils import FrappeTestCase

from one_composite_erp.one_composite_erp.utils.login_router import (
    DEFAULT_ROUTE,
    DEMO_PERSONAS,
    EXECUTIVE_ROUTE,
    MASTER_SHEET_ROUTE,
    ROLE_HOME_ROUTES,
    STORE_OPS_ROUTE,
    get_home_route,
    get_home_route_for_user,
    get_persona_routes,
    on_session_creation,
)
from one_composite_erp.setup.install import SOURCING_PROCUREMENT_ROLES, setup_roles
from one_composite_erp.www.login import resolve_login_identifier

TEST_USER = "p12.persona@onegroup.test"
TEST_EMPLOYEE_NUMBER = "OCM-9001"


def make_test_user(email=TEST_USER, role=None):
    if not frappe.db.exists("User", email):
        user = frappe.get_doc(
            {
                "doctype": "User",
                "email": email,
                "first_name": "P12",
                "last_name": "Persona",
                "enabled": 1,
            }
        ).insert(ignore_permissions=True)

    frappe.db.delete("Has Role", {"parent": email})
    if role:
        frappe.get_doc("User", email).add_roles(role)
    return email


def make_test_employee(email=TEST_USER, employee_number=TEST_EMPLOYEE_NUMBER):
    """Create a User + linked Employee (idempotent within a test)."""
    make_test_user(email=email)
    existing = frappe.db.exists("Employee", {"user_id": email})
    if existing:
        return existing

    company = frappe.get_all("Company", pluck="name", limit=1)
    if not company:
        raise unittest.SkipTest("No Company on site — cannot create Employee")

    employee = frappe.get_doc(
        {
            "doctype": "Employee",
            "employee_number": employee_number,
            "first_name": "P12",
            "last_name": "Persona",
            "employee_name": "P12 Persona",
            "company": company[0],
            "gender": "Male",
            "date_of_birth": "1990-01-01",
            "date_of_joining": "2026-01-01",
            "user_id": email,
            "status": "Active",
        }
    ).insert(ignore_permissions=True)
    return employee.name


class TestOneERPLogin(FrappeTestCase):
    def setUp(self):
        setup_roles()

    # ── Roles ───────────────────────────────────────────────────────────
    def test_prompt12_roles_installed(self):
        """All 8 new Sourcing / Procurement / Store / QC roles must exist."""
        for role_name in SOURCING_PROCUREMENT_ROLES:
            self.assertTrue(
                frappe.db.exists("Role", role_name),
                f"Role missing: {role_name}",
            )
            role_doc = frappe.get_doc("Role", role_name)
            self.assertEqual(role_doc.desk_access, 1, f"{role_name} needs desk access")

    # ── Dual login identifier resolution ────────────────────────────────
    def test_resolve_identifier_email_passthrough(self):
        """Identifiers containing '@' pass through unchanged."""
        email = "director@onegroup.com"
        self.assertEqual(resolve_login_identifier(email), email)
        self.assertEqual(resolve_login_identifier("  " + email + " "), email)

    def test_resolve_identifier_employee_number(self):
        """Employee ID (employee_number, e.g. OCM-9001) resolves to user email."""
        emp_name = make_test_employee()
        self.assertTrue(emp_name)
        self.assertEqual(resolve_login_identifier(TEST_EMPLOYEE_NUMBER), TEST_USER)

    def test_resolve_identifier_employee_doc_name(self):
        """Employee.name (e.g. HR-EMP-00001) also resolves to user email."""
        emp_name = make_test_employee()
        self.assertEqual(resolve_login_identifier(emp_name), TEST_USER)

    def test_resolve_identifier_unknown_returns_none(self):
        """Unknown non-email identifiers return None (framework fallback)."""
        self.assertIsNone(resolve_login_identifier("OCM-DOES-NOT-EXIST"))

    # ── Role-based routing ──────────────────────────────────────────────
    def test_every_persona_role_maps_to_intended_route(self):
        """The full role -> intended-route table is configured per spec."""
        mapping = dict(ROLE_HOME_ROUTES)
        self.assertEqual(mapping["MD / CEO"], EXECUTIVE_ROUTE)
        self.assertEqual(mapping["CFO"], EXECUTIVE_ROUTE)
        self.assertEqual(mapping["HO Group Procurement Director"], EXECUTIVE_ROUTE)
        self.assertEqual(mapping["HO Procurement Manager"], "/app/oneerp-procurement-cockpit")
        self.assertEqual(
            mapping["HO Procurement Officer - Trims & Packing"],
            "/app/oneerp-procurement-cockpit",
        )
        self.assertEqual(mapping["Garment Merchandising Manager"], MASTER_SHEET_ROUTE)
        self.assertEqual(mapping["Factory Merchandiser"], MASTER_SHEET_ROUTE)
        self.assertEqual(mapping["Factory Store Manager"], STORE_OPS_ROUTE)
        self.assertEqual(mapping["Factory Store Keeper"], STORE_OPS_ROUTE)
        self.assertEqual(mapping["Factory QC Inspector"], "/app/oneerp-qc-panel")
        self.assertEqual(
            mapping["Production Floor Supervisor"], "/app/oneerp-floor-requisition"
        )

    def test_home_route_per_persona_role_with_page_guard(self):
        """A user holding each installed persona role lands on the route if
        the page exists, otherwise gracefully falls back to /app (staged
        rollout guard). Uninstalled roles (MD / CEO, CFO) are covered by the
        mapping-table test."""
        from one_composite_erp.one_composite_erp.utils.login_router import _page_exists

        for role_name, route in ROLE_HOME_ROUTES:
            if not frappe.db.exists("Role", role_name):
                continue
            make_test_user(role=role_name)
            expected = route if _page_exists(route) else DEFAULT_ROUTE
            self.assertEqual(
                get_home_route_for_user(TEST_USER),
                expected,
                f"Routing failed for role {role_name}",
            )

    def test_merchandiser_lands_on_master_sheet_today(self):
        """garment-master-sheet page is installed: merchandisers route to it."""
        make_test_user(role="Garment Merchandising Manager")
        self.assertEqual(get_home_route_for_user(TEST_USER), MASTER_SHEET_ROUTE)

    def test_role_priority_executive_over_store(self):
        """A user holding executive + store roles lands on the executive route
        (priority ordering), all pages assumed available."""
        from unittest.mock import patch

        from one_composite_erp.one_composite_erp.utils import login_router

        make_test_user()
        frappe.get_doc("User", TEST_USER).add_roles(
            "HO Group Procurement Director", "Factory Store Keeper"
        )

        with patch.object(login_router, "_page_exists", return_value=True):
            self.assertEqual(get_home_route_for_user(TEST_USER), EXECUTIVE_ROUTE)

    def test_guest_and_unknown_fallback(self):
        """Guest resolves to default; a user without persona roles falls back."""
        self.assertEqual(get_home_route_for_user("Guest"), DEFAULT_ROUTE)
        make_test_user(role="System Manager")  # not a persona role
        self.assertEqual(get_home_route_for_user(TEST_USER), DEFAULT_ROUTE)

    # ── on_session_creation hook ────────────────────────────────────────
    def test_on_session_creation_sets_redirect_cache(self):
        """The hook writes the persona route into redirect_after_login cache."""
        make_test_user(role="Garment Merchandising Manager")
        original_user = frappe.session.user
        try:
            frappe.session.user = TEST_USER
            frappe.cache.hdel("redirect_after_login", TEST_USER)
            on_session_creation()
            self.assertEqual(
                frappe.cache.hget("redirect_after_login", TEST_USER),
                MASTER_SHEET_ROUTE,
            )
        finally:
            frappe.session.user = original_user
            frappe.cache.hdel("redirect_after_login", TEST_USER)

    # ── Whitelisted APIs ────────────────────────────────────────────────
    def test_get_home_route_api(self):
        """get_home_route returns a route for the current (Administrator) session."""
        result = get_home_route()
        self.assertIn("route", result)
        self.assertTrue(result["route"].startswith("/app"))

    def test_get_persona_routes_api(self):
        """Persona bar API returns all 6 personas with availability flags."""
        data = get_persona_routes()
        self.assertTrue(data["can_view"])
        self.assertEqual(len(data["personas"]), len(DEMO_PERSONAS))

        labels = [p["route"] for p in data["personas"]]
        self.assertIn(MASTER_SHEET_ROUTE, labels)
        for persona in data["personas"]:
            self.assertIn("available", persona)
            self.assertIn("label", persona)
            self.assertTrue(persona["route"].startswith("/app/"))
        # master sheet is installed today
        master = [p for p in data["personas"] if p["route"] == MASTER_SHEET_ROUTE][0]
        self.assertTrue(master["available"])
