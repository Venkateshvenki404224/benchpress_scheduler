"""Reports API (R-APP-10): KPI tiles, bookings over time, by event type, by host, busiest times, CSV export and
no-show marking.

Who sees what is decided here on the server, with the same SQL condition the Booking list uses
(`permissions.booking_query`): Scheduler Admin and System Manager see the whole workspace, a team manager the
bookings of the teams they manage plus their own, any other host only their own. The client never narrows or
widens it. Every section is one aggregate SQL query (never a per-row loop); only the chart buckets are folded into
local days in Python, from at most one row per 15 minutes."""

import csv
import io
from datetime import UTC, date, datetime, timedelta

import frappe

from benchpress_scheduler import permissions
from benchpress_scheduler.api import report_cache
from benchpress_scheduler.api._common import invalid, is_admin, require_role
from benchpress_scheduler.api.host import _host_display_names, _load_booking, _managed_teams, _my_host, _viewer_zone
from benchpress_scheduler.engine import tz as _tz
from benchpress_scheduler.engine.validation import utcnow

BOOKING = "Scheduler Booking"
T_BOOKING = "`tabScheduler Booking`"
PRESETS = ("this_month", "last_month", "last_30", "last_90", "this_year", "custom")
MAX_DAYS = 732
WEEK_GRAIN_AFTER = 62
EXPORT_LIMIT = 10000
# what counts as a meeting that took place: a confirmed or completed booking whose end has passed and that was not
# marked as a no-show
HELD_SQL = "(status in ('Confirmed', 'Completed') and end_utc <= %(now)s and coalesce(no_show, 0) = 0)"
NOSHOW_SQL = "(coalesce(no_show, 0) = 1 or status = 'No-show')"


# -- who and what ---------------------------------------------------------------------------------------


def _role() -> str:
	"""'admin', 'manager' or 'host'. Raises 403 for a guest and for a user without a Scheduler role."""
	require_role()
	if is_admin():
		return "admin"
	return "manager" if _managed_teams(_my_host()) else "host"


def _local_day(value, label: str) -> date:
	try:
		return date.fromisoformat(str(value or "").strip())
	except ValueError:
		invalid(frappe._("{0} must look like 2026-12-31.").format(frappe._(label)), [label])


def resolve_period(preset: str, date_from: str = "", date_to: str = "", now: datetime | None = None) -> dict:
	"""The period as local days (inclusive) and as UTC bounds [lo, hi), plus the previous period.

	"This month" is the whole calendar month, today and the days still to come included, so a booking made for later
	this month counts at once (meetings held only ever count meetings that have ended); its previous period is the
	whole previous month. Every other preset is compared with the period of equal length just before it. "This year"
	runs to today."""
	now = now or utcnow()
	zone = _viewer_zone()
	today = _tz.local_date(now, zone)
	if preset == "this_month":
		first = today.replace(day=1)
		last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
	elif preset == "last_month":
		last = today.replace(day=1) - timedelta(days=1)
		first = last.replace(day=1)
	elif preset == "last_30":
		first, last = today - timedelta(days=29), today
	elif preset == "last_90":
		first, last = today - timedelta(days=89), today
	elif preset == "this_year":
		first, last = today.replace(month=1, day=1), today
	elif preset == "custom":
		first, last = _local_day(date_from, "date_from"), _local_day(date_to, "date_to")
		if last < first:
			invalid(frappe._("The end date is before the start date."), ["date_to"])
	else:
		invalid(frappe._("Choose a period from the list."), ["period"])
	days = (last - first).days + 1
	if days > MAX_DAYS:
		invalid(frappe._("Choose a period of two years or less."), ["date_to"])
	prev_first = (first - timedelta(days=1)).replace(day=1) if preset == "this_month" else first - timedelta(days=days)
	return {
		"zone": zone,
		"now": now,
		"first": first,
		"last": last,
		"days": days,
		"lo": _tz.day_bounds_utc(first, zone)[0],
		"hi": _tz.day_bounds_utc(last, zone)[1],
		"prev_lo": _tz.day_bounds_utc(prev_first, zone)[0],
		"prev_first": prev_first,
		"prev_last": first - timedelta(days=1),
	}


