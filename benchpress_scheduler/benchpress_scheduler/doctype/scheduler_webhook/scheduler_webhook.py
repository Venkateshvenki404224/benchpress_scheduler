import frappe
from frappe import _
from frappe.model.document import Document

from benchpress_scheduler.compat import N_
from benchpress_scheduler.engine.validation import bad, check_https_url
from benchpress_scheduler.integrations import ssrf


class SchedulerWebhook(Document):
	def validate(self):
		url = (self.url or "").strip()
		if ssrf.local_allowed() and url.startswith("http://"):
			# Local test receiver only (developer mode and scheduler_allow_local_webhooks). The SSRF guard still
			# checks the address on every delivery.
			if len(url) > 2000:
				bad(_("The URL is too long."))
			self.url = url
		else:
			self.url = check_https_url(url, N_("Webhook URL"), max_len=2000, allow_empty=False)
		if self.scope == "Team":
			if not self.team:
				bad(_("Choose a team."))
			self.event_type = None
		elif self.scope == "Event Type":
			if not self.event_type:
				bad(_("Choose an event type."))
			self.team = None
		else:
			self.team = None
			self.event_type = None
		if not self.events:
			bad(_("Choose at least one event."))
		if len({e.event for e in self.events}) != len(self.events):
			bad(_("An event is listed twice."))
		self.paused_reason = (self.paused_reason or "")[:500]
		if self.is_active:
			self.paused_reason = None
