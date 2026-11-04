================================================================================
PART 0: AUTONOMOUS CODING AGENT CONSTITUTION (AGENT.md / .cursorrules)
Save this file at: frappe-bench/apps/one_composite_erp/AGENT.md
================================================================================

# AGENT.md — Autonomous Coding Agent Constitution (`one_composite_erp`)

1. Project Identity & Stack:
   - App Name: `one_composite_erp`
   - Client: One Composite Mills Ltd. (One Group), Bangladesh
   - Target Stack: Frappe Framework v15 & ERPNext v15 (Python 3.11+, MariaDB 10.6+, Redis, Node.js 18+, ES6 JS)

2. Bench CLI Commands (Run from `frappe-bench` root):
   - Migrate Schema & Fixtures: `bench --site [sitename] migrate`
   - Export Fixtures: `bench --site [sitename] export-fixtures --app one_composite_erp`
   - Clear Cache & Build: `bench --site [sitename] clear-cache && bench build --app one_composite_erp`
   - Run Unit Tests: `bench --site [sitename] run-tests --app one_composite_erp`

3. Strict Architectural Guardrails:
   - NO RAW SQL FOR WRITES: Never use `frappe.db.sql` for INSERT, UPDATE, or DELETE. Always use `frappe.get_doc()`, `frappe.new_doc()`, `doc.save()`, `doc.submit()`, or `frappe.db.set_value()`.
   - READ QUERIES: Use `frappe.db.get_value`, `frappe.db.get_all`, or `frappe.qb` (Frappe Query Builder).
   - EXTEND CORE DOCTYPES: Keep `Customer`, `Supplier`, `Item`, `BOM`, `Sales Order`, `Purchase Order`, `Packing Slip`, `Delivery Note`, and `Sales Invoice` intact. Extend them strictly via `fixtures/custom_field.json` and `doc_events` hooks in `hooks.py`.
   - DETERMINISTIC SERVER MATH: All calculations (Cartons, CBM from inches, Gross/Net Weight, Hologram Customs valuation/deduction, Short/Excess variance) must execute in Python `validate` hooks and mirror in Client Scripts.
   - AUDIT LOGGING: Every Create, Update, Delete, Submit, and Cancel across UI forms, inline grid edits, and Excel uploads must write an immutable record to `Garment Master Audit Log`.


================================================================================
PROMPT 1: APP SCAFFOLDING, FABRIC LIBRARY (KNT LIST) & GARMENT ITEM MASTER
================================================================================
We are building the foundational Master Data module inside our custom Frappe v15 app `one_composite_erp` following `AGENT.md`.

1. CREATE CUSTOM DOCTYPE: `Fabric Master` (Naming series: by field `fabric_code`, e.g., "KNT1357", "FLC562", "RIB072")
Include the following fields:
- `fabric_code` (Data, Mandatory, Unique)
- `fabrication_description` (Small Text, e.g., "100 POLYESTER CLOSED HOLE MICRO MESH 145 GSM")
- `fabric_category` (Select: Knit / Fleece / Rib / Woven / Burnout)
- `gsm` (Int)
- `composition` (Data, e.g., "60% Cotton 40% Polyester")
- `source_type` (Select: Local - Inhouse (ONE) / Import)
- `old_fabric_code` (Data, to track replaced codes like WVN454 -> WVN635)
- `mill_diameter_specs` (Child Table: `Fabric Mill Diameter` with columns: `mill_supplier` (Link to Supplier: FAFA, Marbtex, UDT, Kctex, ONE), `finish_dia` (Data, e.g., "58/60\"", "72/74\""))

2. EXTEND `Item` DOCTYPE VIA `custom_field.json` FIXTURES:
Add these custom fields to `Item` for Garment Styles:
- `custom_season` (Data, e.g., "SP25", "SP27")
- `custom_4_digit_product_type` (Data, e.g., "5G8O", "FD30", "FF1L")
- `custom_5_digit_style` (Data, e.g., "M5G8O", "MFF1L")
- `custom_kerp_style_code` (Data, e.g., "CBM5G8O", "C4MFF1LCOS", "KBMFD30MJR")
- `custom_brand_name` (Data, e.g., "CHAMPION BRAND", "UNRIVALED TEAMWEAR")
- `custom_sub_gender` (Select: MENS / LADIES / BOYS / NEWBORN INFANT / UNISEX)
- `custom_garment_product_type` (Data, e.g., "FASHION SHIRT", "LS HOODY", "SWEATSHIRT", "SS TEE", "BODYSUIT")
- `custom_is_garment_dye` (Check, label: "Is Garment Dye (G/DYE)")
- `custom_hts_code` (Data, e.g., "6110.20.2041")
- `custom_cpsc_id` (Data, e.g., "MFF1L/2")
- `custom_fiber_content_customs` (Small Text, e.g., "Mens Knit Cotton Hooded Sweatshirt - 60% Cotton 40% Polyester")
- `custom_embellishment` (Select: None / Embroidery / Print / Specialty)
- `custom_art_code` (Data, e.g., "E000380-LC001")
- `custom_scale_code` (Data, e.g., "S,M,L,XL,2XL")
- `custom_ratio_string` (Data)
- `custom_pcs_per_carton` (Int, e.g., 12, 24, 8)
- `custom_carton_length_inch` (Float, default 27.0)
- `custom_carton_width_inch` (Float, default 15.0)
- `custom_carton_height_inch` (Float, default 16.0)
- `custom_gross_wt_per_ctn_kg` (Float, e.g., 7.20, 16.50)
- `custom_net_wt_per_ctn_kg` (Float)

