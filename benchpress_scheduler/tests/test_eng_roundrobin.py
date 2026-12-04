"""T-15: team scheduling, round robin (plan 2.7, gates G8 and G9) and the shared team fixtures.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_eng_roundrobin

Fixtures are committed (a second DB connection is used in test_eng_collective) and removed in
tearDownClass: users t12.t15*, host slugs t12-t15*, team slugs t12-t15-team-*. frappe.enqueue is patched.
"""

from datetime import datetime, timedelta
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.engine import booking as eng
from benchpress_scheduler.engine import slots as slot_eng
from benchpress_scheduler.tests.test_eng_booking import args, code_of
from benchpress_scheduler.tests.test_eng_slots import make_event, make_host, make_schedule

NOW = datetime(2027, 1, 4, 8, 0)  # Monday 08:00 UTC
TUE = datetime(2027, 1, 5)
T10 = TUE.replace(hour=10)
PREFIX = "t15"
_n = [0]


class TeamFixtures:
	"""Mixin: committed hosts and teams under the t15 prefix, wiped before and after the class."""

	@classmethod
	def wipe(cls):
		frappe.db.rollback()
		hosts = frappe.get_all("Scheduler Host", filters={"slug": ("like", f"t12-{PREFIX}%")}, pluck="name")
		events = set(frappe.get_all("Scheduler Event Type", filters={"host": ("in", hosts or ["~none~"])}, pluck="name"))
		events |= set(frappe.get_all("Scheduler Event Host", filters={"host": ("in", hosts or ["~none~"])}, pluck="parent"))
		for n in frappe.get_all("Scheduler Booking Host", filters={"host": ("in", hosts or ["~none~"])}, pluck="parent"):
			for j in frappe.get_all("Scheduler Job", filters={"booking": n}, pluck="name"):
				frappe.delete_doc("Scheduler Job", j, force=True, ignore_permissions=True)
			frappe.delete_doc("Scheduler Booking", n, force=True, ignore_permissions=True)
		for n in events:
			frappe.delete_doc("Scheduler Event Type", n, force=True, ignore_permissions=True)
		for n in frappe.get_all("Scheduler Team", filters={"slug": ("like", f"t12-{PREFIX}-team-%")}, pluck="name"):
			frappe.db.delete("Scheduler Team Member", {"parent": n})
			frappe.delete_doc("Scheduler Team", n, force=True, ignore_permissions=True)
		for n in hosts:
			frappe.db.set_value("Scheduler Host", n, "default_schedule", None)
		for n in frappe.get_all("Scheduler Schedule", filters={"host": ("in", hosts or ["~none~"])}, pluck="name"):
			frappe.delete_doc("Scheduler Schedule", n, force=True, ignore_permissions=True)
		for n in hosts:
			frappe.delete_doc("Scheduler Host", n, force=True, ignore_permissions=True)
		for u in frappe.get_all("User", filters={"email": ("like", f"t12.{PREFIX}%")}, pluck="name"):
			frappe.delete_doc("User", u, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep

	def new_host(self, tag):
		_n[0] += 1
		h = make_host(f"{PREFIX}{tag}{_n[0]}")
		s = make_schedule(h.name)
		frappe.db.set_value("Scheduler Host", h.name, "default_schedule", s.name)
		frappe.db.commit()  # nosemgrep
		return h

	def team_event(self, kind, rotating=(), fixed=(), weights=None, priorities=None, **kw):
		weights, priorities = weights or {}, priorities or {}
		team = frappe.get_doc(
			{"doctype": "Scheduler Team", "title": "T15 team",
			 "slug": f"t12-{PREFIX}-team-{frappe.generate_hash(length=6).lower()}",
			 "members": [{"host": h.name} for h in [*fixed, *rotating]]}
		).insert(ignore_permissions=True)
		rows = [{"host": h.name, "role": "Fixed"} for h in fixed] + [
			{"host": h.name, "role": "Rotating", "priority": priorities.get(h.name, "Medium"), "weight": weights.get(h.name, 100)}
			for h in rotating
		]
		ev = make_event(team=team.name, kind=kind, hosts=rows, **kw)
		frappe.db.commit()  # nosemgrep
		return ev

	def own_event(self, host, **kw):
		ev = make_event(host=host.name, **kw)
		frappe.db.commit()  # nosemgrep
		return ev

	def block(self, host, start, minutes=30, status="Confirmed"):
		"""A one-on-one booking on the host's own event type (is_demo so any status can be set)."""
		ev = self.own_event(host)
		b = frappe.get_doc(
			{"doctype": "Scheduler Booking", "event_type": ev.name, "kind": "One-on-one", "status": status,
			 "start_utc": start, "end_utc": start + timedelta(minutes=minutes), "invitee_name": "Demo Invitee",
			 "invitee_email": "demo.blocker@example.com", "is_demo": 1,
			 "hosts": [{"host": host.name, "role": "Organizer"}],
			 "history": [{"at_utc": start, "actor": "invitee", "action": "created", "to_start_utc": start}]}
		).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		return b

	def seed(self, ev, host, status="Confirmed", created=NOW - timedelta(days=1), day_offset=0, minute=0):
		"""A past Assigned round-robin booking with a chosen created_at_utc (direct insert, is_demo)."""
		_n[0] += 1
		start = datetime(2026, 11, 1, 9, minute) + timedelta(days=day_offset, minutes=30 * _n[0])
		doc = frappe.get_doc(
			{"doctype": "Scheduler Booking", "event_type": ev.name, "kind": "Round robin", "status": status,
			 "start_utc": start, "end_utc": start + timedelta(minutes=30), "invitee_name": "Demo Invitee",
			 "invitee_email": f"demo.seed{frappe.generate_hash(length=6)}@example.com", "is_demo": 1,
			 "created_at_utc": created, "hosts": [{"host": host.name, "role": "Assigned"}],
			 "history": [{"at_utc": start, "actor": "invitee", "action": "created", "to_start_utc": start}]}
		).insert(ignore_permissions=True)
		return doc

	def purge_bookings(self):
		frappe.db.rollback()
		hosts = frappe.get_all("Scheduler Host", filters={"slug": ("like", f"t12-{PREFIX}%")}, pluck="name")
		for n in set(frappe.get_all("Scheduler Booking Host", filters={"host": ("in", hosts or ["~none~"])}, pluck="parent")):
			for j in frappe.get_all("Scheduler Job", filters={"booking": n}, pluck="name"):
				frappe.delete_doc("Scheduler Job", j, force=True, ignore_permissions=True)
			frappe.delete_doc("Scheduler Booking", n, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep

	def err(self, fn, *a, **kw):
		with self.assertRaises(frappe.ValidationError) as ctx:
			fn(*a, **kw)
		return code_of(ctx.exception)

	def assigned_of(self, booking):
		return next(r.host for r in booking.hosts if r.role == "Assigned")


class TestRoundRobin(TeamFixtures, IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.wipe()

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		cls.wipe()
		super().tearDownClass()

	def setUp(self):
		p = mock.patch.object(frappe, "enqueue")
		p.start()
		self.addCleanup(p.stop)
		self.addCleanup(self.purge_bookings)
		self.a, self.b, self.c = self.new_host("a"), self.new_host("b"), self.new_host("c")

	def book(self, ev, start=T10, i=1, now=NOW, **kw):
		return eng.create(ev, start, now=now, **args(i, **kw))

	# ---------------------------------------------------------------------------------- slot answer
	def test_slots_are_the_union_of_rotating_hosts_and_say_nothing_about_hosts(self):
		ev = self.team_event("Round robin", [self.a, self.b, self.c])
		self.block(self.a, T10)
		self.block(self.b, T10)
		self.block(self.a, T10.replace(hour=9))
		out = slot_eng.get_month_slots(ev, "2027-01", now=NOW)
		starts = {s["start"] for s in out}
		self.assertIn("2027-01-05T10:00:00Z", starts)  # c is free
		self.assertIn("2027-01-05T09:00:00Z", starts)  # b and c are free
		for s in out:
			self.assertEqual(set(s), {"start"})
		self.block(self.c, T10)
		starts = {s["start"] for s in slot_eng.get_month_slots(ev, "2027-01", now=NOW)}
		self.assertNotIn("2027-01-05T10:00:00Z", starts)  # every rotating host busy

	def test_fixed_host_cuts_the_union(self):
		fixed = self.new_host("d")
		ev = self.team_event("Round robin", [self.a, self.b], [fixed])
		self.block(fixed, T10)
		self.block(fixed, T10.replace(hour=11))
		starts = {s["start"] for s in slot_eng.get_month_slots(ev, "2027-01", now=NOW)}
		self.assertNotIn("2027-01-05T10:00:00Z", starts)
		self.assertNotIn("2027-01-05T11:00:00Z", starts)
		self.assertIn("2027-01-05T09:00:00Z", starts)
		self.assertEqual(self.err(eng.create, ev, T10, now=NOW, **args()), "SLOT_TAKEN")
		# a fixed host stays on the booking next to the assigned rotating host
		r = self.book(ev, T10.replace(hour=9))
		roles = {x.role: x.host for x in r.booking.hosts}
		self.assertEqual(roles["Fixed"], fixed.name)
		self.assertIn(roles["Assigned"], (self.a.name, self.b.name))

	# ---------------------------------------------------------------------------- G8: the rule, in order
	def pick(self, ev, hosts, uid="bk_fixed", now=NOW, keep=None):
		frappe.db.rollback()
		return eng.pick_round_robin(ev, [h.name for h in hosts], uid, now, keep=keep)

	def test_priority_beats_ratio(self):
		ev = self.team_event("Round robin", [self.a, self.b, self.c], priorities={self.a.name: "Low", self.b.name: "High", self.c.name: "Medium"})
		for i in range(5):
			self.seed(ev, self.b, day_offset=i)  # b has the most bookings but the highest priority
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.pick(ev, [self.a, self.b, self.c]), self.b.name)
		self.assertEqual(self.pick(ev, [self.a, self.c]), self.c.name)  # Medium over Low

	def test_ratio_beats_recency(self):
		ev = self.team_event("Round robin", [self.a, self.b])
		self.seed(ev, self.a, created=NOW - timedelta(hours=1))  # a: 1 booking, assigned very recently
		for i in range(3):
			self.seed(ev, self.b, created=NOW - timedelta(days=20), day_offset=i)  # b: 3 bookings, long ago
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.pick(ev, [self.a, self.b]), self.a.name)

	def test_ratio_uses_weight(self):
		ev = self.team_event("Round robin", [self.a, self.b], weights={self.a.name: 200, self.b.name: 100})
		for i in range(2):
			self.seed(ev, self.a, day_offset=i)  # 2 / 200 = 0.01
		self.seed(ev, self.b, day_offset=5)  # 1 / 100 = 0.01: a tie, so recency decides
		frappe.db.commit()  # nosemgrep
		# equal ratio: a was assigned at the same time as b, tie goes to random but both stay eligible
		self.assertIn(self.pick(ev, [self.a, self.b]), (self.a.name, self.b.name))
		self.seed(ev, self.b, day_offset=6)  # b: 2 / 100 = 0.02 > a 0.01
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.pick(ev, [self.a, self.b]), self.a.name)

	def test_recency_beats_random(self):
		ev = self.team_event("Round robin", [self.a, self.b])
		self.seed(ev, self.a, created=NOW - timedelta(days=2))
		self.seed(ev, self.b, created=NOW - timedelta(days=10), day_offset=1)
		frappe.db.commit()  # nosemgrep
		for n in range(25):
			self.assertEqual(self.pick(ev, [self.a, self.b], uid=f"bk_seed{n}"), self.b.name)

	def test_never_assigned_counts_as_longest_ago(self):
		ev = self.team_event("Round robin", [self.a, self.b, self.c])
		# all three have 1 booking in the window except c which has none: ratio picks c
		self.seed(ev, self.a)
		self.seed(ev, self.b, day_offset=1)
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.pick(ev, [self.a, self.b, self.c]), self.c.name)

	def test_same_uid_same_pick_and_random_spreads(self):
		ev = self.team_event("Round robin", [self.a, self.b, self.c])
		picks = [self.pick(ev, [self.a, self.b, self.c], uid="bk_same") for _ in range(5)]
		self.assertEqual(len(set(picks)), 1)
		self.assertEqual(picks[0], self.pick(ev, [self.c, self.a, self.b], uid="bk_same"))  # input order does not matter
		spread = {self.pick(ev, [self.a, self.b, self.c], uid=f"bk_{n}") for n in range(30)}
		self.assertGreater(len(spread), 1)

	def test_cancelled_declined_and_old_bookings_do_not_count(self):
		ev = self.team_event("Round robin", [self.a, self.b])
		for i, st in enumerate(["Cancelled", "Declined", "Cancelled"]):
			self.seed(ev, self.a, status=st, day_offset=i)
		self.seed(ev, self.b, day_offset=9)
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.pick(ev, [self.a, self.b]), self.a.name)  # a counts 0
		# bookings assigned more than 30 days ago do not count either
		ev2 = self.team_event("Round robin", [self.a, self.b])
		for i in range(4):
			self.seed(ev2, self.a, created=NOW - timedelta(days=31 + i), day_offset=i)
		self.seed(ev2, self.b, created=NOW - timedelta(days=29))
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.pick(ev2, [self.a, self.b]), self.a.name)

	def test_pending_confirmed_completed_and_no_show_all_count(self):
		for status in ("Pending", "Confirmed", "Completed", "No-show"):
			ev = self.team_event("Round robin", [self.a, self.b])
			self.seed(ev, self.a, status=status)
			frappe.db.commit()  # nosemgrep
			self.assertEqual(self.pick(ev, [self.a, self.b]), self.b.name, status)

	def test_count_is_per_event_type(self):
		ev1, ev2 = self.team_event("Round robin", [self.a, self.b]), self.team_event("Round robin", [self.a, self.b])
		for i in range(3):
			self.seed(ev1, self.a, day_offset=i)
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.pick(ev1, [self.a, self.b]), self.b.name)
		self.assertIn(self.pick(ev2, [self.a, self.b]), (self.a.name, self.b.name))
		self.assertEqual(self.pick(ev2, [self.a, self.b], uid="bk_x"), self.pick(ev2, [self.a, self.b], uid="bk_x"))

	def test_completed_and_future_bookings_both_count(self):
		ev = self.team_event("Round robin", [self.a, self.b, self.c])
		made = [self.book(ev, T10 + timedelta(days=d), i=d + 1, now=NOW + timedelta(minutes=d)) for d in (0, 1, 2, 3, 6, 7)]
		uid = "bk_probe"
		before = self.pick(ev, [self.a, self.b, self.c], uid=uid, now=NOW + timedelta(days=1))
		past = [m.booking.name for m in made[:3]]
		for n in past:
			frappe.db.set_value("Scheduler Booking", n, "status", "Completed")
		frappe.db.commit()  # nosemgrep
		after = self.pick(ev, [self.a, self.b, self.c], uid=uid, now=NOW + timedelta(days=1))
		self.assertEqual(before, after)
		counts = self.counts(ev)
		self.assertEqual(sorted(counts.values()), [2, 2, 2])  # completed ones are still in the count

	def counts(self, ev):
		rows = frappe.get_all("Scheduler Booking", filters={"event_type": ev.name, "status": ("in", list(eng.RR_COUNTED))}, pluck="name")
		out = {}
		for n in rows:
			h = self.assigned_of(frappe.get_doc("Scheduler Booking", n))
			out[h] = out.get(h, 0) + 1
		return out

	# ------------------------------------------------------------------------------ G9: fairness
	def run_bookings(self, ev, n):
		for i in range(n):
			day, slot = divmod(i, 6)
			start = T10 + timedelta(days=day, minutes=30 * slot - 60)  # 09:00 .. 11:30, Tue onwards
			if (start.weekday() >= 5):
				start += timedelta(days=7 - start.weekday())
			self.book(ev, start, i=i + 1, now=NOW + timedelta(minutes=i))
		return self.counts(ev)

	def test_fairness_three_equal_hosts_ten_each(self):
		ev = self.team_event("Round robin", [self.a, self.b, self.c])
		counts = self.run_bookings(ev, 30)
		self.assertEqual(sum(counts.values()), 30)
		self.assertLessEqual(max(counts.values()) - min(counts.values()), 1, counts)

	def test_fairness_weight_two_to_one(self):
		ev = self.team_event("Round robin", [self.a, self.b], weights={self.a.name: 200, self.b.name: 100})
		counts = self.run_bookings(ev, 30)
		self.assertEqual(sum(counts.values()), 30)
		self.assertLessEqual(abs(counts[self.a.name] - 20), 2, counts)
		self.assertLessEqual(abs(counts[self.b.name] - 10), 2, counts)

	# ------------------------------------------------------------------------------ lifecycle
	def test_cancelled_booking_frees_the_count(self):
		ev = self.team_event("Round robin", [self.a, self.b])
		r1 = self.book(ev, T10, i=1)
		first = self.assigned_of(r1.booking)
		eng.cancel(r1.booking.name, "test", "host", now=NOW)
		r2 = self.book(ev, T10.replace(hour=11), i=2, now=NOW + timedelta(minutes=1))
		# the cancelled booking no longer counts, so the first host is a candidate again (both at zero)
		self.assertIn(self.assigned_of(r2.booking), (self.a.name, self.b.name))
		self.assertEqual(self.counts(ev).get(first, 0) + sum(v for k, v in self.counts(ev).items() if k != first), 1)

	def test_reschedule_keeps_the_host_when_free_and_moves_when_busy(self):
		ev = self.team_event("Round robin", [self.a, self.b])
		r = self.book(ev, T10)
		host = self.assigned_of(r.booking)
		other = self.b if host == self.a.name else self.a
		moved = eng.reschedule(r.booking.name, T10.replace(hour=11), actor="host", now=NOW + timedelta(minutes=5))
		self.assertEqual(self.assigned_of(moved.booking), host)
		# now the assigned host is busy at 14:00: the other host takes it
		self.block(self.a if host == self.a.name else self.b, T10.replace(hour=14))
		moved = eng.reschedule(r.booking.name, T10.replace(hour=14), actor="host", now=NOW + timedelta(minutes=6))
		self.assertEqual(self.assigned_of(moved.booking), other.name)
	
	def test_round_robin_and_one_on_one_share_a_host_and_start(self):
		ev = self.team_event("Round robin", [self.a])
		own = self.own_event(self.a)
		r = self.book(ev, T10)
		self.assertEqual(self.err(eng.create, own, T10, now=NOW, **args(2)), "SLOT_TAKEN")
		own2 = self.own_event(self.a)
		eng.create(own2, T10.replace(hour=11), now=NOW, **args(3))
		self.assertEqual(self.err(eng.create, ev, T10.replace(hour=11), now=NOW, **args(4)), "SLOT_TAKEN")
		self.assertEqual(r.booking.status, "Confirmed")
