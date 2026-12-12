"""Whether booking mail really left the site (R-05), and mail held back because email was not set up (R-09).

A mail job hands its message to Frappe's Email Queue and waits there as ``Sending``. The mail is sent as soon as
the job commits (``notify/mail.py``, ``_send_after_commit``), and ``sync_mail_job`` then copies the answer onto that
job.
A mail the server did not take on that first try stays in the queue: Frappe retries it in the background and, after
its retry limit, marks the row ``Error`` (only Desk shows that). ``sync_mail_jobs`` copies the queue's answer back
onto the waiting jobs every minute:

* queue row Sent: the job is Sent and its hand-off token is dropped;
* queue row Error: the job is Failed with the mail server's reason, keeps its token so Retry sends the link again,
  and counts in the dashboard and health warnings;
* queue row gone before it was sent: the job is Failed;
* a Failed job whose queue row a System Manager re-sent from Desk becomes Sent.

The Email Queue copy itself is left alone here: Frappe drops the body of a sent invitee mail
(``redact_message_after_send``); ``redact.py`` redacts what Frappe left and deletes one that failed for good once
its retry grace is over.

``requeue_for_mail_setup`` puts the "Email is not set up" mail jobs of bookings that are still to come back in the
queue as soon as an outgoing account exists. The mail handler checks the booking again when they run (R-01).
"""

from __future__ import annotations

from datetime import timedelta

import frappe

from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.integrations.base import redact_text

JOB = "Scheduler Job"
QUEUE_PREFIX = "Email Queue "
BATCH = 500
RESENT_WINDOW = timedelta(days=3)  # how long a Failed job follows its queue row (a System Manager may re-send it)
FAILED_CODE = "mail_failed"
NOT_SET_UP_CODE = "no_outgoing_email"
SENT_REASON = "The email server took this email."
SETUP_WINDOW = timedelta(days=30)


def queue_ref(queue_name: str) -> str:
	return QUEUE_PREFIX + queue_name


def _error_line(text: str) -> str:
	"""The last non-empty line of the queue's error (a traceback ends with the SMTP answer), redacted."""
	lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
	return redact_text(lines[-1] if lines else "")[:200]


def _rows(statuses: tuple, since=None, job: str | None = None) -> list:
	J, Q = frappe.qb.DocType(JOB), frappe.qb.DocType("Email Queue")
	from frappe.query_builder.functions import Concat

	query = (
		frappe.qb.from_(J)
		.left_join(Q)
		.on(J.response_excerpt == Concat(QUEUE_PREFIX, Q.name))
		.select(J.name, J.status, J.reason, Q.name.as_("queue"), Q.status.as_("queue_status"), Q.error)
		.where(J.kind == "mail")
		.where(J.status.isin(list(statuses)))
		.where(J.response_excerpt.like(QUEUE_PREFIX + "%"))
		.limit(BATCH)
	)
	if since is not None:
		query = query.where(J.modified >= since).where(J.reason.like(FAILED_CODE + ":%"))
	if job is not None:
		query = query.where(J.name == job)
	return query.run(as_dict=True)


def _sent(name: str) -> None:
	from benchpress_scheduler.jobs import runner

	frappe.db.set_value(JOB, name, {"status": "Sent", "reason": SENT_REASON, "next_try_at_utc": None})
	runner._drop_handoff(name)


def _failed(name: str, why: str) -> None:
	frappe.db.set_value(JOB, name, {"status": "Failed", "reason": f"{FAILED_CODE}: {why}"[:500], "next_try_at_utc": None})


def _apply(r, out: dict) -> None:
	"""Copy one waiting job's queue answer onto the job (a Sending row of ``_rows``)."""
	if r.queue_status in ("Sent", "Partially Sent"):
		_sent(r.name)
		out["sent"] += 1
	elif r.queue_status == "Error":
		why = _error_line(r.error)
		_failed(r.name, "The email server did not take this email." + (f" {why}" if why else ""))
		out["failed"] += 1
	elif not r.queue:
		_failed(r.name, "The email was removed from the queue before it was sent.")
		out["failed"] += 1


def sync_mail_job(name: str) -> dict:
	"""``sync_mail_jobs`` for one job, run right after its mail was sent (``notify/mail.py`` sends at once), so the
	Activity log reads Sent without waiting for the minute sweep. A row still waiting is left to the sweep. Commits."""
	out = {"sent": 0, "failed": 0}
	for r in _rows(("Sending",), job=name):
		_apply(r, out)
	frappe.db.commit()  # nosemgrep: runs after the job's own commit, from an after-commit hook
	return out


def sync_mail_jobs(now=None) -> dict:
	"""Copy the Email Queue's answer onto waiting mail jobs. Returns the counts. Commits."""
	now = now or utcnow()
	out = {"sent": 0, "failed": 0}
	for r in _rows(("Sending",)):
		_apply(r, out)
	for r in _rows(("Failed",), since=now - RESENT_WINDOW):
		if r.queue_status in ("Sent", "Partially Sent"):
			_sent(r.name)
			out["sent"] += 1
	frappe.db.commit()  # nosemgrep: a scheduled task commits its own work
	return out


def requeue_for_mail_setup(now=None) -> list[str]:
	"""Mail jobs that failed only because email was not set up, of bookings still to come, go back in the queue once
	an outgoing account exists. Returns their names."""
	from benchpress_scheduler.api._common import email_ready
	from benchpress_scheduler.engine.limits import ACTIVE
	from benchpress_scheduler.jobs import outbox

	now = now or utcnow()
	J, B = frappe.qb.DocType(JOB), frappe.qb.DocType("Scheduler Booking")
	waiting = (
		frappe.qb.from_(J)
		.join(B)
		.on(B.name == J.booking)
		.select(J.name)
		.where(J.kind == "mail")
		.where(J.status == "Failed")
		.where(J.reason.like(NOT_SET_UP_CODE + ":%"))
		.where(J.modified >= now - SETUP_WINDOW)
		.where(B.status.isin(list(ACTIVE)))
		.where(B.end_utc > now)
		.limit(BATCH)
		.run(pluck=True)
	)
	if not waiting or not email_ready():
		return []
	names = [n for n in waiting if outbox.retry(n).get("queued")]
	frappe.db.commit()  # nosemgrep: the jobs are enqueued after this commit
	return names


def on_email_account_change(doc, method=None) -> None:
	"""Email Account saved: an outgoing account may exist now. Never fails the save. Nothing is queued while the demo
	loads or when no mail waits for an account."""
	if not doc.get("enable_outgoing") or frappe.flags.get("in_demo_load"):
		return
	try:
		if frappe.db.exists(JOB, {"kind": "mail", "status": "Failed", "reason": ("like", NOT_SET_UP_CODE + ":%")}):
			frappe.db.after_commit.add(_requeue_after_commit)
	except Exception:
		pass


def _requeue_after_commit() -> None:
	try:
		frappe.enqueue("benchpress_scheduler.notify.delivery.requeue_for_mail_setup", queue="short", enqueue_after_commit=False)
	except Exception:
		from benchpress_scheduler.integrations.base import log_error_redacted

		log_error_redacted("Scheduler: could not queue the mail re-send")
