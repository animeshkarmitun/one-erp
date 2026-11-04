import frappe
from frappe.model.document import Document

class GarmentMasterAuditLog(Document):
    def validate(self):
        # Prevent manual creation or editing from UI
        if not self.flags.ignore_permissions and not getattr(frappe.flags, "in_audit_logger", False):
            if not frappe.flags.in_test and frappe.session.user != "Administrator":
                frappe.throw(
                    frappe._("Garment Master Audit Log is immutable and cannot be created or modified directly."),
                    exc=frappe.PermissionError
                )

    def on_trash(self):
        # Prevent manual deletion from UI
        if not self.flags.ignore_permissions and not getattr(frappe.flags, "in_test", False):
            frappe.throw(
                frappe._("Garment Master Audit Log is immutable and cannot be deleted."),
                exc=frappe.PermissionError
            )
