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

	page.add_inner_button(__('Refresh'), function () {
		load_data();
	}, 'refresh');

	$(wrapper).find('.layout-main-section').append(`
		<div class="oerp-theme--dark" style="font-family: var(--oerp-font-family);">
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

	function load_data() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.oneerp_packing_floor.oneerp_packing_floor.get_packing_floor_data',
			freeze: true,
			freeze_message: __('Loading Packing Floor...'),
			callback: function (r) {
				if (!r.message) return;
				var k = r.message.kpis || {};
				$('#opf-lines').text(k.lines_awaiting || 0);
				$('#opf-awaiting').text((k.pcs_awaiting || 0).toLocaleString('en-US'));
				$('#opf-packed').text((k.pcs_packed || 0).toLocaleString('en-US'));
				$('#opf-urgent').text(k.urgent_10d || 0);

				var rows = r.message.rows || [];
				var html = rows.map(function (p) {
					return `<tr>
						<td>${esc(p.bulk_no)}</td>
						<td>${esc(p.hbi_po) || '—'}</td>
						<td class="oerp__data-table__cell--strong">${esc(p.style_5digit)}</td>
						<td>${esc(p.customer)}</td>
						<td>${esc(p.merchandiser)}</td>
						<td class="oerp__data-table__cell--num">${(p.confirmed || 0).toLocaleString('en-US')}</td>
						<td class="oerp__data-table__cell--num">${(p.packed || 0).toLocaleString('en-US')}</td>
						<td class="oerp__data-table__cell--num oerp__data-table__cell--strong">${(p.balance || 0).toLocaleString('en-US')}</td>
						<td>${esc(p.ex_fty || '—')}</td>
						<td>${clock(p.days_to_ex_fty)}</td>
					</tr>`;
				}).join('');
				$('#opf-tbody').html(html || '<tr><td colspan="10"><div class="oerp__empty"><span class="oerp__empty__icon">🎉</span>No open packing lines. All caught up.</div></td></tr>');
			}
		});
	}

	load_data();
};
