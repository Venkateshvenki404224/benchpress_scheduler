"""The product page's "Book a demo" link: which event type it opens (Scheduler Settings `demo_event_type`), whether
visitors can book it now, and the default one the app makes by itself.

The default is made in code, once, never as a fixture: a fixture would name a person and would overwrite the admin's
choice on every migrate. `ensure_default_link` runs from three places:
- install and migrate (setup/install.py): never makes anyone bookable who was not (`may_publish`), adds no hours;
- a Scheduler Host who is new or switched on again: may make that host bookable, nobody else;
- the save that turns the product page on (Website Settings `home_page`): by an admin, who may also become a host by it;
  by anyone else it publishes no more than migrate does.

Until then the default event type is Off and waits (`demo_link_pending`). `demo_link_created` stays set for good: a
link an admin removed never comes back."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.naming import append_number_if_name_exists

from benchpress_scheduler import landing
from benchpress_scheduler.api._common import is_admin
from benchpress_scheduler.engine.availability import has_open_time
from benchpress_scheduler.engine.slots import _event_hosts, load_schedules, signed_in_users, utcnow
from benchpress_scheduler.engine.validation import known_zone
from benchpress_scheduler.integrations.base import log_error_redacted

SETTINGS = "Scheduler Settings"
EVENT = "Scheduler Event Type"
HOST = "Scheduler Host"
SCHEDULE = "Scheduler Schedule"
NOT_PEOPLE = ("Administrator", "Guest")
SLUG = "book-a-demo"
MINUTES = 30
WORKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
SAVEPOINT = "sched_demo_link"


# -- triggers -------------------------------------------------------------------------------------------


def on_host_insert(doc, method=None) -> None:
	if doc.is_demo:
		return
	ensure_default_link(host=doc.name)
	if not doc.default_schedule:
		# the caller may save this same document again, which would write the empty value back
		doc.default_schedule = frappe.db.get_value(HOST, doc.name, "default_schedule")


def on_host_update(doc, method=None) -> None:
	before = doc.get_doc_before_save()
	if before and doc.is_active and not before.is_active:
		on_host_insert(doc)


def on_website_settings_update(doc, method=None) -> None:
	before = doc.get_doc_before_save()
	if landing.is_product_route(doc.home_page) and not (before and landing.is_product_route(before.home_page)):
		ensure_default_link(actor=frappe.session.user)


def ensure_default_link(actor: str | None = None, host: str | None = None) -> None:
	"""Make the default event type once, and turn it on when the product page is on. `actor` is the person turning the
	page on, `host` the host who is new or switched on again; migrate has neither. A failure is logged and never stops
	the save or the migrate around it."""
	if frappe.flags.sched_demo_link_running or not has_settings() or not is_needed():
		return
	frappe.flags.sched_demo_link_running = True
	messages = len(frappe.local.message_log)
	frappe.db.savepoint(SAVEPOINT)
	try:
		create_or_activate(actor, host)
	except frappe.QueryDeadlockError:
		raise  # the database has already dropped the whole transaction, savepoint included
	except Exception:
		frappe.db.rollback(save_point=SAVEPOINT)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		frappe.local.message_log = frappe.local.message_log[:messages]
		frappe.local.response.pop("sched_error", None)
		log_error_redacted("Product page: the default demo link was not made")
	finally:
		frappe.flags.sched_demo_link_running = False


def has_settings() -> bool:
	"""False while the new code runs and migrate has not added the fields yet."""
	return frappe.get_meta(SETTINGS).has_field("demo_link_pending")


def is_needed(for_update: bool = False) -> bool:
	created = frappe.db.get_single_value(SETTINGS, "demo_link_created", for_update=for_update)
	return not created or bool(frappe.db.get_single_value(SETTINGS, "demo_link_pending", for_update=for_update))


def create_or_activate(actor: str | None, host: str | None) -> None:
	frappe.db.get_value("DocType", SETTINGS, "name", for_update=True)  # one at a time, until the commit
	if not is_needed(for_update=True):
		return
	event_type = frappe.db.get_single_value(SETTINGS, "demo_event_type", for_update=True)
	if frappe.db.get_single_value(SETTINGS, "demo_link_created", for_update=True):
		if (actor or host) and landing.is_on():
			activate(event_type, actor, host)
	elif event_type:
		frappe.db.set_single_value(SETTINGS, "demo_link_created", 1)
	elif owner := pick_owner(actor):
		create(owner, actor, host)


def may_publish(owner, actor: str | None, host: str | None) -> bool:
	"""An admin turned the page on, or this very host is new or switched on again. Otherwise, a page turned on by someone
	who is no admin included, only when people can book the owner already."""
	if (actor and is_admin(actor)) or (host and owner.host == host):
		return True
	return owner.has_hours and bool(frappe.db.exists(EVENT, {"owner_kind": "Host", "host": owner.host, "is_active": 1}))


# -- the default event type -----------------------------------------------------------------------------


def create(owner, actor: str | None, host: str | None) -> None:
	is_live = landing.is_on() and may_publish(owner, actor, host)
	host_doc = get_or_add_host(owner)
	if is_live and owner.gets_hours:
		add_hours(host_doc)
	event = frappe.get_doc(
		{
			"doctype": EVENT,
			"owner_kind": "Host",
			"host": host_doc.name,
			"title": _("Book a demo", lang=frappe.db.get_single_value("System Settings", "language")),
			"slug": get_free_slug(host_doc.name),
			"kind": "One-on-one",
			"duration_minutes": MINUTES,
			"location_type": "Jitsi",
			"is_secret": 1,
			"is_active": 1 if is_live else 0,
		}
	).insert(ignore_permissions=True)
	frappe.db.set_single_value(
		SETTINGS, {"demo_event_type": event.name, "demo_link_created": 1, "demo_link_pending": 0 if is_live else 1}
	)


def activate(event_type: str, actor: str | None, host: str | None) -> None:
	"""Turn the waiting event type on; when an actor does it and its host cannot take bookings, it moves to someone else
	first. A host who is new or switched on again turns on their own only."""
	event = frappe.get_doc(EVENT, event_type, for_update=True)
	if host and host != event.host:
		return
	if event.owner_kind == "Host":
		owner = get_waiting_owner(event, actor)
		if not owner or (host and owner.host != host) or not may_publish(owner, actor, host):
			return
		host_doc = get_or_add_host(owner)
		if host_doc.name != event.host:
			event.update({"host": host_doc.name, "slug": get_free_slug(host_doc.name), "schedule": None})
		if owner.gets_hours:
			add_hours(host_doc)
	elif not (actor and is_admin(actor)):
		return
	event.is_active = 1
	event.save(ignore_permissions=True)  # its on_update clears `demo_link_pending`


def get_free_slug(host: str) -> str:
	return append_number_if_name_exists(EVENT, SLUG, fieldname="slug", filters={"host": host})


def add_hours(host) -> None:
	hours = [{"weekday": day, "start_time": "09:00:00", "end_time": "17:00:00"} for day in WORKDAYS]
	frappe.get_doc(
		{
			"doctype": SCHEDULE,
			"host": host.name,
			"title": _("Working hours"),
			"timezone": host.timezone,
			"hours": hours,
		}
	).insert(ignore_permissions=True)


def clear_pending(event_type: str) -> None:
	"""Someone switched the waiting event type on or off: it is theirs now."""
	if is_chosen(event_type) and frappe.db.get_single_value(SETTINGS, "demo_link_pending"):
		frappe.db.set_single_value(SETTINGS, "demo_link_pending", 0)


def clear_choice(event_type: str) -> None:
	"""The event type is being deleted: the page has no link, and none is made again."""
	if is_chosen(event_type):
		frappe.db.set_single_value(SETTINGS, {"demo_event_type": "", "demo_link_pending": 0})


def is_chosen(event_type: str) -> bool:
	return has_settings() and frappe.db.get_single_value(SETTINGS, "demo_event_type") == event_type


# -- who takes the bookings -----------------------------------------------------------------------------


def pick_owner(actor: str | None = None):
	"""Who takes the demo bookings, or None: the oldest active host, one with hours first, then one who gets hours; and
	without any host, only when `actor` is an admin, the actor, or for Administrator the oldest System Manager who has no
	host profile. Never Administrator, a demo host or a host who was switched off."""
	hosts = get_owners({"is_active": 1, "is_demo": 0, "user": ("not in", NOT_PEOPLE)})
	if hosts:
		return next((host for host in hosts if host.has_hours), None) or next((host for host in hosts if host.gets_hours), hosts[0])
	user = get_person_to_enrol(actor) if actor and is_admin(actor) else None
	if not user:
		return None
	from benchpress_scheduler.invites import get_display_name

	return frappe._dict(host=None, user=user.name, display_name=get_display_name(user), has_hours=False, gets_hours=True)


def get_owners(filters: dict, schedule: str | None = None) -> list:
	"""The hosts who can take bookings, oldest first. `has_hours`: on `schedule` or their default one. `gets_hours`:
	they have no schedule at all, so turning the page on adds one. A schedule someone made is never changed."""
	hosts = frappe.get_all(
		HOST, filters=filters, fields=["name", "user", "display_name", "default_schedule"], order_by="creation asc, name asc"
	)
	enabled = signed_in_users([host.user for host in hosts])
	hosts = [host for host in hosts if host.user in enabled]
	if not hosts:
		return []
	open_schedules = get_open_schedules([schedule or host.default_schedule for host in hosts])
	have_schedule = set(frappe.get_all(SCHEDULE, filters={"host": ("in", [host.name for host in hosts])}, pluck="host"))
	return [
		frappe._dict(
			host=host.name,
			user=host.user,
			display_name=host.display_name,
			has_hours=(schedule or host.default_schedule) in open_schedules,
			gets_hours=host.name not in have_schedule,
		)
		for host in hosts
	]


def get_waiting_owner(event, actor: str | None = None):
	"""Who the waiting event type books when it is turned on: its own host, or the next one when its host has left or
	has a schedule without hours and someone else can take bookings."""
	own = next(iter(get_owners({"name": event.host, "is_active": 1}, event.schedule)), None)
	if own and (own.has_hours or own.gets_hours):
		return own
	other = pick_owner(actor)
	return other if other and (not own or other.has_hours or other.gets_hours) else own


def get_open_schedules(names) -> set[str]:
	"""The schedules that still have time to book, by the slot engine's own reading of hours and overrides."""
	now = utcnow()
	schedules = load_schedules([name for name in names if name])
	return {name for name, schedule in schedules.items() if schedule and has_open_time(schedule, now)}


