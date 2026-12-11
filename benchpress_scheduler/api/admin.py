"""Admin API (plan §3.4). Every method needs Scheduler Admin (System Manager and Administrator pass).

Settings and Branding are saved through the doctype controllers (which sanitise again, so /api/resource has
the same rules); the API checks the values first so an error names the field, and sends back only the
public fields of the record: no secret lives in either doctype."""

import re

import frappe
from frappe.utils import validate_email_address

from benchpress_scheduler.api._common import ADMIN_ROLE, HOST_ROLE, email_ready, invalid, require_role, sched_error
from benchpress_scheduler.engine import validation as v
from benchpress_scheduler.engine.slots import signed_in_users
from benchpress_scheduler.integrations.base import log_error_redacted

SETTINGS = "Scheduler Settings"
BRANDING = "Scheduler Branding"
SETTINGS_FIELDS = (
	"default_timezone",
	"week_start",
	"time_format",
	"default_min_notice_minutes",
	"default_window_days",
	"pending_expiry_hours",
	"jitsi_base_url",
	"show_powered_by",
	"privacy_policy_url",
	"consent_text",
	"embed_allowed_origins",
	"log_retention_days",
)
BRANDING_FIELDS = (
	"organisation_name",
	"short_name",
	"logo",
	"logo_dark",
	"favicon",
	"primary_color",
	"accent_color",
	"email_footer_text",
)
_IMAGE = re.compile(r"\.(png|jpe?g|gif|webp|svg|ico)$", re.I)
_ORIGIN = re.compile(r"^https://[A-Za-z0-9.-]+(:\d{1,5})?$|^http://(localhost|[A-Za-z0-9-]+\.localhost)(:\d{1,5})?$")


# -- helpers --------------------------------------------------------------------------------------------


def _dict_arg(value, label: str) -> dict:
	if isinstance(value, str):
		try:
			value = frappe.parse_json(value)
		except Exception:
			value = None
	if not isinstance(value, dict):
		invalid(frappe._("{0} is not valid.").format(frappe._(label)))
	return value


def _message() -> str:
	"""The sentence of the validation error that was just raised (and forget it)."""
	log = frappe.local.message_log or []
	text = ""
	if log:
		last = log[-1]
		text = last.get("message", "") if isinstance(last, dict) else str(last)
		text = re.sub(r"<[^>]*>", "", text)
	frappe.clear_last_message()
	return text or frappe._("This value is not valid.")


class _Errors:
	"""Collects one message per field, then raises INVALID once with `data.fields = {field: message}`."""

	def __init__(self):
		self.fields: dict[str, str] = {}

	def run(self, key, fn, *args, **kw):
		try:
			return fn(*args, **kw)
		except frappe.ValidationError:
			self.fields[key] = _message()
			return None

	def raise_if_any(self):
		if self.fields:
			frappe.local.response["sched_error"] = {"code": "INVALID", "data": {"fields": self.fields}}
			frappe.throw(next(iter(self.fields.values())), frappe.ValidationError)


def _public_settings() -> dict:
	row = frappe.get_doc(SETTINGS)
	out = {f: row.get(f) for f in SETTINGS_FIELDS}
	out["show_powered_by"] = 1 if row.show_powered_by else 0
	return out


def _public_branding() -> dict:
	from benchpress_scheduler.branding import get_branding

	branding = get_branding()
	return {f: branding.get(f, "") for f in BRANDING_FIELDS}


def _logo_url(value, label: str) -> str:
	"""Only a file the standard uploader stored (/files/...) and an image."""
	text = str(value or "").strip()
	if not text:
		return ""
	if not text.startswith("/files/") or ".." in text or not _IMAGE.search(text.split("?")[0]):
		v.bad(frappe._("{0} must be an image you uploaded.").format(frappe._(label)))
	return v.safe_file_url(text, label)


def _origins(value) -> str:
	lines = [line.strip().rstrip("/") for line in str(value or "").splitlines() if line.strip()]
	if len(lines) > 20:
		v.bad(frappe._("List at most 20 websites."))
	for line in lines:
		if not _ORIGIN.match(line):
			v.bad(frappe._("{0} is not a website address. Use https://example.com without a path.").format(line[:80]))
	return "\n".join(dict.fromkeys(lines))


# -- settings -------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["GET"])
def get_settings():
	require_role(ADMIN_ROLE)
	return _public_settings()


