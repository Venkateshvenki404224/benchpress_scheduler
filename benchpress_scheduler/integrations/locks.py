"""One writer per booking and provider (R-04, R-13).

A provider job that creates something outside (a calendar event, a CRM record) must not run twice at the same time
for one booking: two workers would both see "no event yet" and both create one, and the first is orphaned.

``booking_lock(booking, scope)`` takes a MariaDB named lock for the booking and scope, then commits, so every read
after it starts from a fresh snapshot that includes whatever the previous holder wrote. The handler reads the stored
provider id only after that, creates when it is empty, and stores the id. On a normal exit the lock commits before it
is released, so the next holder sees the id. On an error nothing is committed (the runner rolls back) and the lock is
released.

A named lock is used, not a row lock: a row lock on the booking would make a guest's cancel or reschedule wait for a
slow provider call. The lock belongs to the database connection, so a worker that dies drops it.
"""

from __future__ import annotations

import hashlib
from contextlib import contextmanager

import frappe

from benchpress_scheduler.integrations.base import ProviderError

WAIT_SECONDS = 10
RETRY_AFTER_SECONDS = 30


def lock_name(booking: str, scope: str) -> str:
	"""Named locks are server wide: the database name keeps two sites on one server apart. At most 64 characters."""
	raw = f"{frappe.conf.db_name or frappe.local.site}|{scope}|{booking}"
	return "bps:" + hashlib.sha1(raw.encode()).hexdigest()


def _acquire(name: str, wait: int) -> bool:
	row = frappe.db.sql("select get_lock(%s, %s)", (name, int(wait)))
	return bool(row and row[0][0] == 1)


def _release(name: str) -> None:
	try:
		frappe.db.sql("select release_lock(%s)", (name,))
	except Exception:
		pass  # the connection is going away; the server drops the lock with it


@contextmanager
def booking_lock(booking: str, scope: str, wait: int = WAIT_SECONDS):
	"""Hold the lock for ``booking`` and ``scope`` and start a fresh snapshot. Raises a retryable ProviderError when
	another worker keeps it longer than ``wait`` seconds."""
	name = lock_name(booking, scope)
	if not _acquire(name, wait):
		raise ProviderError("busy", True, "Another worker is updating this booking. Will try again.", retry_after=RETRY_AFTER_SECONDS)
	try:
		frappe.db.commit()  # nosemgrep: end the old snapshot, the reads below see the previous holder's writes
		yield
		frappe.db.commit()  # nosemgrep: the stored id must be visible before the next holder reads it
	finally:
		_release(name)
