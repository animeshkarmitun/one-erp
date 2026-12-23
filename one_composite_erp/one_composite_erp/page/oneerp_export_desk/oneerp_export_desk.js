/* ======================================================================
 * Prompt 17 Gap 2: OneERP Export & Shipment Desk
 * /app/oneerp-export-desk  (Commercial Export Executive · Commercial GM)
 * Design system: oerp__ components (design.md §5/§6.10)
 * ====================================================================== */
frappe.pages['oneerp-export-desk'].on_page_load = function (wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('OneERP Export & Shipment Desk'),
		single_column: true,
	});

	page.add_button(__('New Vessel Booking'), function () {
		frappe.set_route('Form', 'Vessel Booking Request', 'new');
	});
	page.add_inner_button(__('Final Inspection (FR-7.1)'), function () {
		frappe.set_route('List', 'Final Shipment Inspection');
	}, 'dispatch');
	page.add_inner_button(__('New Dispatch Gate Pass'), function () {
		frappe.new_doc('Delivery Note');
	}, 'dispatch');
	page.add_inner_button(__('Stock Lot / Leftover Closeout'), function () {
		open_closeout_wizard();
	}, 'dispatch');
	page.add_inner_button(__('Refresh'), function () {
		load_data();
	}, 'refresh');

	var state = { bookings: [], ready: [], bQuery: '', bFilter: 'all', rQuery: '', companies: [], default_company: '', closeout_warehouses: {} };

	$(wrapper).find('.layout-main-section').append(`
		<div style="font-family: var(--oerp-font-family);">
			<div class="oerp__kpi-grid">
				<div class="oerp__kpi-card oerp__kpi-card--info">
					<div class="oerp__kpi-card__label">Open Bookings</div>
					<div class="oerp__kpi-card__value" id="oxd-open">0</div>
					<div class="oerp__kpi-card__sub">awaiting confirmation</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--ok">
					<div class="oerp__kpi-card__label">Booked</div>
					<div class="oerp__kpi-card__value" id="oxd-booked">0</div>
					<div class="oerp__kpi-card__sub">submitted plates</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--warn">
					<div class="oerp__kpi-card__label">Next Cut-Off</div>
					<div class="oerp__kpi-card__value" id="oxd-cutoff">—</div>
					<div class="oerp__kpi-card__sub">days from today</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--risk">
					<div class="oerp__kpi-card__label">PCS To Ship</div>
					<div class="oerp__kpi-card__value" id="oxd-ship">0</div>
					<div class="oerp__kpi-card__sub">packing balance</div>
				</div>
			</div>

			<div class="oerp__panel">
				<div class="oerp__panel__title">Cut-Off Horizon — Bookings per Week</div>
				<div class="oerp__panel__body"><div id="oxd-horizon"></div></div>
			</div>

			<div class="oerp__panel" style="margin-block-start:var(--oerp-space-lg)">
				<div class="oerp__panel__title">Vessel Booking Pipeline</div>
				<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;padding:8px 16px;">
					<input type="search" id="oxd-b-search" placeholder="Search Booking, Forwarder, Consignee, Mode..." style="flex:1;min-width:200px;max-width:340px;border:1px solid var(--oerp-border);border-radius:var(--oerp-radius-sm);padding:5px 10px;font-size:12.5px;">
					<div id="oxd-b-chips" style="display:flex;gap:6px;flex-wrap:wrap;">
						<button type="button" class="oerp__filter-chip oerp__filter-chip--active" data-status="all">All</button>
						<button type="button" class="oerp__filter-chip" data-status="open">Open</button>
						<button type="button" class="oerp__filter-chip" data-status="booked">Booked</button>
					</div>
				</div>
				<div class="oerp__panel__body" style="padding:0;overflow-x:auto;">
					<table class="oerp__data-table" id="oxd-bookings-table" style="border:none;border-radius:0;min-width:780px;">
						<thead>
							<tr><th>Booking</th><th>Mode</th><th>Forwarder / Vendor</th><th>Consignee</th>
								<th class="oerp__data-table__cell--num">Qty</th><th class="oerp__data-table__cell--num">Cartons</th>
								<th class="oerp__data-table__cell--num">CBM</th><th>Vessel Cut-Off</th><th>Status</th></tr>
						</thead>
						<tbody id="oxd-bookings"></tbody>
					</table>
				</div>
			</div>

			<div class="oerp__panel" style="margin-block-start:var(--oerp-space-lg)">
				<div class="oerp__panel__title">Ready-to-Ship Backlog (Packing Balance)</div>
				<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:8px 16px;">
					<input type="search" id="oxd-r-search" placeholder="Search Sales Order, Style, Buyer, EX-FTY..." style="flex:1;min-width:200px;max-width:340px;border:1px solid var(--oerp-border);border-radius:var(--oerp-radius-sm);padding:5px 10px;font-size:12.5px;">
				</div>
				<div class="oerp__panel__body" style="padding:0;overflow-x:auto;">
					<table class="oerp__data-table" id="oxd-ready-table" style="border:none;border-radius:0;min-width:560px;">
						<thead>
							<tr><th>Sales Order</th><th>Style</th><th>Buyer</th>
								<th class="oerp__data-table__cell--num">Balance pcs</th><th>EX-FTY</th></tr>
						</thead>
						<tbody id="oxd-ready"></tbody>
					</table>
				</div>
			</div>
		</div>
	`);

	function esc(s) {
		return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
			return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m];
		});
	}

	function cutoff_clock(days) {
		if (days == null) return '<span class="oerp__status-pill oerp__status-pill--neutral">—</span>';
		if (days < 0) return '<span class="oerp__status-pill oerp__status-pill--risk">Cut-Off Passed</span>';
		var mod = days <= 5 ? 'oerp__countdown--risk' : (days <= 10 ? 'oerp__countdown--warn' : 'oerp__countdown--ok');
		return `<span class="oerp__countdown ${mod}"><span class="oerp__countdown__value">${days}</span><span class="oerp__countdown__unit">d</span></span>`;
	}

	function render_bookings() {
		var q = (state.bQuery || '').trim().toLowerCase();
		var rows = (state.bookings || []).filter(function (b) {
			if (state.bFilter === 'open' && b.docstatus !== 0) return false;
			if (state.bFilter === 'booked' && b.docstatus !== 1) return false;
			if (!q) return true;
			return [b.name, b.ship_mode, b.vendor_name, b.freight_forwarder, b.consignee, b.vessel_cutoff_date].join(' ').toLowerCase().indexOf(q) >= 0;
		});
		var bh = rows.map(function (b) {
			var status = b.docstatus === 1
				? '<span class="oerp__status-pill oerp__status-pill--ok">Booked</span>'
				: '<span class="oerp__status-pill oerp__status-pill--info">Open</span>';
			return `<tr>
				<td class="oerp__data-table__cell--strong" style="white-space:nowrap;"><a href="/app/vessel-booking-request/${encodeURIComponent(b.name)}">${esc(b.name)}</a></td>
				<td style="white-space:nowrap;">${esc(b.ship_mode || 'By Sea')}</td>
				<td>${esc(b.vendor_name || b.freight_forwarder || '')}</td>
				<td>${esc(b.consignee || '')}</td>
				<td class="oerp__data-table__cell--num">${(b.total_qty_units || 0).toLocaleString('en-US')}</td>
				<td class="oerp__data-table__cell--num">${(b.total_cartons || 0).toLocaleString('en-US')}</td>
				<td class="oerp__data-table__cell--num">${(b.total_cbm || 0).toLocaleString('en-US')}</td>
				<td style="white-space:nowrap;">${esc(b.vessel_cutoff_date || '—')} ${cutoff_clock(b.cutoff_in_days)}</td>
				<td style="white-space:nowrap;">${status}</td>
			</tr>`;
		}).join('');
		$('#oxd-bookings').html(bh || '<tr><td colspan="9"><div class="oerp__empty"><span class="oerp__empty__icon">🚢</span>' + (state.bookings.length ? 'No matching bookings.' : 'No vessel bookings yet.') + '</div></td></tr>');
		if (window.oneerp && window.oneerp.makeTableSortable) {
			window.oneerp.makeTableSortable(document.getElementById('oxd-bookings-table'));
		}
	}

	function render_ready() {
		var q = (state.rQuery || '').trim().toLowerCase();
		var rows = (state.ready || []).filter(function (p) {
			if (!q) return true;
			return [p.sales_order, p.style, p.customer, p.ex_fty].join(' ').toLowerCase().indexOf(q) >= 0;
		});
		var rh = rows.map(function (p) {
			return `<tr>
				<td class="oerp__data-table__cell--strong" style="white-space:nowrap;"><a href="/app/sales-order/${encodeURIComponent(p.sales_order)}">${esc(p.sales_order)}</a></td>
				<td style="white-space:nowrap;">${esc(p.style)}</td>
				<td>${esc(p.customer)}</td>
				<td class="oerp__data-table__cell--num oerp__data-table__cell--strong">${(p.balance || 0).toLocaleString('en-US')}</td>
				<td style="white-space:nowrap;">${esc(p.ex_fty || '—')}</td>
			</tr>`;
		}).join('');
		$('#oxd-ready').html(rh || '<tr><td colspan="5"><div class="oerp__empty"><span class="oerp__empty__icon">🎉</span>' + (state.ready.length ? 'No matching ready lines.' : 'Nothing waiting to ship.') + '</div></td></tr>');
		if (window.oneerp && window.oneerp.makeTableSortable) {
			window.oneerp.makeTableSortable(document.getElementById('oxd-ready-table'));
		}
	}

	$(wrapper).on('input', '#oxd-b-search', function () { state.bQuery = $(this).val() || ''; render_bookings(); });
	$(wrapper).on('click', '#oxd-b-chips .oerp__filter-chip', function () {
		state.bFilter = $(this).attr('data-status') || 'all';
		$('#oxd-b-chips .oerp__filter-chip').removeClass('oerp__filter-chip--active');
		$(this).addClass('oerp__filter-chip--active');
		render_bookings();
	});
	$(wrapper).on('input', '#oxd-r-search', function () { state.rQuery = $(this).val() || ''; render_ready(); });

	function open_closeout_wizard() {
		var comps = (state.companies && state.companies.length) ? state.companies : [state.default_company].filter(Boolean);
		var whMap = state.closeout_warehouses || {};
		var initComp = state.default_company || comps[0] || '';

		function routePreview(comp) {
			var w = whMap[comp] || {};
			return `<div style="font-size:12px;background:var(--control-bg);border-radius:6px;padding:8px 10px;line-height:1.6;">
				<div><b>Source:</b> ${esc(w.finished_goods || 'Finished Goods Store')}</div>
				<div><b>Stock Lot →</b> ${esc(w.stock_lot || 'Stock Lot Warehouse')} <i>(Showroom / Bulk)</i></div>
				<div><b>Leftover →</b> ${esc(w.leftover || 'Leftover Warehouse')} <i>(Local Market / Banglabazar)</i></div>
			</div>`;
		}

		var dlg = new frappe.ui.Dialog({
			title: __('Stock Lot vs. Leftover Closeout Wizard (FR-7.2)'),
			fields: [
				{ fieldname: 'company', fieldtype: 'Select', label: __('Company'), options: comps.join('\n'), default: initComp, reqd: 1, change: function () {
					dlg.fields_dict.preview_html.$wrapper.html(routePreview(dlg.get_value('company')));
				}},
				{ fieldname: 'item_code', fieldtype: 'Link', label: __('Garment / Item Code'), options: 'Item', reqd: 1 },
				{ fieldname: 'sales_order', fieldtype: 'Link', label: __('Sales Order (Optional)'), options: 'Sales Order' },
				{ fieldtype: 'Section Break', label: __('Residual Split Quantities') },
				{ fieldname: 'stock_lot_qty', fieldtype: 'Float', label: __('Stock Lot Qty (Showroom / Bulk)'), default: 0 },
				{ fieldtype: 'Column Break' },
				{ fieldname: 'leftover_qty', fieldtype: 'Float', label: __('Leftover Qty (Local Market / Banglabazar)'), default: 0 },
				{ fieldtype: 'Section Break' },
				{ fieldname: 'preview_html', fieldtype: 'HTML', options: routePreview(initComp) },
				{ fieldname: 'remarks', fieldtype: 'Small Text', label: __('Remarks / Closeout Reason') },
			],
			primary_action_label: __('Create Transfer Entry'),
			primary_action: function (vals) {
				if ((flt(vals.stock_lot_qty) <= 0) && (flt(vals.leftover_qty) <= 0)) {
					frappe.msgprint(__('Enter a positive quantity for Stock Lot or Leftover.'));
					return;
				}
				frappe.call({
					method: 'one_composite_erp.one_composite_erp.page.oneerp_export_desk.oneerp_export_desk.create_residual_closeout_transfer',
					args: vals,
					freeze: true,
					freeze_message: __('Creating Stock Lot / Leftover transfer...'),
					callback: function (r) {
						if (!r.message) return;
						var res = r.message;
						var link = `<a href="/app/stock-entry/${encodeURIComponent(res.name)}">${esc(res.name)}</a>`;
						frappe.msgprint({
							title: __('Closeout Transfer Created (Draft)'),
							indicator: 'green',
							message: __('Stock Entry {0} created for review.<br>Stock Lot: <b>{1}</b> → {2}<br>Leftover: <b>{3}</b> → {4}', [
								link,
								res.stock_lot_qty || 0, esc(res.stock_lot_warehouse || '—'),
								res.leftover_qty || 0, esc(res.leftover_warehouse || '—'),
							]),
						});
						dlg.hide();
					},
				});
			},
		});
		dlg.show();
	}

	function load_data() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.oneerp_export_desk.oneerp_export_desk.get_export_desk_data',
			freeze: true,
			freeze_message: __('Loading Export Desk...'),
			callback: function (r) {
				if (!r.message) return;
				var k = r.message.kpis || {};
				$('#oxd-open').text(k.open_bookings || 0);
				$('#oxd-booked').text(k.booked_bookings || 0);
				$('#oxd-cutoff').text(k.next_cutoff_in_days == null ? '—' : k.next_cutoff_in_days + ' d');
				$('#oxd-ship').text((k.pcs_to_ship || 0).toLocaleString('en-US'));

				state.bookings = r.message.bookings || [];
				state.ready = r.message.ready_rows || [];
				state.companies = r.message.companies || [];
				state.default_company = r.message.default_company || '';
				state.closeout_warehouses = r.message.closeout_warehouses || {};

				// ---- P3: cut-off horizon chart (fallback: dense table) ----
				var horizon = r.message.horizon || [];
				var hfallback = '<table class="oerp__data-table"><thead><tr><th>Week</th>' +
					'<th class="oerp__data-table__cell--num">Bookings</th>' +
					'<th class="oerp__data-table__cell--num">Qty</th></tr></thead><tbody>' +
					horizon.map(function (w) {
						return '<tr><td>' + esc(w.label) + '</td>' +
							'<td class="oerp__data-table__cell--num oerp__data-table__cell--strong">' + (w.bookings || 0) + '</td>' +
							'<td class="oerp__data-table__cell--num">' + (w.qty || 0).toLocaleString('en-US') + '</td></tr>';
					}).join('') + '</tbody></table>';
				OneERPCharts.mount(document.getElementById('oxd-horizon'), {
					type: 'bar',
					labels: horizon.map(function (w) { return w.label; }),
					series: [{ name: 'Bookings', values: horizon.map(function (w) { return w.bookings; }) }],
					height: 200,
					barOptions: { spaceRatio: 0.4 },
				}, hfallback);

				render_bookings();
				render_ready();
			}
		});
	}

	load_data();
};
