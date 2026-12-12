"""The signed-in person's own account (owner, 12 Dec 2026): name, photo and time zone on their Frappe User.

Settings > Profile shows it to everyone who can open the app, also to an admin with no host profile (the site's
Administrator), who before saw only "You do not take bookings with this account". A host's booking profile (display
name, booking link, bio) stays in host.get_profile / host.save_profile; this is the account under it.

Only the person's own User is read or written, and only these fields, through Frappe's own permission check (every
user holds a write share on their own User; Administrator has every right). A refused save names each field with
its own message, `data.fields = {field: message}`, the shape api/admin.py uses (fix round 1, D3).
"""

from zoneinfo import available_timezones

import frappe

from benchpress_scheduler.api._common import require_role, sched_error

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


def _refuse(fields: dict[str, str]):
	"""INVALID (417), one message per field; the first one is the error's own message."""
	sched_error("INVALID", next(iter(fields.values())), {"fields": fields})


@frappe.whitelist(methods=["POST"])
def save_account(account: dict):
	require_role()
	user = frappe.session.user
	data = frappe.parse_json(account) if isinstance(account, str) else account
	if not isinstance(data, dict):
		_refuse({"account": frappe._("The account details did not arrive. Reload the page and save again.")})
	first = str(data.get("first_name") or "").strip()
	last = str(data.get("last_name") or "").strip()
	zone = str(data.get("time_zone") or "").strip()
	image = str(data.get("user_image") or "").strip()
	u = frappe.get_doc("User", user)
	bad: dict[str, str] = {}
	if not first:
		bad["first_name"] = frappe._("Enter a first name.")
	elif len(first) > MAX_NAME:
		bad["first_name"] = frappe._("Shorten the first name to {0} characters or fewer.").format(MAX_NAME)
	if len(last) > MAX_NAME:
		bad["last_name"] = frappe._("Shorten the last name to {0} characters or fewer.").format(MAX_NAME)
	if zone and zone not in available_timezones():
		bad["time_zone"] = frappe._("Pick a time zone from the list.")
	# a NEW photo is a file this site already holds (uploaded through upload_file), public, never an outside address;
	# the photo the account already has is kept as it is (a demo avatar under /assets/, one set in Desk)
	new_photo = bool(image) and image != (u.user_image or "")
	if new_photo and not image.startswith("/files/"):
		bad["user_image"] = frappe._("Upload the photo from your device. A link to another site is not used.")
	elif new_photo and not frappe.db.exists("File", {"file_url": image}):
		bad["user_image"] = frappe._("That photo is not on this site any more. Upload it again.")
	if bad:
		_refuse(bad)
	u.first_name, u.last_name, u.user_image = first, last, image
	if zone:
		u.time_zone = zone
	u.save()  # Frappe's permission check: the person's own User (self share), or Administrator
	return _account(u)
