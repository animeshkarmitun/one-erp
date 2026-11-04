import frappe

frappe.init(site="frontend", sites_path=".")
frappe.connect()

print("Fabric Masters:", frappe.db.count("Fabric Master"))
for f in frappe.get_all(
    "Fabric Master",
    fields=["name", "gsm", "fabric_category"],
    limit=8,
):
    specs = frappe.get_all(
        "Fabric Mill Diameter",
        filters={"parent": f.name},
        fields=["mill_supplier", "finish_dia"],
    )
    print("  ", f.name, f.gsm, f.fabric_category, specs)

print()
print("Suppliers:", frappe.db.count("Supplier"))
for s in frappe.get_all("Supplier", fields=["name"], limit=20):
    print("  ", s.name)

print()
print("Sales Orders:", frappe.db.count("Sales Order"))
sos = frappe.get_all(
    "Sales Order",
    fields=["name", "customer", "custom_season", "docstatus"],
    limit=5,
)
for s in sos:
    print("  ", s)

print()
print("SO Item fabric data sample:")
items = frappe.get_all(
    "Sales Order Item",
    fields=[
        "name", "parent", "item_code", "qty", "custom_fabric_1",
        "custom_fabric_2", "custom_fabric_3", "custom_fabric_mill",
        "custom_supplier_pi_no", "custom_fabric_etd", "custom_fabric_eta",
        "custom_kerp_bulk_no", "custom_hbi_po_no", "custom_5_digit_style",
        "custom_ex_fty_date",
    ],
    limit=5,
)
for it in items:
    print("  ", dict(it))

print()
print("Items count:", frappe.db.count("Item"))
print("Material Requests:", frappe.db.count("Material Request"))
print("Purchase Orders:", frappe.db.count("Purchase Order"))
print("Buyer Approved Supplier Matrix exists:", frappe.db.exists("DocType", "Buyer Approved Supplier Matrix"))

uoms = frappe.get_all("UOM", pluck="uom_name", limit=20)
print("UOMs:", uoms[:8])
