"""docs/qa/scale-perf-design.md: the index the Bookings lists, the dashboard counts and the
reports read, (status, start_utc, end_utc, no_show, event_type), replaces (status, start_utc); and (parent, host) on
the booking host rows for the per-host report. The single `status` and `start_utc` indexes were dropped by the model
sync (their `search_index` flag is gone). Safe to run any number of times."""

from benchpress_scheduler.setup.install import drop_replaced_indexes, ensure_indexes


def execute():
	ensure_indexes()
	drop_replaced_indexes()
