import re

import frappe
from frappe import _
from frappe.model.document import Document

from benchpress_scheduler.engine.validation import (
	bad,
	check_color,
	check_location,
	check_slug,
	int_in,
	is_privileged,
	plain,
)

KINDS = ("One-on-one", "Group", "Collective", "Round robin")
LOCATIONS = ("Jitsi", "Custom link", "Phone", "In person", "Google Meet", "Zoho Meeting")
ALWAYS_SELECTABLE = ("Jitsi", "Custom link", "Phone", "In person")
QUESTION_TYPES = ("short text", "long text", "email", "phone", "dropdown", "radio", "checkboxes", "checkbox")
CHOICE_TYPES = ("dropdown", "radio", "checkboxes")
KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
MAX_QUESTIONS = 20
MAX_OPTIONS = 50
MAX_REMINDERS = 5
MAX_HOSTS = 50  # owner, 12 Dec 2026: 50 hosts, the same as an assignment rule
PROTECTED = ("owner_kind", "host", "team", "route_key", "is_demo")
ASSIGNMENT_METHODS = ("Round Robin", "Load Balancing")


class SchedulerEventType(Document):
	def validate(self):
		self._protect_fields()
		self.title = plain(self.title, 140, "Title", required=True)
		self.description = plain(self.description, 4000, "Description", multiline=True)
		self._check_owner()
		self._check_slug()
		self.route_key = self._compute_route_key()
		self._check_route_unique()
		self.color = check_color(self.color or "#4361EE", "Colour")
		if self.kind not in KINDS:
			bad(_("Choose a kind."))
		if self.owner_kind == "Team" and self.kind in ("One-on-one", "Group"):
			bad(_("A team event type must be Round robin or Collective. One-on-one and Group belong to a person."))
		self.duration_minutes = int_in(self.duration_minutes, 5, 720, "Duration")
		self.buffer_before_min = self._buffer(self.buffer_before_min, "Buffer before")
		self.buffer_after_min = self._buffer(self.buffer_after_min, "Buffer after")
		notice_default, window_default = _workspace_defaults()
		self.min_notice_minutes = int_in(
			self.min_notice_minutes if self.min_notice_minutes not in (None, "") else None, 0, 525600, "Minimum notice", default=notice_default
		)
		self.window_days = int_in(self.window_days if self.window_days not in (None, "") else None, 1, 730, "Booking window", default=window_default)
		self.max_per_day = int_in(self.max_per_day, 0, 1000, "Most bookings per day", default=0)
		self.max_per_week = int_in(self.max_per_week, 0, 5000, "Most bookings per week", default=0)
		self.seats = int_in(self.seats, 1, 500, "Seats", default=10)
		self.per_email_active_cap = int_in(self.per_email_active_cap, 1, 50, "Active bookings per email", default=3)
		self._check_schedule()
		self._check_location()
		self._check_hosts()
		self._check_assignment()
		self._check_questions()
		self._check_reminders()

	def on_trash(self):
		"""An assignment rule no longer covers a deleted event type (its row goes, the rule stays)."""
		frappe.db.delete(
			"Scheduler Assignment Rule Event Type",
			{"parenttype": "Scheduler Assignment Rule", "event_type": self.name},
		)

	# -- assignment (assignment rules plan §3)
	def _check_assignment(self):
		"""`assignment_method` is how a round robin type picks a host when no assignment rule does.
		`rr_last_host` is its Round Robin pointer: only the engine moves it (frappe.db.set_value inside the
		booking lock), so a save keeps the stored value whatever the client sent."""
		if self.assignment_method not in ASSIGNMENT_METHODS:
			if self.assignment_method:
				bad(_("Choose how the host is picked."))
			self.assignment_method = "Round Robin"
		if self.is_new():
			self.rr_last_host = None
		else:
			self.rr_last_host = frappe.db.get_value(self.doctype, self.name, "rr_last_host")

	# -- protection (plan §2.4-3)
	def _protect_fields(self):
		if is_privileged():
			return
		if self.is_new():
			self.is_demo = 0
			return
		old = frappe.db.get_value(self.doctype, self.name, list(PROTECTED), as_dict=True)
		for field in PROTECTED:
			before, after = old.get(field), self.get(field)
			if field == "is_demo":
				before, after = int(before or 0), int(after or 0)
			else:
				before, after = before or "", after or ""
			if before != after:
				bad(_("You cannot change this after the event type is created."))

	def _check_owner(self):
		if self.owner_kind == "Host":
			if not self.host or not frappe.db.exists("Scheduler Host", self.host):
				bad(_("Choose the host this event type belongs to."))
			self.team = None
		elif self.owner_kind == "Team":
			if not self.team or not frappe.db.exists("Scheduler Team", self.team):
				bad(_("Choose the team this event type belongs to."))
			self.host = None
		else:
			bad(_("Choose who owns this event type."))

	def _check_slug(self):
		slug = (self.slug or "").strip().lower()
		if not slug:
			base = re.sub(r"[^a-z0-9]+", "-", (self.title or "").lower()).strip("-")[:40] or "event"
			if len(base) < 3:
				base = (base + "-event")[:40]
			slug, n = base, 2
			while self._slug_taken(slug):
				slug = f"{base[:44]}-{n}"
				n += 1
		self.slug = check_slug(slug, "Slug")
		if self._slug_taken(self.slug):
			bad(_("You already have an event type with this slug."))

	def _slug_taken(self, slug: str) -> bool:
		owner = {"host": self.host} if self.owner_kind == "Host" else {"team": self.team}
		return bool(
			frappe.db.exists("Scheduler Event Type", {**owner, "slug": slug, "name": ("!=", self.name)})
		)

	def _compute_route_key(self) -> str:
		"""`h/<host-slug>/<slug>` or `t/<team-slug>/<slug>`; always computed here."""
		if self.owner_kind == "Host":
			return f"h/{frappe.db.get_value('Scheduler Host', self.host, 'slug')}/{self.slug}"
		return f"t/{frappe.db.get_value('Scheduler Team', self.team, 'slug')}/{self.slug}"

	def _check_route_unique(self):
		if frappe.db.exists("Scheduler Event Type", {"route_key": self.route_key, "name": ("!=", self.name)}):
			bad(_("This link is already used by another event type."))

	def _buffer(self, value, label):
		number = int_in(value, 0, 120, label, default=0)
		if number % 5:
			bad(_("{0} must be a multiple of 5 minutes.").format(_(label)))
		return number

	def _check_schedule(self):
		if not self.schedule:
			return
		if self.owner_kind != "Host":
			self.schedule = None
			return
		if frappe.db.get_value("Scheduler Schedule", self.schedule, "host") != self.host:
			bad(_("Choose one of your own schedules."))

	def _check_location(self):
		if self.location_type not in LOCATIONS:
			bad(_("Choose a location."))
		changed = self.is_new() or self.has_value_changed("location_type")
		if changed and self.location_type not in ALWAYS_SELECTABLE:
			if self.location_type not in _selectable_locations(self._acting_host()):
				bad(_("This location is not available. Connect the account first."))
		self.location_value = check_location(self.location_type, self.location_value)
		if self.fallback_location not in ("None", "Jitsi", "", None):
			bad(_("Choose a fallback location."))
		self.fallback_location = self.fallback_location or "None"

	def _acting_host(self):
		if self.owner_kind == "Host":
			return self.host
		return frappe.db.get_value("Scheduler Host", {"user": frappe.session.user}, "name")

	def _check_hosts(self):
		rows = self.hosts or []
		if len(rows) > MAX_HOSTS:
			bad(_("An event type can have at most {0} hosts.").format(MAX_HOSTS))
		if self.owner_kind != "Team":
			if rows:
				bad(_("Only team event types have a host list."))
			return
		members = set(frappe.get_all("Scheduler Team Member", filters={"parent": self.team, "parenttype": "Scheduler Team"}, pluck="host"))
		seen = set()
		for row in rows:
			if row.host in seen:
				bad(_("Row {0}: this host is already listed.").format(row.idx))
			seen.add(row.host)
			if row.host not in members:
				bad(_("Row {0}: this host is not in the team.").format(row.idx))
			row.weight = int_in(row.weight, 1, 1000, "Weight", default=100)
			if row.priority not in ("High", "Medium", "Low"):
				row.priority = "Medium"
			if row.role not in ("Fixed", "Rotating"):
				bad(_("Row {0}: choose Fixed or Rotating.").format(row.idx))
		if self.kind in ("Collective", "Round robin") and not rows:
			bad(_("Add at least one host."))
		if self.kind == "Round robin" and not any(r.role == "Rotating" for r in rows):
			bad(_("A round robin event type needs at least one rotating host."))

	def _check_questions(self):
		rows = self.questions or []
		if len(rows) > MAX_QUESTIONS:
			bad(_("An event type can have at most {0} questions.").format(MAX_QUESTIONS))
		keys = set()
		for row in rows:
			row.key = (row.key or "").strip().lower()
			if not KEY_RE.match(row.key):
				bad(_("Row {0}: the key must start with a letter and use lower-case letters, digits and underscores.").format(row.idx))
			if row.key in keys:
				bad(_("Row {0}: this key is used twice.").format(row.idx))
			keys.add(row.key)
			row.label = plain(row.label, 140, "Question", required=True)
			if row.type not in QUESTION_TYPES:
				bad(_("Row {0}: choose a question type.").format(row.idx))
			if row.type in CHOICE_TYPES:
				options = [plain(o, 100, "Option") for o in (row.options or "").split("\n")]
				options = [o for o in options if o]
				if not options:
					bad(_("Row {0}: add at least one option.").format(row.idx))
				if len(options) > MAX_OPTIONS:
					bad(_("Row {0}: at most {1} options.").format(row.idx, MAX_OPTIONS))
				if len(set(options)) != len(options):
					bad(_("Row {0}: options must be different.").format(row.idx))
				row.options = "\n".join(options)
			else:
				row.options = ""

	def _check_reminders(self):
		rows = self.reminders or []
		if len(rows) > MAX_REMINDERS:
			bad(_("An event type can have at most {0} reminders.").format(MAX_REMINDERS))
		seen = set()
		for row in rows:
			row.minutes_before = int_in(row.minutes_before, 5, 10080, "Minutes before")
			if row.recipient not in ("Invitee", "Host", "Both"):
				bad(_("Row {0}: choose who gets the reminder.").format(row.idx))
			pair = (row.minutes_before, row.recipient)
			if pair in seen:
				bad(_("Row {0}: this reminder is listed twice.").format(row.idx))
			seen.add(pair)


