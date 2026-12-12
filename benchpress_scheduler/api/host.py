"""Host API (plan §3.3). Every method needs Scheduler Host or Scheduler Admin.

T-06 stubs: names, arguments, type hints and verbs are final; bodies return sample data in the documented
shape until T-16 (profile, schedules, event types, teams) and the booking tickets fill them in. The role
check is the first statement of every method (plan §8.1-1); the object check ("own", "team") follows it."""

import json
import re
from datetime import date, datetime, timedelta

import frappe
from frappe.query_builder.functions import Count
from frappe.utils import get_time

from benchpress_scheduler.api import booking_reads as reads
from benchpress_scheduler.api._common import email_ready, invalid, is_admin, require_role, sched_error
from benchpress_scheduler.engine import booking as engine
from benchpress_scheduler.engine import slots as slots_engine
from benchpress_scheduler.engine import tz as _tz
from benchpress_scheduler.engine.validation import RESERVED_SLUGS, check_slug, plural, utcnow
from benchpress_scheduler.jobs import outbox
from benchpress_scheduler.permissions import _my_teams, booking_reach


# get_dashboard lives with the booking section below (T-17)


# -- helpers (T-16) ---------------------------------------------------------------------------------

PROFILE_FIELDS = ("display_name", "slug", "photo", "bio", "timezone", "time_format")
EVENT_SCALARS = (
	"title", "slug", "description", "kind", "duration_minutes", "color", "is_active", "is_secret",
	"requires_confirmation", "schedule", "buffer_before_min", "buffer_after_min", "min_notice_minutes",
	"window_days", "max_per_day", "max_per_week", "per_email_active_cap", "seats", "show_seats_left",
	"location_type", "location_value", "fallback_location",
	"assignment_method",  # Round Robin / Load Balancing: how a round robin type picks a host (assignment rules A-03)
)
ASSIGNMENT_METHODS = ("Round Robin", "Load Balancing")
EVENT_ROW_FIELDS = {
	"hosts": ("host", "role"),  # priority and weight stay in the table but are no longer read or written (D-2)
	"questions": ("key", "label", "type", "required", "options"),
	"reminders": ("minutes_before", "recipient"),
}
EVENT_LIST_FIELDS = [
	"name", "title", "slug", "route_key", "kind", "duration_minutes", "color", "is_active",
	"owner_kind", "host", "team",
]
HOUR_SCALARS = ("title", "timezone", "is_default")
FUTURE_STATUSES = ("Pending", "Confirmed")
MAX_PAYLOAD_ROWS = 300
LIST_CAP = reads.LIST_CAP


def _my_host() -> str | None:
	return frappe.db.get_value("Scheduler Host", {"user": frappe.session.user}, "name")


def _need_host() -> str:
	host = _my_host()
	if not host:
		sched_error("NOT_FOUND", frappe._("You do not have a host profile yet. Ask an admin to invite you as a host."))
	return host


def _payload(value, label: str) -> dict:
	if isinstance(value, str):
		try:
			value = frappe.parse_json(value)
		except Exception:
			value = None
	if not isinstance(value, dict):
		invalid(frappe._("{0} is not valid.").format(frappe._(label)))
	return value


def _rows(value, key: str) -> list[dict]:
	"""A list of plain dicts from the payload, at most MAX_PAYLOAD_ROWS."""
	if value in (None, ""):
		return []
	if not isinstance(value, list) or len(value) > MAX_PAYLOAD_ROWS:
		invalid(frappe._("{0} is not valid.").format(frappe._(key)), [key])
	for row in value:
		if not isinstance(row, dict):
			invalid(frappe._("{0} is not valid.").format(frappe._(key)), [key])
	return value


def _flag(value) -> int:
	return 1 if value in (True, 1, "1", "true", "True") else 0


def _fmt_time(value) -> str:
	"""HH:MM for a Time value; 23:59:59 (end of day) is shown as 24:00."""
	if value in (None, ""):
		return ""
	t = get_time(value)
	if t.hour == 23 and t.minute == 59 and t.second == 59:
		return "24:00"
	return t.strftime("%H:%M")


def _parse_time_input(value, label: str):
	"""'HH:MM', 'HH:MM:SS' or '24:00' (end of day) to a value the Time field stores."""
	text = str(value or "").strip()
	if text == "24:00":
		return "23:59:59"
	if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?", text):
		invalid(frappe._("{0} is not a valid time. Use 09:00 or 17:30.").format(label), ["hours"])
	return text if len(text) == 8 else text + ":00"


def _host_display_names(hosts) -> dict:
	hosts = [h for h in set(hosts) if h]
	if not hosts:
		return {}
	rows = frappe.db.get_values(
		"Scheduler Host", {"name": ("in", hosts)}, ["name", "display_name"], as_dict=True
	)
	return {r.name: r.display_name for r in rows}


def _host_photos(hosts) -> dict:
	"""{host: photo} for the hosts that have one (the same field list_hosts_for_picker returns)."""
	hosts = [h for h in set(hosts) if h]
	if not hosts:
		return {}
	rows = frappe.db.get_values("Scheduler Host", {"name": ("in", hosts)}, ["name", "photo"], as_dict=True)
	return {r.name: r.photo for r in rows if r.photo}


# -- profile ------------------------------------------------------------------------------------------


def _profile_dict(doc) -> dict:
	return {
		"name": doc.name,
		"display_name": doc.display_name,
		"slug": doc.slug,
		"photo": doc.photo or "",
		"bio": doc.bio or "",
		"timezone": doc.timezone,
		"time_format": doc.time_format or "12 h",
		"default_schedule": doc.default_schedule or "",
	}


