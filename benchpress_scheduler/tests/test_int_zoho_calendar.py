"""T-24: Zoho Calendar adapter. Event create, update, delete; conference=zmeeting; free/busy; data centres; card honesty.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_int_zoho_calendar

No network: every Zoho answer comes from tests/fixtures/zoho/*.json through the `responses` package.
"""

import json
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import frappe
import responses

from benchpress_scheduler.api import integrations as api
from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.integrations import busy, zoho_calendar, zoho_oauth
from benchpress_scheduler.integrations.base import ProviderError
from benchpress_scheduler.jobs import runner
from benchpress_scheduler.tests import test_int_jobs as base
from benchpress_scheduler.tests.test_int_zoho_oauth import ADMIN, HOST_USER, ZohoCase, fx

CAL = "https://calendar.zoho.com/api/v1"
EVENTS = f"{CAL}/calendars/FAKECAL-MAIN/events"
REF = "FAKECAL-MAIN:FAKEEVT-1"


def eventdata(call) -> dict:
	return json.loads(parse_qs(urlsplit(call.request.url).query)["eventdata"][0])


class CalendarCase(ZohoCase):
	def reset(self):
		frappe.db.rollback()
		for field in ("zoho_calendar_verified_dcs", "zoho_meeting_verified_dcs"):
			frappe.db.set_single_value("Scheduler Integration Settings", field, "")
		frappe.db.set_value("Scheduler Booking", self.booking.name, {"location_type": "Jitsi", "join_url": "", "conference_state": "None", "sequence": 0, "status": "Confirmed"})
		frappe.db.set_value("Scheduler Booking Host", {"parent": self.booking.name}, {"calendar_event_id": "", "calendar_provider": ""})
		frappe.db.commit()  # nosemgrep
		super().reset()

	def setUp(self):
		super().setUp()
		self.conn = self.connect(scope="host", user=HOST_USER)

	def run_cal(self, action="created"):
		name = self.make_job("calendar", provider="Zoho", action=action)
		self.assertEqual(runner.run_job(name), "ran")
		return frappe.db.get_value("Scheduler Job", name, ["status", "reason", "response_code", "response_excerpt"], as_dict=True)

	def host_row(self):
		return frappe.db.get_value("Scheduler Booking Host", {"parent": self.booking.name}, ["calendar_provider", "calendar_event_id"], as_dict=True)

	def set_row(self, ref=REF):
		frappe.db.set_value("Scheduler Booking Host", {"parent": self.booking.name}, {"calendar_provider": "Zoho", "calendar_event_id": ref})
		frappe.db.commit()  # nosemgrep

	def calls(self, method):
		return [c for c in responses.calls if c.request.method == method]

	def doc(self):
		return frappe.get_doc("Scheduler Connection", self.conn)


