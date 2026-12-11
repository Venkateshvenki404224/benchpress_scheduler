"""Owner, 12 Dec 2026: the Activity log keeps 7 days by default (was 90). A site still on the old default 90 moves to
7; a value someone chose is kept. Safe to run more than once."""

import frappe


def execute():
	if not frappe.db.exists("DocType", "Scheduler Settings"):
		return
	if int(frappe.db.get_single_value("Scheduler Settings", "log_retention_days") or 0) in (0, 90):
		frappe.db.set_single_value("Scheduler Settings", "log_retention_days", 7)