@frappe.whitelist(methods=["GET"])
def get_profile():
	require_role()
	doc = frappe.get_doc("Scheduler Host", _need_host())
	doc.check_permission("read")
	return _profile_dict(doc)


@frappe.whitelist(methods=["POST"])
def save_profile(profile: dict):
	require_role()
	data = _payload(profile, "Profile")
	doc = frappe.get_doc("Scheduler Host", _need_host())
	if "slug" in data:
		slug = str(data["slug"] or "").strip().lower()
		try:
			check_slug(slug, "Slug", reserved=True)
		except frappe.ValidationError:
			frappe.clear_last_message()
			invalid(_slug_message(slug), ["slug"])
	for field in PROFILE_FIELDS:
		if field not in data:
			continue
		value = data[field]
		if field == "time_format":
			value = {"12h": "12 h", "24h": "24 h"}.get(str(value), value)
		doc.set(field, value)
	doc.save()
	return _profile_dict(doc)


def _slug_message(slug: str) -> str:
	if slug in RESERVED_SLUGS:
		return frappe._("This slug is reserved. Choose another.")
	return frappe._(
		"Slug must be 3 to 50 characters: lower-case letters, digits and hyphens, not starting or ending with a hyphen."
	)


# -- schedules ----------------------------------------------------------------------------------------


def _schedule_dict(doc) -> dict:
	overrides = []
	for o in doc.overrides or []:
		row = {
			"date": str(o.date_from),
			"is_unavailable": 1 if o.is_unavailable else 0,
			"start": _fmt_time(o.start_time),
			"end": _fmt_time(o.end_time),
		}
		if o.date_to and str(o.date_to) != str(o.date_from):
			row["date_to"] = str(o.date_to)
		overrides.append(row)
	return {
		"name": doc.name,
		"title": doc.title,
		"timezone": doc.timezone,
		"is_default": 1 if doc.is_default else 0,
		"hours": [
			{"day": h.weekday, "start": _fmt_time(h.start_time), "end": _fmt_time(h.end_time)}
			for h in doc.hours or []
		],
		"overrides": overrides,
	}


@frappe.whitelist(methods=["GET"])
def list_schedules():
	require_role()
	host = _my_host()
	if not host:
		return []
	names = frappe.get_list(
		"Scheduler Schedule",
		filters={"host": host},
		fields=["name", "title", "is_default"],
		order_by="is_default desc, creation asc",
		limit=100,
	)
	return [_schedule_dict(frappe.get_doc("Scheduler Schedule", n.name)) for n in names]


@frappe.whitelist(methods=["POST"])
def save_schedule(schedule: dict):
	require_role()
	data = _payload(schedule, "Schedule")
	hours = [
		{
			"weekday": str(h.get("day") or ""),
			"start_time": _parse_time_input(h.get("start"), f"{h.get('day') or 'Day'}: start"),
			"end_time": _parse_time_input(h.get("end"), f"{h.get('day') or 'Day'}: end"),
		}
		for h in _rows(data.get("hours"), "hours")
	]
	overrides = []
	for o in _rows(data.get("overrides"), "overrides"):
		unavailable = _flag(o.get("is_unavailable"))
		overrides.append(
			{
				"date_from": o.get("date") or o.get("date_from"),
				"date_to": o.get("date_to") or None,
				"is_unavailable": unavailable,
				"start_time": None if unavailable else _parse_time_input(o.get("start"), f"{o.get('date')}: start"),
				"end_time": None if unavailable else _parse_time_input(o.get("end"), f"{o.get('date')}: end"),
			}
		)
	if data.get("name"):
		doc = frappe.get_doc("Scheduler Schedule", str(data["name"]))
		doc.check_permission("write")
	else:
		host = _my_host()
		if is_admin() and data.get("host"):
			host = str(data["host"])
		elif data.get("host") and data["host"] != host:
			sched_error("FORBIDDEN", frappe._("You do not have access to this."))
		if not host:
			sched_error("NOT_FOUND", frappe._("You do not have a host profile yet."))
		doc = frappe.new_doc("Scheduler Schedule")
		doc.host = host
	for field in HOUR_SCALARS:
		if field in data:
			doc.set(field, _flag(data[field]) if field == "is_default" else data[field])
	doc.set("hours", [])
	for row in hours:
		doc.append("hours", row)
	doc.set("overrides", [])
	for row in overrides:
		doc.append("overrides", row)
	doc.save()
	return _schedule_dict(doc)


@frappe.whitelist(methods=["POST"])
def delete_schedule(name: str):
	require_role()
	doc = frappe.get_doc("Scheduler Schedule", name)
	doc.check_permission("delete")
	users = frappe.db.count("Scheduler Event Type", {"schedule": doc.name})
	if users:
		invalid(
			plural(
				users,
				"This schedule is used by {0} event type. Choose another schedule for it first.",
				"This schedule is used by {0} event types. Choose another schedule for them first.",
			)
		)
	frappe.delete_doc("Scheduler Schedule", doc.name)
	return {"ok": True}


# -- event types --------------------------------------------------------------------------------------


def _owner_labels(rows) -> dict:
	hosts = _host_display_names(r.get("host") for r in rows)
	team_ids = [r.get("team") for r in rows if r.get("team")]
	teams = {}
	if team_ids:
		teams = {
			t.name: t.title
			for t in frappe.db.get_values("Scheduler Team", {"name": ("in", team_ids)}, ["name", "title"], as_dict=True)
		}
	return {"hosts": hosts, "teams": teams}


