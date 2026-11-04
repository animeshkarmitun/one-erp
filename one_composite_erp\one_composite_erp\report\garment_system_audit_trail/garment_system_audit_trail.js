frappe.query_reports["Garment System Audit Trail"] = {
    filters: [
        {
            fieldname: "from_date",
            label: __("From Date"),
            fieldtype: "Date",
            default: frappe.datetime.add_months(frappe.datetime.get_today(), -1)
        },
        {
            fieldname: "to_date",
            label: __("To Date"),
            fieldtype: "Date",
            default: frappe.datetime.get_today()
        },
        {
            fieldname: "user",
            label: __("User"),
            fieldtype: "Link",
            options: "User"
        },
        {
            fieldname: "action_type",
            label: __("Action Type"),
            fieldtype: "Select",
            options: "\nCREATE\nUPDATE\nDELETE\nSUBMIT\nCANCEL\nUNAUTHORIZED_ATTEMPT"
        },
        {
            fieldname: "source_channel",
            label: __("Source Channel"),
            fieldtype: "Select",
            options: "\nMaster Grid Inline Edit\nStandard Form UI\nExcel Upload Sync\nAPI"
        },
        {
            fieldname: "row_identifier",
            label: __("Style / Bulk#"),
            fieldtype: "Data"
        },
        {
            fieldname: "fieldname",
            label: __("Field Name"),
            fieldtype: "Data"
        }
    ]
};
