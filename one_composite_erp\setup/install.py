import frappe

GARMENT_ROLES = [
    "Garment Merchandising Manager",
    "Factory Merchandiser",
    "Garment Planning Officer",
    "Packing and Finishing Supervisor",
    "Commercial Export Executive",
    "Commercial GM"
]

def after_install():
    setup_roles()

def setup_roles():
    for role_name in GARMENT_ROLES:
        if not frappe.db.exists("Role", role_name):
            role = frappe.new_doc("Role")
            role.role_name = role_name
            role.desk_access = 1
            role.is_custom = 1
            role.insert(ignore_permissions=True)
            frappe.db.commit()
