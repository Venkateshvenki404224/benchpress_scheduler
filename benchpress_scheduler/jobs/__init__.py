"""The outbox: every external effect of a booking is a Scheduler Job row (plan D2, §3.8).

* ``outbox.plan`` inserts the rows inside the booking transaction and enqueues them after commit.
* ``runner.run_job`` runs one row, catches everything, and ends it as Sent, Skipped, Failed, Retrying or Dead.
* ``tasks.sweep`` re-enqueues rows a lost enqueue or a dead worker left behind.
"""
