import frappe
from frappe import _
from frappe.model.document import Document

from benchpress_scheduler.engine.validation import (
	bad,
	check_https_url,
	check_timezone,
	int_in,
	plain,
)

import re
from urllib.parse import urlsplit

_ORIGIN_RE = re.compile(r"^https://[A-Za-z0-9.-]+(:\d{1,5})?$|^http://(localhost|[A-Za-z0-9-]+\.localhost)(:\d{1,5})?$")


class SchedulerSettings(Document):
	def validate(self):
		self.default_timezone = check_timezone(self.default_timezone or "UTC", "Default time zone")
		if self.week_start not in ("Monday", "Sunday", "Saturday"):
			bad(_("Choose the first day of the week."))
		if self.time_format not in ("12 h", "24 h"):
			bad(_("Time format must be 12 h or 24 h."))
		self.default_min_notice_minutes = int_in(self.default_min_notice_minutes, 0, 525600, "Default minimum notice", default=60)
		self.default_window_days = int_in(self.default_window_days, 1, 730, "Default booking window", default=30)
		self.pending_expiry_hours = int_in(self.pending_expiry_hours, 1, 720, "Pending request expiry", default=48)
		self.log_retention_days = int_in(self.log_retention_days, 1, 90, "Activity log retention", default=7)
		url = check_https_url(self.jitsi_base_url or "https://meet.jit.si", "Jitsi base URL", max_len=200, allow_empty=False)
		parts = urlsplit(url)
		if parts.query or parts.fragment:
			bad(_("Jitsi base URL cannot have a query or fragment."))
		self.jitsi_base_url = url.rstrip("/")
		self.privacy_policy_url = check_https_url(self.privacy_policy_url, "Privacy policy URL", max_len=500, allow_path=True)
		self.consent_text = plain(self.consent_text, 1000, "Consent text", multiline=True)
		self.embed_allowed_origins = self._origins(self.embed_allowed_origins)
		self.show_powered_by = 1 if self.show_powered_by else 0
		self.turnstile_site_key = (self.turnstile_site_key or "").strip()
		if self.turnstile_site_key and not re.match(r"^[A-Za-z0-9_-]{1,100}$", self.turnstile_site_key):
			bad(_("The Turnstile site key is not valid."))

	def on_update(self):
		frappe.cache.delete_value("benchpress_scheduler:settings")

	def _origins(self, value) -> str:
		lines = [line.strip().rstrip("/") for line in (value or "").splitlines() if line.strip()]
		if len(lines) > 20:
			bad(_("List at most 20 websites."))
		for line in lines:
			if not _ORIGIN_RE.match(line):
				bad(_("{0} is not a website address. Use https://example.com without a path.").format(line[:80]))
		return "\n".join(dict.fromkeys(lines))
