"""T-38: demo data load, remove, reset (plan section 6).

These tests run the real loader on the test site and put the site back the way they found it
(loaded stays loaded, removed stays removed). They need SCHED_DEMO_PASSWORD in the environment
(the local bench wrapper passes it in) and skip without it, because the loader refuses to create users then.
"""

import io
import json
import os
import smtplib
from contextlib import redirect_stdout
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.demo import data as D
from benchpress_scheduler.demo import load, tools
from benchpress_scheduler.engine import slots

PWD = os.environ.get("SCHED_DEMO_PASSWORD")
APP_DIR = os.path.dirname(os.path.dirname(__file__))
DEMO_LIKE = f"%demo%@{D.DOMAIN}%"


def _counts():
	return {
		"hosts": frappe.db.count("Scheduler Host", {"is_demo": 1}),
		"teams": frappe.db.count("Scheduler Team", {"is_demo": 1}),
		"events": frappe.db.count("Scheduler Event Type", {"is_demo": 1}),
		"bookings": frappe.db.count("Scheduler Booking", {"is_demo": 1}),
		"schedules": frappe.db.count("Scheduler Schedule", {"is_demo": 1}),
		"webhooks": frappe.db.count("Scheduler Webhook", {"url": ("in", D.WEBHOOK_URLS)}),
		"users": frappe.db.count("User", {"name": ("in", D.USER_EMAILS)}),
		"accounts": frappe.db.count("Email Account", {"name": D.OUTBOX_ACCOUNT}),
	}


def _as(user):
	frappe.set_user(user)