def get_person_to_enrol(actor: str):
	candidates = {actor}
	if actor == "Administrator":  # a shared account that cannot take bookings itself
		candidates = set(frappe.get_all("Has Role", filters={"parenttype": "User", "role": "System Manager"}, pluck="parent"))
	hosts = set(frappe.get_all(HOST, filters={"user": ("in", list(candidates))}, pluck="user"))
	users = frappe.get_all(
		"User",
		filters=[["name", "in", list(candidates - hosts) or [""]], ["name", "not in", NOT_PEOPLE], ["enabled", "=", 1]],
		fields=["name", "full_name"],
		order_by="creation asc, name asc",
		limit=1,
	)
	return users[0] if users else None


def get_or_add_host(owner):
	if owner.host:
		return frappe.get_doc(HOST, owner.host)
	from benchpress_scheduler.invites import add_host_with_role

	user = frappe.get_doc("User", owner.user)
	zones = (user.time_zone, frappe.db.get_single_value("System Settings", "time_zone"))
	host = add_host_with_role(user, next((zone for zone in zones if known_zone(zone)), None))
	frappe.msgprint(
		_("{0} now takes demo bookings. Their name, photo and free times are public.").format(host.display_name), alert=True
	)
	return host


# -- what the page shows --------------------------------------------------------------------------------


