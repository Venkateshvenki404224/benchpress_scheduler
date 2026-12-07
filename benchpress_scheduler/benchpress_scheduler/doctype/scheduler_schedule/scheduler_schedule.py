from datetime import timedelta

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from benchpress_scheduler.engine.validation import (
	bad,
	check_timezone,
	is_privileged,
	parse_time,
	plain,
	plural,
)

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MAX_HOURS_ROWS = 70
MAX_OVERRIDE_ROWS = 200
MAX_OVERRIDE_DAYS = 366


def event_types_on_default(host: str) -> list[str]:
	"""Active event types that book `host` on the host's default schedule (they name no schedule of their own)."""
	ET, EH = frappe.qb.DocType("Scheduler Event Type"), frappe.qb.DocType("Scheduler Event Host")
	own = (
		frappe.qb.from_(ET)
		.select(ET.name)
		.where(ET.host == host)
		.where(ET.is_active == 1)
		.where(ET.schedule.isnull() | (ET.schedule == ""))
		.run(pluck=True)
	)
	member = (
		frappe.qb.from_(ET)
		.join(EH)
		.on((EH.parent == ET.name) & (EH.parenttype == "Scheduler Event Type"))
		.select(ET.name)
		.where(EH.host == host)
		.where(ET.is_active == 1)
		.where(ET.schedule.isnull() | (ET.schedule == ""))
		.run(pluck=True)
	)
	return sorted(set(own) | set(member))


class SchedulerSchedule(Document):
	"""Weekly hours and date overrides in one time zone."""

	def validate(self):
		self._protect_fields()
		self.title = plain(self.title, 140, "Title", required=True)
		self.timezone = check_timezone(self.timezone, "Time zone")
		if not self.host or not frappe.db.exists("Scheduler Host", self.host):
			bad(_("Host not found."))
		self._check_hours()
		self._check_overrides()
		self._settle_default()

	def on_update(self):
		if self.is_default:
			others = frappe.get_all(
				"Scheduler Schedule",
				filters={"host": self.host, "is_default": 1, "name": ("!=", self.name)},
				pluck="name",
			)
			for name in others:
				frappe.db.set_value("Scheduler Schedule", name, "is_default", 0, update_modified=False)
			frappe.db.set_value("Scheduler Host", self.host, "default_schedule", self.name, update_modified=False)

	def on_trash(self):
		"""Hand the default over before the link check of the host row (plan §2.3)."""
		self._refuse_last_in_use()
		if frappe.db.get_value("Scheduler Host", self.host, "default_schedule") != self.name:
			return
		replacement = frappe.db.get_value(
			"Scheduler Schedule",
			{"host": self.host, "name": ("!=", self.name)},
			"name",
			order_by="creation asc",
		)
		frappe.db.set_value("Scheduler Host", self.host, "default_schedule", replacement, update_modified=False)
		if replacement:
			frappe.db.set_value("Scheduler Schedule", replacement, "is_default", 1, update_modified=False)

	def _refuse_last_in_use(self):
		"""R-08: the host's only schedule cannot go while an active event type books on it; every booking link of that
		type would show no times, with no warning anywhere."""
		if frappe.db.exists("Scheduler Schedule", {"host": self.host, "name": ("!=", self.name)}):
			return
		count = len(event_types_on_default(self.host))
		if count:
			bad(
				plural(
					count,
					"This is the only schedule, and {0} active event type uses it. Without it, nobody can book that event type. Add another schedule first, or turn the event type off.",
					"This is the only schedule, and {0} active event types use it. Without it, nobody can book those event types. Add another schedule first, or turn the event types off.",
				)
			)

	def _protect_fields(self):
		if is_privileged():
			return
		if self.is_new():
			self.is_demo = 0
		elif int(frappe.db.get_value(self.doctype, self.name, "is_demo") or 0) != int(self.is_demo or 0):
			bad(_("This value cannot be changed."))

	def _check_hours(self):
		if len(self.hours or []) > MAX_HOURS_ROWS:
			bad(_("A schedule can have at most {0} weekly time ranges.").format(MAX_HOURS_ROWS))
		by_day: dict[str, list] = {}
		for row in self.hours or []:
			if row.weekday not in WEEKDAYS:
				bad(_("Row {0}: choose a weekday.").format(row.idx))
			start = parse_time(row.start_time, "Start")
			end = parse_time(row.end_time, "End")
			if start >= end:
				bad(_("{0}: the end must be after the start (row {1}).").format(_(row.weekday), row.idx))
			by_day.setdefault(row.weekday, []).append((start, end, row.idx))
		for day, ranges in by_day.items():
			ranges.sort()
			for prev, nxt in zip(ranges, ranges[1:], strict=False):
				if nxt[0] < prev[1]:
					bad(_("{0}: the times in rows {1} and {2} overlap.").format(_(day), prev[2], nxt[2]))

	def _check_overrides(self):
		rows = self.overrides or []
		if len(rows) > MAX_OVERRIDE_ROWS:
			bad(_("A schedule can have at most {0} date overrides.").format(MAX_OVERRIDE_ROWS))
		open_ranges = []
		for row in rows:
			if not row.date_from:
				bad(_("Row {0}: choose a date.").format(row.idx))
			first = getdate(row.date_from)
			last = getdate(row.date_to) if row.date_to else first
			if last < first:
				bad(_("Row {0}: the last date is before the first.").format(row.idx))
			if (last - first) > timedelta(days=MAX_OVERRIDE_DAYS):
				bad(_("Row {0}: an override can cover at most {1} days.").format(row.idx, MAX_OVERRIDE_DAYS))
			row.date_to = last
			if row.is_unavailable:
				row.start_time = None
				row.end_time = None
				continue
			start = parse_time(row.start_time, "Start")
			end = parse_time(row.end_time, "End")
			if start >= end:
				bad(_("{0}: the end must be after the start (row {1}).").format(first, row.idx))
			for o_first, o_last, o_start, o_end, o_idx in open_ranges:
				if first <= o_last and o_first <= last and start < o_end and o_start < end:
					bad(_("{0}: the times in rows {1} and {2} overlap.").format(first, o_idx, row.idx))
			open_ranges.append((first, last, start, end, row.idx))

	def _settle_default(self):
		"""Every host with a schedule has exactly one default."""
		others_default = frappe.db.exists(
			"Scheduler Schedule", {"host": self.host, "is_default": 1, "name": ("!=", self.name)}
		)
		if not self.is_default and not others_default:
			self.is_default = 1