def _scope(user: str) -> str:
	"""SQL condition that limits `tabScheduler Booking` to what the caller may read: the same rule as
	`permissions.booking_query` (own bookings, plus the bookings of event types of teams they manage), written
	with EXISTS so MariaDB walks the host index instead of materialising a 50,000 row IN list. Anyone the
	permission hook does not narrow gets no condition. The permission matrix tests pin the two together."""
	if not permissions.booking_query(user):
		return ""
	me = _my_host()
	if not me:
		return "and 1 = 0"
	parts = [
		"exists (select 1 from `tabScheduler Booking Host` sh where sh.parent = "
		f"{T_BOOKING}.name and sh.parenttype = 'Scheduler Booking' and sh.host = {frappe.db.escape(me)})"
	]
	managed = list(_managed_teams(me))
	if managed:
		parts.append(
			"event_type in (select name from `tabScheduler Event Type` "
			f"where team in ({', '.join(frappe.db.escape(t) for t in managed)}))"
		)
	return "and (" + " or ".join(parts) + ")"


def _where(p: dict, role: str, event_type="", team="", host="", lo_key="lo") -> tuple[str, dict]:
	"""WHERE fragment (starting with `and`) and its parameters. Table is never aliased: the permission condition
	names it in full."""
	args = {"lo": p[lo_key], "hi": p["hi"], "now": p["now"]}
	sql = f"start_utc >= %(lo)s and start_utc < %(hi)s {_scope(frappe.session.user)}"
	if event_type:
		sql += " and event_type = %(event_type)s"
		args["event_type"] = str(event_type)[:140]
	if team:
		sql += " and event_type in (select name from `tabScheduler Event Type` where team = %(team)s)"
		args["team"] = str(team)[:140]
	# only an admin or a manager may narrow by host; a plain host has only their own bookings anyway
	if host and role in ("admin", "manager"):
		sql += (
			f" and {T_BOOKING}.name in (select parent from `tabScheduler Booking Host` "
			"where parenttype = 'Scheduler Booking' and host = %(host)s)"
		)
		args["host"] = str(host)[:140]
	return sql, args


# -- filter options ---------------------------------------------------------------------------------------


@frappe.whitelist(methods=["GET"])
def get_report_filters():
	"""Options of the three filters and the caller's reach: `scope` is admin, manager or host."""
	role = _role()
	events = frappe.get_list(
		"Scheduler Event Type", fields=["name", "title"], order_by="title asc", limit=500
	)
	teams = frappe.get_list("Scheduler Team", fields=["name", "title"], order_by="title asc", limit=500)
	hosts = []
	if role == "manager":
		managed = _managed_teams(_my_host())
		teams = [t for t in teams if t.name in managed]
	if role in ("admin", "manager"):
		filters = {"is_active": 1}
		if role == "manager":
			names = frappe.get_all(
				"Scheduler Team Member", filters={"parent": ("in", list(managed)), "parenttype": "Scheduler Team"}, pluck="host"
			)
			filters["name"] = ("in", list(set(names) | {_my_host()}))
		hosts = frappe.get_all("Scheduler Host", filters=filters, fields=["name", "display_name"], order_by="display_name asc", limit=500)
	return {
		"scope": role,
		"event_types": [{"value": e.name, "label": e.title} for e in events],
		"teams": [{"value": t.name, "label": t.title} for t in teams],
		"hosts": [{"value": h.name, "label": h.display_name} for h in hosts],
	}


# -- the report -------------------------------------------------------------------------------------------

COUNTS = ("total", "cancelled", "pending", "declined", "held", "no_show")
_SUMS = f"""count(*) as total,
	coalesce(sum(status = 'Cancelled'), 0) as cancelled,
	coalesce(sum(status = 'Pending'), 0) as pending,
	coalesce(sum(status in ('Declined', 'Expired')), 0) as declined,
	coalesce(sum({HELD_SQL}), 0) as held,
	coalesce(sum({NOSHOW_SQL}), 0) as no_show"""
# TO_SECONDS does not depend on the session time zone; seconds from year 0 to 1970-01-01
_EPOCH_SECONDS = 62167219200
BUCKET = 900  # chart buckets are 15 minutes, so every zone offset (even +5:45) lands on a bucket edge


