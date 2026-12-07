"""P-01, P-02, P-05, P-07: indexes for the Bookings tabs and counts, the dashboard, the 5-minute expiry and completion
scans, one invitee's bookings of an event type, and the slot engine's "bookings of this host in this window" read.

The slot engine reads a host's bookings through the booking's host rows. A host row now carries the booking's start
(`booking_start_utc`), so the read uses an index on (host, start) instead of walking every booking the host ever
had. This patch fills that column for the rows that exist, then adds the indexes. It can run any number of times:
the fill touches only rows that are empty or differ, and an index that exists is left alone. A fresh install gets
the same from `after_install`."""

from benchpress_scheduler.setup.install import ensure_indexes, sync_host_starts


def execute():
	sync_host_starts()
	ensure_indexes()
