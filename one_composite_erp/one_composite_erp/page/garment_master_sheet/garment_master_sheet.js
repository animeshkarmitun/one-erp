frappe.pages['garment-master-sheet'].on_page_load = function(wrapper) {
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __('Garment Merchandising Master Sheet'),
        single_column: true
    });

    let current_data = [];
    let displayed_data = [];
    let sort_field = null;
    let sort_direction = 'asc';
    let filter_attention_only = false;
    let column_filters = {};

    // Load custom CSS
    frappe.require('/assets/one_composite_erp/css/garment_master_sheet.css');

    // 1. PAGE HEADER & ACTION TOOLBAR
    page.set_title(__('Garment Merchandising Master Sheet'));

    // Primary: Sync / Import Excel
    page.set_primary_action(__('Sync / Import Excel (.xlsx)'), function() {
        show_sync_modal();
    }, 'upload');

    // Secondary: Export Working Excel
    page.add_button(__('Export Working Excel (.xlsx)'), function() {
        let filters = get_active_filters();
        const query = encodeURIComponent(JSON.stringify(filters));
        const url = `/api/method/one_composite_erp.one_composite_erp.page.garment_master_sheet.garment_master_sheet.export_master_sheet_excel?filters=${query}`;
        window.open(url);
    });

    // Secondary: Audit Trail
    page.add_button(__('Audit Trail'), function() {
        frappe.set_route('query-report', 'Garment System Audit Trail');
    });

    // Refresh Icon Button
    page.add_inner_button(__('Refresh'), function() {
        load_data();
    }, 'refresh');

    // Reset Filters Icon Button
    page.add_inner_button(__('Reset Filters'), function() {
        reset_all_filters();
    });

    // 2. DOM STRUCTURE (KPI strip, filter bar, dual scrollbar, table)
    let $wrapper = $(`
        <div class="gms-wrapper">
            <!-- 6-Card KPI Strip -->
            <div class="gms-kpi-grid">
                <div class="gms-kpi-card accent-slate">
                    <div class="gms-kpi-label"><span>Total Lines</span><i class="fa fa-list text-muted"></i></div>
                    <div class="gms-kpi-value" id="kpi-lines">0</div>
                </div>
                <div class="gms-kpi-card accent-blue">
                    <div class="gms-kpi-label"><span>Total Confirmed</span><i class="fa fa-check-circle text-primary"></i></div>
                    <div class="gms-kpi-value" id="kpi-confirmed">0 <span class="gms-kpi-unit">pcs</span></div>
                </div>
                <div class="gms-kpi-card accent-green">
                    <div class="gms-kpi-label"><span>Total Shipped</span><i class="fa fa-truck text-success"></i></div>
                    <div class="gms-kpi-value" id="kpi-shipped">0 <span class="gms-kpi-unit">pcs</span></div>
                </div>
                <div class="gms-kpi-card accent-amber">
                    <div class="gms-kpi-label"><span>Total Balance</span><i class="fa fa-clock-o text-warning"></i></div>
                    <div class="gms-kpi-value" id="kpi-balance">0 <span class="gms-kpi-unit">pcs</span></div>
                </div>
                <div class="gms-kpi-card accent-teal">
                    <div class="gms-kpi-label"><span>Local Fabric (ONE)</span><span class="badge gms-kpi-pct--ok" id="kpi-local-pct">0%</span></div>
                    <div class="gms-kpi-value" id="kpi-local">0</div>
                </div>
                <div class="gms-kpi-card accent-indigo">
                    <div class="gms-kpi-label"><span>Import Fabric</span><span class="badge gms-kpi-pct--info" id="kpi-import-pct">0%</span></div>
                    <div class="gms-kpi-value" id="kpi-import">0</div>
                </div>
            </div>

            <!-- Comprehensive Filter Bar -->
            <div class="gms-filter-toolbar">
                <div style="flex: 1; min-width: 240px; max-width: 340px;">
                    <div class="input-group input-group-sm">
                        <span class="input-group-addon"><i class="fa fa-search text-muted"></i></span>
                        <input type="search" id="quick-search" class="form-control" placeholder="Quick search Style, Bulk#, PO, Cust, PI#...">
                    </div>
                </div>

                <div id="filter-season-wrap" style="width: 110px;"></div>
                <div id="filter-factory-wrap" style="width: 130px;"></div>
                <div id="filter-account-wrap" style="width: 120px;"></div>
                <div id="filter-mrcd-wrap" style="width: 130px;"></div>
                <div id="filter-custgroup-wrap" style="width: 130px;"></div>
                <div id="filter-mill-wrap" style="width: 110px;"></div>
                <div id="filter-class-wrap" style="width: 115px;"></div>

                <button type="button" id="toggle-attention-btn" class="btn btn-sm btn-outline-danger" style="border-radius: 999px; font-weight: 600; padding: 4px 14px; margin-left: auto;">
                    ⚠️ Needs Attention (<span id="attention-count">0</span>)
                </button>
            </div>

            <!-- Top Horizontal Scrollbar (Synchronized) -->
            <div class="gms-top-scroll-wrapper" id="top-scroll">
                <div class="gms-top-scroll-spacer" id="top-scroll-spacer"></div>
            </div>

            <!-- Dedicated Viewport Container -->
            <div class="gms-viewport" id="table-viewport">
                <table class="table gms-table" id="master-grid-table">
                    <thead>
                        <tr>
                            <th class="pinned-1 sortable" data-sort="idx"># <span class="sort-icon"></span></th>
                            <th class="pinned-2 sortable" data-sort="bulk_no">Bulk # <span class="sort-icon"></span></th>
                            <th class="pinned-3 sortable" data-sort="hbi_po">HBI_PO <span class="sort-icon"></span></th>
                            <th class="pinned-4 sortable" data-sort="style_5digit">5-Digit Style <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="order_classification">Class <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="season">Season <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="factory_unit">Factory <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="account_holder">Account <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="customer_group">Cust Group <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="customer">Customer <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="product_type_4digit">Product Type <span class="sort-icon"></span></th>
                            <th class="sortable text-right" data-sort="confirmed_qty">Confirmed Qty <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="ex_fty_date">EX-FTY <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="fabric_mill">Mill <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="source_type">Source <span class="sort-icon"></span></th>
                            <th>Fabric #1</th>
                            <th>Fabric #2</th>
                            <th>Fabric #3</th>
                            <th class="sortable" data-sort="supplier_pi_no">PI # <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="fabric_etd">Fabric ETD <span class="sort-icon"></span></th>
                            <th class="sortable" data-sort="fabric_eta">Fabric ETA <span class="sort-icon"></span></th>
                            <th>Embellishment</th>
                            <th>Art Code</th>
                            <th class="sortable text-right" data-sort="rate">Rate ($) <span class="sort-icon"></span></th>
                            <th>Scale</th>
                            <th class="sortable" data-sort="factory_merchandiser">Merchandiser <span class="sort-icon"></span></th>
                            <th class="sortable text-right" data-sort="shipped_qty">Shipped <span class="sort-icon"></span></th>
                            <th class="sortable text-right" data-sort="balance_qty">Balance <span class="sort-icon"></span></th>
                        </tr>
                        <!-- Excel AutoFilter Row -->
                        <tr class="column-filter-row">
                            <th class="pinned-1"></th>
                            <th class="pinned-2"><input type="text" data-col="bulk_no" placeholder="Filter..."></th>
                            <th class="pinned-3"><input type="text" data-col="hbi_po" placeholder="Filter..."></th>
                            <th class="pinned-4"><input type="text" data-col="style_5digit" placeholder="Filter..."></th>
                            <th><input type="text" data-col="order_classification" placeholder="BUYER/SUB"></th>
                            <th><input type="text" data-col="season" placeholder="Season..."></th>
                            <th><input type="text" data-col="factory_unit" placeholder="Unit..."></th>
                            <th><input type="text" data-col="account_holder" placeholder="Account..."></th>
                            <th><input type="text" data-col="customer_group" placeholder="Group..."></th>
                            <th><input type="text" data-col="customer" placeholder="Customer..."></th>
                            <th><input type="text" data-col="product_type_4digit" placeholder="Type..."></th>
                            <th></th>
                            <th><input type="text" data-col="ex_fty_date" placeholder="Date..."></th>
                            <th><input type="text" data-col="fabric_mill" placeholder="Mill..."></th>
                            <th><input type="text" data-col="source_type" placeholder="Source..."></th>
                            <th><input type="text" data-col="fabric_1" placeholder="Fabric..."></th>
                            <th></th>
                            <th></th>
                            <th><input type="text" data-col="supplier_pi_no" placeholder="PI#..."></th>
                            <th></th>
                            <th><input type="text" data-col="fabric_eta" placeholder="ETA..."></th>
                            <th></th>
                            <th></th>
                            <th></th>
                            <th></th>
                            <th><input type="text" data-col="factory_merchandiser" placeholder="Mrcd..."></th>
                            <th></th>
                            <th></th>
                        </tr>
                    </thead>
                    <tbody id="master-grid-tbody">
                        <tr><td colspan="28" style="text-align: center; padding: 40px; color: #64748b;"><i class="fa fa-spinner fa-spin"></i> Loading merchandising orders...</td></tr>
                    </tbody>
                </table>
            </div>
        </div>
    `).appendTo(page.main);

    // Setup filter dropdown fields
    let season_ctrl = frappe.ui.form.make_control({
        df: { fieldname: 'season', fieldtype: 'Select', options: '\nSP25\nSP27', placeholder: 'Season', change: () => load_data() },
        parent: $wrapper.find('#filter-season-wrap'),
        render_input: true
    });

    let factory_ctrl = frappe.ui.form.make_control({
        df: { fieldname: 'factory_unit', fieldtype: 'Select', options: '\nONE - Unit 1\nONE - Unit 2\nUnit 1+2', placeholder: 'Factory Unit', change: () => load_data() },
        parent: $wrapper.find('#filter-factory-wrap'),
        render_input: true
    });

    let account_ctrl = frappe.ui.form.make_control({
        df: { fieldname: 'account_holder', fieldtype: 'Select', options: '\nDipok\nMunir', placeholder: 'Account', change: () => load_data() },
        parent: $wrapper.find('#filter-account-wrap'),
        render_input: true
    });

	// Suppresses the change-triggered load while we apply the auto-default filter on first load.
	let suppress_initial_mrcd = false;
	let mrcd_ctrl = frappe.ui.form.make_control({
		df: { fieldname: 'factory_merchandiser', fieldtype: 'Select', options: '\nMr. Razzak\nMr. Mamun\nMr. Rab/Minul\nMr. Arif', placeholder: 'Merchandiser', change: () => { if (suppress_initial_mrcd) return; load_data(); } },
		parent: $wrapper.find('#filter-mrcd-wrap'),
		render_input: true
	});

    let custgroup_ctrl = frappe.ui.form.make_control({
        df: { fieldname: 'customer_group', fieldtype: 'Select', options: '\nKA/GFS\nKA/MidTier\nCOSTCO\nUnrivaled Teamwear', placeholder: 'Cust Group', change: () => load_data() },
        parent: $wrapper.find('#filter-custgroup-wrap'),
        render_input: true
    });

    let mill_ctrl = frappe.ui.form.make_control({
        df: { fieldname: 'fabric_mill', fieldtype: 'Select', options: '\nONE\nUDT\nFAFA\nMarbtex\nKctex', placeholder: 'Fabric Mill', change: () => load_data() },
        parent: $wrapper.find('#filter-mill-wrap'),
        render_input: true
    });

    let order_class_ctrl = frappe.ui.form.make_control({
        df: { fieldname: 'order_classification', fieldtype: 'Select', options: '\nBUYER\nSUB', placeholder: 'Order Class', change: () => load_data() },
        parent: $wrapper.find('#filter-class-wrap'),
        render_input: true
    });

    // Synchronize Dual Scrollbars
    let $topScroll = $wrapper.find('#top-scroll');
    let $viewport = $wrapper.find('#table-viewport');
    let isSyncingTop = false;
    let isSyncingBottom = false;

    $topScroll.on('scroll', function() {
        if (isSyncingBottom) return;
        isSyncingTop = true;
        $viewport.scrollLeft($(this).scrollLeft());
        isSyncingTop = false;
    });

    $viewport.on('scroll', function() {
        if (isSyncingTop) return;
        isSyncingBottom = true;
        $topScroll.scrollLeft($(this).scrollLeft());
        isSyncingBottom = false;
    });

    // Quick Search (Debounced <50ms)
    let searchTimeout = null;
    $wrapper.find('#quick-search').on('input', function() {
        clearTimeout(searchTimeout);
        let query = $(this).val().toLowerCase().trim();
        searchTimeout = setTimeout(function() {
            apply_client_filters(query);
        }, 40);
    });

    // Alert Toggle Chip
    $wrapper.find('#toggle-attention-btn').on('click', function() {
        filter_attention_only = !filter_attention_only;
        $(this).toggleClass('active btn-danger btn-outline-danger');
        apply_client_filters($('#quick-search').val().toLowerCase().trim());
    });

    // Column Filters (Excel AutoFilter row)
    $wrapper.find('.column-filter-row input').on('input', function() {
        let col = $(this).data('col');
        let val = $(this).val().toLowerCase().trim();
        if (val) {
            column_filters[col] = val;
        } else {
            delete column_filters[col];
        }
        apply_client_filters($('#quick-search').val().toLowerCase().trim());
    });

    // Sorting Headers
    $wrapper.find('th.sortable').on('click', function() {
        let field = $(this).data('sort');
        if (!field) return;

        if (sort_field === field) {
            sort_direction = sort_direction === 'asc' ? 'desc' : 'asc';
        } else {
            sort_field = field;
            sort_direction = 'asc';
        }

        update_sort_icons();
        sort_and_render();
    });

    function update_sort_icons() {
        $wrapper.find('th.sortable').each(function() {
            let field = $(this).data('sort');
            let $icon = $(this).find('.sort-icon');
            if (field === sort_field) {
                $icon.html(sort_direction === 'asc' ? ' ▲' : ' ▼');
            } else {
                $icon.html('');
            }
        });
    }

    function sort_and_render() {
        if (sort_field) {
            displayed_data.sort(function(a, b) {
                let vA = a[sort_field];
                let vB = b[sort_field];

                // Numeric sort
                if (['idx', 'confirmed_qty', 'rate', 'shipped_qty', 'balance_qty'].includes(sort_field)) {
                    vA = flt(vA);
                    vB = flt(vB);
                    return sort_direction === 'asc' ? vA - vB : vB - vA;
                }

                // Date sort
                if (['ex_fty_date', 'fabric_etd', 'fabric_eta'].includes(sort_field)) {
                    let dA = vA ? new Date(vA).getTime() : 0;
                    let dB = vB ? new Date(vB).getTime() : 0;
                    return sort_direction === 'asc' ? dA - dB : dB - dA;
                }

                // String sort
                vA = (vA || '').toString().toLowerCase();
                vB = (vB || '').toString().toLowerCase();
                return sort_direction === 'asc' ? vA.localeCompare(vB) : vB.localeCompare(vA);
            });
        }
        render_table_rows(displayed_data);
    }

    function get_active_filters() {
        return {
            season: season_ctrl.get_value(),
            factory_unit: factory_ctrl.get_value(),
            account_holder: account_ctrl.get_value(),
            factory_merchandiser: mrcd_ctrl.get_value(),
            customer_group: custgroup_ctrl.get_value(),
            fabric_mill: mill_ctrl.get_value(),
            order_classification: order_class_ctrl.get_value()
        };
    }

    function reset_all_filters() {
        season_ctrl.set_value('');
        factory_ctrl.set_value('');
        account_ctrl.set_value('');
        mrcd_ctrl.set_value('');
        custgroup_ctrl.set_value('');
        mill_ctrl.set_value('');
        order_class_ctrl.set_value('');
        $('#quick-search').val('');
        column_filters = {};
        filter_attention_only = false;
        $('#toggle-attention-btn').removeClass('active btn-danger').addClass('btn-outline-danger');
        $wrapper.find('.column-filter-row input').val('');
        load_data();
    }

    function load_data() {
        let filters = get_active_filters();
        frappe.call({
            method: 'one_composite_erp.one_composite_erp.page.garment_master_sheet.garment_master_sheet.get_master_sheet_data',
            args: { filters: filters },
            callback: function(r) {
                if (r.message) {
                    current_data = r.message.data || [];
                    render_kpis(r.message.summary || {});
                    apply_client_filters($('#quick-search').val().toLowerCase().trim());
                }
            }
        });
    }

    function render_kpis(s) {
        $('#kpi-lines').text(s.total_lines || current_data.length);
        $('#kpi-confirmed').html(`${format_num(s.total_confirmed_qty || 0)} <span style="font-size: 13px; font-weight: 500; color: #64748b;">pcs</span>`);
        $('#kpi-shipped').html(`${format_num(s.total_shipped_qty || 0)} <span style="font-size: 13px; font-weight: 500; color: #64748b;">pcs</span>`);
        $('#kpi-balance').html(`${format_num(s.total_balance_qty || 0)} <span style="font-size: 13px; font-weight: 500; color: #64748b;">pcs</span>`);
        $('#kpi-local').text(format_num(s.total_local_qty || 0));
        $('#kpi-import').text(format_num(s.total_import_qty || 0));

        let total = (flt(s.total_local_qty) + flt(s.total_import_qty)) || 1;
        let localPct = Math.round((flt(s.total_local_qty) / total) * 100);
        let importPct = 100 - localPct;
        $('#kpi-local-pct').text(`${localPct}%`);
        $('#kpi-import-pct').text(`${importPct}%`);

        let attentionCount = current_data.filter(r => r.is_warning).length;
        $('#attention-count').text(attentionCount);
    }

    function apply_client_filters(searchQuery) {
        displayed_data = current_data.filter((row, idx) => {
            row.idx = idx + 1;

            // Attention filter
            if (filter_attention_only && !row.is_warning) {
                return false;
            }

            // Quick search (across all fields)
            if (searchQuery) {
                let rowStr = [
                    row.season, row.factory_unit, row.account_holder, row.customer_group,
                    row.customer, row.bulk_no, row.hbi_po, row.product_type_4digit,
                    row.style_5digit, row.order_classification, row.item_code, row.fabric_mill, row.supplier_pi_no,
                    row.fabric_1, row.factory_merchandiser
                ].join(' ').toLowerCase();

                if (!rowStr.includes(searchQuery)) return false;
            }

            // Column filters
            for (let [col, val] of Object.entries(column_filters)) {
                let cellVal = (row[col] || '').toString().toLowerCase();
                if (!cellVal.includes(val)) return false;
            }

            return true;
        });

        // Button feedback: describe exactly what the attention toggle is doing.
        const attentionCount = current_data.filter(r => r.is_warning).length;
        const hiddenCount = current_data.length - displayed_data.length;
        $('#toggle-attention-btn').html(filter_attention_only
            ? `👁 Showing ${displayed_data.length} Attention Rows — ${hiddenCount} OK Rows Hidden`
            : `⚠️ Needs Attention (<span id="attention-count">${attentionCount}</span>)`);

        sort_and_render();
    }

    function render_table_rows(rows) {
        let $tbody = $('#master-grid-tbody').empty();
        if (!rows.length) {
            $tbody.html('<tr><td colspan="28" style="text-align: center; padding: 40px; color: #64748b;">No active garment merchandising order lines match criteria.</td></tr>');
            return;
        }

        rows.forEach((row) => {
            let row_class = row.is_warning ? 'row-warning' : '';
            let warning_tooltip = row.is_warning ? `title="${frappe.utils.escape_html(row.warning_reason)}"` : '';

            let po_display = row.hbi_po
                ? frappe.utils.escape_html(row.hbi_po)
                : `<span class="badge-po-missing">PO Missing</span>`;

            let eta_display = row.fabric_eta || '';
            if (row.is_warning && row.warning_reason && row.warning_reason.includes('ETA')) {
                eta_display = `<span class="badge-warning-eta">${row.fabric_eta}</span>`;
            }

            let $tr = $(`
                <tr data-so-item="${row.so_item_name}" class="${row_class}" ${warning_tooltip}>
                    <td class="pinned-1" style="font-weight: 600;">${row.idx}</td>
                    <td class="pinned-2">${row.bulk_no || ''}</td>
                    <td class="pinned-3 gms-cell-editable" data-field="custom_hbi_po_no" data-label="HBI PO">
                        ${po_display}
                        <span class="cell-actions"><span class="cell-edit-btn" title="Edit">✎</span><span class="cell-hist-btn" title="View History">🕒</span></span>
                    </td>
                    <td class="pinned-4" style="font-weight: 600;">${row.style_5digit || ''}</td>
                    <td><span style="display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;letter-spacing:0.02em;${(row.order_classification || 'BUYER').toUpperCase() === 'SUB' ? 'background:#fef3c7;color:#92400e;' : 'background:#e0e7ff;color:#3730a3;'}">${frappe.utils.escape_html((row.order_classification || 'BUYER').toUpperCase())}</span></td>
                    <td>${row.season || ''}</td>
                    <td>${row.factory_unit || ''}</td>
                    <td>${row.account_holder || ''}</td>
                    <td>${row.customer_group || ''}</td>
                    <td>${row.customer || ''}</td>
                    <td>${row.product_type_4digit || ''}</td>
                    <td class="tabular-num" style="font-weight: 600;">${format_num(row.confirmed_qty)}</td>
                    <td class="gms-cell-editable" data-field="custom_ex_fty_date" data-label="EX-FTY">
                        <span>${row.ex_fty_date || ''}</span>
                        <span class="cell-actions"><span class="cell-edit-btn" title="Edit">✎</span><span class="cell-hist-btn" title="View History">🕒</span></span>
                    </td>
                    <td>${row.fabric_mill || ''}</td>
                    <td><span class="badge ${row.source_type === 'Local' ? 'badge-success' : 'badge-info'}">${row.source_type || ''}</span></td>
                    <td>${row.fabric_1 || ''}</td>
                    <td>${row.fabric_2 || ''}</td>
                    <td>${row.fabric_3 || ''}</td>
                    <td class="gms-cell-editable" data-field="custom_supplier_pi_no" data-label="Supplier PI#">
                        <span>${row.supplier_pi_no || ''}</span>
                        <span class="cell-actions"><span class="cell-edit-btn" title="Edit">✎</span><span class="cell-hist-btn" title="View History">🕒</span></span>
                    </td>
                    <td class="gms-cell-editable" data-field="custom_fabric_etd" data-label="Fabric ETD">
                        <span>${row.fabric_etd || ''}</span>
                        <span class="cell-actions"><span class="cell-edit-btn" title="Edit">✎</span><span class="cell-hist-btn" title="View History">🕒</span></span>
                    </td>
                    <td class="gms-cell-editable" data-field="custom_fabric_eta" data-label="Fabric ETA">
                        <span>${eta_display}</span>
                        <span class="cell-actions"><span class="cell-edit-btn" title="Edit">✎</span><span class="cell-hist-btn" title="View History">🕒</span></span>
                    </td>
                    <td>${row.embellishment || ''}</td>
                    <td>${row.art_code || ''}</td>
                    <td class="gms-cell-editable tabular-num" data-field="rate" data-label="FOB Rate">
                        <span>$${flt(row.rate).toFixed(2)}</span>
                        <span class="cell-actions"><span class="cell-edit-btn" title="Edit">✎</span><span class="cell-hist-btn" title="View History">🕒</span></span>
                    </td>
                    <td>${row.scale || ''}</td>
                    <td>${row.factory_merchandiser || ''}</td>
                    <td class="tabular-num">${format_num(row.shipped_qty)}</td>
                    <td class="tabular-num row-balance-qty" style="font-weight: 700; color: #166534;">${format_num(row.balance_qty)}</td>
                </tr>
            `);

            $tbody.append($tr);
        });

        // Sync top horizontal scrollbar spacer width with actual table width
        setTimeout(function() {
            let tableWidth = $('#master-grid-table')[0].scrollWidth;
            $('#top-scroll-spacer').width(tableWidth);
        }, 50);

        // Attach editable cell UX
        attach_cell_events($tbody);
    }

    function attach_cell_events($tbody) {
        // Cell history clock click
        $tbody.find('.cell-hist-btn').on('click', function(e) {
            e.stopPropagation();
            let $cell = $(this).closest('.gms-cell-editable');
            let fieldname = $cell.data('field');
            let fieldlabel = $cell.data('label') || fieldname;
            let so_item_name = $cell.closest('tr').data('so-item');
            show_cell_history(so_item_name, fieldname, fieldlabel);
        });

        // Cell inline editing click
        $tbody.find('.gms-cell-editable').on('click', function(e) {
            if ($(e.target).hasClass('cell-hist-btn')) return;
            let $cell = $(this);
            if ($cell.find('input').length) return;

            let fieldname = $cell.data('field');
            let so_item_name = $cell.closest('tr').data('so-item');
            let current_val = $cell.clone().children().remove().end().text().trim();
            if (current_val.includes('PO Missing')) current_val = '';
            if (current_val.startsWith('$')) current_val = current_val.replace('$', '');

            let input_type = 'text';
            if (fieldname.includes('date')) input_type = 'date';
            else if (fieldname === 'rate') input_type = 'number';

            let $input = $(`<input type="${input_type}" class="form-control form-control-sm" style="width: 100%; min-width: 90px; font-size: 12px; height: 26px; padding: 2px 6px;" value="${current_val}">`);
            let $actions = $cell.find('.cell-actions').detach();
            $cell.empty().append($input);
            $input.focus();

            let isSaved = false;

            function commit_change(moveToNext = false) {
                if (isSaved) return;
                isSaved = true;
                let new_val = $input.val();

                frappe.call({
                    method: 'one_composite_erp.one_composite_erp.page.garment_master_sheet.garment_master_sheet.update_master_sheet_cell',
                    args: {
                        so_item_name: so_item_name,
                        fieldname: fieldname,
                        value: new_val
                    },
                    callback: function(r) {
                        if (r.message && r.message.status === 'success') {
                            $cell.empty().text(new_val || (fieldname === 'custom_hbi_po_no' ? 'PO Missing' : ''));
                            if (fieldname === 'rate') $cell.text(`$${flt(new_val).toFixed(2)}`);
                            $cell.append($actions);

                            // 800ms light green flash
                            $cell.addClass('cell-saved-flash');
                            setTimeout(() => $cell.removeClass('cell-saved-flash'), 800);

                            // Update balance and header totals
                            let $tr = $cell.closest('tr');
                            $tr.find('.row-balance-qty').text(format_num(r.message.balance_qty));
                            $('#kpi-confirmed').html(`${format_num(r.message.total_confirmed_qty)} <span style="font-size: 13px; font-weight: 500; color: #64748b;">pcs</span>`);
                            $('#kpi-shipped').html(`${format_num(r.message.total_shipped_qty)} <span style="font-size: 13px; font-weight: 500; color: #64748b;">pcs</span>`);
                            $('#kpi-balance').html(`${format_num(r.message.total_balance_qty)} <span style="font-size: 13px; font-weight: 500; color: #64748b;">pcs</span>`);

                            if (moveToNext) {
                                let $nextCell = $cell.nextAll('.gms-cell-editable').first();
                                if (!$nextCell.length) {
                                    $nextCell = $cell.closest('tr').next('tr').find('.gms-cell-editable').first();
                                }
                                if ($nextCell.length) $nextCell.click();
                            }
                        }
                    },
                    error: function() {
                        $cell.empty().text(current_val).append($actions);
                    }
                });
            }

            $input.on('blur', function() {
                commit_change(false);
            });

            $input.on('keydown', function(e) {
                if (e.which === 13 || e.which === 9) { // Enter or Tab
                    e.preventDefault();
                    commit_change(true);
                } else if (e.which === 27) { // Escape
                    e.preventDefault();
                    isSaved = true;
                    $cell.empty().text(current_val).append($actions);
                }
            });
        });
    }

    function show_cell_history(so_item_name, fieldname, label) {
        frappe.call({
            method: 'one_composite_erp.one_composite_erp.page.garment_master_sheet.garment_master_sheet.get_cell_audit_history',
            args: {
                so_item_name: so_item_name,
                fieldname: fieldname
            },
            freeze: true,
            freeze_message: __('Fetching Cell History...'),
            callback: function(r) {
                let logs = r.message || [];
                let content = '';

                if (!logs.length) {
                    content = `<div style="text-align: center; padding: 25px; color: #64748b;">No previous change history recorded for this field.</div>`;
                } else {
                    let rows = logs.map(l => {
                        let dateStr = frappe.datetime.str_to_user(l.timestamp);
                        let sourceBadge = l.source_channel === 'Excel Upload Sync'
                            ? `<span class="badge badge-warning">Excel Sync (${l.excel_sync_log_ref || ''})</span>`
                            : `<span class="badge badge-info">${l.source_channel}</span>`;

                        return `
                            <tr>
                                <td style="font-size: 11px; white-space: nowrap;">${dateStr}</td>
                                <td style="font-size: 12px; font-weight: 600;">${frappe.utils.escape_html(l.user_full_name || l.user)}</td>
                                <td>${sourceBadge}</td>
                                <td style="font-size: 12px; color: #dc2626; text-decoration: line-through;">${frappe.utils.escape_html(l.old_value || '—')}</td>
                                <td style="font-size: 12px; color: #16a34a; font-weight: 600;">${frappe.utils.escape_html(l.new_value || '—')}</td>
                            </tr>
                        `;
                    }).join('');

                    content = `
                        <div class="table-responsive" style="max-height: 380px;">
                            <table class="table table-bordered table-sm" style="font-size: 12px; margin-bottom: 0;">
                                <thead style="background: #f1f5f9;">
                                    <tr>
                                        <th>Date/Time</th>
                                        <th>User</th>
                                        <th>Source Channel</th>
                                        <th>Old Value</th>
                                        <th>New Value</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${rows}
                                </tbody>
                            </table>
                        </div>
                    `;
                }

                let d = new frappe.ui.Dialog({
                    title: `Audit History: ${label} (Row: ${so_item_name})`,
                    fields: [
                        { fieldtype: 'HTML', fieldname: 'history_html', options: content }
                    ],
                    primary_action_label: __('Close'),
                    primary_action: () => d.hide()
                });
                d.show();
            }
        });
    }

    function show_sync_modal() {
        let d = new frappe.ui.Dialog({
            title: __('Sync from Excel — Drag & Drop Workbook'),
            fields: [
                {
                    fieldname: 'template_type',
                    label: __('Template Type'),
                    fieldtype: 'Select',
                    options: 'Auto-Detect\nMerchandising Master Sheet (KA)\nFabric Library (KNT list)\nWeekly Shipment Plan\nYusen Vessel Booking\nCommercial Invoice & Packing List',
                    default: 'Auto-Detect'
                },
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
                            template_type: vals.template_type,
                            sync_mode: vals.sync_mode
                        }
                    },
                    freeze: true,
                    freeze_message: __('Creating Sync Log...'),
                    callback: function(r) {
                        if (r.message) {
                            let docname = r.message.name;
                            frappe.call({
                                method: 'one_composite_erp.one_composite_erp.doctype.garment_excel_sync_log.garment_excel_sync_log.process_sync',
                                args: { docname: docname },
                                freeze: true,
                                freeze_message: __('Processing Excel Sync...'),
                                callback: function(res) {
                                    frappe.set_route('Form', 'Garment Excel Sync Log', docname);
                                }
                            });
                        }
                    }
                });
            }
        });
        d.show();
    }

    function format_num(val) {
        return Math.round(flt(val)).toLocaleString('en-US');
    }

	// First load: Factory Merchandisers land on their own rows automatically.
	function initial_load() {
		if (!frappe.user.has_role("Factory Merchandiser")) {
			load_data();
			return;
		}
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.garment_master_sheet.garment_master_sheet.get_my_merchandiser_default',
			callback: function(r) {
				let val = (r.message || "").trim();
				if (val) {
					suppress_initial_mrcd = true;
					mrcd_ctrl.set_value(val);
					suppress_initial_mrcd = false;
				}
				load_data();
			}
		});
	}

	initial_load();
};
