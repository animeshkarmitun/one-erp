"""
Prompt 12: Role-Based Post-Login Workspace Router.

Routes every user to the cockpit of their persona automatically after
login. Used by:
  - the `on_session_creation` hook (redirect_after_login cache so the
    framework surfaces it as `redirect_to` in the login response),
  - the custom OneERP login page (`www/login.py` -> client redirect),
  - the Demo Persona Switcher Bar on the Desk.
"""
import frappe

# ---------------------------------------------------------------------------
# Persona -> Landing route configuration (checked in priority order)
# ---------------------------------------------------------------------------
EXECUTIVE_ROUTE = "/app/oneerp-executive-dashboard"
PROCUREMENT_ROUTE = "/app/oneerp-procurement-cockpit"
MASTER_SHEET_ROUTE = "/app/garment-master-sheet"
STORE_OPS_ROUTE = "/app/oneerp-store-ops"
QC_PANEL_ROUTE = "/app/oneerp-qc-panel"
FLOOR_REQUISITION_ROUTE = "/app/oneerp-floor-requisition"
PRODUCTION_BOARD_ROUTE = "/app/oneerp-production-board"
PACKING_ROUTE = "/app/oneerp-packing-floor"
EXPORT_DESK_ROUTE = "/app/oneerp-export-desk"
DEFAULT_ROUTE = "/app"

# Priority order matters: a user holding multiple roles lands on the
# most senior cockpit first.
ROLE_HOME_ROUTES = [
    # Tier 1: Head Office Executives
    ("MD / CEO", EXECUTIVE_ROUTE),
    ("CFO", EXECUTIVE_ROUTE),
    ("HO Group Procurement Director", EXECUTIVE_ROUTE),
    # Tier 2: Head Office Procurement team
    ("HO Procurement Manager", PROCUREMENT_ROUTE),
    ("HO Procurement Officer - Fabric", PROCUREMENT_ROUTE),
    ("HO Procurement Officer - Trims & Packing", PROCUREMENT_ROUTE),
    # Tier 3: Merchandising
    ("Garment Merchandising Manager", MASTER_SHEET_ROUTE),
    ("Factory Merchandiser", MASTER_SHEET_ROUTE),
    # Tier 4: Factory Stores
    ("Factory Store Manager", STORE_OPS_ROUTE),
    ("Factory Store Keeper", STORE_OPS_ROUTE),
    # Tier 5: Factory Quality
    ("Factory QC Inspector", QC_PANEL_ROUTE),
    # Tier 6: Cutting / Production floor
    ("Production Floor Supervisor", FLOOR_REQUISITION_ROUTE),
    # Tier 7: Production planning / Finishing-Packing / Export docs
    ("Garment Planning Officer", PRODUCTION_BOARD_ROUTE),
    ("Packing and Finishing Supervisor", PACKING_ROUTE),
    ("Commercial Export Executive", EXPORT_DESK_ROUTE),
]

