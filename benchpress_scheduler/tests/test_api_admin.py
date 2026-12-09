"""T-17: admin API: settings, branding, hosts, health (plan §3.4).

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_api_admin
Uses the t37 factory world (users t37.*) and invites t17.* users; committed, removed in tearDownClass."""

import json
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.api import admin as api
from benchpress_scheduler.tests import factory

INVITE = "t17.invited@example.com"


class TestAdminApi(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.w = factory.build_world()
		cls._saved = {
			"settings": frappe.get_doc("Scheduler Settings").as_dict(),
			"branding": frappe.get_doc("Scheduler Branding").as_dict(),
		}
		cls.clean_invites()

	@classmethod
	def clean_invites(cls):
		frappe.set_user("Administrator")
		for h in frappe.get_all("Scheduler Host", filters={"user": ("like", "t17.%")}, pluck="name"):
			frappe.delete_doc("Scheduler Host", h, force=True, ignore_permissions=True)
		for u in frappe.get_all("User", filters={"email": ("like", "t17.%")}, pluck="name"):
			frappe.delete_doc("User", u, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		cls.clean_invites()
		factory.cleanup()
		for dt, key in (("Scheduler Settings", "settings"), ("Scheduler Branding", "branding")):
			doc = frappe.get_doc(dt)
			for k, v in cls._saved[key].items():
				if k in api.SETTINGS_FIELDS + api.BRANDING_FIELDS:
					doc.set(k, v)
			doc.save()
		frappe.db.commit()  # nosemgrep
		super().tearDownClass()

	def tearDown(self):
		frappe.db.rollback()
		frappe.set_user("Administrator")

	def as_(self, persona):
		frappe.set_user(self.w.emails[persona])

	def call(self, persona, method, **kw):
		self.as_(persona)
		frappe.local.response = frappe._dict(docs=[])
		try:
			return getattr(api, method)(**kw)
		finally:
			frappe.set_user("Administrator")

	def status_of(self, persona, method, **kw):
		try:
			self.call(persona, method, **kw)
			return 200
		except Exception as exc:  # noqa: BLE001
			return int(getattr(exc, "http_status_code", 500))

	def fields_of(self, persona, method, **kw):
		try:
			self.call(persona, method, **kw)
		except frappe.ValidationError:
			return frappe.local.response["sched_error"]["data"]["fields"]
		self.fail("expected a validation error")

	# -- who may call ---------------------------------------------------------------------------------
	def test_a_host_and_nobody_get_403_on_every_method(self):
		calls = {
			"get_settings": {}, "save_settings": {"settings": {"week_start": "Monday"}}, "get_branding": {},
			"save_branding": {"branding": {"organisation_name": "Evil Co"}}, "list_hosts": {},
			"invite_host": {"email": "t17.nope@example.com", "full_name": "Nope", "timezone": "UTC"},
			"set_host_active": {"name": self.w.host_b.name, "active": False}, "get_health": {},
		}
		for who in ("host_a", "manager", "nobody"):
			for method, kw in calls.items():
				self.assertEqual(self.status_of(who, method, **kw), 403, f"{method} as {who}")
		self.assertFalse(frappe.db.exists("User", "t17.nope@example.com"))
		self.assertNotEqual(frappe.db.get_single_value("Scheduler Branding", "organisation_name"), "Evil Co")
		for who in ("admin", "sysmgr"):
			self.assertEqual(self.status_of(who, "get_settings"), 200)
			self.assertEqual(self.status_of(who, "get_health"), 200)

	# -- settings ---------------------------------------------------------------------------------------
	def test_save_settings_roundtrip_and_sanitising(self):
		res = self.call(
			"admin", "save_settings",
			settings={
				"default_timezone": "Europe/Berlin", "week_start": "Sunday", "time_format": "24h",
				"default_min_notice_minutes": "120", "default_window_days": 45,
				"privacy_policy_url": "https://demo.example.com/privacy",
				"consent_text": "I agree <script>alert(1)</script>to the demo terms",
				"show_powered_by": 0, "embed_allowed_origins": "https://a.example.com/\nhttps://a.example.com\nhttp://demo.localhost:8000",
			},
		)
		self.assertEqual(res["default_timezone"], "Europe/Berlin")
		self.assertEqual(res["time_format"], "24 h")
		self.assertEqual((res["default_min_notice_minutes"], res["default_window_days"], res["show_powered_by"]), (120, 45, 0))
		self.assertNotIn("<", res["consent_text"])
		self.assertEqual(res["embed_allowed_origins"], "https://a.example.com\nhttp://demo.localhost:8000")
		self.assertEqual(self.call("admin", "get_settings")["week_start"], "Sunday")
		# other keys are ignored, not stored
		self.call("admin", "save_settings", settings={"week_start": "Monday", "modified_by": "x", "doctype": "User"})
		self.assertEqual(self.call("admin", "get_settings")["week_start"], "Monday")

	def test_save_settings_rejects_bad_values_naming_the_field(self):
		cases = {
			"default_timezone": "Mars/Base", "week_start": "Friday", "time_format": "36 h",
			"default_min_notice_minutes": -5, "default_window_days": 0, "privacy_policy_url": "javascript:alert(1)",
			"embed_allowed_origins": "https://x.example.com/path", "jitsi_base_url": "http://insecure.example.com",
			"pending_expiry_hours": "many",
		}
		for key, bad in cases.items():
			self.assertIn(key, self.fields_of("admin", "save_settings", settings={key: bad}), key)
		# all errors at once
		self.assertEqual(set(self.fields_of("admin", "save_settings", settings=cases)), set(cases))
		self.assertEqual(self.status_of("admin", "save_settings", settings="not json"), 417)

	def test_settings_and_branding_answers_carry_no_secret(self):
		for method in ("get_settings", "get_branding"):
			dump = json.dumps(self.call("admin", method)).lower()
			for word in ("password", "secret", "token", "client_id"):
				self.assertNotIn(word, dump)

	# -- branding ---------------------------------------------------------------------------------------
	def test_save_branding_sanitises_text_colour_and_url(self):
		res = self.call(
			"admin", "save_branding",
			branding={
				"organisation_name": "  Demo <b>Co</b>  ", "short_name": "Demo", "primary_color": "#0f8c80", "accent_color": "#805DCA",
				"logo": "/files/demo-logo.png", "favicon": "/files/fav.ico", "email_footer_text": "Demo Co, <i>fake</i> street 1",
			},
		)
		self.assertEqual(res["organisation_name"], "Demo Co")
		self.assertEqual(res["primary_color"], "#0F8C80")
		self.assertEqual(res["logo"], "/files/demo-logo.png")
		self.assertNotIn("<", res["email_footer_text"])
		self.assertEqual(self.call("admin", "get_branding")["organisation_name"], "Demo Co")
		self.assertNotIn("password", json.dumps(res).lower())
		# the cache (5 minutes) was cleared: the public helper sees the new name at once
		from benchpress_scheduler import branding

		self.assertEqual(branding.get_branding()["organisation_name"], "Demo Co")

	def test_save_branding_rejects_bad_colour_and_urls(self):
		bad = {
			"primary_color": "red", "accent_color": "#12345", "logo": "javascript:alert(1)", "logo_dark": "https://evil.example.com/x.png",
			"favicon": "/files/../etc/passwd.png",
		}
		got = self.fields_of("admin", "save_branding", branding=bad)
		self.assertEqual(set(got), set(bad))
		for url in ("/files/readme.txt", "data:image/png;base64,AAAA", "/private/files/x.png", "//evil.example.com/a.png"):
			self.assertIn("logo", self.fields_of("admin", "save_branding", branding={"logo": url}), url)
		self.assertIn("organisation_name", self.fields_of("admin", "save_branding", branding={"organisation_name": "   "}))
		self.assertIn("organisation_name", self.fields_of("admin", "save_branding", branding={"organisation_name": "x" * 81}))

	# -- hosts ------------------------------------------------------------------------------------------
	def test_invite_host_creates_a_user_with_only_scheduler_host(self):
		res = self.call("admin", "invite_host", email=" T17.Invited@Example.com ", full_name="Demo <i>Invited</i> Host", timezone="Asia/Kolkata")
		self.assertEqual(res["user"], INVITE)
		self.assertEqual(res["timezone"], "Asia/Kolkata")
		self.assertEqual(res["display_name"], "Demo Invited Host")
		self.assertTrue(res["slug"])
		roles = frappe.get_all("Has Role", filters={"parent": INVITE, "parenttype": "User"}, pluck="role")
		self.assertEqual(roles, ["Scheduler Host"])
		self.assertEqual(frappe.db.get_value("User", INVITE, "enabled"), 1)
		self.assertTrue(frappe.db.exists("Scheduler Host", {"user": INVITE}))
		# the invited user is a host: it reaches the host API and not the admin API
		frappe.set_user(INVITE)
		from benchpress_scheduler.api import host

		self.assertEqual(host.get_profile()["display_name"], "Demo Invited Host")
		with self.assertRaises(frappe.PermissionError):
			api.get_settings()
		frappe.set_user("Administrator")
		listed = {h["user"]: h for h in self.call("admin", "list_hosts")}
		self.assertIn(INVITE, listed)
		self.assertEqual(set(listed[INVITE]), {"name", "user", "display_name", "slug", "timezone", "is_active", "teams", "user_enabled", "upcoming"})

	def test_invite_host_has_no_argument_that_adds_a_role(self):
		import inspect

		self.assertEqual(list(inspect.signature(api.invite_host).parameters), ["email", "full_name", "timezone"])
		# extra arguments (a role, user_type, roles list) are refused before anything is created
		self.as_("admin")
		with self.assertRaises(TypeError):
			api.invite_host(email="t17.sneaky@example.com", full_name="Sneaky", timezone="UTC", roles=["System Manager"])
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("User", "t17.sneaky@example.com"))

	def test_invite_host_validates_and_refuses_an_existing_user(self):
		self.assertIn("email", self.fields_of("admin", "invite_host", email="not-an-email", full_name="X Y", timezone="UTC"))
		self.assertIn("timezone", self.fields_of("admin", "invite_host", email="t17.x@example.com", full_name="X Y", timezone="Nowhere/Land"))
		self.assertIn("full_name", self.fields_of("admin", "invite_host", email="t17.x@example.com", full_name="  ", timezone="UTC"))
		self.assertIn("email", self.fields_of("admin", "invite_host", email=self.w.emails["host_a"], full_name="Dup", timezone="UTC"))
		self.assertFalse(frappe.db.exists("User", "t17.x@example.com"))

	def test_make_me_host_gives_an_admin_a_host_profile_once(self):
		from benchpress_scheduler.tests.test_doctypes import make_user

		owner = "t17.owner@example.com"
		make_user(owner, ["Scheduler Admin"])
		user = frappe.get_doc("User", owner)
		user.update({"first_name": "Demo", "last_name": "Owner"})
		user.save(ignore_permissions=True)  # full_name is set on save, not by a set_value of the parts
		frappe.local.fullnames = {}
		zone = frappe.db.get_single_value("Scheduler Settings", "default_timezone") or "UTC"
		frappe.set_user(owner)
		try:
			res = api.make_me_host()
			self.assertEqual((res["user"], res["display_name"], res["timezone"], res["is_active"]), (owner, "Demo Owner", zone, 1))
			self.assertTrue(res["slug"])
			self.assertIn("Scheduler Host", frappe.get_roles(owner))
			self.assertIn("Scheduler Admin", frappe.get_roles(owner))  # nothing taken away
			from benchpress_scheduler.api import host

			self.assertEqual(host.get_profile()["display_name"], "Demo Owner")  # Settings now loads
			with self.assertRaises(frappe.ValidationError):
				api.make_me_host()  # only once
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("Scheduler Host", {"user": owner}), 1)

	def test_make_me_host_refuses_administrator_and_hosts(self):
		before = frappe.db.count("Scheduler Host")
		with self.assertRaises(frappe.ValidationError):
			api.make_me_host()  # Administrator: a shared account with no real mailbox
		self.assertEqual(self.status_of("host_a", "make_me_host"), 403)  # not an admin
		self.assertEqual(frappe.db.count("Scheduler Host"), before)

	def test_set_host_active_and_list(self):
		hb = self.w.host_b.name
		res = self.call("admin", "set_host_active", name=hb, active=False)
		self.assertEqual(res["is_active"], 0)
		self.assertEqual(frappe.db.get_value("Scheduler Host", hb, "is_active"), 0)
		self.assertEqual(self.call("admin", "set_host_active", name=hb, active=True)["is_active"], 1)
		self.assertEqual(self.status_of("admin", "set_host_active", name="nonexistent", active=True), 404)
		teams = {h["name"]: h["teams"] for h in self.call("admin", "list_hosts")}
		self.assertEqual(teams[self.w.host_m.name], [self.w.team.title])
		self.assertEqual(teams[hb], [])

	# -- health -----------------------------------------------------------------------------------------
	def test_get_health_shape_and_email_ready(self):
		res = self.call("admin", "get_health")
		self.assertEqual(
			set(res),
			{"email_ready", "scheduler_enabled", "mail_failed_7d", "mail_waiting", "calendars_to_reconnect", "queued_jobs", "failed_jobs_24h", "demo_mode", "host_name_set", "link_base_url", "scheduler_paused"},
		)
		self.assertIsInstance(res["queued_jobs"], int)
		accounts = frappe.get_all("Email Account", filters={"enable_outgoing": 1}, pluck="name")
		for n in accounts:
			frappe.db.set_value("Email Account", n, "enable_outgoing", 0)
		frappe.db.commit()  # nosemgrep

		def restore():
			for n in accounts:
				frappe.db.set_value("Email Account", n, "enable_outgoing", 1)
			frappe.local.outgoing_email_account = {}
			frappe.db.commit()  # nosemgrep

		self.addCleanup(restore)
		frappe.local.outgoing_email_account = {}
		conf = frappe._dict({k: v for k, v in frappe.conf.items() if k != "mail_server"})
		with mock.patch.object(frappe, "are_emails_muted", return_value=False), mock.patch.object(frappe, "conf", conf):
			self.assertFalse(self.call("admin", "get_health")["email_ready"])
		restore()
		real = bool(frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1}))
		self.assertEqual(self.call("admin", "get_health")["email_ready"], real)
