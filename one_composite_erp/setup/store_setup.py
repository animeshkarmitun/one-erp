# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
OneERP Profile-Driven Multi-Company Warehouse Topology.

Preserves the 4 existing One Composite Mills stores (Prompt 16):
  - Fabric Store - OCM
  - Trims Store - OCM
  - Packing Store - OCM
  - Finished Goods Store - OCM

And idempotently provisions the complete Input, Control/Hold (QC/Quarantine/
Dehumidifying/Subcontract/Rework), and Output/Secondary (FG, Stock Lot,
Leftover) warehouses for all 5 One Group companies based on their
`custom_industry_profile`.
"""
import frappe

# Legacy Prompt 16 store names (kept 100% intact for backward compatibility)
STORE_WAREHOUSES = [
    {"warehouse_name": "Fabric Store - OCM", "zone_type": "Available Input", "is_hold": 0},
    {"warehouse_name": "Trims Store - OCM", "zone_type": "Available Input", "is_hold": 0},
    {"warehouse_name": "Packing Store - OCM", "zone_type": "Available Input", "is_hold": 0},
    {"warehouse_name": "Finished Goods Store - OCM", "zone_type": "Finished Goods", "is_hold": 0},
]

STORE_KEY_MAP = {
    "fabric": "Fabric Store - OCM",
    "trims": "Trims Store - OCM",
    "packing": "Packing Store - OCM",
    "finished_goods": "Finished Goods Store - OCM",
}

# Profile-driven warehouse definitions: (label, zone_type, is_hold_warehouse)
WAREHOUSE_PROFILES = {
    "Knit Composite": [
        ("Fabric Store", "Available Input", 0),
        ("Trims Store", "Available Input", 0),
        ("Packing Store", "Available Input", 0),
        ("Yarn Store", "Available Input", 0),
        ("Dyes & Chemical Store", "Available Input", 0),
        ("Greige Fabric Store", "Available Input", 0),
        ("Spare Parts Store", "Available Input", 0),
        ("Incoming QC Hold", "Incoming QC Hold", 1),
        ("Quarantine Room", "Quarantine", 1),
        ("Non-Conforming Store", "Non-Conforming", 1),
        ("Customer Consignment Store", "Customer Consignment", 1),
        ("Dehumidifying Room", "Dehumidifying Hold", 1),
        ("P-E Subcontract Transit", "Subcontract Transit", 1),
        ("Rework Hold", "Rework Hold", 1),
        ("Finished Goods Store", "Finished Goods", 0),
        ("Stock Lot Warehouse", "Stock Lot", 0),
        ("Leftover Warehouse", "Leftover", 0),
    ],
    "Spinning": [
        ("Raw Cotton & Fiber Store", "Available Input", 0),
        ("Packing Store", "Available Input", 0),
        ("Spare Parts Store", "Available Input", 0),
        ("Incoming QC Hold", "Incoming QC Hold", 1),
        ("Quarantine Room", "Quarantine", 1),
        ("Non-Conforming Store", "Non-Conforming", 1),
        ("Finished Goods Store", "Finished Goods", 0),
        ("Stock Lot Warehouse", "Stock Lot", 0),
        ("Leftover Warehouse", "Leftover", 0),
    ],
    "Denim": [
        ("Yarn & Warp Store", "Available Input", 0),
        ("Dyes & Chemical Store", "Available Input", 0),
        ("Packing Store", "Available Input", 0),
        ("Spare Parts Store", "Available Input", 0),
        ("Incoming QC Hold", "Incoming QC Hold", 1),
        ("Quarantine Room", "Quarantine", 1),
        ("Non-Conforming Store", "Non-Conforming", 1),
        ("Subcontract Transit", "Subcontract Transit", 1),
        ("Rework Hold", "Rework Hold", 1),
        ("Finished Goods Store", "Finished Goods", 0),
        ("Stock Lot Warehouse", "Stock Lot", 0),
        ("Leftover Warehouse", "Leftover", 0),
    ],
    "Apparel Stitching": [
        ("Fabric Store", "Available Input", 0),
        ("Trims Store", "Available Input", 0),
        ("Packing Store", "Available Input", 0),
        ("Spare Parts Store", "Available Input", 0),
        ("Incoming QC Hold", "Incoming QC Hold", 1),
        ("Quarantine Room", "Quarantine", 1),
        ("Non-Conforming Store", "Non-Conforming", 1),
        ("Customer Consignment Store", "Customer Consignment", 1),
        ("Dehumidifying Room", "Dehumidifying Hold", 1),
        ("P-E Subcontract Transit", "Subcontract Transit", 1),
        ("Rework Hold", "Rework Hold", 1),
        ("Finished Goods Store", "Finished Goods", 0),
        ("Stock Lot Warehouse", "Stock Lot", 0),
        ("Leftover Warehouse", "Leftover", 0),
    ],
    "Precast & Industrial": [
        ("Cement & Aggregate Store", "Available Input", 0),
        ("Rebar & Steel Store", "Available Input", 0),
        ("Mould & Spare Parts Store", "Available Input", 0),
        ("Consumables Store", "Available Input", 0),
        ("Incoming QC Hold", "Incoming QC Hold", 1),
        ("Quarantine Yard", "Quarantine", 1),
        ("Non-Conforming Hold", "Non-Conforming", 1),
        ("Finished Precast Yard", "Finished Goods", 0),
        ("Secondary Yard", "Stock Lot", 0),
        ("Scrap Yard", "Leftover", 0),
    ],
}

# Avoid duplicating legacy "- OCM" stores on Knit Composite
LEGACY_OCM_ALIAS = {
    "Fabric Store": "Fabric Store - OCM",
    "Trims Store": "Trims Store - OCM",
    "Packing Store": "Packing Store - OCM",
    "Finished Goods Store": "Finished Goods Store - OCM",
}


def _find_warehouse(clean_name, company, abbr):
    with_abbr = f"{clean_name} - {abbr}" if abbr else clean_name
    for candidate in (clean_name, with_abbr):
        if frappe.db.exists("Warehouse", candidate):
            return candidate
    matches = frappe.get_all(
        "Warehouse",
        filters={
            "company": company,
            "warehouse_name": clean_name,
            "disabled": 0,
        },
        pluck="name",
        limit=1,
    )
    return matches[0] if matches else None


def _ensure_warehouse(clean_name, company, abbr, zone_type, is_hold):
    wh_meta = frappe.get_meta("Warehouse")
    existing = _find_warehouse(clean_name, company, abbr)
    if existing:
        updates = {}
        if wh_meta.has_field("custom_warehouse_zone_type"):
            updates["custom_warehouse_zone_type"] = zone_type
        if wh_meta.has_field("custom_is_hold_warehouse"):
            updates["custom_is_hold_warehouse"] = is_hold
        if updates:
            frappe.db.set_value("Warehouse", existing, updates, update_modified=False)
        return existing

    wh = frappe.new_doc("Warehouse")
    wh.warehouse_name = clean_name
    wh.company = company
    wh.is_group = 0
    if wh_meta.has_field("custom_warehouse_zone_type"):
        wh.custom_warehouse_zone_type = zone_type
    if wh_meta.has_field("custom_is_hold_warehouse"):
        wh.custom_is_hold_warehouse = is_hold
    wh.insert(ignore_permissions=True)
    return wh.name


def setup_stores():
    """Idempotent creation of the 4 legacy OCM stores + all 5-company profile stores."""
    company = frappe.defaults.get_global_default("company")
    abbr = frappe.db.get_value("Company", company, "abbr") if company else None

    for store in STORE_WAREHOUSES:
        _ensure_warehouse(
            store["warehouse_name"],
            company,
            abbr,
            store["zone_type"],
            store["is_hold"],
        )

    # Provision full control-zone trees for all 5 One Group entities
    setup_all_company_warehouses()


def setup_company_warehouses(company, profile=None):
    """Provision warehouses for a single company according to its industry profile."""
    if not company or not frappe.db.exists("Company", company):
        return []
    abbr = frappe.db.get_value("Company", company, "abbr")
    if not profile:
        profile = (
            frappe.db.get_value("Company", company, "custom_industry_profile")
            or "Knit Composite"
        )
    short_code = (
        frappe.db.get_value("Company", company, "custom_entity_short_code") or abbr
    )
    specs = WAREHOUSE_PROFILES.get(profile, WAREHOUSE_PROFILES["Knit Composite"])
    created = []
    for label, zone_type, is_hold in specs:
        if short_code == "OCM" and label in LEGACY_OCM_ALIAS:
            clean_name = LEGACY_OCM_ALIAS[label]
        else:
            clean_name = f"{label} - {short_code}"
        created.append(_ensure_warehouse(clean_name, company, abbr, zone_type, is_hold))
    return created


def setup_all_company_warehouses():
    """Provision profile-driven warehouse trees for all existing One Group companies."""
    from one_composite_erp.setup.company_setup import ONE_GROUP_COMPANIES, _resolve_existing_company

    results = {}
    for spec in ONE_GROUP_COMPANIES:
        company_name = _resolve_existing_company(spec)
        if not company_name:
            continue
        results[company_name] = setup_company_warehouses(
            company_name, profile=spec["industry_profile"]
        )
    return results


def get_store_warehouse(store_key, company=None):
    """
    Resolve the actual Warehouse name for a store key. ERPNext appends the
    company abbreviation during autoname, so match the clean name or its
    abbr-suffixed variant.
    """
    default_company = frappe.defaults.get_global_default("company")
    target_company = company or default_company

    if target_company and target_company != default_company:
        short_code = (
            frappe.db.get_value("Company", target_company, "custom_entity_short_code")
            or frappe.db.get_value("Company", target_company, "abbr")
        )
        zone_map = {
            "fabric": "Available Input",
            "trims": "Available Input",
            "packing": "Available Input",
            "finished_goods": "Finished Goods",
        }
        zone = zone_map.get(store_key)
        if zone:
            wh = get_warehouse_by_zone(zone, company=target_company)
            if wh:
                return wh
        if short_code:
            match = frappe.get_all(
                "Warehouse",
                filters={"company": target_company, "is_group": 0, "disabled": 0},
                pluck="name",
                limit=1,
            )
            if match:
                return match[0]

    clean = STORE_KEY_MAP.get(store_key) or STORE_KEY_MAP["fabric"]
    if frappe.db.exists("Warehouse", clean):
        return clean
    matches = frappe.get_all(
        "Warehouse",
        filters={"name": ["like", f"{clean} - %"], "disabled": 0},
        pluck="name",
        limit=1,
    )
    return matches[0] if matches else clean


def get_warehouse_by_zone(zone_type, company=None):
    """Return the first active leaf warehouse matching `zone_type` for `company`."""
    company = company or frappe.defaults.get_global_default("company")
    filters = {
        "custom_warehouse_zone_type": zone_type,
        "is_group": 0,
        "disabled": 0,
    }
    if company:
        filters["company"] = company
    return frappe.db.get_value("Warehouse", filters, "name")


def is_hold_warehouse(warehouse):
    """Return True if a warehouse is flagged as a blocked/hold control zone."""
    if not warehouse:
        return False
    return bool(
        frappe.db.get_value("Warehouse", warehouse, "custom_is_hold_warehouse")
    )
