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

def _entity_svg(body):
    """Monochrome 14px stroke icon (Feather/Lucide style) for entity pills."""
    return (
        '<svg class="entity-svg" viewBox="0 0 24 24" width="13" height="13" '
        'fill="none" stroke="currentColor" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        + body
        + "</svg>"
    )


ONE_GROUP_ENTITIES = [
    {
        "name": "One Composite",
        "svg": _entity_svg(
            '<path d="M2 20a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8l-7 5V8l-7 5V4a2 2 '
            '0 0 0-2-2H4a2 2 0 0 0-2 2Z"/><path d="M17 18h1"/><path d="M12 18h1"/>'
            '<path d="M7 18h1"/>'
        ),
    },
    {
        "name": "One Spinning",
        "svg": _entity_svg(
            '<path d="M2 6c.6.5 1.2 1 2.5 1C7 7 7 5 9.5 5c2.6 0 2.4 2 5 2 2.5 0 '
            '2.5-2 5-2 1.3 0 1.9.5 2.5 1"/><path d="M2 12c.6.5 1.2 1 2.5 1 2.5 0 '
            '2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/>'
            '<path d="M2 18c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 '
            '2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/>'
        ),
    },
    {
        "name": "One Denim",
        "svg": _entity_svg(
            '<path d="M20.38 3.46 16 2a4 4 0 0 1-8 0L3.62 3.46a2 2 0 0 0-1.34 '
            '2.23l.58 3.47a1 1 0 0 0 .99.84H6v10c0 1.1.9 2 2 2h8a2 2 0 0 0 '
            '2-2V10h2.15a1 1 0 0 0 .99-.84l.58-3.47a2 2 0 0 0-1.34-2.23z"/>'
        ),
    },
    {
        "name": "One Stitch",
        "svg": _entity_svg(
            '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/>'
            '<line x1="20" y1="4" x2="8.12" y2="15.88"/>'
            '<line x1="14.47" y1="14.48" x2="20" y2="20"/>'
            '<line x1="8.12" y1="8.12" x2="12" y2="12"/>'
        ),
    },
    {
        "name": "Precast",
        "svg": _entity_svg(
            '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" '
            'width="7" height="7"/><rect x="14" y="14" width="7" height="7"/>'
            '<rect x="3" y="14" width="7" height="7"/>'
        ),
    },
    {
        "name": "Head Office (Dhaka)",
        "svg": _entity_svg(
            '<rect x="4" y="2" width="16" height="20" rx="2"/>'
            '<path d="M9 22v-4h6v4"/><path d="M8 6h.01"/><path d="M12 6h.01"/>'
            '<path d="M16 6h.01"/><path d="M8 10h.01"/><path d="M12 10h.01"/>'
            '<path d="M16 10h.01"/><path d="M8 14h.01"/><path d="M12 14h.01"/>'
            '<path d="M16 14h.01"/>'
        ),
    },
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