@frappe.whitelist(methods=["POST"])
def save_settings(settings: dict):
	require_role(ADMIN_ROLE)
	data = _dict_arg(settings, "Settings")
	doc = frappe.get_doc(SETTINGS)
	err = _Errors()
	clean: dict = {}
	for key in SETTINGS_FIELDS:
		if key not in data:
			continue
		raw = data[key]
		if key == "default_timezone":
			clean[key] = err.run(key, v.check_timezone, raw, "Default time zone")
		elif key == "week_start":
			if raw not in ("Monday", "Sunday", "Saturday"):
				err.fields[key] = frappe._("Choose the first day of the week.")
			clean[key] = raw
		elif key == "time_format":
			raw = {"12h": "12 h", "24h": "24 h"}.get(str(raw).strip(), str(raw).strip())
			if raw not in ("12 h", "24 h"):
				err.fields[key] = frappe._("Time format must be 12 h or 24 h.")
			clean[key] = raw
		elif key in ("default_min_notice_minutes", "default_window_days", "pending_expiry_hours", "log_retention_days"):
			low, high, label = {
				"default_min_notice_minutes": (0, 525600, "Default minimum notice"),
				"default_window_days": (1, 730, "Default booking window"),
				"pending_expiry_hours": (1, 720, "Pending request expiry"),
				"log_retention_days": (7, 3650, "Log retention"),
			}[key]
			clean[key] = err.run(key, v.int_in, raw, low, high, label)
		elif key in ("privacy_policy_url", "jitsi_base_url"):
			label = "Privacy policy URL" if key == "privacy_policy_url" else "Jitsi base URL"
			clean[key] = err.run(
				key, v.check_https_url, raw, label, max_len=500 if key == "privacy_policy_url" else 200,
				allow_path=key == "privacy_policy_url", allow_empty=key == "privacy_policy_url",
			)
		elif key == "consent_text":
			clean[key] = err.run(key, v.plain, raw, 1000, "Consent text", multiline=True)
		elif key == "embed_allowed_origins":
			clean[key] = err.run(key, _origins, raw)
		elif key == "show_powered_by":
			clean[key] = 1 if raw in (True, 1, "1", "true", "True") else 0
	err.raise_if_any()
	doc.update({k: val for k, val in clean.items() if val is not None})
	doc.save()
	return _public_settings()


# -- branding -------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["GET"])
def get_branding():
	require_role(ADMIN_ROLE)
	return _public_branding()


@frappe.whitelist(methods=["POST"])
def save_branding(branding: dict):
	require_role(ADMIN_ROLE)
	data = _dict_arg(branding, "Branding")
	doc = frappe.get_doc(BRANDING)
	err = _Errors()
	clean: dict = {}
	for key in BRANDING_FIELDS:
		if key not in data:
			continue
		raw = data[key]
		if key == "organisation_name":
			clean[key] = err.run(key, v.plain, raw, 80, "Organisation name", required=True)
		elif key == "short_name":
			clean[key] = err.run(key, v.plain, raw, 24, "Short name")
		elif key == "email_footer_text":
			clean[key] = err.run(key, v.plain, raw, 500, "Email footer text", multiline=True)
		elif key in ("primary_color", "accent_color"):
			clean[key] = err.run(key, v.check_color, raw, "Primary colour" if key == "primary_color" else "Accent colour")
		else:
			clean[key] = err.run(key, _logo_url, raw, {"logo": "Logo", "logo_dark": "Logo for dark mode", "favicon": "Favicon"}[key])
	err.raise_if_any()
	for key in ("organisation_name", "short_name"):
		if clean.get(key):
			clean[key] = " ".join(clean[key].replace("<", "").replace(">", "").split())
	doc.update({k: val for k, val in clean.items() if val is not None})
	doc.save()
	return _public_branding()


# -- hosts ----------------------------------------------------------------------------------------------


def _host_dict(row, teams: list[str] | None = None, upcoming: dict | None = None, enabled: set | None = None) -> dict:
	"""`upcoming`: bookings still to come per host (R-08); `enabled`: users whose sign-in is on (R-07)."""
	if upcoming is None:
		upcoming = upcoming_by_host([row.name])
	if enabled is None:
		enabled = signed_in_users([row.user])
	return {
		"name": row.name,
		"user": row.user,
		"display_name": row.display_name,
		"slug": row.slug,
		"timezone": row.timezone,
		"is_active": 1 if row.is_active else 0,
		"user_enabled": 1 if row.user in enabled else 0,
		"upcoming": int(upcoming.get(row.name, 0)),
		"teams": teams or [],
	}


