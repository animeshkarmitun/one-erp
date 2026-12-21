# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
Idempotent 5-Company Live Demo Seed for One Group OneERP.

Populates realistic draft Purchase Orders for sister entities (OSM, ODL, OSL, OPL),
today's QC Inspection results (Grade A / Grade B Hold / Failed & Quarantined),
and Packing Room / Dehumidifying Room Humidity logs so every Executive Dashboard
tab and factory tablet screen shows honest, live database records.
"""
import frappe
from frappe.utils import add_days, flt, today

from one_composite_erp.setup.company_setup import (
    get_company_for_key,
    setup_one_group_companies,
)
from one_composite_erp.setup.store_setup import get_store_warehouse, setup_stores

SISTER_PO_SEEDS = [
    {
        "entity_key": "one_spinning",
        "supplier": "Demo Cotton Trading BD",
        "pi_no": "OSM-PI-2601",
        "category": "Fabric",
        "source_type": "Import (LC)",
        "item_code": "DEMO-RAW-COTTON",
        "item_name": "Combed Raw Cotton Fiber",
        "uom": "Kg",
        "qty": 5000,
        "rate": 370,  # 18.5L BDT -> Tier 2
    },
    {
        "entity_key": "one_spinning",
        "supplier": "Demo Textile Spares",
        "pi_no": "OSM-PI-2602",
        "category": "Consumables",
        "source_type": "Local Supplier",
        "item_code": "DEMO-RING-SPARE",
        "item_name": "Ring Frame Bearing Kit",
        "uom": "Nos",
        "qty": 80,
        "rate": 4000,  # 3.2L BDT -> Tier 1
    },
    {
        "entity_key": "one_denim",
        "supplier": "Demo Dyes & Chem",
        "pi_no": "ODL-PI-2601",
        "category": "Consumables",
        "source_type": "Import (LC)",
        "item_code": "DEMO-INDIGO-DYE",
        "item_name": "Indigo Vat Dye Granular",
        "uom": "Kg",
        "qty": 1000,
        "rate": 1200,  # 12.0L BDT -> Tier 2
    },
    {
        "entity_key": "one_denim",
        "supplier": "UDT",
        "pi_no": "ODL-PI-2602",
        "category": "Fabric",
        "source_type": "Import (LC)",
        "item_code": "DEMO-WARP-YARN",
        "item_name": "Denim Rope Warp Yarn 7s",
        "uom": "Kg",
        "qty": 7000,
        "rate": 400,  # 28.0L BDT -> Tier 3
    },
    {
        "entity_key": "one_stitch",
        "supplier": "YKK",
        "pi_no": "OSL-PI-2601",
        "category": "Trims & Accessories",
        "source_type": "Local Supplier",
        "item_code": "DEMO-ZIP-TRIMS",
        "item_name": "Metal Zipper & Thread Pack",
        "uom": "Nos",
        "qty": 15000,
        "rate": 30,  # 4.5L BDT -> Tier 1
    },
    {
        "entity_key": "one_stitch",
        "supplier": "Demo Pack Corp",
        "pi_no": "OSL-PI-2602",
        "category": "Packing Materials",
        "source_type": "Local Supplier",
        "item_code": "DEMO-EXPORT-CTN",
        "item_name": "7-Ply Export Master Carton",
        "uom": "Nos",
        "qty": 4000,
        "rate": 170,  # 6.8L BDT -> Tier 2
    },
    {
        "entity_key": "one_precast",
        "supplier": "Demo Cement Works",
        "pi_no": "OPL-PI-2601",
        "category": "Consumables",
        "source_type": "Local Supplier",
        "item_code": "DEMO-OPC-CEMENT",
        "item_name": "OPC Cement 50kg Bag",
        "uom": "Nos",
        "qty": 4000,
        "rate": 550,  # 22.0L BDT -> Tier 2
    },
    {
        "entity_key": "one_precast",
        "supplier": "Demo Steel Rebar",
        "pi_no": "OPL-PI-2602",
        "category": "Consumables",
        "source_type": "Local Supplier",
        "item_code": "DEMO-REBAR-500W",
        "item_name": "Deformed Rebar 500W (Kg)",
        "uom": "Kg",
        "qty": 31000,
        "rate": 100,  # 31.0L BDT -> Tier 3
    },
]


def _ensure_supplier(name):
    if frappe.db.exists("Supplier", name):
        return name
    s = frappe.new_doc("Supplier")
    s.supplier_name = name
    s.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
    s.insert(ignore_permissions=True)
    return s.name


def _ensure_item(item_code, item_name, uom):
    if frappe.db.exists("Item", item_code):
        return item_code
    if not frappe.db.exists("UOM", uom):
        uom = "Nos"
    it = frappe.new_doc("Item")
    it.item_code = item_code
    it.item_name = item_name
    it.item_group = "All Item Groups"
    it.stock_uom = uom
    it.is_stock_item = 1
    it.insert(ignore_permissions=True)
    return it.name


def _seed_sister_pos():
    created = []
    for seed in SISTER_PO_SEEDS:
        if frappe.db.exists("Purchase Order", {"custom_supplier_pi_no": seed["pi_no"]}):
            continue
        company = get_company_for_key(seed["entity_key"])
        if not company or not frappe.db.exists("Company", company):
            continue
        _ensure_supplier(seed["supplier"])
        item_code = _ensure_item(seed["item_code"], seed["item_name"], seed["uom"])
        wh = get_store_warehouse("fabric", company=company)
        po = frappe.new_doc("Purchase Order")
        po.company = company
        po.supplier = seed["supplier"]
        po.transaction_date = today()
        po.currency = "BDT"
        po.custom_procurement_category = seed["category"]
        po.custom_source_type = seed["source_type"]
        po.custom_supplier_pi_no = seed["pi_no"]
        po.custom_pipeline_stage = "PI Received & Confirmed"
        po.custom_fabric_etd = add_days(today(), 10)
        po.custom_fabric_eta = add_days(today(), 28)
        po.append("items", {
            "item_code": item_code,
            "qty": flt(seed["qty"]),
            "rate": flt(seed["rate"]),
            "uom": frappe.db.get_value("Item", item_code, "stock_uom") or "Nos",
            "warehouse": wh,
            "schedule_date": add_days(today(), 28),
        })
        po.insert(ignore_permissions=True)
        created.append(po.name)
    return created


def _seed_today_qc():
    if frappe.db.count("Garment QC Inspection", {"inspection_date": today()}) >= 3:
        return []
    ocm = get_company_for_key("one_composite")
    fabric = frappe.db.get_value("Fabric Master", {}, "name")
    if not fabric:
        return []
    specs = [
        {"roll_no": "R-DEMO-A", "d65_shade_band": "Shade A", "defect_points_1": 8, "defect_points_2": 2, "gsm_standard": 145, "gsm_actual": 144, "remarks": "Grade A clean roll"},
        {"roll_no": "R-DEMO-B", "d65_shade_band": "Shade B", "defect_points_1": 15, "defect_points_2": 4, "gsm_standard": 145, "gsm_actual": 143, "remarks": "Grade B hold pending Q.A.M sign-off"},
        {"roll_no": "R-DEMO-F", "d65_shade_band": "Shade C", "defect_points_4": 8, "defect_points_2": 2, "gsm_standard": 145, "gsm_actual": 135, "sampling_stage": "Stage 3: 100% Quarantine", "remarks": "Escalated 2nd failure -> Quarantine Room"},
    ]
    names = []
    for sp in specs:
        if frappe.db.exists("Garment QC Inspection", {"inspection_date": today(), "roll_no": sp["roll_no"]}):
            continue
        q = frappe.new_doc("Garment QC Inspection")
        q.company = ocm
        q.inspection_type = "4-Point Fabric System"
        q.inspection_date = today()
        q.fabric_code = fabric
        q.roll_no = sp["roll_no"]
        q.d65_shade_band = sp["d65_shade_band"]
        q.roll_length_yd = 100
        q.roll_width_inch = 36
        q.defect_points_1 = sp.get("defect_points_1", 0)
        q.defect_points_2 = sp.get("defect_points_2", 0)
        q.defect_points_4 = sp.get("defect_points_4", 0)
        q.gsm_standard = sp["gsm_standard"]
        q.gsm_actual = sp["gsm_actual"]
        q.qc_remarks = sp["remarks"]
        if sp.get("sampling_stage"):
            q.sampling_stage = sp["sampling_stage"]
        q.insert(ignore_permissions=True)
        names.append(q.name)
    return names


def _seed_today_humidity():
    ocm = get_company_for_key("one_composite")
    created = []
    for zone, rh, dwell, note in [
        ("Packing Room", 61.0, 0.0, "Normal packing conditions (<=65% RH)"),
        ("Dehumidifying Room", 42.0, 2.5, "Active dehumidifying (<45% RH)"),
    ]:
        if frappe.db.exists("Packing Room Humidity Log", {"company": ocm, "zone": zone}):
            continue
        h = frappe.new_doc("Packing Room Humidity Log")
        h.company = ocm
        h.zone = zone
        h.humidity_pct = rh
        h.dwell_hours = dwell
        h.remarks = note
        h.insert(ignore_permissions=True)
        created.append(h.name)
    return created


@frappe.whitelist()
def seed_five_company_demo_data():
    setup_one_group_companies()
    setup_stores()
    pos = _seed_sister_pos()
    qcs = _seed_today_qc()
    hums = _seed_today_humidity()
    if not getattr(frappe.flags, "in_test", False):
        frappe.db.commit()
    return {
        "pos_created": pos,
        "qc_created": qcs,
        "humidity_created": hums,
    }
