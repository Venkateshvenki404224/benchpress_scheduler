"""T-24: Zoho Meeting adapter and the meeting job. joinLink in the mail, failure handling, Jitsi fallback.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_int_zoho_meeting

No network: every Zoho answer comes from tests/fixtures/zoho/*.json through the `responses` package.
"""

import json
from unittest import mock

import frappe
import responses

from benchpress_scheduler.integrations import zoho_meeting
from benchpress_scheduler.jobs import runner
from benchpress_scheduler.notify import mail
from benchpress_scheduler.tests import test_int_jobs as base
from benchpress_scheduler.tests.test_int_zoho_calendar import CalendarCase
from benchpress_scheduler.tests.test_int_zoho_oauth import HOST_USER, fx

MEET = "https://meeting.zoho.com/api/v2"
JOIN = "https://meeting.zoho.example/join/FAKE-JOIN-1"


class MeetingCase(CalendarCase):
	def setUp(self):
		super().setUp()
		base.fake_outgoing_account(self)
		self.sent = []

		def fake_sendmail(**kw):
			# the HTML part Frappe renders from template and args
			self.sent.append({**kw, "message": mail.render(kw["template"].removeprefix(mail.TEMPLATE_PREFIX), kw["args"])})
			return frappe._dict(name=f"EQ-{len(self.sent)}")

		patcher = mock.patch.object(frappe, "sendmail", side_effect=fake_sendmail)
		patcher.start()
		self.addCleanup(patcher.stop)
		frappe.cache.delete_keys("sched_zoho_meeting_user")
		frappe.db.set_value("Scheduler Booking", self.booking.name, {"location_type": "Zoho Meeting", "conference_state": "Pending", "join_url": "", "external": None})
		frappe.db.set_value("Scheduler Event Type", self.event.name, "fallback_location", "None")
		frappe.db.commit()  # nosemgrep

	def reset(self):
		frappe.db.rollback()
		frappe.db.set_value("Scheduler Event Type", self.event.name, "fallback_location", "None")
		frappe.db.commit()  # nosemgrep
		super().reset()

	def jobs(self, kind):
		return frappe.get_all("Scheduler Job", filters={"booking": self.booking.name, "kind": kind}, fields=["name", "status", "payload", "idempotency_key", "reason"], order_by="creation asc")

	def plan(self):
		self.plan_committed(token="RAW-MANAGE-TOKEN-0123456789abcdef")
		self.mail_job = next(j.name for j in self.jobs("mail") if json.loads(j.payload).get("recipient") == "invitee")
		self.meeting_job = self.jobs("meeting")[0].name

	def invitee_mails(self):
		return [m for m in self.sent if "demo.invitee@example.com" in m["recipients"]]

	def doc(self):
		return frappe.get_doc("Scheduler Booking", self.booking.name)

	def mock_ok(self):
		responses.add(responses.GET, f"{MEET}/user.json", json=fx("meeting_user"))
		responses.add(responses.POST, f"{MEET}/9000001/sessions.json", json=fx("meeting_session"))


class TestMeeting(MeetingCase):
	@responses.activate
	def test_create_returns_the_join_link_and_it_is_in_the_mail(self):
		self.plan()
		runner.run_job(self.mail_job)
		self.assertEqual(base.job_status(self.mail_job), "Retrying")  # waits for the link
		self.mock_ok()
		runner.run_job(self.meeting_job)
		self.assertEqual(base.job_status(self.meeting_job), "Sent")
		booking = self.doc()
		self.assertEqual((booking.join_url, booking.conference_state), (JOIN, "Ready"))
		self.assertEqual(json.loads(booking.external)["zoho_meeting_key"], "FAKEMEETINGKEY1")
		session = json.loads(responses.calls[1].request.body)["session"]
		self.assertEqual((session["timezone"], session["presenter"]), ("UTC", "9000002"))
		self.assertGreater(session["duration"], 0)
		runner.run_job(self.mail_job)
		mails = self.invitee_mails()
		self.assertEqual(len(mails), 1)
		self.assertIn(JOIN, mails[0]["message"])
		self.assertIn(JOIN, mails[0]["attachments"][0]["fcontent"].replace("\r\n ", ""))

	@responses.activate
	def test_a_second_run_makes_no_second_meeting(self):
		self.plan()
		self.mock_ok()
		runner.run_job(self.meeting_job)
		job = self.make_job("meeting", provider="Zoho", action="created")
		runner.run_job(job)
		self.assertEqual(base.job_status(job), "Skipped")
		self.assertEqual(len([c for c in responses.calls if c.request.method == "POST"]), 1)

	@responses.activate
	def test_the_india_data_centre_calls_the_india_meeting_address(self):
		frappe.delete_doc("Scheduler Connection", self.conn, force=True, ignore_permissions=True)
		self.conn = self.connect(tokens="token_code_in", dc="in", scope="host", user=HOST_USER)
		self.plan()
		responses.add(responses.GET, "https://meeting.zoho.in/api/v2/user.json", json=fx("meeting_user"))
		responses.add(responses.POST, "https://meeting.zoho.in/api/v2/9000001/sessions.json", json=fx("meeting_session"))
		runner.run_job(self.meeting_job)
		self.assertEqual(self.doc().join_url, JOIN)

	@responses.activate
	def test_cancel_deletes_the_meeting_and_skips_when_none_was_made(self):
		self.plan()
		self.mock_ok()
		runner.run_job(self.meeting_job)
		responses.add(responses.DELETE, f"{MEET}/9000001/sessions/FAKEMEETINGKEY1.json", status=204)
		cancel = self.make_job("meeting", provider="Zoho", action="cancelled")
		runner.run_job(cancel)
		self.assertEqual(base.job_status(cancel), "Sent")
		self.assertEqual(len([c for c in responses.calls if c.request.method == "DELETE"]), 1)
		frappe.db.set_value("Scheduler Booking", self.booking.name, "external", None)
		frappe.db.commit()  # nosemgrep
		again = self.make_job("meeting", provider="Zoho", action="cancelled")
		runner.run_job(again)
		self.assertEqual(base.job_status(again), "Skipped")


