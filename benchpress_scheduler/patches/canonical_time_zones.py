"""Store current IANA names: rows saved before engine.tz.canonical() may hold old aliases (Asia/Calcutta, which
Chrome reports). Hosts, schedules, bookings and the workspace default get the current name (Asia/Kolkata)."""

import frappe

from benchpress_scheduler.engine.tz import LEGACY_ZONES, canonical

FIELDS = (
	("Scheduler Host", "timezone"),
	("Scheduler Schedule", "timezone"),
	("Scheduler Booking", "invitee_timezone"),
)


def renames() -> dict[str, str]:
	return {old: canonical(old) for old in LEGACY_ZONES if canonical(old) != old}


def _case(field: str, pairs: dict) -> tuple[str, list]:
	"""`case f when old1 then new1 ... else f end` and its values, for one UPDATE that renames every alias."""
	sql = "case `{0}` {1} else `{0}` end".format(field, " ".join("when %s then %s" for _ in pairs))
	return sql, [x for pair in pairs.items() for x in pair]


def execute():
	"""One UPDATE per table (R-12): a single scan, however many aliases there are."""
	pairs = renames()
	if not pairs:
		return
	olds = list(pairs)
	marks = ", ".join(["%s"] * len(olds))
	for doctype, field in FIELDS:
		if frappe.db.table_exists(doctype):
			case, values = _case(field, pairs)
			frappe.db.sql(f"update `tab{doctype}` set `{field}` = {case} where `{field}` in ({marks})", (*values, *olds))
	case, values = _case("value", pairs)
	frappe.db.sql(
		f"update `tabSingles` set value = {case} where doctype = 'Scheduler Settings' and field = 'default_timezone' and value in ({marks})",
		(*values, *olds),
	)
	frappe.clear_cache(doctype="Scheduler Settings")
