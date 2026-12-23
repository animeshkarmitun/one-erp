/* ======================================================================
 * Prompt 16: OneERP Cutting / Production Floor Material Request
 * /app/oneerp-floor-requisition  (Cutting & Sewing Supervisors)
 * Dead-simple 1-tap "Request from Store" per style.
 * ====================================================================== */
frappe.pages['oneerp-floor-requisition'].on_page_load = function (wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('OneERP Cutting Floor Requisition'),
		single_column: true,
	});

	frappe.require('/assets/one_composite_erp/css/oneerp_tablet_screens.css');

	var state = { data: null, lang: 'en', search: '', statusFilter: 'all', overcutPct: 0 };
	try { state.lang = localStorage.getItem('oneerp_lang') || 'en'; } catch (e) {}

	function t(en, bn) { return state.lang === 'bn' ? bn : en; }

	page.add_inner_button(__('Refresh'), function () { load_data(); }, 'refresh');

	$(wrapper).find('.layout-main-section').append(`
		<div class="tab-wrapper oerp-theme--dark" style="font-family: var(--oerp-font-family);">
			<div class="tab-lang-toggle">
				<button class="tab-lang-btn" data-lang="en">English</button>
				<span class="tab-sep">|</span>
				<button class="tab-lang-btn" data-lang="bn">🌐 বাংলা</button>
			</div>

			<div class="tab-panel-title" data-en="Today's Cutting &amp; Sewing Plan" data-bn="আজকের কাটিং ও সুইং প্ল্যান">Today's Cutting &amp; Sewing Plan</div>
			<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:14px;">
				<input type="search" id="floor-search" placeholder="Search Style, Buyer, Bulk #, Fabric..." style="flex:1;min-width:200px;max-width:340px;background:var(--oerp-surface);color:var(--oerp-text);border:1px solid var(--oerp-border-strong);border-radius:var(--oerp-radius-sm);padding:7px 12px;font-size:13px;">
				<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
					<span style="font-size:12px;font-weight:700;color:var(--oerp-text-muted);">Overcut %:</span>
					<select id="floor-overcut" style="background:var(--oerp-surface);color:var(--oerp-text);border:1px solid var(--oerp-border-strong);border-radius:var(--oerp-radius-sm);padding:5px 8px;font-size:12.5px;">
						<option value="0">0%</option>
						<option value="1">+1%</option>
						<option value="2">+2%</option>
					</select>
					<div id="floor-status-chips" style="display:flex;gap:6px;flex-wrap:wrap;">
						<button type="button" class="oerp__filter-chip oerp__filter-chip--active" data-status="all">All</button>
						<button type="button" class="oerp__filter-chip" data-status="new">Ready</button>
						<button type="button" class="oerp__filter-chip" data-status="waiting_store">Waiting</button>
						<button type="button" class="oerp__filter-chip" data-status="issued">Issued</button>
					</div>
				</div>
			</div>
			<div id="floor-plan"></div>
		</div>
	`);

	$('.tab-lang-toggle').on('click', '.tab-lang-btn', function () {
		state.lang = $(this).attr('data-lang');
		try { localStorage.setItem('oneerp_lang', state.lang); } catch (e) {}
		apply_lang();
	});

	function apply_lang() {
		$('[data-en][data-bn]').each(function () {
			$(this).text($(this).attr(state.lang === 'bn' ? 'data-bn' : 'data-en'));
		});
		$('.tab-lang-btn').removeClass('active');
		$('.tab-lang-btn[data-lang="' + state.lang + '"]').addClass('active');
		if (state.data) render();
	}

	function load_data() {
		frappe.call({
			method: 'one_composite_erp.one_composite_erp.page.oneerp_floor_requisition.oneerp_floor_requisition.get_floor_requisition_data',
			freeze: true,
		}).then(function (r) {
			state.data = r.message;
			render();
		});
	}

	function render() {
		var allPlan = (state.data && state.data.plan) || [];
		var q = (state.search || '').trim().toLowerCase();
		var plan = allPlan.filter(function (s) {
			if (state.statusFilter !== 'all' && s.status !== state.statusFilter) return false;
			if (!q) return true;
			var fabStr = (s.fabrics || []).map(function (f) { return f.fabric_code; }).join(' ');
			return [s.style_code, s.customer, s.bulk_no, fabStr].join(' ').toLowerCase().indexOf(q) >= 0;
		});
		var html = plan.map(function (s) {
			var fabrics = s.fabrics.map(function (f) {
				return '<span class="floor-fabric">' + esc(f.fabric_code) + ' · ' + fmt(f.required_kg) + ' Kg</span>';
			}).join('');

			var status_chip = '';
			var action = '';
			if (s.status === 'new') {
				action = '<button class="btn btn-lg floor-request-btn" data-so-item="' + esc(s.so_item) + '" style="background:var(--oerp-primary);color:#ffffff;border:0;font-weight:700;">📤 ' +
					esc(t('Request from Store', 'স্টোরে রিকুইজিশন দিন')) + '</button>';
			} else if (s.status === 'waiting_store') {
				status_chip = '<span class="floor-status waiting">⏳ ' + esc(t('Waiting Store', 'স্টোরের অপেক্ষায়')) + '</span>';
				action = '<a class="btn btn-default btn-sm" href="/app/material-request/' + encodeURIComponent(s.mr) + '">' + esc(s.mr) + '</a>';
			} else {
				status_chip = '<span class="floor-status issued">✅ ' + esc(t('Issued to Cutting', 'কাটিংয়ে ইস্যু হয়েছে')) + '</span>';
				action = '<a class="btn btn-default btn-sm" href="/app/material-request/' + encodeURIComponent(s.mr) + '">' + esc(s.mr) + '</a>';
			}

			return '<div class="floor-card">' +
				'<div class="floor-card-head">' +
				'<div><strong class="floor-style">' + esc(t('Style', 'স্টাইল')) + ' ' + esc(s.style_code) + '</strong>' +
				'<span class="floor-meta">' + esc(s.customer || '') + ' · ' + fmt(s.qty_pcs) + ' ' + esc(t('pcs', 'পিস')) +
				(s.bulk_no ? ' · Bulk ' + esc(s.bulk_no) : '') + '</span></div>' +
				'<div class="floor-right">' + status_chip + '</div></div>' +
				'<div class="floor-fabrics">' + fabrics + '</div>' +
				'<div class="floor-foot"><span class="floor-total">' + fmt(s.total_required_kg) + ' ' + esc(t('Kg fabric required', 'কেজি ফ্যাব্রিক প্রয়োজন')) + '</span>' + action + '</div>' +
				'</div>';
		}).join('');
		$('#floor-plan').html(html || '<div class="tab-empty">' + esc(t('No active cutting styles found.', 'কোনো সক্রিয় কাটিং স্টাইল পাওয়া যায়নি।')) + '</div>');

		bind_request();
	}

	function bind_request() {
		$('.floor-request-btn').off('click').on('click', function () {
			var so_item = $(this).attr('data-so-item');
			var $btn = $(this);
			$btn.prop('disabled', true);
			frappe.call({
				method: 'one_composite_erp.one_composite_erp.page.oneerp_floor_requisition.oneerp_floor_requisition.request_materials_from_store',
				args: { so_item_name: so_item, overcut_pct: state.overcutPct || 0 },
				freeze: true,
			}).then(function (r) {
				var res = r.message;
				frappe.show_alert({
					message: __('Requisition {0} sent to Fabric Store ⏳', [res.mr]),
					indicator: 'blue',
				});
				load_data();
			}).catch(function () {
				$btn.prop('disabled', false);
			});
		});
	}

	function fmt(n) { return (Number(n) || 0).toLocaleString('en-US'); }

	function esc(s) {
		return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
			return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m];
		});
	}

	$(wrapper).on('input', '#floor-search', function () { state.search = $(this).val() || ''; if (state.data) render(); });
	$(wrapper).on('change', '#floor-overcut', function () { state.overcutPct = Number($(this).val()) || 0; });
	$(wrapper).on('click', '#floor-status-chips .oerp__filter-chip', function () {
		state.statusFilter = $(this).attr('data-status') || 'all';
		$('#floor-status-chips .oerp__filter-chip').removeClass('oerp__filter-chip--active');
		$(this).addClass('oerp__filter-chip--active');
		if (state.data) render();
	});

	apply_lang();
	load_data();
};
