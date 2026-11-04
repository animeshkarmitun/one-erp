frappe.ui.form.on("Garment Excel Sync Log", {
	refresh(frm) {
		// "Process Sync" button when Pending
		if (frm.doc.status === "Pending" && frm.doc.excel_file) {
			frm.add_custom_button(__("Process Sync (Dry Run)"), function () {
				frm.set_value("sync_mode", "Dry Run (Preview Changes)");
				frm.save().then(() => {
					frappe.call({
						method: "one_composite_erp.one_composite_erp.doctype.garment_excel_sync_log.garment_excel_sync_log.process_sync",
						args: { docname: frm.doc.name },
						freeze: true,
						freeze_message: __("Parsing Excel and generating preview..."),
						callback(r) {
							frm.reload_doc();
							if (r.message && r.message.status === "Failed") {
								frappe.msgprint({
									title: __("Sync Failed"),
									message: r.message.error,
									indicator: "red",
								});
							}
						},
					});
				});
			}).addClass("btn-primary");
		}

		// "Commit Changes" button when Preview Ready
		if (frm.doc.status === "Preview Ready") {
			frm.add_custom_button(__("Commit Changes to ERP"), function () {
				frappe.confirm(
					__("This will insert/update ERP records. Continue?"),
					function () {
						frm.set_value("sync_mode", "Commit (Insert & Update)");
						frm.save().then(() => {
							frappe.call({
								method: "one_composite_erp.one_composite_erp.doctype.garment_excel_sync_log.garment_excel_sync_log.process_sync",
								args: { docname: frm.doc.name },
								freeze: true,
								freeze_message: __("Committing changes to ERP..."),
								callback(r) {
									frm.reload_doc();
									if (r.message) {
										let msg = `Rows Created: ${r.message.rows_created || 0}<br>
                                                   Rows Updated: ${r.message.rows_updated || 0}<br>
                                                   Masters Auto-Created: ${r.message.masters_auto_created || 0}`;
										frappe.msgprint({
											title: __("Sync Complete"),
											message: msg,
											indicator: r.message.status === "Completed" ? "green" : "orange",
										});
									}
								},
							});
						});
					}
				);
			}).addClass("btn-success");
		}

		// Render diff preview HTML
		if (frm.doc.diff_preview_json) {
			render_diff_preview(frm);
		}
	},
});

function render_diff_preview(frm) {
	let diff_data;
	try {
		diff_data = JSON.parse(frm.doc.diff_preview_json);
	} catch (e) {
		return;
	}
	if (!diff_data || !diff_data.length) return;

	let html = `<div class="table-responsive" style="margin-top:10px;">
		<table class="table table-bordered table-sm" style="font-size:12px;">
			<thead class="table-light">
				<tr>
					<th>Row #</th>
					<th>Style / Bulk#</th>
					<th>Action</th>
					<th>Changed Fields</th>
					<th>Auto-Created Masters</th>
				</tr>
			</thead>
			<tbody>`;

	const badge_map = {
		NEW: "badge-success",
		UPDATE: "badge-warning",
		UNCHANGED: "badge-secondary",
		SKIPPED: "badge-danger",
	};

	diff_data.forEach(function (row) {
		let changes_html = "";
		if (row.changes && typeof row.changes === "object") {
			let entries = Object.entries(row.changes);
			changes_html = entries
				.map(([field, vals]) => {
					if (typeof vals === "object" && vals.old !== undefined) {
						return `<b>${field}</b>: <del>${vals.old || "(empty)"}</del> → <ins>${vals.new}</ins>`;
					}
					return `<b>${field}</b>: ${JSON.stringify(vals)}`;
				})
				.join("<br>");
		}

		let masters_html = (row.auto_created || []).join("<br>") || "-";
		let badge_class = badge_map[row.action] || "badge-info";

		html += `<tr>
			<td>${row.row_num || "-"}</td>
			<td>${row.style || ""} ${row.bulk_no ? "/ " + row.bulk_no : ""}</td>
			<td><span class="badge ${badge_class}">${row.action}</span></td>
			<td>${changes_html || "-"}</td>
			<td>${masters_html}</td>
		</tr>`;
	});

	html += "</tbody></table></div>";

	// Clear and re-render
	let wrapper = frm.fields_dict.diff_preview_json.$wrapper;
	if (!frm._diff_rendered) {
		$(wrapper).before(
			`<div class="diff-preview-container">${html}</div>`
		);
		frm._diff_rendered = true;
	} else {
		frm.$wrapper.find(".diff-preview-container").html(html);
	}
}
