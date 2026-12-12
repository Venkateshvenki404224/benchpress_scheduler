"""Scheduler tasks owned by sdev (plan §9.3)."""

from __future__ import annotations

import frappe
from frappe.utils import create_batch

from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.integrations.base import log_error_redacted
from benchpress_scheduler.jobs import outbox, runner

SWEEP_LIMIT = 200
HANDOFF_BATCH = 1000


def sweep() -> list[str]:
	"""Every minute: re-enqueue Queued and Retrying jobs whose time has come, rescue Running jobs a dead worker left
	behind, follow mail waiting in the Email Queue (R-05) and re-send mail held back while email was not set up (R-09).
	Never raises."""
	_mail_steps()
	try:
		now = utcnow()
		_rescue_stale(now)
		names = frappe.get_all(
			"Scheduler Job",
			filters={"status": ["in", list(runner.RUNNABLE)], "next_try_at_utc": ["<=", now]},
			pluck="name",
			order_by="next_try_at_utc asc",
			limit=SWEEP_LIMIT,
		)
		names += frappe.get_all(
			"Scheduler Job",
			filters={"status": ["in", list(runner.RUNNABLE)], "next_try_at_utc": ["is", "not set"]},
			pluck="name",
			limit=SWEEP_LIMIT,
		)
		names = list(dict.fromkeys(names))
		outbox.enqueue_jobs(names)
		return names
	except Exception:
		log_error_redacted("Scheduler: sweep failed")
		return []


def _mail_steps() -> None:
	from benchpress_scheduler.notify import delivery

	for title, step in (("follow sent mail", delivery.sync_mail_jobs), ("re-send held mail", delivery.requeue_for_mail_setup)):
		try:
			step()
		except Exception:
			frappe.db.rollback()
			log_error_redacted(f"Scheduler: sweep could not {title}")


def _rescue_stale(now) -> None:
	cutoff = now - runner.STALE_RUNNING
	for name, attempts in frappe.get_all(
		"Scheduler Job", filters={"status": "Running", "modified": ["<", cutoff]}, fields=["name", "attempts"], as_list=True
	):
		if (attempts or 0) >= runner.MAX_ATTEMPTS:
			frappe.db.set_value("Scheduler Job", name, {"status": "Dead", "reason": "The worker stopped before the job finished."})
			runner._drop_handoff(name)
		else:
			frappe.db.set_value(
				"Scheduler Job", name,
				{"status": "Retrying", "reason": "The worker stopped before the job finished.", "next_try_at_utc": now},
			)
	frappe.db.commit()


def remove_expired_handoffs() -> int:
	"""Daily: a Failed mail job keeps its hand-off token, so Retry still sends the manage link; once the booking's link
	has expired the token goes. Finished jobs themselves are removed by Frappe's Log Settings clean-up
	(``SchedulerJob.clear_old_logs``). Returns how many tokens went. Never raises."""
	try:
		job, booking = frappe.qb.DocType("Scheduler Job"), frappe.qb.DocType("Scheduler Booking")
		names = (
			frappe.qb.from_(job)
			.join(booking)
			.on(booking.name == job.booking)
			.select(job.name)
			.where(job.status == "Failed")
			.where(job.handoff.isnotnull())
			.where(job.handoff != "")
			.where(booking.token_expires_utc < utcnow())
			.run(pluck=True)
		)
		for batch in create_batch(names, HANDOFF_BATCH):
			frappe.db.delete("__Auth", {"doctype": "Scheduler Job", "name": ("in", batch), "fieldname": "handoff"})
			frappe.db.set_value("Scheduler Job", {"name": ("in", batch)}, "handoff", None, update_modified=False)
			frappe.db.commit()  # nosemgrep: a scheduled task commits its own work
		return len(names)
	except Exception:
		frappe.db.rollback()
		log_error_redacted("Scheduler: removing expired hand-off tokens failed")
		return 0
