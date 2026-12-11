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
				"log_retention_days": (1, 90, "Activity log retention"),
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


# -- assignment rules (docs/assignment-rules/40-plan.md §5, 44-ux.md §1, §2, §4, §10; ticket A-03) -----------
#
# The rule doctype (Scheduler Assignment Rule) checks every field and words its errors (44-ux §2.2); these
# methods turn its `field_errors()` into the INVALID body `data.fields = {key: message}` that the other admin
# saves send (`hosts.<i>` names one host row, from 0). The engine (engine/assign.py) is the only reader at
# booking time; nothing here moves a Round Robin pointer.

RULE = "Scheduler Assignment Rule"
RULE_CHILDREN = (
	# (doctype, parentfield, value field)
	("Scheduler Assignment Rule Event Type", "event_types", "event_type"),
	("Scheduler Assignment Rule Day", "days", "day"),
	("Scheduler Assignment Rule Host", "hosts", "host"),
)
RULE_QUESTION_TYPES = ("dropdown", "radio", "checkboxes", "short text", "long text")  # 44-ux §2.2 row 3
MAX_RULE_ROWS = 100  # a payload list longer than this is refused before the doctype sees it


def _rule_module():
	from benchpress_scheduler.benchpress_scheduler.doctype.scheduler_assignment_rule import scheduler_assignment_rule

	return scheduler_assignment_rule


def _rule_or_404(name) -> str:
	name = str(name or "").strip()
	if not name or len(name) > 140 or not frappe.db.exists(RULE, name):
		sched_error("NOT_FOUND", frappe._("Not found."))
	return name


def _raise_fields(fields: dict):
	"""INVALID (417) with `data.fields = {key: message}`; the first message is the error's text."""
	frappe.local.response["sched_error"] = {"code": "INVALID", "data": {"fields": dict(fields)}}
	frappe.throw(next(iter(fields.values())), frappe.ValidationError)


def _options(text) -> list[str]:
	return [o.strip() for o in str(text or "").split("\n") if o.strip()]


def _children(names: list[str]) -> dict[str, dict[str, list]]:
	"""{parentfield: {rule name: [values in row order]}} for the rules `names`."""
	out: dict[str, dict[str, list]] = {field: {} for _dt, field, _v in RULE_CHILDREN}
	if not names:
		return out
	for doctype, field, value in RULE_CHILDREN:
		for row in frappe.get_all(
			doctype,
			filters={"parenttype": RULE, "parentfield": field, "parent": ("in", names)},
			fields=["parent", value],
			order_by="idx asc",
			limit=100000,
		):
			if row.get(value):
				out[field].setdefault(row.parent, []).append(row.get(value))
	return out


def _rule_rows(names: list[str] | None = None) -> list[dict]:
	"""The list rows of 44-ux §1.2 and §10 item 1, in the order the engine checks the rules: priority high to
	low, then title A to Z. Hosts by display name only (no email)."""
	filters = {"name": ("in", names)} if names is not None else {}
	if names is not None and not names:
		return []
	rules = frappe.get_all(
		RULE,
		filters=filters,
		fields=["name", "title", "disabled", "priority", "rule", "question_key", "answer_values", "last_host"],
		limit=1000,
	)
	found = [r.name for r in rules]
	kids = _children(found)
	event_names = sorted({e for rows in kids["event_types"].values() for e in rows})
	events = {
		e.name: e
		for e in frappe.get_all(
			"Scheduler Event Type",
			filters={"name": ("in", event_names or ["~"])},
			fields=["name", "title", "kind", "is_active"],
		)
	}
	keys = sorted({(r.question_key or "").strip().lower() for r in rules if r.question_key})
	questions: dict[tuple, dict] = {}
	if keys and event_names:
		for q in frappe.get_all(
			"Scheduler Event Question",
			filters={"parenttype": "Scheduler Event Type", "parent": ("in", event_names), "key": ("in", keys)},
			fields=["parent", "key", "label", "type"],
		):
			questions[(q.parent, q.key)] = q
	host_names = {h for rows in kids["hosts"].values() for h in rows} | {r.last_host for r in rules if r.last_host}
	labels = dict(
		frappe.get_all(
			"Scheduler Host",
			filters={"name": ("in", sorted(host_names) or ["~"])},
			fields=["name", "display_name"],
			as_list=True,
		)
	)
	from benchpress_scheduler.api.host import _host_photos

	photos = _host_photos(host_names)  # DR1-08: the rule editor's host list shows each host's picture
	weekdays = _rule_module().WEEKDAYS
	out = []
	for r in rules:
		listed = kids["event_types"].get(r.name, [])
		key = (r.question_key or "").strip().lower()
		question = next((questions[(e, key)] for e in listed if (e, key) in questions), None) if key else None
		days = [d for d in weekdays if d in set(kids["days"].get(r.name, []))]
		out.append(
			{
				"name": r.name,
				"title": r.title or "",
				"enabled": 0 if r.disabled else 1,
				"priority": int(r.priority or 0),
				"rule": r.rule or "",
				"event_types": [
					{
						"name": e,
						"title": events[e].title if e in events else "",
						"kind": events[e].kind if e in events else "",
						"is_active": 1 if e in events and events[e].is_active else 0,
					}
					for e in listed
				],
				"question_key": key,
				"question_label": (question.label or "") if question else "",
				"question_type": (question.type or "") if question else "",
				"answer_values": _options(r.answer_values),
				"days": days,
				"hosts": [
					{"host": h, "display_name": labels.get(h, ""), "photo": photos.get(h, "")}
					for h in kids["hosts"].get(r.name, [])
				],
				"last_host": r.last_host or "",
				"last_host_name": labels.get(r.last_host, "") if r.last_host else "",
			}
		)
	out.sort(key=lambda row: (-row["priority"], row["title"].casefold(), row["name"]))
	return out


