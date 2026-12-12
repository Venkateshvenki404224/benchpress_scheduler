"""A-02: who gets a round robin meeting (engine/assign.py; docs/assignment-rules/40-plan.md §2 and §4).

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_eng_assign

Two parts. `TestPureParts` checks round_robin, load_balancing, answer_matches and meeting_weekday without a database.
`TestAssign` books through engine/booking.py (create and reschedule) against committed fixtures under the t70 prefix
(users t12.t70*, host slugs t12-t70*, team slugs t12-t70-team-*, rules titled "T70 ..."), wiped before and after the
class: the concurrency tests need a second connection to see them. frappe.enqueue is patched.
"""

import threading
import time
from datetime import datetime, timedelta
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from benchpress_scheduler.engine import assign
from benchpress_scheduler.engine import booking as eng
from benchpress_scheduler.tests.test_eng_booking import args, run_in_thread
from benchpress_scheduler.tests.test_eng_roundrobin import NOW, T10, TeamFixtures

RULE = "Scheduler Assignment Rule"
EVENT = "Scheduler Event Type"
TUE = T10.replace(hour=0)
PRODUCT = {"key": "product", "label": "Which product is this about?", "type": "dropdown", "options": "Hardware\nSoftware\nBilling"}
SIZE = {"key": "size", "label": "Team size", "type": "radio", "options": "Small\nLarge"}
TOPICS = {"key": "topics", "label": "Topics", "type": "checkboxes", "options": "Setup\nBilling\nTraining"}
COMPANY = {"key": "company", "label": "Company", "type": "short text"}


# ------------------------------------------------------------------------------------------------ pure
class TestPureParts(UnitTestCase):
	def test_round_robin_strict_order_wraps(self):
		order, free = ["A", "B", "C"], {"A", "B", "C"}
		pointer, got = None, []
		for _ in range(4):
			pointer = assign.round_robin(order, free, pointer)
			got.append(pointer)
		self.assertEqual(got, ["A", "B", "C", "A"])

	def test_round_robin_skips_a_busy_host_who_keeps_nothing(self):
		order = ["A", "B", "C"]
		self.assertEqual(assign.round_robin(order, {"A", "C"}, "A"), "C")  # B busy: skipped
		self.assertEqual(assign.round_robin(order, {"A", "B", "C"}, "C"), "A")  # no catch-up turn for B
		self.assertEqual(assign.round_robin(order, {"A"}, "A"), "A")  # the only free host, even right after a turn
		self.assertIsNone(assign.round_robin(order, set(), "A"))
		self.assertIsNone(assign.round_robin([], {"A"}, None))

	def test_round_robin_bad_or_missing_pointer_starts_at_the_first(self):
		self.assertEqual(assign.round_robin(["A", "B", "C"], {"A", "B", "C"}, "Z"), "A")
		self.assertEqual(assign.round_robin(["A", "B", "C"], {"B", "C"}, "Z"), "B")
		self.assertEqual(assign.round_robin(["A", "B", "C"], {"A", "B", "C"}, None), "A")
		self.assertEqual(assign.round_robin(["A", "B", "C"], {"A", "B", "C"}, ""), "A")
		self.assertEqual(assign.round_robin(["A", "B", "A", "C"], {"A", "B", "C"}, "B"), "C")  # repeats count once

	def test_round_robin_free_hosts_outside_the_list_are_ignored(self):
		self.assertIsNone(assign.round_robin(["A", "B"], {"X"}, None))
		self.assertEqual(assign.round_robin(["A", "B"], {"X", "B"}, None), "B")

	def test_load_balancing_fewest_then_list_order(self):
		order = ["A", "B", "C"]
		self.assertEqual(assign.load_balancing(order, {"A", "B", "C"}, {"A": 3, "B": 1, "C": 2}), "B")
		self.assertEqual(assign.load_balancing(order, {"A", "B", "C"}, {"A": 2, "B": 1, "C": 1}), "B")  # tie: list order
		self.assertEqual(assign.load_balancing(["C", "B", "A"], {"A", "B", "C"}, {"A": 2, "B": 1, "C": 1}), "C")
		self.assertEqual(assign.load_balancing(order, {"A", "C"}, {"A": 3, "B": 0, "C": 2}), "C")  # B busy
		self.assertEqual(assign.load_balancing(order, {"A", "B", "C"}, {}), "A")  # no counts: all zero
		self.assertIsNone(assign.load_balancing(order, set(), {"A": 0}))

	def test_answer_matching(self):
		m = assign.answer_matches
		# dropdown and radio answers are one string: case and spaces do not matter, on either side
		self.assertTrue(m("Hardware", ["hardware"]))
		self.assertTrue(m("  HARDWARE ", ["Hardware"]))
		self.assertTrue(m("Hardware", ["  hardware  ", "Billing"]))
		self.assertTrue(m("Demo  Co", ["demo co"]))
		self.assertFalse(m("Software", ["Hardware", "Billing"]))
		self.assertFalse(m("Hard", ["Hardware"]))
		# checkboxes: any chosen value that matches counts
		self.assertTrue(m(["Setup", "Billing"], ["billing"]))
		self.assertTrue(m([" training "], ["Setup", "TRAINING"]))
		self.assertFalse(m(["Setup"], ["Billing", "Training"]))
		self.assertFalse(m([], ["Billing"]))
		# no answer, or a rule without values, never matches
		self.assertFalse(m(None, ["Hardware"]))
		self.assertFalse(m("", ["Hardware"]))
		self.assertFalse(m("Hardware", []))
		self.assertFalse(m("Hardware", ["  ", ""]))

	def test_answer_lines(self):
		self.assertEqual(assign.answer_lines(" Hardware \n\nBilling\r\n"), ["Hardware", "Billing"])
		self.assertEqual(assign.answer_lines(None), [])

	def test_meeting_weekday_is_in_the_workspace_zone(self):
		tue_late = datetime(2027, 1, 5, 11, 0)  # Tuesday 11:00 UTC
		self.assertEqual(assign.meeting_weekday(tue_late, "UTC"), "Tuesday")
		self.assertEqual(assign.meeting_weekday(tue_late, "Pacific/Auckland"), "Wednesday")  # 00:00 next day (UTC+13)
		self.assertEqual(assign.meeting_weekday(datetime(2027, 1, 5, 3, 0), "America/New_York"), "Monday")  # 22:00 the day before
		self.assertEqual(assign.meeting_weekday(tue_late, None), "Tuesday")
		self.assertEqual(assign.meeting_weekday(tue_late, "Not/AZone"), "Tuesday")