def _main_rows(p, role, event_type, team, host):
	"""One scan of the period: counts per event type per 15 minute bucket. The KPI tiles, the chart, the
	event type table and the heatmap are all folded from these rows."""
	sql, args = _where(p, role, event_type, team, host)
	return frappe.db.sql(
		f"""select event_type, to_seconds(start_utc) div {BUCKET} as bucket, {_SUMS}
		from {T_BOOKING} where {sql} group by event_type, bucket""",
		args,
		as_dict=True,
	)


def _previous_counts(p, role, event_type, team, host) -> dict:
	args_p = dict(p, lo=p["prev_lo"], hi=p["lo"])
	sql, args = _where(args_p, role, event_type, team, host)
	row = frappe.db.sql(f"select {_SUMS} from {T_BOOKING} where {sql}", args, as_dict=True)[0]
	return {k: int(row[k] or 0) for k in COUNTS}


def _rate(d: dict, key: str) -> float:
	base = d["total"] if key == "cancelled" else d["held"] + d["no_show"]
	return round(d[key] / base, 4) if base else 0.0


def _kpis(cur: dict, prev: dict) -> dict:
	out = {k: {"value": cur[k], "previous": prev[k]} for k in COUNTS}
	out["cancel_rate"] = {"value": _rate(cur, "cancelled"), "previous": _rate(prev, "cancelled")}
	out["no_show_rate"] = {"value": _rate(cur, "no_show"), "previous": _rate(prev, "no_show")}
	return out


def _share(rows, key="total"):
	top = max([r[key] for r in rows] or [0])
	for r in rows:
		r["share"] = round(r[key] / top, 4) if top else 0
	return rows


def _fold(rows, p):
	"""Fold the main rows into KPI sums, local days or weeks, a weekday x hour grid and per event type sums."""
	zone = p["zone"]
	grain = "week" if p["days"] > WEEK_GRAIN_AFTER else "day"
	step = timedelta(days=7 if grain == "week" else 1)
	cursor = p["first"] - timedelta(days=p["first"].weekday()) if grain == "week" else p["first"]
	series = {}
	while cursor <= p["last"]:
		series[cursor] = {"count": 0, "cancelled": 0}
		cursor += step
	grid = [[0] * 24 for _ in range(7)]
	cur = dict.fromkeys(COUNTS, 0)
	by_event: dict[str, dict] = {}
	for r in rows:
		local = _tz.utc_to_local(datetime.fromtimestamp(r.bucket * BUCKET - _EPOCH_SECONDS, UTC).replace(tzinfo=None), zone)
		day = local.date()
		key = day - timedelta(days=day.weekday()) if grain == "week" else day
		n = int(r.total)
		if key in series:
			series[key]["count"] += n
			series[key]["cancelled"] += int(r.cancelled)
		active = n - int(r.cancelled) - int(r.declined)
		if active:
			grid[local.weekday()][local.hour] += active
		ev = by_event.setdefault(r.event_type, dict.fromkeys(COUNTS, 0))
		for k in COUNTS:
			cur[k] += int(r[k])
			ev[k] += int(r[k])
	days = [{"date": k.isoformat(), "count": v["count"], "cancelled": v["cancelled"]} for k, v in series.items()]
	return cur, days, grid, grain, by_event


def _by_event_type(by_event: dict) -> list[dict]:
	meta = {
		e.name: e
		for e in frappe.db.get_values(
			"Scheduler Event Type", {"name": ("in", list(by_event) or [""])}, ["name", "title", "color"], as_dict=True
		)
	}
	rows = [
		{
			"event_type": name,
			"title": meta[name].title if name in meta else name,
			"color": (meta[name].color if name in meta else "") or "",
			**{k: v[k] for k in ("total", "held", "cancelled", "no_show")},
		}
		for name, v in by_event.items()
	]
	rows.sort(key=lambda r: (-r["total"], r["title"]))
	return _share(rows[:200])


