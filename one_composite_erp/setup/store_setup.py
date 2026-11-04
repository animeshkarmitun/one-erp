"""
Prompt 16: 4-Store Warehouse Architecture.

Auto-creates the four One Composite Mills Ltd. stores (idempotent):
  - Fabric Store - OCM      (Kg/Yards rolls, roll/shade/barcode tracking)
  - Trims Store - OCM      (buttons, zippers, labels, thread)
  - Packing Store - OCM    (cartons, polybags, hangtags, HTML1 holograms)
  - Finished Goods Store - OCM (packed ASN cartons for Vessel Booking)

ERPNext's Warehouse `autoname` appends the company abbreviation
(e.g. "Fabric Store - OCM - OED"); `get_store_warehouse()` resolves the
actual warehouse name for any caller.
"""
import frappe

STORE_WAREHOUSES = [
    {"warehouse_name": "Fabric Store - OCM"},
    {"warehouse_name": "Trims Store - OCM"},
    {"warehouse_name": "Packing Store - OCM"},
    {"warehouse_name": "Finished Goods Store - OCM"},
]

STORE_KEY_MAP = {
    "fabric": "Fabric Store - OCM",
    "trims": "Trims Store - OCM",
    "packing": "Packing Store - OCM",
    "finished_goods": "Finished Goods Store - OCM",
}


def setup_stores():
    """Idempotent creation of the 4 factory stores (ORM only)."""
    company = frappe.defaults.get_global_default("company")
    abbr = frappe.db.get_value("Company", company, "abbr") if company else None

    for store in STORE_WAREHOUSES:
        clean = store["warehouse_name"]
        with_abbr = f"{clean} - {abbr}" if abbr else clean
        if frappe.db.exists("Warehouse", clean) or frappe.db.exists("Warehouse", with_abbr):
            continue
        wh = frappe.new_doc("Warehouse")
        wh.warehouse_name = clean
        wh.company = company
        wh.is_group = 0
        wh.insert(ignore_permissions=True)


def get_store_warehouse(store_key):
    """
    Resolve the actual Warehouse name for a store key. ERPNext appends the
    company abbreviation during autoname, so match the clean name or its
    abbr-suffixed variant.
    """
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
