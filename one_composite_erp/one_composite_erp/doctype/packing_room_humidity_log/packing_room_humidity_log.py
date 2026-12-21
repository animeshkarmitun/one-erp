# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
Packing Room Humidity Log (FR-6.3 Moisture & Humidity SOP).

Hard SOP Thresholds:
  - Packing Room:
      * RH <= 65%  -> OK for Packing
      * RH >  65%  -> Hold - Move to Dehumidifying Room
  - Dehumidifying Room:
      * RH <  45%  -> Dehumidifying Active (<45%)
      * 45% <= RH < 60% and dwell_hours >= 2 -> Released for Packing (<60%)
      * Otherwise  -> Dehumidifying In Progress
"""
import frappe
from frappe.model.document import Document
from frappe.utils import flt, now_datetime


class PackingRoomHumidityLog(Document):
    def validate(self):
        if not self.company:
            self.company = frappe.defaults.get_global_default("company")
        if not self.recorded_at:
            self.recorded_at = now_datetime()
        if not self.recorded_by:
            self.recorded_by = frappe.session.user

        rh = flt(self.humidity_pct)
        if self.zone == "Packing Room":
            if rh <= 65.0:
                self.status_action = "OK for Packing"
            else:
                self.status_action = "Hold - Move to Dehumidifying Room"
        else:
            if rh < 45.0:
                self.status_action = "Dehumidifying Active (<45%)"
            elif rh < 60.0 and flt(self.dwell_hours) >= 2.0:
                self.status_action = "Released for Packing (<60%)"
            else:
                self.status_action = "Dehumidifying In Progress"


def is_packing_humidity_safe(company=None):
    """Return True if the latest Packing Room humidity log is safe (<= 65% RH)."""
    company = company or frappe.defaults.get_global_default("company")
    latest = frappe.get_all(
        "Packing Room Humidity Log",
        filters={"company": company, "zone": "Packing Room"},
        fields=["humidity_pct", "status_action", "recorded_at"],
        order_by="recorded_at desc, creation desc",
        limit=1,
    )
    if not latest:
        return True
    return flt(latest[0].humidity_pct) <= 65.0
