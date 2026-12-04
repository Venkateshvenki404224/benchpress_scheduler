"""T-15: collective scheduling (G7) and the one-on-one against team race.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_eng_collective
"""

import threading
from datetime import datetime, timedelta
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.engine import booking as eng
from benchpress_scheduler.engine import slots as slot_eng
from benchpress_scheduler.tests.test_eng_booking import args, run_in_thread
from benchpress_scheduler.tests.test_eng_roundrobin import NOW, T10, TeamFixtures


class TestCollective(TeamFixtures, IntegrationTestCase):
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
		self.a, self.b = self.new_host("ca"), self.new_host("cb")
		self.ev = self.team_event("Collective", [], [self.a, self.b])

	def starts(self, ev):
		return {s["start"] for s in slot_eng.get_month_slots(ev, "2027-01", now=NOW)}

	def test_busy_host_removes_the_slot_but_not_from_the_other_hosts_own_page(self):
		own_a = self.own_event(self.a)
		self.block(self.b, T10)
		self.assertNotIn("2027-01-05T10:00:00Z", self.starts(self.ev))
		self.assertIn("2027-01-05T10:00:00Z", self.starts(own_a))
		self.assertIn("2027-01-05T11:00:00Z", self.starts(self.ev))
		self.assertEqual(self.err(eng.create, self.ev, T10, now=NOW, **args()), "SLOT_TAKEN")
		for s in slot_eng.get_month_slots(self.ev, "2027-01", now=NOW):
			self.assertEqual(set(s), {"start"})

	def test_booking_holds_both_hosts_and_the_lock_covered_both(self):
		locked = []
		real = eng._lock_hosts
		with mock.patch.object(eng, "_lock_hosts", side_effect=lambda n: (locked.append(sorted(n)), real(n))[1]):
			r = eng.create(self.ev, T10, now=NOW, **args())
		self.assertEqual(locked[0], sorted([self.a.name, self.b.name]))
		self.assertEqual(sorted(x.host for x in r.booking.hosts), sorted([self.a.name, self.b.name]))
		self.assertEqual(len([x for x in r.booking.hosts if x.role == "Organizer"]), 1)
		self.assertEqual(len({x.lock_key for x in r.booking.hosts}), 2)
		# both hosts are now busy in their own pages
		for h in (self.a, self.b):
			self.assertNotIn("2027-01-05T10:00:00Z", self.starts(self.own_event(h)))
		# both hosts get a job (invite) planned for the booking
		mails = frappe.get_all("Scheduler Job", filters={"booking": r.booking.name, "kind": "mail"}, pluck="host")
		self.assertTrue({self.a.name, self.b.name} <= set(mails), mails)

	def test_collective_blocks_a_host_booking_and_the_reverse(self):
		own_a = self.own_event(self.a)
		eng.create(self.ev, T10, now=NOW, **args(1))
		self.assertEqual(self.err(eng.create, own_a, T10, now=NOW, **args(2)), "SLOT_TAKEN")
		self.assertEqual(self.err(eng.create, own_a, T10 + timedelta(minutes=15), now=NOW, **args(3)), "SLOT_TAKEN")
		eng.create(own_a, T10.replace(hour=11), now=NOW, **args(4))
		self.assertEqual(self.err(eng.create, self.ev, T10.replace(hour=11), now=NOW, **args(5)), "SLOT_TAKEN")

	def test_race_one_on_one_against_collective_has_one_winner(self):
		own_b = self.own_event(self.b)
		gate = threading.Barrier(2)
		res = {}
		threads = [
			run_in_thread(lambda: eng.create(self.ev, T10, now=NOW, **args(1)).booking.name, res, 0, gate),
			run_in_thread(lambda: eng.create(own_b, T10, now=NOW, **args(2)).booking.name, res, 1, gate),
		]
		for t in threads:
			t.join(30)
		oks = [v for v in res.values() if v[0] == "ok"]
		self.assertEqual(len(oks), 1, res)
		self.assertEqual([v[1] for v in res.values() if v[0] == "err"], ["SLOT_TAKEN"])
		self.assertEqual(frappe.db.count("Scheduler Booking Host", {"host": self.b.name, "lock_key": ("like", "%2027-01-05 10:00:00")}), 1)

	def test_reschedule_needs_every_host_free(self):
		r = eng.create(self.ev, T10, now=NOW, **args())
		self.block(self.b, T10.replace(hour=14))
		self.assertEqual(self.err(eng.reschedule, r.booking.name, T10.replace(hour=14), actor="host", now=NOW), "SLOT_TAKEN")
		moved = eng.reschedule(r.booking.name, T10.replace(hour=15), actor="host", now=NOW)
		self.assertEqual(len(moved.booking.hosts), 2)
