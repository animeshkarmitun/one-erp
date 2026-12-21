# Copyright (c) 2026, One Composite Mills Ltd. and contributors
# For license information, please see license.txt
"""
Fabric Batch Card (OCML-QR-125) — Greige & Finished Fabric Batch Register.

Tracks Lot #, Grey/Finished Dia, Roll Barcodes, Swatch Photo, and auto-computes
Weight Loss % = ((Grey Kg - Finished Kg) / Grey Kg) * 100.
All batches default to `Incoming QC Hold` until QC Usage Decision release.
"""
import frappe
from frappe.model.document import Document
from frappe.utils import flt, today

from one_composite_erp.setup.store_setup import get_warehouse_by_zone


class FabricBatchCard(Document):
    def validate(self):
        if not self.company:
            self.company = frappe.defaults.get_global_default("company")
        if not self.batch_date:
            self.batch_date = today()

        date_tag = str(self.batch_date).replace("-", "")
        sum_grey = 0.0
        sum_fin = 0.0
        for idx, roll in enumerate(self.get("rolls", []), start=1):
            if not roll.barcoded_roll_id:
                roll.barcoded_roll_id = f"OCM-LOT-{self.lot_no}-R{idx:03d}-{date_tag}"
            sum_grey += flt(roll.grey_weight_kg)
            sum_fin += flt(roll.finished_weight_kg)

        if self.get("rolls"):
            self.roll_count = len(self.rolls)
            if not flt(self.grey_weight_kg) and sum_grey > 0:
                self.grey_weight_kg = round(sum_grey, 2)
            if not flt(self.finished_weight_kg) and sum_fin > 0:
                self.finished_weight_kg = round(sum_fin, 2)

        grey = flt(self.grey_weight_kg)
        fin = flt(self.finished_weight_kg)
        if grey > 0 and fin >= 0:
            self.weight_loss_pct = round(((grey - fin) / grey) * 100.0, 2)
        else:
            self.weight_loss_pct = 0.0

        if not self.target_qc_hold_warehouse and self.company:
            self.target_qc_hold_warehouse = get_warehouse_by_zone(
                "Incoming QC Hold", company=self.company
            )
