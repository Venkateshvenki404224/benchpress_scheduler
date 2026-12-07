"""Install and migrate entry points (hooks.py). Everything is idempotent: it runs on install-app
and again on every migrate. Roles and defaults are created in code, never as fixtures."""

import frappe

from benchpress_scheduler.api._common import ADMIN_ROLE, HOST_ROLE

ROLES = (HOST_ROLE, ADMIN_ROLE)


def after_install():
	_run()


def after_migrate():
	_run()


def _run():
	site_zone = frappe.db.get_single_value("System Settings", "time_zone")  # before it gets its own default below
	ensure_roles()
	ensure_system_defaults()
	ensure_singles(site_zone)
	sync_host_starts()
	ensure_indexes()
	frappe.db.commit()  # nosemgrep: install hook must persist before migrate continues


def ensure_roles():
	"""The two app roles exist, are enabled and have no Desk access (SEC-09): a user who has only these is a Website
	User. Frappe decides the user type from the roles each time a user is saved."""
	for name in ROLES:
		if frappe.db.exists("Role", name):
			doc = frappe.get_doc("Role", name)
			changed = False
			for field, value in (("desk_access", 0), ("disabled", 0)):
				if doc.get(field) != value:
					doc.set(field, value)
					changed = True
			if changed:
				doc.save(ignore_permissions=True)
		else:
			frappe.get_doc(
				{"doctype": "Role", "role_name": name, "desk_access": 0, "is_custom": 1}
			).insert(ignore_permissions=True)


def refresh_user_types() -> int:
	"""Move System Users whose roles give no Desk access (hosts, Scheduler Admins) to Website User. Returns how many."""
	names = frappe.get_all("Has Role", filters={"parenttype": "User", "role": ("in", ROLES)}, pluck="parent", distinct=True)
	moved = 0
	for name in names:
		if name in ("Administrator", "Guest") or frappe.db.get_value("User", name, "user_type") != "System User":
			continue
		user = frappe.get_doc("User", name)
		if user.has_desk_access():
			continue
		frappe.db.set_value("User", name, "user_type", "Website User", update_modified=False)
		frappe.clear_cache(user=name)
		moved += 1
	return moved


def ensure_system_defaults():
	"""Fill System Settings language and time zone only when they are empty."""
	current = frappe.db.get_single_value("System Settings", "language")
	zone = frappe.db.get_single_value("System Settings", "time_zone")
	if current and zone:
		return
	settings = frappe.get_doc("System Settings")
	if not current:
		settings.language = "en"
	if not zone:
		settings.time_zone = "UTC"
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)


SETTINGS_DEFAULTS = {
	"week_start": "Monday",
	"time_format": "12 h",
	"default_min_notice_minutes": 60,
	"default_window_days": 30,
	"pending_expiry_hours": 48,
	"jitsi_base_url": "https://meet.jit.si",
	"show_powered_by": 1,
	"log_retention_days": 90,
}

# Plan §2.2 and docs/45-design-notes.md §8
BRANDING_DEFAULTS = {
	"organisation_name": "Benchpress Scheduler",
	"short_name": "Scheduler",
	"primary_color": "#0F766E",
	"accent_color": "#3D9C94",
}

# Search indexes of plan §2.5 that Frappe cannot express in the DocType JSON (composite).
# Single-column ones are `search_index` on the field. Tables that do not exist yet (sdev's
# Scheduler Job arrives with T-11) are skipped and picked up by the next migrate.
COMPOSITE_INDEXES = (
	("Scheduler Booking", ["event_type", "start_utc"]),
	("Scheduler Booking", ["event_type", "created_at_utc"]),
	("Scheduler Job", ["status", "next_try_at_utc"]),
	("Scheduler Job", ["status", "modified"]),  # R-11: the daily purge
	("Scheduler Booking Reminder", ["sent_at_utc", "due_at_utc"]),  # R-11: the 5-minute reminder scan
	# P-01, P-02: the Bookings tabs and their counts, the dashboard counts, the 5-minute expiry and completion scans
	("Scheduler Booking", ["status", "end_utc"]),
	("Scheduler Booking", ["status", "start_utc"]),
	("Scheduler Booking", ["status", "expires_at_utc"]),
	("Scheduler Booking", ["event_type", "invitee_email"]),  # P-07: one invitee's bookings of an event type
	("Scheduler Booking Host", ["host", "booking_start_utc"]),  # P-05: a host's bookings in a window
)

