"""Fix round 1 (fdev): V-01, V-03, V-04, V-06, V-07, V-08, V-12 (V-12 rewritten for assignment rules, A-02).

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_fix_round1
Fixtures use the t15 prefix of test_eng_roundrobin (committed, wiped before and after the class)."""

from datetime import date, datetime, time, timedelta
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.engine import availability as avail
from benchpress_scheduler.engine import booking as eng
from benchpress_scheduler.tests.test_eng_booking import args
from benchpress_scheduler.tests.test_eng_roundrobin import NOW, T10, TeamFixtures


class TestFixRound1(TeamFixtures, IntegrationTestCase):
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

	def book(self, ev, start=T10, i=1, now=NOW, **kw):
		return eng.create(ev, start, now=now, **args(i, **kw))

	# V-01 -------------------------------------------------------------------------------------------
	def test_every_seat_of_a_group_session_shares_one_jitsi_room(self):
		ev = self.own_event(self.a, kind="Group", seats=5, location_type="Jitsi")
		urls = {self.book(ev, T10, i).booking.join_url for i in (1, 2, 3)}
		self.assertEqual(len(urls), 1)
		self.assertTrue(next(iter(urls)).startswith("http"))
		other = self.book(ev, T10.replace(hour=11), 4).booking.join_url
		self.assertNotIn(other, urls)  # another session, another room

	def test_group_meet_seats_wait_for_one_meeting_and_share_its_link(self):
		ev = self.own_event(self.a, kind="Group", seats=5)
		frappe.db.set_value("Scheduler Event Type", ev.name, "location_type", "Google Meet")  # no Google account here
		frappe.db.commit()  # nosemgrep
		ev.reload()
		first = self.book(ev, T10, 1).booking
		second = self.book(ev, T10, 2).booking
		self.assertEqual((first.conference_state, second.conference_state), ("Pending", "Pending"))
		jobs = frappe.get_all("Scheduler Job", filters={"booking": ("in", [first.name, second.name]), "kind": "meeting"}, pluck="booking")
		self.assertEqual(jobs, [first.name])  # one meeting job for the session
		eng.set_join_url(first.name, "https://meet.example.com/abc-defg-hij", "Ready")
		self.assertEqual(frappe.db.get_value("Scheduler Booking", second.name, "join_url"), "https://meet.example.com/abc-defg-hij")
		third = self.book(ev, T10, 3).booking  # a later seat reads the ready link
		self.assertEqual((third.join_url, third.conference_state), ("https://meet.example.com/abc-defg-hij", "Ready"))
		# cancelling one seat does not delete the shared meeting
		eng.cancel(second.name, "x", actor="host", now=NOW + timedelta(minutes=1))
		self.assertEqual(frappe.get_all("Scheduler Job", filters={"booking": second.name, "kind": "meeting"}), [])

	# V-03 -------------------------------------------------------------------------------------------
	def test_an_unticked_optional_checkbox_is_not_recorded(self):
		ev = self.own_event(
			self.a, questions=[{"key": "news", "label": "News", "type": "checkbox", "required": 0}]
		)
		for raw in ("No", "no", "0", 0, False, None, "", "false"):
			self.assertEqual(eng.clean_answers(ev, {"news": raw}), {}, repr(raw))
		for raw in (True, 1, "Yes", "true", "1", "on"):
			self.assertEqual(eng.clean_answers(ev, {"news": raw}), {"news": True}, repr(raw))

	# V-04 -------------------------------------------------------------------------------------------
	def test_hours_and_overrides_from_midnight_are_offered(self):
		sched = avail.schedule_data(
			{"timezone": "UTC", "hours": [{"weekday": "Tuesday", "start_time": timedelta(0), "end_time": timedelta(hours=2)}]}
		)
		day = date(2027, 1, 5)  # a Tuesday
		starts = avail.day_starts(sched, day, timedelta(minutes=30), timedelta(minutes=30))
		self.assertEqual(len(starts), 4)
		self.assertEqual(starts[0][0], datetime(2027, 1, 5, 0, 0))
		sched = avail.schedule_data(
			{
				"timezone": "UTC",
				"hours": [{"weekday": "Tuesday", "start_time": timedelta(hours=9), "end_time": timedelta(hours=10)}],
				"overrides": [{"date_from": day, "is_unavailable": 0, "start_time": timedelta(0), "end_time": timedelta(hours=1)}],
			}
		)
		self.assertEqual(avail.local_intervals(sched, day), [(time(0, 0), time(1, 0))])

	# V-07 -------------------------------------------------------------------------------------------
	def test_a_team_event_type_must_be_round_robin_or_collective(self):
		team = self.team_event("Round robin", [self.a, self.b]).team
		for kind in ("One-on-one", "Group"):
			with self.assertRaises(frappe.ValidationError, msg=kind):
				frappe.get_doc(
					{"doctype": "Scheduler Event Type", "owner_kind": "Team", "team": team, "title": "T", "kind": kind,
					 "slug": f"t15-bad-{kind[:3].lower()}", "duration_minutes": 30,
					 "hosts": [{"host": self.a.name, "role": "Fixed"}]}
				).insert(ignore_permissions=True)
			frappe.db.rollback()

	# V-08 -------------------------------------------------------------------------------------------
	def test_a_new_event_type_starts_from_the_workspace_defaults(self):
		self.addCleanup(frappe.db.rollback)
		frappe.db.set_single_value("Scheduler Settings", {"default_min_notice_minutes": 240, "default_window_days": 60})
		ev = frappe.get_doc(
			{"doctype": "Scheduler Event Type", "owner_kind": "Host", "host": self.a.name, "title": "Defaults",
			 "slug": "t15-defaults", "kind": "One-on-one", "duration_minutes": 30}
		).insert(ignore_permissions=True)
		self.assertEqual((ev.min_notice_minutes, ev.window_days), (240, 60))
		ev2 = frappe.get_doc(
			{"doctype": "Scheduler Event Type", "owner_kind": "Host", "host": self.a.name, "title": "Own",
			 "slug": "t15-own", "kind": "One-on-one", "duration_minutes": 30, "min_notice_minutes": 0, "window_days": 7}
		).insert(ignore_permissions=True)
		self.assertEqual((ev2.min_notice_minutes, ev2.window_days), (0, 7))

	# V-06 -------------------------------------------------------------------------------------------
	def test_a_round_robin_reschedule_keeps_the_calendar_event_of_a_kept_host(self):
		ev = self.team_event("Round robin", [self.a, self.b])
		r = self.book(ev, T10)
		host = next(x.host for x in r.booking.hosts if x.role == "Assigned")
		eng.set_calendar_event(r.booking, host, "Google", "FAKE-GCAL-EVENT-1")
		moved = eng.reschedule(r.booking.name, T10.replace(hour=11), actor="host", now=NOW + timedelta(minutes=5))
		row = next(x for x in moved.booking.hosts if x.host == host)
		self.assertEqual((row.calendar_provider, row.calendar_event_id), ("Google", "FAKE-GCAL-EVENT-1"))

	def test_a_replaced_round_robin_host_gets_a_cancel_job_and_the_event_id_is_kept_for_it(self):
		ev = self.team_event("Round robin", [self.a, self.b])
		r = self.book(ev, T10)
		host = next(x.host for x in r.booking.hosts if x.role == "Assigned")
		blocked, other = (self.a, self.b) if host == self.a.name else (self.b, self.a)
		eng.set_calendar_event(r.booking, host, "Google", "FAKE-GCAL-EVENT-2")
		self.block(blocked, T10.replace(hour=14))
		moved = eng.reschedule(r.booking.name, T10.replace(hour=14), actor="host", now=NOW + timedelta(minutes=5))
		self.assertEqual(next(x.host for x in moved.booking.hosts if x.role == "Assigned"), other.name)
		self.assertEqual(eng.dropped_event_id(moved.booking, host, "Google"), "FAKE-GCAL-EVENT-2")
		jobs = frappe.get_all("Scheduler Job", filters={"booking": r.booking.name, "kind": "calendar", "action": "cancelled", "host": host}, pluck="name")
		self.assertEqual(len(jobs), 1)

	# V-12 -------------------------------------------------------------------------------------------
	# V-12 checked the fair-share step "booked longest ago". Owner decision D-2 (assignment rules plan §2) removed
	# that pick; the same history now changes nothing: the event type's Round Robin pointer decides, in list order.
	def test_booking_history_no_longer_decides_the_round_robin_pointer_does(self):
		ev = self.team_event("Round robin", [self.a, self.b])
		self.seed(ev, self.a, created=NOW - timedelta(days=40))
		self.seed(ev, self.b, created=NOW - timedelta(days=60), day_offset=3)
		frappe.db.commit()  # nosemgrep
		picks = [self.assigned_of(self.book(ev, T10.replace(hour=h), i=h).booking) for h in (10, 11, 14)]
		self.assertEqual(picks, [self.a.name, self.b.name, self.a.name])
		self.assertEqual(frappe.db.get_value("Scheduler Event Type", ev.name, "rr_last_host"), self.a.name)
