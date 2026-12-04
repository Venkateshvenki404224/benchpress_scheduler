"""Fix round 2 (fdev): V2-01 group seats with a calendar event, V2-03 team member removal, V2-06 manager preview.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_fix_round2"""

from datetime import timedelta
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.engine import booking as eng
from benchpress_scheduler.engine import slots
from benchpress_scheduler.tests.test_eng_booking import args
from benchpress_scheduler.tests.test_eng_roundrobin import NOW, T10, TeamFixtures


class TestFixRound2(TeamFixtures, IntegrationTestCase):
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
		self.a, self.b = self.new_host("a"), self.new_host("b")

	def test_a_group_session_stays_open_when_its_own_calendar_event_shows_as_busy(self):
		ev = self.own_event(self.a, kind="Group", seats=3, location_type="Jitsi")
		eng.create(ev, T10, now=NOW, **args(1))
		end = T10 + timedelta(minutes=int(ev.duration_minutes))
		busy = {self.a.name: [(T10, end)]}
		with mock.patch.object(slots, "_external_busy", return_value=busy):
			month = slots.get_month_slots(ev.name, T10.strftime("%Y-%m"), now=NOW)
			self.assertEqual([s for s in month if s["start"] == T10.strftime("%Y-%m-%dT%H:%M:%SZ")] != [], True)
			eng.create(ev, T10, now=NOW, **args(2))  # seat 2 is not refused
			# a real calendar clash at another time still blocks
			clash = {self.a.name: [(T10.replace(hour=14), T10.replace(hour=15))]}
		with mock.patch.object(slots, "_external_busy", return_value=clash):
			month = slots.get_month_slots(ev.name, T10.strftime("%Y-%m"), now=NOW)
			self.assertFalse([s for s in month if s["start"].startswith(T10.strftime("%Y-%m-%dT14:00"))])

	def test_removing_a_team_member_drops_their_rows_or_refuses(self):
		third = self.new_host("c")
		ev = self.team_event("Round robin", rotating=[self.a, self.b, third])
		team = frappe.get_doc("Scheduler Team", ev.team)
		team.set("members", [m for m in team.members if m.host != third.name])
		team.save(ignore_permissions=True)
		rows = frappe.get_all("Scheduler Event Host", filters={"parent": ev.name}, pluck="host")
		self.assertEqual(sorted(rows), sorted([self.a.name, self.b.name]))
		ev.reload()
		ev.title = "Renamed"
		ev.save(ignore_permissions=True)  # no stale row blocks the manager any more
		# removing the last rotating host is refused and names the type
		team.reload()
		team.set("members", [{"host": self.new_host("d").name}])
		with self.assertRaises(frappe.ValidationError):
			team.save(ignore_permissions=True)
		frappe.db.rollback()
