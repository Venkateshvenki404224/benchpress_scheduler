"""Remove the manage link from the stored copy of a booking mail once it is sent (SEC-05).

The invitee mail must carry the secret reschedule and cancel link (``/book/r#<token>``), but Frappe keeps every
queued mail in ``Email Queue`` for weeks. A working token there would let anyone who can read that table, or a
backup, cancel or reschedule the booking. So once a booking mail is sent, the copy in Email Queue gets the link
without its token. The invitee's own mail is not changed.

* Sent rows are cleaned on the next 5-minute run. A watermark in the cache (the newest ``modified`` handled, with a
  10 minute overlap) keeps each run short; without it the run looks back 31 days, past Frappe's queue retention.
* Rows in Error are cleaned once they are older than ``ERROR_GRACE``: until then a System Manager may still retry
  them from Desk and the invitee needs a working link.
* Rows not yet sent are left alone.

The message is parsed as MIME, so a token split by a quoted-printable soft line break is still found."""

from __future__ import annotations

import email
import re
from datetime import timedelta
from email import policy
from email.charset import QP, Charset

import frappe
from frappe.utils import get_datetime, now_datetime

BOOKING = "Scheduler Booking"
MANAGE_LINK_RE = re.compile(r"/book/r#[A-Za-z0-9_-]+")
REDACTED = "/book/r"
ERROR_GRACE = timedelta(days=3)
LOOKBACK = timedelta(days=31)
OVERLAP = timedelta(minutes=10)
BATCH = 500
WATERMARK_KEY = "benchpress_scheduler:redact_mail_mark"


def utf8_charset() -> Charset:
	"""UTF-8 with quoted-printable bodies, as Frappe writes its mail. Built here: Frappe 16.55 removed
	``frappe.email.email_body.get_utf8_charset``, and importing it failed this whole task on such a site."""
	charset = Charset("utf-8")
	charset.header_encoding = QP
	charset.body_encoding = QP
	return charset


def redact_message(raw: str) -> str:
	"""`raw` with every manage link token removed from its text parts. Returns `raw` itself when there is none."""
	if not raw:
		return raw
	msg = email.message_from_string(raw)
	changed = False
	for part in msg.walk():
		if part.is_multipart() or part.get_content_maintype() != "text":
			continue
		body = part.get_payload(decode=True)
		if body is None:
			continue
		text = body.decode(part.get_content_charset() or "utf-8", "replace")
		clean = MANAGE_LINK_RE.sub(REDACTED, text)
		if clean == text:
			continue
		del part["Content-Transfer-Encoding"]
		part.set_payload(clean, charset=utf8_charset())
		changed = True
	return msg.as_string(policy=policy.SMTP) if changed else raw


def has_manage_link(raw: str) -> bool:
	"""True when any text part of the mail holds a manage link with its token."""
	if not raw:
		return False
	for part in email.message_from_string(raw).walk():
		if part.is_multipart() or part.get_content_maintype() != "text":
			continue
		body = part.get_payload(decode=True) or b""
		if MANAGE_LINK_RE.search(body.decode(part.get_content_charset() or "utf-8", "replace")):
			return True
	return False


def _clean(rows) -> int:
	done = 0
	for row in rows:
		new = redact_message(row.message or "")
		if new != (row.message or ""):
			frappe.db.set_value("Email Queue", row.name, "message", new, update_modified=False)
			done += 1
	return done


def redact_sent_booking_mail(now=None) -> int:
	"""Clean the stored copies of sent booking mails. Returns how many rows were changed."""
	now = get_datetime(now) if now else now_datetime()
	mark = frappe.cache.get_value(WATERMARK_KEY)
	since = (get_datetime(mark) - OVERLAP) if mark else (now - LOOKBACK)
	fields = ["name", "message", "modified"]
	sent = frappe.get_all(
		"Email Queue",
		filters={"reference_doctype": BOOKING, "status": "Sent", "modified": (">", since)},
		fields=fields,
		order_by="modified asc",
		limit=BATCH,
	)
	done = _clean(sent)
	errored = frappe.get_all(
		"Email Queue",
		filters={"reference_doctype": BOOKING, "status": "Error", "modified": ("between", [now - LOOKBACK, now - ERROR_GRACE])},
		fields=fields,
		order_by="modified asc",
		limit=BATCH,
	)
	done += _clean(errored)
	frappe.db.commit()  # nosemgrep: a scheduled task commits its own work
	# a full batch means more rows wait: resume after the last one; else everything up to now is handled
	frappe.cache.set_value(WATERMARK_KEY, str(sent[-1].modified if len(sent) == BATCH else now))
	return done