@frappe.whitelist(methods=["GET"])
def list_assignment_rules():
	"""Every assignment rule, in the order the engine checks them (44-ux §1.2)."""
	require_role(ADMIN_ROLE)
	return _rule_rows()


@frappe.whitelist(methods=["GET"])
def get_assignment_rule_options():
	"""What the rule dialog can offer (44-ux §2.2, §10 item 1): the workspace time zone, and every round robin
	event type in title order with its team, its booking questions a rule can match on (choices as a list) and
	its rotating hosts in turn order."""
	require_role(ADMIN_ROLE)
	from benchpress_scheduler.engine.assign import workspace_zone

	mod = _rule_module()
	events = frappe.get_all(
		"Scheduler Event Type",
		filters={"kind": "Round robin"},
		fields=["name", "title", "team", "is_active", "assignment_method"],
		order_by="title asc",
		limit=1000,
	)
	names = [e.name for e in events] or ["~"]
	teams = dict(
		frappe.get_all(
			"Scheduler Team",
			filters={"name": ("in", sorted({e.team for e in events if e.team}) or ["~"])},
			fields=["name", "title"],
			as_list=True,
		)
	)
	questions: dict[str, list] = {}
	for q in frappe.get_all(
		"Scheduler Event Question",
		filters={"parenttype": "Scheduler Event Type", "parent": ("in", names), "type": ("in", RULE_QUESTION_TYPES)},
		fields=["parent", "key", "label", "type", "options"],
		order_by="idx asc",
	):
		questions.setdefault(q.parent, []).append(
			{
				"key": q.key,
				"label": q.label or "",
				"type": q.type,
				"options": _options(q.options) if q.type in mod.CHOICE_TYPES else [],
			}
		)
	rotating: dict[str, list] = {}
	for h in frappe.get_all(
		"Scheduler Event Host",
		filters={"parenttype": "Scheduler Event Type", "parent": ("in", names), "role": "Rotating"},
		fields=["parent", "host"],
		order_by="idx asc",
	):
		rotating.setdefault(h.parent, []).append(h.host)
	labels = dict(
		frappe.get_all(
			"Scheduler Host",
			filters={"name": ("in", sorted({h for rows in rotating.values() for h in rows}) or ["~"])},
			fields=["name", "display_name"],
			as_list=True,
		)
	)
	from benchpress_scheduler.api.host import _host_photos

	photos = _host_photos(h for rows in rotating.values() for h in rows)  # DR1-08
	return {
		"time_zone": workspace_zone(),
		"methods": list(mod.METHODS),
		"days": list(mod.WEEKDAYS),
		"priority_min": mod.PRIORITY_MIN,
		"priority_max": mod.PRIORITY_MAX,
		"event_types": [
			{
				"name": e.name,
				"title": e.title or "",
				"team": e.team or "",
				"team_title": teams.get(e.team, "") if e.team else "",
				"is_active": 1 if e.is_active else 0,
				"assignment_method": e.assignment_method or "Round Robin",
				"questions": questions.get(e.name, []),
				"hosts": [
					{"host": h, "display_name": labels.get(h, ""), "photo": photos.get(h, "")}
					for h in dict.fromkeys(rotating.get(e.name, []))
				],
			}
			for e in events
		],
	}


