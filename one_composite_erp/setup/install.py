import frappe

# Prompts 1-9: Merchandising & Commercial roles
GARMENT_ROLES = [
    "Garment Merchandising Manager",
    "Factory Merchandiser",
    "Garment Planning Officer",
    "Packing and Finishing Supervisor",
    "Commercial Export Executive",
    "Commercial GM"
]

# Prompt 12: Head Office Sourcing, Procurement, Store & QC roles
SOURCING_PROCUREMENT_ROLES = [
    "HO Group Procurement Director",
    "HO Procurement Manager",
    "HO Procurement Officer - Fabric",
    "HO Procurement Officer - Trims & Packing",
    "Factory Store Manager",
    "Factory Store Keeper",
    "Factory QC Inspector",
    "Production Floor Supervisor"
]

# Phase A: Enterprise 5-Company Gate & SoD roles (Blueprint §3)
GATE_AND_GROUP_ROLES = [
    "Factory GM",
    "Factory QA Manager",
    "Final Shipment Inspector",
    "Dispatch & Gate Security Officer",
    "HO Procurement Officer - General & Industrial",
]

ALL_ONEERP_ROLES = GARMENT_ROLES + SOURCING_PROCUREMENT_ROLES + GATE_AND_GROUP_ROLES


def after_install():
    setup_roles()
    seed_buyer_approved_supplier_matrix()


# Module roles that keep default ERP workspaces visible in the Desk sidebar.
# Users without any matching role (e.g. Factory Merchandiser) no longer see the
# workspace link — underlying data stays doctype-permission-safe either way.
WORKSPACE_ACCESS = {
    "Accounting": ["System Manager", "Accounts Manager", "Commercial GM"],
    "Stock": ["System Manager", "Stock Manager", "Factory Store Manager", "Factory Store Keeper"],
    "Quality": ["System Manager", "Quality Manager", "Factory QC Inspector", "Factory Store Manager"],
    "Projects": ["System Manager", "Projects Manager"],
    "Support": ["System Manager", "Support Team"],
    "CRM": ["System Manager"],
    "Users": ["System Manager"],
    "Website": ["System Manager", "Website Manager"],
    "Tools": ["System Manager"],
    "ERPNext Settings": ["System Manager"],
    "Integrations": ["System Manager"],
    "Build": ["System Manager"],
}


def restrict_desk_workspaces():
    """
    Least-privilege Desk sidebar: restrict public ERP workspaces to the roles
    that actually need them. Idempotent — re-applied on every migrate (the
    erpnext/frappe workspace json sync resets roles on newer imports).
    """
    applied, skipped = [], []
    for name, roles in WORKSPACE_ACCESS.items():
        if not frappe.db.exists("Workspace", name):
            skipped.append(name)
            continue
        ws = frappe.get_doc("Workspace", name)
        current = set(r.role for r in (ws.roles or []))
        wanted = set(roles)
        if current == wanted:
            continue
        ws.set("roles", [{"role": r} for r in roles])
        ws.save(ignore_permissions=True)
        applied.append(name)
    frappe.db.commit()
    print("WORKSPACES_RESTRICTED:", applied)
    print("WORKSPACES_SKIPPED:", skipped)
    if skipped:
        print("WARN: unknown workspace names above — update WORKSPACE_ACCESS keys.")


def setup_roles():
    for role_name in ALL_ONEERP_ROLES:
        if not frappe.db.exists("Role", role_name):
            role = frappe.new_doc("Role")
            role.role_name = role_name
            role.desk_access = 1
            role.is_custom = 1
            role.insert(ignore_permissions=True)
    frappe.db.commit()


# Prompt 13 fix: the custom HO Procurement roles had no doctype permissions, so
# cockpit write-flows (1-Click PO conversion, drawer edits) failed on Item /
# Material Request / Purchase Order access. Granted the job-appropriate set as
# Custom DocPerms (idempotent, re-applied on migrate alongside workspace fixes).
PROCUREMENT_DOCPERM_ROLES = [
    "HO Procurement Manager",
    "HO Procurement Officer - Fabric",
    "HO Procurement Officer - Trims & Packing",
    "HO Procurement Officer - General & Industrial",
]