def _workspace_defaults() -> tuple[int, int]:
	"""Workspace default minimum notice (minutes) and booking window (days) for event types that leave them empty (R-WS-02)."""
	try:
		row = frappe.db.get_singles_dict("Scheduler Settings") or {}
	except Exception:
		row = {}

	def pick(key, low, high, fallback):
		try:
			n = int(row.get(key))
		except (TypeError, ValueError):
			return fallback
		return n if low <= n <= high else fallback

	return pick("default_min_notice_minutes", 0, 525600, 60), pick("default_window_days", 1, 730, 30)


def _selectable_locations(host) -> set[str]:
	"""Location types `host` may pick, from sdev's integrations.state (plan §3.8). Until that module
	exists only the credential-free types are offered."""
	try:
		from benchpress_scheduler.integrations import state

		options = state.location_options(host)
	except Exception:
		return set(ALWAYS_SELECTABLE)
	return {o.get("type") for o in options or [] if o.get("selectable")} | set(ALWAYS_SELECTABLE)


def refresh_route_keys(filters: dict):
	"""Recompute `route_key` after a host or team slug changed."""
	for row in frappe.get_all(
		"Scheduler Event Type", filters=filters, fields=["name", "owner_kind", "host", "team", "slug"]
	):
		if row.owner_kind == "Host":
			prefix = f"h/{frappe.db.get_value('Scheduler Host', row.host, 'slug')}"
		else:
			prefix = f"t/{frappe.db.get_value('Scheduler Team', row.team, 'slug')}"
		frappe.db.set_value(
			"Scheduler Event Type", row.name, "route_key", f"{prefix}/{row.slug}", update_modified=False
		)