def _names_arg(value, key: str, item_key: str, errors: dict) -> list[str] | None:
	"""A list of names, or of dicts carrying `item_key` (or `name`); a wrong shape is a field error."""
	if isinstance(value, str):
		try:
			value = frappe.parse_json(value) if value.strip().startswith("[") else [value] if value.strip() else []
		except Exception:
			value = None
	if value is None:
		value = []
	if not isinstance(value, list) or len(value) > MAX_RULE_ROWS:
		errors[key] = frappe._("This list is not valid.") if not isinstance(value, list) else frappe._(
			"This list is too long."
		)
		return None
	out = []
	for item in value:
		if isinstance(item, dict):
			item = item.get(item_key) or item.get("name")
		if not isinstance(item, (str, int)) or isinstance(item, bool):
			errors[key] = frappe._("This list is not valid.")
			return None
		out.append(str(item).strip()[:140])
	return out


def _answers_arg(value, errors: dict) -> str | None:
	if value is None:
		return ""
	if isinstance(value, list):
		if len(value) > MAX_RULE_ROWS or not all(isinstance(v, (str, int)) and not isinstance(v, bool) for v in value):
			errors["answer_values"] = frappe._("This list is not valid.")
			return None
		return "\n".join(str(v) for v in value)
	if isinstance(value, (str, int)) and not isinstance(value, bool):
		return str(value)
	errors["answer_values"] = frappe._("This list is not valid.")
	return None


@frappe.whitelist(methods=["POST"])
def save_assignment_rule(rule: dict):
	"""Create a rule (no `name`) or change one (`name`). Only the keys sent change; a list sent replaces the
	list. Keys: title, enabled, priority, rule ("Round Robin" / "Load Balancing"), event_types (names), question_key,
	answer_values (list, or one per line), days (weekday names), hosts (names, in turn order). The pointer
	`last_host` is never taken from the client. Answers the list row of the saved rule."""
	require_role(ADMIN_ROLE)
	data = _dict_arg(rule, "Rule")
	if data.get("name"):
		doc = frappe.get_doc(RULE, _rule_or_404(data["name"]))
	else:
		doc = frappe.new_doc(RULE)
		doc.rule = doc.rule or "Round Robin"
	shape: dict[str, str] = {}
	for key in ("title", "question_key"):
		if key in data:
			raw = data[key]
			if raw is not None and not isinstance(raw, (str, int)):
				shape[key] = frappe._("This value is not valid.")
			else:
				doc.set(key, "" if raw is None else str(raw))
	if "rule" in data:
		doc.rule = str(data["rule"] or "")
	if "priority" in data:
		doc.priority = data["priority"]  # the doctype refuses anything but a whole number from 0 to 999
	if "enabled" in data:
		doc.disabled = 0 if data["enabled"] in (True, 1, "1", "true", "True") else 1
	if "answer_values" in data:
		answers = _answers_arg(data["answer_values"], shape)
		if answers is not None:
			doc.answer_values = answers
	for _doctype, field, value in RULE_CHILDREN:
		if field not in data:
			continue
		names = _names_arg(data[field], field, value, shape)
		if names is not None:
			doc.set(field, [{value: n} for n in names])
	errors = {**shape, **{k: m for k, m in doc.field_errors().items() if k not in shape}}
	if errors:
		_raise_fields(errors)
	try:
		doc.save() if not doc.is_new() else doc.insert()
	except frappe.DuplicateEntryError:
		frappe.clear_last_message()
		_raise_fields({"title": frappe._("Another rule has this name. Choose another.")})
	except _rule_module().RuleError as exc:  # a change between the check and the save (another admin)
		frappe.clear_last_message()
		_raise_fields(exc.fields or {exc.field or "title": str(exc)})
	return _rule_rows([doc.name])[0]


@frappe.whitelist(methods=["POST"])
def delete_assignment_rule(name: str):
	"""Delete a rule. Bookings it assigned keep their host and remember its title (the doctype's on_trash)."""
	require_role(ADMIN_ROLE)
	frappe.delete_doc(RULE, _rule_or_404(name))
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def set_assignment_rule_enabled(name: str, enabled: bool):
	"""Switch a rule on or off (44-ux §1.2, no confirmation). Off always works, even for a rule that no longer
	passes its checks (for example its event type is no longer round robin); on needs a rule that passes them,
	else INVALID with the fields. Answers the list row."""
	require_role(ADMIN_ROLE)
	doc = frappe.get_doc(RULE, _rule_or_404(name))
	on = enabled in (True, 1, "1", "true", "True")
	doc.disabled = 0 if on else 1
	errors = doc.field_errors()
	if errors and on:
		_raise_fields(errors)
	if errors:
		frappe.db.set_value(RULE, doc.name, "disabled", 1)  # a broken rule can still be switched off
	else:
		doc.save()
	return _rule_rows([doc.name])[0]
