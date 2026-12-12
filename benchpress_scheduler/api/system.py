"""Settings > System (owner, 12 Dec 2026: "move it, and only System Managers"): the site settings that before could only
be changed in Desk, now in the app and for Benchpress staff (System Manager, Administrator) only.

* The bot check: Cloudflare Turnstile site key and secret key (Scheduler Settings; engine/antispam.py turns it on when
  both are set). The secret is write-only: answers only say whether one is stored.
* The Jitsi server video links are made on (Scheduler Settings.jitsi_base_url).
* How long an unanswered request stays open before it expires (Scheduler Settings.pending_expiry_hours).
* Who is a Scheduler Admin: list, add (an existing user gets the role; a new address gets an account and the
  set-password email) and remove the role. Before, this was Desk > User > Roles.

The Scheduler Settings controller checks the values again, so Desk's REST API has the same rules. Errors name their
fields (`{fields: {name: message}}`), like admin.save_settings.
"""

import frappe
from frappe.utils import validate_email_address

from benchpress_scheduler import landing
from benchpress_scheduler.api._common import ADMIN_ROLE, email_ready, invalid, require_role
from benchpress_scheduler.auth_pages import set_signup, signup_allowed
from benchpress_scheduler.engine import validation as v
from benchpress_scheduler.integrations.base import log_error_redacted

SETTINGS = "Scheduler Settings"
STAFF = "System Manager"


def _errors(fields: dict) -> None:
	if fields:
		frappe.local.response["sched_error"] = {"code": "INVALID", "data": {"fields": fields}}
		frappe.throw(next(iter(fields.values())), frappe.ValidationError)


def _message() -> str:
	log = frappe.local.message_log or []
	text = ""
	if log:
		last = log[-1]
		text = last.get("message", "") if isinstance(last, dict) else str(last)
	frappe.clear_last_message()
	return frappe.utils.strip_html(text) or frappe._("This value is not valid.")


def _system() -> dict:
	doc = frappe.get_doc(SETTINGS)
	has_secret = bool(doc.get_password("turnstile_secret_key", raise_exception=False))
	site_key = doc.turnstile_site_key or ""
	return {
		"jitsi_base_url": doc.jitsi_base_url or "https://meet.jit.si",
		"pending_expiry_hours": int(doc.pending_expiry_hours or 48),
		"turnstile_site_key": site_key,
		"has_turnstile_secret": has_secret,
		"bot_check_on": bool(site_key and has_secret),
		# Website Settings, through auth_pages and landing (login-agent): who may create an account, and the product page
		"allow_signup": signup_allowed(),
		"show_product_page": landing.is_on(),
	}


@frappe.whitelist(methods=["GET"])
def get_system_settings():
	require_role(STAFF)
	return _system()


@frappe.whitelist(methods=["POST"])
def save_system_settings(settings: dict):
	"""Save the keys that are present. An empty secret keeps the stored one; `clear_bot_check` removes both keys."""
	require_role(STAFF)
	if not isinstance(settings, dict):
		invalid(frappe._("The settings are not valid."), ["settings"])
	doc = frappe.get_doc(SETTINGS)
	fields: dict[str, str] = {}

	def run(key, fn, *args, **kw):
		try:
			return fn(*args, **kw)
		except frappe.ValidationError:
			fields[key] = _message()
			return None

	if "jitsi_base_url" in settings:
		url = run("jitsi_base_url", v.check_https_url, settings["jitsi_base_url"], "Jitsi server", max_len=200, allow_empty=False)
		if url is not None:
			doc.jitsi_base_url = url
	if "pending_expiry_hours" in settings:
		hours = run("pending_expiry_hours", v.int_in, settings["pending_expiry_hours"], 1, 720, "Request expiry")
		if hours is not None:
			doc.pending_expiry_hours = hours
	if settings.get("clear_bot_check"):
		doc.turnstile_site_key = ""
		doc.turnstile_secret_key = ""
	else:
		if "turnstile_site_key" in settings:
			key = settings["turnstile_site_key"]
			doc.turnstile_site_key = key.strip() if isinstance(key, str) else ""
		secret = settings.get("turnstile_secret_key")
		if isinstance(secret, str) and secret.strip():
			if len(secret.strip()) > 200:
				fields["turnstile_secret_key"] = frappe._("The secret key is too long.")
			else:
				doc.turnstile_secret_key = secret.strip()
		has_secret = bool(doc.turnstile_secret_key) or bool(doc.get_password("turnstile_secret_key", raise_exception=False))
		if doc.turnstile_site_key and not has_secret:
			fields.setdefault("turnstile_secret_key", frappe._("Enter the secret key too. The bot check needs both keys."))
		if not doc.turnstile_site_key and isinstance(secret, str) and secret.strip():
			fields.setdefault("turnstile_site_key", frappe._("Enter the site key too. The bot check needs both keys."))
	switches = {key: _switch(settings[key]) for key in SWITCHES if key in settings}
	for key, value in switches.items():
		if value is None:
			fields[key] = frappe._("Choose on or off.")
	_errors(fields)
	try:
		doc.save(ignore_permissions=True)  # Scheduler Settings is System Manager only; the role was checked above
	except frappe.ValidationError:
		text = _message()
		key = "turnstile_site_key" if "Turnstile" in text else "jitsi_base_url" if "Jitsi" in text else "settings"
		_errors({key: text})
	if "allow_signup" in switches:
		set_signup(switches["allow_signup"])
	if "show_product_page" in switches:
		landing.set_on(switches["show_product_page"])
	return _system()