def _event_row(r, labels) -> dict:
	return {
		"name": r.name,
		"title": r.title,
		"slug": r.slug,
		"route_key": r.route_key,
		"url": f"/book/{r.route_key}",
		"kind": r.kind,
		"duration_minutes": r.duration_minutes,
		"color": r.color,
		"is_active": 1 if r.is_active else 0,
		"owner_kind": r.owner_kind,
		"owner_label": labels["hosts"].get(r.host, "") if r.owner_kind == "Host" else labels["teams"].get(r.team, ""),
	}


@frappe.whitelist(methods=["GET"])
def list_event_types(scope: str = "mine"):
	require_role()
	if scope not in ("mine", "team", "all"):
		invalid(frappe._("Choose mine, team or all."), ["scope"])
	filters = {}
	if scope == "mine":
		host = _my_host()
		if not host:
			return []
		filters = {"owner_kind": "Host", "host": host}
	elif scope == "team":
		filters = {"owner_kind": "Team"}
	rows = frappe.get_list(
		"Scheduler Event Type",
		filters=filters,
		fields=EVENT_LIST_FIELDS,
		order_by="title asc",
		limit=LIST_CAP,
	)
	labels = _owner_labels(rows)
	upcoming = upcoming_by_event([r.name for r in rows])
	return [{**_event_row(r, labels), "upcoming": upcoming.get(r.name, 0)} for r in rows]


def upcoming_by_event(names: list[str]) -> dict[str, int]:
	"""Pending or confirmed bookings that have not ended, per event type (R-08)."""
	if not names:
		return {}
	filters = reads.Filters(statuses=FUTURE_STATUSES, ended_after=utcnow(), event_types=tuple(names))
	rows = reads.aggregate(
		None, None, filters, lambda booking: [Count("*").as_("bookings")], group=lambda booking: [booking.event_type]
	)
	return {row.event_type: int(row.bookings) for row in rows}


def _event_full(doc) -> dict:
	labels = _owner_labels([doc.as_dict()])
	out = _event_row(doc, labels)
	out.update(
		{field: doc.get(field) for field in EVENT_SCALARS if field not in out}
		| {"team": doc.team or "", "host": doc.host or ""}
	)
	names = _host_display_names(h.host for h in doc.hosts or [])
	photos = _host_photos(h.host for h in doc.hosts or [])  # DR1-08: the Team tab shows each host's picture
	out["hosts"] = [
		{"host": h.host, "display_name": names.get(h.host, ""), "role": h.role, "photo": photos.get(h.host, "")}
		for h in doc.hosts or []
	]
	out["questions"] = [
		{"key": q.key, "label": q.label, "type": q.type, "required": 1 if q.required else 0, "options": q.options or ""}
		for q in doc.questions or []
	]
	out["reminders"] = [{"minutes_before": r.minutes_before, "recipient": r.recipient} for r in doc.reminders or []]
	return out


def _load_event(name: str, ptype: str = "read"):
	doc = frappe.get_doc("Scheduler Event Type", name)
	doc.check_permission(ptype)
	return doc


@frappe.whitelist(methods=["GET"])
def get_event_defaults():
	"""Workspace defaults a new event type starts from (R-WS-02)."""
	require_role()
	from benchpress_scheduler.benchpress_scheduler.doctype.scheduler_event_type.scheduler_event_type import _workspace_defaults

	notice, window = _workspace_defaults()
	return {"min_notice_minutes": notice, "window_days": window}


@frappe.whitelist(methods=["GET"])
def get_event_type(name: str):
	require_role()
	return _event_full(_load_event(name))


def _apply_event_payload(doc, data: dict):
	for field in EVENT_SCALARS:
		if field not in data:
			continue
		value = data[field]
		if field in ("is_active", "is_secret", "requires_confirmation", "show_seats_left"):
			value = _flag(value)
		doc.set(field, value)
	for table, fields in EVENT_ROW_FIELDS.items():
		if table not in data:
			continue
		# Plan §3, no data loss: a host row keeps its stored priority and weight (nothing reads them since D-2, but a
		# rollback to 0.2.x would). Copy them from the old row of the same host; a new host takes the defaults.
		kept = {}
		if table == "hosts":
			for old in doc.get("hosts") or []:
				kept.setdefault(old.host, {"priority": old.priority, "weight": old.weight})
		doc.set(table, [])
		for row in _rows(data[table], table):
			values = {f: row.get(f) for f in fields if f in row}
			if table == "hosts" and values.get("host") in kept:
				values.update(kept[values["host"]])
			doc.append(table, values)


@frappe.whitelist(methods=["POST"])
def save_event_type(event_type: dict):
	require_role()
	data = _payload(event_type, "Event type")
	if data.get("name"):
		doc = _load_event(str(data["name"]), "write")
		if data.get("owner_kind") and data["owner_kind"] != doc.owner_kind:
			sched_error("FORBIDDEN", frappe._("You cannot change this after the event type is created."))
	else:
		doc = frappe.new_doc("Scheduler Event Type")
		doc.owner_kind = data.get("owner_kind") or "Host"
		if doc.owner_kind == "Team":
			doc.team = data.get("team")
		else:
			mine = _my_host()
			if not mine and not is_admin():
				_need_host()
			wanted = data.get("host") or mine
			if wanted != mine and not is_admin():
				sched_error("FORBIDDEN", frappe._("You do not have access to this."))
			doc.host = wanted
	if data.get("assignment_method") not in (None, "", *ASSIGNMENT_METHODS):
		invalid(frappe._("Choose how the host is picked."), ["assignment_method"])
	_apply_event_payload(doc, data)
	doc.save() if doc.get("name") and not doc.is_new() else doc.insert()
	return _event_full(doc)