3. WRITE AN EXCEL IMPORTER UTILITY (`utils/knt_list_importer.py`):
Write a whitelisted Python function that reads the `KNT list` sheet from `Master sheet-SP25-2024 10 03-ONE.xlsx` using openpyxl/pandas, parses the GSM from the description string using regex, maps the mill diameters (`FAFA Dia"`, `Marbtex Dia"`, `UDT Dia"`, `Kctex Dia"`), and populates the `Fabric Master` DocType automatically.

Provide the complete JSON definitions, `custom_field.json`, and Python importer code.


================================================================================
PROMPT 2: MERCHANDISING ORDER SHEET & WEEKLY CUTOFF SCHEDULE (SALES ORDER)
================================================================================
Now let's extend ERPNext's `Sales Order` to capture all garment merchandising, raw material tracking, factory unit allocation, and weekly vessel cutoff breakdowns found in our `Master sheet-SP25` and `WEEKLY SHIPMENT SP 27` workbooks.

1. EXTEND `Sales Order` & `Sales Order Item` VIA `custom_field.json`:
On `Sales Order` (Header):
- `custom_season` (Data, e.g., "SP25", "SP27")
- `custom_factory_unit` (Select: ONE - Unit 1 / ONE - Unit 2 / Unit 1+2)
- `custom_account_holder` (Link to Sales Person / Employee, e.g., "Dipok", "Munir")
- `custom_factory_merchandiser` (Link to Employee, e.g., "Mr. Razzak", "Mr. Mamun", "Mr. Rab/Minul", "Mr. Arif")
- `custom_customer_group_division` (Data, e.g., "KA/GFS", "KA/MidTier", "COSTCO", "Unrivaled Teamwear")
- `custom_sales_contract_no` (Data, e.g., "UTW-2027-01-ON")
- `custom_sales_contract_date` (Date)

On `Sales Order Item` (Row level - representing each Style/PO line):
- `custom_kerp_bulk_no` (Data, e.g., "1344702", "1362003", "1362163")
- `custom_hbi_po_no` (Data, e.g., "X307986", "4500003366")
- `custom_4_digit_style` (Data, fetched from Item)
- `custom_5_digit_style` (Data, fetched from Item)
- `custom_ex_fty_date` (Date, "EX-FTY")
- `custom_fabric_mill` (Data/Link to Supplier, e.g., "UDT", "FAFA", "ONE", "FAFA/UDT")
- `custom_fabric_source_type` (Select: Local / Import - auto-set to "Local" if Mill == "ONE" else "Import")
- `custom_fabric_1` (Link to `Fabric Master`, Main Body Fabric)
- `custom_fabric_2` (Link to `Fabric Master`, Trim/Rib/Contrast Fabric)
- `custom_fabric_3` (Link to `Fabric Master`, 3rd Fabric if any)
- `custom_supplier_pi_no` (Data, "PI #", e.g., "WY240717O", "H24158")
- `custom_fabric_etd` (Date, "Fabric ETD")
- `custom_fabric_eta` (Date, "Fabric ETA")
- `custom_embellishment` (Data)
- `custom_art_code` (Data)
- `custom_scale` (Data, e.g., "S,M,L,XL,2XL")
- `custom_shipped_qty` (Int, read-only, summed from Delivery Notes/Weekly Cutoffs)
- `custom_balance_qty` (Int, read-only, calculated as `qty - custom_shipped_qty`)

2. CREATE CHILD DOCTYPE: `Garment Weekly Cutoff Allocation` (linked to `Sales Order` as `custom_weekly_cutoffs`)
- `so_item_row` (Data / Link to Sales Order Item)
- `style_code` (Data)
- `cutoff_date` (Date, e.g., "2026-09-25", "2026-10-02")
- `fob_date` (Date)
- `eta_port_date` (Date)
- `destination_port_code` (Data, e.g., "ORF", "WAX", "LAX")
- `pso_booking_ref` (Data, e.g., "HBIPSO00029724")
- `allocated_qty` (Int)
- `is_tba` (Check, for "TBA" unscheduled quantities)

3. WRITE PYTHON VALIDATION HOOK (`overrides/sales_order.py`):
- Automatically compute `custom_balance_qty = item.qty - (item.custom_shipped_qty or 0)`.
- Calculate and store summary totals on the Sales Order: `custom_total_confirmed_qty`, `custom_total_shipped_qty`, `custom_total_balance_qty`, `custom_total_local_fabric_qty` (where `custom_fabric_mill == 'ONE'`), and `custom_total_import_fabric_qty` (where `custom_fabric_mill != 'ONE'`).


================================================================================
PROMPT 3: INTERACTIVE "MASTER SHEET" SPREADSHEET GRID INSIDE ERPNEXT
================================================================================
Build a custom Frappe Workspace Page called `garment-master-sheet` ("Garment Merchandising Master Sheet") that replicates the exact look, feel, and inline-editing speed of `Master sheet-SP25-2024 10 03-ONE.xlsx` inside ERPNext.

