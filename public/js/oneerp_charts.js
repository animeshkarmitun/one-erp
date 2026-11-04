/**
 * OneERP Chart Helper (design.md §7)
 *
 *  - Wraps frappe.Chart (bundled — zero new dependencies)
 *  - Theme generated from design tokens at mount time, so charts restyle
 *    automatically inside .oerp-theme--dark screens
 *  - Progressive enhancement: if frappe.Chart is unavailable, the chart
 *    degrades to the caller's dense table fallback HTML
 *
 * Usage:
 *   OneERPCharts.mount($("#my-chart")[0], {
 *       type: "donut",
 *       labels: [...],
 *       series: [{ name: "...", values: [...] }],
 *   }, fallbackTableHtml);
 */
(function () {
	"use strict";

	function readTokens(el) {
		var scopeEl = (el && el.closest && el.closest(".oerp-theme--dark")) || document.documentElement;
		var cs = getComputedStyle(scopeEl);
		function tok(name, fallback) {
			var v = cs.getPropertyValue(name).trim();
			return v || fallback;
		}
		return {
			indigo: tok("--oerp-indigo-500", "#6366f1"),
			indigoDeep: tok("--oerp-indigo-800", "#3730a3"),
			ok: tok("--oerp-ok-fg", "#15803d"),
			info: tok("--oerp-info-fg", "#1d4ed8"),
			warn: tok("--oerp-warn-fg", "#b45309"),
			risk: tok("--oerp-risk-fg", "#b91c1c"),
			muted: tok("--oerp-text-faint", "#94a3b8"),
			font: tok("--oerp-font-family", "Inter, sans-serif"),
		};
	}

	function toFrappeConfig(cfg, t) {
		var datasets = cfg.series.map(function (s) {
			return { name: s.name, values: s.values, chartType: s.chartType };
		});
		return {
			title: cfg.title || "",
			data: { labels: cfg.labels, datasets: datasets },
			type: cfg.type || "bar",
			height: cfg.height || 220,
			colors: cfg.colors || [t.indigo, t.indigoDeep, t.ok, t.warn, t.info, t.muted],
			tooltipOptions: cfg.tooltipOptions || { formatTooltipY: cfg.yFormat },
			barOptions: cfg.barOptions,
			lineOptions: cfg.lineOptions,
			axisOptions: cfg.axisOptions,
			isNavigable: false,
			disableLegacyAnimation: true,
		};
	}

	function mount(el, cfg, fallbackHtml) {
		if (!el) return null;

		// ---- Degenerate-data guard (design.md §7 "defensive by default") ----
		// Zero-value slices crash donut arc math; all-zero datasets produce NaN
		// paths on splines. Drop them; fall back to the table when nothing
		// meaningful remains to draw.
		cfg = JSON.parse(JSON.stringify(cfg));
		if (cfg.type === "donut" || cfg.type === "pie") {
			var vals = (cfg.series[0] || {}).values || [];
			var keepIdx = [];
			vals.forEach(function (v, i) { if (Number(v) > 0) keepIdx.push(i); });
			if (!keepIdx.length) return fallback(el, fallbackHtml);
			cfg.labels = keepIdx.map(function (i) { return cfg.labels[i]; });
			cfg.series[0].values = keepIdx.map(function (i) { return vals[i]; });
		} else {
			cfg.series = (cfg.series || []).filter(function (s) {
				return (s.values || []).some(function (v) { return Number(v) > 0; });
			});
			if (!cfg.series.length || !(cfg.labels || []).length) return fallback(el, fallbackHtml);
		}

		el.classList.add("oerp__chart");
		// Destroy any previous instance bound to this element before re-mounting
		// (entity-tab switches / refreshes replace innerHTML while the old
		// chart's updater still references its nodes).
		if (el.__oerpChart) {
			try { el.__oerpChart.destroy && el.__oerpChart.destroy(); } catch (e) { /* already gone */ }
			el.__oerpChart = null;
		}
		if (el.__oerpRaf) {
			cancelAnimationFrame(el.__oerpRaf);
			el.__oerpRaf = null;
		}
		el.innerHTML = "";
		if (typeof frappe === "undefined" || typeof frappe.Chart !== "function") {
			return fallback(el, fallbackHtml);
		}
		try {
			var t = readTokens(el);
			// Defer the DOM attach one paint cycle: mounting mid-layout on the
			// exec dashboard races the desk bundle's re-render and throws a
			// spurious removeChild from inside frappe-charts' updater.
			var chart = null;
			el.__oerpRaf = requestAnimationFrame(function () {
				el.__oerpRaf = null;
				try {
					chart = new frappe.Chart(el, toFrappeConfig(cfg, t));
					el.__oerpChart = chart;
				} catch (e2) {
					console && console.warn && console.warn("OneERPCharts fallback:", e2.message);
					fallback(el, fallbackHtml);
				}
			});
			return function () { return chart; };
		} catch (e) {
			console && console.warn && console.warn("OneERPCharts fallback:", e.message);
			return fallback(el, fallbackHtml);
		}
	}

	function fallback(el, fallbackHtml) {
		el.classList.remove("oerp__chart");
		el.innerHTML = fallbackHtml || '<div class="oerp__empty"><span class="oerp__empty__icon">📊</span>No data to chart yet.</div>';
		return null;
	}

	window.OneERPCharts = { mount: mount, readTokens: readTokens };
})();
