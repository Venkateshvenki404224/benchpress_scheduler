"""The answers of the stable methods are what the API reference says they are: every entry of
contract_spec.PUBLISHED is called for real, and the keys of each answer are its `returns`. The nested keys that the
reference's notes name are checked on real answers too.

Run: bench --site scheduler-test.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_api_doc
Fixtures come from tests/factory.py (marker t37) and are committed, then removed in tearDownClass. Public methods are
called as Guest, the others as host A. No request object is set, so the rate-limit decorators do not count; the
counters that do (per email, per token) get a fresh email or token every run. No form stamp is sent, because one is
refused for its first 2 seconds. Turnstile must be off on the test site.
"""

import importlib
from datetime import timedelta
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.engine import tz as _tz
from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.tests import factory
from benchpress_scheduler.tests.contract_spec import PUBLISHED
from benchpress_scheduler.tests.test_api_reports import insert_booking


class TestApiDoc(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.enterClassContext(mock.patch.object(frappe, "enqueue", lambda *a, **k: None))
		cls.w = factory.build_world()
		event = frappe.get_doc("Scheduler Event Type", cls.w.event_a.name)
		event.append("questions", {"key": "company", "label": "Company", "type": "short text"})  # not required
		event.save(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		factory.cleanup()
		factory.purge_mail(f"{factory.PREFIX}.")
		super().tearDownClass()

	def tearDown(self):
		frappe.db.rollback()
		frappe.set_user("Administrator")

	def book(self, days: int, event: str = ""):
		"""A committed booking `days` ahead, on host A's one-on-one type unless `event` names another."""
		# `days` doubles as the invitee number, so each caller passes its own
		result = factory.book(event or self.w.event_a.name, factory.future_slot(days), days)
		frappe.db.commit()  # nosemgrep
		return result

	def call(self, persona: str, module: str, method: str, **kwargs):
		frappe.set_user("Guest" if persona == "guest" else self.w.emails[persona])
		frappe.local.response = frappe._dict(docs=[])
		try:
			return getattr(importlib.import_module(f"benchpress_scheduler.api.{module}"), method)(**kwargs)
		finally:
			frappe.set_user("Administrator")

	def calls(self) -> dict:
		"""{(module, method): one (persona, arguments) per entry of `returns`, in the same order}. `arguments` is run as
		Administrator just before the call, so a method that changes a booking gets a booking of its own."""
		w = self.w
		token_a, token_b = w.manage_tokens["a"], w.manage_tokens["b"]
		month = w.start.strftime("%Y-%m")

		def start(days, hour=10):
			return _tz.iso_z(factory.future_slot(days, hour))

		def pending(days):
			event = factory.make_event(host=w.host_a.name, requires_confirmation=1)
			return {"uid": self.book(days, event.name).booking.name}

		def ended():
			doc = insert_booking(w.event_a.name, w.host_a.name, utcnow().replace(microsecond=0) - timedelta(days=3))
			frappe.db.commit()  # nosemgrep
			return {"uid": doc.name}

		return {
			("public", "get_public_page"): [
				("guest", lambda: {"event_ref": f"h/{w.host_a.slug}"}),
				("guest", lambda: {"event_ref": w.event_a.route_key}),
				("guest", lambda: {"event_ref": w.event_collective.route_key}),
			],
			("public", "get_slots"): [("guest", lambda: {"event_ref": w.event_a.route_key, "month": month})],
			("public", "create_booking"): [
				("guest", lambda: {
					"event_ref": w.event_a.route_key,
					"start": start(10),
					"name": "Demo Invitee",
					"email": f"{factory.PREFIX}.doc.{frappe.generate_hash(length=8)}@{factory.DOMAIN}",
					"tz": "Europe/Berlin",
					"answers": {},
					"consent": True,
					"idempotency_key": f"{factory.PREFIX}-doc-create-{frappe.generate_hash(length=12)}",
				}),
			],
			("public", "get_booking"): [("guest", lambda: {"token": token_a})],
			("public", "reschedule_booking"): [
				("guest", lambda: {
					"token": token_b,
					"start": start(10, 5),  # host B works in Asia/Kolkata
					"idempotency_key": f"{factory.PREFIX}-doc-move-{frappe.generate_hash(length=12)}",
				}),
			],
			("public", "cancel_booking"): [("guest", lambda: {"token": self.book(11).manage_token})],
			("host", "list_event_types"): [("host_a", lambda: {})],
			("host", "list_bookings"): [("host_a", lambda: {"tab": "upcoming"})],
			("host", "get_booking"): [("host_a", lambda: {"uid": w.booking_a.name})],
			("host", "cancel_booking"): [("host_a", lambda: {"uid": self.book(12).booking.name})],
			("host", "reschedule_booking"): [("host_a", lambda: {"uid": self.book(13).booking.name, "start": start(14)})],
			("host", "accept_booking"): [("host_a", lambda: pending(15))],
			("host", "decline_booking"): [("host_a", lambda: pending(16))],
			("host", "get_reschedule_slots"): [("host_a", lambda: {"uid": w.booking_a.name, "month": month})],
			("reports", "set_no_show"): [("host_a", ended)],
		}

	def test_every_published_method_answers_with_the_documented_keys(self):
		calls = self.calls()
		self.assertEqual(set(calls), set(PUBLISHED), "every published method needs a call here")
		for (module, name), variants in calls.items():
			returns = PUBLISHED[(module, name)]["returns"]
			self.assertEqual(len(variants), len(returns), f"{module}.{name}: one call per variant of `returns`")
			for (persona, arguments), expected in zip(variants, returns, strict=True):
				with self.subTest(method=f"{module}.{name}", when=expected["when"]):
					self.check(self.call(persona, module, name, **arguments()), expected)

	def test_the_nested_keys_the_notes_name_are_in_real_answers(self):
		w = self.w
		month = w.start.strftime("%Y-%m")

		page = self.call("guest", "public", "get_public_page", event_ref=w.event_a.route_key)
		self.assertTrue(page["event"]["questions"])
		for question in page["event"]["questions"]:
			self.assertIn("key", question)
		self.assertTrue(page["event"]["form_stamp"])
		team_page = self.call("guest", "public", "get_public_page", event_ref=w.event_collective.route_key)
		self.assertTrue(team_page["event"]["form_stamp"])

		for answer in (
			self.call("guest", "public", "get_slots", event_ref=w.event_a.route_key, month=month),
			self.call("host_a", "host", "get_reschedule_slots", uid=w.booking_a.name, month=month),
		):
			self.assertTrue(answer["slots"])
			for slot in answer["slots"]:
				self.assertIn("start", slot)

		rows = self.call("host_a", "host", "list_bookings", tab="upcoming")["rows"]
		self.assertTrue(rows)
		cancelled = self.call("host_a", "host", "cancel_booking", uid=self.book(17).booking.name)
		self.assertIn("uid", cancelled)
		for row in rows:
			self.assertEqual(set(row), set(cancelled))

	def check(self, answer, expected: dict):
		"""The top-level keys are exactly `keys`: none missing, none undocumented."""
		if expected["shape"] == "list":
			self.assertIsInstance(answer, list)
			self.assertTrue(answer, "an empty list proves nothing about its items")
			items = answer
		else:
			self.assertIsInstance(answer, dict)
			items = [answer]
		keys = set(expected["keys"])
		for item in items:
			self.assertEqual(keys - set(item), set(), "documented keys that are missing")
			self.assertEqual(set(item) - keys, set(), "keys that are not documented")