class TestQaDemo(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.was_loaded = bool(frappe.db.exists("Scheduler Host", {"user": D.USERS["host1"][0]}))
		if not PWD:
			return
		cls.branding_before = frappe.get_doc("Scheduler Branding").as_dict()

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		if PWD:
			with redirect_stdout(io.StringIO()):
				load.run() if cls.was_loaded else load.remove()
		super().tearDownClass()

	def setUp(self):
		if not PWD:
			self.skipTest("SCHED_DEMO_PASSWORD is not set")
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _run(self, **kw):
		with redirect_stdout(io.StringIO()) as out:
			info = load.run(**kw)
		return info, out.getvalue()

	# ------------------------------------------------------------------------------------ load
	def test_load_twice_gives_one_set(self):
		self._run()
		first = _counts()
		self._run()
		self.assertEqual(_counts(), first)
		self.assertEqual(
			first,
			{"hosts": 4, "teams": 1, "events": 5, "bookings": 8 + D.HISTORY_TOTAL, "schedules": 4, "webhooks": 1, "users": 4, "accounts": 1},
		)
		routes = set(frappe.get_all("Scheduler Event Type", filters={"is_demo": 1}, pluck="route_key"))
		self.assertEqual(
			routes,
			{
				"h/demo-host1/intro-call",
				"t/demo-sales/support-call",
				"t/demo-sales/team-interview",
				"h/demo-host1/product-webinar",
				"h/demo-host2/strategy-consult",
			},
		)
		team = frappe.get_doc("Scheduler Team", {"slug": "demo-sales"})
		self.assertEqual(sorted(m.is_manager for m in team.members), [0, 0, 1])
		roles = {u: set(frappe.get_roles(u)) for u in D.USER_EMAILS}
		self.assertTrue({"Scheduler Admin", "Scheduler Host"} <= roles["demo.admin@example.com"])
		self.assertIn("Scheduler Host", roles["demo.host2@example.com"])
		self.assertNotIn("Scheduler Admin", roles["demo.host2@example.com"])
		# host 2 has the 13:00 to 14:00 gap
		sched = frappe.get_doc("Scheduler Schedule", {"host": frappe.db.get_value("Scheduler Host", {"slug": "demo-host2"})})
		monday = sorted((str(h.start_time).zfill(8), str(h.end_time).zfill(8)) for h in sched.hours if h.weekday == "Monday")
		self.assertEqual(monday, [("09:00:00", "13:00:00"), ("14:00:00", "17:00:00")])
		# one active workspace webhook with all three events, no connection row
		wh = frappe.get_doc("Scheduler Webhook", {"url": D.WEBHOOK_URL})
		self.assertEqual((wh.scope, wh.is_active, len(wh.events)), ("Workspace", 1, 3))
		self.assertEqual(frappe.db.count("Scheduler Connection"), 0)

	def test_demo_day_and_bookings(self):
		info, _ = self._run()
		today = datetime.now(UTC).date()
		day = datetime.strptime(info["demo_day"], "%Y-%m-%d").date()
		self.assertGreater(day, today)
		self.assertLess(day.weekday(), 5)
		self.assertTrue(all(d.weekday() >= 5 for d in (today + timedelta(days=i) for i in range(1, (day - today).days))))
		self.assertEqual(info["pending_day"], str(D.next_working_day(day)))

		by = {}
		for b in frappe.get_all("Scheduler Booking", fields=["name", "status", "start_utc", "event_type", "kind"], filters={"is_demo": 1}):
			by.setdefault(b.status, []).append(b)
		hist_cancelled = D.HISTORY_CANCELLED
		self.assertEqual(
			{k: len(v) for k, v in by.items()},
			{"Completed": 3 + D.HISTORY_TOTAL - hist_cancelled, "Confirmed": 4, "Pending": 1, "Cancelled": hist_cancelled},
		)
		self.assertTrue(all(b.start_utc < datetime.utcnow() for b in by["Completed"] + by["Cancelled"]))
		hosts_done = {
			frappe.get_all("Scheduler Booking Host", filters={"parent": b.name}, pluck="host")[0] for b in by["Completed"]
		}
		self.assertEqual(len(hosts_done), 3)

		consult = frappe.db.get_value("Scheduler Event Type", {"route_key": "h/demo-host2/strategy-consult"})
		host2 = frappe.db.get_value("Scheduler Host", {"slug": "demo-host2"})
		at11 = D.local_to_utc(day, "11:00", "Europe/London")
		match = [b for b in by["Confirmed"] if b.event_type == consult and b.start_utc == at11]
		self.assertEqual(len(match), 1, "host 2 has a confirmed booking at 11:00 London on the demo day")
		self.assertEqual(frappe.get_all("Scheduler Booking Host", filters={"parent": match[0].name}, pluck="host"), [host2])
		hist = [h.action for h in frappe.get_doc("Scheduler Booking", match[0].name).history]
		self.assertEqual(hist, ["created", "accepted"], "made as a request, then accepted")

		webinar = frappe.db.get_value("Scheduler Event Type", {"route_key": "h/demo-host1/product-webinar"})
		seats = [b for b in by["Confirmed"] if b.event_type == webinar]
		self.assertEqual(len(seats), 3)
		self.assertEqual(len({b.start_utc for b in seats}), 1)
		month = slots.get_month_slots(webinar, day.strftime("%Y-%m"))
		first = min((s for s in month if s["start"].replace("Z", "") >= seats[0].start_utc.isoformat()), key=lambda s: s["start"])
		self.assertEqual(first["seats_left"], 7)
		first_of_day = min(
			s["start"] for s in month if D.local_to_utc(day, "00:00", "Asia/Kolkata").isoformat() <= s["start"].rstrip("Z")
		)
		self.assertEqual(first_of_day.rstrip("Z"), seats[0].start_utc.isoformat())

		pending = by["Pending"][0]
		self.assertEqual(pending.event_type, consult)
		self.assertEqual(pending.start_utc, D.local_to_utc(D.next_working_day(day), "15:00", "Europe/London"))

	def test_past_history(self):
		info, _ = self._run()
		self.assertEqual(info["history"], D.HISTORY_TOTAL)
		now = datetime.utcnow()
		rows = frappe.get_all(
			"Scheduler Booking",
			filters={"is_demo": 1, "invitee_email": ("not like", "demo.%")},
			fields=["name", "status", "start_utc", "end_utc", "event_type", "kind", "invitee_email", "invitee_name", "no_show",
				"no_show_marked_by", "no_show_at_utc", "cancel_reason", "session_key"],
		)
		self.assertEqual(len(rows), D.HISTORY_TOTAL)
		# the last 90 days, all in the past, weekdays only
		self.assertTrue(all(r.start_utc < now and r.end_utc < now for r in rows))
		self.assertTrue(all(now - r.start_utc <= timedelta(days=D.HISTORY_DAYS + 3) for r in rows))
		self.assertTrue(all(r.start_utc.weekday() < 5 for r in rows))
		self.assertTrue(all(r.invitee_email.endswith("@example.com") for r in rows))
		# 10 percent cancelled with a reason, about 6 percent no-show, the rest Completed
		cancelled = [r for r in rows if r.status == "Cancelled"]
		shown = [r for r in rows if r.no_show]
		self.assertEqual((len(cancelled), len(shown)), (D.HISTORY_CANCELLED, D.HISTORY_NO_SHOW))
		self.assertTrue(all(r.cancel_reason for r in cancelled))
		self.assertTrue(all(r.status == "Completed" and r.no_show_marked_by and r.no_show_at_utc for r in shown))
		self.assertEqual(sum(r.status == "Completed" for r in rows), D.HISTORY_TOTAL - D.HISTORY_CANCELLED)
		# all five event types and all three hosts that run them; webinar sessions have several seats
		self.assertEqual(len({r.event_type for r in rows}), 5)
		used = set(frappe.get_all("Scheduler Booking Host", filters={"parent": ("in", [r.name for r in rows])}, pluck="host"))
		self.assertEqual(len(used), 3)
		seats = {}
		for r in rows:
			if r.kind == "Group":
				seats.setdefault(r.session_key, []).append(r)
		self.assertEqual(len(seats), len(D.WEBINAR_SEATS))
		self.assertTrue(all(len(v) >= 4 for v in seats.values()))
		# a gentle upward trend: the second half of the 90 days has more than the first
		cut = now - timedelta(days=D.HISTORY_DAYS / 2)
		self.assertGreater(sum(r.start_utc >= cut for r in rows), sum(r.start_utc < cut for r in rows))
		# deterministic: the same day gives the same plan, and a second load gives the same rows (new names)
		today = now.date()
		self.assertEqual(D.history_plan(today), D.history_plan(today))
		before = sorted((r.start_utc, r.invitee_email, r.status) for r in rows)
		self._run()
		again = frappe.get_all(
			"Scheduler Booking", filters={"is_demo": 1, "invitee_email": ("not like", "demo.%")}, fields=["start_utc", "invitee_email", "status"]
		)
		self.assertEqual(before, sorted((r.start_utc, r.invitee_email, r.status) for r in again))
		# the history is in the Reports numbers
		from benchpress_scheduler.api import reports

		frappe.set_user(D.USERS["admin"][0])
		rep = reports.get_report(period="last_90")
		frappe.set_user("Administrator")
		self.assertGreaterEqual(rep["kpis"]["total"]["value"], D.HISTORY_TOTAL)

	def test_collective_loses_the_11_slot_but_intro_call_keeps_it(self):
		info, _ = self._run()
		day = datetime.strptime(info["demo_day"], "%Y-%m-%d").date()
		at11 = D.local_to_utc(day, "11:00", "Europe/London").isoformat() + "Z"
		month = day.strftime("%Y-%m")
		interview = frappe.db.get_value("Scheduler Event Type", {"route_key": "t/demo-sales/team-interview"})
		intro = frappe.db.get_value("Scheduler Event Type", {"route_key": "h/demo-host1/intro-call"})
		self.assertNotIn(at11, [s["start"] for s in slots.get_month_slots(interview, month)])
		self.assertIn(at11, [s["start"] for s in slots.get_month_slots(intro, month)])
		india_1630 = D.local_to_utc(day, "16:30", "Asia/Kolkata").isoformat() + "Z"
		self.assertEqual(india_1630, at11)  # 16:30 India is the same instant as 11:00 London

	def test_load_queues_nothing(self):
		with mock.patch.object(frappe, "enqueue") as enq:
			self._run()
		ours = [c for c in enq.call_args_list if "delete_dynamic_links" not in str(c)]
		self.assertEqual(ours, [], "no mail, webhook or CRM job is enqueued by the load")
		self.assertEqual(frappe.db.count("Scheduler Job"), 0)
		self.assertFalse(frappe.flags.in_demo_load)
		self.assertEqual(frappe.db.count("Email Queue Recipient", {"recipient": ("like", DEMO_LIKE)}), 0)

	def test_password_is_never_printed_or_stored(self):
		_info, printed = self._run()
		self.assertNotIn(PWD, printed)
		from frappe.utils.password import check_password

		for email in D.USER_EMAILS:
			self.assertEqual(check_password(email, PWD), email)
		needle = PWD.encode()
		for base in (os.path.join(APP_DIR, "demo"), os.path.join(APP_DIR, "tests"), os.path.dirname(APP_DIR)):
			for root, dirs, files in os.walk(base):
				dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "__pycache__", "public")]
				for f in files:
					if f.endswith((".py", ".md", ".json", ".txt", ".sh")):
						with open(os.path.join(root, f), "rb") as fh:
							self.assertNotIn(needle, fh.read(), os.path.join(root, f))
		conf = json.dumps(dict(frappe.local.conf), default=str)
		self.assertNotIn(PWD, conf)
		with open(D.WEBHOOK_SECRET_FILE) as fh:
			self.assertEqual(oct(os.stat(D.WEBHOOK_SECRET_FILE).st_mode & 0o777), "0o600")
			self.assertNotEqual(fh.read().strip(), PWD)

	def test_loads_without_developer_mode(self):
		"""A production-like demo site (scheduler_allow_demo, developer mode off) loads the whole set; the webhook
		row is a switched-off placeholder that is never contacted, since http and local addresses are refused there."""
		with mock.patch.dict(frappe.local.conf, {"developer_mode": 0, "scheduler_allow_demo": 1}):
			self._run()
			counts = _counts()
		self.assertEqual(
			counts,
			{"hosts": 4, "teams": 1, "events": 5, "bookings": 8 + D.HISTORY_TOTAL, "schedules": 4, "webhooks": 1, "users": 4, "accounts": 1},
		)
		wh = frappe.get_doc("Scheduler Webhook", {"url": ("in", D.WEBHOOK_URLS)})
		self.assertEqual((wh.url, wh.is_active, len(wh.events)), (D.WEBHOOK_PLACEHOLDER_URL, 0, 3))
		self.assertTrue(wh.paused_reason)
		self.assertEqual(frappe.db.count("Scheduler Job", {"webhook": wh.name}), 0)
		self._run()  # back in developer mode: the local receiver replaces the placeholder
		self.assertEqual(frappe.get_all("Scheduler Webhook", filters={"url": ("in", D.WEBHOOK_URLS)}, pluck="url"), [D.WEBHOOK_URL])

	def test_guard(self):
		self._run()
		before = _counts()
		with mock.patch.dict(frappe.local.conf, {"developer_mode": 0, "scheduler_allow_demo": 0}):
			for fn in (load.run, load.remove):
				with self.assertRaises(frappe.PermissionError):
					fn()
		self.assertEqual(_counts(), before)
		# developer mode alone no longer allows it: it is often set for the whole bench (SEC-02)
		with mock.patch.dict(frappe.local.conf, {"developer_mode": 1, "scheduler_allow_demo": 0}):
			for fn in (load.run, load.remove):
				with self.assertRaises(frappe.PermissionError):
					fn()
		self.assertEqual(_counts(), before)
		# allowed by the site config switch alone
		with mock.patch.dict(frappe.local.conf, {"developer_mode": 0, "scheduler_allow_demo": 1}):
			load._guard()
		# from a web request the site must already be a demo site
		with mock.patch.dict(frappe.local.conf, {"scheduler_allow_demo": 1, "scheduler_demo_mode": 0}), mock.patch.object(
			load, "_in_web_request", return_value=True
		):
			with self.assertRaises(frappe.PermissionError):
				load.reset()
		self.assertEqual(_counts(), before)
		# the loader source never names a site
		for name in ("load.py", "data.py", "tools.py"):
			with open(os.path.join(APP_DIR, "demo", name)) as fh:
				text = fh.read().lower()
			for word in ("scheduler.localhost", "wedding", "schedfresh", "care.benchpress"):
				self.assertNotIn(word, text, f"{name} names a site: {word}")

	def test_site_config_and_mail_account(self):
		self._run()
		with open(frappe.get_site_path("site_config.json")) as fh:
			conf = json.load(fh)
		self.assertEqual((conf.get("mute_emails"), conf.get("scheduler_demo_mode")), (1, 1))
		acct = frappe.get_doc("Email Account", D.OUTBOX_ACCOUNT)
		self.assertEqual((acct.default_outgoing, acct.enable_outgoing), (1, 1))
		# never in the common config
		common = os.path.join(frappe.get_site_path(), "..", "common_site_config.json")
		with open(common) as fh:
			self.assertNotIn("scheduler_demo_mode", json.load(fh))

	# ---------------------------------------------------------------------------------- remove
	def test_remove_leaves_nothing(self):
		self._run()
		with redirect_stdout(io.StringIO()):
			load.remove()
		self.assertEqual(
			_counts(),
			{"hosts": 0, "teams": 0, "events": 0, "bookings": 0, "schedules": 0, "webhooks": 0, "users": 0, "accounts": 0},
		)
		self.assertEqual(tools.find_text(DEMO_LIKE), {})
		# A person the admin invited (not a demo row, is_demo 0) is real data that remove and reset keep by design
		# (load.py); the practice site has one (Ravi Inviteson, docs/guide-project/30-demo-state.md).
		invited = frappe.db.count("Scheduler Host", {"is_demo": 0, "user": ("like", f"%@{D.DOMAIN}")})
		self.assertEqual(
			tools.find_text(f"%@{D.DOMAIN}%"), {"Scheduler Host": invited} if invited else {}, "no @example.com row is left, history included"
		)
		self.assertEqual(frappe.db.count("User", {"name": ("like", "demo.%")}), 0)
		self.assertEqual(frappe.db.count("Email Account", {"email_id": ("like", DEMO_LIKE)}), 0)
		self.assertEqual(frappe.db.count("Scheduler Job"), 0)
		with open(frappe.get_site_path("site_config.json")) as fh:
			conf = json.load(fh)
		for key in D.SITE_CONFIG_KEYS:
			self.assertNotIn(key, conf)
		self.assertFalse(os.path.exists(D.WEBHOOK_SECRET_FILE))
		self.assertEqual(frappe.get_doc("Scheduler Branding").organisation_name, "Benchpress Scheduler")
		# a second remove is harmless
		with redirect_stdout(io.StringIO()):
			load.remove()

	def test_remove_refuses_in_a_web_request(self):
		self._run()
		before = _counts()
		with mock.patch.object(frappe.local, "request", SimpleNamespace(), create=True):
			with self.assertRaises(frappe.PermissionError):
				load.remove()
		self.assertEqual(_counts(), before)

	def test_remove_cleans_what_the_demo_story_creates(self):
		"""A live booking and the demo admin's own event type go away with the rest."""
		self._run()
		host = frappe.db.get_value("Scheduler Host", {"slug": "demo-admin"})
		ev = frappe.get_doc(
			{"doctype": "Scheduler Event Type", "owner_kind": "Host", "host": host, "title": "Sales demo (30 min)",
			 "slug": "sales-demo", "kind": "One-on-one", "duration_minutes": 30, "min_notice_minutes": 0}
		).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		with mock.patch.object(frappe, "enqueue"):
			start = datetime.utcnow().replace(hour=7, minute=30, second=0, microsecond=0) + timedelta(days=3)
			slot = next(s for s in slots.get_month_slots(ev.name, start.strftime("%Y-%m")) if s["start"] > start.isoformat())["start"]
			from benchpress_scheduler.engine import booking as eng

			eng.create(ev.name, slot, name="Asha Demo", email="asha.demo@example.com", tz="Asia/Kolkata", consent=True)
		self.assertGreater(frappe.db.count("Scheduler Job", {"host": host}) + frappe.db.count("Scheduler Job"), 0)
		with redirect_stdout(io.StringIO()):
			load.remove()
		self.assertEqual(frappe.db.count("Scheduler Booking", {"invitee_email": "asha.demo@example.com"}), 0)
		self.assertFalse(frappe.db.exists("Scheduler Event Type", ev.name))
		self.assertEqual(frappe.db.count("Scheduler Job"), 0)
		self.assertEqual(frappe.db.count("Email Queue Recipient", {"recipient": ("like", DEMO_LIKE)}), 0)

	# ----------------------------------------------------------------------------------- reset
	def test_reset_keeps_branding_users_and_sessions(self):
		self._run()
		admin = D.USERS["admin"][0]
		created = {u: frappe.db.get_value("User", u, "creation") for u in D.USER_EMAILS}
		branding = frappe.get_doc("Scheduler Branding")
		branding.organisation_name = "Demo Co Consulting"
		branding.save(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		frappe.db.sql("delete from `tabSessions` where user=%s and sid like 'qa-demo-%%'", admin)
		frappe.db.sql(
			"insert into `tabSessions` (sessiondata, user, ipaddress, lastupdate, status, sid) "
			"values ('{}', %s, '127.0.0.1', now(), 'Active', 'qa-demo-session')",
			admin,
		)
		frappe.db.commit()  # nosemgrep
		frappe.cache.set_value("rl:qa-demo-counter", 5)
		frappe.cache.set_value("rate-limit-counter-qa-demo", 5)
		before_sessions = frappe.db.count("Sessions", {"user": admin})
		before_bookings = set(frappe.get_all("Scheduler Booking", pluck="name"))

		staff = self._staff()
		_as(staff)
		out = load.reset()
		self.assertEqual(frappe.session.user, staff, "pressed as a System Manager, that user stays signed in")
		_as("Administrator")
		self.assertTrue(out["ok"])
		self.assertEqual(frappe.db.count("Sessions", {"user": admin}), before_sessions)
		self.assertEqual({u: frappe.db.get_value("User", u, "creation") for u in D.USER_EMAILS}, created, "users are upserted, never deleted")
		self.assertEqual(frappe.get_doc("Scheduler Branding").organisation_name, "Demo Co Consulting", "branding kept")
		self.assertEqual(_counts()["bookings"], 8 + D.HISTORY_TOTAL)
		self.assertTrue(before_bookings.isdisjoint(frappe.get_all("Scheduler Booking", pluck="name")), "bookings were rebuilt")
		self.assertIsNone(frappe.cache.get_value("rl:qa-demo-counter"))
		self.assertIsNone(frappe.cache.get_value("rate-limit-counter-qa-demo"))
		frappe.db.sql("delete from `tabSessions` where sid='qa-demo-session'")
		frappe.db.commit()  # nosemgrep

		load.reset(with_branding=True)
		self.assertEqual(frappe.get_doc("Scheduler Branding").organisation_name, "Demo Co")

	def _staff(self) -> str:
		"""A System Manager with no scheduler role (Benchpress staff), removed after the test."""
		sm = "t38.sysmgr@example.com"
		if frappe.db.exists("User", sm):
			frappe.delete_doc("User", sm, force=True, ignore_permissions=True)
		frappe.get_doc(
			{"doctype": "User", "email": sm, "first_name": "T38", "send_welcome_email": 0, "roles": [{"role": "System Manager"}]}
		).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep

		def drop():
			_as("Administrator")
			frappe.delete_doc("User", sm, force=True, ignore_permissions=True)
			frappe.db.commit()  # nosemgrep

		self.addCleanup(drop)
		return sm

	def test_reset_is_post_only_and_staff_only(self):
		self._run()
		self.assertIn(load.reset, frappe.whitelisted)
		self.assertEqual(list(frappe.allowed_http_methods_for_whitelisted_func[load.reset]), ["POST"])
		# a Scheduler Admin is the client's admin: refused like a host (SEC-02)
		for user in ("Guest", D.USERS["host1"][0], D.USERS["host3"][0], D.USERS["admin"][0]):
			_as(user)
			with self.assertRaises(frappe.PermissionError):
				load.reset()
		_as("Administrator")
		self.assertEqual(_counts()["bookings"], 8 + D.HISTORY_TOTAL)
		# System Manager passes the role check
		_as(self._staff())
		self.assertTrue(load.reset()["ok"])
		_as("Administrator")

	def test_a_failed_load_leaves_mail_settings_and_keys_as_they_were(self):
		"""SEC-02: the config write and the key wipe must not survive a load that fails part way."""
		from benchpress_scheduler.integrations import google, zoho_oauth

		self._run()
		load._edit_site_config(drop_keys=D.SITE_CONFIG_KEYS)  # a site that is not muted yet
		load._kill("Email Account", [D.OUTBOX_ACCOUNT])
		google.save_client("FAKE-T38-CLIENT.apps.example.com", "FAKE-T38-GOOGLE-SECRET")
		zoho_oauth.save_client("in", "1000.FAKET38", "FAKE-T38-ZOHO-SECRET")
		frappe.db.commit()  # nosemgrep
		with mock.patch.object(load, "_make_bookings", side_effect=RuntimeError("boom")), redirect_stdout(io.StringIO()):
			with self.assertRaises(RuntimeError):
				load.run()
		with open(frappe.get_site_path("site_config.json")) as fh:
			conf = json.load(fh)
		for key in D.SITE_CONFIG_KEYS:  # assertFalse, not assertNotIn: a failure must not print the site config
			self.assertFalse(key in conf, key)
			self.assertFalse(key in frappe.local.conf, key)
		self.assertFalse(frappe.db.exists("Email Account", D.OUTBOX_ACCOUNT))
		self.assertEqual(frappe.db.get_single_value("Google Settings", "client_id"), "FAKE-T38-CLIENT.apps.example.com")
		self.assertEqual(frappe.db.get_single_value("Scheduler Integration Settings", "zoho_client_id"), "1000.FAKET38")
		# a missing password refuses before anything changes
		load._kill("User", [D.USERS["host3"][0]])
		frappe.db.commit()  # nosemgrep
		with mock.patch.dict(os.environ, {load.PASSWORD_ENV: ""}), redirect_stdout(io.StringIO()):
			with self.assertRaises(frappe.ValidationError):
				load.run()
		self.assertFalse("mute_emails" in frappe.local.conf)
		self.assertEqual(frappe.db.get_single_value("Google Settings", "client_id"), "FAKE-T38-CLIENT.apps.example.com")
		# a good load clears the keys and mutes mail again (tearDown of the class loads the set back too)
		self._run()
		self.assertEqual(frappe.db.get_single_value("Google Settings", "client_id"), "")
		self.assertEqual(frappe.local.conf.get("mute_emails"), 1)

	# ----------------------------------------------------------------------------------- mail
	def test_a_test_booking_queues_the_full_mail_and_sends_nothing(self):
		self._run()
		self.assertTrue(frappe.conf.get("mute_emails"))
		from benchpress_scheduler.engine import booking as eng
		from benchpress_scheduler.jobs import runner

		intro = frappe.db.get_value("Scheduler Event Type", {"route_key": "h/demo-host1/intro-call"})
		start = datetime.utcnow() + timedelta(days=5)
		month = slots.get_month_slots(intro, start.strftime("%Y-%m"))
		slot = next(s["start"] for s in month if s["start"] > (start + timedelta(hours=2)).isoformat())
		email = "demo.mailcheck@example.com"
		with mock.patch.object(frappe, "enqueue"), mock.patch.object(smtplib, "SMTP", side_effect=AssertionError("sent")), mock.patch.object(
			smtplib, "SMTP_SSL", side_effect=AssertionError("sent")
		):
			res = eng.create(intro, slot, name="Mail Check", email=email, tz="Europe/London", consent=True)
			jobs = frappe.get_all(
				"Scheduler Job", filters={"booking": res.booking.name, "kind": "mail"}, fields=["name", "payload"]
			)
			mine = [j for j in jobs if json.loads(j.payload)["recipient"] == "invitee"]
			self.assertEqual(len(mine), 1)
			self.assertEqual(runner.run_job(mine[0].name), "ran")
			# R-05: handed to the Email Queue, which a demo site keeps muted: the job waits as Sending
			self.assertEqual(frappe.db.get_value("Scheduler Job", mine[0].name, "status"), "Sending")
			rows = frappe.get_all(
				"Email Queue Recipient", filters={"recipient": email}, fields=["parent", "status"]
			)
			self.assertEqual(len(rows), 1)
			self.assertEqual(rows[0].status, "Not Sent")
			queue = frappe.get_doc("Email Queue", rows[0].parent)
			self.assertEqual(queue.status, "Not Sent")
			self.assertIn("Mail Check", queue.message)
			self.assertIn("text/calendar", queue.message)
			self.assertTrue(frappe.are_emails_muted())
