"""Outbox row and integration log (plan §2.3). Written by benchpress_scheduler.jobs only."""

from frappe.model.document import Document

STATUSES = ("Queued", "Running", "Sending", "Sent", "Skipped", "Failed", "Retrying", "Dead")  # Sending: mail handed to the Email Queue
FINISHED = ("Sent", "Skipped", "Dead")


class SchedulerJob(Document):
	def validate(self):
		# Keep the log small and clean whatever a caller passes in.
		self.reason = (self.reason or "")[:500]
		self.response_excerpt = (self.response_excerpt or "")[:500]
