"""The signed-in person's own account (owner, 12 Dec 2026): name, photo and time zone on their Frappe User.

Settings > Profile shows it to everyone who can open the app, also to an admin with no host profile (the site's
Administrator), who before saw only "You do not take bookings with this account". A host's booking profile (display
name, booking link, bio) stays in host.get_profile / host.save_profile; this is the account under it.

Only the person's own User is read or written, and only these fields. Errors carry the field names, like the other
saves (`{fields: [...]}`).
"""

from zoneinfo import available_timezones

import frappe

from benchpress_scheduler.api._common import invalid, require_role

MAX_NAME = 140


def _account(u) -> dict:
	return {
		"email": u.email or u.name,
		"first_name": u.first_name or "",
		"last_name": u.last_name or "",
		"full_name": u.full_name or u.name,
		"user_image": u.user_image or "",
		"time_zone": u.time_zone or frappe.db.get_single_value("System Settings", "time_zone") or "",
	}


@frappe.whitelist(methods=["GET"])
def get_account():
	require_role()
	return _account(frappe.get_doc("User", frappe.session.user))


@frappe.whitelist(methods=["POST"])
def save_account(account: dict):
	require_role()
	user = frappe.session.user
	data = frappe.parse_json(account) if isinstance(account, str) else account
	if not isinstance(data, dict):
		invalid(frappe._("Please check the highlighted fields."), ["account"])
	first = str(data.get("first_name") or "").strip()
	last = str(data.get("last_name") or "").strip()
	zone = str(data.get("time_zone") or "").strip()
	image = str(data.get("user_image") or "").strip()
	bad = []
	if not first or len(first) > MAX_NAME:
		bad.append("first_name")
	if len(last) > MAX_NAME:
		bad.append("last_name")
	if zone and zone not in available_timezones():
		bad.append("time_zone")
	# a photo is a file this site already holds (uploaded through upload_file), public, never an outside address
	if image and not (image.startswith("/files/") and frappe.db.exists("File", {"file_url": image})):
		bad.append("user_image")
	if bad:
		invalid(frappe._("Please check the highlighted fields."), bad)
	u = frappe.get_doc("User", user)
	u.first_name, u.last_name, u.user_image = first, last, image
	if zone:
		u.time_zone = zone
	u.flags.ignore_permissions = True  # the person's own record, these fields only
	u.save()
	return _account(u)
