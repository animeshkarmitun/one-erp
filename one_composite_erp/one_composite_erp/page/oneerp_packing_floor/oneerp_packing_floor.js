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

	var I18N = {
		en: {
			title: 'OneERP Finishing & Packing Floor',
			moisture_title: '💧 Moisture SOP Gate',
			packing_room: 'Packing Room',
			dehum_room: 'Dehumidifying',
			rh_ok: 'OK (≤65%)',
			rh_hold: 'HOLD → Dehumidify',
			pack_spec_btn: '📦 Packing Spec / Polybag',
			log_rh_btn: '+ Log Hourly RH',
			lang_btn: 'বাংলা',
			kpi_lines: 'Lines Awaiting Packing',
			kpi_lines_sub: 'sales order lines',
			kpi_awaiting: 'PCS Awaiting Packing',
			kpi_awaiting_sub: 'balance pieces',
			kpi_packed: 'PCS Packed / Shipped',
			kpi_packed_sub: 'cumulative',
			kpi_urgent: 'EX-FTY Within 10 Days',
			kpi_urgent_sub: 'lines still open',
			search_ph: 'Search Bulk #, HBI PO, Style, Buyer, Merchandiser...',
			chip_all: 'All',
			chip_urgent: 'Urgent ≤10d',
			chip_overdue: 'Overdue',
			th_bulk: 'Bulk #',
			th_po: 'HBI PO',
			th_style: 'Style',
			th_buyer: 'Buyer',
			th_mrcd: 'Merchandiser',
			th_confirmed: 'Confirmed',
			th_packed: 'Packed',
			th_balance: 'Balance',
			th_exfty: 'EX-FTY',
			th_clock: 'Clock',
			empty: 'No matching packing lines.',
		},
		bn: {
			title: 'ওয়ানইআরপি ফিনিশিং ও প্যাকিং ফ্লোর',
			moisture_title: '💧 আর্দ্রতা এসওপি গেট (Moisture Gate)',
			packing_room: 'প্যাকিং রুম',
			dehum_room: 'ডিহিউমিডিফাইং',
			rh_ok: 'ঠিক আছে (≤৬৫%)',
			rh_hold: 'হোল্ড → ডিহিউমিডিফাই করুন',
			pack_spec_btn: '📦 পলিব্যাগ / সাইজ ম্যাট্রিক্স',
			log_rh_btn: '+ ঘণ্টার আর্দ্রতা (RH)',
			lang_btn: 'English',
			kpi_lines: 'প্যাকিংয়ের অপেক্ষায় লাইন',
			kpi_lines_sub: 'সেলস অর্ডার লাইন',
			kpi_awaiting: 'প্যাকিং বাকি পিস (PCS)',
			kpi_awaiting_sub: 'ব্যালেন্স পিস',
			kpi_packed: 'প্যাকড / শিপড পিস',
			kpi_packed_sub: 'মোট জমা',
			kpi_urgent: '১০ দিনের মধ্যে EX-FTY',
			kpi_urgent_sub: 'খোলা লাইন',
			search_ph: 'বাল্ক #, PO, স্টাইল, বায়ার, মার্চেন্ডাইজার খুঁজুন...',
			chip_all: 'সব',
			chip_urgent: 'জরুরি ≤১০ দিন',
			chip_overdue: 'মেয়াদোত্তীর্ণ',
			th_bulk: 'বাল্ক #',
			th_po: 'HBI PO',
			th_style: 'স্টাইল',
			th_buyer: 'বায়ার',
			th_mrcd: 'মার্চেন্ডাইজার',
			th_confirmed: 'নিশ্চিত',
			th_packed: 'প্যাকড',
			th_balance: 'বাকি',
			th_exfty: 'EX-FTY',
			th_clock: 'সময়',
			empty: 'কোনো প্যাকিং লাইন পাওয়া যায়নি।',
		},
	};
	var curLang = (window.localStorage && localStorage.getItem('oerp_opf_lang')) === 'bn' ? 'bn' : 'en';
	function t(key) { return (I18N[curLang] && I18N[curLang][key]) || I18N.en[key] || key; }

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
					<strong id="opf-moisture-label" style="font-size:13px;">💧 Moisture SOP Gate</strong>
					<span id="opf-rh-packing" class="oerp__status-pill oerp__status-pill--neutral">Packing Room: —</span>
					<span id="opf-rh-dehum" class="oerp__status-pill oerp__status-pill--neutral">Dehumidifying: —</span>
				</div>
				<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
					<button type="button" id="opf-lang-toggle" style="background:transparent;color:var(--oerp-text);border:1px solid var(--oerp-border-strong);border-radius:var(--oerp-radius-sm);padding:6px 12px;font-size:12.5px;font-weight:700;cursor:pointer;min-height:36px;">বাংলা</button>
					<button type="button" id="opf-pack-spec-btn" style="background:transparent;color:var(--oerp-text);border:1px solid var(--oerp-border-strong);border-radius:var(--oerp-radius-sm);padding:6px 12px;font-size:12.5px;font-weight:600;cursor:pointer;min-height:36px;">📦 Packing Spec / Polybag</button>
					<button type="button" id="opf-log-rh-btn" style="background:var(--oerp-primary);color:#ffffff;border:0;border-radius:var(--oerp-radius-sm);padding:7px 14px;font-size:12.5px;font-weight:700;cursor:pointer;min-height:36px;">+ Log Hourly RH</button>
				</div>
			</div>
			<div class="oerp__kpi-grid">
				<div class="oerp__kpi-card oerp__kpi-card--info">
					<div class="oerp__kpi-card__label" data-i18n="kpi_lines">Lines Awaiting Packing</div>
					<div class="oerp__kpi-card__value" id="opf-lines">0</div>
					<div class="oerp__kpi-card__sub" data-i18n="kpi_lines_sub">sales order lines</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--warn">
					<div class="oerp__kpi-card__label" data-i18n="kpi_awaiting">PCS Awaiting Packing</div>
					<div class="oerp__kpi-card__value" id="opf-awaiting">0</div>
					<div class="oerp__kpi-card__sub" data-i18n="kpi_awaiting_sub">balance pieces</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--ok">
					<div class="oerp__kpi-card__label" data-i18n="kpi_packed">PCS Packed / Shipped</div>
					<div class="oerp__kpi-card__value" id="opf-packed">0</div>
					<div class="oerp__kpi-card__sub" data-i18n="kpi_packed_sub">cumulative</div>
				</div>
				<div class="oerp__kpi-card oerp__kpi-card--risk">
					<div class="oerp__kpi-card__label" data-i18n="kpi_urgent">EX-FTY Within 10 Days</div>
					<div class="oerp__kpi-card__value" id="opf-urgent">0</div>
					<div class="oerp__kpi-card__sub" data-i18n="kpi_urgent_sub">lines still open</div>
				</div>
			</div>
			<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin:14px 0 10px;">
				<input type="search" id="opf-search" placeholder="Search Bulk #, HBI PO, Style, Buyer, Merchandiser..." style="flex:1;min-width:220px;max-width:380px;background:var(--oerp-surface);color:var(--oerp-text);border:1px solid var(--oerp-border-strong);border-radius:var(--oerp-radius-sm);padding:7px 12px;font-size:13px;">
				<div style="display:flex;gap:6px;flex-wrap:wrap;" id="opf-filter-chips">
					<button type="button" class="oerp__filter-chip oerp__filter-chip--active" data-filter="all" data-i18n="chip_all">All</button>
					<button type="button" class="oerp__filter-chip" data-filter="urgent" data-i18n="chip_urgent">Urgent ≤10d</button>
					<button type="button" class="oerp__filter-chip" data-filter="overdue" data-i18n="chip_overdue">Overdue</button>
				</div>
			</div>
			<div style="overflow-x:auto;">
			<table class="oerp__data-table">
				<thead>
					<tr>
						<th data-i18n="th_bulk">Bulk #</th><th data-i18n="th_po">HBI PO</th><th data-i18n="th_style">Style</th><th data-i18n="th_buyer">Buyer</th><th data-i18n="th_mrcd">Merchandiser</th>
						<th class="oerp__data-table__cell--num" data-i18n="th_confirmed">Confirmed</th>
						<th class="oerp__data-table__cell--num" data-i18n="th_packed">Packed</th>
						<th class="oerp__data-table__cell--num" data-i18n="th_balance">Balance</th>
						<th data-i18n="th_exfty">EX-FTY</th><th data-i18n="th_clock">Clock</th>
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

	function apply_lang() {
		page.set_title(t('title'));
		$('#opf-moisture-label').text(t('moisture_title'));
		$('#opf-lang-toggle').text(t('lang_btn'));
		$('#opf-pack-spec-btn').text(t('pack_spec_btn'));
		$('#opf-log-rh-btn').text(t('log_rh_btn'));
		$('#opf-search').attr('placeholder', t('search_ph'));
		$(wrapper).find('[data-i18n]').each(function () {
			$(this).text(t($(this).attr('data-i18n')));
		});
		render_humidity(opfState.humidity);
		render_rows();
	}

	function render_humidity(h) {
		h = h || {};
		var p = h.packing_room;
		if (p) {
			var ok = Number(p.humidity_pct) <= 65;
			$('#opf-rh-packing')
				.attr('class', 'oerp__status-pill ' + (ok ? 'oerp__status-pill--ok' : 'oerp__status-pill--risk'))
				.text(t('packing_room') + ': ' + p.humidity_pct + '% RH · ' + (ok ? t('rh_ok') : t('rh_hold')));
		}
		var d = h.dehumidifying_room;
		if (d) {
			var active = Number(d.humidity_pct) < 45;
			$('#opf-rh-dehum')
				.attr('class', 'oerp__status-pill ' + (active ? 'oerp__status-pill--info' : 'oerp__status-pill--warn'))
				.text(t('dehum_room') + ': ' + d.humidity_pct + '% RH · ' + d.status_action);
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

	function open_packing_spec_dialog() {
		var slips = opfState.packing_slips || [];
		var latestRhRef = (opfState.humidity && opfState.humidity.packing_room && opfState.humidity.packing_room.name) || '';
		var slipOptions = slips.map(function (s) { return s.name; }).join('\n');

		var matrixHtml = `
			<div style="margin-top:8px;">
				<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
					<strong style="font-size:12.5px;">Team / Color / Size Matrix</strong>
					<button type="button" class="btn btn-xs btn-default opf-mx-add">+ Add Row</button>
				</div>
				<div style="overflow-x:auto;">
					<table class="table table-bordered table-sm" id="opf-mx-table" style="font-size:12px;margin-bottom:0;min-width:640px;">
						<thead>
							<tr>
								<th style="min-width:105px;">Team</th><th style="min-width:105px;">Color</th>
								<th style="width:68px;text-align:center;">S</th><th style="width:68px;text-align:center;">M</th><th style="width:68px;text-align:center;">L</th>
								<th style="width:68px;text-align:center;">XL</th><th style="width:72px;text-align:center;">XXL</th><th style="width:38px;"></th>
							</tr>
						</thead>
						<tbody>
							<tr>
								<td><input type="text" class="form-control input-xs mx-team" placeholder="Home"></td>
								<td><input type="text" class="form-control input-xs mx-color" placeholder="Navy"></td>
								<td><input type="number" min="0" class="form-control input-xs mx-s" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
								<td><input type="number" min="0" class="form-control input-xs mx-m" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
								<td><input type="number" min="0" class="form-control input-xs mx-l" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
								<td><input type="number" min="0" class="form-control input-xs mx-xl" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
								<td><input type="number" min="0" class="form-control input-xs mx-xxl" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
								<td style="text-align:center;"><button type="button" class="btn btn-xs btn-danger opf-mx-del">×</button></td>
							</tr>
						</tbody>
					</table>
				</div>
				${slips.length ? '' : '<p style="font-size:12px;color:#b45309;margin-top:8px;">No Packing Slip found yet. Create one from a draft <a href="/app/delivery-note">Delivery Note</a> → Create Packing Slip, then log polybag & size breakdown here.</p>'}
			</div>
		`;

		var dlg = new frappe.ui.Dialog({
			title: curLang === 'bn' ? 'পলিব্যাগ এয়ার-হোল ও সাইজ ম্যাট্রিক্স' : __('Packing Slip — Polybag Air-Holes & Size Matrix'),
			size: 'large',
			fields: [
				{
					fieldname: 'packing_slip',
					fieldtype: 'Select',
					label: __('Packing Slip'),
					options: slipOptions,
					default: slips.length ? slips[0].name : '',
					reqd: slips.length ? 1 : 0,
				},
				{
					fieldname: 'airholes_verified',
					fieldtype: 'Check',
					label: __('Polybag 4–5 Air Holes Verified (FR-6.4)'),
					default: 1,
				},
				{
					fieldname: 'humidity_log_ref',
					fieldtype: 'Data',
					label: __('Packing Room Humidity Log Ref (FR-6.3)'),
					default: latestRhRef,
				},
				{
					fieldname: 'matrix_html',
					fieldtype: 'HTML',
					options: matrixHtml,
				},
			],
			primary_action_label: slips.length ? __('Save to Packing Slip') : __('Open Packing Slip List'),
			primary_action: function (vals) {
				if (!slips.length) {
					dlg.hide();
					frappe.set_route('List', 'Packing Slip');
					return;
				}
				var lines = [];
				dlg.$wrapper.find('#opf-mx-table tbody tr').each(function () {
					var team = ($(this).find('.mx-team').val() || '').trim();
					var color = ($(this).find('.mx-color').val() || '').trim();
					var s = parseInt($(this).find('.mx-s').val() || 0, 10) || 0;
					var m = parseInt($(this).find('.mx-m').val() || 0, 10) || 0;
					var l = parseInt($(this).find('.mx-l').val() || 0, 10) || 0;
					var xl = parseInt($(this).find('.mx-xl').val() || 0, 10) || 0;
					var xxl = parseInt($(this).find('.mx-xxl').val() || 0, 10) || 0;
					var tot = s + m + l + xl + xxl;
					if (team || color || tot > 0) {
						lines.push(`${team || 'Std'} | ${color || '-'} | S:${s} M:${m} L:${l} XL:${xl} XXL:${xxl} = ${tot} pcs`);
					}
				});
				frappe.call({
					method: 'one_composite_erp.one_composite_erp.page.oneerp_packing_floor.oneerp_packing_floor.save_packing_spec_log',
					args: {
						packing_slip: vals.packing_slip,
						airholes_verified: vals.airholes_verified ? 1 : 0,
						humidity_log_ref: vals.humidity_log_ref || '',
						team_size_breakdown: lines.join('\n'),
					},
					freeze: true,
					callback: function (r) {
						if (r.message) {
							frappe.show_alert({
								message: __('Saved Polybag & Size Matrix on {0}', [r.message.name]),
								indicator: 'green',
							});
							dlg.hide();
							load_data();
						}
					},
				});
			},
		});

		dlg.$wrapper.on('click', '.opf-mx-add', function () {
			dlg.$wrapper.find('#opf-mx-table tbody').append(`
				<tr>
					<td><input type="text" class="form-control input-xs mx-team" placeholder="Away"></td>
					<td><input type="text" class="form-control input-xs mx-color" placeholder="White"></td>
					<td><input type="number" min="0" class="form-control input-xs mx-s" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
					<td><input type="number" min="0" class="form-control input-xs mx-m" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
					<td><input type="number" min="0" class="form-control input-xs mx-l" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
					<td><input type="number" min="0" class="form-control input-xs mx-xl" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
					<td><input type="number" min="0" class="form-control input-xs mx-xxl" value="0" style="padding:2px 4px;text-align:center;min-width:54px;"></td>
					<td style="text-align:center;"><button type="button" class="btn btn-xs btn-danger opf-mx-del">×</button></td>
				</tr>
			`);
		});
		dlg.$wrapper.on('click', '.opf-mx-del', function () {
			var $tb = dlg.$wrapper.find('#opf-mx-table tbody');
			if ($tb.find('tr').length > 1) $(this).closest('tr').remove();
		});
		dlg.show();
	}

	$(wrapper).on('click', '#opf-log-rh-btn', open_rh_dialog);
	$(wrapper).on('click', '#opf-pack-spec-btn', open_packing_spec_dialog);
	$(wrapper).on('click', '#opf-lang-toggle', function () {
		curLang = curLang === 'en' ? 'bn' : 'en';
		if (window.localStorage) localStorage.setItem('oerp_opf_lang', curLang);
		apply_lang();
	});

	var opfState = { rows: [], filter: 'all', query: '', humidity: {}, packing_slips: [] };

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
		$('#opf-tbody').html(html || '<tr><td colspan="10"><div class="oerp__empty"><span class="oerp__empty__icon">🔍</span>' + esc(t('empty')) + '</div></td></tr>');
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
				opfState.humidity = r.message.humidity || {};
				opfState.packing_slips = r.message.packing_slips || [];
				render_humidity(opfState.humidity);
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

	apply_lang();
	load_data();
};
