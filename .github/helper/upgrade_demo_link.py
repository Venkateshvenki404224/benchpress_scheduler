"""CI job "Upgrade from the last release": a site with a host gets the product page's default event type once.

`seed` adds a host on the old release; `check` runs after each `bench migrate` on the new code and fails unless there
is exactly one new event type. Two sites cover the two cases:

- `page-off`: a host without hours. The event type is Off and no weekly hours are added.
- `page-on`: the product page is on, and one host can already be booked while an older one cannot. The event type is On,
  for the host who can, and nothing is added for the other.

Run from the bench's sites folder with the bench's Python:

	../env/bin/python <app>/.github/helper/upgrade_demo_link.py seed|check page-off|page-on test_site
"""

import sys

import frappe

BARE, BOOKABLE = "bare-host", "bookable-host"


def add_host(slug: str) -> str:
	email = f"{slug}@example.com"
	frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": slug,
			"send_welcome_email": 0,
			"roles": [{"role": "Scheduler Host"}],
		}
	).insert(ignore_permissions=True)
	return (
		frappe.get_doc(
			{"doctype": "Scheduler Host", "user": email, "slug": slug, "display_name": slug, "timezone": "UTC", "is_active": 1}
		)
		.insert(ignore_permissions=True)
		.name
	)


def seed(case: str):
	add_host(BARE)
	if case == "page-on":
		host = add_host(BOOKABLE)
		hours = [{"weekday": "Monday", "start_time": "09:00", "end_time": "12:00"}]
		for values in (
			{"doctype": "Scheduler Schedule", "host": host, "title": "Hours", "timezone": "UTC", "hours": hours},
			{
				"doctype": "Scheduler Event Type",
				"owner_kind": "Host",
				"host": host,
				"title": "Intro call",
				"slug": "intro-call",
				"kind": "One-on-one",
				"duration_minutes": 30,
				"location_type": "Jitsi",
			},
		):
			frappe.get_doc(values).insert(ignore_permissions=True)
		frappe.db.set_single_value("Website Settings", "home_page", "product")
	frappe.db.commit()


def check(case: str):
	page_on = case == "page-on"
	owner = frappe.db.get_value("Scheduler Host", {"slug": BOOKABLE if page_on else BARE})
	made = frappe.get_all("Scheduler Event Type", filters={"slug": ("!=", "intro-call")}, fields=["name", "host", "is_active"])
	assert len(made) == 1, f"expected one new event type, found {made}"
	assert made[0].host == owner, f"the event type is not {owner}'s: {made}"
	assert bool(made[0].is_active) == page_on, f"{case}: the event type is {'On' if made[0].is_active else 'Off'}"
	chosen = frappe.db.get_single_value("Scheduler Settings", "demo_event_type")
	assert chosen == made[0].name, f"Scheduler Settings has {chosen!r}"
	assert frappe.db.count("Scheduler Schedule") == (1 if page_on else 0), "migrate must not add weekly hours"
	print(f"{case}: one default event type, {chosen}")


if __name__ == "__main__":
	step, case, site = sys.argv[1:]
	frappe.init(site, sites_path=".")
	frappe.connect()
	try:
		{"seed": seed, "check": check}[step](case)
	finally:
		frappe.destroy()