def upcoming_by_host(host_names: list[str]) -> dict[str, int]:
	"""Pending or confirmed bookings that have not ended, per host. They stay valid when the host is switched off."""
	if not host_names:
		return {}
	from frappe.query_builder.functions import Count

	from benchpress_scheduler.engine.validation import utcnow

	B, H = frappe.qb.DocType("Scheduler Booking"), frappe.qb.DocType("Scheduler Booking Host")
	rows = (
		frappe.qb.from_(H)
		.join(B)
		.on((H.parent == B.name) & (H.parenttype == "Scheduler Booking"))
		.select(H.host, Count(B.name).distinct())
		.where(H.host.isin(list(host_names)))
		.where(B.status.isin(["Pending", "Confirmed"]))
		.where(B.end_utc > utcnow())
		.groupby(H.host)
		.run()
	)
	return {host: int(n) for host, n in rows}


def _teams_of(host_names: list[str]) -> dict[str, list[str]]:
	if not host_names:
		return {}
	members = frappe.get_list(
		"Scheduler Team Member",
		parent_doctype="Scheduler Team",
		filters={"host": ("in", host_names), "parenttype": "Scheduler Team"},
		fields=["parent", "host"],
		limit=10000,
	)
	titles = {
		t.name: t.title
		for t in frappe.get_list("Scheduler Team", filters={"name": ("in", list({m.parent for m in members}) or [""])}, fields=["name", "title"], limit=1000)
	}
	out: dict[str, list[str]] = {}
	for m in members:
		if m.parent in titles:
			out.setdefault(m.host, []).append(titles[m.parent])
	return {h: sorted(t) for h, t in out.items()}


@frappe.whitelist(methods=["GET"])
def list_hosts():
	require_role(ADMIN_ROLE)
	rows = frappe.get_list(
		"Scheduler Host",
		fields=["name", "user", "display_name", "slug", "timezone", "is_active"],
		order_by="display_name asc",
		limit=1000,
	)
	teams = _teams_of([r.name for r in rows])
	upcoming = upcoming_by_host([r.name for r in rows])
	enabled = signed_in_users([r.user for r in rows])
	return [_host_dict(r, teams.get(r.name), upcoming, enabled) for r in rows]


def _slug_for(full_name: str) -> str:
	base = re.sub(r"[^a-z0-9]+", "-", full_name.lower()).strip("-")[:40].strip("-")
	if len(base) < 3 or base in v.RESERVED_SLUGS:
		base = "host"
	slug, n = base, 1
	while frappe.db.exists("Scheduler Host", {"slug": slug}) or slug in v.RESERVED_SLUGS:
		n += 1
		slug = f"{base}-{n}"
	return slug


@frappe.whitelist(methods=["POST"])
def invite_host(email: str, full_name: str, timezone: str):
	"""Create a User that holds only Scheduler Host, plus the Host profile; queue the welcome mail.

	`ignore_permissions` on the User insert: an admin is not a System Manager (plan §8.2). The role list is
	fixed here, no argument can add another role."""
	require_role(ADMIN_ROLE)
	err = _Errors()
	address = str(email or "").strip().lower()
	if not address or len(address) > 140 or not validate_email_address(address, throw=False):
		err.fields["email"] = frappe._("Enter a valid email address.")
	name = err.run("full_name", v.plain, full_name, 140, "Full name", required=True)
	zone = err.run("timezone", v.check_timezone, timezone, "Time zone")
	err.raise_if_any()
	if frappe.db.exists("User", address):
		invalid(frappe._("A user with this email already exists."), ["email"])
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": address,
			"first_name": name,
			"enabled": 1,
			"send_welcome_email": 0,
			"user_type": "Website User",  # SEC-09: a host never uses Desk
			"roles": [{"role": HOST_ROLE}],
		}
	)
	user.flags.ignore_permissions = True
	user.insert()
	host = frappe.get_doc(
		{
			"doctype": "Scheduler Host",
			"user": address,
			"slug": _slug_for(name),
			"display_name": name,
			"timezone": zone,
			"is_active": 1,
		}
	).insert()
	queued = True
	if email_ready():
		try:
			user.send_welcome_mail_to_user()
		except Exception as exc:
			frappe.clear_last_message()
			log_error_redacted("Scheduler: welcome mail failed", exc)
			queued = False
	else:
		queued = False
	return {**_host_dict(host), "welcome_mail_queued": queued}