# ------------------------------------------------------------------------------------------------ engine
class TestAssign(TeamFixtures, IntegrationTestCase):
	prefix = "t70"

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.wipe()
		# four hosts for the whole class (Frappe throttles user creation); each test makes its own event
		# types, so every pointer starts empty, and its bookings and rules are removed after it
		cls.a, cls.b, cls.c, cls.d = (TeamFixtures.new_host(cls, t) for t in "abcd")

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
		self.addCleanup(self.drop_rules)
		self.zone = mock.patch.object(assign, "workspace_zone", return_value="UTC")
		self.zone.start()
		self.addCleanup(self.zone.stop)

	# -- helpers ------------------------------------------------------------------------------------------
	def drop_rules(self):
		frappe.db.rollback()
		for n in frappe.get_all(RULE, filters={"title": ("like", "T70 %")}, pluck="name"):
			frappe.delete_doc(RULE, n, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep

	def ev(self, rotating, method="Round Robin", questions=(PRODUCT,), **kw):
		return self.team_event("Round robin", rotating, assignment_method=method, questions=[dict(q) for q in questions], **kw)

	def rule(self, title, events, hosts, method="Round Robin", priority=0, key=None, values=(), days=(), disabled=0):
		doc = frappe.get_doc(
			{
				"doctype": RULE,
				"title": f"T70 {title} {frappe.generate_hash(length=5)}",
				"rule": method,
				"priority": priority,
				"disabled": disabled,
				"event_types": [{"event_type": e.name} for e in events],
				"question_key": key,
				"answer_values": "\n".join(values) or None,
				"days": [{"day": d} for d in days],
				"hosts": [{"host": h.name} for h in hosts],
			}
		).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		return doc

	def book(self, ev, start=T10, i=1, now=NOW, answers=None):
		return eng.create(ev.name, start, now=now, **args(i, answers=answers or {}))

	def who(self, result):
		b = result.booking if hasattr(result, "booking") else result
		return self.assigned_of(b), b.assignment_rule

	def at(self, hour, minute=0, day=0):
		return T10.replace(hour=hour, minute=minute) + timedelta(days=day)

	def upcoming(self, host, start, status="Confirmed"):
		"""An upcoming one-on-one meeting of `host` on another event type (counts for load balancing)."""
		return self.block(host, start, status=status)

	def pointer(self, doctype, name):
		frappe.db.rollback()
		return frappe.db.get_value(doctype, name, "rr_last_host" if doctype == EVENT else "last_host")

	# -- the event type's own Round Robin ------------------------------------------------------------------
	def test_round_robin_takes_strict_turns_and_moves_the_event_type_pointer(self):
		ev = self.ev([self.a, self.b, self.c])
		got = [self.who(self.book(ev, self.at(h), i=n + 1)) for n, h in enumerate((9, 10, 11, 14))]
		self.assertEqual(got, [(self.a.name, None), (self.b.name, None), (self.c.name, None), (self.a.name, None)])
		self.assertEqual(self.pointer(EVENT, ev.name), self.a.name)

	def test_round_robin_skips_a_busy_host_and_gives_no_catch_up_turn(self):
		ev = self.ev([self.a, self.b, self.c])
		self.assertEqual(self.who(self.book(ev, self.at(9), 1))[0], self.a.name)
		self.block(self.b, self.at(10))
		self.assertEqual(self.who(self.book(ev, self.at(10), 2))[0], self.c.name)  # b busy: skipped
		self.assertEqual(self.who(self.book(ev, self.at(11), 3))[0], self.a.name)  # b's turn is not kept
		self.assertEqual(self.who(self.book(ev, self.at(14), 4))[0], self.b.name)

	def test_a_pointer_no_longer_in_the_list_starts_at_the_first(self):
		ev = self.ev([self.a, self.b])
		frappe.db.set_value(EVENT, ev.name, "rr_last_host", self.d.name, update_modified=False)
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.who(self.book(ev, self.at(9))), (self.a.name, None))

	def test_two_event_types_have_their_own_pointer(self):
		ev1, ev2 = self.ev([self.a, self.b]), self.ev([self.a, self.b])
		self.assertEqual(self.who(self.book(ev1, self.at(9), 1))[0], self.a.name)
		self.assertEqual(self.who(self.book(ev2, self.at(10), 2))[0], self.a.name)
		self.assertEqual(self.who(self.book(ev1, self.at(11), 3))[0], self.b.name)

	# -- the event type's own Load Balancing ---------------------------------------------------------------
	def test_load_balancing_fewest_upcoming_counting_other_event_types(self):
		ev = self.ev([self.a, self.b, self.c], method="Load Balancing")
		for h, n in ((self.a, 2), (self.b, 1), (self.c, 3)):
			for k in range(n):
				self.upcoming(h, self.at(9, day=1) + timedelta(minutes=30 * k))  # Wednesday, on each host's own event type
		self.assertEqual(self.who(self.book(ev, self.at(9), 1)), (self.b.name, None))
		# b now has 2, like a: a tie goes to the host higher in the list
		self.assertEqual(self.who(self.book(ev, self.at(10), 2)), (self.a.name, None))

	def test_load_balancing_ignores_past_and_cancelled_meetings(self):
		ev = self.ev([self.a, self.b], method="Load Balancing")
		for k in range(3):
			self.seed(ev, self.a, day_offset=k)  # round robin meetings of this event type, in the past
		self.upcoming(self.a, self.at(9, day=1), status="Cancelled")
		self.upcoming(self.a, self.at(10, day=1), status="Declined")
		self.upcoming(self.b, self.at(11, day=1))  # one real upcoming meeting
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.who(self.book(ev, self.at(9), 1)), (self.a.name, None))
		self.assertEqual(assign.open_meeting_counts([self.a.name, self.b.name], NOW), {self.a.name: 1, self.b.name: 1})

	def test_load_balancing_counts_pending_and_a_group_session_once(self):
		ev = self.ev([self.a, self.b], method="Load Balancing")
		group = self.own_event(self.a, kind="Group", seats=5)
		for i in range(3):
			eng.create(group.name, self.at(9, day=1), now=NOW, **args(10 + i))  # one session, three seats
		self.upcoming(self.b, self.at(9, day=2), status="Pending")
		self.upcoming(self.b, self.at(10, day=2))
		self.assertEqual(assign.open_meeting_counts([self.a.name, self.b.name], NOW), {self.a.name: 1, self.b.name: 2})
		self.assertEqual(self.who(self.book(ev, self.at(9), 1)), (self.a.name, None))

	def test_load_balancing_skips_a_busy_host(self):
		ev = self.ev([self.a, self.b], method="Load Balancing")
		self.upcoming(self.b, self.at(9, day=1))
		self.block(self.a, self.at(10))
		self.assertEqual(self.who(self.book(ev, self.at(10))), (self.b.name, None))

	# -- rules ---------------------------------------------------------------------------------------------
	def test_a_matching_rule_takes_turns_with_its_own_hosts_and_is_stored_on_the_booking(self):
		ev = self.ev([self.a, self.b, self.c])
		hw = self.rule("Hardware", [ev], [self.b, self.c], key="product", values=["Hardware"], priority=10)
		got = [self.who(self.book(ev, self.at(9 + n), n + 1, answers={"product": "Hardware"})) for n in range(3)]
		self.assertEqual(got, [(self.b.name, hw.name), (self.c.name, hw.name), (self.b.name, hw.name)])
		self.assertEqual(self.pointer(RULE, hw.name), self.b.name)
		self.assertIsNone(self.pointer(EVENT, ev.name))  # the event type's own turn did not move
		# no answer, or another answer: the event type's own rotation
		self.assertEqual(self.who(self.book(ev, self.at(14), 4, answers={"product": "Software"})), (self.a.name, None))
		self.assertEqual(self.who(self.book(ev, self.at(15), 5)), (self.b.name, None))
		self.assertEqual(self.pointer(EVENT, ev.name), self.b.name)

	def test_rule_answers_ignore_case_and_spaces_for_dropdown_radio_and_checkboxes(self):
		ev = self.ev([self.a, self.b, self.c, self.d], questions=(PRODUCT, SIZE, TOPICS, COMPANY))
		drop = self.rule("Drop", [ev], [self.b], key="product", values=["  hardware  ", "BILLING"], priority=4)
		radio = self.rule("Radio", [ev], [self.c], key="size", values=["LARGE"], priority=3)
		boxes = self.rule("Boxes", [ev], [self.d], key="topics", values=["training "], priority=2)
		text = self.rule("Text", [ev], [self.a], key="company", values=["demo   co"], priority=1)
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value(RULE, drop.name, "answer_values"), "hardware\nBILLING")  # stored trimmed
		self.assertEqual(self.who(self.book(ev, self.at(10), 2, answers={"product": "Billing"})), (self.b.name, drop.name))
		self.assertEqual(self.who(self.book(ev, self.at(11), 3, answers={"size": "Large"})), (self.c.name, radio.name))
		self.assertEqual(self.who(self.book(ev, self.at(14), 4, answers={"topics": ["Setup", "Training"]})), (self.d.name, boxes.name))
		self.assertEqual(self.who(self.book(ev, self.at(15), 5, answers={"company": " Demo co "})), (self.a.name, text.name))
		# several answers fit: the highest priority wins
		got = self.book(ev, self.at(16), 6, answers={"product": "Hardware", "size": "Large", "topics": ["Training"]})
		self.assertEqual(self.who(got), (self.b.name, drop.name))
		# nothing fits: Setup alone, Small, Software
		got = self.book(ev, self.at(9, day=1), 7, answers={"product": "Software", "size": "Small", "topics": ["Setup"]})
		self.assertIsNone(self.who(got)[1])

	def test_rule_priority_highest_first_then_title(self):
		ev = self.ev([self.a, self.b, self.c])
		low = self.rule("Low", [ev], [self.a], priority=1)
		high = self.rule("High", [ev], [self.c], priority=9)
		self.assertEqual(self.who(self.book(ev, self.at(9), 1)), (self.c.name, high.name))
		frappe.db.set_value(RULE, low.name, "priority", 9)
		frappe.db.set_value(RULE, low.name, "title", "T70 AAA first")
		frappe.db.commit()  # nosemgrep
		self.assertEqual(self.who(self.book(ev, self.at(10), 2)), (self.a.name, low.name))  # same priority: title A to Z

	def test_a_disabled_rule_is_ignored(self):
		ev = self.ev([self.a, self.b])
		self.rule("Off", [ev], [self.b], priority=50, disabled=1)
		on = self.rule("On", [ev], [self.a], priority=1)
		self.assertEqual(self.who(self.book(ev, self.at(9))), (self.a.name, on.name))

	def test_a_rule_for_another_event_type_does_not_apply(self):
		ev, other = self.ev([self.a, self.b]), self.ev([self.a, self.b])
		self.rule("Other", [other], [self.b], priority=5)
		self.assertEqual(self.who(self.book(ev, self.at(9))), (self.a.name, None))

	def test_days_are_the_weekday_of_the_meeting_in_the_workspace_zone(self):
		ev = self.ev([self.a, self.b])
		wed = self.rule("Wednesday", [ev], [self.b], days=["Wednesday"], priority=5)
		# booked on Monday (NOW) for Tuesday 11:00 UTC: Tuesday in UTC, so the rule is skipped
		self.assertEqual(self.who(self.book(ev, self.at(11), 1)), (self.a.name, None))
		# Wednesday 09:00 UTC meeting: the rule fits
		self.assertEqual(self.who(self.book(ev, self.at(9, day=1), 2)), (self.b.name, wed.name))
		# a workspace in Auckland: Tuesday 11:00 UTC is Wednesday 00:00 there, Tuesday 10:00 UTC is still Tuesday
		with mock.patch.object(assign, "workspace_zone", return_value="Pacific/Auckland"):
			self.assertEqual(self.who(self.book(ev, self.at(11), 3, now=NOW + timedelta(minutes=1)))[1], wed.name)
			self.assertIsNone(self.who(self.book(ev, self.at(10), 4, now=NOW + timedelta(minutes=2)))[1])

	def test_workspace_zone_reads_scheduler_settings(self):
		self.zone.stop()
		try:
			want = frappe.db.get_single_value("Scheduler Settings", "default_timezone") or "UTC"
			self.assertEqual(assign.workspace_zone(), want)
		finally:
			self.zone.start()

	def test_fallback_to_the_next_rule_then_to_the_event_type(self):
		ev = self.ev([self.a, self.b, self.c])
		first = self.rule("First", [ev], [self.b], priority=9, key="product", values=["Hardware"])
		second = self.rule("Second", [ev], [self.c], priority=5, key="product", values=["Hardware", "Billing"])
		hw = {"product": "Hardware"}
		self.block(self.b, self.at(10))
		self.assertEqual(self.who(self.book(ev, self.at(10), 1, answers=hw)), (self.c.name, second.name))  # b busy
		self.block(self.c, self.at(11))
		self.block(self.b, self.at(11))
		self.assertEqual(self.who(self.book(ev, self.at(11), 2, answers=hw)), (self.a.name, None))  # both busy
		self.assertEqual(self.who(self.book(ev, self.at(14), 3, answers=hw)), (self.b.name, first.name))
		self.assertEqual(self.pointer(RULE, first.name), self.b.name)
		self.assertEqual(self.pointer(RULE, second.name), self.c.name)

	def test_load_balancing_rule_and_a_rule_host_who_stopped_rotating(self):
		ev = self.ev([self.a, self.b, self.c])
		lb = self.rule("LB", [ev], [self.a, self.b, self.c], method="Load Balancing", priority=3)
		self.upcoming(self.a, self.at(9, day=1))
		self.upcoming(self.c, self.at(10, day=1))
		self.assertEqual(self.who(self.book(ev, self.at(9), 1)), (self.b.name, lb.name))
		self.assertEqual(self.pointer(RULE, lb.name), self.b.name)  # Frappe sets last_user for every method
		# b becomes Always included: the rule may no longer pick b, whatever the counts say
		doc = frappe.get_doc(EVENT, ev.name)
		next(r for r in doc.hosts if r.host == self.b.name).role = "Fixed"
		doc.save(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		got = self.book(ev, self.at(9, day=2), 2)
		self.assertIn(self.who(got), [(self.a.name, lb.name), (self.c.name, lb.name)])
		self.assertEqual({r.role for r in got.booking.hosts if r.host == self.b.name}, {"Fixed"})

	# -- reschedule ----------------------------------------------------------------------------------------
	def test_reschedule_keeps_the_host_and_rule_when_free_and_picks_again_with_the_stored_answers(self):
		ev = self.ev([self.a, self.b, self.c])
		hw = self.rule("HW", [ev], [self.b, self.c], key="product", values=["Hardware"], priority=1)
		r = self.book(ev, self.at(9), 1, answers={"product": "Hardware"})
		self.assertEqual(self.who(r), (self.b.name, hw.name))
		moved = eng.reschedule(r.booking.name, self.at(10), actor="host", now=NOW + timedelta(minutes=1))
		self.assertEqual(self.who(moved), (self.b.name, hw.name))
		self.assertEqual(self.pointer(RULE, hw.name), self.b.name)  # keeping moves no pointer
		# b busy at the new time: the rule picks again from the stored answers
		self.block(self.b, self.at(11))
		moved = eng.reschedule(r.booking.name, self.at(11), actor="host", now=NOW + timedelta(minutes=2))
		self.assertEqual(self.who(moved), (self.c.name, hw.name))
		self.assertEqual(self.pointer(RULE, hw.name), self.c.name)
		# the rule's hosts are all busy: the event type's own rotation, and the booking no longer names the rule
		self.block(self.b, self.at(14))
		self.block(self.c, self.at(14))
		moved = eng.reschedule(r.booking.name, self.at(14), actor="host", now=NOW + timedelta(minutes=3))
		self.assertEqual(self.who(moved), (self.a.name, None))
		self.assertEqual(self.pointer(EVENT, ev.name), self.a.name)

	def test_reschedule_by_token_uses_the_same_pick(self):
		ev = self.ev([self.a, self.b])
		r = self.book(ev, self.at(9), 1)
		self.assertEqual(self.who(r), (self.a.name, None))
		self.block(self.a, self.at(10))
		moved = eng.reschedule_by_token(r.manage_token, self.at(10), "t70-resched-" + frappe.generate_hash(length=12), now=NOW)
		self.assertEqual(self.who(moved), (self.b.name, None))

	def test_the_booking_stores_the_method_that_picked_the_host(self):
		"""V-01: the method is stored at pick time, so changing the event type's method later relabels nothing."""
		ev = self.ev([self.a, self.b, self.c])
		lb = self.rule("LB", [ev], [self.c], method="Load Balancing", priority=1, key="product", values=["Hardware"])

		def stored(result):
			b = result.booking if hasattr(result, "booking") else result
			return frappe.db.get_value("Scheduler Booking", b.name, "assignment_method")

		r = self.book(ev, self.at(9), 1)
		self.assertEqual(stored(r), "Round Robin")
		hw = self.book(ev, self.at(10), 2, answers={"product": "Hardware"})
		self.assertEqual((self.who(hw), stored(hw)), ((self.c.name, lb.name), "Load Balancing"))  # the rule's method
		frappe.db.set_value(EVENT, ev.name, "assignment_method", "Load Balancing")
		frappe.db.commit()  # nosemgrep
		self.assertEqual(stored(r), "Round Robin")  # not relabelled
		# kept at the new time: nothing picked, the stored method stays
		moved = eng.reschedule(r.booking.name, self.at(11), actor="host", now=NOW + timedelta(minutes=1))
		self.assertEqual((self.assigned_of(moved.booking), stored(moved)), (self.a.name, "Round Robin"))
		# picked again: the method that picked now
		self.block(self.a, self.at(14))
		moved = eng.reschedule(r.booking.name, self.at(14), actor="host", now=NOW + timedelta(minutes=2))
		self.assertNotEqual(self.assigned_of(moved.booking), self.a.name)
		self.assertEqual(stored(moved), "Load Balancing")

	# -- concurrency -----------------------------------------------------------------------------------------
	def race(self, calls):
		gate = threading.Barrier(len(calls))
		res = {}
		threads = [run_in_thread(fn, res, i, gate) for i, fn in enumerate(calls)]
		for t in threads:
			t.join(60)
		frappe.db.rollback()
		return [res.get(i) for i in range(len(calls))]

	def created(self, ev_name, start, i, answers=None):
		a = args(i, answers=answers or {})
		return lambda: eng.create(ev_name, start, now=NOW, **a).booking.name

	def hosts_of(self, out):
		self.assertTrue(all(o and o[0] == "ok" for o in out), out)
		return [self.who(frappe.get_doc("Scheduler Booking", o[1])) for o in out]

	def test_two_bookings_at_once_never_take_the_same_pointer_step(self):
		ev = self.ev([self.a, self.b, self.c])
		out = self.race([self.created(ev.name, self.at(9), 1), self.created(ev.name, self.at(10), 2)])
		got = self.hosts_of(out)
		self.assertEqual(sorted(h for h, _r in got), sorted([self.a.name, self.b.name]), got)
		self.assertEqual(self.pointer(EVENT, ev.name), self.b.name)

	def test_two_rule_bookings_at_once_take_turns(self):
		ev = self.ev([self.a, self.b, self.c])
		hw = self.rule("Race", [ev], [self.b, self.c], key="product", values=["Hardware"])
		ans = {"product": "Hardware"}
		out = self.race([self.created(ev.name, self.at(9), 1, ans), self.created(ev.name, self.at(10), 2, ans), self.created(ev.name, self.at(11), 3, ans)])
		got = self.hosts_of(out)
		self.assertEqual(sorted(h for h, _r in got), sorted([self.b.name, self.c.name, self.b.name]), got)
		self.assertEqual({r for _h, r in got}, {hw.name})

	def test_one_rule_on_two_event_types_with_other_hosts_at_once(self):
		ev1, ev2 = self.ev([self.a, self.b]), self.ev([self.c, self.d])
		shared = self.rule("Shared", [ev1, ev2], [self.a, self.b, self.c, self.d])
		out = self.race([self.created(ev1.name, self.at(9), 1), self.created(ev2.name, self.at(9), 2)])
		got = self.hosts_of(out)  # both succeed: neither waits into a deadlock or a stale pointer
		self.assertEqual({r for _h, r in got}, {shared.name})
		self.assertIn(got[0][0], (self.a.name, self.b.name))
		self.assertIn(got[1][0], (self.c.name, self.d.name))
		self.assertIn(self.pointer(RULE, shared.name), (got[0][0], got[1][0]))

	def test_the_pick_reads_the_pointer_with_a_lock(self):
		"""The pointers are read FOR UPDATE. Another transaction holds the event type row (then the rule row) and
		moves its pointer to a; a booking that starts meanwhile must wait and see a, so it goes to b. A plain read
		would see the old empty pointer and give a again (or fail on the stale row). The hold (3.5 s) is longer
		than a booking takes from a cold thread and shorter than the 5 s lock wait."""
		ev = self.ev([self.a, self.b])
		hw = self.rule("Held", [ev], [self.a, self.b], key="product", values=["Hardware"])
		for i, (doctype, field, name, answers, want) in enumerate((
			(EVENT, "rr_last_host", ev.name, {}, (self.b.name, None)),
			(RULE, "last_host", hw.name, {"product": "Hardware"}, (self.b.name, hw.name)),
		)):
			frappe.db.rollback()
			frappe.db.sql(f"select name from `tab{doctype}` where name = %s for update", (name,))  # noqa: S608
			frappe.db.sql(f"update `tab{doctype}` set `{field}` = %s where name = %s", (self.a.name, name))  # noqa: S608
			a = args(i + 1, answers=answers)
			res = {}
			t = run_in_thread(lambda a=a, i=i: (eng.create(ev.name, self.at(9 + i), now=NOW, **a).booking.name, time.monotonic()), res, 0)
			time.sleep(3.5)
			released = time.monotonic()
			frappe.db.commit()  # nosemgrep: let go, with the pointer moved
			t.join(30)
			self.assertEqual(res[0][0], "ok", (doctype, res))
			booking, done = res[0][1]
			self.assertGreaterEqual(done, released, f"{doctype}: the booking did not wait for the pointer")
			self.assertEqual(self.who(frappe.get_doc("Scheduler Booking", booking)), want, doctype)
			self.assertEqual(self.pointer(doctype, name), self.b.name)
