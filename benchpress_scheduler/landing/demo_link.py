"""The product page's "Book a demo" link: which event type it opens (Scheduler Settings `demo_event_type`), whether
visitors can book it now, and the default one the app makes by itself.

The default is made in code, once, never as a fixture: a fixture would name a person and would overwrite the admin's
choice on every migrate. `ensure_default_link` runs from three places:
- install and migrate (setup/install.py) and a new Scheduler Host: only for a host who exists;
- the save that turns the product page on (Website Settings `home_page`): it may also make a person a host.

While the page is off the default event type is Off and waits (`demo_link_pending`), so nobody becomes bookable before
someone turns the page on. `demo_link_created` stays set for good: a link an admin removed never comes back."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.naming import append_number_if_name_exists

from benchpress_scheduler import landing
from benchpress_scheduler.engine.slots import signed_in_users
from benchpress_scheduler.engine.validation import known_zone
from benchpress_scheduler.integrations.base import log_error_redacted

SETTINGS = "Scheduler Settings"
EVENT = "Scheduler Event Type"
HOST = "Scheduler Host"
NOT_PEOPLE = ("Administrator", "Guest")
SLUG = "book-a-demo"
MINUTES = 30
WORKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
SAVEPOINT = "sched_demo_link"


# -- triggers -------------------------------------------------------------------------------------------


def on_host_insert(doc, method=None) -> None:
	if doc.is_demo:
		return
	ensure_default_link()
	if not doc.default_schedule:
		# the caller may save this same document again, which would write the empty value back
		doc.default_schedule = frappe.db.get_value(HOST, doc.name, "default_schedule")


def on_website_settings_update(doc, method=None) -> None:
	before = doc.get_doc_before_save()
	if landing.is_product_route(doc.home_page) and not (before and landing.is_product_route(before.home_page)):
		ensure_default_link(actor=frappe.session.user)


def ensure_default_link(actor: str | None = None) -> None:
	"""Make the default event type once, and turn it on when the product page is on. With `actor` (the person turning
	the page on) someone who is not a host yet may be made one. A failure is logged and never stops the save or the
	migrate around it."""
	if frappe.flags.sched_demo_link_running or not is_needed():
		return
	frappe.flags.sched_demo_link_running = True
	messages = len(frappe.local.message_log)
	frappe.db.savepoint(SAVEPOINT)
	try:
		create_or_activate(actor)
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


def is_needed(for_update: bool = False) -> bool:
	created = frappe.db.get_single_value(SETTINGS, "demo_link_created", for_update=for_update)
	return not created or bool(frappe.db.get_single_value(SETTINGS, "demo_link_pending", for_update=for_update))


def create_or_activate(actor: str | None) -> None:
	frappe.db.get_value("DocType", SETTINGS, "name", for_update=True)  # one at a time, until the commit
	if not is_needed(for_update=True):
		return
	event_type = frappe.db.get_single_value(SETTINGS, "demo_event_type", for_update=True)
	if frappe.db.get_single_value(SETTINGS, "demo_link_created", for_update=True):
		if landing.is_on():
			activate(event_type, actor)
	elif event_type:
		frappe.db.set_single_value(SETTINGS, "demo_link_created", 1)
	elif owner := pick_owner(actor):
		create(owner)


# -- the default event type -----------------------------------------------------------------------------


def create(owner) -> None:
	page_on = landing.is_on()
	host = get_or_add_host(owner)
	if page_on:
		add_hours_if_none(host)
	event = frappe.get_doc(
		{
			"doctype": EVENT,
			"owner_kind": "Host",
			"host": host.name,
			"title": _("Book a demo", lang=frappe.db.get_single_value("System Settings", "language")),
			"slug": get_free_slug(host.name),
			"kind": "One-on-one",
			"duration_minutes": MINUTES,
			"location_type": "Jitsi",
			"is_secret": 1,
			"is_active": 1 if page_on else 0,
		}
	).insert(ignore_permissions=True)
	frappe.db.set_single_value(
		SETTINGS, {"demo_event_type": event.name, "demo_link_created": 1, "demo_link_pending": 0 if page_on else 1}
	)


def activate(event_type: str, actor: str | None) -> None:
	"""Turn the waiting event type on; it moves to someone else first when its host has left."""
	event = frappe.get_doc(EVENT, event_type, for_update=True)
	if event.owner_kind == "Host":
		if get_available_host(event.host):
			host = frappe.get_doc(HOST, event.host)
		else:
			owner = pick_owner(actor)
			if not owner:
				return
			host = get_or_add_host(owner)
			event.update({"host": host.name, "slug": get_free_slug(host.name), "schedule": None})
		add_hours_if_none(host)
	event.is_active = 1
	event.save(ignore_permissions=True)  # its on_update clears `demo_link_pending`


def get_free_slug(host: str) -> str:
	return append_number_if_name_exists(EVENT, SLUG, fieldname="slug", filters={"host": host})


def add_hours_if_none(host) -> None:
	if host.default_schedule:
		return
	hours = [{"weekday": day, "start_time": "09:00:00", "end_time": "17:00:00"} for day in WORKDAYS]
	frappe.get_doc(
		{
			"doctype": "Scheduler Schedule",
			"host": host.name,
			"title": _("Working hours"),
			"timezone": host.timezone,
			"hours": hours,
		}
	).insert(ignore_permissions=True)


def clear_pending(event_type: str) -> None:
	"""Someone switched the waiting event type on or off: it is theirs now."""
	if frappe.db.get_single_value(SETTINGS, "demo_link_pending") and is_chosen(event_type):
		frappe.db.set_single_value(SETTINGS, "demo_link_pending", 0)


def clear_choice(event_type: str) -> None:
	"""The event type is being deleted: the page has no link, and none is made again."""
	if is_chosen(event_type):
		frappe.db.set_single_value(SETTINGS, {"demo_event_type": "", "demo_link_pending": 0})


def is_chosen(event_type: str) -> bool:
	return frappe.db.get_single_value(SETTINGS, "demo_event_type") == event_type


# -- who takes the bookings -----------------------------------------------------------------------------


def pick_owner(actor: str | None = None):
	"""Who takes the demo bookings, or None: the oldest active host, one with weekly hours first; then, only with
	`actor`, the actor or the oldest System Manager who has no host profile. Never Administrator, a demo host or a host
	who was switched off."""
	hosts = frappe.get_all(
		HOST,
		filters={"is_active": 1, "is_demo": 0, "user": ("not in", NOT_PEOPLE)},
		fields=["name", "user", "display_name", "default_schedule"],
		order_by="creation asc, name asc",
	)
	enabled = signed_in_users([host.user for host in hosts])
	hosts = [host for host in hosts if host.user in enabled]
	if hosts:
		with_hours = get_schedules_with_hours([host.default_schedule for host in hosts])
		return as_owner(next((host for host in hosts if host.default_schedule in with_hours), hosts[0]))
	user = get_person_to_enrol(actor) if actor else None
	if not user:
		return None
	from benchpress_scheduler.invites import get_display_name

	return frappe._dict(host=None, user=user.name, display_name=get_display_name(user), has_hours=False, will_enrol=True)


def as_owner(host):
	return frappe._dict(
		host=host.name, user=host.user, display_name=host.display_name, has_hours=bool(host.default_schedule), will_enrol=False
	)


def get_person_to_enrol(actor: str):
	managers = frappe.get_all("Has Role", filters={"parenttype": "User", "role": "System Manager"}, pluck="parent")
	candidates = set(managers) | {actor}
	hosts = set(frappe.get_all(HOST, filters={"user": ("in", list(candidates))}, pluck="user"))
	users = frappe.get_all(
		"User",
		filters=[["name", "in", list(candidates - hosts) or [""]], ["name", "not in", NOT_PEOPLE], ["enabled", "=", 1]],
		fields=["name", "full_name"],
		order_by="creation asc, name asc",
	)
	return next((user for user in users if user.name == actor), users[0] if users else None)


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


def get_available_host(name: str):
	"""The host's row while they take bookings: active, and their user can sign in."""
	host = frappe.db.get_value(
		HOST, {"name": name, "is_active": 1}, ["name", "user", "display_name", "default_schedule"], as_dict=True
	)
	return host if host and signed_in_users([host.user]) else None


