// Copyright (c) 2026, One Composite Mills Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Vessel Booking Request', {
	refresh: function(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__('Download Working Excel (.xlsx)'), function() {
				const url = `/api/method/one_composite_erp.one_composite_erp.utils.yusen_booking_exporter.export_yusen_booking_excel?docname=${encodeURIComponent(frm.doc.name)}`;
				window.open(url);
			}, __('Actions'));

			frm.add_custom_button(__('Export Yusen Excel'), function() {
				const url = `/api/method/one_composite_erp.one_composite_erp.utils.yusen_booking_exporter.export_yusen_booking_excel?docname=${encodeURIComponent(frm.doc.name)}`;
				window.open(url);
			}, __('Actions'));
		}

		frm.add_custom_button(__('Sync from Excel'), function() {
			let d = new frappe.ui.Dialog({
				title: __('Sync Vessel Booking from Excel'),
				fields: [
					{
						fieldname: 'sync_mode',
						label: __('Sync Mode'),
						fieldtype: 'Select',
						options: 'Dry Run (Preview Changes)\nCommit (Insert & Update)',
						default: 'Dry Run (Preview Changes)'
					},
					{
						fieldname: 'excel_file',
						label: __('Excel File (.xlsx / .xls)'),
						fieldtype: 'Attach',
						reqd: 1
					}
				],
				primary_action_label: __('Upload & Process'),
				primary_action: function(vals) {
					if (!vals.excel_file) {
						frappe.msgprint(__('Please attach an Excel file.'));
						return;
					}
					d.hide();
					frappe.call({
						method: 'frappe.client.insert',
						args: {
							doc: {
								doctype: 'Garment Excel Sync Log',
								excel_file: vals.excel_file,
								template_type: 'Yusen Vessel Booking',
								sync_mode: vals.sync_mode
							}
						},
						freeze: true,
						callback: function(r) {
							if (r.message) {
								let docname = r.message.name;
								frappe.call({
									method: 'one_composite_erp.one_composite_erp.doctype.garment_excel_sync_log.garment_excel_sync_log.process_sync',
									args: { docname: docname },
									freeze: true,
									callback: function() {
										frappe.set_route('Form', 'Garment Excel Sync Log', docname);
									}
								});
							}
						}
					});
				}
			});
			d.show();
		}, __('Actions'));
	}
});

frappe.ui.form.on('Vessel Booking Item', {
	qty_units: function(frm, cdt, cdn) {
		calculate_vessel_item_row(frm, cdt, cdn);
	},
	pcs_per_ctn: function(frm, cdt, cdn) {
		calculate_vessel_item_row(frm, cdt, cdn);
	},
	wt_per_ctn_kg: function(frm, cdt, cdn) {
		calculate_vessel_item_row(frm, cdt, cdn);
	},
	net_wt_per_ctn_kg: function(frm, cdt, cdn) {
		calculate_vessel_item_row(frm, cdt, cdn);
	},
	ctn_length_in: function(frm, cdt, cdn) {
		calculate_vessel_item_row(frm, cdt, cdn);
	},
	ctn_width_in: function(frm, cdt, cdn) {
		calculate_vessel_item_row(frm, cdt, cdn);
	},
	ctn_height_in: function(frm, cdt, cdn) {
		calculate_vessel_item_row(frm, cdt, cdn);
	}
});

function calculate_vessel_item_row(frm, cdt, cdn) {
	let row = locals[cdt][cdn];
	let qty = flt(row.qty_units);
	let pcs_ctn = flt(row.pcs_per_ctn) || 24;

	let cartons = pcs_ctn > 0 ? Math.ceil(qty / pcs_ctn) : 0;
	frappe.model.set_value(cdt, cdn, 'cartons', cartons);

	let wt_ctn = flt(row.wt_per_ctn_kg);
	let net_wt_ctn = flt(row.net_wt_per_ctn_kg);
	frappe.model.set_value(cdt, cdn, 'total_weight_kg', flt(cartons * wt_ctn, 2));
	frappe.model.set_value(cdt, cdn, 'total_net_weight_kg', flt(cartons * net_wt_ctn, 2));

	let l = flt(row.ctn_length_in) || 27.0;
	let w = flt(row.ctn_width_in) || 15.0;
	let h = flt(row.ctn_height_in) || 16.0;

	let cbm = ((l * w * h) / 1728.0 / 35.32) * cartons;
	frappe.model.set_value(cdt, cdn, 'cbm', flt(cbm, 3));
}
