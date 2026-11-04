/**
 * OneERP Desk Home Redirect
 *
 * /app/home (the default Frappe Home workspace full of finance shortcuts)
 * is meaningless for factory/HO personas. Every persona gets redirected to
 * their login-router cockpit instead, using the same route resolution as
 * post-login. Runs once per desk boot + on hashchange fallbacks.
 */
(function () {
	"use strict";

	function currentIsHome() {
		try {
			var route = frappe.get_route();
			// v15 serves /app/home as ["Workspaces", "Home"]; early desk boots as ["home"]
			return route && (route[0] === "home" || (route[0] === "Workspaces" && route[1] === "Home"));
		} catch (e) {
			return false;
		}
	}

	function redirectHome() {
		if (!currentIsHome()) return;

		function go(route) {
			if (!route || route === "/app" || route === "/app/home") return;
			frappe.set_route(route.replace(/^\/app\/?/, ""));
		}

		// Cache prevents a hop on later visits; one fresh call keeps it accurate.
		fetch("/api/method/one_composite_erp.one_composite_erp.utils.login_router.get_home_route", {
			headers: { Accept: "application/json" },
			credentials: "same-origin",
		})
			.then(function (r) {
				return r.json();
			})
			.then(function (data) {
				var route = (data && data.message && data.message.route) || "/app";
				redirectHome._lastResolved = route;
				go(route);
			})
			.catch(function () {
				/* stay on home */
			});
	}

	// Boot: after the Desk has mounted its first route.
	$(document).on("page-change", redirectHome);
	window.addEventListener("hashchange", function () {
		setTimeout(redirectHome, 50);
	});
	// Cold-load: give the router a beat, then check.
	setTimeout(redirectHome, 600);
	// Belt & braces for slow boots.
	setTimeout(redirectHome, 2500);
})();
