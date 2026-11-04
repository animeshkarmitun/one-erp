# Copyright (c) 2026, One Composite Mills Ltd. and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

class TestFabricMaster(FrappeTestCase):
    def test_fabric_master_creation(self):
        code = "TEST_KNT1357"
        if frappe.db.exists("Fabric Master", code):
            frappe.delete_doc("Fabric Master", code, force=1)

        doc = frappe.new_doc("Fabric Master")
        doc.fabric_code = code
        doc.fabrication_description = "100 POLYESTER CLOSED HOLE MICRO MESH 145 GSM"
        doc.fabric_category = "Knit"
        doc.gsm = 145
        doc.composition = "100% Polyester"
        doc.source_type = "Import"
        doc.append("mill_diameter_specs", {
            "finish_dia": "58/60\""
        })
        doc.save(ignore_permissions=True)
        frappe.db.commit()

        # Verify read via ORM
        saved = frappe.get_doc("Fabric Master", code)
        self.assertEqual(saved.fabric_code, code)
        self.assertEqual(saved.gsm, 145)
        self.assertEqual(saved.fabric_category, "Knit")
        self.assertEqual(len(saved.mill_diameter_specs), 1)
        self.assertEqual(saved.mill_diameter_specs[0].finish_dia, "58/60\"")

        # Cleanup
        frappe.delete_doc("Fabric Master", code, force=1)
        frappe.db.commit()
