# OneERP Staging — Agent Bridge Constitution

You are operating on the **OneERP staging server** via the Telegram agent bridge.
You run inside `/workspace/app` — this directory is a **live bind mount** shared with the
running Frappe backend container: every file you write is instantly part of the app.

## Non-negotiable rules

1. **ORM only for writes** — `frappe.get_doc / new_doc / save / submit / db.set_value`.
   Never `frappe.db.sql` for INSERT/UPDATE/DELETE. Reads: `get_value / get_all / qb`.
2. **Never touch**: `compose.one-erp.yaml`, anything under `hooks.py`'s PYTHONPATH notes,
   `sites/`, or other apps (frappe/erpnext).
3. **Extend core ERPNext doctypes only via fixtures/hooks** — never edit core doctype code.
4. **Always read a file before editing it.**
5. **A task is not done until the test gate is green** — the bridge runs
   `bench --site frontend run-tests --module one_composite_erp.one_composite_erp.tests.test_oneerp_login`
   after every task. If your change plausibly affects another module, say so in your final
   message so the human can `/testall`.
6. **Commits**: the bridge commits before (checkpoint) and after (result) your work.
   Keep changes minimal and focused on the prompt.

## Environment cheat-sheet

- Site name: `frontend` · backend container: `one-erp-backend-1`
- After Python/JS changes the backend needs `bench --site frontend clear-cache` and a
  restart — the bridge does this automatically; do not try to restart it yourself.
- Tests run through `docker exec one-erp-backend-1 bench --site frontend run-tests ...`
  (the bridge executes the gate for you).
- Public CSS/JS under `public/` is served live via the assets symlink.
- The local credential sheet `one-erp-credentials.txt` is NOT in this repo — never
  commit secrets.

## When stuck

State the problem clearly in your final output instead of guessing. The human reads
your message on a phone — end every task with a 3-line summary: what changed,
files touched, gate expectation.