1. BACKEND API (`page/garment_master_sheet/master_sheet_api.py`):
- Create `@frappe.whitelist() def get_master_sheet_data(filters=None)`:
  Query `Sales Order` and `Sales Order Item` joined with `Item` and `Fabric Master`.
  Support filtering by `Season` (e.g., SP25, SP27), `Account` (Dipok, Munir), `Factory Merchandiser` (Razzak, Mamun, Rab/Minul, Arif), `Customer Group` (KA/GFS, KA/MidTier, COSTCO), and `Mill` (ONE, UDT, FAFA).
  Return both the row-level records and top-bar grand totals (`total_confirmed_qty`, `total_shipped_qty`, `total_balance_qty`, plus dynamic totals per weekly cutoff column).
- Create `@frappe.whitelist() def update_master_sheet_cell(so_item_name, fieldname, value)`:
  When a merchandiser edits a cell inline in the grid (such as `custom_hbi_po_no`, `custom_ex_fty_date`, `custom_supplier_pi_no`, `custom_fabric_etd`, `custom_fabric_eta`, or `rate`), load the parent `Sales Order` via `frappe.get_doc()`, update the specific child row field using standard Frappe ORM methods, and return the recalculated row balance.

2. FRONTEND UI (`garment_master_sheet.js` / HTML / CSS):
- Use Frappe's DataTable or AG-Grid Community to render a frozen-header, sticky-column spreadsheet view matching the exact column order:
  `Season | Factory | Account | Cust group | Customer | Bulk# | HBI_PO | Product type | 5 digit st# | Style # | Confirmed qty | EX-FTY | Mill | Fabric#1 | Fabric#2 | Fabric#3 | PI # | Fabric ETD | Fabric ETA | Embellishment | Art | Final price to BID | Scale | Fty Mrcd | Shipped | Balance`
- Display the red grand total summary row pinned at the very top of the numeric columns (just like Row 1 in `Master sheet-SP25` showing `389,590`).
- Highlight any row in soft red if `Fabric ETA` is within 21 days of `EX-FTY` or if `HBI_PO` is missing.
- Add an "Import / Sync from Excel (.xlsx)" button and an "Export to Client Excel (.xlsx)" button.


================================================================================
PROMPT 4: WEEKLY SHIPMENT SUMMARY REPORT (WEEKLY SHIPMENT SP 27)
================================================================================
Create a Frappe Script Report named `Weekly Shipment Plan Summary` that reproduces the exact layout and summary blocks of `WEEKLY SHIPMENT SP 27 (Unrivaled Teamwear - KA).xls`.

1. REPORT FILTERS:
- `season` (Default: "SP27")
- `customer_group` (Default: "Unrivaled Teamwear")
- `from_date` and `to_date` (to dynamically generate weekly Friday Ex-Factory date columns, e.g., `25/09/26`, `02/10/26`, `09/10/26`, `16/10/26`, `27/11/26`, plus a `TBA` column and `G. T.` Grand Total column).

2. MAIN COLUMNS:
`SL | STYLE (4-digit) | MR (Merchandiser) | U (Factory Unit: 1, 2, 1+2) | Description (SS TEE, LS HOODY, etc.) | FAB: MILL (ONE, FAFA) | Fabrication | [Dynamic Weekly Date Columns] | TBA | G. T.`

3. BOTTOM SUMMARY BLOCKS (Rendered via `report_summary` and custom HTML/Excel export blocks at the bottom of the report):
Automatically compute and display the 4 exact summary tables found at the bottom of the `Spring - 27` sheet:
- Block A: Fabrication & Source Breakdown (Total Qty & Style count for Local `ONE` vs. Polyester `Import`).
- Block B: Product Type Breakdown (Count of styles and Total Qty grouped by `SS TEE`, `SWEATSHIRT`, `TANKTOP`, `BODYSUIT-2 PCS SET`, `LS TEE`, `SS POLO`, `BODYSUIT`, `SHORTS`, `LS HOODY`).
- Block C: Merchandiser Wise Local vs. Import Fabric Order Summary (Grouped by `Mr. Arif`, `Mr. Rab`, `Mr. Mamun`, `Mr. Razzak` showing Style Count and Total Qty for Local Fabrics vs. Import Fabrics).
- Block D: Garment Dye (`G/DYE`) Style Sub-table (Listing styles where `custom_is_garment_dye == 1` like `CJ1X`, `HBAY`, `AB3P`, `QD0U`, `HBAZ` and their total quantity).


================================================================================
PROMPT 5: PACKING LIST, CARTON CBM CALCULATOR & YUSEN VESSEL BOOKING GENERATOR
================================================================================
Build the Export Logistics & Vessel Booking module in `one_composite_erp` to automate `YL_2_UTW_SP-27_Vessel Booking Cut-off date. 10-19-26_DC-WAX.xlsx` and the `UTW_Packing List at style level` tab.

