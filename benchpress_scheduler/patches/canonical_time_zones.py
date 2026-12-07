"""Store current IANA names: rows saved before engine.tz.canonical() may hold old aliases (Asia/Calcutta, which
Chrome reports). Hosts, schedules, bookings and the workspace default get the current name (Asia/Kolkata)."""

import frappe

from benchpress_scheduler.engine.tz import LEGACY_ZONES, canonical

FIELDS = (
	("Scheduler Host", "timezone"),
	("Scheduler Schedule", "timezone"),
	("Scheduler Booking", "invitee_timezone"),
)


def execute():
	for old in LEGACY_ZONES:
		new = canonical(old)
		if new == old:
			continue
		for doctype, field in FIELDS:
			if frappe.db.table_exists(doctype):
				frappe.db.sql(f"update `tab{doctype}` set `{field}` = %s where `{field}` = %s", (new, old))
		frappe.db.sql(
			"update `tabSingles` set value = %s where doctype = 'Scheduler Settings' and field = 'default_timezone' and value = %s",
			(new, old),
		)
	frappe.clear_cache(doctype="Scheduler Settings")
