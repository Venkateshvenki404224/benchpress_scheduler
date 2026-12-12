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
				"embed_allowed_origins": "https://a.example.com/\nhttps://a.example.com\nhttp://demo.localhost:8000",
			},
		)
		self.assertEqual(res["default_timezone"], "Europe/Berlin")
		self.assertEqual(res["time_format"], "24 h")
		self.assertEqual((res["default_min_notice_minutes"], res["default_window_days"]), (120, 45))
		self.assertNotIn("show_powered_by", res)  # the credit is fixed (owner, 12 Dec 2026)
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
			"embed_allowed_origins": "https://x.example.com/path",
		}
		for key, bad in cases.items():
			self.assertIn(key, self.fields_of("admin", "save_settings", settings={key: bad}), key)
		# all errors at once
		self.assertEqual(set(self.fields_of("admin", "save_settings", settings=cases)), set(cases))
		self.assertEqual(self.status_of("admin", "save_settings", settings="not json"), 417)

	def test_jitsi_and_request_expiry_are_not_a_scheduler_admins(self):
		# Settings > System, System Manager only (owner, 12 Dec 2026): save_settings ignores them, get_settings leaves them out
		before = frappe.db.get_single_value("Scheduler Settings", "pending_expiry_hours")
		res = self.call("admin", "save_settings", settings={"pending_expiry_hours": 5, "jitsi_base_url": "https://meet.example.com"})
		self.assertNotIn("pending_expiry_hours", res)
		self.assertNotIn("jitsi_base_url", res)
		self.assertEqual(frappe.db.get_single_value("Scheduler Settings", "pending_expiry_hours"), before)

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


# ======================================================================================================
# A-03: assignment rule endpoints, event type assignment_method, booking assigned_by (assignment rules plan §5,
# docs/assignment-rules/41-api.md). Same t37 factory world; rules are titled "A03 ..." and removed in tearDownClass
# (before the factory removes the hosts they link).

RULE = "Scheduler Assignment Rule"
RULE_METHODS = {
	"list_assignment_rules": {},
	"get_assignment_rule_options": {},
	"save_assignment_rule": {"rule": {"title": "A03 sneaky"}},
	"delete_assignment_rule": {"name": "A03-no-such-rule"},
	"set_assignment_rule_enabled": {"name": "A03-no-such-rule", "enabled": False},
}
ASSIGN_KEYS = {"assigned_by", "assignment_method", "assignment_rule", "assignment_rule_title", "rr_last_host", "last_host"}


def _keys_of(obj, out=None):
	out = set() if out is None else out
	if isinstance(obj, dict):
		for k, v in obj.items():
			out.add(k)
			_keys_of(v, out)
	elif isinstance(obj, list):
		for v in obj:
			_keys_of(v, out)
	return out


def _wipe_rules():
	for name in frappe.get_all(RULE, filters={"title": ("like", "A03%")}, pluck="name"):
		frappe.delete_doc(RULE, name, force=True, ignore_permissions=True, delete_permanently=True)