def _by_host(p, role, event_type, team, host) -> list[dict]:
	"""Bookings per host row (a collective booking counts for each of its hosts). A manager sees only the hosts
	of the teams they manage and themselves.

	`straight_join` keeps the bookings of the period as the driving table: the filter is on them. Left to itself the
	optimiser sometimes starts from every host row of the site (measured: 185 ms instead of 28 ms at 50,000
	bookings)."""
	sql, args = _where(p, role, event_type, team, host)
	rows = frappe.db.sql(
		f"""select h.host as host, count(*) as total,
			coalesce(sum({HELD_SQL}), 0) as held,
			coalesce(sum(status = 'Cancelled'), 0) as cancelled,
			coalesce(sum({NOSHOW_SQL}), 0) as no_show
		from {T_BOOKING}
		straight_join `tabScheduler Booking Host` h on h.parent = {T_BOOKING}.name and h.parenttype = 'Scheduler Booking'
		where {sql} group by h.host order by total desc, h.host limit 500""",
		args,
		as_dict=True,
	)
	if role == "manager":
		me = _my_host()
		members = frappe.get_all(
			"Scheduler Team Member",
			filters={"parent": ("in", list(_managed_teams(me))), "parenttype": "Scheduler Team"},
			pluck="host",
		)
		allowed = set(members) | {me}
		rows = [r for r in rows if r.host in allowed]
	labels = _host_display_names(r.host for r in rows)
	return _share(
		[
			{
				"host": r.host,
				"display_name": labels.get(r.host, r.host),
				"total": int(r.total),
				"held": int(r.held),
				"cancelled": int(r.cancelled),
				"no_show": int(r.no_show),
			}
			for r in rows
		]
	)


@frappe.whitelist(methods=["GET"])
def get_report(period: str = "this_month", date_from: str = "", date_to: str = "", event_type: str = "", team: str = "", host: str = ""):
	"""Everything the Reports page shows, for one period and one set of filters. The result is kept for 60
	seconds per user, reach and filters, and dropped as soon as a booking changes (report_cache, P-09)."""
	role = _role()
	p = resolve_period(period, date_from, date_to)
	user = frappe.session.user
	zone = getattr(p["zone"], "key", str(p["zone"]))
	key = report_cache.key_for(user, role, _scope(user), period, p["first"], p["last"], zone, event_type, team, host)
	report = report_cache.get(key)
	if report is None:
		report = build_report(period, p, role, event_type, team, host)
		report_cache.put(key, report)
	return report


def build_report(period: str, p: dict, role: str, event_type: str = "", team: str = "", host: str = "") -> dict:
	"""The report, computed from the database (no cache)."""
	cur, series, grid, grain, by_event = _fold(_main_rows(p, role, event_type, team, host), p)
	return {
		"scope": role,
		"period": {
			"preset": period,
			"from": p["first"].isoformat(),
			"to": p["last"].isoformat(),
			"days": p["days"],
			"previous_from": p["prev_first"].isoformat(),
			"previous_to": p["prev_last"].isoformat(),
			"zone": getattr(p["zone"], "key", str(p["zone"])),
		},
		"kpis": _kpis(cur, _previous_counts(p, role, event_type, team, host)),
		"grain": grain,
		"series": series,
		"by_event_type": _by_event_type(by_event),
		"by_host": _by_host(p, role, event_type, team, host) if role in ("admin", "manager") else [],
		"heatmap": grid,
		"export_limit": EXPORT_LIMIT,
	}


# -- CSV export -------------------------------------------------------------------------------------------

CSV_COLUMNS = (
	"Booking ID",
	"Event type",
	"Host(s)",
	"Invitee name",
	"Invitee email",
	"Start (UTC)",
	"Start (viewer zone)",
	"Status",
	"No-show",
	"Created at (UTC)",
	"Cancel reason",
)


def _cell(value) -> str:
	"""Text for a CSV cell. A value a spreadsheet would read as a formula gets a leading apostrophe."""
	text = "" if value is None else str(value)
	return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@frappe.whitelist(methods=["GET"])