def get_schedules_with_hours(names) -> set[str]:
	names = [name for name in names if name]
	if not names:
		return set()
	filters = {"parenttype": "Scheduler Schedule", "parent": ("in", names)}
	return set(frappe.get_all("Scheduler Schedule Hours", filters=filters, pluck="parent"))


# -- what the page shows --------------------------------------------------------------------------------


def resolve():
	"""{state, title, owner, path, embed_path} of the chosen event type. Visitors get the link only when `state` is
	"working"; "none", "off", "owner_off" and "no_hours" say why it is hidden."""
	from benchpress_scheduler.api.public import _owner_of

	name = frappe.get_cached_doc(SETTINGS).demo_event_type
	if not name or not frappe.db.exists(EVENT, name):
		return frappe._dict(state="none", title="", owner="", path="", embed_path="")
	event = frappe.get_cached_doc(EVENT, name)
	state = "working"
	if not event.is_active:
		state = "off"
	elif not _owner_of(event):
		state = "owner_off"
	elif not has_hours(event):
		state = "no_hours"
	return frappe._dict(
		state=state,
		title=event.title,
		owner=get_owner_name(event),
		path=f"/book/{event.route_key}",
		embed_path=f"/book/e/{event.route_key}",
	)


def get_owner_name(event) -> str:
	if event.owner_kind == "Team":
		return frappe.db.get_value("Scheduler Team", event.team, "title") or ""
	return frappe.db.get_value(HOST, event.host, "display_name") or ""


