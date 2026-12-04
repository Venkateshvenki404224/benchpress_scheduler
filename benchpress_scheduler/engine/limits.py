"""Minimum notice, booking window, daily and weekly limits (plan §2.6, R-AVL-05..08).

Pure helpers. "Day" and "week" are local to the host's schedule zone; the week starts on
`Scheduler Settings.week_start`. Limits count Pending and Confirmed bookings of this event type for
that host; the seats of one group session count once.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from benchpress_scheduler.engine import tz as _tz

ACTIVE = ("Pending", "Confirmed")


def earliest_start(now: datetime, min_notice_minutes: int) -> datetime:
	"""First instant a meeting may start: now plus the notice."""
	return now + timedelta(minutes=max(int(min_notice_minutes or 0), 0))


def window_last_date(now: datetime, tz: ZoneInfo, window_days: int) -> date:
	"""Last local date that may be booked. Today is day 1, so a 14-day window ends on day 14 and
	day 15 is closed."""
	days = max(int(window_days or 0), 1)
	return _tz.local_date(now, tz) + timedelta(days=days - 1)


def week_start_of(day: date, week_start: str = "Monday") -> date:
	first = 6 if (week_start or "").lower().startswith("sun") else 0
	return day - timedelta(days=(day.weekday() - first) % 7)


class LimitCounter:
	"""Counts of one host's active bookings of one event type per local day and week."""

	def __init__(self, tz: ZoneInfo, week_start: str = "Monday"):
		self.tz = tz
		self.week_start = week_start
		self._sessions: dict[date, set] = defaultdict(set)
		self._weeks: dict[date, set] = defaultdict(set)

	def add(self, start_utc: datetime, session_key=None):
		"""Register one booking. Seats of one group session share a key and count once."""
		day = _tz.local_date(start_utc, self.tz)
		key = session_key or ("t", start_utc)
		self._sessions[day].add(key)
		self._weeks[week_start_of(day, self.week_start)].add(key)

	def day_count(self, day: date) -> int:
		return len(self._sessions.get(day, ()))

	def week_count(self, day: date) -> int:
		return len(self._weeks.get(week_start_of(day, self.week_start), ()))

	def allows(self, day: date, max_per_day: int, max_per_week: int, joins_existing=None) -> bool:
		"""May one more meeting start on this local day? A new seat in an already counted group
		session (`joins_existing` = its key) never raises the count."""
		if joins_existing is not None and joins_existing in self._sessions.get(day, ()):
			return True
		if max_per_day and self.day_count(day) >= max_per_day:
			return False
		if max_per_week and self.week_count(day) >= max_per_week:
			return False
		return True