# Demo Persona Switcher Bar (visible only to System Manager / Demo Admin)
DEMO_PERSONAS = [
    {"icon": "\U0001F3E2", "label": "HO Executive", "label_bn": "হেড অফিস এক্সিকিউটিভ",
     "route": EXECUTIVE_ROUTE, "page": "oneerp-executive-dashboard", "phase": "Prompt 15"},
    {"icon": "\U0001F4CB", "label": "HO Procurement Cockpit", "label_bn": "প্রকিউরমেন্ট ককপিট",
     "route": PROCUREMENT_ROUTE, "page": "oneerp-procurement-cockpit", "phase": "Prompt 14"},
    {"icon": "\U0001F4CA", "label": "Master Sheet", "label_bn": "মাস্টার শিট",
     "route": MASTER_SHEET_ROUTE, "page": "garment-master-sheet", "phase": None},
    {"icon": "\U0001F4E6", "label": "Factory Store Tablet", "label_bn": "ফ্যাক্টরি স্টোর ট্যাবলেট",
     "route": STORE_OPS_ROUTE, "page": "oneerp-store-ops", "phase": "Prompt 16"},
    {"icon": "\u2705", "label": "QC Tablet", "label_bn": "কিউসি ট্যাবলেট",
     "route": QC_PANEL_ROUTE, "page": "oneerp-qc-panel", "phase": "Prompt 16"},
    {"icon": "\U0001F527", "label": "Cutting Floor", "label_bn": "কাটিং ফ্লোর",
     "route": FLOOR_REQUISITION_ROUTE, "page": "oneerp-floor-requisition", "phase": "Prompt 16"},
    {"icon": "\U0001F4C8", "label": "Production Board", "label_bn": "প্রোডাকশন বোর্ড",
     "route": PRODUCTION_BOARD_ROUTE, "page": "oneerp-production-board", "phase": "Prompt 17"},
    {"icon": "\U0001F9EE", "label": "Packing Floor", "label_bn": "প্যাকিং ফ্লোর",
     "route": PACKING_ROUTE, "page": "oneerp-packing-floor", "phase": "Prompt 17"},
    {"icon": "\U0001F6A2", "label": "Export & Shipment", "label_bn": "এক্সপোর্ট শিপমেন্ট",
     "route": EXPORT_DESK_ROUTE, "page": "oneerp-export-desk", "phase": "Prompt 17"},
]


def _page_exists(route):
    """Return True if the target route points to an installed Page."""
    if not route or not route.startswith("/app/"):
        return True
    page_name = route[len("/app/"):]
    try:
        return bool(frappe.db.exists("Page", page_name))
    except Exception:
        return False


def get_user_roles(user):
    """Return the set of role names held by a user (read-only ORM query)."""
    if not user or user == "Guest":
        return set()
    return set(frappe.get_all("Has Role", filters={"parent": user}, pluck="role") or [])


def get_home_route_for_user(user=None):
    """
    Resolve the role-based landing route for a user.

    Pages not yet installed (later phases) gracefully fall back so users
    are never dumped on a 404 during staged rollouts.
    """
    user = user or frappe.session.user

    if not user or user == "Guest":
        return DEFAULT_ROUTE

    if user == "Administrator":
        return EXECUTIVE_ROUTE if _page_exists(EXECUTIVE_ROUTE) else DEFAULT_ROUTE

    roles = get_user_roles(user)
    for role_name, route in ROLE_HOME_ROUTES:
        if role_name in roles:
            return route if _page_exists(route) else DEFAULT_ROUTE

    return DEFAULT_ROUTE


def on_session_creation():
    """
    Hook: fires right after a fresh session is created (frappe.auth).

    Stashes the persona-specific landing route in the `redirect_after_login`
    cache. `LoginManager.set_user_info` (which runs after `make_session`)
    picks it up and surfaces it as `redirect_to` in the login response.
    """
    user = getattr(frappe.session, "user", None)
    if not user or user == "Guest":
        return

    route = get_home_route_for_user(user)
    if route and route != DEFAULT_ROUTE:
        frappe.cache.hset("redirect_after_login", user, route)


@frappe.whitelist()
def get_home_route():
    """API for the custom login page: current user's post-login route."""
    return {"route": get_home_route_for_user()}


@frappe.whitelist()
def get_persona_routes():
    """
    API for the Demo Persona Switcher Bar (System Manager / Demo Admin).

    Returns persona buttons with availability flags so unbuilt phases are
    disabled instead of leading the presenter to a 404.
    """
    can_view = bool(
        set(frappe.get_roles() or []) & {"System Manager", "Administrator"}
    ) or frappe.session.user == "Administrator"

    personas = []
    for persona in DEMO_PERSONAS:
        personas.append({
            "icon": persona["icon"],
            "label": persona["label"],
            "label_bn": persona["label_bn"],
            "route": persona["route"],
            "available": _page_exists(persona["route"]),
            "phase": persona["phase"],
        })

    return {"can_view": can_view, "personas": personas}
