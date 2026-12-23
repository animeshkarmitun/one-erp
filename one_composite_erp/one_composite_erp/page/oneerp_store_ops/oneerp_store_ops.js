/* ======================================================================
 * Prompt 16: OneERP Tablet Store Operations
 * /app/oneerp-store-ops  (Factory Store Keeper, Gazipur)
 * Bilingual (Bangla/English), giant touch cards, barcode GRN labels
 * ====================================================================== */
frappe.pages['oneerp-store-ops'].on_page_load = function (wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('OneERP Store Operations'),
		single_column: true,
	});

	frappe.require('/assets/one_composite_erp/css/oneerp_tablet_screens.css');

	var state = { data: null, store: 'fabric', lang: store_lang() };

	page.add_inner_button(__('+ Batch Card (OCML-QR-125)'), function () {
		frappe.set_route('List', 'Fabric Batch Card');
	}, 'records');
	page.add_inner_button(__('+ Subcontract Challan (P/E)'), function () {
		frappe.set_route('List', 'Subcontract Challan');
	}, 'records');
	page.add_inner_button(__('Refresh'), function () { load_data(); }, 'refresh');

	$(wrapper).find('.layout-main-section').append(`
		<div class="oerp-theme--dark" style="font-family: var(--oerp-font-family);">
		<div class="tab-wrapper">
			<div class="tab-lang-toggle">
				<button class="tab-lang-btn" data-lang="en">English</button>
				<span class="tab-sep">|</span>
				<button class="tab-lang-btn" data-lang="bn">🌐 বাংলা</button>
			</div>

			<div class="tab-store-tabs" id="tab-store-tabs"></div>

			<div class="tab-giant-grid">
				<div class="tab-giant-card accent-blue" id="card-receive">
					<div class="tab-giant-icon">📥</div>
					<div class="tab-giant-title" data-en="RECEIVE GOODS" data-bn="মালামাল গ্রহণ">RECEIVE GOODS</div>
					<div class="tab-giant-sub" data-en="Scan GRN · Expected deliveries today" data-bn="GRN স্ক্যান · আজকের প্রত্যাশিত ডেলিভারি">Scan GRN · Expected deliveries today</div>
					<div class="tab-giant-count" id="receive-count">0</div>
				</div>
				<div class="tab-giant-card accent-amber" id="card-issue">
					<div class="tab-giant-icon">📤</div>
					<div class="tab-giant-title" data-en="ISSUE MATERIALS" data-bn="মালামাল ইস্যু">ISSUE MATERIALS</div>
					<div class="tab-giant-sub" data-en="Scan requisition · Issue to Cutting" data-bn="রিকুইজিশন স্ক্যান · কাটিংয়ে ইস্যু">Scan requisition · Issue to Cutting</div>
					<div class="tab-giant-count" id="issue-count">0</div>
				</div>
				<div class="tab-giant-card accent-green" id="card-count">
					<div class="tab-giant-icon">📋</div>
					<div class="tab-giant-title" data-en="PHYSICAL STOCK COUNT" data-bn="স্টক গণনা">PHYSICAL STOCK COUNT</div>
					<div class="tab-giant-sub" data-en="Barcode lookup · Variance adjustment" data-bn="বারকোড লুকআপ · ভ্যারিয়েন্স অ্যাডজাস্টমেন্ট">Barcode lookup · Variance adjustment</div>
					<div class="tab-giant-count" id="count-qty">—</div>
				</div>
			</div>

			<div class="tab-bottom-grid">
				<div class="tab-panel">
					<div class="tab-panel-title" data-en="Today's Real-Time Store Activity" data-bn="আজকের রিয়েল-টাইম স্টোর অ্যাক্টিভিটি">Today's Real-Time Store Activity</div>
					<div id="tab-feed"></div>
				</div>
				<div class="tab-panel">
					<div class="tab-panel-title" data-en="⚠️ Low Stock Alerts" data-bn="⚠️ লো স্টক অ্যালার্ট">⚠️ Low Stock Alerts</div>
					<div id="tab-alerts"></div>
				</div>
			</div>
		</div>

		<div class="tab-backdrop" id="tab-backdrop"></div>
		<div class="tab-drawer" id="tab-drawer"></div>
		</div>
	`);

	/* ---------------- Language toggle ---------------- */
	$('.tab-lang-toggle').on('click', '.tab-lang-btn', function () {
		state.lang = $(this).attr('data-lang');
		try { localStorage.setItem('oneerp_lang', state.lang); } catch (e) {}
		apply_lang();
	});

	function store_lang() {
		try { return localStorage.getItem('oneerp_lang') || 'en'; } catch (e) { return 'en'; }
	}

	function t(en, bn) { return state.lang === 'bn' ? bn : en; }

	function apply_lang() {
		$('[data-en][data-bn]').each(function () {
			$(this).text($(this).attr(state.lang === 'bn' ? 'data-bn' : 'data-en'));
		});
		$('.tab-lang-btn').removeClass('active');
		$('.tab-lang-btn[data-lang="' + state.lang + '"]').addClass('active');
		if (state.data) render_all();
	}

	/* ---------------- Data ---------------- */
	function load_data() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops.get_store_ops_data',
			freeze: true,
		}).then(function (r) {
			state.data = r.message;
			render_all();
		});
	}

	function render_all() {
		render_tabs();
		$('#receive-count').text((state.data.expected_deliveries || []).length);
		$('#issue-count').text((state.data.pending_requisitions || []).filter(function (r) { return !r.issued; }).length);
		render_feed();
		render_alerts();
	}

	function render_tabs() {
		var html = (state.data.stores || []).map(function (s) {
			var active = s.key === state.store ? 'active' : '';
			var label = state.lang === 'bn' && s.label_bn ? s.label_bn : s.label;
			return '<button class="tab-store-btn ' + active + '" data-store="' + s.key + '">' +
				(active ? '● ' : '') + esc(label) + '</button>';
		}).join('');
		$('#tab-store-tabs').html(html);
	}

	$('#tab-store-tabs').on('click', '.tab-store-btn', function () {
		state.store = $(this).attr('data-store');
		render_tabs();
	});

	function render_feed() {
		var feed = state.data.activity_feed || [];
		var html = feed.map(function (f) {
			var cls = f.kind === 'received' ? 'feed-received' : f.kind === 'issued' ? 'feed-issued' : 'feed-qc-rejected';
			var kind_txt = f.kind === 'received'
				? t('Received', 'গৃহীত') : f.kind === 'issued' ? t('Issued to Cutting', 'কাটিংয়ে ইস্যু') : t('QC Rejected', 'কিউসি বাতিল');
			return '<div class="tab-feed-row ' + cls + '">' +
				'<span class="feed-icon">' + f.icon + '</span>' +
				'<span class="feed-kind">' + esc(kind_txt) + '</span>' +
				'<span class="feed-text">' + esc(f.text) + '</span>' +
				'<span class="feed-time">' + esc((f.time || '').slice(0, 5)) + '</span></div>';
		}).join('');
		$('#tab-feed').html(html || '<div class="tab-empty">' + esc(t('No store activity yet today.', 'আজ এখনো কোনো স্টোর অ্যাক্টিভিটি নেই।')) + '</div>');
	}

	function render_alerts() {
		var alerts = state.data.low_stock_alerts || [];
		var html = alerts.map(function (a) {
			return '<div class="tab-alert-row"><span class="alert-code">' + esc(a.item_code) + '</span>' +
				'<span class="alert-text">' + esc(t('0 in', 'স্টকে 0')) + ' ' + esc(a.warehouse) + '</span></div>';
		}).join('');
		$('#tab-alerts').html(html || '<div class="tab-empty">' + esc(t('No low stock alerts. 🎉', 'কোনো লো স্টক অ্যালার্ট নেই। 🎉')) + '</div>');
	}

	/* ---------------- Card 1: RECEIVE GOODS ---------------- */
	$('#card-receive').on('click', open_receive_modal);

	function open_receive_modal() {
		var deliveries = state.data.expected_deliveries || [];
		var html = deliveries.map(function (d) {
			var items = d.items.map(function (i) {
				return '<div class="recv-item">' +
					'<strong>' + esc(i.fabric_code) + '</strong>' +
					'<span>' + fmt(i.qty_kg) + ' Kg' + (i.finish_dia ? ' · ' + esc(i.finish_dia) : '') + '</span></div>';
			}).join('');
			return '<div class="recv-po" data-po="' + esc(d.po) + '">' +
				'<div class="recv-po-head"><strong>' + esc(d.po) + '</strong>' +
				'<span class="recv-mill">' + esc(d.mill) + '</span>' +
				'<span class="recv-pi">PI: ' + esc(d.pi_no || '—') + '</span>' +
				(d.eta_today ? '<span class="recv-today">' + esc(t('TODAY', 'আজ')) + '</span>' : '') +
				'<span class="recv-eta">ETA ' + esc(d.eta) + '</span></div>' +
				'<div class="recv-items">' + items + '</div>' +
				'<button class="btn btn-primary btn-sm recv-open">' + esc(t('▸ Receive this PO', '▸ এই PO গ্রহণ করুন')) + '</button></div>';
		}).join('');
		open_drawer(t('📥 Receive Goods — Expected Deliveries', '📥 মালামাল গ্রহণ — প্রত্যাশিত ডেলিভারি'), html || empty_msg());
		$('#tab-drawer').off('click', '.recv-open').on('click', '.recv-open', function () {
			open_roll_entry($(this).closest('.recv-po').attr('data-po'));
		});
	}

	function open_roll_entry(po_name) {
		var po = state.data.expected_deliveries.filter(function (d) { return d.po === po_name; })[0];
		var rows = (po.items || []).map(function (i, idx) {
			return '<div class="roll-entry" data-item="' + esc(i.item_code) + '" data-qty="' + i.qty_kg + '">' +
				'<div class="roll-entry-head"><strong>' + esc(i.fabric_code) + '</strong><span>' + fmt(i.qty_kg) + ' Kg expected</span></div>' +
				'<div class="roll-grid">' +
				'<div><label>' + esc(t('Receive Qty (Kg)', 'গ্রহণ পরিমাণ (কেজি)')) + '</label><input type="number" class="form-control roll-qty" value="' + i.qty_kg + '"></div>' +
				'<div><label>' + esc(t('Roll #', 'রোল #')) + '</label><input type="text" class="form-control roll-no" value="R' + (idx + 1) + '"></div>' +
				'<div><label>' + esc(t('Shade / Lot #', 'শেড / লট #')) + '</label><input type="text" class="form-control roll-shade" value="SH-' + String(idx + 1).padStart(3, '0') + '"></div>' +
				'<div><label>' + esc(t('Actual GSM', 'প্রকৃত জিএসএম')) + '</label><input type="number" class="form-control roll-gsm" value="' + (i.gsm || 145) + '"></div>' +
				'<div><label>' + esc(t('Actual Dia (inch)', 'প্রকৃত ডায়া (ইঞ্চি)')) + '</label><input type="number" class="form-control roll-dia" step="0.5" value="59"></div>' +
				'<div><label>' + esc(t('D65 Shade Band', 'D65 শেড ব্যান্ড')) + '</label><select class="form-control roll-shade-band"><option>Shade A</option><option>Shade B</option><option>Shade C</option></select></div>' +
				'</div></div>';
		}).join('');
		var html = '<div class="drawer-note">' + esc(t('Fill roll details then generate barcoded GRN labels.', 'রোলের বিবরণ পূরণ করে বারকোডেড GRN লেবেল তৈরি করুন।')) + '</div>' +
			'<label style="display:flex;align-items:center;gap:8px;margin-bottom:12px;font-size:12.5px;font-weight:700;color:var(--oerp-warn-fg);background:var(--oerp-warn-bg);padding:8px 12px;border-radius:8px;cursor:pointer;">' +
			'<input type="checkbox" id="roll-route-qc-hold" checked> ' +
			esc(t('Route to Incoming QC Hold (Required by SOP)', 'ইনকামিং কিউসি হোল্ডে পাঠান (SOP অনুযায়ী বাধ্যতামূলক)')) + '</label>' +
			rows +
			'<button type="button" class="btn btn-default btn-block" id="roll-camera-btn" style="margin-top:8px;">📷 ' +
			esc(t('Attach Swatch Photo (Camera)', 'সোয়াচ ছবি তুলুন (ক্যামেরা)')) + '</button>' +
			'<div id="roll-photo-status" style="font-size:12px;color:var(--oerp-ok-fg);margin-top:6px;"></div>' +
			'<button class="btn btn-primary btn-block" id="roll-receive-btn" style="margin-top:14px;">' +
			esc(t('✅ Generate Roll Barcode & Receive', '✅ রোল বারকোড তৈরি করে গ্রহণ করুন')) + '</button>';

		open_drawer(t('📥 Receive') + ' — ' + po_name, html);

		$('#roll-camera-btn').off('click').on('click', function () {
			if (window.oneerp && window.oneerp.captureAndUploadPhoto) {
				window.oneerp.captureAndUploadPhoto({
					onSuccess: function (url) {
						$('#roll-photo-status').text('✅ ' + t('Swatch uploaded: ', 'সোয়াচ আপলোড হয়েছে: ') + url);
					}
				});
			}
		});

		$('#roll-receive-btn').off('click').on('click', function () {
			var rolls = [];
			$('#tab-drawer .roll-entry').each(function () {
				rolls.push({
					item_code: $(this).attr('data-item'),
					qty: Number($(this).find('.roll-qty').val()) || 0,
					roll_no: $(this).find('.roll-no').val(),
					shade_lot: $(this).find('.roll-shade').val(),
					actual_gsm: Number($(this).find('.roll-gsm').val()) || null,
					actual_dia_inch: Number($(this).find('.roll-dia').val()) || null,
				});
			});
			var route_qc = $('#roll-route-qc-hold').is(':checked') ? 1 : 0;
			frappe.call({
				method: 'one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops.receive_goods_from_po',
				args: { po_name: po_name, received_rolls: JSON.stringify(rolls), route_to_qc_hold: route_qc },
				freeze: true,
			}).then(function (r) {
				show_barcode_labels(r.message);
				load_data();
			});
		});
	}

	function show_barcode_labels(result) {
		var labels = (result.rolls || []).map(function (r) {
			var stripes = barcode_stripes(r.barcoded_roll_id);
			return '<div class="barcode-label"><div class="barcode-rows">' + stripes + '</div>' +
				'<div class="barcode-id">' + esc(r.barcoded_roll_id) + '</div>' +
				'<div class="barcode-meta">' + esc(r.item_code) + ' · Roll ' + esc(r.roll_no || '') +
				' · ' + esc(r.shade_lot || '') + ' · ' + fmt(r.qty) + ' Kg</div>' +
				'<button class="btn btn-default btn-xs barcode-print">' + esc(t('🖨 Print', '🖨 প্রিন্ট')) + '</button></div>';
		}).join('');
		open_drawer(t('✅ GRN Created', '✅ GRN তৈরি হয়েছে') + ' — ' + result.grn, labels);
		$('.barcode-print').on('click', function () { window.print(); });
	}

	function barcode_stripes(id) {
		// Deterministic Code-128 style stripe pattern for the demo label
		var out = '';
		for (var i = 0; i < id.length; i++) {
			var w = (id.charCodeAt(i) % 4) + 1;
			var gap = ((id.charCodeAt(i) >> 2) % 3) + 1;
			out += '<span style="display:inline-block;width:' + w + 'px;height:54px;background:#0f172a;margin-right:' + gap + 'px"></span>';
		}
		return out;
	}

	/* ---------------- Card 2: ISSUE MATERIALS ---------------- */
	$('#card-issue').on('click', function () {
		var reqs = (state.data.pending_requisitions || []).filter(function (r) { return !r.issued; });
		var html = reqs.map(function (r) {
			var lines = r.lines.map(function (l) {
				return '<div class="recv-item"><strong>' + esc(l.fabric_code) + '</strong><span>' + fmt(l.qty) + ' ' + esc(t('Kg to Cutting', 'কেজি কাটিংয়ে')) + '</span></div>';
			}).join('');
			return '<div class="recv-po" data-mr="' + esc(r.mr) + '">' +
				'<div class="recv-po-head"><strong>' + esc(r.title) + '</strong>' +
				'<span class="recv-mill">' + esc(r.buyer || '') + '</span></div>' +
				'<div class="recv-items">' + lines + '</div>' +
				'<button class="btn btn-warning btn-sm issue-btn">' + esc(t('⚡ 1-Tap Issue to Cutting', '⚡ এক-ট্যাপে কাটিংয়ে ইস্যু')) + '</button></div>';
		}).join('');
		open_drawer(t('📤 Issue Materials — Pending Requisitions', '📤 মালামাল ইস্যু — পেন্ডিং রিকুইজিশন'), html || empty_msg());
		$('#tab-drawer').off('click', '.issue-btn').on('click', '.issue-btn', function () {
			var mr = $(this).closest('.recv-po').attr('data-mr');
			frappe.confirm(__('Issue {0} from Fabric Store to Cutting?', [mr]), function () {
				frappe.call({
					method: 'one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops.issue_requisition_to_cutting',
					args: { material_request: mr },
					freeze: true,
				}).then(function (r) {
					frappe.show_alert({ message: __('Stock Entry {0} issued ✅', [r.message.stock_entry]), indicator: 'green' });
					close_drawer();
					load_data();
				});
			});
		});
	});

	/* ---------------- Card 3: PHYSICAL STOCK COUNT ---------------- */
	$('#card-count').on('click', function () {
		var html =
			'<div class="roll-grid"><div style="grid-column:1/3">' +
			'<label>' + esc(t('Scan / search item or barcode', 'আইটেম বা বারকোড স্ক্যান করুন')) + '</label>' +
			'<div class="input-group"><input type="text" class="form-control" id="stock-query" placeholder="' + esc(t('e.g. KNT1357 / OCM-ROLL-001', 'যেমন KNT1357 / OCM-ROLL-001')) + '">' +
			'<button class="btn btn-primary" id="stock-lookup">' + esc(t('Lookup', 'খুঁজুন')) + '</button></div></div></div>' +
			'<div id="stock-results" style="margin-top:14px;"></div>' +
			'<div id="stock-adjust" style="margin-top:14px;"></div>';
		open_drawer(t('📋 Physical Stock Count', '📋 স্টক গণনা'), html);
		$('#stock-lookup').off('click').on('click', do_lookup);
		$('#stock-query').off('keypress').on('keypress', function (e) { if (e.which === 13) do_lookup(); });

		function do_lookup() {
			frappe.call({
				method: 'one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops.lookup_item_stock',
				args: { query: $('#stock-query').val() },
			}).then(function (r) {
				var rows = (r.message.items || []).map(function (b) {
					return '<tr class="stock-row" data-item="' + esc(b.item_code) + '" data-wh="' + esc(b.warehouse) + '" data-qty="' + b.actual_qty + '" data-rate="' + (b.valuation_rate || 1) + '">' +
						'<td>' + esc(b.item_code) + '</td><td>' + esc(b.warehouse) + '</td>' +
						'<td class="text-right">' + fmt(b.actual_qty) + '</td></tr>';
				}).join('');
				$('#stock-results').html(rows
					? '<table class="table table-sm"><thead><tr><th>' + esc(t('Item', 'আইটেম')) + '</th><th>' + esc(t('Warehouse', 'গুদাম')) + '</th><th class="text-right">' + esc(t('Qty', 'পরিমাণ')) + '</th></tr></thead><tbody>' + rows + '</tbody></table>'
					: empty_msg());
				$('#stock-results').off('click', '.stock-row').on('click', '.stock-row', function () {
					var $r = $(this);
					$('#stock-adjust').html(
						'<div class="roll-grid">' +
						'<div><label>' + esc(t('Counted Qty', 'গণনাকৃত পরিমাণ')) + '</label><input type="number" id="counted-qty" class="form-control" value="' + $r.attr('data-qty') + '"></div>' +
						'<div style="align-self:end"><button class="btn btn-primary" id="adjust-btn">' + esc(t('⚖ Adjust Variance', '⚖ ভ্যারিয়েন্স অ্যাডজাস্ট')) + '</button></div></div>');
					$('#adjust-btn').off('click').on('click', function () {
						frappe.call({
							method: 'one_composite_erp.one_composite_erp.page.oneerp_store_ops.oneerp_store_ops.adjust_stock_variance',
							args: {
								item_code: $r.attr('data-item'),
								warehouse: $r.attr('data-wh'),
								counted_qty: $('#counted-qty').val(),
								valuation_rate: $r.attr('data-rate') || 1,
							},
							freeze: true,
						}).then(function (resp) {
							frappe.show_alert({ message: __('Variance adjusted via {0}', [resp.message.stock_reconciliation]), indicator: 'green' });
							close_drawer();
							load_data();
						});
					});
				});
			});
		}
	});

	/* ---------------- Drawer helpers ---------------- */
	function open_drawer(title, body_html) {
		$('#tab-drawer').html(
			'<div class="tab-drawer-head"><strong>' + title + '</strong><button class="tab-drawer-close">✕</button></div>' +
			'<div class="tab-drawer-body">' + body_html + '</div>'
		).addClass('open');
		$('#tab-backdrop').addClass('open');
	}

	function close_drawer() {
		$('#tab-drawer').removeClass('open');
		$('#tab-backdrop').removeClass('open');
	}

	function empty_msg() {
		return '<div class="tab-empty">' + esc(t('Nothing pending right now. 🎉', 'এই মুহূর্তে কিছু পেন্ডিং নেই। 🎉')) + '</div>';
	}

	function fmt(n) { return (Number(n) || 0).toLocaleString('en-US'); }

	function esc(s) {
		return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
			return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m];
		});
	}

	$('#tab-backdrop').on('click', close_drawer);
	$(document).on('click', '.tab-drawer-close', close_drawer);

	apply_lang();
	load_data();
};
