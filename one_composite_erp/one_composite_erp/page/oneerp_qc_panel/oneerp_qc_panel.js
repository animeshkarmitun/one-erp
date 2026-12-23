/* ======================================================================
 * Prompt 16: OneERP QC 4-Point Fabric & AQL Inspection Panel
 * /app/oneerp-qc-panel  (Factory QC Inspector, Gazipur)
 * ====================================================================== */
frappe.pages['oneerp-qc-panel'].on_page_load = function (wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('OneERP QC Inspection Panel'),
		single_column: true,
	});

	frappe.require('/assets/one_composite_erp/css/oneerp_tablet_screens.css');

	var state = { data: null, lang: 'en', resultFilter: 'all', search: '' };
	try { state.lang = localStorage.getItem('oneerp_lang') || 'en'; } catch (e) {}

	function t(en, bn) { return state.lang === 'bn' ? bn : en; }

	page.add_inner_button(__('Refresh'), function () { load_data(); }, 'refresh');

	$(wrapper).find('.layout-main-section').append(`
		<div class="oerp-theme--dark" style="font-family: var(--oerp-font-family);">
		<div class="tab-wrapper">
			<div class="tab-lang-toggle">
				<button class="tab-lang-btn" data-lang="en">English</button>
				<span class="tab-sep">|</span>
				<button class="tab-lang-btn" data-lang="bn">🌐 বাংলা</button>
			</div>

			<div class="qc-stats">
				<div class="qc-stat-chip pass" id="qc-pass">✅ Grade A: 0</div>
				<div class="qc-stat-chip warn" id="qc-grade-b">⚠️ Grade B Hold: 0</div>
				<div class="qc-stat-chip fail" id="qc-fail">🔴 Failed: 0</div>
				<div class="qc-stat-chip info" id="qc-quarantined">🔒 Quarantined: 0</div>
			</div>

			<div class="tab-panel-title" data-en="Pending GRN Inspections (4-Point Fabric System)" data-bn="পেন্ডিং GRN ইন্সপেকশন (৪-পয়েন্ট সিস্টেম)">Pending GRN Inspections (4-Point Fabric System)</div>
			<div id="qc-pending"></div>

			<div class="tab-panel-title" data-en="Today's QC Results" data-bn="আজকের কিউসি ফলাফল">Today's QC Results</div>
			<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
				<input type="search" id="qc-search" placeholder="Search Fabric, Roll #, Shade..." style="flex:1;min-width:190px;max-width:340px;background:var(--oerp-surface);color:var(--oerp-text);border:1px solid var(--oerp-border-strong);border-radius:var(--oerp-radius-sm);padding:7px 12px;font-size:13px;">
				<div id="qc-filter-chips" style="display:flex;gap:6px;flex-wrap:wrap;">
					<button type="button" class="oerp__filter-chip oerp__filter-chip--active" data-verdict="all">All</button>
					<button type="button" class="oerp__filter-chip" data-verdict="PASSED">Grade A</button>
					<button type="button" class="oerp__filter-chip" data-verdict="GRADE B HOLD">Grade B</button>
					<button type="button" class="oerp__filter-chip" data-verdict="FAILED">Failed</button>
				</div>
			</div>
			<div id="qc-results"></div>
		</div>

		<div class="tab-backdrop" id="tab-backdrop"></div>
		<div class="tab-drawer" id="tab-drawer"></div>
		</div>
	`);

	$('.tab-lang-toggle').on('click', '.tab-lang-btn', function () {
		state.lang = $(this).attr('data-lang');
		try { localStorage.setItem('oneerp_lang', state.lang); } catch (e) {}
		$(wrapper).on('click', '.qc-escalate-btn', function () {
		var qc_name = $(this).attr('data-qc');
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.doctype.garment_qc_inspection.garment_qc_inspection.record_escalation_failure',
			args: { qc_name: qc_name, remarks: 'Escalated from QC Tablet' },
			freeze: true,
			callback: function (r) {
				if (r.message) {
					frappe.show_alert({
						message: __('QC {0} → {1}', [r.message.name, r.message.sampling_stage]),
						indicator: 'orange',
					});
					load_data();
				}
			},
		});
	});

	apply_lang();
	});

	function apply_lang() {
		$('[data-en][data-bn]').each(function () {
			$(this).text($(this).attr(state.lang === 'bn' ? 'data-bn' : 'data-en'));
		});
		$('.tab-lang-btn').removeClass('active');
		$('.tab-lang-btn[data-lang="' + state.lang + '"]').addClass('active');
		if (state.data) render_all();
	}

	function load_data() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.oneerp_qc_panel.oneerp_qc_panel.get_qc_panel_data',
			freeze: true,
		}).then(function (r) {
			state.data = r.message;
			render_all();
		});
	}

	function render_all() {
		var todayStats = state.data.today || {};
		$('#qc-pass').text('✅ ' + t('Grade A', 'গ্রেড A') + ': ' + (todayStats.passed || 0));
		$('#qc-grade-b').text('⚠️ ' + t('Grade B Hold', 'গ্রেড B হোল্ড') + ': ' + (todayStats.grade_b || 0));
		$('#qc-fail').text('🔴 ' + t('Failed', 'ফেইল') + ': ' + (todayStats.failed || 0));
		$('#qc-quarantined').text('🔒 ' + t('Quarantined', 'কোয়ারেন্টাইন') + ': ' + (todayStats.quarantined || 0));

		var pending = state.data.pending_inspections || [];
		var html = pending.map(function (p) {
			return '<div class="qc-pending-row">' +
				'<div class="qc-pending-main"><strong>' + esc(p.fabric_code) + '</strong>' +
				'<span class="recv-mill">' + esc(p.supplier) + '</span>' +
				'<span class="recv-pi">' + esc(p.barcoded_roll_id) + '</span></div>' +
				'<div class="qc-pending-meta"><span>' + esc(t('Roll', 'রোল')) + ' ' + esc(p.roll_no || '—') + '</span>' +
				'<span>' + esc(t('Shade', 'শেড')) + ' ' + esc(p.shade_lot || '—') + '</span>' +
				'<span>' + fmt(p.qty) + ' ' + esc(t('units', 'ইউনিট')) + '</span></div>' +
				'<button class="btn btn-primary btn-sm qc-start" data-grn="' + esc(p.grn) + '" data-item="' + esc(p.grn_item) + '">▸ ' + esc(t('Start 4-Point Inspection', '৪-পয়েন্ট ইন্সপেকশন শুরু')) + '</button>' +
				'</div>';
		}).join('');
		$('#qc-pending').html(html || '<div class="tab-empty">' + esc(t('No pending GRN inspections. 🎉', 'কোনো পেন্ডিং GRN ইন্সপেকশন নেই। 🎉')) + '</div>');

		var allResults = state.data.today_results || [];
		var qStr = (state.search || '').trim().toLowerCase();
		var results = allResults.filter(function (q) {
			if (state.resultFilter !== 'all' && q.verdict !== state.resultFilter) return false;
			if (!qStr) return true;
			return [q.fabric_code, q.roll_no, q.d65_shade_band, q.supplier, q.verdict].join(' ').toLowerCase().indexOf(qStr) >= 0;
		});
		var rhtml = results.map(function (q) {
			var cls = q.verdict === 'PASSED' ? 'qc-passed' : (q.verdict === 'GRADE B HOLD' ? 'qc-grade-b-row' : 'qc-failed-row');
			var label = q.verdict === 'PASSED' ? '✅ GRADE A' : (q.verdict === 'GRADE B HOLD' ? '⚠️ GRADE B HOLD' : '🔴 FAILED');
			var actions = '';
			if (q.verdict === 'FAILED' && q.quarantine_status !== 'Quarantined' && q.quarantine_status !== 'Return to Mill') {
				actions += '<button type="button" class="btn btn-xs btn-warning qc-escalate-btn" data-qc="' + esc(q.name) + '" style="margin-left:8px;">Escalate (+10%)</button>';
			}
			if (q.verdict === 'GRADE B HOLD' || q.quarantine_status === 'Quarantined' || q.quarantine_status === 'Return to Mill') {
				actions += '<a class="btn btn-xs btn-default" href="/app/garment-qc-inspection/' + encodeURIComponent(q.name) + '" style="margin-left:8px;">Q.A.M Dispose</a>';
			}
			return '<div class="qc-result-row ' + cls + '">' +
				'<span class="qc-verdict">' + label + '</span>' +
				'<strong>' + esc(q.fabric_code || '') + '</strong>' +
				'<span>' + esc(q.roll_no || '') + (q.d65_shade_band ? ' · ' + esc(q.d65_shade_band) : '') + '</span>' +
				'<span class="qc-score">' + (q.score_per_100_sq_yd || 0) + ' ' + esc(t('pts/100sqyd', 'পয়েন্ট/১০০ বর্গগজ')) + '</span>' +
				actions +
				'</div>';
		}).join('');
		$('#qc-results').html(rhtml || '<div class="tab-empty">' + esc(t('No inspections recorded today yet.', 'আজ এখনো কোনো ইন্সপেকশন হয়নি।')) + '</div>');
	}

	/* ---------------- Calculator modal ---------------- */
	$(wrapper).on('click', '.qc-start', function () {
		var grn = $(this).attr('data-grn');
		var grn_item = $(this).attr('data-item');
		var p = (state.data.pending_inspections || []).filter(function (x) {
			return x.grn === grn && x.grn_item === grn_item;
		})[0] || {};

		var score = { p1: 0, p2: 0, p3: 0, p4: 0 };

		var html = `
			<div class="roll-grid">
				<div><label>${esc(t('Roll Length (Yards)', 'রোল দৈর্ঘ্য (গজ)'))}</label><input type="number" class="form-control" id="qc-length" value="100"></div>
				<div><label>${esc(t('Roll Width (Inch)', 'রোল প্রস্থ (ইঞ্চি)'))}</label><input type="number" class="form-control" id="qc-width" value="36"></div>
				<div><label>${esc(t('Actual GSM', 'প্রকৃত জিএসএম'))}</label><input type="number" class="form-control" id="qc-gsm" value="${p.actual_gsm || p.standard_gsm || 145}"></div>
				<div><label>${esc(t('Standard GSM', 'স্ট্যান্ডার্ড জিএসএম'))}</label><input type="number" class="form-control" id="qc-gsm-std" value="${p.standard_gsm || 145}"></div>
			</div>

			<div class="qc-calc-title">${esc(t('Defect Scoring — tap to add points', 'ডিফেক্ট স্কোরিং — পয়েন্ট যোগ করতে ট্যাপ করুন'))}</div>
			<div class="qc-calc-grid">
				<button class="qc-point-btn pts1" data-pts="1">+1 <span class="pt-desc">≤3"</span><span class="pt-count" id="cnt-1">0</span></button>
				<button class="qc-point-btn pts2" data-pts="2">+2 <span class="pt-desc">3-6"</span><span class="pt-count" id="cnt-2">0</span></button>
				<button class="qc-point-btn pts3" data-pts="3">+3 <span class="pt-desc">6-9"</span><span class="pt-count" id="cnt-3">0</span></button>
				<button class="qc-point-btn pts4" data-pts="4">+4 <span class="pt-desc">>9"</span><span class="pt-count" id="cnt-4">0</span></button>
			</div>

			<div class="qc-calc-title">${esc(t('D65 Shade Band', 'D65 শেড ব্যান্ড'))}</div>
			<div class="qc-shade-group" id="qc-shade-group">
				<button type="button" class="qc-shade-btn active" data-shade="Shade A">Shade A</button>
				<button type="button" class="qc-shade-btn" data-shade="Shade B">Shade B</button>
				<button type="button" class="qc-shade-btn" data-shade="Shade C">Shade C</button>
			</div>

			<div class="qc-live-score">
				<div><strong>${esc(t('Total Points', 'মোট পয়েন্ট'))}: <span id="live-total">0</span></strong></div>
				<div>${esc(t('Score', 'স্কোর'))}: <span id="live-score">0.00</span> ${esc(t('pts/100 sq yd', 'পয়েন্ট/১০০ বর্গগজ'))}</div>
				<div>${esc(t('Verdict', 'রায়'))}: <span id="live-verdict">—</span></div>
				<div class="qc-gauge-wrap" style="width:100%;">
					<div class="qc-gauge-bar"><div class="qc-gauge-marker" id="qc-gauge-marker" style="left:0%;"></div></div>
					<div class="qc-gauge-legend"><span>0–20 Grade A</span><span>21–25 Grade B</span><span>&gt;25 Fail</span></div>
				</div>
				<div id="live-gsm-badge" style="width:100%;font-size:12px;font-weight:700;color:#4ade80;">GSM ±5%: OK</div>
			</div>

			<div class="roll-grid" style="margin-top:12px">
				<div style="grid-column:1/3"><label>${esc(t('QC Remarks', 'কিউসি মন্তব্য'))}</label>
				<textarea class="form-control" id="qc-remarks" rows="2"></textarea></div>
			</div>
			<button class="btn btn-primary btn-block" id="qc-submit" style="margin-top:12px;">${esc(t('💾 Save Inspection & Verdict', '💾 ইন্সপেকশন ও রায় সেভ করুন'))}</button>
		`;

		$('#tab-drawer').html(
			'<div class="tab-drawer-head"><strong>' + t('🔬 4-Point Inspection') + ' — ' + esc(p.fabric_code) +
			' ' + esc(t('Roll', 'রোল')) + ' ' + esc(p.roll_no || '') + '</strong><button class="tab-drawer-close">✕</button></div>' +
			'<div class="tab-drawer-body">' + html + '</div>'
		).addClass('open');
		$('#tab-backdrop').addClass('open');

		var selectedShade = 'Shade A';
		$('#tab-drawer').off('click', '.qc-shade-btn').on('click', '.qc-shade-btn', function () {
			selectedShade = $(this).attr('data-shade');
			$('.qc-shade-btn').removeClass('active');
			$(this).addClass('active');
		});

		function live_update() {
			var total = score.p1 * 1 + score.p2 * 2 + score.p3 * 3 + score.p4 * 4;
			var length = Number($('#qc-length').val()) || 0;
			var width = Number($('#qc-width').val()) || 0;
			var area = length * width / 36;
			var sc = area > 0 ? (total / area * 100) : 0;
			var gsmStd = Number($('#qc-gsm-std').val()) || 0;
			var gsmAct = Number($('#qc-gsm').val()) || 0;
			var gsmVar = gsmStd > 0 ? ((gsmAct - gsmStd) / gsmStd * 100) : 0;
			var gsmOk = Math.abs(gsmVar) <= 5;
			$('#live-total').text(total);
			$('#live-score').text(sc.toFixed(2));
			$('#qc-gauge-marker').css('left', Math.min((sc / 40) * 100, 100) + '%');
			$('#live-gsm-badge')
				.text('GSM ±5%: ' + gsmVar.toFixed(1) + '% ' + (gsmOk ? 'PASS' : 'OUT OF TOLERANCE'))
				.css('color', gsmOk ? '#4ade80' : '#f87171');
			var verdict, color;
			if (!gsmOk || sc > 25) {
				verdict = 'FAILED 🔴';
				color = '#f87171';
			} else if (sc > 20) {
				verdict = 'GRADE B HOLD ⚠️';
				color = '#fbbf24';
			} else {
				verdict = 'GRADE A ✅';
				color = '#4ade80';
			}
			$('#live-verdict').text(verdict).css('color', color);
		}

		$('#tab-drawer').off('click', '.qc-point-btn').on('click', '.qc-point-btn', function () {
			var pts = $(this).attr('data-pts');
			score['p' + pts] += 1;
			$('#cnt-' + pts).text(score['p' + pts]);
			live_update();
		});
		$('#qc-length, #qc-width, #qc-gsm, #qc-gsm-std').on('change input', live_update);

		$('#qc-submit').off('click').on('click', function () {
			var payload = {
				inspection_type: '4-Point Fabric System',
				purchase_receipt: p.grn,
				purchase_receipt_item: p.grn_item,
				supplier: p.supplier,
				fabric_code: p.fabric_code,
				roll_no: p.roll_no,
				shade_lot: p.shade_lot,
				d65_shade_band: selectedShade,
				gsm_standard: Number($('#qc-gsm-std').val()) || null,
				gsm_actual: Number($('#qc-gsm').val()) || null,
				gsm_tolerance_pct: 5,
				dia_standard: p.finish_dia || '',
				roll_length_yd: Number($('#qc-length').val()) || 0,
				roll_width_inch: Number($('#qc-width').val()) || 0,
				defect_points_1: score.p1,
				defect_points_2: score.p2,
				defect_points_3: score.p3,
				defect_points_4: score.p4,
				qc_remarks: $('#qc-remarks').val() || null,
			};
			frappe.call({
				method: 'one_composite_erp.one_composite_erp.page.oneerp_qc_panel.oneerp_qc_panel.submit_qc_inspection',
				args: { inspection: JSON.stringify(payload) },
				freeze: true,
			}).then(function (r) {
				var res = r.message;
				frappe.show_alert({
					message: __('QC {0}: {1} ({2} pts/100 sq yd)', [res.inspection, res.verdict, res.score_per_100_sq_yd]),
					indicator: res.verdict === 'PASSED' ? 'green' : 'red',
				});
				close_drawer();
				load_data();
			});
		});
	});

	function close_drawer() {
		$('#tab-drawer').removeClass('open');
		$('#tab-backdrop').removeClass('open');
	}

	$('#tab-backdrop').on('click', close_drawer);
	$(document).on('click', '.tab-drawer-close', close_drawer);

	function fmt(n) { return (Number(n) || 0).toLocaleString('en-US'); }

	function esc(s) {
		return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
			return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m];
		});
	}

	$(wrapper).on('input', '#qc-search', function () {
		state.search = $(this).val() || '';
		if (state.data) render_all();
	});
	$(wrapper).on('click', '#qc-filter-chips .oerp__filter-chip', function () {
		state.resultFilter = $(this).attr('data-verdict') || 'all';
		$('#qc-filter-chips .oerp__filter-chip').removeClass('oerp__filter-chip--active');
		$(this).addClass('oerp__filter-chip--active');
		if (state.data) render_all();
	});

	$(wrapper).on('click', '.qc-escalate-btn', function () {
		var qc_name = $(this).attr('data-qc');
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.doctype.garment_qc_inspection.garment_qc_inspection.record_escalation_failure',
			args: { qc_name: qc_name, remarks: 'Escalated from QC Tablet' },
			freeze: true,
			callback: function (r) {
				if (r.message) {
					frappe.show_alert({
						message: __('QC {0} → {1}', [r.message.name, r.message.sampling_stage]),
						indicator: 'orange',
					});
					load_data();
				}
			},
		});
	});

	apply_lang();
	load_data();
};