def _copy_slug(doc) -> str:
	base = f"{doc.slug}-copy"[:44].rstrip("-")
	owner = {"host": doc.host} if doc.owner_kind == "Host" else {"team": doc.team}
	slug, n = base, 2
	while frappe.db.exists("Scheduler Event Type", {**owner, "slug": slug}):
		slug = f"{base}-{n}"
		n += 1
	return slug


@frappe.whitelist(methods=["POST"])
def duplicate_event_type(name: str):
	require_role()
	source = _load_event(name, "write")
	copy = frappe.copy_doc(source)
	copy.slug = _copy_slug(source)
	copy.title = f"{source.title[:130]} (copy)"
	copy.is_active = 0
	copy.is_demo = 0
	copy.insert()
	return _event_full(copy)


@frappe.whitelist(methods=["POST"])
def set_event_type_active(name: str, active: bool):
	"""Turn an event type on or off. Off stops new bookings; `upcoming` in the answer counts the bookings still to come,
	which stay valid: invitees can still reschedule or cancel them (R-08)."""
	require_role()
	doc = _load_event(name, "write")
	doc.is_active = _flag(active)
	doc.save()
	return {**_event_full(doc), "upcoming": upcoming_by_event([doc.name]).get(doc.name, 0)}


@frappe.whitelist(methods=["POST"])
def delete_event_type(name: str):
	require_role()
	doc = _load_event(name, "delete")
	future = frappe.db.count(
		"Scheduler Booking",
		{"event_type": doc.name, "status": ("in", FUTURE_STATUSES), "end_utc": (">", utcnow())},
	)
	if future:
		invalid(
			plural(
				future,
				"This event type has {0} upcoming booking. Cancel it first, or turn the event type off.",
				"This event type has {0} upcoming bookings. Cancel them first, or turn the event type off.",
			)
		)
	try:
		frappe.delete_doc("Scheduler Event Type", doc.name)
	except frappe.LinkExistsError:
		frappe.clear_messages()  # drop Frappe's own "linked with Scheduler Booking bk_..." text
		invalid(frappe._("This event type has past bookings and cannot be deleted. Turn it off instead."))
	return {"ok": True}


@frappe.whitelist(methods=["GET"])
def list_hosts_for_picker():
	require_role()
	rows = frappe.get_list(
		"Scheduler Host",
		filters={"is_active": 1},
		fields=["name", "display_name", "photo"],
		order_by="display_name asc",
		limit=LIST_CAP,
	)
	return [{"name": r.name, "display_name": r.display_name, "photo": r.photo or ""} for r in rows]

# -- bookings and dashboard (T-17) ---------------------------------------------------------------------

BOOKING = "Scheduler Booking"
TABS = ("upcoming", "pending", "past", "cancelled")
ROW_FIELDS = ["name", "status", "start_utc", "end_utc", "event_type", "kind", "invitee_name", "invitee_email", "location_type", "no_show"]
PAST_STATUSES = ("Confirmed", "Completed", "No-show")
CLOSED_STATUSES = ("Cancelled", "Declined", "Expired")
MAX_PAGE = 100


def _viewer_zone():
	"""The time zone that decides what "today" and a date filter mean: the caller's host zone, else the
	workspace default, else UTC."""
	host = _my_host()
	name = frappe.db.get_value("Scheduler Host", host, "timezone") if host else None
	name = name or frappe.db.get_single_value("Scheduler Settings", "default_timezone")
	return _tz.zone(name or "UTC")


def _local_day(value, label: str):
	text = str(value or "").strip()
	try:
		return date.fromisoformat(text)
	except ValueError:
		invalid(frappe._("{0} must look like 2026-12-31.").format(frappe._(label)), [label])


def _tab_filters(tab: str, now, **conditions) -> reads.Filters:
	"""What a tab lists. Upcoming and Pending run oldest first, Past and Cancelled newest first (NEWEST_FIRST)."""
	if tab == "upcoming":
		return reads.Filters(statuses=("Confirmed",), ended_after=now, **conditions)
	if tab == "pending":
		return reads.Filters(statuses=("Pending",), **conditions)
	if tab == "past":
		return reads.Filters(statuses=PAST_STATUSES, ended_by=now, **conditions)
	return reads.Filters(statuses=CLOSED_STATUSES, **conditions)


NEWEST_FIRST = {"upcoming": False, "pending": False, "past": True, "cancelled": True}


def _booking_filters(tab, event_type="", host="", day_from="", day_to="", search="", now=None) -> tuple[reads.Filters, str]:
	"""(filters, host) of a list request. The host filter is not a column condition: it picks the index the list
	walks (reads.branches)."""
	now = now or utcnow()
	zone = _viewer_zone()
	start_from = start_before = None
	if day_from:
		start_from = _tz.day_bounds_utc(_local_day(day_from, "date_from"), zone)[0]
	if day_to:
		start_before = _tz.day_bounds_utc(_local_day(day_to, "date_to"), zone)[1]
	if start_from and start_before and start_from >= start_before:
		invalid(frappe._("The end date is before the start date."), ["date_to"])
	term = " ".join(str(search or "").replace("%", " ").split())[:100]
	filters = _tab_filters(
		tab,
		now,
		start_from=start_from,
		start_before=start_before,
		event_type=str(event_type)[:140] if event_type else None,
		search=term or None,
	)
	return filters, (str(host)[:140] if host else "")