PROCUREMENT_DOCPERMS = [
    # doctype: {permission: value}
    ("Item", {"read": 1, "select": 1}),
    ("Material Request", {"read": 1, "write": 1, "select": 1}),
    ("Purchase Order", {"read": 1, "write": 1, "create": 1, "select": 1,
                        "submit": 1, "cancel": 1}),
    # PO validation reads supplier-account details (party.get_party_account)
    ("Account", {"read": 1, "select": 1}),
    # stock fabric POs need warehouse context
    ("Warehouse", {"read": 1, "select": 1}),
    ("UOM", {"read": 1, "select": 1}),
    ("Company", {"read": 1, "select": 1}),
    # PO form save fetches supplier master + related party data
    ("Supplier", {"read": 1, "select": 1}),
    ("Address", {"read": 1, "select": 1}),
    ("Contact", {"read": 1, "select": 1}),
    ("Price List", {"read": 1, "select": 1}),
]


def setup_procurement_docperms():
    """Ensure Custom DocPerm rows for the HO Procurement roles exist."""
    created = []
    for role in PROCUREMENT_DOCPERM_ROLES:
        if not frappe.db.exists("Role", role):
            continue
        for doctype, perms in PROCUREMENT_DOCPERMS:
            if frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role}):
                continue
            frappe.get_doc({
                "doctype": "Custom DocPerm",
                "parent": doctype,
                "parenttype": "DocType",
                "parentfield": "permissions",
                "role": role,
                **perms,
            }).insert(ignore_permissions=True)
            created.append(f"{role} -> {doctype}")
    frappe.db.commit()
    print("PROCUREMENT_DOCPERMS_CREATED:", created)


# Prompt 13: Buyer Approved Supplier Matrix seed (mill scorecards from the
# Head Office sourcing Excel data: FAFA / UDT / Marbtex / ONE / YKK)
SUPPLIER_MATRIX_SEEDS = [
    {
        "mill": "FAFA",
        "material_category": "Fabric",
        "star_rating": 4.2,
        "on_time_delivery_pct": 89,
        "quality_score_pct": 95,
        "lead_time_days": 45,
    },
    {
        "mill": "UDT",
        "material_category": "Fabric",
        "star_rating": 3.8,
        "on_time_delivery_pct": 76,
        "quality_score_pct": 92,
        "lead_time_days": 60,
    },
    {
        "mill": "MARBTEX",
        "material_category": "Fabric",
        "star_rating": 4.0,
        "on_time_delivery_pct": 82,
        "quality_score_pct": 97,
        "lead_time_days": 50,
    },
    {
        "mill": "ONE",
        "material_category": "Fabric",
        "star_rating": 4.8,
        "on_time_delivery_pct": 96,
        "quality_score_pct": 98,
        "lead_time_days": 21,
    },
    {
        "mill": "YKK",
        "material_category": "Trims & Accessories",
        "star_rating": 4.5,
        "on_time_delivery_pct": 92,
        "quality_score_pct": 96,
        "lead_time_days": 30,
    },
]


def seed_buyer_approved_supplier_matrix():
    """
    Idempotently seed the Buyer Approved Supplier Matrix with the One Group
    mill & trim supplier scorecards (ORM only, no raw SQL).
    """
    from one_composite_erp.one_composite_erp.utils.mill_registry import (
        resolve_supplier_for_mill,
    )

    for seed in SUPPLIER_MATRIX_SEEDS:
        supplier = resolve_supplier_for_mill(seed["mill"])
        if not supplier:
            continue

        exists = frappe.db.exists(
            "Buyer Approved Supplier Matrix",
            {"supplier": supplier, "material_category": seed["material_category"]},
        )
        if exists:
            continue

        row = frappe.new_doc("Buyer Approved Supplier Matrix")
        row.supplier = supplier
        row.material_category = seed["material_category"]
        row.approval_status = "Approved"
        row.lead_time_days = seed["lead_time_days"]
        row.on_time_delivery_pct = seed["on_time_delivery_pct"]
        row.quality_score_pct = seed["quality_score_pct"]
        row.star_rating = seed["star_rating"]
        row.remarks = "Pre-seeded from Head Office sourcing master data"
        row.insert(ignore_permissions=True)
