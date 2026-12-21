/* Shared OneERP Table Sorting Utility (QA Standard)
 * Automatically attaches ascending/descending click sorting to every <th>
 * in a table, with smart Numeric (incl. currency/commas/%), Date, and String
 * comparison. Never breaks existing table markup.
 */
window.oneerp = window.oneerp || {};

(function () {
	function parseValue(text) {
		var raw = (text || '').trim();
		if (!raw || raw === '—' || raw === '-') return { kind: 'empty', val: '' };

		// ISO date YYYY-MM-DD
		if (/^\d{4}-\d{2}-\d{2}/.test(raw)) {
			return { kind: 'num', val: Date.parse(raw.slice(0, 10)) || 0 };
		}

		// Currency / numeric (e.g., "৳1.05 Cr", "৳36.00 L", "$ 30,000", "408,122", "12 pts", "801 D OVER")
		var numRaw = raw.replace(/[৳$,%\s]/g, '');
		var unitMult = 1;
		if (/^[\d.,]+Cr/i.test(numRaw)) {
			unitMult = 10000000;
			numRaw = numRaw.replace(/Cr.*$/i, '');
		} else if (/^[\d.,]+L/i.test(numRaw)) {
			unitMult = 100000;
			numRaw = numRaw.replace(/L.*$/i, '');
		}
		var m = numRaw.match(/^-?\d+(?:\.\d+)?/);
		if (m && (/\d/.test(raw) && !/[a-z]{4,}/i.test(raw.replace(/over|pts|sqyd|day|days|cr|no ex-fty/gi, '')))) {
			var parsed = parseFloat(m[0].replace(/,/g, ''));
			if (!isNaN(parsed)) {
				return { kind: 'num', val: parsed * unitMult };
			}
		}

		return { kind: 'str', val: raw.toLowerCase() };
	}

	function compareCells(aText, bText, dir) {
		var a = parseValue(aText);
		var b = parseValue(bText);
		if (a.kind === 'empty' && b.kind === 'empty') return 0;
		if (a.kind === 'empty') return 1; // empties always last
		if (b.kind === 'empty') return -1;
		var cmp = 0;
		if (a.kind === 'num' && b.kind === 'num') {
			cmp = a.val - b.val;
		} else {
			cmp = String(a.val).localeCompare(String(b.val));
		}
		return dir === 'desc' ? -cmp : cmp;
	}

	function updateHeaderIndicators(table, activeIdx, dir) {
		var ths = table.querySelectorAll('thead th');
		ths.forEach(function (th, idx) {
			var ind = th.querySelector('.oerp-sort-ind');
			if (!ind) return;
			if (idx === activeIdx) {
				ind.textContent = dir === 'asc' ? ' ▲' : ' ▼';
				ind.style.opacity = '1';
			} else {
				ind.textContent = ' ⇅';
				ind.style.opacity = '0.45';
			}
		});
	}

	window.oneerp.makeTableSortable = function (table) {
		if (!table || table.getAttribute('data-oerp-sortable') === '1') return;
		var thead = table.querySelector('thead');
		var tbody = table.querySelector('tbody');
		if (!thead || !tbody) return;

		table.setAttribute('data-oerp-sortable', '1');
		var ths = thead.querySelectorAll('th');
		ths.forEach(function (th, colIdx) {
			var label = (th.textContent || '').trim();
			// Skip empty / action-only columns
			if (!label || /^(action|actions)$/i.test(label)) return;

			th.style.cursor = 'pointer';
			th.style.userSelect = 'none';
			th.setAttribute('title', 'Click to sort');

			if (!th.querySelector('.oerp-sort-ind')) {
				var span = document.createElement('span');
				span.className = 'oerp-sort-ind';
				span.textContent = ' ⇅';
				span.style.fontSize = '10px';
				span.style.opacity = '0.45';
				th.appendChild(span);
			}

			th.addEventListener('click', function () {
				var prevCol = table.getAttribute('data-sort-col');
				var prevDir = table.getAttribute('data-sort-dir');
				var nextDir = (String(prevCol) === String(colIdx) && prevDir === 'asc') ? 'desc' : 'asc';
				table.setAttribute('data-sort-col', String(colIdx));
				table.setAttribute('data-sort-dir', nextDir);

				var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
				rows.sort(function (ra, rb) {
					var ca = ra.children[colIdx];
					var cb = rb.children[colIdx];
					return compareCells(ca ? ca.textContent : '', cb ? cb.textContent : '', nextDir);
				});
				rows.forEach(function (r) { tbody.appendChild(r); });
				updateHeaderIndicators(table, colIdx, nextDir);
			});
		});
	};
})();
