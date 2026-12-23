// Copyright (c) 2026, One Composite Mills Ltd. and contributors
// For license information, please see license.txt
/*
 * Fabric Booking Sheet (OCML-QR-178) Client Script
 * Adds a direct "Explode to PR / PO" button triggering procurement_exploder.py.
 */
frappe.ui.form.on('Fabric Booking Sheet', {
	refresh(frm) {
		if (frm.is_new()) return;

		frm.add_custom_button(__('Explode to PR / PO'), () => {
			const hasContext = Boolean(frm.doc.season || frm.doc.customer);
			const dlg = new frappe.ui.Dialog({
				title: __('Explode Fabric Booking to Procurement'),
				fields: [
					{
						fieldtype: 'HTML',
						options: `<p style="font-size:13px;color:var(--text-muted);margin-bottom:8px;">
							Creates or updates a Purchase Requisition (<b>Material Request</b>) for
							<b>${frappe.utils.escape_html(frm.doc.name)}</b> totaling
							<b>${flt(frm.doc.grand_total_kg).toLocaleString('en-US')} Kg</b>
							(${frappe.utils.escape_html(frm.doc.order_classification || 'BUYER')}).
						</p>`,
					},
					{
						fieldname: 'auto_create_po',
						fieldtype: 'Check',
						label: __('Also run Master Sheet PO Exploder for linked Season / Buyer'),
						default: 0,
						read_only: hasContext ? 0 : 1,
						description: hasContext
							? __('Runs procurement_exploder.explode_master_sheet_to_procurement with auto_create_po=True.')
							: __('Link a Season or Buyer to enable Master Sheet PO auto-creation.'),
					},
				],
				primary_action_label: __('Explode Now'),
				primary_action(vals) {
					dlg.hide();
					frappe.call({
						method: 'one_composite_erp.one_composite_erp.doctype.fabric_booking_sheet.fabric_booking_sheet.explode_booking_to_procurement',
						args: {
							docname: frm.doc.name,
							auto_create_po: vals.auto_create_po ? 1 : 0,
						},
						freeze: true,
						freeze_message: __('Exploding booking to PR / PO...'),
						callback(r) {
							const res = r.message;
							if (!res) return;
							const mrLink = `<a href="/app/material-request/${encodeURIComponent(res.material_request)}">${frappe.utils.escape_html(res.material_request)}</a>`;
							let msg = __('PR {0}: {1} ({2} lines, {3} Kg)', [
								res.pr_created ? __('Created') : __('Updated'),
								mrLink,
								res.lines_count,
								res.total_kg,
							]);
							if (res.purchase_orders && res.purchase_orders.length) {
								msg += '<br>' + __('POs refreshed: {0}', [res.purchase_orders.join(', ')]);
							}
							frappe.msgprint({
								title: __('Procurement Exploded'),
								indicator: 'green',
								message: msg,
							});
							frm.reload_doc();
						},
					});
				},
			});
			dlg.show();
		}, __('Actions'));
	},
});
