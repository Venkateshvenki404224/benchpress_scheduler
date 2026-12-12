"""T-37: test factory. One call builds a small, fake world for permission and flow tests.

    world = factory.build_world()          # commits, so a second DB connection can see it
    ...                                    # world.host_a, world.event_a, world.booking_a ...
    factory.cleanup()                      # removes everything the factory made

Everything is invented (Demo, example.com) and carries the marker `t37`: users `t37.*@example.com`,
slugs `t37-*`, invitee emails `t37.*@example.com`. `cleanup()` removes by marker, so it also clears
what an aborted earlier run left behind. `leftovers()` counts what is still there (a test asserts 0).

The booking is made through the real engine (`engine.booking.create`), so tokens, history, lock_key,
reminders and the outbox plan are the real ones. `frappe.enqueue` is the caller's business: the
engine only enqueues after commit, and `build_world` patches it so no worker runs.

Personas (who is who):
    host_a    owner of event_a, schedule_a, booking_a; plain member of the team
    host_b    another host, no relation to host_a, outside the team
    manager   host who manages the team
    admin     Scheduler Admin (no Host record)
    sysmgr    System Manager (no Host record)
    nobody    signed-in user with no role at all
"""

import time
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest import mock

import frappe

PREFIX = "t37"
DOMAIN = "example.com"
EMAILS = {
	"host_a": f"{PREFIX}.host.a@{DOMAIN}",
	"host_b": f"{PREFIX}.host.b@{DOMAIN}",
	"manager": f"{PREFIX}.manager@{DOMAIN}",
	"admin": f"{PREFIX}.admin@{DOMAIN}",
	"sysmgr": f"{PREFIX}.sysmgr@{DOMAIN}",
	"nobody": f"{PREFIX}.nobody@{DOMAIN}",
}
ROLES = {
	"host_a": ["Scheduler Host"],
	"host_b": ["Scheduler Host"],
	"manager": ["Scheduler Host"],
	"admin": ["Scheduler Admin"],
	"sysmgr": ["System Manager"],
	"nobody": [],
}
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_n = [0]
_NONE = "t37-no-such-name"  # an empty IN list must not become ("in", [""]): that matches every row with an empty link


def _uniq() -> str:
	_n[0] += 1
	return f"{_n[0]:03d}"


# ---------------------------------------------------------------------------------------------- makers
def make_user(email: str, roles: list[str]) -> str:
	if frappe.db.exists("User", email):
		frappe.delete_doc("User", email, force=True, ignore_permissions=True)
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": "T37",
			"send_welcome_email": 0,
			"enabled": 1,
			"roles": [{"role": r} for r in roles],
		}
	)
	user.flags.ignore_permissions = True
	user.insert()
	return email


def make_host(user: str, slug: str, zone: str = "Europe/Berlin"):
	return frappe.get_doc(
		{"doctype": "Scheduler Host", "user": user, "slug": slug, "display_name": f"Demo {slug}", "timezone": zone}
	).insert(ignore_permissions=True)


def make_schedule(host: str, zone: str = "Europe/Berlin", title: str = "Working hours"):
	"""Every weekday of the week 09:00 to 17:00 in `zone`: a slot exists on any date."""
	hours = [{"weekday": d, "start_time": "09:00:00", "end_time": "17:00:00"} for d in WEEKDAYS]
	return frappe.get_doc(
		{"doctype": "Scheduler Schedule", "host": host, "title": title, "timezone": zone, "hours": hours}
	).insert(ignore_permissions=True)


def make_team(title: str, slug: str, members: list[tuple[str, bool]]):
	"""`members` = [(host name, is_manager), ...]"""
	return frappe.get_doc(
		{
			"doctype": "Scheduler Team",
			"title": title,
			"slug": slug,
			"members": [{"host": h, "is_manager": 1 if m else 0} for h, m in members],
		}
	).insert(ignore_permissions=True)


def make_event(host: str | None = None, team: str | None = None, kind: str = "One-on-one", **kw):
	i = _uniq()
	data = {
		"doctype": "Scheduler Event Type",
		"owner_kind": "Team" if team else "Host",
		"title": f"Demo {kind} {i}",
		"slug": f"{PREFIX}-{kind.lower().replace(' ', '-')}-{i}",
		"kind": kind,
		"duration_minutes": 30,
		"min_notice_minutes": 0,
		"window_days": 60,
		**({"team": team} if team else {"host": host}),
		**kw,
	}
	if kind == "Group":
		data.setdefault("seats", 3)
	return frappe.get_doc(data).insert(ignore_permissions=True)