1. CREATE DOCTYPE: `Vessel Booking Request` (Naming series: `VBR-.YYYY.-.####`)
Header Fields:
- `booking_date` (Date)
- `vendor_name` (Data, default: "One Composite Mills Ltd.")
- `vendor_contact_details` (Data, default: "Mr. Hassan (GM. Commercial) / Mr. Rupom (Asst. Manager Comm. Export)")
- `vendor_email` (Data, default: "hassan@onecomposite.com; rupom@onecomposite.com")
- `freight_forwarder` (Link to Supplier, default: "Yusen Logistics (BD) Ltd")
- `consignee` (Link to Customer, e.g., "Knights Apparel LLC")
- `business_unit` (Data, default: "Activewear")
- `vessel_cutoff_date` (Date, e.g., "2026-10-19")
- `cargo_ready_date` (Data)
- `port_of_loading` (Data, default: "Chittagong, BD")
- `port_of_entry` (Data, e.g., "Houston, TX, USA", "Los Angeles, CA, USA")
- `destination_dc_code` (Data, e.g., "WAX")
- `ship_mode` (Select: By Sea / By Air)

Child Table: `Vessel Booking Item` (`items`):
- `sales_order_item` (Link to Sales Order Item)
- `kerp_bulk_no` (Data, e.g., "1362003", "1362163")
- `four_digit_style` (Data, e.g., "FD30", "FF1L")
- `kerp_style` (Data, e.g., "KBMFD30MJR", "C4MFF1LCOS")
- `utw_po_no` (Data, if empty display warning "PO Missing")
- `packing_slip_id` (Data, e.g., "ASN3366", "ASN3366-2", or "Need UPC")
- `color_code` (Data, default "ASST")
- `size_code` (Data, default "ASST")
- `qty_units` (Int, e.g., 6396, 13704)
- `uom_type` (Select: EA / DZ, default "EA")
- `pcs_per_ctn` (Int, e.g., 12, 24, 8, 14)
- `cartons` (Int, read-only, calculated)
- `wt_per_ctn_kg` (Float, e.g., 7.20, 16.50, 4.70)
- `net_wt_per_ctn_kg` (Float)
- `total_weight_kg` (Float, read-only, calculated)
- `total_net_weight_kg` (Float, read-only, calculated)
- `ctn_length_in` (Float, default 27.0)
- `ctn_width_in` (Float, default 15.0)
- `ctn_height_in` (Float, default 16.0)
- `cbm` (Float, Precision 2, read-only, calculated)
- `online_ebooking_no` (Data, e.g., "KAP-2601214" or "PO Missing")
- `dc_code` (Data, default "WAX")
- `draft_invoice_group` (Data, e.g., "Inv # 03", "Inv # 04")

2. EXACT MATHEMATICAL FORMULAS IN PYTHON (`validate` hook) & JS:
For every row in `items`:
- `cartons = math.ceil(row.qty_units / row.pcs_per_ctn)` if `row.pcs_per_ctn` else 0.
- `total_weight_kg = flt(row.cartons * row.wt_per_ctn_kg, 2)`.
- `cbm`: Replicate the exact Excel formula from `UTW_Packing List` Row 22: `=((ctn_length_in * ctn_width_in * ctn_height_in) / 1728.0 / 35.32) * cartons`.
- Calculate Header Grand Totals: `total_qty_units`, `total_cartons`, `total_gross_weight_kg`, `total_net_weight_kg`, and `total_cbm`.

3. EXCEL & PRINT GENERATOR (`utils/yusen_booking_exporter.py`):
Write a Python function `@frappe.whitelist() def export_yusen_booking_excel(docname)` using `openpyxl` that generates a formatted `.xlsx` file matching the exact layout of `YL_2_UTW_SP-27_Vessel Booking Cut-off date. 10-19-26_DC-WAX.xlsx` (including the Yusen Logistics legal notice at the top, red text for "PO Missing", subtotal rows by Invoice group, and the signature/company chop block at the bottom).


================================================================================
PROMPT 6: COMMERCIAL INVOICE, PACKING MANIFEST & HOLOGRAM CUSTOMS LOGIC
================================================================================
Extend ERPNext's `Sales Invoice` to encapsulate both tabs of `ONE022026_UTW SP-27 (SC-01) INV+PL= 02-26 = WAX.xlsx`: `UTW_Commercial_Invoice` and `UTW_Packing List at style level`.

1. ADD EXPORT HEADER FIELDS TO `Sales Invoice` VIA `custom_field.json`:
- `custom_vessel_booking_ref` (Link to `Vessel Booking Request` - adds a button "Get Items from Vessel Booking")
- `custom_consignee_name` & `custom_consignee_address` (Knights Apparel LLC, Lenexa, Kansas)
- `custom_ship_to_dc_name` & `custom_ship_to_address` (Waxahachie DC, 573 Blue Star Drive, TX)
- `custom_notify_party` (Small Text, default: "Customs and Trade Services, Inc., St. Augustine, FL")
- `custom_also_notify_party` (Small Text, default: "SPO MANAGEMENT, LLC, Lenexa, KS")
- `custom_sellers_bank` & `custom_sellers_bank_address` (Default: "Janata Bank PLC, Janata Bhaban Corporate Branch, 110 Motijheel C/A, Dhaka-1000")
- `custom_buyers_bank` & `custom_buyers_bank_address` (e.g., "PNC Bank N.A., 500 First Avenue, Pittsburgh, PA")
- `custom_sales_contract_no` (Data, e.g., "UTW-2027-01-ON") & `custom_sales_contract_date` (Date)
- `custom_erc_no` (Data, default: "RA - 61838") & `custom_erc_date` (Date, default: "2003-01-28")
- `custom_exp_no` (Data, e.g., "0132-000352-26") & `custom_exp_date` (Date)
- `custom_bl_awb_no` (Data, "BL # / AWB #")
- `custom_container_no` (Data, "Container #")
- `custom_seal_no` (Data, "Seal #")
- `custom_ship_mode` (Select: By Sea / By Air)
- `custom_ebooking_no` (Data, e.g., "KAP-2601214")
- `custom_incoterms` (Data, default: "FOB")
- `custom_payment_terms_label` (Data, default: "0.000 % 40 Due Net")
- `custom_port_of_loading` (Data, default: "Chattogram, Bangladesh")
- `custom_port_of_discharge` (Data, e.g., "Los Angeles, CA, USA")
- `custom_place_of_delivery` (Data, e.g., "Los Angeles, CA, USA")

