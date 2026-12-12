from frappe.model.document import Document


class SchedulerBookingReminder(Document):
	pass


def on_doctype_update():
	"""Composite indexes (setup/install.py COMPOSITE_INDEXES); Frappe runs this when the DocType is installed or changes."""
	from benchpress_scheduler.setup.install import add_indexes_of

	add_indexes_of("Scheduler Booking Reminder")