def future_slot(days: int = 9, hour_utc: int = 10) -> datetime:
	"""A naive-UTC start `days` out at `hour_utc`:00 (inside 09:00 to 17:00 Berlin, on the 30 min grid)."""
	d = (datetime.utcnow() + timedelta(days=days)).replace(hour=hour_utc, minute=0, second=0, microsecond=0)
	return d


def book(event: str, start: datetime, i: int = 1, **kw):
	"""A booking through the real engine. Returns engine.booking.BookingResult (.booking, .manage_token)."""
	from benchpress_scheduler.engine import booking as eng

	args = {
		"name": f"Demo Invitee {i}",
		"email": f"{PREFIX}.invitee{i}@{DOMAIN}",
		"tz": "Europe/Berlin",
		"answers": {},
		"consent": True,
		"idempotency_key": f"{PREFIX}-key-{i:04d}-{frappe.generate_hash(length=8)}",
	}
	args.update(kw)
	return eng.create(event, start, **args)


# ---------------------------------------------------------------------------------------------- world
def build_world() -> SimpleNamespace:
	"""Create users, three hosts, a team and one event type of each kind, then book one slot.

	Commits. Call `cleanup()` when done."""
	frappe.set_user("Administrator")
	cleanup()
	w = SimpleNamespace(emails=dict(EMAILS), manage_tokens={})
	for key, email in EMAILS.items():
		make_user(email, ROLES[key])

	w.host_a = make_host(EMAILS["host_a"], f"{PREFIX}-host-a")
	w.host_b = make_host(EMAILS["host_b"], f"{PREFIX}-host-b", "Asia/Kolkata")
	w.host_m = make_host(EMAILS["manager"], f"{PREFIX}-manager", "America/New_York")
	w.schedule_a = make_schedule(w.host_a.name)
	w.schedule_b = make_schedule(w.host_b.name, "Asia/Kolkata")
	w.schedule_m = make_schedule(w.host_m.name, "America/New_York")

	w.team = make_team(
		f"Demo Team {_uniq()}",
		f"{PREFIX}-team",
		[(w.host_m.name, True), (w.host_a.name, False)],
	)
	# one event type of each kind
	w.event_a = make_event(host=w.host_a.name)  # One-on-one, host A
	w.event_b = make_event(host=w.host_b.name)  # One-on-one, host B
	w.event_group = make_event(host=w.host_a.name, kind="Group", seats=3)
	w.event_collective = make_event(
		team=w.team.name,
		kind="Collective",
		hosts=[{"host": w.host_m.name, "role": "Fixed"}, {"host": w.host_a.name, "role": "Fixed"}],
	)
	w.event_rr = make_event(
		team=w.team.name,
		kind="Round robin",
		hosts=[{"host": w.host_m.name, "role": "Rotating"}, {"host": w.host_a.name, "role": "Rotating"}],
	)
	frappe.db.commit()  # nosemgrep: a second connection and the session switches must see the fixtures

	w.start = future_slot()
	with mock.patch.object(frappe, "enqueue", lambda *a, **k: None):
		res_a = book(w.event_a.name, w.start, 1)
		res_b = book(w.event_b.name, w.start, 2)
		res_team = book(w.event_rr.name, w.start + timedelta(hours=1), 3)
	w.booking_a, w.booking_b, w.booking_team = res_a.booking, res_b.booking, res_team.booking
	w.manage_tokens = {"a": res_a.manage_token, "b": res_b.manage_token, "team": res_team.manage_token}
	# The round-robin booking is assigned to one of the two team hosts: remember which.
	w.team_booking_host = frappe.get_all("Scheduler Booking Host", filters={"parent": w.booking_team.name}, pluck="host")[0]
	frappe.db.commit()  # nosemgrep
	return w


# ---------------------------------------------------------------------------------------------- cleanup
def _names(doctype: str, filters) -> list[str]:
	return frappe.get_all(doctype, filters=filters, pluck="name", ignore_permissions=True)


def _hosts() -> list[str]:
	return _names("Scheduler Host", {"slug": ("like", f"{PREFIX}-%")})


