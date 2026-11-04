// Copyright (c) 2026, One Composite Mills Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Sales Invoice', {
	refresh: function(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__('Download Working Excel (.xlsx)'), function() {
				const url = `/api/method/one_composite_erp.one_composite_erp.utils.commercial_invoice_exporter.export_commercial_invoice_excel?docname=${encodeURIComponent(frm.doc.name)}`;
				window.open(url);
			}, __('Actions'));

			frm.add_custom_button(__('Export Dual-Tab Excel (INV+PL)'), function() {
				const url = `/api/method/one_composite_erp.one_composite_erp.utils.commercial_invoice_exporter.export_commercial_invoice_excel?docname=${encodeURIComponent(frm.doc.name)}`;
				window.open(url);
			}, __('Actions'));
		}

		frm.add_custom_button(__('Sync from Excel'), function() {
			let d = new frappe.ui.Dialog({
				title: __('Sync Commercial Invoice from Excel'),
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
								template_type: 'Commercial Invoice & Packing List',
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

		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__('Get Items from Vessel Booking'), function() {
				let d = new frappe.ui.Dialog({
					title: __('Select Vessel Booking Request'),
					fields: [
						{
							label: __('Vessel Booking Request'),
							fieldname: 'vessel_booking',
							fieldtype: 'Link',
							options: 'Vessel Booking Request',
							reqd: 1
						}
					],
					primary_action_label: __('Load Items'),
					primary_action: function(data) {
						d.hide();
						frappe.call({
							method: 'frappe.client.get',
							args: {
								doctype: 'Vessel Booking Request',
								name: data.vessel_booking
							},
							callback: function(r) {
								if (r.message) {
									let vbr = r.message;
									frm.set_value('custom_vessel_booking_ref', vbr.name);
									frm.set_value('custom_consignee_name', vbr.consignee || 'Knights Apparel LLC');
									frm.set_value('custom_ship_to_dc_name', vbr.destination_dc_code || 'Waxahachie DC');
									frm.set_value('custom_port_of_loading', vbr.port_of_loading || 'Chattogram, Bangladesh');
									frm.set_value('custom_port_of_discharge', vbr.port_of_entry || 'Los Angeles, CA, USA');
									frm.set_value('custom_ship_mode', vbr.ship_mode || 'By Sea');

									// Append booking items
									if (vbr.items && vbr.items.length) {
										(vbr.items || []).forEach(bi => {
											let child = frm.add_child('items');
											child.item_code = bi.four_digit_style || 'Garment Item';
											child.item_name = bi.kerp_style || bi.four_digit_style;
											child.qty = bi.qty_units;
											child.custom_selling_bulk_no = bi.kerp_bulk_no;
											child.custom_component_style = bi.four_digit_style;
											child.custom_kerp_plm_style = bi.kerp_style;
											child.custom_buyer_po_no = bi.utw_po_no;
											child.custom_packing_slip_asn = bi.packing_slip_id;
											child.custom_pcs_per_ctn = bi.pcs_per_ctn;
											child.custom_cartons_shipped = bi.cartons;
											child.custom_ctn_l = bi.ctn_length_in || 27.0;
											child.custom_ctn_w = bi.ctn_width_in || 15.0;
											child.custom_ctn_h = bi.ctn_height_in || 16.0;
											child.custom_row_cbm = bi.cbm;
										});
										frm.refresh_field('items');
										calculate_holograms_and_totals(frm);
									}
								}
							}
						});
					}
				});
				d.show();
			});
		}
	},

	custom_less_lc_trade_discount_usd: function(frm) {
		calculate_net_fob(frm);
	},

	custom_local_agent_commission_usd: function(frm) {
		calculate_net_fob(frm);
	}
});

frappe.ui.form.on('Commercial Invoice Hologram Item', {
	qty_pieces: function(frm, cdt, cdn) {
		calculate_hologram_row(frm, cdt, cdn);
	},
	value_per_pc: function(frm, cdt, cdn) {
		calculate_hologram_row(frm, cdt, cdn);
	},
	custom_hologram_items_remove: function(frm) {
		calculate_holograms_and_totals(frm);
	}
});

function calculate_hologram_row(frm, cdt, cdn) {
	let row = locals[cdt][cdn];
	let qty = flt(row.qty_pieces);
	let val = flt(row.value_per_pc) || 0.065;
	let total = flt(qty * val, 2);
	frappe.model.set_value(cdt, cdn, 'total_hologram_usd', total);
	calculate_holograms_and_totals(frm);
}

function calculate_holograms_and_totals(frm) {
	let finished_goods = 0.0;
	(frm.doc.items || []).forEach(i => {
		finished_goods += flt(i.amount);
	});
	if (!finished_goods && frm.doc.net_total) {
		finished_goods = flt(frm.doc.net_total);
	}

	let holograms = 0.0;
	(frm.doc.custom_hologram_items || []).forEach(h => {
		holograms += flt(h.total_hologram_usd);
	});

	let declaration = flt(finished_goods + holograms, 2);
	let reduction = flt(-1.0 * holograms, 2);
	let net_payable = flt(declaration + reduction, 2);

	frm.set_value('custom_subtotal_finished_goods_usd', flt(finished_goods, 2));
	frm.set_value('custom_subtotal_holograms_usd', flt(holograms, 2));
	frm.set_value('custom_total_customs_declaration_usd', declaration);
	frm.set_value('custom_line_item_reduction_holograms_usd', reduction);
	frm.set_value('custom_net_invoice_total_usd', net_payable);

	calculate_net_fob(frm);
}

function calculate_net_fob(frm) {
	let gross = flt(frm.doc.custom_subtotal_finished_goods_usd || frm.doc.net_total || frm.doc.grand_total);
	let discount = flt(frm.doc.custom_less_lc_trade_discount_usd);
	let comm = flt(frm.doc.custom_local_agent_commission_usd);
	let net_fob = flt(gross - discount - comm, 2);
	frm.set_value('custom_net_fob_amount_usd', net_fob);
}
