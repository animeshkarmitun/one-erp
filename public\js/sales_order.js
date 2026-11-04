// Client Script for Sales Order live calculations
frappe.ui.form.on('Sales Order Item', {
    qty: function(frm, cdt, cdn) {
        calculate_row_balance(frm, cdt, cdn);
    },
    custom_shipped_qty: function(frm, cdt, cdn) {
        calculate_row_balance(frm, cdt, cdn);
    },
    custom_fabric_mill: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        let mill = (row.custom_fabric_mill || '').trim().toUpperCase();
        frappe.model.set_value(cdt, cdn, 'custom_fabric_source_type', mill === 'ONE' ? 'Local' : 'Import');
        calculate_totals(frm);
    }
});

function calculate_row_balance(frm, cdt, cdn) {
    let row = locals[cdt][cdn];
    let qty = flt(row.qty);
    let shipped = flt(row.custom_shipped_qty);
    let balance = Math.max(0, qty - shipped);
    frappe.model.set_value(cdt, cdn, 'custom_balance_qty', balance);
    calculate_totals(frm);
}

function calculate_totals(frm) {
    let total_confirmed = 0;
    let total_shipped = 0;
    let total_balance = 0;
    let total_local = 0;
    let total_import = 0;

    (frm.doc.items || []).forEach(row => {
        let qty = flt(row.qty);
        let shipped = flt(row.custom_shipped_qty);
        let balance = flt(row.custom_balance_qty);
        let mill = (row.custom_fabric_mill || '').trim().toUpperCase();

        total_confirmed += qty;
        total_shipped += shipped;
        total_balance += balance;
        if (mill === 'ONE') {
            total_local += qty;
        } else {
            total_import += qty;
        }
    });

    frm.set_value('custom_total_confirmed_qty', total_confirmed);
    frm.set_value('custom_total_shipped_qty', total_shipped);
    frm.set_value('custom_total_balance_qty', total_balance);
    frm.set_value('custom_total_local_fabric_qty', total_local);
    frm.set_value('custom_total_import_fabric_qty', total_import);
}