def booking_rows(names: list[str]) -> list:
	"""The list fields of these bookings, in the order given."""
	if not names:
		return []
	booking = frappe.qb.DocType(BOOKING)
	found = {
		row.name: row
		for row in frappe.qb.from_(booking)
		.select(*[booking[field] for field in ROW_FIELDS])
		.where(booking.name.isin(names))
		.run(as_dict=True)
	}
	return [found[name] for name in names if name in found]


def bookings_page(reach, host, filters: reads.Filters, newest_first: bool, offset: int, length: int) -> list[dict]:
	names = reads.page_names(reach, host, filters, newest_first=newest_first, offset=offset, length=length)
	return _row_dicts(booking_rows(names))


def _row_dicts(rows) -> list[dict]:
	"""BookingRow dicts for `rows` (get_list output), same order."""
	if not rows:
		return []
	names = [r.name for r in rows]
	events = {
		e.name: e
		for e in frappe.db.get_values(
			"Scheduler Event Type",
			{"name": ("in", list({r.event_type for r in rows}))},
			["name", "title", "color"],
			as_dict=True,
		)
	}
	by_booking: dict[str, list] = {}
	for h in frappe.db.get_values(
		"Scheduler Booking Host",
		{"parent": ("in", names), "parenttype": BOOKING},
		["parent", "host", "role"],
		as_dict=True,
		order_by="idx asc",
	):
		by_booking.setdefault(h.parent, []).append(h.host)
	labels = _host_display_names(h for hs in by_booking.values() for h in hs)
	out = []
	for r in rows:
		ev = events.get(r.event_type)
		out.append(
			{
				"uid": r.name,
				"status": r.status,
				"event_title": ev.title if ev else "",
				"color": (ev.color if ev else "") or "",
				"kind": r.kind or "",
				"start": _tz.iso_z(r.start_utc),
				"end": _tz.iso_z(r.end_utc),
				"invitee_name": r.invitee_name or "",
				"invitee_email": r.invitee_email or "",
				"hosts": [labels.get(h, "") for h in by_booking.get(r.name, []) if labels.get(h)],
				"location_type": r.location_type or "",
				"no_show": bool(r.no_show),
			}
		)
	return out


@frappe.whitelist(methods=["GET"])
def list_bookings(
	tab: str,
	event_type: str = "",
	host: str = "",
	date_from: str = "",
	date_to: str = "",
	search: str = "",
	page: int = 1,
	page_size: int = 20,
):
	"""One page of a Bookings tab and the number of bookings in it. The number is capped like Frappe's list view
	count: at reads.COUNT_CAP rows `total_capped` is true and the screen says "10,000+". Pages go that deep at
	most; older bookings are found with the dates."""
	require_role()
	if tab not in TABS:
		invalid(frappe._("Choose upcoming, pending, past or cancelled."), ["tab"])
	try:
		page, page_size = int(page), int(page_size)
	except (TypeError, ValueError):
		invalid(frappe._("Page and page size must be whole numbers."), ["page"])
	page = max(page, 1)
	page_size = min(max(page_size, 1), MAX_PAGE)
	offset = (page - 1) * page_size
	if offset >= reads.MAX_OFFSET:
		invalid(
			frappe._("Only the first {0} bookings of a list can be paged through. Narrow the dates to see older ones.").format(
				f"{reads.MAX_OFFSET:,}"
			),
			["page"],
		)
	filters, host = _booking_filters(tab, event_type, host, date_from, date_to, search)
	reach = booking_reach()
	newest_first = NEWEST_FIRST[tab]
	if not filters.search:
		total, capped = reads.count(reach, host, filters)
		rows = bookings_page(reach, host, filters, newest_first, offset, page_size)
		return {"rows": rows, "total": total, "total_capped": capped}
	# a substring search cannot use an index, so both reads have a deadline
	names = reads.within_time(
		reads.SEARCH_SECONDS, reads.page_names, reach, host, filters, newest_first=newest_first, offset=offset, length=page_size
	)
	if names is None:
		invalid(frappe._("This search took too long. Narrow the dates, or search for more of the name or email."), ["search"])
	counted = reads.within_time(reads.COUNT_SECONDS, reads.count, reach, host, filters)
	if counted is None:  # at least the rows found, and one more page when this one is full
		counted = (offset + len(names) + (1 if len(names) == page_size else 0), True)
	return {"rows": _row_dicts(booking_rows(names)), "total": counted[0], "total_capped": counted[1]}


def _load_booking(uid: str):
	"""The booking if the caller may read it (own, attended, team manager, admin). 404 if it does not exist,
	403 if it exists and is not theirs."""
	uid = str(uid or "").strip()
	if not uid or len(uid) > 140 or not frappe.db.exists(BOOKING, uid):
		sched_error("NOT_FOUND", frappe._("Not found."))
	doc = frappe.get_doc(BOOKING, uid)
	if not doc.has_permission("read"):
		sched_error("FORBIDDEN", frappe._("You do not have access to this."))
	return doc


def _row_of(name: str) -> dict:
	rows = frappe.get_list(BOOKING, filters={"name": name}, fields=ROW_FIELDS, limit=1)
	if not rows:  # the caller could read it a moment ago: it was just moved out of their scope
		rows = frappe.db.get_values(BOOKING, {"name": name}, ROW_FIELDS, as_dict=True)
	return _row_dicts(rows)[0]


def _who(actor: str, invitee_name: str) -> str:
	"""History actor to a display name: a user's full name, 'invitee' as the invitee's name, 'system'."""
	if not actor:
		return ""
	if actor == "invitee":
		return invitee_name or frappe._("Invitee")
	if actor == "system":
		return frappe._("System")
	if actor in ("host", "admin"):
		return frappe._("Host")
	full = frappe.db.get_value("User", actor, "full_name") if frappe.db.exists("User", actor) else None
	return full or actor


