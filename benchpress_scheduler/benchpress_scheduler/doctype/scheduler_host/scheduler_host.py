import frappe
from frappe import _
from frappe.model.document import Document

from benchpress_scheduler.engine.validation import (
	bad,
	check_slug,
	check_timezone,
	is_privileged,
	plain,
	safe_file_url,
)


class SchedulerHost(Document):
	"""A person who can be booked. This row is also the lock row for bookings (plan §2.6)."""

	def validate(self):
		self._protect_fields()
		self.slug = check_slug(self.slug, "Slug", reserved=True)
		self.display_name = plain(self.display_name, 140, "Display name", required=True)
		self.bio = plain(self.bio, 2000, "Bio", multiline=True)
		self.photo = safe_file_url(self.photo, "Photo")
		self.timezone = check_timezone(self.timezone, "Time zone")
		if (self.time_format or "") not in ("", "12 h", "24 h"):
			bad(_("Time format must be 12 h or 24 h."))
		self._check_unique()
		self._check_user()
		self._check_default_schedule()

	def on_update(self):
		if not self.is_new() and self.has_value_changed("slug"):
			from benchpress_scheduler.benchpress_scheduler.doctype.scheduler_event_type.scheduler_event_type import (
				refresh_route_keys,
			)

			refresh_route_keys({"host": self.name})
		_clear_branding_cache()

	def _protect_fields(self):
		"""A host can edit their profile, not who they are or whether they are active (plan §2.4-3)."""
		if is_privileged():
			return
		if self.is_new():
			self.is_demo = 0
			return
		old = frappe.db.get_value(
			self.doctype, self.name, ["user", "is_active", "is_demo"], as_dict=True
		)
		if (old.user or "") != (self.user or ""):
			bad(_("You cannot change the user of a host."))
		if int(old.is_active or 0) != int(self.is_active or 0):
			bad(_("Only an admin can activate or deactivate a host."))
		if int(old.is_demo or 0) != int(self.is_demo or 0):
			bad(_("This value cannot be changed."))

	def _check_unique(self):
		if frappe.db.exists("Scheduler Host", {"slug": self.slug, "name": ("!=", self.name)}):
			bad(_("This slug is already taken."))
		if frappe.db.exists("Scheduler Host", {"user": self.user, "name": ("!=", self.name)}):
			bad(_("This user already has a host profile."))

	def _check_user(self):
		if not self.user or not frappe.db.exists("User", self.user):
			bad(_("User not found."))

	def _check_default_schedule(self):
		if not self.default_schedule:
			return
		owner = frappe.db.get_value("Scheduler Schedule", self.default_schedule, "host")
		if owner != self.name:
			bad(_("The default schedule must belong to this host."))


def _clear_branding_cache():
	# nothing cached for hosts yet; kept as one place to hook in
	return None