def export_csv(period: str = "this_month", date_from: str = "", date_to: str = "", event_type: str = "", team: str = "", host: str = ""):
	"""The bookings of the period and filters as a CSV download, same permission rules as `get_report`."""
	role = _role()
	p = resolve_period(period, date_from, date_to)
	sql, args = _where(p, role, event_type, team, host)
	rows = frappe.db.sql(
		f"""select name, event_type, invitee_name, invitee_email, start_utc, status, coalesce(no_show, 0) as no_show,
			created_at_utc, cancel_reason
		from {T_BOOKING} where {sql} order by start_utc asc, name asc limit {EXPORT_LIMIT}""",
		args,
		as_dict=True,
	)
	names = [r.name for r in rows]
	hosts: dict[str, list[str]] = {}
	if names:
		for h in frappe.db.get_values(
			"Scheduler Booking Host", {"parent": ("in", names), "parenttype": BOOKING}, ["parent", "host"], as_dict=True, order_by="idx asc"
		):
			hosts.setdefault(h.parent, []).append(h.host)
	labels = _host_display_names(h for hs in hosts.values() for h in hs)
	titles = {
		e.name: e.title
		for e in frappe.db.get_values(
			"Scheduler Event Type", {"name": ("in", list({r.event_type for r in rows}) or [""])}, ["name", "title"], as_dict=True
		)
	}
	zone = p["zone"]
	out = io.StringIO()
	writer = csv.writer(out, lineterminator="\r\n")
	writer.writerow(CSV_COLUMNS)
	for r in rows:
		local = _tz.utc_to_local(r.start_utc, zone)
		writer.writerow(
			[
				_cell(x)
				for x in (
					r.name,
					titles.get(r.event_type, r.event_type),
					"; ".join(labels.get(h, h) for h in hosts.get(r.name, [])),
					r.invitee_name,
					r.invitee_email,
					_tz.iso_z(r.start_utc),
					local.strftime("%Y-%m-%d %H:%M ") + getattr(zone, "key", str(zone)),
					r.status,
					"Yes" if r.no_show or r.status == "No-show" else "No",
					_tz.iso_z(r.created_at_utc) if r.created_at_utc else "",
					r.cancel_reason or "",
				)
			]
		)
	frappe.response["type"] = "download"
	frappe.response["filename"] = f"bookings-{p['first'].isoformat()}-to-{p['last'].isoformat()}.csv"
	frappe.response["filecontent"] = ("﻿" + out.getvalue()).encode("utf-8")
	frappe.response["content_type"] = "text/csv; charset=utf-8"


# -- no-show ----------------------------------------------------------------------------------------------


def _no_show_state(doc) -> dict:
	return {
		"uid": doc.name,
		"no_show": bool(doc.no_show),
		"no_show_at": _tz.iso_z(doc.no_show_at_utc) if doc.no_show_at_utc else "",
		"no_show_by": doc.no_show_marked_by or "",
	}


def _append_history(doc, action: str, now):
	doc.append(
		"history",
		{"at_utc": now, "actor": frappe.session.user[:140], "action": action, "from_start_utc": doc.start_utc, "note": ""},
	)


@frappe.whitelist(methods=["POST"])
def set_no_show(uid: str, no_show: bool = True):
	"""Mark a past Confirmed (or Completed) booking as a no-show, or undo it. The caller needs read access to the
	booking: its host, the manager of its team, or an admin."""
	require_role()
	doc = _load_booking(uid)
	want = frappe.parse_json(no_show) if isinstance(no_show, str) else no_show
	want = bool(int(want)) if isinstance(want, (int, str)) else bool(want)
	now = utcnow()
	if bool(doc.no_show) == want:
		return _no_show_state(doc)
	if want:
		if doc.status not in ("Confirmed", "Completed"):
			invalid(frappe._("Only a confirmed meeting can be marked as a no-show."), ["status"])
		if doc.end_utc > now:
			invalid(frappe._("This meeting has not ended yet, so it cannot be marked as a no-show."), ["end"])
		doc.no_show = 1
		doc.no_show_marked_by = frappe.session.user
		doc.no_show_at_utc = now
		_append_history(doc, "no_show_marked", now)
	else:
		doc.no_show = 0
		doc.no_show_marked_by = None
		doc.no_show_at_utc = None
		_append_history(doc, "no_show_cleared", now)
	doc.flags.ignore_permissions = True  # hosts have read-only DocType rights (plan 2.4); `_load_booking` checked read
	doc.save()
	return _no_show_state(doc)

