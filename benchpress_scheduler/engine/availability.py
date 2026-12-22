"""Weekly hours and date overrides to bookable windows (plan §2.6, R-AVL-01..04, R-AVL-10).

Pure functions over plain data, so the DST tests need no database.

Schedule data (`ScheduleData`): {"timezone": "Europe/Berlin",
  "hours": [("Monday", time, time), ...],
  "overrides": [(date_from, date_to, is_unavailable, time|None, time|None), ...]}
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from benchpress_scheduler.engine import tz as _tz

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
END_OF_DAY = time(23, 59, 0)  # an end at 23:59 or later means midnight (the field cannot hold 24:00)


def _has(value) -> bool:
	"""A Time value is present (timedelta(0), midnight read from the database, is falsy but valid)."""
	return value is not None and value != ""


def schedule_data(doc) -> dict:
	"""Plain data from a Scheduler Schedule document or dict."""
	get = doc.get
	hours = [
		(r.get("weekday"), _tz.to_time(r.get("start_time")), _tz.to_time(r.get("end_time")))
		for r in (get("hours") or [])
		if r.get("weekday") and _has(r.get("start_time")) and _has(r.get("end_time"))
	]
	overrides = []
	for r in get("overrides") or []:
		if not r.get("date_from"):
			continue
		d0 = _tz.to_date(r.get("date_from"))
		d1 = _tz.to_date(r.get("date_to") or r.get("date_from"))
		unavailable = bool(r.get("is_unavailable"))
		t0 = _tz.to_time(r.get("start_time")) if _has(r.get("start_time")) else None
		t1 = _tz.to_time(r.get("end_time")) if _has(r.get("end_time")) else None
		overrides.append((d0, max(d0, d1), unavailable, t0, t1))
	return {"timezone": get("timezone") or "UTC", "hours": hours, "overrides": overrides}


def local_intervals(sched: dict, day: date) -> list[tuple[time, time]]:
	"""The local availability of one date, sorted: overrides first, else the weekly hours.

	A 'closed' override removes the whole date. Available override rows replace the weekly hours.
	"""
	rows = [o for o in sched.get("overrides", ()) if o[0] <= day <= o[1]]
	if rows:
		if any(o[2] for o in rows):
			return []
		spans = [(o[3], o[4]) for o in rows if o[3] is not None and o[4] is not None and o[3] < o[4]]
		return _merge(spans)
	name = WEEKDAYS[day.weekday()]
	spans = [(a, b) for (w, a, b) in sched.get("hours", ()) if w == name and a < b]
	return _merge(spans)


def has_open_time(sched: dict, now: datetime) -> bool:
	"""Whether the schedule can still give a time after `now` (naive UTC): weekly hours, or an available override that
	has not passed and is not closed by another row."""
	if any(start < end for _weekday, start, end in sched.get("hours", ())):
		return True
	local_now = _tz.utc_to_local(now, _tz.zone(sched.get("timezone"))).replace(tzinfo=None)
	today = local_now.date()
	for first, last, unavailable, _start, _end in sched.get("overrides", ()):
		if unavailable:
			continue
		day = max(first, today)
		while day <= last:
			if any(_end_wall(day, end) > local_now for _start, end in local_intervals(sched, day)):
				return True
			day += timedelta(days=1)
	return False


def _merge(spans):
	spans = sorted(spans)
	out: list[list[time]] = []
	for a, b in spans:
		if out and a <= out[-1][1]:
			out[-1][1] = max(out[-1][1], b)
		else:
			out.append([a, b])
	return [(a, b) for a, b in out]


def _end_wall(day: date, end: time) -> datetime:
	if end >= END_OF_DAY:
		return datetime.combine(day + timedelta(days=1), time(0, 0))
	return datetime.combine(day, end)


def day_starts(
	sched: dict,
	day: date,
	duration: timedelta,
	step: timedelta,
	tz: ZoneInfo | None = None,
) -> list[tuple[datetime, datetime]]:
	"""Possible meeting (start, end) pairs of one local date as naive UTC.

	Candidates step through the wall clock from each window's start. A wall time that does not exist
	(spring forward) is skipped; an ambiguous one (fall back) takes its first occurrence. The meeting
	has its real length, so it may span the clock change, but it must end inside the window.
	"""
	tz = tz or _tz.zone(sched.get("timezone"))
	out: list[tuple[datetime, datetime]] = []
	for a, b in local_intervals(sched, day):
		wall = datetime.combine(day, a)
		wall_end = _end_wall(day, b)
		window_end = _tz.local_to_utc_lenient(wall_end, tz)
		while wall < wall_end:
			start = _tz.local_to_utc(wall, tz)
			if start is not None:
				end = start + duration
				if end <= window_end:
					out.append((start, end))
			wall += step
	return out


def window_starts(
	sched: dict,
	first_day: date,
	last_day: date,
	duration: timedelta,
	step: timedelta,
) -> list[tuple[datetime, datetime]]:
	"""day_starts over an inclusive range of local dates, in start order, without duplicates."""
	tz = _tz.zone(sched.get("timezone"))
	seen: dict[datetime, datetime] = {}
	day = first_day
	while day <= last_day:
		for start, end in day_starts(sched, day, duration, step, tz):
			seen.setdefault(start, end)
		day += timedelta(days=1)
	return sorted(seen.items())
