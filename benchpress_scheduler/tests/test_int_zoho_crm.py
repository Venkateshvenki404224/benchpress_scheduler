"""T-20: Zoho CRM. Lead or Contact insert (existing records are only linked), Event create/update/cancel, field checks, 207 and 429.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_int_zoho_crm

No network: every Zoho answer comes from tests/fixtures/zoho/*.json through `responses`.
"""

import json
from urllib.parse import parse_qs, urlsplit
from datetime import timedelta

import frappe
import responses

from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.integrations import state, zoho_crm
from benchpress_scheduler.jobs import runner
from benchpress_scheduler.api import integrations as api
from benchpress_scheduler.tests.test_int_zoho_oauth import ADMIN, HOST_USER, ZohoCase, fx

CRM = "https://www.zohoapis.com/crm/v7"


def body_of(call):
	return json.loads(call.request.body)


class CrmCase(ZohoCase):
	def setUp(self):
		super().setUp()
		self.conn = self.connect()

	def mock_metadata(self, events="fields_events"):
		for module, name in (("Leads", "fields_leads"), ("Contacts", "fields_contacts"), ("Events", events)):
			responses.add(responses.GET, f"{CRM}/settings/fields", match=[responses.matchers.query_param_matcher({"module": module})], json=fx(name))

	def mock_no_contact(self):
		responses.add(responses.GET, f"{CRM}/Contacts/search", status=204)
		responses.add(responses.GET, f"{CRM}/Leads/search", status=204)

	def mock_create_path(self, events="fields_events"):
		self.mock_metadata(events)
		self.mock_no_contact()
		responses.add(responses.POST, f"{CRM}/Leads", json=fx("leads_insert"))
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)

	def run_crm(self, action="created"):
		name = self.make_job("crm", provider="Zoho", action=action)
		self.assertEqual(runner.run_job(name), "ran")
		return name, frappe.db.get_value("Scheduler Job", name, ["status", "reason", "response_code", "response_excerpt", "attempts"], as_dict=True)

	def start(self):
		return frappe.utils.get_datetime(frappe.db.get_value("Scheduler Booking", self.booking.name, "start_utc"))

	def external(self):
		return json.loads(frappe.db.get_value("Scheduler Booking", self.booking.name, "external") or "{}")

	def calls_to(self, method, suffix):
		return [c for c in responses.calls if c.request.method == method and c.request.url.split("?")[0].endswith(suffix)]