def _answers(doc) -> dict:
	try:
		data = json.loads(doc.answers) if doc.answers else {}
	except ValueError:
		data = {}
	return data if isinstance(data, dict) else {}


def _answer_rows(doc, data: dict) -> list[dict]:
	"""The answers in question order, each with the label exactly as the host wrote it. An answer to a question
	that was removed since keeps an empty label (the screen shows its key)."""
	questions = frappe.db.get_values(
		"Scheduler Event Question",
		{"parent": doc.event_type, "parenttype": "Scheduler Event Type"},
		["key", "label"],
		order_by="idx asc",
		as_dict=True,
	)
	rows = [{"key": q.key, "label": q.label or "", "value": data[q.key]} for q in questions if q.key in data]
	known = {q.key for q in questions}
	rows += [{"key": k, "label": "", "value": v} for k, v in data.items() if k not in known]
	return rows


def _assigned_by(doc) -> dict | None:
	"""Who picked the host of a round robin booking (44-ux §6), for hosts and admins only (never on a guest
	page): `{"rule": title}` for a rule; `{"rule": title, "deleted": True}` for a rule deleted since (its
	title is kept on the booking; `rule` is "" if it was never known); `{"method": "Round Robin" | "Load
	Balancing"}` when the event type's own method picked, as stored on the booking at pick time (a later change
	of the event type's method does not relabel it). None for the other kinds, and for a round robin booking
	with nothing stored (made before 0.3.0 by the old pick, or seeded demo history)."""
	if doc.kind != "Round robin":
		return None
	if doc.assignment_rule:
		title = frappe.db.get_value("Scheduler Assignment Rule", doc.assignment_rule, "title")
		if title:
			return {"rule": title}
		return {"rule": doc.assignment_rule_title or "", "deleted": True}
	if doc.assignment_rule_title:
		return {"rule": doc.assignment_rule_title, "deleted": True}
	method = doc.get("assignment_method")
	return {"method": method} if method in ASSIGNMENT_METHODS else None


@frappe.whitelist(methods=["GET"])
def get_booking(uid: str):
	require_role()
	doc = _load_booking(uid)
	answers = _answers(doc)
	booking = {
		**_row_of(doc.name),
		"answers": answers,
		"answer_rows": _answer_rows(doc, answers),
		"location": {"type": doc.location_type or "", "text": doc.location_text or ""},
		"join_url": doc.join_url or "",
		"invitee_timezone": doc.invitee_timezone or "",
		"cancel_reason": doc.cancel_reason or "",
		"no_show_at": _tz.iso_z(doc.no_show_at_utc) if doc.no_show_at_utc else "",
		"created_by": doc.created_by or "",
		"expires_at": _tz.iso_z(doc.expires_at_utc) if doc.expires_at_utc else "",
		"assigned_by": _assigned_by(doc),
	}
	history = [
		{
			"action": h.action,
			"at": _tz.iso_z(h.at_utc),
			"by": _who(h.actor, doc.invitee_name),
			"from": _tz.iso_z(h.from_start_utc) if h.from_start_utc else "",
			"to": _tz.iso_z(h.to_start_utc) if h.to_start_utc else "",
			"note": h.note or "",
		}
		for h in doc.history or []
	]
	integrations = [
		{**i, "at": _tz.iso_z(i["at"]) if isinstance(i.get("at"), datetime) else i.get("at")}
		for i in outbox.status_for(doc.name, with_audience=True)
	]
	return {"booking": booking, "history": history, "integrations": integrations}


@frappe.whitelist(methods=["POST"])
def cancel_booking(uid: str, reason: str = ""):
	require_role()
	doc = _load_booking(uid)
	engine.cancel(doc.name, reason, actor=frappe.session.user)
	return _row_of(doc.name)


@frappe.whitelist(methods=["POST"])
def reschedule_booking(uid: str, start: str):
	require_role()
	doc = _load_booking(uid)
	try:
		when = _tz.to_dt(start)
	except (TypeError, ValueError):
		invalid(frappe._("Pick a valid start time."), ["start"])
	engine.reschedule(doc.name, when, actor=frappe.session.user)
	return _row_of(doc.name)


@frappe.whitelist(methods=["POST"])
def accept_booking(uid: str):
	require_role()
	doc = _load_booking(uid)
	engine.accept(doc.name, actor=frappe.session.user)
	return _row_of(doc.name)


@frappe.whitelist(methods=["POST"])
def decline_booking(uid: str, reason: str = ""):
	require_role()
	doc = _load_booking(uid)
	engine.decline(doc.name, reason, actor=frappe.session.user)
	return _row_of(doc.name)


