# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

class FabricMaster(Document):
    def validate(self):
        if self.fabric_code:
            self.fabric_code = self.fabric_code.strip().upper()
        if self.source_type:
            pass
