"""Scheduler tasks owned by sdev (plan §9.3)."""

from __future__ import annotations

from datetime import timedelta

import frappe

from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.integrations.base import log_error_redacted
from benchpress_scheduler.jobs import outbox, runner

SWEEP_LIMIT = 200
PURGE_LIMIT = 1000  # rows per batch; the purge repeats batches until nothing old is left (R-11)
PURGE_MAX_BATCHES = 500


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


def purge() -> int:
	"""Daily: remove finished jobs older than the log retention, in batches of 1000 until none is left, and drop the
	hand-off token of a Failed mail job once the booking's manage link has expired. Never raises."""
	try:
		return _purge()
	except Exception:
		log_error_redacted("Scheduler: purge failed")
		return 0


def _purge() -> int:
	now = utcnow()
	days = frappe.db.get_single_value("Scheduler Settings", "log_retention_days") or 90
	cutoff = now - timedelta(days=int(days))
	for name, expires in frappe.db.sql(
		"""select j.name, b.token_expires_utc from `tabScheduler Job` j
		join `tabScheduler Booking` b on b.name = j.booking
		where j.status = 'Failed' and j.handoff is not null and j.handoff != ''""",
	):
		if expires and expires < now:
			runner._drop_handoff(name)
	frappe.db.commit()  # nosemgrep: the hand-off clean-up above stands on its own
	removed = 0
	for _batch in range(PURGE_MAX_BATCHES):
		names = frappe.get_all(
			"Scheduler Job",
			filters={"status": ["in", ["Sent", "Skipped", "Dead", "Failed"]], "modified": ["<", cutoff]},
			pluck="name",
			limit=PURGE_LIMIT,
		)
		if not names:
			break
		frappe.db.delete("__Auth", {"doctype": "Scheduler Job", "name": ["in", names]})
		frappe.db.delete("Scheduler Job", {"name": ["in", names]})
		frappe.db.commit()  # nosemgrep: one batch at a time keeps the locks short
		removed += len(names)
		if len(names) < PURGE_LIMIT:
			break
	return removed
