// Copyright (c) 2026, One Composite Mills Ltd. and contributors
// For license information, please see license.txt

frappe.query_reports["Daily and Monthly Shipment Statement"] = {
	"filters": [
		{
			"fieldname": "from_date",
			"label": __("From Date"),
			"fieldtype": "Date"
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date"
		},
		{
			"fieldname": "customer",
			"label": __("Buyer / Customer"),
			"fieldtype": "Link",
			"options": "Customer"
		}
	],
	"formatter": function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "short_excess_qty" || column.fieldname === "short_excess_value_usd") {
			let val = flt(data[column.fieldname]);
			if (val < 0) {
				value = `<span style="color: #b91c1c; font-weight: bold;">${value}</span>`;
			} else if (val > 0) {
				value = `<span style="color: #15803d; font-weight: bold;">+${value}</span>`;
			}
		}
		return value;
	}
};
