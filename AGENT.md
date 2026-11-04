# AGENT.md — Autonomous Coding Agent Constitution (`one_composite_erp`)

## 1. Project Identity & Mission
- App Name: `one_composite_erp`
- Client: One Composite Mills Ltd. (One Group), Bangladesh (100% export-oriented knit composite garment manufacturer)
- Target Stack: Frappe Framework v15 & ERPNext v15 (Python 3.11+, MariaDB 10.6+, Redis, Node.js 18+, ES6 JavaScript, Frappe UI)
- Primary Objective: Encapsulate One Composite Mills Ltd.'s 5 core Excel workflows into ERPNext v15 without breaking core accounting or stock ledgers:
  1. `KNT list` (385+ Fabric Master library with GSM, composition, old/new replacement codes, and mill-specific finish diameters).
  2. `Master sheet-SP25 (KA)` (177+ Merchandising order lines, raw material PI/ETD/ETA tracking, and rolling weekly cutoff allocations).
  3. `WEEKLY SHIPMENT SP 27` (Macro weekly Friday Ex-Factory shipment planning by Factory Unit, Merchandiser, Local vs. Import fabric, and Garment Dye `G/DYE` styles).
  4. `YL_2_UTW_SP-27_Vessel Booking` (Yusen Logistics Turnkey Vendor Booking Form with Carton, Weight, Inch-to-CBM calculations, and "PO Missing" alerts).
  5. `ONE022026_UTW INV+PL` & `Export - 2015` (US Customs Commercial Invoice, ASN-level Packing Manifest, Collegiate Hologram `HTML1` customs valuation/reduction math, and Monthly Export Realization / Short-Excess Statement).

## 2. Environment, Production Server & Bench Commands

### Live Production Deployment
- **Server IP**: `147.93.171.193`
- **SSH Credentials**: `root` / `475iJkMEhPWf0`
- **Web UI**: `http://147.93.171.193/login` (`Administrator` / `OneErpAdmin@2026`)
- **Docker Compose Path**: `/opt/frappe_docker/compose.one-erp.yaml`
- **Bench Site Name**: `frontend`
- **Remote Execution Helper (from workspace root)**: `python remote_exec.py "<command>"`

### Standard Bench Commands on Production
Always execute bench commands inside the `backend` Docker container:
- Migrate Schema & Fixtures:
  `python remote_exec.py "docker compose -f /opt/frappe_docker/compose.one-erp.yaml exec -T backend bench --site frontend migrate"`
- Clear Cache & Build Assets:
  `python remote_exec.py "docker compose -f /opt/frappe_docker/compose.one-erp.yaml exec -T backend bench --site frontend clear-cache && docker compose -f /opt/frappe_docker/compose.one-erp.yaml exec -T backend bench build --app one_composite_erp"`
- Run Single Test Module:
  `python remote_exec.py "docker compose -f /opt/frappe_docker/compose.one-erp.yaml exec -T backend bench --site frontend run-tests --module [module_path]"`
- Deploy Local Code:
  `python deploy_full_suite.py`

## 3. Strict Frappe / ERPNext Architectural Guardrails
1. NO RAW SQL FOR WRITES: Never use `frappe.db.sql` for INSERT, UPDATE, or DELETE operations. Always use `frappe.get_doc()`, `frappe.new_doc()`, `doc.save()`, `doc.submit()`, or `frappe.db.set_value()` so all ERPNext hooks, permissions, and stock/accounting ledgers remain intact.
2. READ QUERIES: Use `frappe.db.get_value`, `frappe.db.get_all`, or `frappe.qb` (Frappe Query Builder).
3. DO NOT DUPLICATE CORE DOCTYPES: Keep `Customer`, `Supplier`, `Item`, `BOM`, `Sales Order`, `Purchase Order`, `Packing Slip`, `Delivery Note`, and `Sales Invoice` as the transactional backbone. Extend them strictly via `custom_field.json` and `property_setter.json` fixtures registered in `hooks.py`.
4. HOOKS REGISTRATION (`hooks.py`):
   - Register all controller overrides under `doc_events` (`validate`, `before_save`, `on_submit`, `on_cancel`).
   - Register client script overrides under `doctype_js`.
   - Ensure `fixtures = [{"dt": "Custom Field", "filters": [["module", "=", "One Composite ERP"]]}]` is configured so `bench migrate` applies all custom fields automatically.