2. ADD LINE-LEVEL FIELDS TO `Sales Invoice Item`:
- `custom_component_style` (Data, e.g., "MFF1L")
- `custom_selling_bulk_no` (Data, e.g., "1362163")
- `custom_kerp_plm_style` (Data, e.g., "C4MFF1LCOS")
- `custom_cpsc_id` (Data, e.g., "MFF1L/2")
- `custom_buyer_po_no` (Data, e.g., "4500003366")
- `custom_packing_slip_asn` (Data, e.g., "ASN3366", "ASN3366-2")
- `custom_hts_code` (Data, e.g., "6110.20.2041")
- `custom_pcs_per_ctn` (Int), `custom_cartons_shipped` (Int), `custom_ctn_l` (Float), `custom_ctn_w` (Float), `custom_ctn_h` (Float), `custom_row_cbm` (Float)

3. IMPLEMENT THE HOLOGRAM CUSTOMS DECLARATION TABLE & FOOTER MATH:
- Create Child Table `Commercial Invoice Hologram Item` (`custom_hologram_items`):
  `part_id` (default "HTML1"), `kerp_style` (e.g., "MFF1L"), `hts_code` (e.g., "6110.20.2041"), `qty_pieces` (Int), `value_per_pc` (Currency, default 0.065), `total_hologram_usd` (Currency = `qty_pieces * value_per_pc`).
- In `Sales Invoice` `validate()` hook (`overrides/sales_invoice.py`), compute and store:
  - `custom_subtotal_finished_goods_usd` = Sum of standard garment line amounts ($547,908.48)
  - `custom_subtotal_holograms_usd` = Sum of `total_hologram_usd` ($4,006.08)
  - `custom_total_customs_declaration_usd` = `custom_subtotal_finished_goods_usd + custom_subtotal_holograms_usd` ($551,914.56)
  - `custom_line_item_reduction_holograms_usd` = `-1 * custom_subtotal_holograms_usd` (-$4,006.08)
  - `custom_net_invoice_total_usd` = `custom_total_customs_declaration_usd + custom_line_item_reduction_holograms_usd` ($547,908.48)
  - Also compute `custom_total_cartons`, `custom_total_gross_wt_kg`, `custom_total_net_wt_kg`, and `custom_total_cbm`.

4. DUAL-TAB EXCEL & PDF PRINT FORMAT GENERATOR (`utils/commercial_invoice_exporter.py`):
Create a custom Jinja Print Format and an `openpyxl` multi-sheet exporter that outputs a single workbook with two tabs: `UTW_Commercial_Invoice` (including the `www.getgcc.com` CPSC compliance notes and Hologram footer math) and `UTW_Packing List at style level` (with carton dimensions and CBM totals) matching `ONE022026_UTW SP-27 (SC-01) INV+PL= 02-26 = WAX.xlsx`.


================================================================================
PROMPT 7: DAILY & MONTHLY EXPORT SHIPMENT STATEMENT (EXPORT - 2015.XLSX)
================================================================================
Create a Frappe Script Report named `Daily and Monthly Shipment Statement` in `one_composite_erp` that replicates the exact columns, discount/commission deductions, and bottom Grand Summary of `Export - 2015.xlsx` (`Dec-15` tab).

1. ADD COMMERCIAL DEDUCTION FIELDS TO `Sales Invoice`:
- `custom_ex_factory_date` (Date)
- `custom_order_qty_total` (Int, pulled from linked Sales Orders)
- `custom_less_lc_trade_discount_usd` (Currency, "Less LC Trade Discount $.")
- `custom_local_agent_commission_usd` (Currency, "Local Agent Comm. $.")
- `custom_net_fob_amount_usd` (Currency, calculated as `Inv/Exp Amt USD - custom_local_agent_commission_usd`)

