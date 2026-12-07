import frappe
from frappe import _
from frappe.model.document import Document

from benchpress_scheduler.engine.validation import (
	bad,
	check_slug,
	is_privileged,
	plain,
	safe_file_url,
)

MAX_MEMBERS = 200


class SchedulerTeam(Document):
	def validate(self):
		self._protect_fields()
		self.title = plain(self.title, 140, "Title", required=True)
		self.slug = check_slug(self.slug, "Slug", reserved=True)
		self.description = plain(self.description, 2000, "Description", multiline=True)
		self.logo = safe_file_url(self.logo, "Logo")
		if frappe.db.exists("Scheduler Team", {"slug": self.slug, "name": ("!=", self.name)}):
			bad(_("This slug is already taken."))
		self._check_members()
		self._protect_members()
		self._removed = self._removed_hosts()
		self._check_removal_keeps_types_valid()

	def _removed_hosts(self) -> set:
		if self.is_new():
			return set()
		before = set(frappe.get_all("Scheduler Team Member", filters={"parent": self.name, "parenttype": "Scheduler Team"}, pluck="host"))
		return before - {r.host for r in self.members or []}

	def _check_removal_keeps_types_valid(self):
		"""Dropping a member also drops their rows in the team's event types; refuse when that would leave
		a Collective or Round robin type with no host (or no rotating host) and name those types."""
		if not self._removed:
			return
		broken = []
		for ev in frappe.get_all("Scheduler Event Type", filters={"owner_kind": "Team", "team": self.name}, fields=["name", "title", "kind"]):
			if ev.kind not in ("Collective", "Round robin"):
				continue
			rows = frappe.get_all("Scheduler Event Host", filters={"parent": ev.name, "parenttype": "Scheduler Event Type"}, fields=["host", "role"])
			keep = [r for r in rows if r.host not in self._removed]
			if len(keep) == len(rows):
				continue
			if not keep or (ev.kind == "Round robin" and not any(r.role == "Rotating" for r in keep)):
				broken.append(ev.title or ev.name)
		if broken:
			bad(_("This host cannot be removed: it is the last {0} of: {1}. Change those event types first.").format(
				_("host"), ", ".join(broken)))

	def _drop_event_host_rows(self):
		removed = getattr(self, "_removed", None)
		if not removed:
			return
		evs = frappe.get_all("Scheduler Event Type", filters={"owner_kind": "Team", "team": self.name}, pluck="name")
		if evs:
			frappe.db.delete("Scheduler Event Host", {"parent": ("in", evs), "parenttype": "Scheduler Event Type", "host": ("in", list(removed))})
		self._removed = set()

	def on_update(self):
		self._drop_event_host_rows()
		if not self.is_new() and self.has_value_changed("slug"):
			from benchpress_scheduler.benchpress_scheduler.doctype.scheduler_event_type.scheduler_event_type import (
				refresh_route_keys,
			)

			refresh_route_keys({"team": self.name})

	def _protect_fields(self):
		if is_privileged():
			return
		if self.is_new():
			self.is_demo = 0
		elif int(frappe.db.get_value(self.doctype, self.name, "is_demo") or 0) != int(self.is_demo or 0):
			bad(_("This value cannot be changed."))

	def _protect_members(self):
		"""Only an admin changes who is in a team and who manages it (SEC-03). A team manager edits the name,
		description and the team's event types; adding a host would publish that host's calendar without consent."""
		if self.is_new() or is_privileged():
			return
		saved = frappe.get_all(
			"Scheduler Team Member", filters={"parent": self.name, "parenttype": self.doctype}, fields=["host", "is_manager"]
		)
		before = {(r.host, int(r.is_manager or 0)) for r in saved}
		after = {(r.host, int(r.is_manager or 0)) for r in self.members or []}
		if before != after or len(self.members or []) != len(saved):
			frappe.throw(_("Only an admin can change the members of a team."), frappe.PermissionError)

	def _check_members(self):
		rows = self.members or []
		if len(rows) > MAX_MEMBERS:
			bad(_("A team can have at most {0} members.").format(MAX_MEMBERS))
		seen = set()
		for row in rows:
			if not row.host or not frappe.db.exists("Scheduler Host", row.host):
				bad(_("Row {0}: host not found.").format(row.idx))
			if row.host in seen:
				bad(_("Row {0}: this host is already in the team.").format(row.idx))
			seen.add(row.host)