class TestCreate(CrmCase):
	@responses.activate
	def test_a_new_lead_is_inserted_and_ids_are_stored(self):
		self.mock_create_path()
		_, job = self.run_crm()
		self.assertEqual((job.status, job.response_code), ("Sent", 201), job)
		insert = body_of(self.calls_to("POST", "/Leads")[0])
		self.assertNotIn("duplicate_check_fields", insert)
		self.assertEqual(insert["trigger"], [])
		self.assertEqual(parse_email(self.calls_to("GET", "/Leads/search")[0]), "demo.invitee@example.com")
		lead = insert["data"][0]
		self.assertEqual((lead["First_Name"], lead["Last_Name"]), ("Demo", "Invitee"))
		self.assertEqual(lead["Email"], "demo.invitee@example.com")
		self.assertEqual(lead["Lead_Source"], "Benchpress Scheduler")
		event = body_of(self.calls_to("POST", "/Events")[0])["data"][0]
		self.assertEqual(event["Participants"], [{"type": "lead", "participant": "5000000000111"}])
		self.assertEqual(event["Start_DateTime"], self.start().strftime("%Y-%m-%dT%H:%M:%S+00:00"))
		self.assertIn("Demo Invitee", event["Event_Title"])
		self.assertEqual(self.external(), {"zoho_lead_id": "5000000000111", "zoho_event_id": "5000000000444"})
		self.assertIn("5000000000111", job.response_excerpt)

	@responses.activate
	def test_an_existing_contact_means_no_lead(self):
		self.mock_metadata()
		responses.add(responses.GET, f"{CRM}/Contacts/search", json=fx("contacts_search_found"))
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)
		_, job = self.run_crm()
		self.assertEqual(job.status, "Sent", job)
		self.assertEqual(self.calls_to("POST", "/Leads"), [])
		self.assertEqual(self.calls_to("POST", "/Contacts"), [])
		self.assertEqual(parse_email(self.calls_to("GET", "/Contacts/search")[0]), "demo.invitee@example.com")
		event = body_of(self.calls_to("POST", "/Events")[0])["data"][0]
		self.assertEqual(event["Who_Id"], {"id": "5000000000222"})
		self.assertNotIn("Participants", event)
		self.assertEqual(self.external(), {"zoho_contact_id": "5000000000222", "zoho_event_id": "5000000000444"})

	@responses.activate
	def test_contact_record_type_inserts_a_contact(self):
		frappe.db.set_single_value("Scheduler Integration Settings", "crm_record_type", "Contact")
		frappe.db.commit()  # nosemgrep
		self.mock_metadata()
		self.mock_no_contact()
		responses.add(responses.POST, f"{CRM}/Contacts", json=fx("contacts_insert"))
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)
		_, job = self.run_crm()
		self.assertEqual(job.status, "Sent", job)
		insert = body_of(self.calls_to("POST", "/Contacts")[0])
		self.assertNotIn("duplicate_check_fields", insert)
		self.assertNotIn("Lead_Source", insert["data"][0])
		self.assertEqual(self.calls_to("GET", "/Leads/search"), [])
		self.assertEqual(self.external()["zoho_contact_id"], "5000000000333")

	@responses.activate
	def test_an_existing_lead_is_linked_to_the_event_and_never_written(self):
		self.mock_metadata()
		responses.add(responses.GET, f"{CRM}/Contacts/search", status=204)
		responses.add(responses.GET, f"{CRM}/Leads/search", json=fx("leads_search_found"))
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)
		frappe.db.set_value("Scheduler Booking", self.booking.name, "answers", json.dumps({"company": "Typed Co", "phone": "999"}))
		_, job = self.run_crm()
		self.assertEqual(job.status, "Sent", job)
		self.assertEqual(self.calls_to("POST", "/Leads"), [])
		self.assertEqual([c for c in responses.calls if c.request.method == "PUT"], [])
		event = body_of(self.calls_to("POST", "/Events")[0])["data"][0]
		self.assertEqual(event["Participants"], [{"type": "lead", "participant": "5000000000777"}])
		self.assertEqual(self.external()["zoho_lead_id"], "5000000000777")

	@responses.activate
	def test_a_duplicate_on_insert_links_the_record_zoho_names(self):
		self.mock_metadata()
		self.mock_no_contact()
		responses.add(responses.POST, f"{CRM}/Leads", json=fx("leads_insert_duplicate"), status=400)
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)
		_, job = self.run_crm()
		self.assertEqual(job.status, "Sent", job)
		self.assertEqual(len(self.calls_to("POST", "/Leads")), 1)
		self.assertEqual([c for c in responses.calls if c.request.method == "PUT"], [])
		event = body_of(self.calls_to("POST", "/Events")[0])["data"][0]
		self.assertEqual(event["Participants"], [{"type": "lead", "participant": "5000000000888"}])
		self.assertEqual(self.external()["zoho_lead_id"], "5000000000888")

	@responses.activate
	def test_no_request_is_an_upsert_or_a_person_update(self):
		self.mock_create_path()
		self.run_crm()
		for call in responses.calls:
			self.assertNotIn("/upsert", call.request.url)
			self.assertNotEqual(call.request.method, "PUT")
		self.assertNotIn("duplicate_check_fields", body_of(self.calls_to("POST", "/Leads")[0]))

	def test_crm_scopes_hold_no_update_of_leads_or_contacts(self):
		from benchpress_scheduler.integrations import zoho_oauth

		self.assertNotIn("ZohoCRM.modules.leads.UPDATE", zoho_oauth.CRM_SCOPES)
		self.assertNotIn("ZohoCRM.modules.contacts.UPDATE", zoho_oauth.CRM_SCOPES)
		self.assertIn("ZohoCRM.modules.leads.READ", zoho_oauth.CRM_SCOPES)

	def test_the_event_description_says_the_details_are_unverified(self):
		class B:
			invitee_name, invitee_email, answers = "A B", "a@b.co", "{}"

			def get(self, key):
				return getattr(self, key, None)

		self.assertIn("email not verified", zoho_crm._event_description(B(), "Demo"))

	@responses.activate
	def test_workflow_trigger_setting_is_passed_on(self):
		frappe.db.set_single_value("Scheduler Integration Settings", "crm_trigger_workflows", 1)
		frappe.db.commit()  # nosemgrep
		self.mock_create_path()
		self.run_crm()
		self.assertEqual(body_of(self.calls_to("POST", "/Leads")[0])["trigger"], ["workflow"])
		self.assertEqual(body_of(self.calls_to("POST", "/Events")[0])["trigger"], ["workflow"])

	def test_last_name_is_always_set(self):
		self.assertEqual(zoho_crm.split_name("Asha"), ("", "Asha"))
		self.assertEqual(zoho_crm.split_name("Asha Rao Demo"), ("Asha Rao", "Demo"))
		self.assertEqual(zoho_crm.split_name("   "), ("", "Unknown"))
		self.assertEqual(zoho_crm.split_name(""), ("", "Unknown"))
		self.assertTrue(zoho_crm.split_name("X" * 300)[1])

	@responses.activate
	def test_answers_phone_and_company_reach_the_lead(self):
		frappe.db.set_value("Scheduler Booking", self.booking.name, "answers", json.dumps({"phone": "+91 90000 00000", "company_name": "Demo Co"}))
		self.mock_create_path()
		self.run_crm()
		lead = body_of(self.calls_to("POST", "/Leads")[0])["data"][0]
		self.assertEqual((lead["Phone"], lead["Company"]), ("+91 90000 00000", "Demo Co"))
		event = body_of(self.calls_to("POST", "/Events")[0])["data"][0]
		self.assertIn("Demo Co", event["Description"])

	@responses.activate
	def test_a_second_run_creates_nothing_again(self):
		self.mock_create_path()
		self.run_crm()
		count = len(responses.calls)
		_, job = self.run_crm()
		self.assertEqual(job.status, "Skipped")
		self.assertEqual(len(responses.calls), count)

	@responses.activate
	def test_a_retry_after_a_failed_event_keeps_the_lead(self):
		self.mock_metadata()
		self.mock_no_contact()
		responses.add(responses.POST, f"{CRM}/Leads", json=fx("leads_insert"))
		responses.add(responses.POST, f"{CRM}/Events", status=500, body="down")
		_, job = self.run_crm()
		self.assertEqual(job.status, "Retrying")
		self.assertEqual(self.external(), {"zoho_lead_id": "5000000000111"})  # kept after the runner's rollback
		responses.replace(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)
		name = frappe.get_all("Scheduler Job", filters={"booking": self.booking.name, "kind": "crm"}, pluck="name")[0]
		self.assertEqual(runner.run_job(name, force=True), "ran")
		self.assertEqual(frappe.db.get_value("Scheduler Job", name, "status"), "Sent")
		self.assertEqual(len(self.calls_to("POST", "/Leads")), 1)  # not inserted again
		self.assertEqual(self.external()["zoho_event_id"], "5000000000444")

	def test_not_connected_is_skipped_honestly(self):
		frappe.delete_doc("Scheduler Connection", self.conn, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		_, job = self.run_crm()
		self.assertEqual((job.status, job.reason), ("Skipped", "Zoho is not connected."))

	@responses.activate
	def test_a_connection_needing_reauth_fails_with_a_clear_reason(self):
		frappe.db.set_value("Scheduler Connection", self.conn, "status", "Needs reauth")
		frappe.db.commit()  # nosemgrep
		_, job = self.run_crm()
		self.assertEqual(job.status, "Failed")
		self.assertIn("connected again", job.reason)
		self.assertEqual(len(responses.calls), 0)


class TestEvents(CrmCase):
	def created(self):
		self.mock_create_path()
		self.run_crm()
		responses.reset()
		self.mock_metadata()  # cached fields are cleared per test; metadata may be fetched again

	@responses.activate
	def test_reschedule_updates_the_event(self):
		self.created()
		frappe.db.set_value("Scheduler Booking", self.booking.name, "start_utc", self.start() + timedelta(hours=1))
		responses.add(responses.PUT, f"{CRM}/Events/5000000000444", json=fx("events_update"))
		_, job = self.run_crm("rescheduled")
		self.assertEqual(job.status, "Sent", job)
		put = body_of(self.calls_to("PUT", "/Events/5000000000444")[0])["data"][0]
		self.assertTrue(put["Start_DateTime"].startswith(self.start().strftime("%Y-%m-%dT%H:%M")))
		self.assertNotIn("Who_Id", put)
		self.assertNotIn("Participants", put)
		self.assertEqual(self.calls_to("POST", "/Events"), [])

	@responses.activate
	def test_reschedule_without_an_event_creates_one(self):
		self.mock_create_path()
		_, job = self.run_crm("rescheduled")
		self.assertEqual(job.status, "Sent", job)
		self.assertEqual(len(self.calls_to("POST", "/Events")), 1)

	@responses.activate
	def test_cancel_marks_the_event_cancelled(self):
		self.created()
		frappe.db.set_value("Scheduler Booking", self.booking.name, "cancel_reason", "Demo reason")
		responses.add(responses.PUT, f"{CRM}/Events/5000000000444", json=fx("events_update"))
		_, job = self.run_crm("cancelled")
		self.assertEqual(job.status, "Sent", job)
		put = body_of(self.calls_to("PUT", "/Events/5000000000444")[0])["data"][0]
		self.assertTrue(put["Event_Title"].startswith("Cancelled: "))
		self.assertIn("Demo reason", put["Description"])
		self.assertNotIn("Start_DateTime", put)

	@responses.activate
	def test_cancel_with_do_nothing_or_without_a_crm_record_is_skipped(self):
		_, job = self.run_crm("cancelled")  # never reached Zoho (for example a declined request)
		self.assertEqual(job.status, "Skipped")
		self.assertEqual(len(responses.calls), 0)
		self.created()
		frappe.db.set_single_value("Scheduler Integration Settings", "crm_cancel_action", "Do nothing")
		frappe.db.commit()  # nosemgrep
		_, job = self.run_crm("cancelled")
		self.assertEqual(job.status, "Skipped")
		self.assertEqual(self.calls_to("PUT", "/Events/5000000000444"), [])

	@responses.activate
	def test_the_integration_log_has_three_entries_for_create_reschedule_cancel(self):
		self.mock_create_path()
		responses.add(responses.PUT, f"{CRM}/Events/5000000000444", json=fx("events_update"))
		for action in ("created", "rescheduled", "cancelled"):
			_, job = self.run_crm(action)
			self.assertEqual(job.status, "Sent", (action, job))
		rows = frappe.get_all("Scheduler Job", filters={"booking": self.booking.name, "kind": "crm"}, pluck="action")
		self.assertCountEqual(rows, ["created", "rescheduled", "cancelled"])


class TestFailures(CrmCase):
	@responses.activate
	def test_a_missing_event_field_fails_the_job_and_names_it(self):
		self.mock_create_path(events="fields_events_no_venue")
		frappe.db.set_value("Scheduler Booking", self.booking.name, "join_url", "https://meet.example.com/demo")
		_, job = self.run_crm()
		self.assertEqual(job.status, "Failed")
		self.assertIn("Venue", job.reason)
		self.assertEqual(self.calls_to("POST", "/Events"), [])  # nothing was pushed with a wrong field name

	@responses.activate
	def test_a_207_is_failed_with_the_records_message(self):
		self.mock_metadata()
		self.mock_no_contact()
		responses.add(responses.POST, f"{CRM}/Leads", json=fx("leads_insert_207"), status=207)
		_, job = self.run_crm()
		self.assertEqual(job.status, "Failed")
		self.assertIn("INVALID_DATA", job.reason)
		self.assertIn("invalid data", job.reason)
		self.assertIn("Email", job.reason)
		self.assertEqual(self.external(), {})
		self.assert_no_secrets_logged()

	@responses.activate
	def test_a_207_on_the_event_is_failed_too(self):
		self.mock_metadata()
		self.mock_no_contact()
		responses.add(responses.POST, f"{CRM}/Leads", json=fx("leads_insert"))
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_207"), status=207)
		_, job = self.run_crm()
		self.assertEqual(job.status, "Failed")
		self.assertIn("MANDATORY_NOT_FOUND", job.reason)

	@responses.activate
	def test_a_400_with_a_record_message_is_failed(self):
		self.mock_metadata()
		self.mock_no_contact()
		responses.add(responses.POST, f"{CRM}/Leads", json=fx("leads_insert_207"), status=400)
		_, job = self.run_crm()
		self.assertEqual(job.status, "Failed")
		self.assertIn("INVALID_DATA", job.reason)

	@responses.activate
	def test_a_429_gives_retrying(self):
		self.mock_metadata()
		responses.add(responses.GET, f"{CRM}/Contacts/search", status=429, headers={"Retry-After": "30"}, json={"code": "TOO_MANY_REQUESTS"})
		name, job = self.run_crm()
		self.assertEqual(job.status, "Retrying", job)
		self.assertEqual(job.attempts, 1)
		due = frappe.db.get_value("Scheduler Job", name, "next_try_at_utc")
		self.assertGreater(due, utcnow() + timedelta(seconds=20))  # Retry-After of 30 s, no sleeping

	@responses.activate
	def test_a_5xx_gives_retrying(self):
		self.mock_metadata()
		responses.add(responses.GET, f"{CRM}/Contacts/search", status=503, body="down")
		_, job = self.run_crm()
		self.assertEqual(job.status, "Retrying")

	@responses.activate
	def test_invalid_grant_during_a_job_gives_needs_reauth_and_failed(self):
		frappe.db.set_value("Scheduler Connection", self.conn, "expires_at_utc", utcnow() - timedelta(minutes=5))
		frappe.db.commit()  # nosemgrep
		responses.add(responses.POST, "https://accounts.zoho.com/oauth/v2/token", json=fx("token_invalid_grant"), status=400)
		_, job = self.run_crm()
		self.assertEqual(job.status, "Failed")
		self.assertIn("needs_reauth", job.reason)
		self.assertEqual(state.connection_state("Zoho", "Workspace")["state"], "needs_reauth")  # survives the rollback
		self.assert_no_secrets_logged()

	@responses.activate
	def test_success_keeps_the_connection_verified(self):
		frappe.db.set_value("Scheduler Connection", self.conn, "verified_at_utc", utcnow() - timedelta(hours=23))
		frappe.db.commit()  # nosemgrep
		self.mock_create_path()
		self.run_crm()
		self.assertGreater(frappe.db.get_value("Scheduler Connection", self.conn, "verified_at_utc"), utcnow() - timedelta(minutes=5))


class TestMetadata(CrmCase):
	@responses.activate
	def test_field_lists_are_cached(self):
		self.mock_metadata()
		crm = zoho_crm.ZohoCrm(self.conn)
		crm.require_fields("Events", ["Event_Title", "Venue"])
		crm.require_fields("Events", ["Event_Title"])
		self.assertEqual(len(self.calls_to("GET", "/settings/fields")), 1)
		with self.assertRaises(zoho_crm.ProviderError) as ctx:
			crm.require_fields("Events", ["Not_A_Field"])
		self.assertEqual(ctx.exception.code, "missing_field")
		self.assertIn("Not_A_Field", ctx.exception.message)


class TestContactAndAccount(CrmCase):
	"""Mode "Contact and Account". Fixtures follow the documented response shapes (INTEGRATIONS.md, source docs)."""

	def setUp(self):
		super().setUp()
		frappe.db.set_single_value("Scheduler Integration Settings", "crm_record_type", "Contact and Account")
		frappe.db.commit()  # nosemgrep

	def mock_ca_metadata(self):
		self.mock_metadata()
		responses.add(responses.GET, f"{CRM}/settings/fields", match=[responses.matchers.query_param_matcher({"module": "Accounts"})], json=fx("fields_accounts"))

	def set_answers(self, answers, email=None):
		frappe.db.set_value("Scheduler Booking", self.booking.name, "answers", json.dumps(answers))
		if email:
			frappe.db.set_value("Scheduler Booking", self.booking.name, "invitee_email", email)

	def mock_account_search(self, found):
		if found:
			responses.add(responses.GET, f"{CRM}/Accounts/search", json=fx("accounts_search_found"))
		else:
			responses.add(responses.GET, f"{CRM}/Accounts/search", status=204)

	def mock_tail(self):
		self.mock_no_contact()
		responses.add(responses.POST, f"{CRM}/Contacts", json=fx("contacts_insert"))
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)

	@responses.activate
	def test_company_answer_creates_account_and_links_contact(self):
		self.set_answers({"company": "Demo Co"})
		self.mock_ca_metadata()
		self.mock_account_search(False)
		responses.add(responses.POST, f"{CRM}/Accounts", json=fx("accounts_insert"), status=201)
		self.mock_tail()
		_, job = self.run_crm()
		self.assertEqual(job.status, "Sent", job)
		self.assertEqual(body_of(self.calls_to("POST", "/Accounts")[0])["data"], [{"Account_Name": "Demo Co"}])
		contact = body_of(self.calls_to("POST", "/Contacts")[0])
		self.assertNotIn("duplicate_check_fields", contact)
		self.assertEqual(contact["data"][0]["Account_Name"], {"id": "5000000000666"})
		self.assertEqual(self.external(), {"zoho_account_id": "5000000000666", "zoho_contact_id": "5000000000333", "zoho_event_id": "5000000000444"})

	@responses.activate
	def test_an_existing_account_is_reused(self):
		self.set_answers({"company": "Demo Co"})
		self.mock_ca_metadata()
		self.mock_account_search(True)
		self.mock_tail()
		_, job = self.run_crm()
		self.assertEqual(job.status, "Sent", job)
		self.assertEqual(self.calls_to("POST", "/Accounts"), [])
		self.assertEqual(body_of(self.calls_to("POST", "/Contacts")[0])["data"][0]["Account_Name"], {"id": "5000000000555"})
		crit = parse_qs(urlsplit(self.calls_to("GET", "/Accounts/search")[0].request.url).query)["criteria"][0]
		self.assertEqual(crit, "(Account_Name:equals:Demo Co)")

	@responses.activate
	def test_a_similar_name_is_not_the_account(self):
		"""Zoho's equals behaves like contains: 'Demo Co' must not match 'Demo Company Ltd'."""
		self.set_answers({"company": "Demo"})
		self.mock_ca_metadata()
		self.mock_account_search(True)  # returns "Demo Co"
		responses.add(responses.POST, f"{CRM}/Accounts", json=fx("accounts_insert"), status=201)
		self.mock_tail()
		self.run_crm()
		self.assertEqual(len(self.calls_to("POST", "/Accounts")), 1)

	@responses.activate
	def test_email_domain_is_the_fallback_name(self):
		self.set_answers({}, "ada@acme-labs.io")
		self.mock_ca_metadata()
		self.mock_account_search(False)
		responses.add(responses.POST, f"{CRM}/Accounts", json=fx("accounts_insert"), status=201)
		self.mock_tail()
		self.run_crm()
		self.assertEqual(body_of(self.calls_to("POST", "/Accounts")[0])["data"][0]["Account_Name"], "acme-labs.io")

	@responses.activate
	def test_free_mail_makes_a_contact_with_no_account(self):
		self.set_answers({}, "ada@gmail.com")
		self.mock_ca_metadata()
		self.mock_tail()
		_, job = self.run_crm()
		self.assertEqual(job.status, "Sent", job)
		self.assertEqual(self.calls_to("GET", "/Accounts/search"), [])
		self.assertEqual(self.calls_to("POST", "/Accounts"), [])
		self.assertNotIn("Account_Name", body_of(self.calls_to("POST", "/Contacts")[0])["data"][0])
		event = body_of(self.calls_to("POST", "/Events")[0])["data"][0]
		self.assertNotIn("What_Id", event)
		self.assertNotIn("$se_module", event)
		self.assertNotIn("zoho_account_id", self.external())

	@responses.activate
	def test_an_existing_contact_is_linked_to_the_event_and_never_written(self):
		self.set_answers({"company": "Demo Co"})
		self.mock_ca_metadata()
		self.mock_account_search(True)
		responses.add(responses.GET, f"{CRM}/Contacts/search", json=fx("contacts_search_found_no_account"))
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)
		_, job = self.run_crm()
		self.assertEqual(job.status, "Sent", job)
		self.assertEqual(self.calls_to("POST", "/Contacts"), [])
		self.assertEqual([c for c in responses.calls if c.request.method == "PUT"], [])
		event = body_of(self.calls_to("POST", "/Events")[0])["data"][0]
		self.assertEqual(event["Who_Id"], {"id": "5000000000222"})
		self.assertNotIn("What_Id", event)
		self.assertEqual(self.external()["zoho_contact_id"], "5000000000222")

	@responses.activate
	def test_no_account_is_created_for_an_existing_contact(self):
		self.set_answers({"company": "Typed Co"})
		self.mock_ca_metadata()
		responses.add(responses.GET, f"{CRM}/Contacts/search", json=fx("contacts_search_found_no_account"))
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)
		self.run_crm()
		self.assertEqual(self.calls_to("GET", "/Accounts/search"), [])
		self.assertEqual(self.calls_to("POST", "/Accounts"), [])
		self.assertNotIn("zoho_account_id", self.external())

	@responses.activate
	def test_an_existing_contact_with_an_account_keeps_it_on_the_event(self):
		self.set_answers({"company": "Demo Co"})
		self.mock_ca_metadata()
		found = fx("contacts_search_found_no_account")
		found["data"][0]["Account_Name"] = {"name": "Other Co", "id": "5000000000999"}
		responses.add(responses.GET, f"{CRM}/Contacts/search", json=found)
		responses.add(responses.POST, f"{CRM}/Events", json=fx("events_insert"), status=201)
		self.run_crm()
		event = body_of(self.calls_to("POST", "/Events")[0])["data"][0]
		self.assertEqual(event["What_Id"], {"id": "5000000000999"})
		self.assertEqual(event["$se_module"], "Accounts")
		self.assertEqual([c for c in responses.calls if c.request.method == "PUT"], [])

	@responses.activate
	def test_the_event_has_what_id_and_se_module(self):
		self.set_answers({"company": "Demo Co"})
		self.mock_ca_metadata()
		self.mock_account_search(True)
		self.mock_tail()
		self.run_crm()
		event = body_of(self.calls_to("POST", "/Events")[0])["data"][0]
		self.assertEqual(event["Who_Id"], {"id": "5000000000333"})
		self.assertEqual(event["What_Id"], {"id": "5000000000555"})
		self.assertEqual(event["$se_module"], "Accounts")

	@responses.activate
	def test_cancel_and_reschedule_still_update_the_event(self):
		self.set_answers({"company": "Demo Co"})
		self.mock_ca_metadata()
		self.mock_account_search(True)
		self.mock_tail()
		self.run_crm()
		responses.reset()
		self.mock_ca_metadata()
		responses.add(responses.PUT, f"{CRM}/Events/5000000000444", json=fx("events_update"))
		_, job = self.run_crm("rescheduled")
		self.assertEqual(job.status, "Sent", job)
		put = body_of(self.calls_to("PUT", "/Events/5000000000444")[0])["data"][0]
		for key in ("Who_Id", "What_Id", "$se_module"):
			self.assertNotIn(key, put)
		_, job = self.run_crm("cancelled")
		self.assertEqual(job.status, "Sent", job)
		self.assertTrue(body_of(self.calls_to("PUT", "/Events/5000000000444")[1])["data"][0]["Event_Title"].startswith("Cancelled: "))

	def test_account_name_rules(self):
		class B:
			def __init__(self, email, answers):
				self.invitee_email, self.answers = email, json.dumps(answers)

			def get(self, k):
				return getattr(self, k, None)

		self.assertEqual(zoho_crm.account_name_for(B("a@yahoo.com", {"Company": "X Ltd"})), "X Ltd")
		self.assertEqual(zoho_crm.account_name_for(B("a@yahoo.com", {})), "")
		self.assertEqual(zoho_crm.account_name_for(B("a@acme.io", {})), "acme.io")
		self.assertEqual(zoho_crm.account_name_for(B("bad", {})), "")