class TestFailure(MeetingCase):
	@responses.activate
	def test_a_failed_meeting_keeps_the_booking_confirmed_and_the_mail_goes_without_a_link(self):
		self.plan()
		responses.add(responses.GET, f"{MEET}/user.json", json=fx("meeting_user"))
		responses.add(responses.POST, f"{MEET}/9000001/sessions.json", json=fx("meeting_session_no_link"))
		runner.run_job(self.meeting_job)
		self.assertEqual(base.job_status(self.meeting_job), "Failed")
		booking = self.doc()
		self.assertEqual((booking.status, booking.conference_state, booking.join_url), ("Confirmed", "Failed", ""))
		runner.run_job(self.mail_job)
		mails = self.invitee_mails()
		self.assertEqual(len(mails), 1)
		self.assertIn("Link to follow", mails[0]["message"])
		self.assertNotIn("meeting.zoho", mails[0]["message"])

	@responses.activate
	def test_the_jitsi_fallback_is_used_when_the_event_type_sets_it(self):
		frappe.db.set_value("Scheduler Event Type", self.event.name, "fallback_location", "Jitsi")
		frappe.db.commit()  # nosemgrep
		self.plan()
		responses.add(responses.GET, f"{MEET}/user.json", status=403, json={"message": "no access"})
		runner.run_job(self.meeting_job)
		self.assertEqual(base.job_status(self.meeting_job), "Failed")
		booking = self.doc()
		self.assertEqual((booking.status, booking.conference_state), ("Confirmed", "Ready"))
		self.assertTrue(booking.join_url.startswith("https://"))
		runner.run_job(self.mail_job)
		self.assertIn(booking.join_url, self.invitee_mails()[0]["message"])

	@responses.activate
	def test_a_server_error_retries_and_the_mail_does_not_wait_for_ever(self):
		self.plan()
		responses.add(responses.GET, f"{MEET}/user.json", status=503, body="down")
		runner.run_job(self.meeting_job)
		self.assertEqual(base.job_status(self.meeting_job), "Retrying")
		self.assertEqual(self.doc().conference_state, "Failed")
		runner.run_job(self.mail_job)
		self.assertEqual(len(self.invitee_mails()), 1)

	@responses.activate
	def test_a_later_success_adds_the_link_with_an_updated_invitation(self):
		self.plan()
		responses.add(responses.GET, f"{MEET}/user.json", status=503, body="down")
		runner.run_job(self.meeting_job)
		runner.run_job(self.mail_job)  # went out without the link
		responses.reset()
		self.mock_ok()
		runner.run_job(self.meeting_job, force=True)
		self.assertEqual(base.job_status(self.meeting_job), "Sent")
		booking = self.doc()
		self.assertEqual((booking.join_url, booking.conference_state, booking.sequence), (JOIN, "Ready", 1))
		update = next(j for j in self.jobs("mail") if json.loads(j.payload).get("link_update"))
		runner.run_job(update.name)
		mails = self.invitee_mails()
		self.assertEqual(len(mails), 2)
		self.assertIn(JOIN, mails[1]["message"])
		self.assertIn("SEQUENCE:1", mails[1]["attachments"][0]["fcontent"])

	@responses.activate
	def test_a_host_who_disconnected_is_skipped(self):
		self.plan()
		frappe.delete_doc("Scheduler Connection", self.conn, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		runner.run_job(self.meeting_job)
		self.assertEqual(base.job_status(self.meeting_job), "Skipped")
		self.assertEqual(len(responses.calls), 0)

	def test_start_text_format(self):
		from datetime import datetime

		self.assertEqual(zoho_meeting.start_text(datetime(2026, 12, 4, 9, 30)), "Dec 04, 2026 09:30 AM")
