"""The hosts of a booking as booking mail and the .ics read them: two queries for any number of hosts."""

from __future__ import annotations

import frappe

ORGANIZER_ROLES = ("Organizer", "Assigned")


def get_booking_hosts(booking) -> list[dict]:
	"""[{name, display_name, user, timezone, time_format, role, email}] in the booking's host order. A host row whose
	Scheduler Host no longer exists is left out."""
	rows = [row for row in booking.hosts or [] if row.host]
	if not rows:
		return []
	records = {
		record.name: record
		for record in frappe.get_all(
			"Scheduler Host",
			filters={"name": ("in", [row.host for row in rows])},
			fields=["name", "display_name", "user", "timezone", "time_format"],
		)
	}
	users = [record.user for record in records.values() if record.user]
	emails = dict(frappe.get_all("User", filters={"name": ("in", users)}, fields=["name", "email"], as_list=True)) if users else {}
	hosts = []
	for row in rows:
		record = records.get(row.host)
		if record:
			hosts.append(frappe._dict(record, role=row.role, email=emails.get(record.user) or ""))
	return hosts


def get_organizer(hosts: list[dict]) -> dict | None:
	"""The host who organises the meeting: the first Organizer or Assigned host, else the first host."""
	return next((host for host in hosts if host["role"] in ORGANIZER_ROLES), hosts[0] if hosts else None)
