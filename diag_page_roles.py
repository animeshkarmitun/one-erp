import json

def run():
    res = {}
    for page in ["garment-master-sheet", "oneerp-executive-dashboard"]:
        doc = frappe.get_doc("Page", page)
        res[page] = [r.role for r in (doc.roles or [])]
    return res

import frappe
