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
	ensure_roles()
	ensure_system_defaults()
	ensure_singles()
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
)


def _single_has(doctype: str, field: str) -> bool:
	return bool(
		frappe.db.sql("select 1 from `tabSingles` where doctype=%s and field=%s limit 1", (doctype, field))
	)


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


def ensure_singles():
	"""Scheduler Settings and Scheduler Branding exist after install with the plan defaults."""
	zone = frappe.db.get_single_value("System Settings", "time_zone") or "UTC"
	_ensure_single("Scheduler Settings", {**SETTINGS_DEFAULTS, "default_timezone": zone})
	_ensure_single("Scheduler Branding", BRANDING_DEFAULTS)


def ensure_indexes():
	for doctype, fields in COMPOSITE_INDEXES:
		if frappe.db.table_exists(doctype):
			frappe.db.add_index(doctype, fields)
