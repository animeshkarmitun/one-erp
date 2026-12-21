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

	var state = { data: null, lang: 'en' };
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
		var plan = state.data.plan || [];
		var html = plan.map(function (s) {
			var fabrics = s.fabrics.map(function (f) {
				return '<span class="floor-fabric">' + esc(f.fabric_code) + ' · ' + fmt(f.required_kg) + ' Kg</span>';
			}).join('');

			var status_chip = '';
			var action = '';
			if (s.status === 'new') {
				action = '<button class="btn btn-primary btn-lg floor-request-btn" data-so-item="' + esc(s.so_item) + '">📤 ' +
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
				args: { so_item_name: so_item },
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

	apply_lang();
	load_data();
};
