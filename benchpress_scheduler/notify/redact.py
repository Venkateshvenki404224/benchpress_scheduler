"""No working manage link stays in the stored copy of a booking mail (SEC-05).

The invitee mail must carry the secret reschedule and cancel link (``/book/r#<token>``), but Frappe keeps every queued
mail in ``Email Queue`` for weeks. A working token there would let anyone who can read that table, or a backup, cancel
or reschedule the booking.

* Sent: ``notify/mail.py`` queues such a mail with ``redact_message_after_send``, so Frappe drops the stored body the
  moment the server takes it. Frappe commits Sent before it redacts and only logs a failed redaction, and a worker can
  die in between: this sweep redacts what it left, with the same ``EmailQueue.redact_message``.
* Error: Frappe never redacts a mail that failed for good. A System Manager may retry it from Desk for ``ERROR_GRACE``,
  so it keeps its link until then; after that the row is deleted, not redacted, because a retried redacted row would
  send the invitee an empty mail. The Failed mail job keeps its hand-off token, so the app's own Retry writes a fresh
  mail.
* Not sent yet: left alone, it still has to go out with a working link.
"""

from __future__ import annotations

from datetime import timedelta

import frappe
from frappe.email.doctype.email_queue.email_queue import REDACTED_MESSAGE
from frappe.utils import add_to_date, get_datetime, now_datetime

BOOKING = "Scheduler Booking"
ERROR_GRACE = timedelta(days=3)
BATCH = 500


def redact_booking_mail(now=None) -> int:
	"""Redact sent booking mail Frappe left readable; delete booking mail that failed more than ERROR_GRACE ago.
	Returns how many rows changed."""
	now = get_datetime(now) if now else now_datetime()
	filters = {"reference_doctype": BOOKING, "redact_message_after_send": 1}
	sent = frappe.get_all(
		"Email Queue",
		filters={**filters, "status": "Sent", "message": ("not like", f"%{REDACTED_MESSAGE}%")},
		pluck="name",
		limit=BATCH,
	)
	for name in sent:
		frappe.get_doc("Email Queue", name).redact_message()
	failed = frappe.get_all(
		"Email Queue",
		filters={**filters, "status": "Error", "modified": ("<", add_to_date(now, seconds=-ERROR_GRACE.total_seconds()))},
		pluck="name",
		limit=BATCH,
	)
	if failed:
		frappe.db.delete("Email Queue Recipient", {"parent": ("in", failed)})
		frappe.db.delete("Email Queue", {"name": ("in", failed)})
		frappe.db.commit()  # nosemgrep: a scheduled task commits its own work
	return len(sent) + len(failed)
