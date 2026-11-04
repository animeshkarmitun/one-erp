/* ======================================================================
 * Prompt 17 Gap 3: OneERP Production Progress Board
 * /app/oneerp-production-board  (Garment Planning · Floor · Packing)
 * Design system: oerp__ components (design.md §5/§6.8)
 * ====================================================================== */
frappe.pages['oneerp-production-board'].on_page_load = function (wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('OneERP Production Progress Board'),
		single_column: true,
	});

	page.add_inner_button(__('Refresh'), function () {
		load_data();
	}, 'refresh');

	$(wrapper).find('.layout-main-section').append(`
		<div style="font-family: var(--oerp-font-family);">
			<div class="oerp__kpi-grid">
				<div class="oerp__kpi-card">
					<div class="oerp__kpi-card__label">Active Styles</div>
					<div class="oerp__kpi-card__value" id="opb-styles">0</div>
					<div class="oerp__kpi-card__sub">planned lines</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--ok">
					<div class="oerp__kpi-card__label">Avg Shipment Progress</div>
					<div class="oerp__kpi-card__value" id="opb-avg">0%</div>
					<div class="oerp__kpi-card__sub">shipped vs planned</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--info">
					<div class="oerp__kpi-card__label">Fabric Issued</div>
					<div class="oerp__kpi-card__value" id="opb-fabric">0</div>
					<div class="oerp__kpi-card__sub">styles in cutting</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--risk">
					<div class="oerp__kpi-card__label">At Risk (≤21d EX-FTY)</div>
					<div class="oerp__kpi-card__value" id="opb-risk">0</div>
					<div class="oerp__kpi-card__sub">open lines</div>
				</div>
			</div>
			<div class="oerp__panel">
				<div class="oerp__panel__title">Shipped vs Planned — by EX-FTY Month</div>
				<div class="oerp__panel__body"><div id="opb-trend"></div></div>
			</div>
			<table class="oerp__data-table oerp__data-table--zebra">
				<thead>
					<tr>
						<th>Bulk</th><th>Style</th><th>Buyer</th>
						<th class="oerp__data-table__cell--num">Planned</th>
						<th class="oerp__data-table__cell--num">Shipped</th>
						<th class="oerp__data-table__cell--num">Balance</th>
						<th>Fabric</th><th>Progress</th><th>EX-FTY</th><th>Clock</th>
					</tr>
				</thead>
				<tbody id="opb-tbody"></tbody>
			</table>
		</div>
	`);

	function esc(s) {
		return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
			return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m];
		});
	}

	function countdown(days, at_risk) {
		if (days == null) return '<span class="oerp__status-pill oerp__status-pill--neutral">No EX-FTY</span>';
		if (days < 0) return '<span class="oerp__status-pill oerp__status-pill--risk">Expired</span>';
		var mod = days <= 21 && at_risk ? 'oerp__countdown--risk' : (days <= 21 ? 'oerp__countdown--warn' : 'oerp__countdown--ok');
		return `<span class="oerp__countdown ${mod}"><span class="oerp__countdown__value">${days}</span><span class="oerp__countdown__unit">d</span></span>`;
	}

	function load_data() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.oneerp_production_board.oneerp_production_board.get_production_board_data',
			freeze: true,
			freeze_message: __('Loading Production Board...'),
			callback: function (r) {
				if (!r.message) return;
				var k = r.message.kpis || {};
				$('#opb-styles').text(k.styles || 0);
				$('#opb-avg').text((k.avg_progress_pct || 0) + '%');
				$('#opb-fabric').text(k.fabric_issued_styles || 0);
				$('#opb-risk').text(k.at_risk || 0);

				var rows = r.message.rows || [];
				var html = rows.map(function (b) {
					var pct = Math.min(Number(b.progress_pct) || 0, 100);
					var fabric = b.fabric_state === 'Issued'
						? `<span class="oerp__status-pill oerp__status-pill--info">${esc(b.fabric_kg)} kg</span>`
						: '<span class="oerp__status-pill oerp__status-pill--neutral">Not Requested</span>';
					return `<tr>
						<td>${esc(b.bulk_no)}</td>
						<td class="oerp__data-table__cell--strong">${esc(b.style)}</td>
						<td>${esc(b.customer)}</td>
						<td class="oerp__data-table__cell--num">${(b.planned || 0).toLocaleString('en-US')}</td>
						<td class="oerp__data-table__cell--num">${(b.shipped || 0).toLocaleString('en-US')}</td>
						<td class="oerp__data-table__cell--num oerp__data-table__cell--strong">${(b.balance || 0).toLocaleString('en-US')}</td>
						<td>${fabric}</td>
						<td><div class="oerp__progress"><div class="oerp__progress__fill" style="inline-size:${pct}%"></div><span class="oerp__progress__label">${pct}%</span></div></td>
						<td>${esc(b.ex_fty || '—')}</td>
						<td>${countdown(b.days_to_ex_fty, b.at_risk)}</td>
					</tr>`;
				}).join('');
				$('#opb-tbody').html(html || '<tr><td colspan="10"><div class="oerp__empty"><span class="oerp__empty__icon">📋</span>No planned production lines yet.</div></td></tr>');

				// ---- P3: trend line chart (fallback: dense table) ----
				var trend = r.message.trend || [];
				var tfallback = '<table class="oerp__data-table"><thead><tr><th>Month</th>' +
					'<th class="oerp__data-table__cell--num">Planned</th>' +
					'<th class="oerp__data-table__cell--num">Shipped</th></tr></thead><tbody>' +
					trend.map(function (m) {
						return '<tr><td>' + esc(m.label) + '</td>' +
							'<td class="oerp__data-table__cell--num">' + (m.planned || 0).toLocaleString('en-US') + '</td>' +
							'<td class="oerp__data-table__cell--num oerp__data-table__cell--strong">' + (m.shipped || 0).toLocaleString('en-US') + '</td></tr>';
					}).join('') + '</tbody></table>';
				OneERPCharts.mount(document.getElementById('opb-trend'), {
					type: 'line',
					labels: trend.map(function (m) { return m.label; }),
					series: [
						{ name: 'Planned', values: trend.map(function (m) { return m.planned; }) },
						{ name: 'Shipped', values: trend.map(function (m) { return m.shipped; }) },
					],
					height: 220,
					colors: ['#64748b', '#4f46e5'],
					lineOptions: { spline: false, hideDots: false },
				}, tfallback);
			}
		});
	}

	load_data();
};
