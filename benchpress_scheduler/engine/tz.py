"""Time-zone helpers for the slot engine (plan §2.6, R-AVL-10).

Rules: the database holds naive UTC. A local wall-clock time becomes UTC with `fold=0`; a local time
that does not exist (spring forward) is reported as such, an ambiguous one (fall back) takes its first
occurrence. Nothing here ever adds 24 hours in UTC to move to the next local day.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

_UTC = UTC

# Old IANA names that browsers (Chrome reports Asia/Calcutta) and some systems still use, with the current name.
# Every name we store or show goes through canonical(), so one place says Asia/Kolkata. Same list as
# frontend/src/lib/zones.ts.
LEGACY_ZONES = {
	"Asia/Calcutta": "Asia/Kolkata",
	"Asia/Saigon": "Asia/Ho_Chi_Minh",
	"Asia/Rangoon": "Asia/Yangon",
	"Asia/Katmandu": "Asia/Kathmandu",
	"Asia/Dacca": "Asia/Dhaka",
	"Asia/Thimbu": "Asia/Thimphu",
	"Asia/Ulan_Bator": "Asia/Ulaanbaatar",
	"Asia/Macao": "Asia/Macau",
	"Europe/Kiev": "Europe/Kyiv",
	"Atlantic/Faeroe": "Atlantic/Faroe",
	"Africa/Asmera": "Africa/Asmara",
	"America/Buenos_Aires": "America/Argentina/Buenos_Aires",
	"America/Godthab": "America/Nuuk",
	"Pacific/Ponape": "Pacific/Pohnpei",
	"Pacific/Truk": "Pacific/Chuuk",
}


def canonical(name):
	"""The current IANA name for an old alias (Asia/Calcutta -> Asia/Kolkata); any other value unchanged."""
	if not isinstance(name, str):
		return name
	new = LEGACY_ZONES.get(name.strip())
	if not new:
		return name
	try:
		ZoneInfo(new)
	except Exception:  # an old tz database without the new name: keep the alias, it still works
		return name
	return new


@lru_cache(maxsize=256)
def zone(name: str | None) -> ZoneInfo:
	"""ZoneInfo for an IANA name; an empty or unknown name falls back to UTC (never raises)."""
	if not name:
		return ZoneInfo("UTC")
	try:
		return ZoneInfo(name)
	except Exception:  # unknown key, bad characters
		return ZoneInfo("UTC")


def naive_utc(value: datetime) -> datetime:
	"""Any datetime to naive UTC (aware values are converted, naive ones are taken as UTC)."""
	if value.tzinfo is not None:
		value = value.astimezone(_UTC).replace(tzinfo=None)
	return value


def to_dt(value) -> datetime:
	"""A datetime, or a database/ISO string (with or without a trailing Z), to naive UTC."""
	if isinstance(value, datetime):
		return naive_utc(value)
	text = str(value).strip().replace("T", " ")
	if text.endswith("Z"):
		text = text[:-1]
	return naive_utc(datetime.fromisoformat(text))


def to_time(value) -> time:
	"""A time, a timedelta (what Frappe returns for Time fields) or 'HH:MM[:SS]' to a time."""
	if isinstance(value, time):
		return value
	if isinstance(value, timedelta):
		secs = int(value.total_seconds())
		return time(min(secs // 3600, 23), (secs % 3600) // 60, secs % 60)
	parts = [int(p) for p in str(value).split(".")[0].split(":")]
	parts += [0] * (3 - len(parts))
	return time(*parts[:3])


def to_date(value) -> date:
	if isinstance(value, datetime):
		return value.date()
	if isinstance(value, date):
		return value
	return date.fromisoformat(str(value)[:10])


def iso_z(value: datetime) -> str:
	"""Naive UTC datetime to '2027-03-28T09:30:00Z'."""
	return naive_utc(value).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_to_utc(local: datetime, tz: ZoneInfo) -> datetime | None:
	"""Naive wall-clock time in `tz` to naive UTC, or None when that time does not exist.

	Ambiguous times (fall back) resolve to the first occurrence (fold=0).
	"""
	aware = local.replace(tzinfo=tz, fold=0)
	utc = aware.astimezone(_UTC)
	if utc.astimezone(tz).replace(tzinfo=None) != local:
		return None
	return utc.replace(tzinfo=None)


def local_to_utc_lenient(local: datetime, tz: ZoneInfo) -> datetime:
	"""Like local_to_utc, but a non-existent time maps to the first instant after the gap.

	Used for the ends of an availability window, never for a bookable start.
	"""
	return local.replace(tzinfo=tz, fold=0).astimezone(_UTC).replace(tzinfo=None)


def utc_to_local(value: datetime, tz: ZoneInfo) -> datetime:
	"""Naive UTC to an aware local datetime."""
	return naive_utc(value).replace(tzinfo=_UTC).astimezone(tz)


def local_date(value: datetime, tz: ZoneInfo) -> date:
	return utc_to_local(value, tz).date()


def day_bounds_utc(day: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
	"""[start, end) of a local calendar day as naive UTC (23 or 25 hours on a DST day)."""
	start = local_to_utc_lenient(datetime.combine(day, time(0, 0)), tz)
	end = local_to_utc_lenient(datetime.combine(day + timedelta(days=1), time(0, 0)), tz)
	return start, end
