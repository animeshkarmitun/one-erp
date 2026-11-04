"""
Prompt 13: Mill / Supplier registry helpers.

Maps garment Excel "mill" tokens (FAFA, UDT, Marbtex, ONE, YKK) used on the
Master Sheet to real `Supplier` records and resolves fabric finish
diameters from `Fabric Master -> Fabric Mill Diameter` rows.
"""
import frappe

# Mill token -> ordered display-name candidates (first existing Supplier wins)
MILL_SUPPLIER_PATTERNS = {
    "FAFA": ["FAFA Textiles", "FAFA"],
    "UDT": ["UDT Industries", "UDT"],
    "MARBTEX": ["Marbtex", "MARBTEX"],
    "KCTEX": ["KCTEX", "Kctex"],
    "ONE": ["ONE Composite In-House Knitting", "One Composite Mills Ltd.", "ONE"],
    "YKK": ["YKK Bangladesh", "YKK"],
}


def _norm(value):
    """Uppercase + strip spaces/quotes so '58/60"' style noise never matters."""
    return "".join(ch for ch in (value or "").upper() if ch.isalnum())


def resolve_supplier_for_mill(mill, create_if_missing=True):
    """
    Resolve a Master Sheet mill token (e.g. 'FAFA', 'UDT', 'ONE') to a
    Supplier name, creating the Supplier when nothing matches (ORM only).
    """
    mill_token = (mill or "").strip().upper()
    if not mill_token:
        return None

    candidates = MILL_SUPPLIER_PATTERNS.get(mill_token, [mill_token])

    # 1. Exact candidate match
    for cand in candidates:
        if frappe.db.exists("Supplier", cand):
            return cand

    # 2. Fuzzy: existing Supplier whose name contains the mill token
    for supplier in frappe.get_all("Supplier", pluck="name"):
        if _norm(mill_token) and _norm(mill_token) in _norm(supplier):
            return supplier

    if not create_if_missing:
        return None

    # 3. Create the Supplier (Head Office master data)
    display_name = candidates[0] if mill_token in MILL_SUPPLIER_PATTERNS else mill_token
    supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
    doc = frappe.new_doc("Supplier")
    doc.supplier_name = display_name
    doc.supplier_group = supplier_group
    doc.country = "Bangladesh"
    doc.insert(ignore_permissions=True)
    return doc.name


def mill_code_from_supplier(supplier):
    """Reverse mapping: Supplier name -> Master Sheet mill token."""
    norm_supplier = _norm(supplier)
    for mill_token, candidates in MILL_SUPPLIER_PATTERNS.items():
        for cand in candidates:
            if _norm(cand) == norm_supplier or (
                norm_supplier and norm_supplier in _norm(cand)
            ):
                return mill_token
    return None


def get_finish_dia_for_mill(fabric_code, mill):
    """
    Look up the exact finish diameter from Fabric Master ->
    Fabric Mill Diameter matching the row's mill (FAFA / UDT / ONE).
    """
    if not fabric_code or not frappe.db.exists("Fabric Master", fabric_code):
        return None

    mill_token = (mill or "").strip().upper()
    if not mill_token:
        return None

    specs = frappe.get_all(
        "Fabric Mill Diameter",
        filters={"parent": fabric_code, "parenttype": "Fabric Master"},
        fields=["mill_supplier", "finish_dia"],
    )

    norm_mill = _norm(mill_token)

    # Pass 1: exact match (handles 'ONE' <-> 'ONE', 'FAFA' <-> 'FAFA')
    for spec in specs:
        if _norm(spec.mill_supplier) == norm_mill:
            return spec.finish_dia

    # Pass 2: containment (handles 'ONE' <-> 'One Composite Mills Ltd.',
    # 'FAFA' <-> 'FAFA Textiles')
    for spec in specs:
        norm_supplier = _norm(spec.mill_supplier)
        if not norm_supplier:
            continue
        if norm_mill in norm_supplier or norm_supplier in norm_mill:
            return spec.finish_dia
    return None


def get_fabric_gsm(fabric_code):
    if not fabric_code:
        return None
    gsm = frappe.db.get_value("Fabric Master", fabric_code, "gsm")
    return gsm or None