2. REPORT COLUMNS:
- `sl_no` ("SL No.")
- `buyer_name` ("Buyer's Name", e.g., HBI, COLIN'S, KEMPA, SOURCETREK, BRU, KGL)
- `ex_fact_date` ("Ex. Fact. Dt.")
- `order_style_no` ("Order/Style No.", concatenated styles/POs on that invoice)
- `order_qty` ("Order Qty.")
- `shipped_qty` ("Shipt Qty.")
- `unit_price_usd` ("Unit-P US$.", weighted average `gross_amt / shipped_qty`)
- `ttl_gross_amt_usd` ("TTL Gr. /Amt. US$.")
- `less_lc_trade_discount_usd` ("Less LC Trade Discount $.")
- `inv_exp_amt_usd` ("Inv./Exp Amt. US$.", calculated as `ttl_gross_amt_usd - less_lc_trade_discount_usd`)
- `local_agent_comm_usd` ("Local Agent Comm. $.")
- `net_fob_amt_usd` ("Net Fob/Amt. Inv. US$.", calculated as `inv_exp_amt_usd - local_agent_comm_usd`)
- `short_excess_qty` ("Shrt/Exc. Qty.", calculated as `shipped_qty - order_qty`)
- `short_excess_value_usd` ("Short/Exc. Value $.", calculated as `(shipped_qty - order_qty) * unit_price_usd`)

3. GRAND SUMMARY BLOCK (Rendered at the bottom of the report):
Compute and output the exact 7-point Grand Summary from `Export - 2015.xlsx` Rows 90-98:
1. Order Qty (Pcs/sets)
2. Shipped Qty (Pcs/sets)
3. Short Qty (Pcs/sets - sum of rows where `shipped_qty < order_qty`)
4. Excess Qty (Pcs/sets - sum of rows where `shipped_qty > order_qty`)
5. Net Short/Excess Qty: `({Excess} - {Short}) = {Net} Pcs (+/-)`
6. Net Short/Exc. Value in US$: `US$. {Net Value}`
7. Net % Excess/Short Shipment: `(Net Short/Excess Qty / Order Qty) * 100`%


================================================================================
PROMPT 8: BI-DIRECTIONAL SMART EXCEL SYNC ENGINE & HYBRID DATA ENTRY (UPSERT)
================================================================================
The client has a strict operational requirement: Users will alternate between entering/editing data directly in the ERPNext UI and filling out their legacy Excel spreadsheets (`Master sheet-SP25`, `KNT list`, `WEEKLY SHIPMENT SP 27`, `YL_2_UTW_SP-27_Vessel Booking`, and `ONE022026_UTW Commercial Invoice & Packing List`). When an Excel file is uploaded, the system must automatically parse the messy multi-row headers, auto-create any missing Master records, and perform an idempotent UPSERT (Insert new rows or Update existing rows without creating duplicates).

Build the `Smart Excel Sync Engine` module inside `one_composite_erp` following `AGENT.md` guardrails:

1. CREATE DOCTYPE: `Garment Excel Sync Log` (Naming series: `XLS-SYNC-.YYYY.-.####`)
Fields:
- `excel_file` (Attach, Mandatory)
- `template_type` (Select: Auto-Detect / Merchandising Master Sheet (KA) / Fabric Library (KNT list) / Weekly Shipment Plan / Yusen Vessel Booking / Commercial Invoice & Packing List)
- `sync_mode` (Select: Dry Run (Preview Changes) / Commit (Insert & Update), default: "Dry Run (Preview Changes)")
- `status` (Select: Pending / Preview Ready / Completed / Completed with Warnings / Failed)
- `rows_processed` (Int, Read Only)
- `rows_created` (Int, Read Only)
- `rows_updated` (Int, Read Only)
- `masters_auto_created` (Int, Read Only, e.g., count of new Styles/Fabrics/Customers auto-created)
- `diff_preview_json` (Code/JSON, stores row-by-row before/after changes for UI preview)
- `error_and_warning_log` (Long Text / HTML, Read Only)

2. INTELLIGENT HEADER & TEMPLATE AUTO-DETECTOR (`utils/excel_parser.py`):
Write a Python parser using `openpyxl` and `pandas` that inspects the uploaded workbook:
- Do NOT assume headers are on Row 1. Scan the first 35 rows of each sheet to dynamically locate the header row by matching signature columns:
  * If columns contain `["Season", "Cust group", "Confirmed qty", "EX-FTY", "Fabric#1"]` -> Route to `Merchandising Master Sheet (KA)` parser.
  * If columns contain `["Code#", "Fabrication", "FAFA Dia\""]` -> Route to `Fabric Library (KNT list)` parser.
  * If columns contain `["SL", "STYLE", "MR", "FAB: MILL", "G. T."]` -> Route to `Weekly Shipment Plan` parser.
  * If columns contain `["K-ERP Bulk#", "Pcs Per Ctn", "Wt Per Ctn", "CBMs"]` -> Route to `Yusen Vessel Booking` parser.
  * If sheet names or headers match `["Manufacturing / Component Style", "HTS_Code #", "Packing Slip ID"]` -> Route to `Commercial Invoice & Packing List` parser.
- Ignore grand total rows at the top (e.g., Row 1 `389,590` in `KA`) and summary blocks at the bottom (e.g., Rows 68-95 in `WEEKLY SHIPMENT SP 27`).

3. ZERO-FRICTION MASTER DATA AUTO-CREATION (`utils/master_auto_creator.py`):
When importing any sheet, if a referenced link record does not exist in ERPNext, automatically create it via `frappe.get_doc()` before saving the transaction:
- Missing `Customer` or `Customer Group` (e.g., `KA/MidTier`, `ACADEMY, LTD.`, `BOSCOVS DEPT.`) -> Auto-create Customer Group and Customer.
- Missing `Supplier` / Mill (e.g., `UDT`, `FAFA`, `ONE`, `Marbtex`) -> Auto-create Supplier.
- Missing `Fabric Master` (e.g., `KNT1357 (100 POLYESTER CLOSED HOLE MICRO MESH 145 GSM)`) -> Extract the code (`KNT1357`), full description, and GSM (`145`) via regex and auto-create the `Fabric Master` record.
- Missing Garment `Item` / Style (e.g., `CBMEC3YACA`, `C4MFF1LCOS`) -> Auto-create the `Item` with its 4-digit product type, 5-digit style, brand, gender, and description.
- Missing `Employee` / `Sales Person` (`Dipok`, `Munir`, `Mr. Razzak`, `Mr. Mamun`, `Mr. Rab/Minul`, `Mr. Arif`) -> Auto-create and link.

4. IDEMPOTENT UPSERT & BI-DIRECTIONAL MERGE LOGIC (`utils/excel_upserter.py`):
Users will edit data both in the ERP UI and in Excel. Implement strict composite-key matching so re-uploading an Excel sheet updates existing ERP records instead of duplicating them:
- For `Merchandising Master Sheet (KA)`:
  Match `Sales Order Item` by composite key: `(custom_season, customer, custom_kerp_bulk_no, item_code)` or `(custom_season, customer, item_code, custom_ex_fty_date)` when `Bulk#` is blank (like `GFS` rows).
  * If not found: Create/append to the seasonal `Sales Order` for that Customer.
  * If found: Compare fields (`qty`, `rate`, `custom_hbi_po_no`, `custom_ex_fty_date`, `custom_supplier_pi_no`, `custom_fabric_etd`, `custom_fabric_eta`, `custom_shipped_qty`). Only update fields where the Excel cell is non-empty and differs from the database, preserving any manual ERP additions if the Excel cell was left blank.
- For `Weekly Shipment Plan`:
  Match by `(season, custom_4_digit_style, custom_factory_merchandiser)` and sync the Friday date columns (`25/09/26`, `02/10/26`, etc.) into the `Garment Weekly Cutoff Allocation` child table.
- For `Vessel Booking` & `Commercial Invoice`:
  Match by `(kerp_bulk_no, kerp_style, utw_po_no, packing_slip_id)` and upsert the `Vessel Booking Request` or `Sales Invoice` rows while triggering the Python `validate` math hooks (Cartons, Gross/Net Weight, Inch-to-CBM, and Hologram customs addition/reduction).

5. DRY-RUN DIFF VIEWER & 1-CLICK ROUND-TRIP EXCEL EXPORT:
- On the `Garment Excel Sync Log` form and inside the `garment-master-sheet` Workspace Page, add a "Sync from Excel" drag-and-drop modal.
- When `sync_mode == "Dry Run"`, display an HTML table showing:
  `Row # | Style / Bulk# | Action (NEW / UPDATE / UNCHANGED) | Changed Fields (Old Value -> New Value) | Auto-Created Masters`.
- Add a primary button "Commit Changes to ERP" that executes the upsert inside a database savepoint (`frappe.db.savepoint()`) and logs every change.
- Add a "Download Working Excel (.xlsx)" button on `garment-master-sheet`, `Vessel Booking Request`, and `Sales Invoice` that exports current ERP database records back into the exact multi-header client Excel format using `openpyxl`, so users can switch between software entry and Excel entry seamlessly at any time.

6. AUTOMATED TEST CASE:
Write a `FrappeTestCase` in `test_garment_excel_sync_log.py` that:
1) Imports 5 rows from `Master sheet-SP25` (creating new Items, Fabrics, and Sales Orders).
2) Simulates a manual UI edit in ERPNext (updating `custom_supplier_pi_no` on Row 1).
3) Re-uploads the Excel sheet with an updated `Fabric ETA` and `HBI_PO` on Row 2, and verifies that Row 2 is updated in-place without creating duplicate Sales Order Items and without overwriting the UI edit on Row 1.


