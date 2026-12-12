"""A short cache for report results (P-09).

Reports is the heaviest read in the app: one aggregate over every booking of the period, run again each time a
filter is touched. A result is kept for 60 seconds per user, scope and set of filters.

What makes a cached result out of date, and what happens then:

* a booking, event type, host or team is saved or deleted (by anyone, guest or host): every cached result is
  dropped at once (`clear`, wired in hooks.py and called by the engine's own direct writes), so the next request
  computes again;
* time passing (a meeting ends and becomes "held"): accepted, the result is at most 60 seconds old.

The key holds the user, their role and reach (the SQL scope), the resolved days and zone and the filters, so a
change of role or team membership never serves an old scope.
"""

from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager

import frappe

TTL_SECONDS = 60
GENERATION = "sched_report_generation"
PREFIX = "sched_report"


def _generation() -> str:
	try:
		return str(frappe.cache.get_value(GENERATION, use_local_cache=False) or "0")
	except Exception:
		return "0"


def _bump() -> None:
	try:
		frappe.cache.set_value(GENERATION, frappe.generate_hash(length=12))
	except Exception:
		pass  # a cache that cannot be reached must never fail a booking


def clear(doc=None, method=None) -> None:
	"""Drop every cached report. Runs now (so this request reads fresh numbers) and again after the commit (so a
	request that computed between the write and its commit does not leave old numbers behind)."""
	_bump()
	frappe.db.after_commit.add(_bump)


def key_for(*parts) -> str:
	digest = hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:32]
	return f"{PREFIX}:{_generation()}:{digest}"


def get(key: str):
	try:
		return frappe.cache.get_value(key, expires=True)
	except Exception:
		return None


def put(key: str, value, ttl: int = TTL_SECONDS) -> None:
	try:
		frappe.cache.set_value(key, value, expires_in_sec=ttl)
	except Exception:
		pass


def long_key(*parts) -> str:
	"""Key of a long-period report: the reach and filters, not the user (two admins share one computation). Still
	dropped by any booking change, like every other cached report."""
	digest = hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:32]
	return f"{PREFIX}:{_generation()}:long:{digest}"


HEAVY_LOCK = "sched_report:heavy"
HEAVY_WAIT_SECONDS = 5  # a web worker never waits long; the user is asked to try again (429)
HEAVY_HOLD_SECONDS = 90  # longer than reports.LONG_REPORT_SECONDS, so the lock cannot expire under its holder


@contextmanager
def heavy_lock():
	"""One long-period report computation at a time on the site (frappe.cache.lock, a Redis lock). A request that
	cannot get it within HEAVY_WAIT_SECONDS gets 429; a cache that cannot be reached runs unlocked."""
	try:
		lock = frappe.cache.lock(
			frappe.cache.make_key(HEAVY_LOCK), timeout=HEAVY_HOLD_SECONDS, blocking_timeout=HEAVY_WAIT_SECONDS
		)
		acquired = lock.acquire()
	except Exception:
		lock, acquired = None, None
	if acquired is False:
		frappe.throw(frappe._("Reports is busy with another long report. Try again in a minute."), frappe.TooManyRequestsError)
	try:
		yield
	finally:
		if lock is not None and acquired:
			try:
				lock.release()
			except Exception:
				# held past HEAVY_HOLD_SECONDS: another request may have run alongside; say so, never fail the report
				frappe.logger("benchpress_scheduler").warning("report lock expired before it was released")