def _teams() -> list[str]:
	return _names("Scheduler Team", {"slug": ("like", f"{PREFIX}-%")})


def _events() -> list[str]:
	hosts, teams = _hosts(), _teams()
	names = set()
	# ("in", [""]) would match every event type whose team is empty, i.e. the demo data (T-17 fix)
	if hosts:
		names |= set(_names("Scheduler Event Type", {"host": ("in", hosts)}))
	if teams:
		names |= set(_names("Scheduler Event Type", {"team": ("in", teams)}))
	names |= set(_names("Scheduler Event Type", {"slug": ("like", f"{PREFIX}-%")}))
	return sorted(names)


def _bookings() -> list[str]:
	events = _events() or [_NONE]
	names = set(_names("Scheduler Booking", {"event_type": ("in", events)}))
	names |= set(_names("Scheduler Booking", {"invitee_email": ("like", f"{PREFIX}.%")}))
	names |= set(
		frappe.get_all("Scheduler Booking Host", filters={"host": ("in", _hosts() or [_NONE])}, pluck="parent")
	)
	return sorted(names)


def _users() -> list[str]:
	return _names("User", {"email": ("like", f"{PREFIX}.%@{DOMAIN}")})


def cleanup() -> None:
	"""Remove everything the factory (or an aborted earlier run) made. Commits."""
	frappe.set_user("Administrator")
	frappe.db.rollback()
	hosts, teams, events, bookings = _hosts(), _teams(), _events(), _bookings()
	users = _users()

	def kill(doctype, names):
		for n in names:
			if frappe.db.exists(doctype, n):
				frappe.delete_doc(doctype, n, force=True, ignore_permissions=True, delete_permanently=True)

	job_filters = [{"booking": ("in", bookings or [_NONE])}, {"host": ("in", hosts or [_NONE])}]
	for flt in job_filters:
		kill("Scheduler Job", _names("Scheduler Job", flt))
	kill("Scheduler Connection", _names("Scheduler Connection", {"user": ("in", users or [_NONE])}))
	kill("Scheduler Booking", bookings)
	kill("Scheduler Event Type", events)
	kill("Scheduler Team", teams)
	for h in hosts:
		frappe.db.set_value("Scheduler Host", h, "default_schedule", None)
	kill("Scheduler Schedule", _names("Scheduler Schedule", {"host": ("in", hosts or [_NONE])}))
	kill("Scheduler Host", hosts)
	kill("User", users)
	frappe.db.commit()  # nosemgrep


def purge_mail(prefix: str) -> int:
	"""Delete the Email Queue rows a test made for invitees `<prefix>*@example.com`. Commits. Tests that book
	through the engine queue real mail rows (the jobs run), and the rows would outlive the bookings."""
	names = set(frappe.get_all("Email Queue Recipient", filters={"recipient": ("like", f"{prefix}%@{DOMAIN}")}, pluck="parent"))
	for n in names:
		if frappe.db.exists("Email Queue", n):
			frappe.delete_doc("Email Queue", n, force=True, ignore_permissions=True, delete_permanently=True)
	frappe.db.commit()  # nosemgrep
	return len(names)


def leftovers() -> dict[str, int]:
	"""Rows of the factory still in the database (all zero after `cleanup()`)."""
	hosts = _hosts()
	return {
		"users": len(_users()),
		"hosts": len(hosts),
		"teams": len(_teams()),
		"event_types": len(_events()),
		"schedules": len(_names("Scheduler Schedule", {"host": ("in", hosts or [_NONE])})),
		"bookings": len(_bookings()),
		"jobs": len(_names("Scheduler Job", {"host": ("in", hosts or [_NONE])})),
	}


def retry_on_deadlock(fn, tries=20):
	"""Run a cleanup again from a fresh transaction when it collides with a background worker updating the same
	job rows (a deadlock, or "record has changed" under the snapshot isolation MariaDB 11.8 uses by default), or when
	``delete_doc``'s no-wait row lock finds the worker holding that row for a moment (QueryTimeoutError)."""
	for i in range(tries):
		try:
			return fn()
		except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
			frappe.db.rollback()
			if i == tries - 1:
				raise
			time.sleep(min(0.5 * (i + 1), 2))  # a slow CI worker can hold a job row for several seconds