@frappe.whitelist(methods=["POST"])
def make_me_host():
	"""Give the signed-in admin a host profile of their own, so they can take bookings too (Settings, "Make me a
	host"). Name from their user, link name made unique, time zone from the workspace default; adds the Scheduler
	Host role. The built-in Administrator is refused: a shared account with no real mailbox must not take bookings."""
	require_role(ADMIN_ROLE)
	user = frappe.session.user
	if user == "Administrator":
		invalid(frappe._("The Administrator account cannot take bookings. Invite yourself from People with your own email address."))
	if frappe.db.exists("Scheduler Host", {"user": user}):
		invalid(frappe._("You already have a host profile."))
	name = frappe.utils.get_fullname(user) or user.split("@")[0]
	zone = frappe.db.get_single_value("Scheduler Settings", "default_timezone") or "UTC"
	host = frappe.get_doc(
		{
			"doctype": "Scheduler Host",
			"user": user,
			"slug": _slug_for(name),
			"display_name": v.plain(name, 140, "Full name", required=True),
			"timezone": zone,
			"is_active": 1,
		}
	).insert()
	if HOST_ROLE not in frappe.get_roles(user):
		doc = frappe.get_doc("User", user)
		doc.flags.ignore_permissions = True  # a Scheduler Admin is not a System Manager (plan 8.2); only this role
		doc.add_roles(HOST_ROLE)
	return _host_dict(host)


@frappe.whitelist(methods=["POST"])
def set_host_active(name: str, active: bool):
	"""Switch a host on or off. Off stops new bookings and their pages; the answer's `upcoming` is the number of
	bookings still to come, which stay valid: invitees can still reschedule or cancel them (R-08)."""
	require_role(ADMIN_ROLE)
	if not frappe.db.exists("Scheduler Host", str(name or "")):
		sched_error("NOT_FOUND", frappe._("Not found."))
	doc = frappe.get_doc("Scheduler Host", name)
	doc.is_active = 1 if active in (True, 1, "1", "true", "True") else 0
	doc.save()
	return _host_dict(doc, _teams_of([doc.name]).get(doc.name))


# -- health ---------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["GET"])
def get_health():
	"""What is broken on this site (jobs/health.py): mail, the Frappe scheduler, calendar connections, job counts,
	and the address used in mailed links (`host_name`)."""
	require_role(ADMIN_ROLE)
	from benchpress_scheduler.jobs import health

	job = "Scheduler Job"
	return {
		"email_ready": email_ready(),
		"scheduler_enabled": health.scheduler_enabled(),
		"scheduler_paused": health.scheduler_paused(),
		"mail_failed_7d": health.failed_mail(),
		"mail_waiting": health.waiting_mail(),
		"calendars_to_reconnect": health.calendars_to_reconnect(),
		"queued_jobs": frappe.db.count(job, {"status": ("in", ["Queued", "Retrying", "Running"])}),
		"failed_jobs_24h": frappe.db.count(
			job, {"status": ("in", ["Failed", "Dead"]), "modified": (">=", frappe.utils.add_to_date(None, hours=-24))}
		),
		"demo_mode": bool(frappe.conf.get("scheduler_demo_mode")),
		**health.link_address(),
	}


# -- invite states and Resend (plan §3.2, §3.3; T-06 contract, T-19 computes them) -----------------------


@frappe.whitelist(methods=["GET"])
def list_invite_states():
	"""One row per Scheduler Host, keyed by the `name` of `list_hosts`: signed in yet, when invited, can resend."""
	require_role(ADMIN_ROLE)
	from benchpress_scheduler.api import _setup

	return _setup.invite_states()


@frappe.whitelist(methods=["POST"])
def resend_invite(name: str):
	"""Send the welcome mail again to a host who has not signed in. Answers the `invite_host` shape."""
	require_role(ADMIN_ROLE)
	from benchpress_scheduler.api import _setup

	return _setup.resend_invite(name)
