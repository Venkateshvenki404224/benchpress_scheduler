# Scale

Benchpress Scheduler was load-tested on 12 Dec 2026 with **1,000 hosts, 2,000 event types, 100 assignment rules,
1,000,000 bookings and about 500,000 activity-log rows**, on a separate MariaDB 11.8 with a 1 GB buffer pool. The
harness lives in `benchpress_scheduler/tests/load/` (`gen.py` makes the data, `bench.py` measures; it refuses to run
on a site without `scheduler_load_site` in its config).

## Correctness at 1,000,000 bookings

| Check | Result |
|---|---|
| 12 people book the same slot at once | 1 booking, 11 told the slot is taken |
| The same request sent 12 times (same idempotency key) | 1 booking |
| 15 requests on a 10-host round robin | 10 bookings on 10 different hosts |
| 8 requests for a group with 3 seats | 3 seats booked |
| 200 round robin bookings in a row | strict turns, 20 per host |
| 100 bookings with the next host busy | busy host skipped, no catch-up turn |
| 100 load balancing bookings | always a free host with the fewest upcoming meetings |
| Scan of every active booking | 0 double bookings |

## Speed (typical time, p50)

| Screen or action | Before the scale work | After |
|---|---|---|
| Admin past bookings, first / last page | 10.8 s / 58 s | 8 ms / 20 ms |
| Team manager dashboard | 16 s | 54 ms |
| Host dashboard | 4.1 s | 37 ms |
| Event types list | 19 s | 118 ms |
| Free times, 50-host round robin | 1.4 s | 138 ms |
| Make a booking, 50 hosts | 548 ms | 74 ms |
| Admin report, 2 years | crashed the database | about 5 s |

The "before" run used a 128 MB buffer pool, the "after" run 1 GB; the statement counts and query plans show the code's
part (for example 310 statements for 50-host free times before, 15 after).

## How it stays fast

- Lists read bookings in the order of an index and stop after one page. Counts stop at 10,000 ("10,000+"), as Frappe's
  list view stops at 1,000, and paging goes 10,000 rows deep; older bookings are reached with the date filter.
- A team manager's bookings are read as two separate index lookups ("my bookings outside my teams" and "my teams'
  bookings") instead of one OR over every booking.
- Dashboards count only the windows they show (today, the next bookings, the last 7 and 30 days).
- Schedules and calendar connections of all hosts of an event type load in a few queries, not several per host.
- Reports read from a covering index; a report over more than 92 days runs one at a time per site, under a 60 s limit,
  and is kept for 10 minutes.

## Known limits

- The 2-year admin report takes about 5 s. A daily summary table would make it faster.
- A search for a rare word can take up to 5 s, then asks to narrow the dates.
- Pickers load up to 5,000 hosts or event types; beyond that they need search-as-you-type.
- Bookings of the same round robin event type are made one at a time (a lock keeps turns exact).
- Size the MariaDB buffer pool to the working set: 1 to 4 GB for a million bookings.