================================================================================
PROMPT 9: ROLE-BASED ACCESS CONTROL (RBAC), FIELD-LEVEL PERMISSIONS & IMMUTABLE CRUD AUDIT TRAIL
================================================================================
We need strict enterprise governance, default garment industry roles, row/field-level permissions, and a granular CRUD Audit Trail across both UI edits and Excel uploads in `one_composite_erp`, following `AGENT.md`.

1. CREATE 6 DEFAULT GARMENT ROLES VIA FIXTURES (`fixtures/role.json` & `setup/install.py`):
Create and auto-install the following Roles in ERPNext:
- `Garment Merchandising Manager` (Full CRUD on Sales Order, Fabric Master, Item, Garment Excel Sync Log; allowed to edit FOB pricing/rates and approve orders).
- `Factory Merchandiser` (Create/Read/Update on assigned Sales Orders and Master Sheet Grid; restricted from editing FOB price `rate` after confirmation; cannot Delete or Cancel orders).
- `Garment Planning Officer` (Read Sales Orders; Create/Update `Garment Weekly Cutoff Allocation` and Factory Unit assignments; full access to `Weekly Shipment Plan Summary` report).
- `Packing and Finishing Supervisor` (Create/Update `Packing Slip` and update carton specs/shipped quantities; no access to FOB prices or Commercial Invoices).
- `Commercial Export Executive` (Full CRUD on `Vessel Booking Request` and Draft `Sales Invoice`; can generate Yusen Booking and Commercial Invoice/Packing List exports).
- `Commercial GM` (Full Read/Submit/Cancel/Amend rights across all Merchandising, Logistics, and Commercial Invoice DocTypes, including LC Trade Discount, Local Agent Commission, and Audit Logs).