class TestAssignmentRuleApi(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		_wipe_rules()
		cls.w = w = factory.build_world()
		rr = frappe.get_doc("Scheduler Event Type", w.event_rr.name)
		rr.set(
			"questions",
			[
				{"key": "product", "label": "Which product?", "type": "dropdown", "options": "Hardware\nSoftware\nBilling"},
				{"key": "contact", "label": "Work email", "type": "email"},
				{"key": "notes", "label": "Notes", "type": "short text"},
			],
		)
		rr.save(ignore_permissions=True)
		# a second round robin type: host_m rotates, host_a is always included; no "product" question
		cls.rr2 = factory.make_event(
			team=w.team.name,
			kind="Round robin",
			hosts=[{"host": w.host_m.name, "role": "Rotating"}, {"host": w.host_a.name, "role": "Fixed"}],
			questions=[{"key": "notes", "label": "Anything else?", "type": "long text"}],
		)
		cls.hardware = frappe.get_doc(
			{
				"doctype": RULE,
				"title": "A03 Hardware",
				"rule": "Round Robin",
				"priority": 10,
				"event_types": [{"event_type": w.event_rr.name}],
				"question_key": "product",
				"answer_values": "Hardware",
				"hosts": [{"host": w.host_a.name}],
			}
		).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep: the guest booking below commits through the engine

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		_wipe_rules()
		frappe.db.commit()  # nosemgrep
		factory.cleanup()
		super().tearDownClass()

	def tearDown(self):
		frappe.db.rollback()
		frappe.set_user("Administrator")

	def call(self, persona, method, **kw):
		frappe.set_user("Guest" if persona == "guest" else self.w.emails[persona])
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

	def fields_of(self, method, **kw):
		try:
			self.call("admin", method, **kw)
		except frappe.ValidationError as exc:
			self.assertEqual(exc.http_status_code, 417)
			err = frappe.local.response["sched_error"]
			self.assertEqual(err["code"], "INVALID")
			self.assertIsInstance(err["data"]["fields"], dict)
			return err["data"]["fields"]
		self.fail("expected a validation error")

	def payload(self, **kw):
		w = self.w
		data = {
			"title": "A03 Weekend billing",
			"rule": "Load Balancing",
			"priority": 5,
			"event_types": [w.event_rr.name],
			"question_key": "product",
			"answer_values": ["Billing", "Software"],
			"days": ["Sunday", "Saturday"],
			"hosts": [w.host_m.name, w.host_a.name],
		}
		data.update(kw)
		return data

	# -- who may call -------------------------------------------------------------------------------------
	def test_rule_methods_refuse_hosts_a_manager_no_role_and_guest(self):
		for who in ("host_a", "host_b", "manager", "nobody", "guest"):
			for method, kw in RULE_METHODS.items():
				self.assertEqual(self.status_of(who, method, **kw), 403, f"{method} as {who}")
		self.assertFalse(frappe.db.exists(RULE, {"title": "A03 sneaky"}))
		for who in ("admin", "sysmgr"):
			self.assertEqual(self.status_of(who, "list_assignment_rules"), 200, who)
			self.assertEqual(self.status_of(who, "get_assignment_rule_options"), 200, who)
		self.assertEqual(self.status_of("admin", "delete_assignment_rule", name="A03-no-such-rule"), 404)
		self.assertEqual(self.status_of("sysmgr", "set_assignment_rule_enabled", name="A03-no-such-rule", enabled=True), 404)
		self.assertEqual(self.status_of("admin", "save_assignment_rule", rule={"name": "A03-no-such-rule", "title": "x"}), 404)

	# -- options ----------------------------------------------------------------------------------------
	def test_options_list_round_robin_types_with_matchable_questions_and_rotating_hosts(self):
		w = self.w
		res = self.call("admin", "get_assignment_rule_options")
		self.assertEqual(set(res), {"time_zone", "methods", "days", "priority_min", "priority_max", "event_types"})
		self.assertEqual(res["time_zone"], frappe.db.get_single_value("Scheduler Settings", "default_timezone") or "UTC")
		self.assertEqual(res["methods"], ["Round Robin", "Load Balancing"])
		self.assertEqual(res["days"][0], "Monday")
		self.assertEqual((res["priority_min"], res["priority_max"]), (0, 999))
		by_name = {e["name"]: e for e in res["event_types"]}
		for other in (w.event_a.name, w.event_group.name, w.event_collective.name):
			self.assertNotIn(other, by_name)
		rr = by_name[w.event_rr.name]
		self.assertEqual(
			set(rr), {"name", "title", "team", "team_title", "is_active", "assignment_method", "questions", "hosts"}
		)
		self.assertEqual((rr["team"], rr["team_title"], rr["is_active"]), (w.team.name, w.team.title, 1))
		self.assertEqual(rr["assignment_method"], "Round Robin")
		self.assertEqual(
			rr["questions"],
			[
				{"key": "product", "label": "Which product?", "type": "dropdown", "options": ["Hardware", "Software", "Billing"]},
				{"key": "notes", "label": "Notes", "type": "short text", "options": []},
			],
		)  # the email question cannot be matched on (44-ux §2.2 row 3)
		self.assertEqual([h["host"] for h in rr["hosts"]], [w.host_m.name, w.host_a.name])
		self.assertEqual(rr["hosts"][0]["display_name"], w.host_m.display_name)
		# DR1-08: each host carries its photo ('' when none), so the rule editor's list shows the picture
		frappe.db.set_value("Scheduler Host", w.host_m.name, "photo", "/files/dr1-08-m.png")
		try:
			again = {e["name"]: e for e in self.call("admin", "get_assignment_rule_options")["event_types"]}[w.event_rr.name]
			self.assertEqual([h["photo"] for h in again["hosts"]], ["/files/dr1-08-m.png", ""])
		finally:
			frappe.db.set_value("Scheduler Host", w.host_m.name, "photo", None)
		self.assertEqual([h["host"] for h in by_name[self.rr2.name]["hosts"]], [w.host_m.name])  # Fixed hosts are left out
		dump = json.dumps(res)
		for email in w.emails.values():
			self.assertNotIn(email, dump)
		titles = [e["title"] for e in res["event_types"]]
		self.assertEqual([t.casefold() for t in titles], sorted(t.casefold() for t in titles))

	# -- save and list ------------------------------------------------------------------------------------
	def test_save_creates_a_rule_and_the_list_shows_it_in_engine_order(self):
		w = self.w
		row = self.call("admin", "save_assignment_rule", rule=self.payload())
		self.assertEqual(
			set(row),
			{
				"name", "title", "enabled", "priority", "rule", "event_types", "question_key", "question_label",
				"question_type", "answer_values", "days", "hosts", "last_host", "last_host_name",
			},
		)
		self.assertEqual((row["title"], row["enabled"], row["priority"], row["rule"]), ("A03 Weekend billing", 1, 5, "Load Balancing"))
		self.assertEqual(row["event_types"], [{"name": w.event_rr.name, "title": w.event_rr.title, "kind": "Round robin", "is_active": 1}])
		self.assertEqual((row["question_key"], row["question_label"], row["question_type"]), ("product", "Which product?", "dropdown"))
		self.assertEqual(row["answer_values"], ["Billing", "Software"])
		self.assertEqual(row["days"], ["Saturday", "Sunday"])  # Monday to Sunday order
		self.assertEqual(row["hosts"], [{"host": w.host_m.name, "display_name": w.host_m.display_name, "photo": ""}, {"host": w.host_a.name, "display_name": w.host_a.display_name, "photo": ""}])
		self.assertEqual((row["last_host"], row["last_host_name"]), ("", ""))
		doc = frappe.get_doc(RULE, row["name"])
		self.assertEqual((doc.answer_values, doc.disabled), ("Billing\nSoftware", 0))
		self.assertEqual([h.host for h in doc.hosts], [w.host_m.name, w.host_a.name])
		# a second rule with a higher priority comes first; same priority goes by title
		low = self.call("admin", "save_assignment_rule", rule=self.payload(title="A03 Another", priority=5, days=[], question_key="", answer_values=[]))
		top = self.call("admin", "save_assignment_rule", rule=self.payload(title="A03 Top", priority=900, enabled=False))
		self.assertEqual((low["question_key"], low["answer_values"], low["days"]), ("", [], []))
		self.assertEqual(top["enabled"], 0)
		order = [r["title"] for r in self.call("sysmgr", "list_assignment_rules") if r["title"].startswith("A03")]
		self.assertEqual(order, ["A03 Top", "A03 Hardware", "A03 Another", "A03 Weekend billing"])

	def test_save_edits_only_the_keys_sent_and_never_takes_the_pointer(self):
		w = self.w
		row = self.call("admin", "save_assignment_rule", rule=self.payload())
		frappe.db.set_value(RULE, row["name"], "last_host", w.host_m.name)
		row2 = self.call("admin", "save_assignment_rule", rule={"name": row["name"], "priority": 7, "last_host": w.host_a.name, "hosts": [w.host_a.name, w.host_m.name]})
		self.assertEqual(row2["priority"], 7)
		self.assertEqual(row2["title"], "A03 Weekend billing")
		self.assertEqual(row2["answer_values"], ["Billing", "Software"])
		self.assertEqual([h["host"] for h in row2["hosts"]], [w.host_a.name, w.host_m.name])
		self.assertEqual((row2["last_host"], row2["last_host_name"]), (w.host_m.name, w.host_m.display_name))
		new = self.call("admin", "save_assignment_rule", rule=self.payload(title="A03 Fresh", last_host=w.host_a.name))
		self.assertEqual(new["last_host"], "")

	def test_save_refuses_bad_rules_with_every_field_named(self):
		w = self.w
		count = frappe.db.count(RULE)
		self.assertEqual(set(self.fields_of("save_assignment_rule", rule={})), {"title", "event_types", "hosts"})
		cases = [
			({"title": "  "}, "title", "Give the rule a name."),
			({"title": "A03 Hardware"}, "title", "Another rule has this name. Choose another."),
			({"priority": 1000}, "priority", "Enter a whole number from 0 to 999."),
			({"priority": "high"}, "priority", "Enter a whole number from 0 to 999."),
			({"rule": "Weighted"}, "rule", "Choose Round robin or Load balancing."),
			({"event_types": []}, "event_types", "Choose at least one event type."),
			({"event_types": [w.event_a.name]}, "event_types", f"{w.event_a.title} is not a round robin event type any more. Remove it."),
			({"event_types": "not a list ["}, "event_types", None),
			({"event_types": [w.event_rr.name, self.rr2.name]}, "question_key", "This question is not on every chosen event type."),
			({"answer_values": []}, "answer_values", "Choose at least one answer."),
			({"question_key": "notes", "answer_values": ""}, "answer_values", "Enter at least one answer."),
			({"answer_values": {"x": 1}}, "answer_values", None),
			({"days": ["Funday"]}, "days", "Choose days from Monday to Sunday."),
			({"days": ["Monday", "Monday"]}, "days", "These days are chosen twice: Monday."),
			({"hosts": []}, "hosts", "Add at least one host."),
			({"hosts": [w.host_a.name, "t37-no-such-host"]}, "hosts.1", "This host no longer exists. Remove them."),
			({"hosts": [w.host_b.name]}, "hosts.0", None),
			({"hosts": [w.host_a.name, w.host_a.name]}, "hosts.1", None),
			({"hosts": [{"host": w.host_a.name}, 5.5]}, "hosts", None),
		]
		for change, key, message in cases:
			got = self.fields_of("save_assignment_rule", rule=self.payload(**change))
			self.assertIn(key, got, change)
			if message:
				self.assertEqual(got[key], message, change)
		self.assertIn("is not a rotating host on the chosen event types", self.fields_of("save_assignment_rule", rule=self.payload(hosts=[w.host_b.name]))["hosts.0"])
		self.assertEqual(self.status_of("admin", "save_assignment_rule", rule="not json"), 417)
		self.assertEqual(frappe.db.count(RULE), count)  # nothing stored
		# several at once
		got = self.fields_of("save_assignment_rule", rule=self.payload(title="", priority=-1, hosts=[w.host_b.name]))
		self.assertTrue({"title", "priority", "hosts.0"} <= set(got))

	# -- on and off, delete ------------------------------------------------------------------------------
	def test_set_enabled_switches_and_off_works_for_a_broken_rule(self):
		w = self.w
		row = self.call("admin", "save_assignment_rule", rule=self.payload(event_types=[self.rr2.name], question_key="", answer_values=[], hosts=[w.host_m.name]))
		self.assertEqual(self.call("admin", "set_assignment_rule_enabled", name=row["name"], enabled=False)["enabled"], 0)
		self.assertEqual(frappe.db.get_value(RULE, row["name"], "disabled"), 1)
		self.assertEqual(self.call("sysmgr", "set_assignment_rule_enabled", name=row["name"], enabled="true")["enabled"], 1)
		# the event type stops being round robin: the rule can be switched off, not on
		frappe.db.set_value("Scheduler Event Type", self.rr2.name, "kind", "Collective")
		self.assertEqual(self.call("admin", "set_assignment_rule_enabled", name=row["name"], enabled=False)["enabled"], 0)
		got = self.fields_of("set_assignment_rule_enabled", name=row["name"], enabled=True)
		self.assertIn("event_types", got)
		self.assertEqual(frappe.db.get_value(RULE, row["name"], "disabled"), 1)

	def test_delete_keeps_the_title_on_bookings_it_assigned(self):
		w = self.w
		row = self.call("admin", "save_assignment_rule", rule=self.payload())
		frappe.db.set_value("Scheduler Booking", w.booking_team.name, "assignment_rule", row["name"])
		self.assertEqual(self.call("admin", "delete_assignment_rule", name=row["name"]), {"ok": True})
		self.assertFalse(frappe.db.exists(RULE, row["name"]))
		got = frappe.db.get_value("Scheduler Booking", w.booking_team.name, ["assignment_rule", "assignment_rule_title"])
		self.assertEqual(tuple(got), (None, "A03 Weekend billing"))
		self.assertEqual(self.status_of("admin", "delete_assignment_rule", name=row["name"]), 404)

	# -- event type assignment_method ---------------------------------------------------------------------
	def test_event_type_load_and_save_carry_assignment_method(self):
		from benchpress_scheduler.api import host

		ev = self.w.event_rr.name
		frappe.set_user(self.w.emails["manager"])  # the team manager edits the team's event type
		try:
			self.assertEqual(host.get_event_type(name=ev)["assignment_method"], "Round Robin")
			saved = host.save_event_type(event_type={"name": ev, "assignment_method": "Load Balancing"})
			self.assertEqual(saved["assignment_method"], "Load Balancing")
			self.assertEqual(host.get_event_type(name=ev)["assignment_method"], "Load Balancing")
			self.assertNotIn("rr_last_host", saved)
			frappe.local.response = frappe._dict()
			with self.assertRaises(frappe.ValidationError) as ctx:
				host.save_event_type(event_type={"name": ev, "assignment_method": "Weighted"})
			self.assertEqual(ctx.exception.http_status_code, 417)
			self.assertEqual(frappe.local.response["sched_error"]["data"]["fields"], ["assignment_method"])
			self.assertEqual(str(ctx.exception), "Choose how the host is picked.")
			# a save without the key keeps the stored method
			host.save_event_type(event_type={"name": ev, "title": "Demo round robin renamed"})
			self.assertEqual(frappe.db.get_value("Scheduler Event Type", ev, "assignment_method"), "Load Balancing")
		finally:
			frappe.set_user("Administrator")

	# -- booking assigned_by ------------------------------------------------------------------------------
	def test_host_booking_detail_says_who_assigned_it(self):
		from benchpress_scheduler.api import host

		w = self.w
		uid = w.booking_team.name

		def assigned(persona="manager", booking=uid):
			frappe.set_user(w.emails[persona])
			try:
				return host.get_booking(uid=booking)["booking"]["assigned_by"]
			finally:
				frappe.set_user("Administrator")

		# V-01: nothing stored (made before 0.3.0, or seeded history): no line, whatever the event type says now
		frappe.db.set_value("Scheduler Booking", uid, {"assignment_rule": None, "assignment_rule_title": None, "assignment_method": None})
		self.assertIsNone(assigned())
		# the method stored at pick time, not the event type's current one
		frappe.db.set_value("Scheduler Booking", uid, "assignment_method", "Round Robin")
		self.assertEqual(assigned(), {"method": "Round Robin"})
		frappe.db.set_value("Scheduler Event Type", w.event_rr.name, "assignment_method", "Load Balancing")
		self.assertEqual(assigned("admin"), {"method": "Round Robin"})
		frappe.db.set_value("Scheduler Booking", uid, "assignment_method", "Load Balancing")
		frappe.db.set_value("Scheduler Event Type", w.event_rr.name, "assignment_method", "Round Robin")
		self.assertEqual(assigned("admin"), {"method": "Load Balancing"})
		frappe.db.set_value("Scheduler Booking", uid, "assignment_rule", self.hardware.name)
		self.assertEqual(assigned(), {"rule": "A03 Hardware"})
		self.assertEqual(assigned("sysmgr"), {"rule": "A03 Hardware"})
		frappe.db.set_value("Scheduler Booking", uid, {"assignment_rule": None, "assignment_rule_title": "A03 Gone"})
		self.assertEqual(assigned(), {"rule": "A03 Gone", "deleted": True})
		# not round robin: no line at all
		frappe.set_user(w.emails["host_a"])
		try:
			self.assertIsNone(host.get_booking(uid=w.booking_a.name)["booking"]["assigned_by"])
		finally:
			frappe.set_user("Administrator")

	def test_guest_answers_never_carry_assignment_fields(self):
		from benchpress_scheduler.api import host, public

		w = self.w
		ref = frappe.db.get_value("Scheduler Event Type", w.event_rr.name, "route_key")
		start = factory.future_slot(days=12, hour_utc=10)
		frappe.set_user("Guest")
		try:
			page = public.get_public_page(event_ref=ref)
			slots = public.get_slots(event_ref=ref, month=start.strftime("%Y-%m"))
			with mock.patch.object(frappe, "enqueue", lambda *a, **k: None):
				made = public.create_booking(
					event_ref=ref, start=start.strftime("%Y-%m-%dT%H:%M:%SZ"), name="Demo Invitee A03",
					email=f"t37.a03.{frappe.generate_hash(length=6)}@example.com", tz="Europe/Berlin",
					answers={"product": "Hardware"}, consent=True, idempotency_key=f"t37-a03-{frappe.generate_hash(length=12)}",
				)
			got = public.get_booking(token=made["manage_token"])
		finally:
			frappe.set_user("Administrator")
		for label, answer in (("get_public_page", page), ("get_slots", slots), ("create_booking", made), ("get_booking", got)):
			self.assertFalse(_keys_of(answer) & ASSIGN_KEYS, label)
			self.assertNotIn("A03 Hardware", json.dumps(answer, default=str), label)
		# the same booking, seen by an admin, was assigned by the rule
		uid = made["booking"].get("uid") or frappe.db.get_value("Scheduler Booking", {"invitee_name": "Demo Invitee A03"}, "name")
		self.assertEqual(frappe.db.get_value("Scheduler Booking", uid, "assignment_rule"), self.hardware.name)
		frappe.set_user(w.emails["admin"])
		try:
			self.assertEqual(host.get_booking(uid=uid)["booking"]["assigned_by"], {"rule": "A03 Hardware"})
		finally:
			frappe.set_user("Administrator")