## 4. Target Directory Structure
one_composite_erp/
├── AGENT.md
├── hooks.py
├── fixtures/
│   ├── custom_field.json
│   └── property_setter.json
├── one_composite_erp/
│   ├── doctype/
│   │   ├── fabric_master/
│   │   ├── fabric_mill_diameter/
│   │   ├── garment_weekly_cutoff_allocation/
│   │   ├── vessel_booking_request/
│   │   ├── vessel_booking_item/
│   │   └── commercial_invoice_hologram_item/
│   ├── page/
│   │   └── garment_master_sheet/
│   ├── report/
│   │   ├── weekly_shipment_plan_summary/
│   │   └── daily_and_monthly_shipment_statement/
│   ├── overrides/
│   │   ├── sales_order.py
│   │   └── sales_invoice.py
│   └── utils/
│       ├── knt_list_importer.py
│       ├── yusen_booking_exporter.py
│       └── commercial_invoice_exporter.py
└── public/
    └── js/
        ├── sales_order.js
        └── sales_invoice.js

## 5. Non-Negotiable Domain Math & Business Logic Rules
Every calculation below must be enforced in Python `validate` hooks (using `frappe.utils.flt` and `math.ceil`) and mirrored in Client Scripts:

1. Order Balance & Fabric Source Classification (`Sales Order Item`):
   - `custom_balance_qty = flt(row.qty) - flt(row.custom_shipped_qty)`
   - `custom_fabric_source_type = "Local" if (row.custom_fabric_mill or "").strip().upper() == "ONE" else "Import"`

2. Carton Count & Gross Weight (`Vessel Booking Item` & `Sales Invoice Item`):
   - `cartons = math.ceil(flt(row.qty_units) / flt(row.pcs_per_ctn))` (if `pcs_per_ctn > 0`, else `0`)
   - `total_weight_kg = flt(cartons * flt(row.wt_per_ctn_kg), 2)`

3. Exact Inch-to-CBM Formula (from `UTW_Packing List` Row 22):
   - Standard carton dimensions are in inches (e.g., `27.0 x 15.0 x 16.0`).
   - Formula: `cbm = ((flt(ctn_length_in) * flt(ctn_width_in) * flt(ctn_height_in)) / 1728.0 / 35.32) * flt(cartons)`

4. US Customs Collegiate Hologram Valuation & Deduction (`Sales Invoice`):
   - Licensed teamwear shipments include Hologram items (e.g., `Part ID: HTML1`, default `$0.065/pc`).
   - `custom_subtotal_finished_goods_usd` = Sum of garment line amounts.
   - `custom_subtotal_holograms_usd` = Sum of `(hologram.qty_pieces * hologram.value_per_pc)`.
   - `custom_total_customs_declaration_usd = custom_subtotal_finished_goods_usd + custom_subtotal_holograms_usd`.
   - `custom_line_item_reduction_holograms_usd = -1.0 * custom_subtotal_holograms_usd`.
   - `custom_net_invoice_total_usd = custom_total_customs_declaration_usd + custom_line_item_reduction_holograms_usd` (must equal `custom_subtotal_finished_goods_usd`).

5. Monthly Export Realization & Short/Excess Math (`Daily and Monthly Shipment Statement`):
   - `inv_exp_amt_usd = flt(ttl_gross_amt_usd) - flt(less_lc_trade_discount_usd)`
   - `net_fob_amt_usd = flt(inv_exp_amt_usd) - flt(local_agent_comm_usd)`
   - `short_excess_qty = int(shipped_qty) - int(order_qty)`
   - `short_excess_value_usd = flt(short_excess_qty) * flt(unit_price_usd)`

## 6. Agent Execution & Verification Protocol
1. Inspect First: Check `hooks.py` and `fixtures/custom_field.json` before adding new fields to avoid duplicate fieldnames.
2. Implement: Write the DocType JSON, Python controller/override, and Client Script.
3. Migrate: Run `bench --site [sitename] migrate` to verify schema validity.
4. Verify via Automated Test: Write or update a `FrappeTestCase` test in `test_[doctype].py` verifying the exact sample numbers from One Composite's sheets.
