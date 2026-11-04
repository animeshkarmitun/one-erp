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

	var state = { entity: 'all', data: null };

	/* ---------------- Actions ---------------- */
	page.add_button(__('Open Procurement Cockpit'), function () {
		frappe.set_route('oneerp-procurement-cockpit');
	});
	page.add_inner_button(__('Refresh'), function () {
		load_data();
	}, 'refresh');

	$(wrapper).find('.layout-main-section').append(`
		<div class="oed-wrapper">
			<div class="oed-entity-tabs" id="oed-entity-tabs"></div>

			<div class="oed-kpi-grid">
				<div class="oed-kpi-card dark-blue">
					<div class="oed-kpi-label"><span>Open Purchase Orders</span><i class="fa fa-folder-open-o"></i></div>
					<div class="oed-kpi-value" id="oed-open-count">0</div>
					<div class="oed-kpi-sub" id="oed-open-value">৳0 · $ 0</div>
				</div>
				<div class="oed-kpi-card dark-red">
					<div class="oed-kpi-label"><span>Pending My Approval</span><i class="fa fa-gavel"></i></div>
					<div class="oed-kpi-value oed-red-badge" id="oed-pending-count">0</div>
					<div class="oed-kpi-sub">POs awaiting your tier approval</div>
				</div>
				<div class="oed-kpi-card dark-amber">
					<div class="oed-kpi-label"><span>Overdue / At-Risk Deliveries</span><i class="fa fa-exclamation-triangle"></i></div>
					<div class="oed-kpi-value oed-amber-badge" id="oed-risk-count">0</div>
					<div class="oed-kpi-sub">ETA past due or &lt; 21-day EX-FTY buffer</div>
				</div>
				<div class="oed-kpi-card dark-green">
					<div class="oed-kpi-label"><span>This Month Procurement Spend</span><i class="fa fa-credit-card"></i></div>
					<div class="oed-kpi-value" id="oed-spend-display">৳0</div>
					<div class="oed-kpi-sub" id="oed-spend-usd">$ 0</div>
				</div>
			</div>

			<div class="oed-two-col">
				<div class="oed-panel">
					<div class="oed-panel-title">Procurement Spend &amp; Source Breakdown</div>
					<div id="oed-spend-bars"></div>
					<div class="oed-note" id="oed-entity-note"></div>
				</div>
				<div class="oed-panel">
					<div class="oed-panel-title">1-Click Pending Approvals Queue</div>
					<div id="oed-approvals"></div>
				</div>
			</div>

			<div class="oed-two-col">
				<div class="oed-panel">
					<div class="oed-panel-title">Factory Inventory Health Snapshot</div>
					<div id="oed-inventory"></div>
				</div>
				<div class="oed-panel">
					<div class="oed-panel-title">Top 5 Mill &amp; Supplier Scorecard</div>
					<div id="oed-scorecard"></div>
				</div>
			</div>
		</div>
	`);

	/* ---------------- Entity tabs ---------------- */
	function render_entity_tabs() {
		var entities = (state.data && state.data.entities) || [];
		var html = entities.map(function (e) {
			var active = e.key === state.entity ? 'active' : '';
			var dot = e.real ? '●' : '○';
			return '<button class="oed-entity-tab ' + active + '" data-entity="' + e.key + '">' +
				dot + ' ' + esc(e.label) + '</button>';
		}).join('');
		$('#oed-entity-tabs').html(html);
	}

	$('#oed-entity-tabs').on('click', '.oed-entity-tab', function () {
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
		var html = rows.map(function (b) {
			return `
				<div class="oed-spend-row">
					<div class="oed-spend-label">${esc(b.label)}</div>
					<div class="oed-spend-track">
						<div class="oed-spend-bar" style="width:${Math.min(100, b.pct)}%;background:${b.color}"></div>
					</div>
					<div class="oed-spend-value">${esc(b.amount_display)}<span class="oed-spend-pct">${b.pct}%</span></div>
				</div>`;
		}).join('');
		$('#oed-spend-bars').html(html);
		$('#oed-entity-note').text(
			state.data.entity.real
				? 'Live OneERP procurement data'
				: 'Demo-scaled metrics for ' + state.data.entity.label + ' executive story'
		);
	}

	function render_approvals() {
		var rows = state.data.pending_approvals || [];
		if (!rows.length) {
			$('#oed-approvals').html('<div class="oed-empty">No POs pending your approval. 🎉</div>');
			return;
		}
		var html = rows.map(function (p) {
			return `
				<div class="oed-approval-row" data-po="${esc(p.po)}">
					<div class="oed-apr-main">
						<strong class="oed-apr-po">${esc(p.po)}</strong>
						<span class="oed-apr-supplier">${esc(p.supplier)}</span>
						<span class="oed-apr-pi">PI: ${esc(p.pi_no || '—')}</span>
					</div>
					<div class="oed-apr-meta">
						<span class="oed-apr-buyer">${esc(p.buyer || '—')}</span>
						<strong class="oed-apr-amount">${esc(p.amount_display)} <span class="muted">${esc(p.amount_usd)}</span></strong>
						<span class="oed-tier-badge tier-${(p.tier || '').split(' ')[1] || ''}">${esc(p.tier.split(' (')[0] || '')}</span>
					</div>
					<div class="oed-apr-actions">
						<button class="btn btn-xs btn-success" data-action="approve">✅ Approve</button>
						<button class="btn btn-xs btn-danger" data-action="reject">❌ Reject</button>
					</div>
				</div>`;
		}).join('');
		$('#oed-approvals').html(html);
	}

	$('#oed-approvals').on('click', '.oed-apr-actions button', function () {
		var $row = $(this).closest('.oed-approval-row');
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
				return `
					<div class="oed-inv-item ${d.status || 'ok'}">
						<span class="oed-inv-label">${esc(d.label || k)}</span>
						<span class="oed-inv-value">${esc(d.value || '—')}</span>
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
		$('#oed-scorecard').html(html || '<div class="oed-empty">No supplier scorecards yet.</div>');
	}

	function esc(s) {
		return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
			return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m];
		});
	}

	render_entity_tabs();
	load_data();
};
