app_name = "one_composite_erp"
app_title = "One Composite ERP"
app_publisher = "One Composite Mills Ltd."
app_description = "Custom Garment Merchandising, Production Planning & Export Logistics Suite"
app_email = "info@onecomposite.com"
app_license = "MIT"

# Fixtures to export and migrate custom fields automatically
fixtures = [
    {
        "dt": "Custom Field",
        "filters": [
            ["module", "=", "One Composite ERP"]
        ]
    },
    {
        "dt": "Property Setter",
        "filters": [
            ["module", "=", "One Composite ERP"]
        ]
    },
    {
        "dt": "Role",
        "filters": [
            ["role_name", "in", [
                "Garment Merchandising Manager",
                "Factory Merchandiser",
                "Garment Planning Officer",
                "Packing and Finishing Supervisor",
                "Commercial Export Executive",
                "Commercial GM",
                "HO Group Procurement Director",
                "HO Procurement Manager",
                "HO Procurement Officer - Fabric",
                "HO Procurement Officer - Trims & Packing",
                "Factory Store Manager",
                "Factory Store Keeper",
                "Factory QC Inspector",
                "Production Floor Supervisor",
                "Factory GM",
                "Factory QA Manager",
                "Final Shipment Inspector",
                "Dispatch & Gate Security Officer",
                "HO Procurement Officer - General & Industrial"
            ]]
        ]
    }
]

# Installation Hooks
after_install = "one_composite_erp.setup.install.after_install"
after_migrate = [
    "one_composite_erp.setup.install.setup_roles",
    "one_composite_erp.setup.company_setup.setup_one_group_companies",
    "one_composite_erp.setup.install.setup_procurement_docperms",
    "one_composite_erp.setup.install.seed_buyer_approved_supplier_matrix",
    "one_composite_erp.setup.install.restrict_desk_workspaces",
    "one_composite_erp.setup.store_setup.setup_stores",
    "one_composite_erp.one_composite_erp.utils.whitelabel.apply_oneerp_whitelabel"
]

# Role-Based Post-Login Workspace Router (Prompt 12)
on_session_creation = "one_composite_erp.one_composite_erp.utils.login_router.on_session_creation"

# Boot Session Override (OneERP branding)
extend_bootinfo = "one_composite_erp.one_composite_erp.utils.boot.boot_session"

# App Logo Override
app_logo_url = "/assets/one_composite_erp/images/oneerp-logo.svg"

# Global JS & CSS (white-label interceptor)
# Tokens + components (design.md P0) load before whitelabel so branding keeps last word.
app_include_js = ["/assets/one_composite_erp/js/oneerp_whitelabel.js", "/assets/one_composite_erp/js/oneerp_home_redirect.js", "/assets/one_composite_erp/js/oneerp_charts.js", "/assets/one_composite_erp/js/oneerp_camera_upload.js", "/assets/one_composite_erp/js/oneerp_table_utils.js"]
app_include_css = [
	"/assets/one_composite_erp/css/oneerp-tokens.css",
	"/assets/one_composite_erp/css/oneerp-components.css",
	"/assets/one_composite_erp/css/oneerp_whitelabel.css"
]

# Document Events
doc_events = {
    "Sales Order": {
        "validate": "one_composite_erp.one_composite_erp.overrides.sales_order.validate",
        "before_save": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_before_save",
        "on_update": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_update",
        "on_trash": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_trash",
        "on_submit": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_submit",
        "on_cancel": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_cancel"
    },
    "Sales Invoice": {
        "validate": "one_composite_erp.one_composite_erp.overrides.sales_invoice.validate",
        "before_save": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_before_save",
        "on_update": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_update",
        "on_trash": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_trash",
        "on_submit": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_submit",
        "on_cancel": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_cancel"
    },
    "Fabric Master": {
        "before_save": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_before_save",
        "on_update": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_update",
        "on_trash": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_trash"
    },
    "Vessel Booking Request": {
        "before_save": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_before_save",
        "on_update": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_update",
        "on_trash": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_trash",
        "on_submit": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_submit",
        "on_cancel": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_cancel"
    },
    "Purchase Order": {
        "validate": "one_composite_erp.one_composite_erp.overrides.purchase_order.handle_validate",
        "before_save": "one_composite_erp.one_composite_erp.overrides.purchase_order.handle_before_save",
        "on_update": "one_composite_erp.one_composite_erp.overrides.purchase_order.handle_on_update"
    },
    "Garment QC Inspection": {
        "before_save": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_before_save",
        "on_update": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_update",
        "on_trash": "one_composite_erp.one_composite_erp.utils.audit_logger.handle_on_trash"
    },
    "Stock Entry": {
        "validate": "one_composite_erp.one_composite_erp.overrides.stock_entry.validate"
    },
    "Delivery Note": {
        "validate": "one_composite_erp.one_composite_erp.overrides.delivery_note.validate",
        "before_submit": "one_composite_erp.one_composite_erp.overrides.delivery_note.before_submit"
    }
}

# Client Scripts
doctype_js = {
    "Sales Order": "public/js/sales_order.js",
    "Sales Invoice": "public/js/sales_invoice.js"
}
