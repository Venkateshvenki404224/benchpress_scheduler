"""CI job "Upgrade from the last release": a site with a host gets the product page's default event type once.

`seed` adds a host on the old release; `check` runs after each `bench migrate` on the new code and fails unless there
is exactly one new event type, Off while the product page is off, with no weekly hours added. Run from the bench's
sites folder with the bench's Python:

	../env/bin/python <app>/.github/helper/upgrade_demo_link.py seed|check test_site
"""

import sys

import frappe

EMAIL = "upgrade-host@example.com"


def seed():
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": EMAIL,
			"first_name": "Upgrade Host",
			"send_welcome_email": 0,
			"roles": [{"role": "Scheduler Host"}],
		}
	).insert(ignore_permissions=True)
	frappe.get_doc(
		{
			"doctype": "Scheduler Host",
			"user": user.name,
			"slug": "upgrade-host",
			"display_name": "Upgrade Host",
			"timezone": "UTC",
			"is_active": 1,
		}
	).insert(ignore_permissions=True)
	frappe.db.commit()


def check():
	host = frappe.db.get_value("Scheduler Host", {"user": EMAIL})
	event_types = frappe.get_all("Scheduler Event Type", fields=["name", "host", "is_active"])
	assert len(event_types) == 1, f"expected one event type, found {event_types}"
	assert event_types[0].host == host, f"the event type is not the host's: {event_types}"
	assert not event_types[0].is_active, "the product page is off, so the event type must be Off"
	chosen = frappe.db.get_single_value("Scheduler Settings", "demo_event_type")
	assert chosen == event_types[0].name, f"Scheduler Settings has {chosen!r}"
	assert not frappe.db.count("Scheduler Schedule"), "no weekly hours may be added while the product page is off"
	print(f"One default event type, {chosen}, waiting for the product page")


if __name__ == "__main__":
	step, site = sys.argv[1:]
	frappe.init(site, sites_path=".")
	frappe.connect()
	try:
		{"seed": seed, "check": check}[step]()
	finally:
		frappe.destroy()
