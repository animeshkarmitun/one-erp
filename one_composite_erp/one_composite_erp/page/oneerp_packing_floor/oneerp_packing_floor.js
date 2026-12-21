/* ======================================================================
 * Prompt 17 Gap 1: OneERP Finishing & Packing Floor
 * /app/oneerp-packing-floor  (Packing/Finishing Supervisor · Floor)
 * Design system: oerp__ components, dark tablet theme (design.md §5/§6.9)
 * ====================================================================== */
frappe.pages['oneerp-packing-floor'].on_page_load = function (wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('OneERP Finishing & Packing Floor'),
		single_column: true,
	});

	// Dark tablet theme (design.md §4) — scoped to this page's wrapper so the
	// SPA never leaks dark tokens to other screens on route change.
	// Tokens cascade: every oerp__ component inside flips automatically.

	page.add_inner_button(__('Log Hourly RH'), function () {
		open_rh_dialog();
	}, 'humidity');
	page.add_inner_button(__('Refresh'), function () {
		load_data();
	}, 'refresh');

	$(wrapper).find('.layout-main-section').append(`
		<div class="oerp-theme--dark" style="font-family: var(--oerp-font-family); background: var(--oerp-canvas); color: var(--oerp-text); padding: 18px 20px 32px; border-radius: var(--oerp-radius-lg);">
			<div id="opf-humidity-bar" style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;background:var(--oerp-surface);border:1px solid var(--oerp-border);border-radius:var(--oerp-radius-md);padding:12px 16px;margin-bottom:16px;">
				<div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;">
					<strong style="font-size:13px;">💧 Moisture SOP Gate</strong>
					<span id="opf-rh-packing" class="oerp__status-pill oerp__status-pill--neutral">Packing Room: —</span>
					<span id="opf-rh-dehum" class="oerp__status-pill oerp__status-pill--neutral">Dehumidifying: —</span>
				</div>
				<button type="button" id="opf-log-rh-btn" style="background:var(--oerp-primary);color:#ffffff;border:0;border-radius:var(--oerp-radius-sm);padding:7px 14px;font-size:12.5px;font-weight:700;cursor:pointer;min-height:36px;">+ Log Hourly RH</button>
			</div>
			<div class="oerp__kpi-grid">
				<div class="oerp__kpi-card oerp__kpi-card--info">
					<div class="oerp__kpi-card__label">Lines Awaiting Packing</div>
					<div class="oerp__kpi-card__value" id="opf-lines">0</div>
					<div class="oerp__kpi-card__sub">sales order lines</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--warn">
					<div class="oerp__kpi-card__label">PCS Awaiting Packing</div>
					<div class="oerp__kpi-card__value" id="opf-awaiting">0</div>
					<div class="oerp__kpi-card__sub">balance pieces</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--ok">
					<div class="oerp__kpi-card__label">PCS Packed / Shipped</div>
					<div class="oerp__kpi-card__value" id="opf-packed">0</div>
					<div class="oerp__kpi-card__sub">cumulative</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--risk">
					<div class="oerp__kpi-card__label">EX-FTY Within 10 Days</div>
					<div class="oerp__kpi-card__value" id="opf-urgent">0</div>
					<div class="oerp__kpi-card__sub">lines still open</div>
				</div>
			</div>
			<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin:14px 0 10px;">
				<input type="search" id="opf-search" placeholder="Search Bulk #, HBI PO, Style, Buyer, Merchandiser..." style="flex:1;min-width:220px;max-width:380px;background:var(--oerp-surface);color:var(--oerp-text);border:1px solid var(--oerp-border-strong);border-radius:var(--oerp-radius-sm);padding:7px 12px;font-size:13px;">
				<div style="display:flex;gap:6px;flex-wrap:wrap;" id="opf-filter-chips">
					<button type="button" class="oerp__filter-chip oerp__filter-chip--active" data-filter="all">All</button>
					<button type="button" class="oerp__filter-chip" data-filter="urgent">Urgent ≤10d</button>
					<button type="button" class="oerp__filter-chip" data-filter="overdue">Overdue</button>
				</div>
			</div>
			<div style="overflow-x:auto;">
			<table class="oerp__data-table">
				<thead>
					<tr>
						<th>Bulk #</th><th>HBI PO</th><th>Style</th><th>Buyer</th><th>Merchandiser</th>
						<th class="oerp__data-table__cell--num">Confirmed</th>
						<th class="oerp__data-table__cell--num">Packed</th>
						<th class="oerp__data-table__cell--num">Balance</th>
						<th>EX-FTY</th><th>Clock</th>
					</tr>
				</thead>
				<tbody id="opf-tbody"></tbody>
			</table>
			</div>
		</div>
	`);

	function esc(s) {
		return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
			return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m];
		});
	}

	function clock(days) {
		if (days == null) return '<span class="oerp__status-pill oerp__status-pill--neutral">No EX-FTY</span>';
		if (days < 0) return `<span class="oerp__countdown oerp__countdown--risk"><span class="oerp__countdown__value">${Math.abs(days)}</span><span class="oerp__countdown__unit">d over</span></span>`;
		var mod = days <= 10 ? 'oerp__countdown--warn' : 'oerp__countdown--ok';
		return `<span class="oerp__countdown ${mod}"><span class="oerp__countdown__value">${days}</span><span class="oerp__countdown__unit">d</span></span>`;
	}

	function render_humidity(h) {
		h = h || {};
		var p = h.packing_room;
		if (p) {
			var ok = Number(p.humidity_pct) <= 65;
			$('#opf-rh-packing')
				.attr('class', 'oerp__status-pill ' + (ok ? 'oerp__status-pill--ok' : 'oerp__status-pill--risk'))
				.text('Packing Room: ' + p.humidity_pct + '% RH · ' + (ok ? 'OK (≤65%)' : 'HOLD → Dehumidify'));
		}
		var d = h.dehumidifying_room;
		if (d) {
			var active = Number(d.humidity_pct) < 45;
			$('#opf-rh-dehum')
				.attr('class', 'oerp__status-pill ' + (active ? 'oerp__status-pill--info' : 'oerp__status-pill--warn'))
				.text('Dehumidifying: ' + d.humidity_pct + '% RH · ' + d.status_action);
		}
	}

	function open_rh_dialog() {
		var dlg = new frappe.ui.Dialog({
			title: __('Log Hourly Humidity (FR-6.3 SOP)'),
			fields: [
				{ fieldname: 'zone', fieldtype: 'Select', label: 'Zone', options: 'Packing Room\nDehumidifying Room', default: 'Packing Room', reqd: 1 },
				{ fieldname: 'humidity_pct', fieldtype: 'Float', label: 'Humidity (RH %)', reqd: 1 },
				{ fieldname: 'dwell_hours', fieldtype: 'Float', label: 'Dehumidify Dwell Hours', default: 0 },
				{ fieldname: 'remarks', fieldtype: 'Small Text', label: 'Remarks (EN/BN)' },
			],
			primary_action_label: __('Save Reading'),
			primary_action: function (vals) {
				frappe.call({
					method: 'one_composite_erp.one_composite_erp.page.oneerp_packing_floor.oneerp_packing_floor.log_packing_humidity',
					args: vals,
					freeze: true,
					callback: function (r) {
						if (r.message) {
							frappe.show_alert({
								message: __('RH {0}% logged — {1}', [r.message.humidity_pct, r.message.status_action]),
								indicator: r.message.status_action.indexOf('Hold') >= 0 ? 'red' : 'green',
							});
							dlg.hide();
							load_data();
						}
					},
				});
			},
		});
		dlg.show();
	}

	$(wrapper).on('click', '#opf-log-rh-btn', open_rh_dialog);

	var opfState = { rows: [], filter: 'all', query: '' };

	function render_rows() {
		var q = (opfState.query || '').trim().toLowerCase();
		var filtered = (opfState.rows || []).filter(function (p) {
			if (opfState.filter === 'urgent' && !(p.days_to_ex_fty != null && p.days_to_ex_fty <= 10 && p.days_to_ex_fty >= 0)) return false;
			if (opfState.filter === 'overdue' && !(p.days_to_ex_fty != null && p.days_to_ex_fty < 0)) return false;
			if (!q) return true;
			var hay = [p.bulk_no, p.hbi_po, p.style_5digit, p.customer, p.merchandiser, p.ex_fty].join(' ').toLowerCase();
			return hay.indexOf(q) >= 0;
		});
		var html = filtered.map(function (p) {
			return `<tr>
				<td style="white-space:nowrap;">${esc(p.bulk_no)}</td>
				<td style="white-space:nowrap;">${esc(p.hbi_po) || '—'}</td>
				<td class="oerp__data-table__cell--strong" style="white-space:nowrap;">${esc(p.style_5digit)}</td>
				<td>${esc(p.customer)}</td>
				<td>${esc(p.merchandiser)}</td>
				<td class="oerp__data-table__cell--num">${(p.confirmed || 0).toLocaleString('en-US')}</td>
				<td class="oerp__data-table__cell--num">${(p.packed || 0).toLocaleString('en-US')}</td>
				<td class="oerp__data-table__cell--num oerp__data-table__cell--strong">${(p.balance || 0).toLocaleString('en-US')}</td>
				<td style="white-space:nowrap;">${esc(p.ex_fty || '—')}</td>
				<td style="white-space:nowrap;">${clock(p.days_to_ex_fty)}</td>
			</tr>`;
		}).join('');
		$('#opf-tbody').html(html || '<tr><td colspan="10"><div class="oerp__empty"><span class="oerp__empty__icon">🔍</span>No matching packing lines.</div></td></tr>');
		var tbl = wrapper.querySelector('.oerp__data-table');
		if (window.oneerp && window.oneerp.makeTableSortable && tbl) {
			window.oneerp.makeTableSortable(tbl);
		}
	}

	$(wrapper).on('input', '#opf-search', function () {
		opfState.query = $(this).val() || '';
		render_rows();
	});
	$(wrapper).on('click', '#opf-filter-chips .oerp__filter-chip', function () {
		opfState.filter = $(this).attr('data-filter') || 'all';
		$('#opf-filter-chips .oerp__filter-chip').removeClass('oerp__filter-chip--active');
		$(this).addClass('oerp__filter-chip--active');
		render_rows();
	});

	function load_data() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.oneerp_packing_floor.oneerp_packing_floor.get_packing_floor_data',
			freeze: true,
			freeze_message: __('Loading Packing Floor...'),
			callback: function (r) {
				if (!r.message) return;
				render_humidity(r.message.humidity);
				var k = r.message.kpis || {};
				$('#opf-lines').text(k.lines_awaiting || 0);
				$('#opf-awaiting').text((k.pcs_awaiting || 0).toLocaleString('en-US'));
				$('#opf-packed').text((k.pcs_packed || 0).toLocaleString('en-US'));
				$('#opf-urgent').text(k.urgent_10d || 0);

				opfState.rows = r.message.rows || [];
				render_rows();
			}
		});
	}

	load_data();
};
