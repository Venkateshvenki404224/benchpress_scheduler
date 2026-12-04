from frappe import _
from frappe.model.document import Document

from benchpress_scheduler.engine.validation import bad, plain


class SchedulerIntegrationSettings(Document):
	def validate(self):
		if self.zoho_dc not in ("com", "in", "eu"):
			bad(_("Choose a Zoho data centre."))
		self.zoho_client_id = plain(self.zoho_client_id, 200, "Zoho client id")
		self.crm_lead_source = plain(self.crm_lead_source or "Benchpress Scheduler", 100, "Lead source")
		if self.crm_record_type not in ("Lead", "Contact", "Contact and Account"):
			bad(_("Create the record as a Lead, a Contact, or a Contact and Account."))
		if self.crm_cancel_action not in ("Mark cancelled", "Do nothing"):
			bad(_("Choose what happens when a booking is cancelled."))
		self.crm_trigger_workflows = 1 if self.crm_trigger_workflows else 0