2. FIELD-LEVEL (`permlevel`) & ROW-LEVEL PERMISSION ENFORCEMENT:
- Set `permlevel = 1` on sensitive financial fields in `Sales Order Item` (`rate`, `amount`) and `Sales Invoice` (`custom_less_lc_trade_discount_usd`, `custom_local_agent_commission_usd`). Grant `permlevel = 1` Write access ONLY to `Garment Merchandising Manager`, `Commercial GM`, and `System Manager`.
- Implement a server-side permission check in `overrides/sales_order.py` and `master_sheet_api.py`:
  * If a user has the `Factory Merchandiser` role (and NOT `Garment Merchandising Manager`), verify that `row.custom_factory_merchandiser` matches their Employee/User mapping before allowing cell updates in the Master Grid or Excel Upsert. If they attempt to modify another merchandiser's row or delete a row, raise `frappe.PermissionError` and log the unauthorized attempt.

3. CREATE IMMUTABLE AUDIT LOG DOCTYPE: `Garment Master Audit Log` (Naming series: `G-AUDIT-.YYYY.-.#####`)
Configure the DocType so that NO role (not even System Manager via UI) can Create, Edit, or Delete records manually (`in_create = 1`, read-only fields, created strictly via backend code with `ignore_permissions=True`):
Fields:
- `timestamp` (Datetime, default Now, Indexed)
- `user` (Link to User, Indexed)
- `user_full_name` (Data)
- `user_roles` (Small Text)
- `ip_address` (Data)
- `action_type` (Select: CREATE / UPDATE / DELETE / SUBMIT / CANCEL / UNAUTHORIZED_ATTEMPT)
- `source_channel` (Select: Master Grid Inline Edit / Standard Form UI / Excel Upload Sync / API)
- `excel_sync_log_ref` (Link to `Garment Excel Sync Log`, populated if `source_channel == 'Excel Upload Sync'`)
- `reference_doctype` (Data, e.g., `Sales Order`, `Sales Order Item`, `Fabric Master`, `Vessel Booking Request`, `Sales Invoice`)
- `reference_docname` (Data, Indexed)
- `row_identifier` (Data, e.g., `Style: CBMEC3YACA | Bulk#: 1344702 | Season: SP25`, Indexed)
- `fieldname` (Data, Indexed, e.g., `custom_fabric_eta`, `custom_supplier_pi_no`, `qty`, `rate`)
- `field_label` (Data)
- `old_value` (Text)
- `new_value` (Text)

4. AUTOMATIC CRUD HOOKS (`utils/audit_logger.py` & `hooks.py`):
- Enable `track_changes = 1` on `Fabric Master`, `Vessel Booking Request`, and `Garment Excel Sync Log`.
- Hook into `doc_events` (`before_save`, `on_update`, `on_trash`, `on_submit`, `on_cancel`) for `Sales Order`, `Fabric Master`, `Vessel Booking Request`, and `Sales Invoice`:
  * Compare `doc.get_doc_before_save()` against current `doc` (including all child table rows: `items`, `custom_weekly_cutoffs`, `custom_hologram_items`).
  * For every added child row, log `action_type = "CREATE"`.
  * For every removed child row, log `action_type = "DELETE"` with a JSON snapshot of the deleted row in `old_value`.
  * For every modified field on parent or child rows, log `action_type = "UPDATE"` with exact `old_value` and `new_value`.
  * Automatically detect `source_channel` via `frappe.flags.source_channel` (set `"Master Grid Inline Edit"` inside `update_master_sheet_cell()`, set `"Excel Upload Sync"` and `frappe.flags.excel_sync_log_ref` inside `excel_upserter.py`, otherwise default to `"Standard Form UI"`).
  * Capture `frappe.local.request_ip` for `ip_address`.

5. "CELL HISTORY" POPUP IN THE MASTER SHEET GRID & AUDIT REPORT:
- In `garment_master_sheet.js`, add a context action / button "View Cell History". When a user clicks a cell (e.g., `Fabric ETA` on Row 23) and opens Cell History, call `@frappe.whitelist() def get_cell_audit_history(so_item_name, fieldname)` and display a clean timeline modal showing:
  `Date/Time | User | Source (UI vs Excel File) | Old Value -> New Value`.
- Create a Script Report `Garment System Audit Trail` filterable by `Date Range`, `User`, `Action Type (CREATE/UPDATE/DELETE)`, `Source Channel (UI vs Excel)`, `Style / Bulk#`, and `Field Name`.

6. AUTOMATED TEST CASE (`test_audit_and_permissions.py`):
Write a `FrappeTestCase` verifying:
1) Editing a `Sales Order Item` via `update_master_sheet_cell()` creates a `Garment Master Audit Log` entry with `source_channel = "Master Grid Inline Edit"`, capturing exact `old_value` and `new_value`.
2) Updating a row via `Garment Excel Sync Log` creates an audit entry linked to `excel_sync_log_ref` with `source_channel = "Excel Upload Sync"`.
3) Deleting a child row from `Sales Order` logs `action_type = "DELETE"` with the deleted style/quantity snapshot.
4) A user with only the `Factory Merchandiser` role is blocked (`frappe.PermissionError`) from updating another merchandiser's row or changing the FOB `rate`.