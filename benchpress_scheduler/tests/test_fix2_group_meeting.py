"""V2-02: one provider meeting per group session, kept until the last active seat is cancelled."""

import json
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.integrations import google, zoho_meeting


def seat(name, status="Confirmed", external=None, join_url="", state="None"):
	return frappe._dict(name=name, status=status, external=json.dumps(external or {}), join_url=join_url, conference_state=state)


def booking(name, mates, external=None):
	b = frappe._dict(name=name, kind="Group", session_key="EV|2026-12-10 10:00:00", external=json.dumps(external or {}))
	return b, mates


class TestGroupMeeting(IntegrationTestCase):
	def test_google_later_seat_does_not_request_meet(self):
		b, _ = booking("s2", None)
		mates = [seat("s1", join_url="", state="Pending")]
		with mock.patch.object(google.frappe, "get_all", return_value=mates):
			self.assertTrue(google._session_has_meeting(b))
		with mock.patch.object(google.frappe, "get_all", return_value=[]):
			self.assertFalse(google._session_has_meeting(b))

	def test_google_first_seat_keeps_event_while_others_remain_then_deletes_all(self):
		b1, _ = booking("s1", None, {google.MEET_EVENT_KEY: "EV1"})
		with mock.patch.object(google.frappe, "get_all", return_value=[seat("s2")]):
			self.assertTrue(google._holds_session_meet(b1, "EV1"))
			self.assertFalse(google._holds_session_meet(b1, "OTHER"))
		b2, _ = booking("s2", None)
		cancelled_first = seat("s1", "Cancelled", {google.MEET_EVENT_KEY: "EV1"})
		with mock.patch.object(google.frappe, "get_all", return_value=[cancelled_first]), mock.patch.object(google.engine, "set_external") as se:
			self.assertEqual(google._held_session_events(b2), ["EV1"])
			se.assert_called_once_with("s1", google.MEET_EVENT_KEY, "")

	def test_zoho_meeting_id_is_found_on_a_cancelled_first_seat(self):
		b2, _ = booking("s2", None)
		rows = [frappe._dict(name="s1", external=json.dumps({zoho_meeting.KEY_EXTERNAL: "ZM-1"}))]
		with mock.patch.object(zoho_meeting.frappe, "get_all", return_value=rows):
			self.assertEqual(zoho_meeting._session_meeting(b2), ("s1", "ZM-1"))
