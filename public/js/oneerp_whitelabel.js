/**
 * OneERP White-Label Interceptor
 * Replaces "ERPNext" / "Frappe" with "OneERP" across the Frappe Desk UI.
 *
 * Strategy (revised — no fragile monkey-patches):
 *   1. Intercept document.title setter for browser tab branding.
 *   2. One-shot DOM text sweep on route change and page ready.
 *   3. Scoped MutationObserver on .desk-sidebar only (small, stable subtree).
 *   4. Replace navbar .app-logo src attribute.
 *   5. Native Frappe Translation records handle frappe._() — no patch needed.
 */
(function () {
	"use strict";

	var BRAND_OLD = "ERPNext";
	var BRAND_NEW = "OneERP";
	var BRAND_OLD_RE = /ERPNext/g;
	var FRAPPE_RE = /\bFrappe\b/g;
	var LOGO_URL = "/assets/one_composite_erp/images/oneerp-logo.svg";

	// Skip these elements when sweeping text nodes
	var SKIP_TAGS = { INPUT: 1, TEXTAREA: 1, SCRIPT: 1, STYLE: 1, CODE: 1, PRE: 1 };

	// ── 1. Intercept document.title ──────────────────────────────────────
	var titleDesc = Object.getOwnPropertyDescriptor(Document.prototype, "title");
	if (titleDesc && titleDesc.set) {
		Object.defineProperty(document, "title", {
			get: function () {
				return titleDesc.get.call(this);
			},
			set: function (val) {
				if (val && typeof val === "string") {
					val = val.replace(BRAND_OLD_RE, BRAND_NEW);
					// Only replace "Frappe" when it appears as a standalone product name
					// in the title (e.g. "Frappe Desk"), not inside compound words
					val = val.replace(FRAPPE_RE, BRAND_NEW);
				}
				titleDesc.set.call(this, val);
			},
			configurable: true,
		});
	}

	// ── 2. One-shot DOM text sweep ───────────────────────────────────────
	function sweep_text_nodes(root) {
		if (!root) return;
		var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null, false);
		var node;
		while ((node = walker.nextNode())) {
			if (
				node.nodeValue &&
				node.nodeValue.indexOf(BRAND_OLD) !== -1
			) {
				var parent = node.parentElement;
				if (parent && !SKIP_TAGS[parent.tagName]) {
					node.nodeValue = node.nodeValue.replace(BRAND_OLD_RE, BRAND_NEW);
				}
			}
		}
	}

	// ── 3. Replace navbar logo ───────────────────────────────────────────
	function replace_logo() {
		var logos = document.querySelectorAll(
			".app-logo, .navbar-brand img, .erpnext-logo"
		);
		for (var i = 0; i < logos.length; i++) {
			var logo = logos[i];
			if (logo.tagName === "IMG" && logo.src) {
				if (
					logo.src.indexOf("erpnext") !== -1 ||
					logo.src.indexOf("frappe") !== -1
				) {
					logo.src = LOGO_URL;
				}
			}
		}
	}

	// ── 4. Combined branding pass ────────────────────────────────────────
	function apply_branding() {
		// Title
		if (document.title) {
			document.title = document.title
				.replace(BRAND_OLD_RE, BRAND_NEW)
				.replace(FRAPPE_RE, BRAND_NEW);
		}
		// Logo
		replace_logo();
		// DOM sweep — sidebar and main content
		sweep_text_nodes(document.querySelector(".desk-sidebar"));
		sweep_text_nodes(document.querySelector(".page-container"));
	}

	// ── 5. Scoped MutationObserver on sidebar only ───────────────────────
	function observe_sidebar() {
		var sidebar = document.querySelector(".desk-sidebar");
		if (!sidebar) {
			setTimeout(observe_sidebar, 1000);
			return;
		}

		var debounce;
		var observer = new MutationObserver(function () {
			clearTimeout(debounce);
			debounce = setTimeout(function () {
				sweep_text_nodes(sidebar);
			}, 200);
		});
		observer.observe(sidebar, { childList: true, subtree: true });
	}

	// ── Initialization ──────────────────────────────────────────────────
	$(document).ready(function () {
		// First pass after Frappe finishes rendering
		setTimeout(apply_branding, 500);
		// Second pass for lazy-loaded workspace sidebar items
		setTimeout(apply_branding, 2000);
		// Start sidebar observer
		setTimeout(observe_sidebar, 1500);
	});

	// On every route change
	if (frappe.router && frappe.router.on) {
		frappe.router.on("change", function () {
			setTimeout(apply_branding, 300);
		});
	}
})();