def has_hours(event) -> bool:
	"""Whether any time can come up, by the hosts the slot engine needs: every fixed host, and one rotating host if
	there are any."""
	from benchpress_scheduler.engine.slots import _event_hosts

	roles = _event_hosts(event)
	hosts = frappe.get_all(
		HOST,
		filters={"name": ("in", [host for host, _role in roles] or [""]), "is_active": 1},
		fields=["name", "user", "default_schedule"],
	)
	enabled = signed_in_users([host.user for host in hosts])
	schedules = {host.name: event.schedule or host.default_schedule for host in hosts if host.user in enabled}
	with_hours = get_schedules_with_hours(schedules.values())
	fixed = [schedules.get(host) in with_hours for host, role in roles if role == "fixed"]
	rotating = [schedules.get(host) in with_hours for host, role in roles if role == "rotating"]
	return bool(roles) and all(fixed) and (not rotating or any(rotating))


def status() -> dict:
	"""`admin.get_landing_link_status`. Adds two states to `resolve`: "missing" (no default was made yet) and "pending"
	(the default waits for the page to be turned on). `next_owner` is who that would make bookable."""
	page_on = landing.is_on()
	settings = frappe.get_cached_doc(SETTINGS)
	link = resolve()
	owner = None
	if link.state == "none" and not settings.demo_link_created:
		link.state = "missing"
		owner = None if page_on else pick_owner(frappe.session.user)
	elif settings.demo_link_pending and not page_on:
		link.state = "pending"
		host = get_available_host(frappe.db.get_value(EVENT, settings.demo_event_type, "host"))
		owner = as_owner(host) if host else pick_owner(frappe.session.user)
	return {
		"page_on": page_on,
		"state": link.state,
		"title": link.title,
		"owner": link.owner,
		"path": link.path,
		"next_owner": owner and {key: owner[key] for key in ("display_name", "has_hours", "will_enrol")},
	}
