from frappe.model.document import Document


class SchedulerBookingHistory(Document):
	"""Append-only. The parent booking refuses edits and deletes of saved rows."""

	pass
