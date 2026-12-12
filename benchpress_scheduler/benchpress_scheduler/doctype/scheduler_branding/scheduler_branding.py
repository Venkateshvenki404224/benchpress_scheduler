from frappe import _
from frappe.model.document import Document

from benchpress_scheduler.engine.validation import bad, check_color, plain, safe_file_url


class SchedulerBranding(Document):
	"""One record drives the host app, the booking pages and the mail (R-BRD-01)."""

	def validate(self):
		# names end up in page titles and mail subjects: no angle brackets at all
		self.organisation_name = _no_angle(plain(self.organisation_name, 80, "Organisation name", required=True))
		if not self.organisation_name:
			bad(_("Organisation name is required."))
		self.short_name = _no_angle(plain(self.short_name, 24, "Short name")) or self.organisation_name[:24]
		for field, label in (("logo", "Logo"), ("logo_dark", "Logo for dark mode"), ("favicon", "Favicon")):
			self.set(field, safe_file_url(self.get(field), label))
		self.primary_color = check_color(self.primary_color, "Primary colour")
		self.accent_color = check_color(self.accent_color, "Accent colour")
		self.email_footer_text = plain(self.email_footer_text, 500, "Email footer text", multiline=True)

	def on_update(self):
		import frappe

		from benchpress_scheduler.branding import clear_cache

		clear_cache()
		from benchpress_scheduler.notify.account_mail import sync_app_name

		sync_app_name()  # Frappe's own email subjects ("Login To {0}") use Website Settings app_name
		# a request that reads the record before this save commits would cache the old values again
		frappe.db.after_commit.add(clear_cache)


def _no_angle(text: str) -> str:
	return " ".join(text.replace("<", "").replace(">", "").split())