class TestCrmSettingsApi(CrmCase):
	def test_a_bad_mode_is_rejected_and_the_three_choices_are_named(self):
		self.as_user(ADMIN)
		with self.assertRaises(frappe.ValidationError):
			api.save_crm_settings({"crm_record_type": "Deal"})
		self.assertEqual(api.save_crm_settings({"crm_record_type": "Contact and Account"})["crm_record_type"], "Contact and Account")
		self.assertEqual(frappe.db.get_single_value("Scheduler Integration Settings", "crm_record_type"), "Contact and Account")

	def test_admin_gets_the_settings_in_the_cards_and_a_host_does_not(self):
		self.as_user(ADMIN)
		self.assertIn("crm_settings", api.get_cards())
		self.as_user(HOST_USER)
		self.assertNotIn("crm_settings", api.get_cards())

	def test_a_non_admin_cannot_save(self):
		self.as_user(HOST_USER)
		with self.assertRaises(frappe.PermissionError):
			api.save_crm_settings({"crm_record_type": "Contact"})
		self.assertNotEqual(frappe.db.get_single_value("Scheduler Integration Settings", "crm_record_type"), "Contact")


def parse_email(call) -> str:
	from urllib.parse import parse_qs, urlsplit

	return parse_qs(urlsplit(call.request.url).query)["email"][0]
