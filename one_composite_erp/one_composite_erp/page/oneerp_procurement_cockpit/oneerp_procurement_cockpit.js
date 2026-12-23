/* ======================================================================
 * Prompt 14: OneERP Head Office Procurement Cockpit
 * /app/oneerp-procurement-cockpit
 * Color system: #3b82f6 blue, #10b981 green, #f59e0b amber,
 *               #ef4444 red, #6b7280 slate
 * ====================================================================== */
frappe.pages['oneerp-procurement-cockpit'].on_page_load = function (wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('OneERP Procurement Cockpit'),
		single_column: true,
	});

	frappe.require('/assets/one_composite_erp/css/oneerp_procurement_cockpit.css');

	var state = { category: 'all', mill: 'all', entity: 'all', data: null };

	/* ---------------- Action Toolbar ---------------- */
	page.set_primary_action(__('🔄 Sync & Explode from Master Sheet'), function () {
		sync_and_explode();
	}, 'refresh');

	page.add_button(__('📥 Upload Head Office Excel'), function () {
		frappe.set_route('Form', 'Garment Excel Sync Log', 'new-garment-excel-sync-log');
	});

	page.add_button(__('+ New Purchase Order'), function () {
		frappe.new_doc('Purchase Order');
	});

	page.add_inner_button(__('Fabric Booking (OCML-QR-178)'), function () {
		frappe.set_route('List', 'Fabric Booking Sheet');
	}, 'booking');

	page.add_inner_button(__('📊 Supplier Price Book'), function () {
		frappe.set_route('List', 'Buyer Approved Supplier Matrix');
	}, 'bar-chart');

	page.add_inner_button(__('Refresh'), function () {
		load_data();
	}, 'refresh');

	/* ---------------- Page DOM ---------------- */
	$(wrapper).find('.layout-main-section').append(`
		<div class="opc-wrapper" style="font-family: var(--oerp-font-family);">
			<div class="oerp__toolbar" id="opc-entity-tabs"></div>

			<div class="oerp__toolbar" id="opc-tabs">
				<button class="oerp__filter-chip oerp__filter-chip--active" data-category="all">📋 All Procurement</button>
				<button class="oerp__filter-chip" data-category="fabric">🧶 Fabric Sourcing (FAFA / UDT / ONE)</button>
				<button class="oerp__filter-chip" data-category="trims">🪡 Trims &amp; Accessories</button>
				<button class="oerp__filter-chip" data-category="packing">📦 Packing &amp; Holograms</button>
			</div>

			<div class="oerp__toolbar" id="opc-mill-tabs">
				<span class="text-muted" style="font-size: var(--oerp-text-xs); align-self: center;">Mill:</span>
				<button class="oerp__filter-chip oerp__filter-chip--active" data-mill="all">🌐 All Mills</button>
				<button class="oerp__filter-chip" data-mill="FAFA">FAFA</button>
				<button class="oerp__filter-chip" data-mill="UDT">UDT</button>
				<button class="oerp__filter-chip" data-mill="ONE">ONE (In-House)</button>
				<button class="oerp__filter-chip" data-mill="MARBTEX">Marbtex</button>
				<button class="oerp__filter-chip" data-mill="KCTEX">Kctex</button>
			</div>

			<div class="oerp__kpi-grid" style="grid-template-columns:repeat(auto-fit,minmax(195px,1fr));">
				<div class="oerp__kpi-card oerp__kpi-card--info" id="kpi-requisitions">
					<div class="oerp__kpi-card__label"><span>📌 Requisitions Awaiting PO</span> <i class="fa fa-file-text-o"></i></div>
					<div class="oerp__kpi-card__value" id="kpi-req-count">0</div>
					<div class="oerp__kpi-card__sub" id="kpi-req-kg">0 Kg pending conversion</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--warn" id="kpi-awaiting-pi">
					<div class="oerp__kpi-card__label"><span>⏳ Awaiting PI / LC Opening</span> <i class="fa fa-hourglass-half"></i></div>
					<div class="oerp__kpi-card__value" id="kpi-pi-count">0</div>
					<div class="oerp__kpi-card__sub" id="kpi-pi-sub">POs at mill without confirmed PI / LC</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--risk" id="kpi-overdue">
					<div class="oerp__kpi-card__label"><span>🔴 Overdue / Critical ETA Risk</span> <i class="fa fa-exclamation-triangle"></i></div>
					<div class="oerp__kpi-card__value" id="kpi-risk-count">0</div>
					<div class="oerp__kpi-card__sub" id="kpi-risk-sub">ETA past due or &lt; 21-day EX-FTY buffer</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--ok" id="kpi-grns">
					<div class="oerp__kpi-card__label"><span>📝 Factory GRNs Pending Verification</span> <i class="fa fa-truck"></i></div>
					<div class="oerp__kpi-card__value" id="kpi-grn-count">0</div>
					<div class="oerp__kpi-card__sub">Gazipur Store receipts awaiting HO confirmation</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--risk" id="kpi-quarantine" style="cursor:pointer;">
					<div class="oerp__kpi-card__label"><span>🔒 Quarantined / Vendor Claims</span> <i class="fa fa-shield"></i></div>
					<div class="oerp__kpi-card__value" id="kpi-quar-count">0</div>
					<div class="oerp__kpi-card__sub">Return-to-mill &amp; locked QC lots</div>
				</div>
			</div>

			<div class="oerp__panel">
				<div class="oerp__panel__title">Pipeline Funnel <span class="oerp__panel__actions"></span></div>
				<div class="oerp__panel__body"><div id="opc-funnel"></div></div>
			</div>

			<div class="opc-section-title">Active PO Pipeline</div>
			<div class="opc-kanban" id="opc-kanban"></div>

			<div class="opc-section-title">Delivery Timeline vs. Garment EX-FTY</div>
			<div class="opc-gantt" id="opc-gantt"></div>
		</div>

		<div class="opc-backdrop" id="opc-backdrop"></div>
		<div class="opc-drawer" id="opc-drawer"></div>
		<div class="opc-drawer" id="opc-convert-drawer"></div>
	`);

	/* ---------------- Category tabs ---------------- */
	$('#opc-tabs').on('click', '.oerp__filter-chip', function () {
		$('#opc-tabs .oerp__filter-chip').removeClass('oerp__filter-chip--active');
		$(this).addClass('oerp__filter-chip--active');
		state.category = $(this).attr('data-category');
		load_data();
	});

	/* ---------------- Mill filter chips ---------------- */
	$('#opc-mill-tabs').on('click', '.oerp__filter-chip', function () {
		$('#opc-mill-tabs .oerp__filter-chip').removeClass('oerp__filter-chip--active');
		$(this).addClass('oerp__filter-chip--active');
		state.mill = $(this).attr('data-mill');
		load_data();
	});

	/* ---------------- Drawer close ---------------- */
	$('#opc-backdrop').on('click', close_drawers);
	$(document).on('click', '.opc-drawer-close', close_drawers);

	/* ---------------- Entity tabs (5 real companies) ---------------- */
	function render_entity_tabs() {
		var ents = (state.data && state.data.entities) || [];
		if (!ents.length) return;
		var html = '<span class="text-muted" style="font-size: var(--oerp-text-xs); align-self: center;">Company:</span>' +
			ents.map(function (e) {
				var active = e.key === state.entity ? ' oerp__filter-chip--active' : '';
				return '<button class="oerp__filter-chip' + active + '" data-entity="' + e.key + '">' +
					(e.short_code === 'ALL' ? '🌐 All One Group' : escape_html(e.short_code)) + '</button>';
			}).join('');
		$('#opc-entity-tabs').html(html);
	}

	$('#opc-entity-tabs').on('click', '.oerp__filter-chip', function () {
		state.entity = $(this).attr('data-entity') || 'all';
		load_data();
	});

	/* ---------------- Data load ---------------- */
	function load_data() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.oneerp_procurement_cockpit.oneerp_procurement_cockpit.get_cockpit_data',
			args: { category: state.category, mill: state.mill, entity: state.entity },
			freeze: true,
			freeze_message: __('Loading Procurement Cockpit...'),
		}).then(function (r) {
			state.data = r.message;
			render_entity_tabs();
			render_all();
		});
	}

	function render_all() {
		render_kpis();
		render_funnel();
		render_kanban();
		render_gantt();
	}

	/* ---------------- Funnel chart (P3) ---------------- */
	function render_funnel() {
		var cols = state.data.kanban.columns || [];
		var cards = state.data.kanban.cards || {};
		var labels = cols.map(function (c) { return c.label.split(' ')[0]; });
		var values = cols.map(function (c) { return (cards[c.key] || []).length; });

		var fallback = '<table class="oerp__data-table"><thead><tr><th>Stage</th>' +
			'<th class="oerp__data-table__cell--num">POs</th></tr></thead><tbody>' +
			cols.map(function (c) {
				return '<tr><td>' + escape_html(c.label) + '</td>' +
					'<td class="oerp__data-table__cell--num oerp__data-table__cell--strong">' + (cards[c.key] || []).length + '</td></tr>';
			}).join('') + '</tbody></table>';

		OneERPCharts.mount(document.getElementById('opc-funnel'), {
			type: 'bar',
			labels: labels,
			series: [{ name: 'POs', values: values }],
			height: 200,
			barOptions: { spaceRatio: 0.4 },
		}, fallback);
	}

	/* ---------------- KPI cards ---------------- */
	function render_kpis() {
		var k = state.data.kpis;
		$('#kpi-req-count').text(k.requisitions_awaiting_po.count);
		$('#kpi-req-kg').text(fmt(k.requisitions_awaiting_po.total_kg, 0) + ' Kg pending conversion');
		$('#kpi-pi-count').text(k.awaiting_pi_lc.count);
		$('#kpi-pi-count').toggleClass('opc-blink', k.awaiting_pi_lc.count > 0);
		$('#kpi-risk-count').text(k.overdue_eta_risk.count);
		$('#kpi-grn-count').text(k.grns_pending_verification.count);
		$('#kpi-quar-count').text((k.quarantined_claims && k.quarantined_claims.count) || 0);

		$('#kpi-requisitions').css('cursor', 'pointer').off('click').on('click', open_convert_drawer);
		$('#kpi-quarantine').off('click').on('click', function () {
			frappe.route_options = { quarantine_status: ['in', ['Quarantined', 'Return to Mill']] };
			frappe.set_route('List', 'Garment QC Inspection');
		});
		$('#kpi-awaiting-pi').css('cursor', 'pointer').off('click').on('click', function () {
			show_po_list('⏳ Awaiting PI / LC Opening', state.data.kpis.awaiting_pi_lc.pos, 'orange');
		});
		$('#kpi-overdue').css('cursor', 'pointer').off('click').on('click', function () {
			show_po_list('🔴 Overdue / Critical ETA Risk', state.data.kpis.overdue_eta_risk.pos, 'red');
		});
		$('#kpi-grns').css('cursor', 'pointer').off('click').on('click', function () {
			frappe.set_route('List', 'Purchase Receipt');
		});
	}

	function show_po_list(title, pos, indicator) {
		if (!pos || !pos.length) {
			frappe.msgprint({ title: title, indicator: 'green', message: __('Nothing pending here. 🎉') });
			return;
		}
		var rows = pos.map(function (p) {
			return '<li class="opc-po-link"><a href="/app/purchase-order/' + encodeURIComponent(p) + '">' + p + '</a></li>';
		}).join('');
		frappe.msgprint({
			title: title,
			indicator: indicator,
			message: '<ul class="opc-po-list">' + rows + '</ul>',
		});
	}

	/* ---------------- Kanban ---------------- */
	function render_kanban() {
		var cols = state.data.kanban.columns;
		var cards = state.data.kanban.cards;
		var html = cols.map(function (col) {
			var col_cards = cards[col.key] || [];
			var col_html = col_cards.map(function (c) {
				return kanban_card_html(c);
			}).join('');
			return `
				<div class="opc-kanban-col" data-column="${col.key}">
					<div class="opc-kanban-head" style="border-top-color:${col.color}">
						<span class="opc-col-label">${col.label}</span>
						<span class="oerp__status-pill oerp__status-pill--neutral">${col_cards.length}</span>
					</div>
					<div class="opc-kanban-body">${col_html}</div>
				</div>`;
		}).join('');
		$('#opc-kanban').html(html);
		$('#opc-kanban').off('click', '.opc-po-card').on('click', '.opc-po-card', function () {
			var po = $(this).attr('data-po');
			open_edit_drawer(po);
		});
	}

	function kanban_card_html(c) {
		var warning = c.warning
			? `<span class="oerp__status-pill oerp__status-pill--risk">⚠️ ${escape_html(c.warning_reason)}</span>`
			: '';
		var eta = c.eta ? `<span class="oerp__status-pill ${c.warning ? 'oerp__status-pill--risk' : 'oerp__status-pill--info'}">ETA ${c.eta}</span>` : '';
		return `
			<div class="opc-po-card ${c.warning ? 'risk' : ''}" data-po="${c.po}">
				<div class="opc-card-top">
					<strong>${c.po}</strong>
					<span class="opc-mill-badge mill-${(c.mill || '').toLowerCase()}">${escape_html(c.mill || c.supplier)}</span>
				</div>
				<div class="opc-card-mid">
					<span class="opc-pi">PI: <strong>${escape_html(c.pi_no || '—')}</strong></span>
					${eta}
				</div>
				<div class="opc-card-stats">
					<span>${fmt(c.total_kg, 0)} Kg</span>
					<span>·</span>
					<span>${fmt(c.total_pcs, 0)} pcs</span>
				</div>
				<div class="opc-card-amount">${fmt(c.amount, 2)} ${escape_html(c.currency || '')}</div>
				${warning}
			</div>`;
	}

	/* ---------------- Edit drawer (slide-over) ---------------- */
	function open_edit_drawer(po_name) {
		var card = find_card(po_name);
		if (!card) return;

		var stage_options = ['Draft', 'Sent to Mill', 'PI Received & Confirmed', 'LC Opened',
			'In Transit', 'Partially Received', 'Delivered to Store']
			.map(function (s) {
				return `<option value="${s}" ${s === card.stage ? 'selected' : ''}>${s}</option>`;
			}).join('');

		$('#opc-drawer').html(`
			<div class="opc-drawer-head">
				<strong>Edit ${card.po}</strong>
				<span class="opc-mill-badge mill-${(card.mill || '').toLowerCase()}">${escape_html(card.mill || card.supplier)}</span>
				<button class="opc-drawer-close">✕</button>
			</div>
			<div class="opc-drawer-body">
				<div class="opc-field-row">
					<label>Supplier PI #</label>
					<input type="text" id="drawer-pi" class="form-control" value="${escape_attr(card.pi_no)}" placeholder="e.g. WY240717O / H24158">
				</div>
				<div class="opc-field-row">
					<label>Import BTB LC #</label>
					<input type="text" id="drawer-lc" class="form-control" value="${escape_attr(card.lc_no)}" placeholder="e.g. 0411010000123">
				</div>
				<div class="opc-field-row two-col">
					<div><label>Fabric ETD</label><input type="date" id="drawer-etd" class="form-control" value="${card.etd || ''}"></div>
					<div><label>Fabric ETA</label><input type="date" id="drawer-eta" class="form-control" value="${card.eta || ''}"></div>
				</div>
				<div class="opc-field-row">
					<label>Pipeline Stage</label>
					<select id="drawer-stage" class="form-control">${stage_options}</select>
				</div>

				<div class="opc-quick-advance">
					<button class="btn btn-xs btn-default" data-stage="Sent to Mill">→ Sent to Mill</button>
					<button class="btn btn-xs btn-default" data-stage="PI Received &amp; Confirmed">→ PI Confirmed</button>
					<button class="btn btn-xs btn-default" data-stage="In Transit">→ In Transit</button>
					<button class="btn btn-xs btn-default" data-stage="Delivered to Store">→ Received</button>
				</div>

				<div class="opc-drawer-card-info">
					<div>Fabrics: <strong>${escape_html(card.fabrics.join(', ') || '—')}</strong></div>
					<div>Garment EX-FTY: <strong>${card.ex_fty || '—'}</strong>
					${card.buffer_days !== null && card.buffer_days !== undefined
						? `<span class="oerp__status-pill ${card.buffer_days < 21 ? 'oerp__status-pill--risk' : 'oerp__status-pill--ok'}">${card.buffer_days >= 0 ? card.buffer_days + '-day buffer' : 'EX-FTY missed'}</span>` : ''}
					</div>
				</div>
			</div>
			<div class="opc-drawer-foot">
				<button class="btn btn-sm btn-default" id="drawer-open-po">Open Full PO</button>
				<button class="btn btn-sm btn-primary" id="drawer-save">💾 Save &amp; Sync to Master Sheet</button>
			</div>
		`).addClass('open');
		$('#opc-backdrop').addClass('open');

		$('#opc-drawer .opc-quick-advance button').off('click').on('click', function () {
			$('#drawer-stage').val($(this).attr('data-stage'));
		});

		$('#drawer-open-po').off('click').on('click', function () {
			frappe.set_route('Form', 'Purchase Order', po_name);
		});

		$('#drawer-save').off('click').on('click', function () {
			var updates = {
				custom_supplier_pi_no: $('#drawer-pi').val() || null,
				custom_lc_number: $('#drawer-lc').val() || null,
				custom_fabric_etd: $('#drawer-etd').val() || null,
				custom_fabric_eta: $('#drawer-eta').val() || null,
				custom_pipeline_stage: $('#drawer-stage').val(),
			};
			frappe.call({
				method: 'one_composite_erp.one_composite_erp.page.oneerp_procurement_cockpit.oneerp_procurement_cockpit.update_po_from_cockpit',
				args: { po_name: po_name, updates: JSON.stringify(updates) },
				freeze: true,
			}).then(function () {
				close_drawers();
				frappe.show_alert({
					message: __('{0} updated — synced back to Master Sheet', [po_name]),
					indicator: 'green',
				});
				load_data();
			});
		});
	}

	/* ---------------- Conversion drawer (KPI Card 1) ---------------- */
	function open_convert_drawer() {
		var reqs = (state.data && state.data.requisitions) || [];
		var suppliers = (state.data && state.data.supplier_options) || [];

		var by_mr = {};
		reqs.forEach(function (r) {
			(by_mr[r.mr] = by_mr[r.mr] || { buyer: r.buyer, season: r.season, lines: [] }).lines.push(r);
		});

		var supplier_opts = suppliers.map(function (s) {
			return `<option value="${escape_attr(s)}">${escape_html(s)}</option>`;
		}).join('');

		var groups = Object.keys(by_mr).map(function (mr) {
			var g = by_mr[mr];
			var lines = g.lines.map(function (l) {
				return `<tr>
					<td>${escape_html(l.fabric_code || '')}</td>
					<td>${escape_html(l.slot)}</td>
					<td class="text-right">${fmt(l.qty_kg, 0)} Kg</td>
					<td>${escape_html(l.finish_dia || '—')}</td>
					<td>${escape_html(l.style_code || '')}</td>
				</tr>`;
			}).join('');
			return `
				<div class="opc-conv-group" data-mr="${mr}">
					<div class="opc-conv-head">
						<strong>${mr}</strong>
						<span class="text-muted">${escape_html(g.buyer || '')} · ${escape_html(g.season || '')} · ${g.lines.length} lines · ${fmt(g.lines.reduce(function (a, b) { return a + b.qty_kg; }, 0), 0)} Kg</span>
					</div>
					<table class="table table-sm opc-conv-table">
						<thead><tr><th>Fabric</th><th>Slot</th><th class="text-right">Qty</th><th>Dia</th><th>Style</th></tr></thead>
						<tbody>${lines}</tbody>
					</table>
					<div class="opc-conv-controls">
						<select class="form-control conv-supplier">${supplier_opts}</select>
						<input type="text" class="form-control conv-pi" placeholder="Supplier PI #">
						<input type="date" class="form-control conv-etd" title="Fabric ETD">
						<input type="date" class="form-control conv-eta" title="Fabric ETA">
						<button class="btn btn-primary btn-sm conv-btn">⚡ 1-Click Create PO</button>
					</div>
				</div>`;
		}).join('');

		$('#opc-convert-drawer').html(`
			<div class="opc-drawer-head">
				<strong>1-Click PO Conversion</strong>
				<span class="text-muted">${reqs.length} pending requisition lines</span>
				<button class="opc-drawer-close">✕</button>
			</div>
			<div class="opc-drawer-body">
				${groups || '<div class="text-muted" style="padding:20px;">No requisitions awaiting PO. Run "Sync & Explode from Master Sheet" to generate requisitions first.</div>'}
			</div>
		`).addClass('open');
		$('#opc-backdrop').addClass('open');

		$('#opc-convert-drawer').off('click', '.conv-btn').on('click', '.conv-btn', function () {
			var $group = $(this).closest('.opc-conv-group');
			var mr = $group.attr('data-mr');
			frappe.call({
				method: 'one_composite_erp.one_composite_erp.page.oneerp_procurement_cockpit.oneerp_procurement_cockpit.convert_requisitions_to_po',
				args: {
					material_request: mr,
					supplier: $group.find('.conv-supplier').val(),
					pi_no: $group.find('.conv-pi').val() || null,
					fabric_etd: $group.find('.conv-etd').val() || null,
					fabric_eta: $group.find('.conv-eta').val() || null,
				},
				freeze: true,
			}).then(function (r) {
				var res = r.message;
				frappe.show_alert({
					message: __('PO {0} {1} with {2} lines', [res.po, res.created ? 'created' : 'updated', res.lines]),
					indicator: 'green',
				});
				load_data();
				open_convert_drawer(); // refresh the drawer
			});
		});
	}

	/* ---------------- Gantt ---------------- */
	function render_gantt() {
		var rows = state.data.gantt || [];
		if (!rows.length) {
			$('#opc-gantt').html('<div class="opc-empty">No active PO timelines with ETD / ETA. Populate PO Fabric ETD / ETA to see the delivery timeline.</div>');
			return;
		}

		var dates = [];
		rows.forEach(function (r) {
			if (r.etd) dates.push(new Date(r.etd));
			if (r.eta) dates.push(new Date(r.eta));
			if (r.ex_fty) dates.push(new Date(r.ex_fty));
		});
		var min = new Date(Math.min.apply(null, dates));
		var max = new Date(Math.max.apply(null, dates));
		min.setDate(min.getDate() - 3);
		max.setDate(max.getDate() + 3);
		var range_days = Math.max(1, Math.round((max - min) / 86400000));

		function pct(dstr) {
			var d = new Date(dstr);
			return Math.max(0, Math.min(100, ((d - min) / (range_days * 86400000)) * 100));
		}

		var ticks = [];
		var tick_count = 6;
		for (var i = 0; i <= tick_count; i++) {
			var t = new Date(min.getTime() + (range_days * 86400000 * i) / tick_count);
			ticks.push('<div class="opc-gantt-tick" style="left:' + (i / tick_count) * 100 + '%">' + t.toISOString().slice(5, 10) + '</div>');
		}

		var body = rows.map(function (r) {
			var start = r.etd || r.eta;
			var end = r.eta || r.etd;
			var left = pct(start);
			var right = pct(end);
			var width = Math.max(1.5, right - left);
			var buffer_chip = '';
			if (r.ex_fty && r.eta) {
				var b = r.buffer_days;
				if (b !== null && b !== undefined) {
					buffer_chip = b >= 21
						? `<span class="opc-buffer-chip ok">${b} Days Cutting/Sewing Buffer</span>`
						: `<span class="opc-buffer-chip critical">CRITICAL: Only ${b} Days Buffer</span>`;
				}
			}
			var ex_fty_marker = r.ex_fty
				? `<div class="opc-exfty-marker" style="left:${pct(r.ex_fty)}%" title="EX-FTY ${r.ex_fty}"></div>`
				: '';
			return `
				<div class="opc-gantt-row">
					<div class="opc-gantt-label" title="${escape_attr(r.po)}">${escape_html(r.label)}
						<div class="opc-gantt-sub">${escape_html(r.po)}${buffer_chip}</div>
					</div>
					<div class="opc-gantt-track">
						${ex_fty_marker}
						<div class="opc-gantt-bar ${r.critical ? 'critical' : ''}" style="left:${left}%;width:${width}%"
							title="ETD ${start} → ETA ${end}"></div>
					</div>
				</div>`;
		}).join('');

		$('#opc-gantt').html(`
			<div class="opc-gantt-head">
				<div class="opc-gantt-label"><strong>PO / PI</strong></div>
				<div class="opc-gantt-track"><div class="opc-gantt-axis">${ticks.join('')}</div></div>
			</div>
			${body}
			<div class="opc-gantt-legend">
				<span><i class="opc-legend-bar"></i> Fabric ETD → ETA</span>
				<span><i class="opc-legend-exfty"></i> Garment EX-FTY deadline</span>
			</div>
		`);
	}

	/* ---------------- Sync & Explode ---------------- */
	function sync_and_explode() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.utils.procurement_exploder.explode_master_sheet_to_procurement',
			args: { auto_create_po: true },
			freeze: true,
			freeze_message: __('Syncing & Exploding Master Sheet rows...'),
		}).then(function (r) {
			var d = r.message;
			frappe.msgprint({
				title: __('🔄 Sync & Explode Complete'),
				indicator: 'blue',
				message: `
					<table class="table table-sm" style="margin:0;">
						<tr><td>Master Sheet rows scanned</td><td class="text-right"><strong>${d.rows_scanned}</strong></td></tr>
						<tr><td>Rows with fabric exploded</td><td class="text-right"><strong>${d.rows_with_fabric}</strong> (${fmt(d.total_required_kg, 0)} Kg)</td></tr>
						<tr><td>Requisitions (PR) created / updated</td><td class="text-right"><strong>${d.prs_created} / ${d.prs_updated}</strong></td></tr>
						<tr><td>PR lines created / updated</td><td class="text-right"><strong>${d.mr_lines_created} / ${d.mr_lines_updated}</strong></td></tr>
						<tr><td>Purchase Orders created / updated</td><td class="text-right"><strong>${d.pos_created} / ${d.pos_updated}</strong></td></tr>
					</table>`,
			});
			load_data();
		});
	}

	/* ---------------- Helpers ---------------- */
	function find_card(po_name) {
		var cards = state.data.kanban.cards;
		var all = Object.keys(cards).reduce(function (acc, k) { return acc.concat(cards[k]); }, []);
		return all.find(function (c) { return c.po === po_name; });
	}

	function close_drawers() {
		$('#opc-drawer, #opc-convert-drawer').removeClass('open');
		$('#opc-backdrop').removeClass('open');
	}

	function fmt(n, precision) {
		return (Number(n) || 0).toLocaleString('en-US', {
			minimumFractionDigits: precision || 0,
			maximumFractionDigits: precision || 0,
		});
	}

	function escape_html(s) {
		return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
			return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m];
		});
	}

	function escape_attr(s) {
		return escape_html(s);
	}

	load_data();
};