class TestEvents(CalendarCase):
	@responses.activate
	def test_create_uses_the_default_calendar_and_stores_the_reference(self):
		responses.add(responses.GET, f"{CAL}/calendars", json=fx("calendars_list"))
		responses.add(responses.POST, EVENTS, json=fx("calendar_event_create"))
		job = self.run_cal()
		self.assertEqual((job.status, job.response_code), ("Sent", 201), job)
		data = eventdata(self.calls("POST")[0])
		self.assertEqual(data["dateandtime"]["timezone"], "UTC")
		self.assertTrue(data["dateandtime"]["start"].endswith("Z"))
		self.assertIn("Demo Invitee", data["title"])
		self.assertNotIn("attendees", data)  # Zoho must not send a second invitation
		self.assertEqual(self.host_row(), {"calendar_provider": "Zoho", "calendar_event_id": REF})
		self.assertIn("Zoho-oauthtoken", self.calls("POST")[0].request.headers["Authorization"])

	@responses.activate
	def test_the_destination_row_is_used_without_listing_calendars(self):
		doc = self.doc()
		doc.append("calendars", {"calendar_id": "FAKECAL-MAIN", "calendar_name": "Main", "check_conflicts": 1, "is_destination": 1})
		doc.flags.ignore_permissions = True
		doc.save()
		frappe.db.commit()  # nosemgrep
		responses.add(responses.POST, EVENTS, json=fx("calendar_event_create"))
		self.assertEqual(self.run_cal().status, "Sent")
		self.assertEqual(len(responses.calls), 1)

	@responses.activate
	def test_a_second_create_does_not_duplicate(self):
		responses.add(responses.GET, f"{CAL}/calendars", json=fx("calendars_list"))
		responses.add(responses.POST, EVENTS, json=fx("calendar_event_create"))
		self.run_cal()
		job = self.run_cal()
		self.assertEqual(job.status, "Skipped")
		self.assertEqual(len(self.calls("POST")), 1)

	@responses.activate
	def test_reschedule_updates_with_the_etag(self):
		self.set_row()
		responses.add(responses.GET, f"{EVENTS}/FAKEEVT-1", json=fx("calendar_event_get"))
		responses.add(responses.PUT, f"{EVENTS}/FAKEEVT-1", json=fx("calendar_event_update"))
		job = self.run_cal("rescheduled")
		self.assertEqual((job.status, job.response_code), ("Sent", 200), job)
		data = eventdata(self.calls("PUT")[0])
		self.assertEqual(data["etag"], "1700000000009")
		self.assertEqual(data["dateandtime"]["start"], zoho_calendar.to_stamp(frappe.db.get_value("Scheduler Booking", self.booking.name, "start_utc")))

	@responses.activate
	def test_reschedule_without_an_event_creates_one(self):
		responses.add(responses.GET, f"{CAL}/calendars", json=fx("calendars_list"))
		responses.add(responses.POST, EVENTS, json=fx("calendar_event_create"))
		self.assertEqual(self.run_cal("rescheduled").status, "Sent")
		self.assertEqual(self.host_row()["calendar_event_id"], REF)

	@responses.activate
	def test_cancel_deletes_with_the_etag_header(self):
		self.set_row()
		responses.add(responses.GET, f"{EVENTS}/FAKEEVT-1", json=fx("calendar_event_get"))
		responses.add(responses.DELETE, f"{EVENTS}/FAKEEVT-1", json={"status": "success"})
		self.assertEqual(self.run_cal("cancelled").status, "Sent")
		self.assertEqual(self.calls("DELETE")[0].request.headers["etag"], "1700000000009")

	@responses.activate
	def test_cancel_of_an_event_already_gone_is_done(self):
		self.set_row()
		responses.add(responses.GET, f"{EVENTS}/FAKEEVT-1", json=fx("calendar_event_gone"), status=404)
		self.assertEqual(self.run_cal("cancelled").status, "Sent")

	@responses.activate
	def test_cancel_with_no_event_is_skipped_and_calls_nothing(self):
		job = self.run_cal("cancelled")
		self.assertEqual(job.status, "Skipped")
		self.assertEqual(len(responses.calls), 0)

	@responses.activate
	def test_a_429_is_retried_later(self):
		responses.add(responses.GET, f"{CAL}/calendars", status=429, headers={"Retry-After": "30"}, json={"message": "slow down"})
		job = self.run_cal()
		self.assertEqual(job.status, "Retrying", job)

	@responses.activate
	def test_the_india_data_centre_calls_the_india_address(self):
		frappe.delete_doc("Scheduler Connection", self.conn, force=True, ignore_permissions=True)
		self.conn = self.connect(tokens="token_code_in", dc="in", scope="host", user=HOST_USER)
		responses.add(responses.GET, "https://calendar.zoho.in/api/v1/calendars", json=fx("calendars_list"))
		responses.add(responses.POST, "https://calendar.zoho.in/api/v1/calendars/FAKECAL-MAIN/events", json=fx("calendar_event_create"))
		self.assertEqual(self.run_cal().status, "Sent")

	@responses.activate
	def test_conference_zmeeting_returns_the_meeting_link(self):
		responses.add(responses.GET, f"{CAL}/calendars", json=fx("calendars_list"))
		responses.add(responses.POST, EVENTS, json=fx("calendar_event_create_zmeeting"))
		booking = frappe.get_doc("Scheduler Booking", self.booking.name)
		info = zoho_calendar.ZohoCalendar().create_event(self.doc(), booking, "", conference="zmeeting")
		self.assertEqual(info["link"], "https://meeting.zoho.example/join/FAKE-ZMEETING-1")
		self.assertEqual(eventdata(self.calls("POST")[0])["conference"], "zmeeting")

	@responses.activate
	def test_a_foreign_reference_is_refused(self):
		with self.assertRaises(ProviderError):
			zoho_calendar.unpack_ref("../x:y")


class TestFreeBusy(CalendarCase):
	def adapter_conn(self, ticked=True):
		zoho_oauth.mark_verified(self.conn, "demo.host1@example.com")
		doc = self.doc()
		doc.append("calendars", {"calendar_id": "FAKECAL-MAIN", "calendar_name": "Main", "check_conflicts": 1 if ticked else 0, "is_destination": 1})
		doc.flags.ignore_permissions = True
		doc.save()
		frappe.db.commit()  # nosemgrep
		return self.doc()

	@responses.activate
	def test_busy_blocks_pass_the_fixture_and_free_ones_are_dropped(self):
		conn = self.adapter_conn()
		responses.add(responses.GET, f"{CAL}/calendars/freebusy", json=fx("calendar_freebusy"))
		blocks = zoho_calendar.ZohoCalendar().freebusy(conn, datetime(2026, 12, 10), datetime(2026, 12, 11))
		self.assertEqual(blocks, [(datetime(2026, 12, 10, 9), datetime(2026, 12, 10, 10)), (datetime(2026, 12, 10, 14), datetime(2026, 12, 10, 15))])
		query = parse_qs(urlsplit(responses.calls[0].request.url).query)
		self.assertEqual(query["uemail"], ["demo.host1@example.com"])
		self.assertEqual(query["sdate"], ["20261210T000000Z"])

	@responses.activate
	def test_no_ticked_calendar_means_no_call(self):
		conn = self.adapter_conn(ticked=False)
		self.assertEqual(zoho_calendar.ZohoCalendar().freebusy(conn, datetime(2026, 12, 10), datetime(2026, 12, 11)), [])
		self.assertEqual(len(responses.calls), 0)

	def test_the_slot_engine_finds_the_adapter(self):
		self.assertIsInstance(busy._adapter("Zoho"), zoho_calendar.ZohoCalendar)


