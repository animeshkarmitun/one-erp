/**
 * Prompt 12: OneERP Custom Login Page Behaviour
 *
 *  - Bangla/English one-click toggle (persisted in localStorage `oneerp_lang`)
 *  - Dual login: Email OR Employee ID -> POST oneerp_login
 *  - Role-based post-login redirect via login_router.get_home_route
 */
(function () {
	"use strict";

	var LANG_KEY = "oneerp_lang";
	var lang = "en";
	try {
		lang = localStorage.getItem(LANG_KEY) || "en";
	} catch (e) {
		/* private mode */
	}

	var STR = {
		en: {
			both_required: "Both Email / Employee ID and password are required",
			invalid: "Invalid Email / Employee ID or password",
			loading: "Signing in…",
			sign_in: "\uD83D\uDD10 Login to OneERP",
			reset_sent: "Password reset link sent — please check your email",
			reset_fail: "Could not send reset link. Please contact your OneERP administrator.",
			show: "Show",
			hide: "Hide"
		},
		bn: {
			both_required: "ইমেইল / এমপ্লয়ি আইডি এবং পাসওয়ার্ড দুটোই প্রয়োজন",
			invalid: "ইমেইল / এমপ্লয়ি আইডি বা পাসওয়ার্ড সঠিক নয়",
			loading: "লগইন হচ্ছে…",
			sign_in: "\uD83D\uDD10 ওয়ান ইআরপি-তে লগইন করুন",
			reset_sent: "পাসওয়ার্ড রিসেট লিংক পাঠানো হয়েছে — ইমেইল দেখুন",
			reset_fail: "রিসেট লিংক পাঠানো যায়নি। OneERP অ্যাডমিনের সাথে যোগাযোগ করুন।",
			show: "দেখান",
			hide: "লুকান"
		}
	};

	function t(key) {
		return (STR[lang] && STR[lang][key]) || STR.en[key];
	}

	/* ---------------- Language engine ---------------- */
	function applyLanguage() {
		var nodes = document.querySelectorAll("[data-en][data-bn]");
		for (var i = 0; i < nodes.length; i++) {
			var el = nodes[i];
			if (el.tagName === "INPUT") {
				var ph = el.getAttribute(lang === "bn" ? "data-ph-bn" : "data-ph-en");
				if (ph) el.setAttribute("placeholder", ph);
			} else {
				el.innerHTML = el.getAttribute(lang === "bn" ? "data-bn" : "data-en");
			}
		}

		var btns = document.querySelectorAll("#oneerp-lang-toggle .lang-btn");
		for (var j = 0; j < btns.length; j++) {
			if (btns[j].getAttribute("data-lang") === lang) {
				btns[j].classList.add("active");
			} else {
				btns[j].classList.remove("active");
			}
		}
	}

	function setLanguage(next) {
		lang = next;
		try {
			localStorage.setItem(LANG_KEY, lang);
		} catch (e) {
			/* ignore */
		}
		applyLanguage();
	}

	/* ---------------- AJAX helper ---------------- */
	function api(url, data) {
		var body = new URLSearchParams();
		Object.keys(data || {}).forEach(function (k) {
			body.append(k, data[k]);
		});
		return fetch(url, {
			method: "POST",
			headers: {
				"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
				"X-Frappe-CSRF-Token": (window.frappe && frappe.csrf_token) || "",
				Accept: "application/json"
			},
			credentials: "same-origin",
			body: body.toString()
		}).then(function (res) {
			return res.json().then(function (json) {
				return { ok: res.ok, status: res.status, json: json };
			}).catch(function () {
				return { ok: res.ok, status: res.status, json: null };
			});
		});
	}

	/* ---------------- Alert box ---------------- */
	function showAlert(msg, kind, form) {
		var box = form.querySelector(".oneerp-alert");
		if (!box) return;
		box.className = "oneerp-alert " + (kind || "error");
		box.textContent = msg;
		box.hidden = false;
	}

	function hideAlerts(form) {
		var boxes = form.querySelectorAll(".oneerp-alert");
		for (var i = 0; i < boxes.length; i++) boxes[i].hidden = true;
	}

	/* ---------------- Login flow ---------------- */
	function doLogin(event) {
		event.preventDefault();
		var form = document.getElementById("oneerp-login-form");
		var btn = document.getElementById("oneerp-submit");
		var usr = (document.getElementById("oneerp-usr").value || "").trim();
		var pwd = document.getElementById("oneerp-pwd").value || "";

		hideAlerts(form);
		if (!usr || !pwd) {
			showAlert(t("both_required"), "error", form);
			return;
		}

		btn.disabled = true;
		var label = btn.querySelector("span");
		if (label) label.textContent = t("loading");

		api("/api/method/one_composite_erp.www.login.oneerp_login", { usr: usr, pwd: pwd })
			.then(function (res) {
				if (res.ok && res.json && res.json.message && !res.json.exc) {
					// Session established -> fetch persona route and land there
					return fetch("/api/method/one_composite_erp.one_composite_erp.utils.login_router.get_home_route", {
						headers: { Accept: "application/json" },
						credentials: "same-origin"
					})
						.then(function (r) {
							return r.json();
						})
						.then(function (data) {
							var route = (data && data.message && data.message.route) || "/app";
							window.location.href = route;
						})
						.catch(function () {
							// session is valid even if route lookup failed
							window.location.href = "/app";
						});
				}
				showAlert(t("invalid"), "error", form);
				btn.disabled = false;
				if (label) label.textContent = t("sign_in");
			})
			.catch(function () {
				showAlert(t("invalid"), "error", form);
				btn.disabled = false;
				if (label) label.textContent = t("sign_in");
			});
	}

	/* ---------------- Forgot password flow ---------------- */
	function doForgot(event) {
		event.preventDefault();
		var form = document.getElementById("oneerp-forgot-form");
		var usr = (document.getElementById("oneerp-forgot-usr").value || "").trim();
		hideAlerts(form);
		if (!usr) {
			showAlert(t("both_required"), "error", form);
			return;
		}
		api("/api/method/one_composite_erp.www.login.oneerp_forgot_password", { usr: usr }).then(function (res) {
			if (res.ok && res.json && res.json.message && !res.json.exc) {
				showAlert(t("reset_sent"), "success", form);
			} else {
				showAlert(t("reset_fail"), "error", form);
			}
		});
	}

	/* ---------------- Bindings ---------------- */
	function init() {
		applyLanguage();

		var toggle = document.getElementById("oneerp-lang-toggle");
		if (toggle) {
			toggle.addEventListener("click", function (e) {
				var btn = e.target.closest(".lang-btn");
				if (btn) setLanguage(btn.getAttribute("data-lang"));
			});
		}

		var loginForm = document.getElementById("oneerp-login-form");
		if (loginForm) loginForm.addEventListener("submit", doLogin);

		var forgotForm = document.getElementById("oneerp-forgot-form");
		if (forgotForm) forgotForm.addEventListener("submit", doForgot);

		var forgotLink = document.getElementById("oneerp-forgot-link");
		if (forgotLink) {
			forgotLink.addEventListener("click", function (e) {
				e.preventDefault();
				loginForm.hidden = true;
				forgotForm.hidden = false;
				document.getElementById("oneerp-forgot-usr").focus();
			});
		}

		var backLink = document.getElementById("oneerp-back-link");
		if (backLink) {
			backLink.addEventListener("click", function (e) {
				e.preventDefault();
				forgotForm.hidden = true;
				loginForm.hidden = false;
				document.getElementById("oneerp-usr").focus();
			});
		}

		var eye = document.getElementById("oneerp-eye");
		if (eye) {
			eye.addEventListener("click", function () {
				var pwd = document.getElementById("oneerp-pwd");
				var showing = pwd.type === "text";
				pwd.type = showing ? "password" : "text";
				eye.textContent = showing ? t("show") : t("hide");
			});
		}

		// Enter on identifier jumps to password
		var usrInput = document.getElementById("oneerp-usr");
		if (usrInput) {
			usrInput.addEventListener("keydown", function (e) {
				if (e.key === "Enter") {
					e.preventDefault();
					document.getElementById("oneerp-pwd").focus();
				}
			});
		}
	}

	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", init);
	} else {
		init();
	}
})();
