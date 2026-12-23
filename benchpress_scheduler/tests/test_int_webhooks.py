"""T-18: webhooks. Subscriptions, signed delivery, retries, pause, send test, SSRF.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_int_webhooks

Receivers are loopback servers (developer mode allows loopback for http); no test uses the network.
"""

import json
import re
from datetime import timedelta
from unittest import mock

import frappe

from benchpress_scheduler.api import integrations as api
from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.integrations import signing, webhooks
from benchpress_scheduler.jobs import runner
from benchpress_scheduler.tests import test_int_jobs as base
from benchpress_scheduler.tests.fixtures.local_server import LocalServer

ADMIN = "t11.admin@example.com"
ALL_EVENTS = ["booking.created", "booking.rescheduled", "booking.cancelled"]
SECRET_RE = re.compile(r"^[A-Za-z0-9_\-]{43}$")


class WebhookCase(base.JobCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("User", ADMIN):
			base.make_user(ADMIN, ["Scheduler Admin"])
			frappe.db.commit()  # nosemgrep

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		if frappe.db.exists("User", ADMIN):
			frappe.delete_doc("User", ADMIN, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		super().tearDownClass()

	def reset(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		hooks = frappe.get_all("Scheduler Webhook", filters={"url": ("like", "%t11-%")}, pluck="name")
		for n in frappe.get_all("Scheduler Job", filters={"webhook": ("in", hooks or ["~none~"])}, pluck="name"):
			frappe.delete_doc("Scheduler Job", n, force=True, ignore_permissions=True)
		super().reset()

	def save(self, url, **kw):
		frappe.set_user(ADMIN)
		try:
			out = api.save_webhook({"url": url, "scope": "Workspace", "events": list(ALL_EVENTS), **kw})
		finally:
			frappe.set_user("Administrator")
		frappe.db.commit()  # nosemgrep
		return out

	def hook_for(self, server, **kw):
		out = self.save(f"http://127.0.0.1:{server.port}/t11-hook", **kw)
		return out["webhook"]["name"], out["secret"]

	def webhook_job(self, hook, action="created"):
		names = self.plan_committed(action)
		rows = frappe.get_all("Scheduler Job", filters={"name": ("in", names), "kind": "webhook", "webhook": hook}, pluck="name")
		self.assertEqual(len(rows), 1)
		return rows[0]


class TestSecret(WebhookCase):
	def test_secret_returned_once_and_stored_only_in_the_password_field(self):
		with LocalServer() as s:
			out = self.save(f"http://127.0.0.1:{s.port}/t11-hook")
		secret, name = out["secret"], out["webhook"]["name"]
		self.assertRegex(secret, SECRET_RE)  # token_urlsafe(32) is 43 characters
		self.assertEqual(frappe.get_doc("Scheduler Webhook", name).get_password("secret"), secret)
		self.assertEqual(frappe.db.get_value("Scheduler Webhook", name, "secret"), "*" * len(secret))
		frappe.set_user(ADMIN)
		rows = api.list_webhooks()
		self.assertNotIn(secret, json.dumps(rows))
		self.assertNotIn("secret", rows[0])
		# an update does not return a secret and does not change it
		again = api.save_webhook({"name": name, "url": out["webhook"]["url"], "scope": "Workspace", "events": ["booking.created"]})
		frappe.set_user("Administrator")
		self.assertNotIn("secret", again)
		self.assertEqual(again["webhook"]["events"], ["booking.created"])
		self.assertEqual(frappe.get_doc("Scheduler Webhook", name).get_password("secret"), secret)

	def test_rotate_returns_a_new_secret_once(self):
		with LocalServer() as s:
			out = self.save(f"http://127.0.0.1:{s.port}/t11-hook")
		name = out["webhook"]["name"]
		frappe.set_user(ADMIN)
		new = api.rotate_webhook_secret(name)["secret"]
		rows = api.list_webhooks()
		frappe.set_user("Administrator")
		self.assertRegex(new, SECRET_RE)
		self.assertNotEqual(new, out["secret"])
		self.assertEqual(frappe.get_doc("Scheduler Webhook", name).get_password("secret"), new)
		self.assertNotIn(new, json.dumps(rows))

	def test_only_a_scheduler_admin_may_call_it(self):
		for user in (base.USER, "Guest"):
			frappe.set_user(user)
			for fn, args in (
				(api.list_webhooks, ()),
				(api.save_webhook, ({"url": "https://hooks.example.com/t11-x", "events": ALL_EVENTS},)),
				(api.rotate_webhook_secret, ("x",)),
				(api.delete_webhook, ("x",)),
				(api.send_test_webhook, ("x",)),
			):
				with self.assertRaises(frappe.PermissionError, msg=f"{user} {fn.__name__}"):
					fn(*args)
		frappe.set_user("Administrator")

	def test_input_is_validated(self):
		frappe.set_user(ADMIN)
		for bad in (
			{"url": "", "events": ALL_EVENTS},
			{"url": "http://127.0.0.1:9/t11", "events": []},
			{"url": "http://127.0.0.1:9/t11", "events": ["booking.nope"]},
			{"url": "http://127.0.0.1:9/t11", "events": ALL_EVENTS, "scope": "Everything"},
			{"url": "http://127.0.0.1:9/t11", "events": ALL_EVENTS, "scope": "Team"},
			{"url": "http://127.0.0.1:9/t11", "events": ALL_EVENTS, "team": "no-such-team"},
			{"url": ["x"], "events": ALL_EVENTS},
		):
			with self.assertRaises(frappe.ValidationError, msg=str(bad)):
				api.save_webhook(bad)
		frappe.set_user("Administrator")


class TestSsrf(WebhookCase):
	def test_metadata_address_refused_at_save(self):
		frappe.set_user(ADMIN)
		for url in ("http://169.254.169.254/", "https://169.254.169.254/latest/meta-data", "http://[fe80::1]/t11"):
			with self.assertRaises(frappe.ValidationError, msg=url):
				api.save_webhook({"url": url, "events": ALL_EVENTS})
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("Scheduler Webhook", {"url": ("like", "%169.254%")}), 0)

	def test_metadata_address_refused_at_send(self):
		# a row that got past save (older data, DNS change): the send still refuses
		doc = frappe.get_doc(
			{"doctype": "Scheduler Webhook", "url": "http://169.254.169.254/t11-meta", "scope": "Workspace", "events": [{"event": "booking.created"}]}
		).insert(ignore_permissions=True)
		doc.secret = "s" * 43
		doc.save(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		frappe.set_user(ADMIN)
		out = api.send_test_webhook(doc.name)
		frappe.set_user("Administrator")
		self.assertEqual(out["status_code"], 0)
		self.assertIn("not allowed", out["excerpt"])
		job = self.webhook_job_for(doc.name)
		self.assertEqual(job.status, "Failed")

	def webhook_job_for(self, hook):
		return frappe.get_doc("Scheduler Job", frappe.get_all("Scheduler Job", filters={"webhook": hook}, pluck="name")[0])

	def test_http_needs_developer_mode_and_a_local_address(self):
		with LocalServer() as s:
			url = f"http://127.0.0.1:{s.port}/t11-hook"
			with mock.patch.dict(frappe.conf, {"developer_mode": 1, "scheduler_allow_local_webhooks": 1}):
				webhooks.check_target(url)  # a test site that allows local receivers: fine
			for conf in (
				{"developer_mode": 0, "scheduler_allow_local_webhooks": 1},
				# SEC-13: developer mode alone (often bench-wide) no longer opens loopback and private addresses
				{"developer_mode": 1, "scheduler_allow_local_webhooks": 0},
			):
				with mock.patch.dict(frappe.conf, conf):
					with self.assertRaises(webhooks.ssrf.BlockedURL):
						webhooks.check_target(url)
					with self.assertRaises(webhooks.ssrf.BlockedURL):  # https to a private address too
						webhooks.ssrf.check_url("https://10.0.0.5/t11", resolver=lambda *a, **k: [(2, 1, 6, "", ("10.0.0.5", 443))])
					hook = frappe.get_doc({"doctype": "Scheduler Webhook", "url": url, "scope": "Workspace", "events": [{"event": "booking.created"}]})
					hook.secret = "FAKE-WEBHOOK-SECRET-0123456789"
					with self.assertRaises(frappe.ValidationError):  # the subscription itself refuses http
						hook.insert(ignore_permissions=True)
		with self.assertRaises(webhooks.ssrf.BlockedURL):  # a public address over http, even in developer mode
			webhooks.check_target("http://93.184.216.34/t11")

	def test_redirects_are_not_followed(self):
		with LocalServer(responses=[(302, {"Location": "http://169.254.169.254/latest"})]) as s:
			hook, _ = self.hook_for(s)
			job = self.webhook_job(hook)
			self.assertEqual(runner.run_job(job), "ran")
			self.assertEqual(len(s.seen), 1)
		row = frappe.get_doc("Scheduler Job", job)
		self.assertEqual(row.status, "Failed")
		self.assertIn("302", row.reason)


class TestPlan(WebhookCase):
	def count(self, event, hook):
		names = self.plan_committed(event)
		return frappe.db.count("Scheduler Job", {"name": ("in", names), "kind": "webhook", "webhook": hook})

	def test_each_event_queues_one_job_per_matching_subscription(self):
		with LocalServer() as s:
			hook, _ = self.hook_for(s)
			for i, event in enumerate(("created", "rescheduled", "cancelled")):
				self.booking.reload()
				if event != "created":
					frappe.db.set_value("Scheduler Booking", self.booking.name, "sequence", i)
				self.assertEqual(self.count(event, hook), 1, event)
		jobs = frappe.get_all("Scheduler Job", filters={"webhook": hook}, fields=["action", "payload", "status"])
		self.assertEqual(sorted(j.action for j in jobs), ["cancelled", "created", "rescheduled"])
		self.assertTrue(all(json.loads(j.payload)["delivery_id"].startswith("evt_") for j in jobs))

	def test_event_filter_active_flag_and_scope(self):
		with LocalServer() as s:
			only_created = self.hook_for(s, events=["booking.created"])[0]
			off = self.hook_for(s, is_active=0)[0]
			by_type = self.hook_for(s, scope="Event Type", event_type=self.event.name)[0]
			other = base.make_event(host=self.host2.name, slug="t11-other").insert(ignore_permissions=True)
			other_type = self.hook_for(s, scope="Event Type", event_type=other.name)[0]
			team = frappe.get_doc({"doctype": "Scheduler Team", "title": "Demo Team", "slug": "t18-team"}).insert(ignore_permissions=True)
			frappe.db.set_value("Scheduler Event Type", self.event.name, "team", team.name)
			by_team = self.hook_for(s, scope="Team", team=team.name)[0]
			other_team = self.hook_for(s, scope="Team", team=self.make_other_team())[0]
			frappe.db.commit()  # nosemgrep
			try:
				names = self.plan_committed("created")
				got = set(frappe.get_all("Scheduler Job", filters={"name": ("in", names), "kind": "webhook"}, pluck="webhook"))
				self.assertIn(only_created, got)
				self.assertIn(by_type, got)
				self.assertIn(by_team, got)
				self.assertNotIn(off, got)
				self.assertNotIn(other_type, got)
				self.assertNotIn(other_team, got)
				self.booking.reload()
				frappe.db.set_value("Scheduler Booking", self.booking.name, "sequence", 5)
				names = self.plan_committed("cancelled")
				got = set(frappe.get_all("Scheduler Job", filters={"name": ("in", names), "kind": "webhook"}, pluck="webhook"))
				self.assertNotIn(only_created, got)  # not subscribed to cancelled
				self.assertIn(by_type, got)
			finally:
				frappe.db.set_value("Scheduler Event Type", self.event.name, "team", None)
				frappe.db.set_value("Scheduler Booking", self.booking.name, "sequence", 0)
				for n in (other.name,):
					frappe.db.commit()  # nosemgrep
					self.reset()
					frappe.delete_doc("Scheduler Event Type", n, force=True, ignore_permissions=True)
				for t in frappe.get_all("Scheduler Team", filters={"slug": ("like", "t18-%")}, pluck="name"):
					frappe.delete_doc("Scheduler Team", t, force=True, ignore_permissions=True)
				frappe.db.commit()  # nosemgrep

	def make_other_team(self):
		return frappe.get_doc({"doctype": "Scheduler Team", "title": "Other Team", "slug": "t18-other"}).insert(ignore_permissions=True).name


class TestDelivery(WebhookCase):
	def test_payload_is_signed_over_the_exact_bytes_and_leaks_nothing(self):
		with LocalServer() as s:
			hook, secret = self.hook_for(s)
			job = self.webhook_job(hook)
			self.assertEqual(runner.run_job(job), "ran")
			(seen,) = s.seen
		row = frappe.get_doc("Scheduler Job", job)
		self.assertEqual((row.status, row.response_code, row.attempts), ("Sent", 200, 1))
		hdr = seen["headers"]["Benchpress-Signature"]
		self.assertTrue(signing.verify(secret, seen["body"], hdr))
		self.assertFalse(signing.verify(secret, seen["body"] + b" ", hdr))
		self.assertFalse(signing.verify("another-secret", seen["body"], hdr))
		self.assertEqual(seen["headers"]["Content-Type"], "application/json")
		self.assertEqual(seen["headers"]["Benchpress-Event"], "booking.created")
		payload = json.loads(seen["body"])
		self.assertEqual(seen["headers"]["Benchpress-Delivery"], payload["id"])
		self.assertEqual(set(payload), {"version", "id", "type", "created_at", "data"})
		self.assertEqual(payload["version"], 1)
		self.assertEqual(payload["type"], "booking.created")
		self.assertRegex(payload["created_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
		d = payload["data"]
		self.assertEqual(
			set(d),
			{"booking_uid", "status", "event_type", "hosts", "invitee", "start_utc", "end_utc", "location",
			 "video_link", "answers", "previous_start_utc", "booking_url"},
		)
		self.assertEqual(d["booking_uid"], self.booking.booking_uid)
		self.assertEqual(d["invitee"]["email"], "demo.invitee@example.com")
		self.assertEqual(d["event_type"]["slug"], "t11-call")
		self.assertRegex(d["start_utc"], r"Z$")
		self.assertTrue(d["booking_url"].endswith("/scheduler/bookings/" + self.booking.booking_uid))
		text = seen["body"].decode().lower()
		for needle in ("token", "/book/r", "manage", "secret", secret.lower()):
			self.assertNotIn(needle, text, needle)

	def test_500_then_200_ends_sent_after_a_retry(self):
		with LocalServer(responses=[(500, {})]) as s:
			hook, _ = self.hook_for(s)
			job = self.webhook_job(hook)
			self.assertEqual(runner.run_job(job), "ran")
			row = frappe.get_doc("Scheduler Job", job)
			self.assertEqual(row.status, "Retrying")
			self.assertIn("500", row.reason)
			wait = (row.next_try_at_utc - utcnow()).total_seconds()
			self.assertTrue(50 < wait <= 60, wait)  # first retry: 1 minute
			self.assertEqual(runner.run_job(job), "not_due")
			self.assertEqual(runner.run_job(job, force=True), "ran")
			self.assertEqual(len(s.seen), 2)
			self.assertEqual(s.seen[0]["headers"]["Benchpress-Delivery"], s.seen[1]["headers"]["Benchpress-Delivery"])
		row.reload()
		self.assertEqual((row.status, row.attempts, row.response_code), ("Sent", 2, 200))
		self.assertEqual(frappe.db.get_value("Scheduler Webhook", hook, "failure_count"), 0)

	def test_retry_times_follow_the_schedule_and_a_short_retry_after_does_not_speed_it_up(self):
		with LocalServer(responses=[(503, {"Retry-After": "1"})] * 7) as s:
			hook, _ = self.hook_for(s)
			job = self.webhook_job(hook)
			expected = [60, 300, 1800, 7200, 21600, 86400]
			for i, secs in enumerate(expected):
				runner.run_job(job, force=True)
				row = frappe.get_doc("Scheduler Job", job)
				self.assertEqual(row.status, "Retrying", i)
				wait = (row.next_try_at_utc - utcnow()).total_seconds()
				self.assertTrue(secs - 10 < wait <= secs, (i, wait))
				self.assertEqual(frappe.db.get_value("Scheduler Webhook", hook, "failure_count"), 1)  # one event counted once
			runner.run_job(job, force=True)
		self.assertEqual(frappe.db.get_value("Scheduler Job", job, "status"), "Dead")

	def test_client_error_fails_at_once(self):
		with LocalServer(responses=[(410, {})]) as s:
			hook, _ = self.hook_for(s)
			job = self.webhook_job(hook)
			runner.run_job(job)
		row = frappe.get_doc("Scheduler Job", job)
		self.assertEqual(row.status, "Failed")
		self.assertIn("410", row.reason)

	def test_six_failed_events_in_a_row_pause_the_subscription(self):
		with LocalServer(responses=[(500, {})] * 8) as s:
			hook, _ = self.hook_for(s)
			jobs = []
			for i in range(6):
				frappe.db.set_value("Scheduler Booking", self.booking.name, "sequence", i)
				jobs.append(self.webhook_job(hook, "rescheduled" if i else "created"))
			self.assertEqual(frappe.db.count("Scheduler Job", {"webhook": hook}), 6)
			for i, job in enumerate(jobs):
				runner.run_job(job)
				hookrow = frappe.db.get_value("Scheduler Webhook", hook, ["failure_count", "is_active", "paused_reason"], as_dict=True)
				self.assertEqual(hookrow.failure_count, i + 1)
				self.assertEqual(bool(hookrow.is_active), i < 5)
			self.assertIn("Paused after 6 failed events in a row", hookrow.paused_reason)
			self.assertIn("500", hookrow.paused_reason)
			self.assertEqual(len(s.seen), 6)
			# a paused subscription gets no new jobs and sends nothing for the ones waiting
			frappe.db.set_value("Scheduler Booking", self.booking.name, "sequence", 9)
			self.assertEqual(self.count_new(hook), 0)
			self.assertEqual(runner.run_job(jobs[0], force=True), "ran")
			self.assertEqual(frappe.db.get_value("Scheduler Job", jobs[0], "status"), "Skipped")
			self.assertEqual(len(s.seen), 6)
			# resuming clears the reason and the counter
			frappe.set_user(ADMIN)
			out = api.save_webhook({"name": hook, "url": f"http://127.0.0.1:{s.port}/t11-hook", "events": ALL_EVENTS, "is_active": 1})["webhook"]
			frappe.set_user("Administrator")
		self.assertEqual((out["is_active"], out["paused_reason"], out["failure_count"]), (1, "", 0))
		frappe.db.set_value("Scheduler Booking", self.booking.name, "sequence", 0)

	def count_new(self, hook):
		names = self.plan_committed("cancelled")
		return frappe.db.count("Scheduler Job", {"name": ("in", names), "kind": "webhook", "webhook": hook})

	def test_a_success_resets_the_count(self):
		with LocalServer(responses=[(500, {}), (500, {}), (200, {}), (500, {})]) as s:
			hook, _ = self.hook_for(s)
			jobs = []
			for i in range(4):
				frappe.db.set_value("Scheduler Booking", self.booking.name, "sequence", i)
				jobs.append(self.webhook_job(hook, "rescheduled" if i else "created"))
			counts = []
			for job in jobs:
				runner.run_job(job)
				counts.append(frappe.db.get_value("Scheduler Webhook", hook, "failure_count"))
		frappe.db.set_value("Scheduler Booking", self.booking.name, "sequence", 0)
		self.assertEqual(counts, [1, 2, 0, 1])

	def test_deleted_booking_or_subscription_skips(self):
		with LocalServer() as s:
			hook, _ = self.hook_for(s)
			job = self.webhook_job(hook)
			frappe.set_user(ADMIN)
			api.delete_webhook(hook)
			frappe.set_user("Administrator")
			self.assertFalse(frappe.db.exists("Scheduler Webhook", hook))
			self.assertEqual(frappe.db.get_value("Scheduler Job", job, "status"), "Skipped")
			self.assertEqual(s.seen, [])


class TestSendTest(WebhookCase):
	def test_send_test_posts_booking_test_at_once(self):
		with LocalServer() as s:
			hook, secret = self.hook_for(s)
			frappe.set_user(ADMIN)
			out = api.send_test_webhook(hook)
			frappe.set_user("Administrator")
			(seen,) = s.seen
		self.assertEqual(out, {"status_code": 200, "excerpt": "ok"})
		self.assertTrue(signing.verify(secret, seen["body"], seen["headers"]["Benchpress-Signature"]))
		payload = json.loads(seen["body"])
		self.assertEqual(payload["type"], "booking.test")
		self.assertEqual(seen["headers"]["Benchpress-Event"], "booking.test")
		self.assertIn("example.com", payload["data"]["invitee"]["email"])
		log = frappe.get_all("Scheduler Job", filters={"webhook": hook, "action": "test"}, fields=["status", "response_code"])
		self.assertEqual([(j.status, j.response_code) for j in log], [("Sent", 200)])

	def test_send_test_reports_a_failing_receiver_and_does_not_count_it(self):
		with LocalServer(responses=[(500, {})]) as s:
			hook, _ = self.hook_for(s)
			frappe.set_user(ADMIN)
			out = api.send_test_webhook(hook)
			frappe.set_user("Administrator")
		self.assertEqual(out["status_code"], 500)
		self.assertEqual(frappe.db.get_value("Scheduler Webhook", hook, "failure_count"), 0)

	def test_send_test_translates_its_own_error_and_logs_it_in_english(self):
		message = "This address is not allowed."
		with LocalServer() as s:
			hook, _ = self.hook_for(s)
			frappe.set_user(ADMIN)
			with (
				mock.patch.object(webhooks, "post", side_effect=webhooks.ssrf.BlockedURL(message)),
				mock.patch.object(frappe, "_", side_effect=lambda text, *a, **k: "Nicht erlaubt." if text == message else text),
			):
				out = api.send_test_webhook(hook)
			frappe.set_user("Administrator")
		self.assertEqual(out, {"status_code": 0, "excerpt": "Nicht erlaubt."})
		(log,) = frappe.get_all("Scheduler Job", filters={"webhook": hook, "action": "test"}, fields=["reason", "response_excerpt"])
		self.assertIn(message, log.reason)
		self.assertEqual(log.response_excerpt, message)

	def test_an_error_names_the_address_with_its_port_and_no_query(self):
		from benchpress_scheduler.integrations.base import _safe_url

		self.assertEqual(_safe_url("http://127.0.0.1:9099/hook?token=abc#x"), "http://127.0.0.1:9099/hook")
		self.assertEqual(_safe_url("https://hooks.example.com/a"), "https://hooks.example.com/a")

	def test_unknown_webhook_is_not_found(self):
		frappe.set_user(ADMIN)
		with self.assertRaises(frappe.DoesNotExistError):
			api.send_test_webhook("nope")
		frappe.set_user("Administrator")