class TestLiveCheckAndCard(CalendarCase):
	def flags(self):
		s = frappe.get_doc("Scheduler Integration Settings")
		return s.zoho_calendar_verified_dcs or "", s.zoho_meeting_verified_dcs or ""

	@responses.activate
	def test_host_test_connection_records_the_data_centre_and_fills_the_calendar_rows(self):
		zoho_oauth.mark_verified(self.conn)  # token is fresh
		responses.add(responses.GET, f"{CAL}/calendars", json=fx("calendars_list"))
		responses.add(responses.GET, "https://meeting.zoho.com/api/v2/user.json", json=fx("meeting_user"))
		self.as_user(HOST_USER)
		card = api.test_connection("zoho", "host")
		self.assertEqual(card["state"], "connected")
		self.assertEqual(card["account_label"], "demo.host1@example.com")
		self.assertEqual(self.flags(), ("com", "com"))
		rows = {c["id"]: c for c in card["calendars"]}
		self.assertEqual((rows["FAKECAL-MAIN"]["is_destination"], rows["FAKECAL-MAIN"]["check_conflicts"]), (1, 1))
		self.assertEqual(rows["FAKECAL-OTHER"]["check_conflicts"], 0)
		self.assertEqual(card["notes"], "")  # verified for .com, Calendar and Meeting

	@responses.activate
	def test_a_failed_calendar_call_records_nothing_and_the_card_says_error(self):
		responses.add(responses.GET, f"{CAL}/calendars", status=500, body="down")
		self.as_user(HOST_USER)
		card = api.test_connection("zoho", "host")
		self.assertEqual(card["state"], "error")
		self.assertEqual(self.flags(), ("", ""))
		self.assertIn("Not yet tested with a real Zoho account", card["notes"])

	@responses.activate
	def test_without_zoho_meeting_the_calendar_still_works_and_meeting_is_not_recorded(self):
		responses.add(responses.GET, f"{CAL}/calendars", json=fx("calendars_list"))
		responses.add(responses.GET, "https://meeting.zoho.com/api/v2/user.json", status=403, json={"message": "no access"})
		self.as_user(HOST_USER)
		card = api.test_connection("zoho", "host")
		self.assertEqual(card["state"], "connected")
		self.assertEqual(self.flags(), ("com", ""))
		self.assertIn("Not yet tested with a real Zoho account", card["notes"])

	def test_note_for_every_data_centre_until_its_own_flag_is_set(self):
		settings = frappe.get_doc("Scheduler Integration Settings")
		for dc in ("com", "in", "eu"):
			note = api.zoho_note("host", dc, settings)
			self.assertTrue(note.startswith("Not yet tested with a real Zoho account."), dc)
			self.assertEqual("unconfirmed" in note, dc != "com", dc)
		self.assertIn("unconfirmed", api.zoho_note("workspace", "in", settings))
		self.assertIn("Not yet tested", api.zoho_note("workspace", "com", settings))
		settings.zoho_calendar_verified_dcs = "com"
		settings.zoho_meeting_verified_dcs = "com\nin"
		self.assertEqual(api.zoho_note("host", "com", settings), "")
		self.assertTrue(api.zoho_note("host", "in", settings))  # Meeting verified for .in, Calendar not
		self.assertTrue(api.zoho_note("host", "eu", settings))

	def test_the_host_connect_asks_for_the_three_scopes(self):
		self.as_user(HOST_USER)
		self.set_client()
		url = zoho_oauth.authorize_url("host", "x" * 43)
		scopes = parse_qs(urlsplit(url).query)["scope"][0].split(",")
		for scope in ("ZohoCalendar.calendar.READ", "ZohoCalendar.event.ALL", "ZohoCalendar.freebusy.READ", "ZohoMeeting.meeting.ALL"):
			self.assertIn(scope, scopes)
		# SEC-10: calendars and busy time are read only
		self.assertNotIn("ZohoCalendar.calendar.ALL", scopes)
		self.assertNotIn("ZohoCalendar.freebusy.ALL", scopes)
