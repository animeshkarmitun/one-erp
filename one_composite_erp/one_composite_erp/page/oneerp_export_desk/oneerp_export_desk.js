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
	page.add_inner_button(__('Refresh'), function () {
		load_data();
	}, 'refresh');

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
				<div class="oerp__panel__body" style="padding:0">
					<table class="oerp__data-table" style="border:none;border-radius:0">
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
				<div class="oerp__panel__body" style="padding:0">
					<table class="oerp__data-table" style="border:none;border-radius:0">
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

				var bookings = r.message.bookings || [];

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
				var bh = bookings.map(function (b) {
					var status = b.docstatus === 1
						? '<span class="oerp__status-pill oerp__status-pill--ok">Booked</span>'
						: '<span class="oerp__status-pill oerp__status-pill--info">Open</span>';
					return `<tr>
						<td class="oerp__data-table__cell--strong"><a href="/app/vessel-booking-request/${encodeURIComponent(b.name)}">${esc(b.name)}</a></td>
						<td>${esc(b.ship_mode || 'By Sea')}</td>
						<td>${esc(b.vendor_name || b.freight_forwarder || '')}</td>
						<td>${esc(b.consignee || '')}</td>
						<td class="oerp__data-table__cell--num">${(b.total_qty_units || 0).toLocaleString('en-US')}</td>
						<td class="oerp__data-table__cell--num">${(b.total_cartons || 0).toLocaleString('en-US')}</td>
						<td class="oerp__data-table__cell--num">${(b.total_cbm || 0).toLocaleString('en-US')}</td>
						<td>${esc(b.vessel_cutoff_date || '—')} ${cutoff_clock(b.cutoff_in_days)}</td>
						<td>${status}</td>
					</tr>`;
				}).join('');
				$('#oxd-bookings').html(bh || '<tr><td colspan="9"><div class="oerp__empty"><span class="oerp__empty__icon">🚢</span>No vessel bookings yet. Create the first one from ✚ New Vessel Booking.</div></td></tr>');

				var ready = r.message.ready_rows || [];
				var rh = ready.map(function (p) {
					return `<tr>
						<td class="oerp__data-table__cell--strong"><a href="/app/sales-order/${encodeURIComponent(p.sales_order)}">${esc(p.sales_order)}</a></td>
						<td>${esc(p.style)}</td>
						<td>${esc(p.customer)}</td>
						<td class="oerp__data-table__cell--num oerp__data-table__cell--strong">${(p.balance || 0).toLocaleString('en-US')}</td>
						<td>${esc(p.ex_fty || '—')}</td>
					</tr>`;
				}).join('');
				$('#oxd-ready').html(rh || '<tr><td colspan="5"><div class="oerp__empty"><span class="oerp__empty__icon">🎉</span>Nothing waiting to ship.</div></td></tr>');
			}
		});
	}

	load_data();
};
