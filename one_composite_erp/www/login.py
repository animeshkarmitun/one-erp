"""
Prompt 12: Custom "OneERP" Login Page.

Overrides the default Frappe login route (our app's `www/login.html`
wins template resolution because apps are searched in reverse install
order). Provides:

  - Dual login: Email Address OR Employee ID (e.g. OCM-1001) resolved
    to the linked `Employee.user_id` before authentication,
  - One Group / OneERP branding context for the template,
  - `oneerp_login` whitelisted endpoint used by the login form,
  - `oneerp_forgot_password` resolving Employee IDs for password resets.
"""
import frappe
from frappe import _
from frappe.utils import cint

no_cache = True

ONE_GROUP_ENTITIES = [
    {"icon": "\U0001F3ED", "name": "One Composite"},
    {"icon": "\U0001F9F5", "name": "One Spinning"},
    {"icon": "\U0001F456", "name": "One Denim"},
    {"icon": "\u2702\uFE0F", "name": "One Stitch"},
    {"icon": "\U0001F3D7\uFE0F", "name": "Precast"},
    {"icon": "\U0001F3E2", "name": "Head Office (Dhaka)"},
]


def get_context(context):
    if frappe.session.user != "Guest":
        frappe.local.flags.redirect_location = "/app"
        raise frappe.Redirect

    context.no_header = True
    context.title = "OneERP Login"
    context.app_name = "OneERP"
    context.full_width = True
    context.body_class = "oneerp-login-page"
    context.entities = ONE_GROUP_ENTITIES
    context.disable_user_pass_login = cint(frappe.get_system_settings("disable_user_pass_login"))
    return context


def resolve_login_identifier(identifier):
    """
    Resolve a login identifier to a User email.

    - Anything containing '@' is an email: passed through unchanged.
    - Otherwise it is treated as an Employee ID: matched against
      `Employee.employee_number` (e.g. OCM-1001) then `Employee.name`
      (e.g. HR-EMP-00001) and resolved to `Employee.user_id`.
    - Returns None when no linked user is found: the framework then
      tries its own username / mobile fallbacks before failing.
    """
    identifier = (identifier or "").strip()
    if not identifier:
        return None
    if "@" in identifier:
        return identifier

    user_id = frappe.db.get_value("Employee", {"employee_number": identifier}, "user_id")
    if not user_id:
        user_id = frappe.db.get_value("Employee", {"name": identifier}, "user_id")
    return user_id or None


@frappe.whitelist(allow_guest=True)
def oneerp_login(usr=None, pwd=None):
    """
    Dual-login endpoint used by the OneERP login form.

    Resolves Email / Employee ID -> email, then delegates to Frappe's own
    `LoginManager.login()` so password hashing, login attempt tracking,
    2FA hooks and session creation all behave exactly like core login.
    """
    identifier = (usr or frappe.form_dict.get("usr") or "").strip()
    password = pwd or frappe.form_dict.get("pwd") or ""

    if not identifier or not password:
        frappe.throw(_("Both login and password are required"), frappe.AuthenticationError)

    email = resolve_login_identifier(identifier)
    if email:
        # authenticate against the resolved linked User
        frappe.form_dict.usr = email

    frappe.local.login_manager.login()

    # LoginManager sets response `home_page` / `redirect_to`; expose the
    # role-based route too so the client can prefer persona routing.
    from one_composite_erp.one_composite_erp.utils.login_router import get_home_route_for_user

    return {
        "home_page": frappe.local.response.get("home_page"),
        "redirect_to": frappe.local.response.get("redirect_to")
        or get_home_route_for_user(frappe.session.user),
    }


@frappe.whitelist(allow_guest=True)
def oneerp_forgot_password(usr=None):
    """Password reset that also accepts Employee IDs."""
    from frappe.core.doctype.user.user import reset_password

    identifier = (usr or "").strip()
    if not identifier:
        frappe.throw(_("Valid login ID required"))

    email = resolve_login_identifier(identifier) or identifier
    return reset_password(user=email)