# The workspace time zone of a new site whose System Settings has no zone yet (the setup wizard never ran).
FALLBACK_ZONE = "Asia/Kolkata"
# Fields where an empty stored value means "never set": Frappe writes an empty row for them at install (I-03).
BLANK_IS_MISSING = {"default_timezone"}


def _single_has(doctype: str, field: str) -> bool:
	rows = frappe.db.sql("select value from `tabSingles` where doctype=%s and field=%s limit 1", (doctype, field))
	if not rows:
		return False
	return field not in BLANK_IS_MISSING or rows[0][0] not in (None, "")


def _ensure_single(doctype: str, defaults: dict):
	"""Write a default for every field that has no stored value yet. A value an admin saved
	(even a blank one) is never overwritten."""
	if not frappe.db.exists("DocType", doctype):
		return
	missing = {k: v for k, v in defaults.items() if not _single_has(doctype, k)}
	if not missing:
		return
	doc = frappe.get_doc(doctype)
	doc.update(missing)
	doc.flags.ignore_permissions = True
	doc.save()


_UNSET = object()


def ensure_singles(site_zone=_UNSET):
	"""Scheduler Settings and Scheduler Branding exist after install with the plan defaults. The workspace time zone
	is the site's zone (System Settings); a site that has none yet gets FALLBACK_ZONE (I-03). `site_zone` is the
	site's zone as it was before this install gave System Settings its own default."""
	if site_zone is _UNSET:
		site_zone = frappe.db.get_single_value("System Settings", "time_zone")
	_ensure_single("Scheduler Settings", {**SETTINGS_DEFAULTS, "default_timezone": site_zone or FALLBACK_ZONE})
	_ensure_single("Scheduler Branding", BRANDING_DEFAULTS)


def ensure_indexes():
	"""Add the composite indexes that are missing. Safe to run any number of times: `add_index` skips an index
	that exists, and a column that is not there yet (before the model sync) is left for the next run."""
	for doctype, fields in COMPOSITE_INDEXES:
		if frappe.db.table_exists(doctype) and all(frappe.db.has_column(doctype, f) for f in fields):
			frappe.db.add_index(doctype, fields)


def sync_host_starts() -> None:
	"""Every host row of a booking carries the booking's start (P-05; the slot engine reads a host's bookings in a
	window through the (host, start) index). The booking document writes it on every save. This fills the rows
	that have none (written before the column existed) and corrects any that differ, in one statement that
	touches only those rows, so it is cheap to run on every migrate."""
	if not frappe.db.table_exists("Scheduler Booking Host") or not frappe.db.has_column("Scheduler Booking Host", "booking_start_utc"):
		return
	frappe.db.sql(
		"""update `tabScheduler Booking Host` h
		join `tabScheduler Booking` b on b.name = h.parent
		set h.booking_start_utc = b.start_utc
		where h.parenttype = 'Scheduler Booking' and (h.booking_start_utc is null or h.booking_start_utc != b.start_utc)"""
	)


def after_uninstall():
	"""I-05: uninstall-app removes the DocTypes; this removes what it leaves behind, so nothing points at a module
	that is gone: the two roles (and the rows that give them to users) and the three scheduled job types."""
	for name in frappe.get_all("Scheduled Job Type", filters={"method": ("like", "benchpress_scheduler.%")}, pluck="name"):
		frappe.delete_doc("Scheduled Job Type", name, ignore_permissions=True, force=True)
	frappe.db.delete("Has Role", {"role": ("in", ROLES)})
	for name in ROLES:
		if frappe.db.exists("Role", name):
			frappe.delete_doc("Role", name, ignore_permissions=True, force=True)
	frappe.db.commit()  # nosemgrep: the uninstall command does not commit after this hook
	frappe.clear_cache()