@frappe.whitelist(methods=["GET"])
def get_reschedule_slots(uid: str, month: str):
	require_role()
	doc = _load_booking(uid)
	if not isinstance(month, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
		invalid(frappe._("Month must look like 2026-12."), ["month"])
	ev = frappe.get_doc("Scheduler Event Type", doc.event_type)
	return {
		"month": month,
		"duration_minutes": int((doc.end_utc - doc.start_utc).total_seconds() // 60),
		"slots": slots_engine.get_month_slots(ev, month, exclude_booking=doc.name),
	}


# -- dashboard ----------------------------------------------------------------------------------------


def _checklist(host) -> list[dict]:
	"""First-run steps. A user without a host profile (an admin only) has none."""
	if not host:
		return []
	row = frappe.db.get_value(
		"Scheduler Host", host, ["display_name", "timezone", "slug", "default_schedule"], as_dict=True
	)
	has_hours = bool(
		row.default_schedule
		and frappe.db.exists("Scheduler Schedule Hours", {"parent": row.default_schedule, "parenttype": "Scheduler Schedule"})
	)
	has_event = bool(frappe.db.exists("Scheduler Event Type", {"owner_kind": "Host", "host": host}))
	has_booking = bool(frappe.db.exists("Scheduler Booking Host", {"host": host, "parenttype": BOOKING}))
	return [
		{"key": "profile", "done": bool(row.display_name and row.timezone and row.slug)},
		{"key": "availability", "done": has_hours},
		{"key": "event_type", "done": has_event},
		{"key": "share", "done": has_booking},
	]


def period_counts(reach, now=None) -> dict:
	"""`counts` of the dashboard. d7 and d30 are the meetings held in the last 7 and 30 local days, today
	included: the same rule and number as the "Meetings held" tile of Reports for those days (Confirmed or
	Completed, already ended, not marked as a no-show). Exact counts over a bounded window."""
	now = now or utcnow()
	zone = _viewer_zone()
	today = _tz.local_date(now, zone)
	counts = {}
	for key, days in (("d7", 7), ("d30", 30)):
		filters = reads.Filters(
			statuses=("Confirmed", "Completed"),
			start_from=_tz.day_bounds_utc(today - timedelta(days=days - 1), zone)[0],
			start_before=_tz.day_bounds_utc(today, zone)[1],
			ended_by=now,
			not_no_show=True,
		)
		counts[key] = reads.count(reach, None, filters, cap=None)[0]
	return counts


@frappe.whitelist(methods=["GET"])
def get_dashboard():
	require_role()
	now = utcnow()
	zone = _viewer_zone()
	day_start, day_end = _tz.day_bounds_utc(_tz.local_date(now, zone), zone)
	host = _my_host()
	reach = booking_reach()
	upcoming = _tab_filters("upcoming", now)
	today = _tab_filters("upcoming", now, start_from=day_start, start_before=day_end)
	pending = _tab_filters("pending", now)
	events = frappe.get_list(
		"Scheduler Event Type",
		filters={"is_active": 1},
		fields=["name", "title", "color", "route_key"],
		order_by="title asc",
		limit=20,
	)
	return {
		"checklist": _checklist(host),
		"today": bookings_page(reach, None, today, False, 0, 50),
		"upcoming": bookings_page(reach, None, upcoming, False, 0, 10),
		"pending": bookings_page(reach, None, pending, False, 0, 20),
		"counts": period_counts(reach, now),
		"event_types": [
			{"name": e.name, "title": e.title, "color": e.color or "", "url": f"/book/{e.route_key}"} for e in events
		],
		**_warnings(host),
	}


def _warnings(host) -> dict:
	"""Dashboard warnings, most urgent first (R-05, R-06, R-14), and the numbers behind them in ``alerts``.

	Everyone: email not set up, their own calendar to reconnect, booking mail that failed (a host: their bookings
	only). Admins also: the Frappe scheduler is off or paused, other hosts' calendars to reconnect, all failed mail."""
	from benchpress_scheduler.jobs import health

	admin = is_admin()
	warnings, alerts = [], {}
	if not email_ready():
		warnings.append("email_not_set_up")
	if admin:
		state = health.scheduler_state()
		if state != "running":
			warnings.append("scheduler_off" if state == "off" else "scheduler_paused")
	mine = health.calendars_to_reconnect(host) if host else []
	if mine:
		warnings.append("calendar_needs_reconnect")
		alerts["calendar_provider"] = mine[0]["provider"]
	if admin:
		others = [c for c in health.calendars_to_reconnect() if c["host"] != host]
		if others:
			warnings.append("calendars_need_reconnect")
			alerts["calendars_to_reconnect"] = [{"display_name": c["display_name"], "provider": c["provider"]} for c in others]
	failed = health.failed_mail(None if admin else host) if (admin or host) else 0
	if failed:
		warnings.append("mail_failed")
		alerts["mail_failed"] = failed
	return {"warnings": warnings, "alerts": alerts}


# -- teams --------------------------------------------------------------------------------------------


def _managed_teams(host) -> set:
	return set(_my_teams(host, managers_only=True))


@frappe.whitelist(methods=["GET"])
def list_teams():
	require_role()
	teams = frappe.get_list(
		"Scheduler Team",
		fields=["name", "title", "slug", "is_active"],
		order_by="title asc",
		limit=LIST_CAP,
	)
	managed = _managed_teams(_my_host())
	admin = is_admin()
	member = frappe.qb.DocType("Scheduler Team Member")
	sizes = dict(
		frappe.qb.from_(member)
		.select(member.parent, Count("*"))
		.where(member.parenttype == "Scheduler Team")
		.where(member.parent.isin([team.name for team in teams] or [""]))
		.groupby(member.parent)
		.run()
	)
	return [
		{
			"name": t.name,
			"title": t.title,
			"slug": t.slug,
			"is_active": 1 if t.is_active else 0,
			"member_count": int(sizes.get(t.name, 0)),
			"can_manage": bool(admin or t.name in managed),
		}
		for t in teams
	]


def _team_dict(doc) -> dict:
	names = _host_display_names(m.host for m in doc.members or [])
	managed = _managed_teams(_my_host())
	return {
		"name": doc.name,
		"title": doc.title,
		"slug": doc.slug,
		"description": doc.description or "",
		"logo": doc.logo or "",
		"is_active": 1 if doc.is_active else 0,
		"can_manage": bool(is_admin() or doc.name in managed),
		"members": [
			{"host": m.host, "display_name": names.get(m.host, ""), "is_manager": 1 if m.is_manager else 0}
			for m in doc.members or []
		],
	}


@frappe.whitelist(methods=["GET"])
def get_team(name: str):
	require_role()
	doc = frappe.get_doc("Scheduler Team", name)
	doc.check_permission("read")
	return _team_dict(doc)


@frappe.whitelist(methods=["POST"])
def save_team(team: dict):
	require_role()
	data = _payload(team, "Team")
	if data.get("name"):
		doc = frappe.get_doc("Scheduler Team", str(data["name"]))
		doc.check_permission("write")
	else:
		doc = frappe.new_doc("Scheduler Team")  # only an admin passes the insert check (plan §2.4)
	for field in ("title", "slug", "description", "logo"):
		if field in data:
			doc.set(field, data[field])
	if "is_active" in data:
		doc.is_active = _flag(data["is_active"])
	if "members" in data:
		members = _rows(data["members"], "members")
		if doc.get("name") and not is_admin() and members and not any(_flag(m.get("is_manager")) for m in members):
			invalid(frappe._("A team needs at least one manager."), ["members"])
		doc.set("members", [])
		for m in members:
			doc.append("members", {"host": m.get("host"), "is_manager": _flag(m.get("is_manager"))})
	doc.save() if not doc.is_new() else doc.insert()
	return _team_dict(doc)

# Words of docs/assignment-rules/44-ux.md §3 (assignment rules plan §4, engine/assign.py). The frontend keeps the
# same words as its fallback. No admin is named in any of them.
RULE_TEXT = (
	"Who gets the meeting: assignment rules are checked first, highest priority first. A rule fits by event type, "
	"the day of the meeting and the invitee's answer, and picks one of its own hosts who is free at that time. "
	"If no rule fits, the event type picks from its own rotating hosts: Round robin takes turns in list order, "
	"Load balancing picks the free host with the fewest upcoming meetings."
)
# RULE_TEXTS: words of 53-design-review §2 (ux ruling, replaces 44-ux §3). The Team tab's order note already says the
# turn order, so each line adds only the one new fact (DR1-02).
RULE_TEXTS = {
	"Round Robin": "A host who is busy at the time the invitee picks is skipped, and the turn goes to the next free host.",
	"Load Balancing": "Upcoming meetings are counted across all of a host's event types.",
}
RULES_TEXT = "Assignment rules are checked first. A rule can send the booking to other hosts by the invitee's answer or the day."
RR_COUNTED = ("Pending", "Confirmed", "Completed", "No-show")


@frappe.whitelist(methods=["GET"])
def get_team_counts(name: str, days: int = 30):
	"""Count per rotating host of the team's round-robin event types: bookings assigned to the host (role
	Assigned) in a counted status whose `created_at_utc` is within `days` days. Rows: host, display_name,
	confirmed (event-host priority and weight are no longer read: owner decision D-2). Also the words of
	44-ux §3: `rule_text` (general), `rule_texts` (by assignment method) and `rules_text`."""
	require_role()
	try:
		days = int(days)
	except (TypeError, ValueError):
		invalid(frappe._("Days must be a whole number."), ["days"])
	days = min(max(days, 1), 365)
	team = frappe.get_doc("Scheduler Team", str(name or ""))
	team.check_permission("read")
	events = frappe.get_list(
		"Scheduler Event Type",
		filters={"owner_kind": "Team", "team": team.name, "kind": "Round robin"},
		fields=["name"],
		order_by="name asc",
		limit=500,
	)
	events = [e.name for e in events]
	members: dict[str, None] = {}
	for h in frappe.db.get_values(
		"Scheduler Event Host",
		{"parent": ("in", events or [""]), "parenttype": "Scheduler Event Type", "role": "Rotating"},
		["parent", "host"],
		as_dict=True,
		order_by="parent asc, idx asc",
	):
		members.setdefault(h.host, None)
	for m in team.members or []:  # a member who rotates nowhere yet is still listed
		members.setdefault(m.host, None)
	counts = {h: 0 for h in members}
	if events:
		B, H = frappe.qb.DocType(BOOKING), frappe.qb.DocType("Scheduler Booking Host")
		found = (
			frappe.qb.from_(B)
			.join(H)
			.on((H.parent == B.name) & (H.parenttype == BOOKING))
			.select(H.host, B.name)
			.where(B.event_type.isin(events))
			.where(H.role == "Assigned")
			.where(B.status.isin(list(RR_COUNTED)))
			.where(B.created_at_utc >= utcnow() - timedelta(days=days))
			.run(as_dict=True)
		)
		for r in found:
			if r.host in counts:
				counts[r.host] += 1
	labels = _host_display_names(members)
	rows = [{"host": h, "display_name": labels.get(h, ""), "confirmed": counts[h]} for h in members]
	rows.sort(key=lambda r: (r["display_name"] or "", r["host"]))
	return {"rule_text": RULE_TEXT, "rule_texts": dict(RULE_TEXTS), "rules_text": RULES_TEXT, "rows": rows}


# -- admin-first setup state (plan §3.1; T-06 contract, T-18 computes it) --------------------------------


@frappe.whitelist(methods=["GET"])
def get_setup_state():
	"""Which admin steps are done and what this caller is waiting on. Read-only. `workspace` is None for a host;
	no admin is named or counted to anyone (plan §1 D-30)."""
	require_role()
	from benchpress_scheduler.api import _setup

	return _setup.setup_state()
