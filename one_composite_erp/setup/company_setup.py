# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
One Group 5-Company Hub-and-Spoke Provisioner.

Idempotently sets up:
  - Parent group company: One Group (is_group=1)
  - Existing primary operational company ("One ERP (Demo)") preserved in-place
    with zero record breakage, tagged as:
      OCM | Knit Composite | Display: One Composite Mills Ltd.
  - 4 sister operational companies under One Group:
      OSM | One Spinning Mills Ltd.   (Spinning)
      ODL | One Denim Ltd.            (Denim)
      OSL | One Stitch Ltd.           (Apparel Stitching)
      OPL | One Precast Ltd.          (Precast & Industrial)
"""
import frappe

GROUP_PARENT_NAME = "One Group"
GROUP_PARENT_ABBR = "OG"

# The 5 operational entities under One Group.
# `existing_match` lets the provisioner adopt the site's live primary company
# ("One ERP (Demo)") without renaming primary keys on existing ledgers.
ONE_GROUP_COMPANIES = [
    {
        "key": "one_composite",
        "company_name": "One Composite Mills Ltd.",
        "display_name": "One Composite Mills Ltd.",
        "abbr": "OCM",
        "short_code": "OCM",
        "industry_profile": "Knit Composite",
        "existing_match": ["One ERP (Demo)", "One Composite Mills Ltd."],
    },
    {
        "key": "one_spinning",
        "company_name": "One Spinning Mills Ltd.",
        "display_name": "One Spinning Mills Ltd.",
        "abbr": "OSM",
        "short_code": "OSM",
        "industry_profile": "Spinning",
        "existing_match": ["One Spinning Mills Ltd.", "One Spinning"],
    },
    {
        "key": "one_denim",
        "company_name": "One Denim Ltd.",
        "display_name": "One Denim Ltd.",
        "abbr": "ODL",
        "short_code": "ODL",
        "industry_profile": "Denim",
        "existing_match": ["One Denim Ltd.", "One Denim"],
    },
    {
        "key": "one_stitch",
        "company_name": "One Stitch Ltd.",
        "display_name": "One Stitch Ltd.",
        "abbr": "OSL",
        "short_code": "OSL",
        "industry_profile": "Apparel Stitching",
        "existing_match": ["One Stitch Ltd.", "One Stitch"],
    },
    {
        "key": "one_precast",
        "company_name": "One Precast Ltd.",
        "display_name": "One Precast Ltd.",
        "abbr": "OPL",
        "short_code": "OPL",
        "industry_profile": "Precast & Industrial",
        "existing_match": ["One Precast Ltd.", "One Precast"],
    },
]


def _resolve_existing_company(spec):
    for candidate in spec.get("existing_match") or []:
        if frappe.db.exists("Company", candidate):
            return candidate
    if frappe.db.exists("Company", spec["company_name"]):
        return spec["company_name"]
    return None


def _ensure_group_parent():
    if frappe.db.exists("Company", GROUP_PARENT_NAME):
        frappe.db.set_value(
            "Company", GROUP_PARENT_NAME, "is_group", 1, update_modified=False
        )
        return GROUP_PARENT_NAME

    abbr = GROUP_PARENT_ABBR
    if frappe.db.exists("Company", {"abbr": abbr}):
        abbr = "OGP"

    doc = frappe.new_doc("Company")
    doc.company_name = GROUP_PARENT_NAME
    doc.abbr = abbr
    doc.default_currency = "BDT"
    doc.country = "Bangladesh"
    doc.is_group = 1
    doc.insert(ignore_permissions=True)
    return doc.name


def setup_one_group_companies():
    """
    Idempotent creation/tagging of the One Group parent company and all 5
    operational subsidiary companies (ORM only, zero raw SQL).
    """
    # Avoid creating noisy group companies inside unrelated unit tests unless called explicitly
    parent = _ensure_group_parent()
    resolved = {}

    for spec in ONE_GROUP_COMPANIES:
        existing_name = _resolve_existing_company(spec)
        if existing_name:
            updates = {}
            meta = frappe.get_meta("Company")
            if meta.has_field("custom_entity_short_code"):
                updates["custom_entity_short_code"] = spec["short_code"]
            if meta.has_field("custom_industry_profile"):
                updates["custom_industry_profile"] = spec["industry_profile"]
            if meta.has_field("custom_display_name"):
                updates["custom_display_name"] = spec["display_name"]
            if frappe.db.get_value("Company", existing_name, "parent_company") != parent:
                updates["parent_company"] = parent
            if updates:
                frappe.db.set_value("Company", existing_name, updates, update_modified=False)
            resolved[spec["key"]] = existing_name
            continue

        abbr = spec["abbr"]
        if frappe.db.exists("Company", {"abbr": abbr}):
            abbr = f"{spec['abbr']}1"

        doc = frappe.new_doc("Company")
        doc.company_name = spec["company_name"]
        doc.abbr = abbr
        doc.default_currency = "BDT"
        doc.country = "Bangladesh"
        doc.parent_company = parent
        doc.is_group = 0
        meta = frappe.get_meta("Company")
        if meta.has_field("custom_entity_short_code"):
            doc.custom_entity_short_code = spec["short_code"]
        if meta.has_field("custom_industry_profile"):
            doc.custom_industry_profile = spec["industry_profile"]
        if meta.has_field("custom_display_name"):
            doc.custom_display_name = spec["display_name"]
        doc.insert(ignore_permissions=True)
        resolved[spec["key"]] = doc.name

    return resolved


def get_company_for_key(entity_key):
    """Resolve an entity key ('one_composite', 'one_spinning', ...) or Company name."""
    if not entity_key or entity_key == "all":
        return None
    if frappe.db.exists("Company", entity_key):
        return entity_key
    for spec in ONE_GROUP_COMPANIES:
        if spec["key"] == entity_key or spec["short_code"].lower() == str(entity_key).lower():
            return _resolve_existing_company(spec) or spec["company_name"]
    return None


def get_one_group_entities(include_all=True):
    """Return live entity list for Dashboard / Cockpit switchers."""
    entities = []
    for spec in ONE_GROUP_COMPANIES:
        company_name = _resolve_existing_company(spec)
        entities.append({
            "key": spec["key"],
            "label": spec["display_name"],
            "short_code": spec["short_code"],
            "industry_profile": spec["industry_profile"],
            "company": company_name,
            "exists": bool(company_name),
            "real": True,
        })
    if include_all:
        entities.append({
            "key": "all",
            "label": "All One Group",
            "short_code": "ALL",
            "industry_profile": "Consolidated",
            "company": None,
            "exists": True,
            "real": True,
        })
    return entities


def get_company_industry_profile(company):
    """Return the industry profile of a Company (defaults to Knit Composite for OCM)."""
    if not company:
        return "Knit Composite"
    val = frappe.db.get_value("Company", company, "custom_industry_profile")
    return val or "Knit Composite"


def get_company_short_code(company):
    """Return short entity code (OCM / OSM / ODL / OSL / OPL)."""
    if not company:
        return "OCM"
    val = frappe.db.get_value("Company", company, "custom_entity_short_code")
    if val:
        return val
    return frappe.db.get_value("Company", company, "abbr") or "OCM"
