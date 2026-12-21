/* ======================================================================
 * Prompt 15: OneERP Head Office Executive Dashboard
 * /app/oneerp-executive-dashboard  (MD/CEO · CFO · Group Procurement Director)
 * ====================================================================== */
frappe.pages['oneerp-executive-dashboard'].on_page_load = function (wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('OneERP Executive Dashboard'),
		single_column: true,
	});

	frappe.require('/assets/one_composite_erp/css/oneerp_executive_dashboard.css');

	var state = { entity: 'all', data: null, aprQuery: '', aprTier: 'all' };

	/* ---------------- Actions ---------------- */
	page.add_button(__('Open Procurement Cockpit'), function () {
		frappe.set_route('oneerp-procurement-cockpit');
	});
	page.add_inner_button(__('Refresh'), function () {
		load_data();
	}, 'refresh');

	$(wrapper).find('.layout-main-section').append(`
		<div class="oed-wrapper" style="font-family: var(--oerp-font-family);">
			<div class="oerp__toolbar" id="oed-entity-tabs"></div>

			<div class="oerp__kpi-grid">
				<div class="oerp__kpi-card oerp__kpi-card--hero oerp__kpi-card--info">
					<div class="oerp__kpi-card__label"><span>Open Purchase Orders</span> <i class="fa fa-folder-open-o"></i></div>
					<div class="oerp__kpi-card__value" id="oed-open-count">0</div>
					<div class="oerp__kpi-card__sub" id="oed-open-value">৳0 · $ 0</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--hero oerp__kpi-card--risk">
					<div class="oerp__kpi-card__label"><span>Pending My Approval</span> <i class="fa fa-gavel"></i></div>
					<div class="oerp__kpi-card__value" id="oed-pending-count">0</div>
					<div class="oerp__kpi-card__sub">POs awaiting your tier approval</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--hero oerp__kpi-card--warn">
					<div class="oerp__kpi-card__label"><span>Overdue / At-Risk Deliveries</span> <i class="fa fa-exclamation-triangle"></i></div>
					<div class="oerp__kpi-card__value" id="oed-risk-count">0</div>
					<div class="oerp__kpi-card__sub">ETA past due or &lt; 21-day EX-FTY buffer</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--hero oerp__kpi-card--ok">
					<div class="oerp__kpi-card__label"><span>This Month Procurement Spend</span> <i class="fa fa-credit-card"></i></div>
					<div class="oerp__kpi-card__value" id="oed-spend-display">৳0</div>
					<div class="oerp__kpi-card__sub" id="oed-spend-usd">$ 0</div>
				</div>
			</div>

			<div class="oed-two-col">
				<div class="oerp__panel">
					<div class="oerp__panel__title">Procurement Spend &amp; Source Breakdown</div>
					<div class="oerp__panel__body">
						<div id="oed-spend-bars"></div>
						<div class="oed-note" id="oed-entity-note"></div>
					</div>
				</div>
				<div class="oerp__panel" style="min-width:0;">
					<div class="oerp__panel__title">1-Click Pending Approvals Queue</div>
					<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:0 16px 10px;">
						<input type="search" id="oed-apr-search" placeholder="Search PO #, Supplier, PI #, Buyer..." style="flex:1;min-width:170px;border:1px solid var(--oerp-border);border-radius:var(--oerp-radius-sm);padding:5px 10px;font-size:12.5px;">
						<select id="oed-apr-tier" style="border:1px solid var(--oerp-border);border-radius:var(--oerp-radius-sm);padding:5px 8px;font-size:12.5px;background:var(--oerp-surface);">
							<option value="all">All Tiers</option>
							<option value="tier 1">Tier 1</option>
							<option value="tier 2">Tier 2</option>
							<option value="tier 3">Tier 3</option>
							<option value="tier 4">Tier 4</option>
						</select>
					</div>
					<div class="oerp__panel__body" id="oed-approvals" style="overflow-x:auto;"></div>
				</div>
			</div>

			<div class="oed-two-col">
				<div class="oerp__panel">
					<div class="oerp__panel__title">Factory Inventory Health Snapshot</div>
					<div class="oerp__panel__body" id="oed-inventory"></div>
				</div>
				<div class="oerp__panel">
					<div class="oerp__panel__title">Top 5 Mill &amp; Supplier Scorecard</div>
					<div class="oerp__panel__body" id="oed-scorecard"></div>
				</div>
			</div>
		</div>
	`);

	/* ---------------- Entity tabs ---------------- */
	function render_entity_tabs() {
		var entities = (state.data && state.data.entities) || [];
		var html = entities.map(function (e) {
			var active = e.key === state.entity ? ' oerp__filter-chip--active' : '';
			var dot = e.real ? '●' : '○';
			return '<button class="oerp__filter-chip' + active + '" data-entity="' + e.key + '">' +
				dot + ' ' + esc(e.label) + '</button>';
		}).join('');
		$('#oed-entity-tabs').html(html);
	}

	$('#oed-entity-tabs').on('click', '.oerp__filter-chip', function () {
		state.entity = $(this).attr('data-entity');
		render_entity_tabs();
		load_data();
	});

	/* ---------------- Data ---------------- */
	function load_data() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.oneerp_executive_dashboard.oneerp_executive_dashboard.get_executive_dashboard',
			args: { entity: state.entity },
			freeze: true,
			freeze_message: __('Loading Executive Dashboard...'),
		}).then(function (r) {
			state.data = r.message;
			render_entity_tabs();
			render_all();
		});
	}

	function render_all() {
		render_kpis();
		render_spend();
		render_approvals();
		render_inventory();
		render_scorecard();
	}

	function render_kpis() {
		var k = state.data.kpis;
		$('#oed-open-count').text(k.open_pos.count);
		$('#oed-open-value').text(k.open_pos.value_display + ' · ' + k.open_pos.value_usd);
		$('#oed-pending-count').text(k.pending_my_approval.count);
		$('#oed-risk-count').text(k.at_risk.count);
		$('#oed-spend-display').text(k.month_spend.value_display);
		$('#oed-spend-usd').text(k.month_spend.value_usd);
	}

	function render_spend() {
		var rows = state.data.spend_breakdown || [];

		// Dense table fallback (design.md §7) if frappe.Chart is unavailable.
		var fallback = '<table class="oerp__data-table"><thead><tr><th>Source</th>' +
			'<th class="oerp__data-table__cell--num">Amount</th>' +
			'<th class="oerp__data-table__cell--num">Share</th></tr></thead><tbody>' +
			rows.map(function (b) {
				return '<tr><td>' + esc(b.label) + '</td>' +
					'<td class="oerp__data-table__cell--num">' + esc(b.amount_display) + '</td>' +
					'<td class="oerp__data-table__cell--num oerp__data-table__cell--strong">' + b.pct + '%</td></tr>';
			}).join('') + '</tbody></table>';

		OneERPCharts.mount(document.getElementById('oed-spend-bars'), {
			type: 'donut',
			labels: rows.map(function (b) { return b.label; }),
			series: [{ name: 'Spend Share %', values: rows.map(function (b) { return b.pct; }) }],
			height: 240,
		}, fallback);

		$('#oed-entity-note').text(
			state.data.entity.real
				? 'Live OneERP procurement data'
				: 'Demo-scaled metrics for ' + state.data.entity.label + ' executive story'
		);
	}

	function render_approvals() {
		var allRows = state.data.pending_approvals || [];
		var q = (state.aprQuery || '').trim().toLowerCase();
		var rows = allRows.filter(function (p) {
			if (state.aprTier !== 'all' && !(p.tier || '').toLowerCase().includes(state.aprTier)) return false;
			if (!q) return true;
			return [p.po, p.supplier, p.pi_no, p.buyer, p.tier].join(' ').toLowerCase().indexOf(q) >= 0;
		});
		if (!rows.length) {
			$('#oed-approvals').html('<div class="oerp__empty"><span class="oerp__empty__icon">🎉</span>' + (allRows.length ? 'No matching POs.' : 'No POs pending your approval.') + '</div>');
			return;
		}
		var html = `
			<div style="overflow-x:auto;">
			<table class="oerp__data-table oerp__data-table--zebra" style="min-width:560px;">
				<thead>
					<tr><th>PO</th><th>Supplier</th><th>PI #</th><th>Buyer</th><th class="oerp__data-table__cell--num">Amount</th><th>Tier</th><th>Action</th></tr>
				</thead>
				<tbody>` + rows.map(function (p) {
			var tier_key = (p.tier || '').toLowerCase().includes('tier 1') ? 'risk'
				: (p.tier || '').toLowerCase().includes('tier 2') ? 'warn' : 'info';
			return `
					<tr data-po="${esc(p.po)}">
						<td class="oerp__data-table__cell--strong" style="white-space:nowrap;">${esc(p.po)}</td>
						<td style="white-space:nowrap;">${esc(p.supplier)}</td>
						<td style="white-space:nowrap;">${esc(p.pi_no || '—')}</td>
						<td>${esc(p.buyer || '—')}</td>
						<td class="oerp__data-table__cell--num oerp__data-table__cell--strong" style="white-space:nowrap;">${esc(p.amount_display)}<br><span class="oerp__kpi-card__sub" style="margin:0">${esc(p.amount_usd)}</span></td>
						<td style="white-space:nowrap;"><span class="oerp__status-pill oerp__status-pill--${tier_key}">${esc((p.tier || '').split(' (')[0])}</span></td>
						<td class="oed-apr-actions" style="white-space:nowrap;">
							<button class="oerp__btn oerp__btn--primary" data-action="approve" style="min-block-size:28px;padding-inline:10px" title="Approve">✅</button>
							<button class="oerp__btn oerp__btn--danger" data-action="reject" style="min-block-size:28px;padding-inline:10px" title="Reject">❌</button>
						</td>
					</tr>`;
		}).join('') + `
				</tbody>
			</table>
			</div>`;
		$('#oed-approvals').html(html);
		var aprTbl = document.querySelector('#oed-approvals table');
		if (window.oneerp && window.oneerp.makeTableSortable && aprTbl) {
			window.oneerp.makeTableSortable(aprTbl);
		}
	}

	$(wrapper).on('input', '#oed-apr-search', function () {
		state.aprQuery = $(this).val() || '';
		render_approvals();
	});
	$(wrapper).on('change', '#oed-apr-tier', function () {
		state.aprTier = $(this).val() || 'all';
		render_approvals();
	});

	$('#oed-approvals').on('click', '.oed-apr-actions button', function () {
		var $row = $(this).closest('tr');
		var po = $row.attr('data-po');
		var action = $(this).attr('data-action');

		if (action === 'approve') {
			frappe.confirm(__('Approve and submit {0}?', [po]), function () {
				frappe.call({
					method: 'one_composite_erp.one_composite_erp.page.oneerp_executive_dashboard.oneerp_executive_dashboard.approve_po_from_dashboard',
					args: { po_name: po },
					freeze: true,
				}).then(function () {
					frappe.show_alert({ message: __('{0} approved ✅', [po]), indicator: 'green' });
					load_data();
				});
			});
		} else {
			frappe.prompt(
				[
					{
						fieldname: 'comment',
						fieldtype: 'Small Text',
						label: __('Rejection comment (required)'),
						reqd: 1,
					},
				],
				function (values) {
					frappe.call({
						method: 'one_composite_erp.one_composite_erp.page.oneerp_executive_dashboard.oneerp_executive_dashboard.reject_po_from_dashboard',
						args: { po_name: po, comment: values.comment },
						freeze: true,
					}).then(function () {
						frappe.show_alert({ message: __('{0} rejected with comment', [po]), indicator: 'red' });
						load_data();
					});
				},
				__('Reject {0}', [po])
			);
		}
	});

	function render_inventory() {
		var inv = state.data.inventory_health || {};
		var items = ['fabric_store', 'trims_store', 'packing_store', 'finished_goods']
			.map(function (k) {
				var d = inv[k] || {};
				var pill = d.status === 'risk' ? 'oerp__status-pill--risk'
					: d.status === 'warn' ? 'oerp__status-pill--warn'
					: 'oerp__status-pill--ok';
				return `
					<div style="display:flex;align-items:center;justify-content:space-between;gap:var(--oerp-space-sm);padding-block:var(--oerp-space-xs);border-block-end:1px solid var(--oerp-border)">
						<span class="oerp__status-pill ${pill}">${esc(d.label || k)}</span>
						<strong style="font-variant-numeric:var(--oerp-nums);font-size:var(--oerp-text-md)">${esc(d.value || '—')}</strong>
					</div>`;
			}).join('');
		$('#oed-inventory').html(items);
	}

	function render_scorecard() {
		var rows = state.data.supplier_scorecard || [];
		var stars = function (n) {
			n = Number(n) || 0;
			return '★'.repeat(Math.round(n)) + '<span class="muted">' + '★'.repeat(Math.max(0, 5 - Math.round(n))) + '</span>';
		};
		var html = rows.map(function (s) {
			return `
				<div class="oed-score-row">
					<strong class="oed-score-name">${esc(s.supplier)}</strong>
					<span class="oed-score-stars">${stars(s.star_rating)} <span class="muted">${Number(s.star_rating).toFixed(1)}</span></span>
					<span class="oed-score-pct on-time">${Number(s.on_time_delivery_pct).toFixed(0)}% On-Time</span>
					<span class="oed-score-pct quality">${Number(s.quality_score_pct).toFixed(0)}% QC Pass</span>
				</div>`;
		}).join('');
		$('#oed-scorecard').html(html || '<div class="oerp__empty">No supplier scorecards yet.</div>');
	}

	function esc(s) {
		return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
			return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m];
		});
	}

	render_entity_tabs();
	load_data();
};