def resolve():
	"""{state, path, embed_path} of the chosen event type. Visitors get the link only when `state` is "working"; "none",
	"off", "owner_off" and "no_hours" say why it is hidden."""
	event = get_chosen_event()
	if not event:
		return frappe._dict(state="none", path="", embed_path="")
	return frappe._dict(
		state=get_state(event) if event.is_active else "off",
		path=f"/book/{event.route_key}",
		embed_path=f"/book/e/{event.route_key}",
	)


def get_chosen_event():
	name = frappe.get_cached_doc(SETTINGS).get("demo_event_type")
	return frappe.get_cached_doc(EVENT, name) if name and frappe.db.exists(EVENT, name) else None


def get_state(event) -> str:
	"""What visitors can do once the event type is on. Hours by the hosts the slot engine needs: every fixed host, and
	one rotating host if there are any."""
	roles = _event_hosts(event)
	names = {host for host, _role in roles} | ({event.host} if event.owner_kind == "Host" else set())
	hosts = frappe.get_all(
		HOST, filters={"name": ("in", list(names) or [""]), "is_active": 1}, fields=["name", "user", "default_schedule"]
	)
	enabled = signed_in_users([host.user for host in hosts])
	schedules = {host.name: event.schedule or host.default_schedule for host in hosts if host.user in enabled}
	if event.owner_kind == "Team":
		is_owner_on = bool(event.team and frappe.db.get_value("Scheduler Team", event.team, "is_active"))
	else:
		is_owner_on = event.host in schedules
	if not is_owner_on:
		return "owner_off"
	open_schedules = get_open_schedules(schedules.values())
	fixed = [schedules.get(host) in open_schedules for host, role in roles if role == "fixed"]
	rotating = [schedules.get(host) in open_schedules for host, role in roles if role == "rotating"]
	return "working" if roles and all(fixed) and (not rotating or any(rotating)) else "no_hours"


def get_owner_name(event) -> str:
	if event.owner_kind == "Team":
		return frappe.db.get_value("Scheduler Team", event.team, "title") or ""
	return frappe.db.get_value(HOST, event.host, "display_name") or ""


def status() -> dict:
	"""`admin.get_landing_link_status`: `resolve` for the admin, with names and two more states. "missing": no default was
	made yet. "pending": the default waits, for the page to be turned on or, while the page is on, for an admin to turn
	the event type on. `next_owner` is who that makes bookable; a waiting team event type is described by its own state."""
	page_on = landing.is_on()
	settings = frappe.get_cached_doc(SETTINGS)
	event = get_chosen_event()
	link = resolve()
	name = get_owner_name(event) if event else ""
	owner = None
	if not event and not settings.demo_link_created:
		link.state = "missing"
		owner = None if page_on else pick_owner(frappe.session.user)
	elif event and settings.demo_link_pending:
		state = get_state(event)
		if page_on and state != "owner_off":
			link.state = "pending"
			owner = frappe._dict(display_name=name, has_hours=state == "working", gets_hours=False)
		elif page_on or event.owner_kind == "Team":
			link.state = state
		else:
			link.state = "pending"
			owner = get_waiting_owner(event, frappe.session.user)
	return {
		"page_on": page_on,
		"state": link.state,
		"title": event.title if event else "",
		"owner": name,
		"path": link.path,
		"next_owner": owner and {key: owner[key] for key in ("display_name", "has_hours", "gets_hours")},
	}