/* ══════════════════════════════════════════════════════════════════════
 * Prompt 12: Demo Persona Switcher Bar
 * Visible only to System Manager / Demo Admin (presenter). One-click
 * persona jumps between cockpits without logging out.
 * ══════════════════════════════════════════════════════════════════════ */
(function () {
	"use strict";

	var HIDDEN_KEY = "oneerp_demo_bar_hidden";
	var LANG_KEY = "oneerp_lang";

	function isHidden() {
		try {
			return localStorage.getItem(HIDDEN_KEY) === "1";
		} catch (e) {
			return false;
		}
	}

	function isAdmin() {
		var roles = (frappe.boot && frappe.boot.user && frappe.boot.user.roles) || [];
		return (
			frappe.session.user === "Administrator" ||
			roles.indexOf("System Manager") !== -1
		);
	}

	function lang() {
		try {
			return localStorage.getItem(LANG_KEY) || "en";
		} catch (e) {
			return "en";
		}
	}

	function buildBar(data) {
		if (document.getElementById("oneerp-demo-bar")) return;

		var bar = document.createElement("div");
		bar.id = "oneerp-demo-bar";
		bar.setAttribute("role", "toolbar");
		bar.setAttribute("aria-label", "OneERP Demo Persona Switcher");

		var title = document.createElement("span");
		title.className = "demo-bar-title";
		title.innerHTML = "\uD83C\uDFAD " + (lang() === "bn" ? "ডেমো পার্সোনা সুইচার" : "Demo Persona Switcher");

		var btnGroup = document.createElement("div");
		btnGroup.className = "demo-bar-actions";

		(data.personas || []).forEach(function (p) {
			var btn = document.createElement("button");
			btn.type = "button";
			// oerp__filter-chip treatment (design.md §6.11); the bar scopes
			// component variables so chips adapt to its indigo presenter surface.
			btn.className = "oerp__filter-chip";
			var label = lang() === "bn" && p.label_bn ? p.label_bn : p.label;
			btn.innerHTML = p.icon + " " + label;
			if (p.available) {
				btn.setAttribute("data-route", p.route);
				btn.addEventListener("click", function () {
					window.location.href = p.route;
				});
			} else {
				btn.className += " demo-btn disabled";
				btn.title = "Coming in " + (p.phase || "a later phase");
				btn.disabled = true;
			}
			btnGroup.appendChild(btn);
		});

		var right = document.createElement("div");
		right.className = "demo-bar-right";

		var who = document.createElement("span");
		who.className = "demo-bar-user";
		who.textContent = (frappe.boot && frappe.boot.user && frappe.boot.user.fullname) || "";

		var close = document.createElement("button");
		close.type = "button";
		close.className = "demo-bar-close";
		close.innerHTML = "\u2715";
		close.title = "Hide demo bar";
		close.addEventListener("click", function () {
			try {
				localStorage.setItem(HIDDEN_KEY, "1");
			} catch (e) {
				/* ignore */
			}
			document.body.classList.remove("oneerp-demo-bar-on");
			var el = document.getElementById("oneerp-demo-bar");
			if (el) el.remove();
		});

		right.appendChild(who);
		right.appendChild(close);

		bar.appendChild(title);
		bar.appendChild(btnGroup);
		bar.appendChild(right);
		document.body.prepend(bar);
		document.body.classList.add("oneerp-demo-bar-on");
	}

	function initDemoBar() {
		if (isHidden() || !isAdmin()) return;

		frappe
			.call({
				method: "one_composite_erp.one_composite_erp.utils.login_router.get_persona_routes"
			})
			.then(function (r) {
				var data = r && r.message;
				if (data && data.can_view && (data.personas || []).length) {
					buildBar(data);
				}
			});
	}

	$(document).ready(function () {
		setTimeout(initDemoBar, 600);
	});
})();
