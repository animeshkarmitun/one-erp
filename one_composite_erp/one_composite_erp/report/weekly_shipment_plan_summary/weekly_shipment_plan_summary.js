// Copyright (c) 2026, One Composite Mills Ltd. and contributors
// For license information, please see license.txt

frappe.query_reports["Weekly Shipment Plan Summary"] = {
	"filters": [
		{
			"fieldname": "season",
			"label": __("Season"),
			"fieldtype": "Data",
			"default": "SP27"
		},
		{
			"fieldname": "customer_group",
			"label": __("Customer Group"),
			"fieldtype": "Link",
			"options": "Customer Group"
		},
		{
			"fieldname": "factory_unit",
			"label": __("Factory Unit"),
			"fieldtype": "Select",
			"options": "\nONE - Unit 1\nONE - Unit 2\nUnit 1+2"
		},
		{
			"fieldname": "from_date",
			"label": __("From Date"),
			"fieldtype": "Date"
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date"
		}
	],
	"formatter": function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.is_g_dye) {
			value = `<span style="font-weight: bold; color: #b91c1c;">${value}</span>`;
		}
		return value;
	}
};
