"""Outbox row and integration log (plan §2.3). Written by benchpress_scheduler.jobs only."""

import frappe
from frappe.model.document import Document
from frappe.utils import add_to_date, cint, now_datetime

STATUSES = ("Queued", "Running", "Sending", "Sent", "Skipped", "Failed", "Retrying", "Dead")  # Sending: mail handed to the Email Queue
FINISHED = ("Sent", "Skipped", "Dead")
# What the activity log clean-up may remove: never a job still Queued, Running, Sending or Retrying
CLEARABLE = ("Sent", "Skipped", "Dead", "Failed")
RETENTION_DAYS = 7
CLEAR_BATCH = 1000
CLEAR_MAX_BATCHES = 500


class SchedulerJob(Document):
	def validate(self):
		# Keep the log small and clean whatever a caller passes in.
		self.reason = (self.reason or "")[:500]
		self.response_excerpt = (self.response_excerpt or "")[:500]

	@staticmethod
	def clear_old_logs(days: int = RETENTION_DAYS) -> int:
		"""Frappe's daily Log Settings clean-up (hooks.py default_log_clearing_doctypes). Removes the finished jobs not
		changed for `days`, in batches with a commit each, so the locks stay short. Returns how many."""
		cutoff = add_to_date(now_datetime(), days=-(cint(days) or RETENTION_DAYS))
		removed = 0
		for _batch in range(CLEAR_MAX_BATCHES):
			names = frappe.get_all(
				"Scheduler Job",
				filters={"status": ("in", list(CLEARABLE)), "modified": ("<", cutoff)},
				pluck="name",
				limit=CLEAR_BATCH,
			)
			if not names:
				break
			frappe.db.delete("__Auth", {"doctype": "Scheduler Job", "name": ("in", names)})
			frappe.db.delete("Scheduler Job", {"name": ("in", names)})
			frappe.db.commit()  # nosemgrep: one batch at a time keeps the locks short
			removed += len(names)
			if len(names) < CLEAR_BATCH:
				break
		return removed


def set_log_retention(days) -> None:
	"""The Scheduler Job row of Frappe's Log Settings: the `days` its daily clean-up passes to `clear_old_logs`."""
	days = cint(days) or RETENTION_DAYS
	log_settings = frappe.get_single("Log Settings")
	if any(row.ref_doctype == "Scheduler Job" and row.days == days for row in log_settings.logs_to_clear):
		return
	log_settings.register_doctype("Scheduler Job", days)
	log_settings.save(ignore_permissions=True)


def on_doctype_update():
	"""Composite indexes (setup/install.py COMPOSITE_INDEXES); Frappe runs this when the DocType is installed or changes."""
	from benchpress_scheduler.setup.install import add_indexes_of

	add_indexes_of("Scheduler Job")