# The two Website Settings switches (login-agent): "Allow people to create an account" (disable_signup, inverted) and
# "Show the product page at the site address" (home_page = the product page). Each saves on its own.
SWITCHES = ("allow_signup", "show_product_page")


def _switch(value):
	"""True, False, or None when the value is not a clear on or off."""
	if isinstance(value, bool):
		return value
	if value in (0, 1):
		return bool(value)
	text = str(value).strip().lower()
	if text in ("1", "true", "on", "yes"):
		return True
	if text in ("0", "false", "off", "no"):
		return False
	return None


# -- Scheduler Admins -------------------------------------------------------------------------------------------


def _admins() -> list[dict]:
	users = frappe.get_all("Has Role", filters={"role": ADMIN_ROLE, "parenttype": "User"}, pluck="parent")
	users = sorted({u for u in users if u and u not in ("Administrator", "Guest")})
	if not users:
		return []
	rows = frappe.get_all("User", filters={"name": ("in", users), "enabled": 1}, fields=["name", "full_name", "email", "last_login"])
	hosts = set(frappe.get_all("Scheduler Host", filters={"user": ("in", users)}, pluck="user"))
	me = frappe.session.user
	return sorted(
		(
			{
				"user": r.name,
				"full_name": r.full_name or r.name,
				"email": r.email or r.name,
				"is_host": r.name in hosts,
				"signed_in": bool(r.last_login),
				"is_you": r.name == me,
			}
			for r in rows
		),
		key=lambda r: r["full_name"].lower(),
	)


@frappe.whitelist(methods=["GET"])
def list_admins():
	require_role(STAFF)
	return _admins()


@frappe.whitelist(methods=["POST"])
def add_admin(email: str, full_name: str = ""):
	"""Give `email` the Scheduler Admin role. A new address gets an account (no Desk) and the set-password email."""
	require_role(STAFF)
	address = str(email or "").strip().lower()
	if not address or len(address) > 140 or not validate_email_address(address, throw=False):
		_errors({"email": frappe._("Enter a valid email address.")})
	welcome = None
	if frappe.db.exists("User", address):
		if not frappe.db.get_value("User", address, "enabled"):
			_errors({"email": frappe._("This account is turned off. Turn it on first.")})
		if ADMIN_ROLE in frappe.get_roles(address):
			_errors({"email": frappe._("This person is already a Scheduler Admin.")})
		user = frappe.get_doc("User", address)
		user.flags.ignore_permissions = True
		user.add_roles(ADMIN_ROLE)
	else:
		try:
			name = v.plain(full_name, 140, "Full name", required=True)
		except frappe.ValidationError:
			_errors({"full_name": _message()})
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": address,
				"first_name": name,
				"enabled": 1,
				"send_welcome_email": 0,
				"user_type": "Website User",  # the app is the whole product: no Desk (SEC-09)
				"roles": [{"role": ADMIN_ROLE}],
			}
		)
		user.flags.ignore_permissions = True
		user.insert()
		welcome = False
		if email_ready():
			try:
				user.send_welcome_mail_to_user()
				welcome = True
			except Exception as exc:
				frappe.clear_last_message()
				log_error_redacted("Scheduler: welcome mail failed", exc)
	return {"admins": _admins(), "welcome_mail_queued": welcome}


@frappe.whitelist(methods=["POST"])
def remove_admin(user: str):
	"""Take the Scheduler Admin role away. The account, its host profile and its bookings stay."""
	require_role(STAFF)
	name = str(user or "").strip()
	if not name or name in ("Administrator", "Guest") or not frappe.db.exists("User", name):
		frappe.throw(frappe._("This person was not found."), frappe.DoesNotExistError)
	if ADMIN_ROLE not in frappe.get_roles(name):
		_errors({"user": frappe._("This person is not a Scheduler Admin.")})
	doc = frappe.get_doc("User", name)
	doc.flags.ignore_permissions = True
	doc.remove_roles(ADMIN_ROLE)
	return {"admins": _admins()}
