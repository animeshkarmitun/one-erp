/* Shared tablet/mobile camera photo upload helper (SRD NFR-2)
 * Opens a camera/file picker, uploads to Frappe /api/method/upload_file,
 * and returns the saved file_url via callback.
 */
window.oneerp = window.oneerp || {};

window.oneerp.captureAndUploadPhoto = function (opts) {
	opts = opts || {};
	const input = document.createElement("input");
	input.type = "file";
	input.accept = opts.accept || "image/*";
	if (opts.capture !== false) {
		input.setAttribute("capture", "environment");
	}
	input.style.display = "none";
	input.addEventListener("change", async () => {
		const file = input.files && input.files[0];
		if (!file) {
			input.remove();
			return;
		}
		try {
			const formData = new FormData();
			formData.append("file", file, file.name);
			formData.append("is_private", opts.is_private ? "1" : "0");
			if (opts.doctype) formData.append("doctype", opts.doctype);
			if (opts.docname) formData.append("docname", opts.docname);
			if (opts.fieldname) formData.append("fieldname", opts.fieldname);

			const res = await fetch("/api/method/upload_file", {
				method: "POST",
				headers: {
					"X-Frappe-CSRF-Token": frappe.csrf_token || "",
				},
				body: formData,
			});
			const data = await res.json();
			const url = data && data.message && data.message.file_url;
			if (!res.ok || !url) {
				throw new Error((data && data._server_messages) || "Upload failed");
			}
			if (opts.onSuccess) opts.onSuccess(url, data.message);
		} catch (err) {
			if (opts.onError) {
				opts.onError(err);
			} else {
				frappe.show_alert({ message: __("Photo upload failed"), indicator: "red" });
			}
		} finally {
			input.remove();
		}
	});
	document.body.appendChild(input);
	input.click();
};
