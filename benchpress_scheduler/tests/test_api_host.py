"""T-16: host API for profile, schedules, event types, teams (plan §3.3).

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_api_host
Fixtures use t16.* users and t16-* slugs and are committed, then removed in tearDownClass."""

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.api import host as api
from benchpress_scheduler.tests.test_doctypes import make_booking, make_event, make_host, make_user

A, B, C, ADM = "t16.a@example.com", "t16.b@example.com", "t16.c@example.com", "t16.admin@example.com"
FUTURE = "2031-03-03 09:00:00"
FUTURE_END = "2031-03-03 09:30:00"
WEEK = [{"day": d, "start": "09:00", "end": "17:00"} for d in ("Monday", "Tuesday")]


def as_user(user):
	frappe.set_user(user)


class TestApiHost(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls._cleanup()
		for email, roles in ((A, ["Scheduler Host"]), (B, ["Scheduler Host"]), (C, ["Scheduler Host"]), (ADM, ["Scheduler Admin"])):
			make_user(email, roles)
		cls.ha = make_host(A, "t16-host-a")
		cls.hb = make_host(B, "t16-host-b")
		cls.hc = make_host(C, "t16-host-c")
		cls.team = frappe.get_doc(
			{"doctype": "Scheduler Team", "title": "T16 Team", "slug": "t16-team",
			 "members": [{"host": cls.ha.name, "is_manager": 1}, {"host": cls.hb.name, "is_manager": 0}]}
		).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep: fixtures must survive the user switches of these tests

	@classmethod
	def _cleanup(cls):
		hosts = frappe.get_all("Scheduler Host", filters={"user": ("like", "t16.%")}, pluck="name")
		teams = frappe.get_all("Scheduler Team", filters={"slug": ("like", "t16-%")}, pluck="name")
		events = frappe.get_all("Scheduler Event Type", filters={"host": ("in", hosts or ["~none~"])}, pluck="name")
		events += frappe.get_all("Scheduler Event Type", filters={"team": ("in", teams or ["~none~"])}, pluck="name")
		for name in frappe.get_all("Scheduler Booking", filters={"event_type": ("in", events or ["~none~"])}, pluck="name"):
			frappe.delete_doc("Scheduler Booking", name, force=True, ignore_permissions=True)
		for dt, names in (
			("Scheduler Event Type", events),
			("Scheduler Team", teams),
			("Scheduler Schedule", frappe.get_all("Scheduler Schedule", filters={"host": ("in", hosts or ["~none~"])}, pluck="name")),
		):
			for name in names:
				frappe.delete_doc(dt, name, force=True, ignore_permissions=True)
		for name in hosts:
			frappe.delete_doc("Scheduler Host", name, force=True, ignore_permissions=True)
		for user in frappe.get_all("User", filters={"email": ("like", "t16.%")}, pluck="name"):
			frappe.delete_doc("User", user, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		cls._cleanup()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	# -- profile -----------------------------------------------------------------------------------------
	def test_profile_roundtrip_and_slug_rules(self):
		as_user(A)
		self.assertEqual(api.get_profile()["slug"], "t16-host-a")
		out = api.save_profile({"display_name": "Host Ay", "bio": "<b>Hi</b>", "time_format": "24h", "timezone": "Europe/Berlin"})
		self.assertEqual((out["display_name"], out["bio"], out["time_format"]), ("Host Ay", "Hi", "24 h"))
		for slug in ("team", "r", "e", "embed", "api", "assets", "Bad Slug", "ab", "-abc"):
			with self.assertRaises(frappe.ValidationError, msg=slug) as ctx:
				api.save_profile({"slug": slug})
			self.assertEqual(frappe.local.response["sched_error"]["data"]["fields"], ["slug"])
		with self.assertRaises(frappe.ValidationError):
			api.save_profile({"slug": "t16-host-b"})
		with self.assertRaises(frappe.ValidationError):
			api.save_profile({"timezone": "Mars/Base"})
		self.assertEqual(api.save_profile({"slug": "t16-host-a2"})["slug"], "t16-host-a2")

	def test_profile_cannot_touch_protected_fields(self):
		as_user(A)
		api.save_profile({"user": B, "is_active": 0})
		doc = frappe.get_doc("Scheduler Host", self.ha.name)
		self.assertEqual((doc.user, doc.is_active), (A, 1))

	# -- schedules ---------------------------------------------------------------------------------------
	def test_schedule_save_list_roundtrip(self):
		as_user(A)
		out = api.save_schedule(
			{"title": "Work", "timezone": "Europe/Berlin", "hours": WEEK + [{"day": "Friday", "start": "09:00", "end": "24:00"}],
			 "overrides": [{"date": "2031-12-25", "is_unavailable": 1}, {"date": "2031-12-30", "start": "10:00", "end": "12:00", "date_to": "2031-12-31"}]}
		)
		self.assertEqual(out["is_default"], 1)
		self.assertEqual(out["hours"][2], {"day": "Friday", "start": "09:00", "end": "24:00"})
		self.assertEqual(out["overrides"][1]["date_to"], "2031-12-31")
		self.assertEqual([s["name"] for s in api.list_schedules()], [out["name"]])
		as_user(B)
		self.assertEqual(api.list_schedules(), [])

	def test_schedule_errors_name_the_day(self):
		as_user(A)
		overlap = WEEK + [{"day": "Tuesday", "start": "16:00", "end": "18:00"}]
		with self.assertRaises(frappe.ValidationError):
			api.save_schedule({"title": "W", "timezone": "UTC", "hours": overlap})
		self.assertIn("Tuesday", frappe.local.message_log[-1]["message"])
		frappe.local.message_log = []
		with self.assertRaises(frappe.ValidationError):
			api.save_schedule({"title": "W", "timezone": "UTC", "hours": [{"day": "Wednesday", "start": "17:00", "end": "09:00"}]})
		self.assertIn("Wednesday", frappe.local.message_log[-1]["message"])
		frappe.local.message_log = []
		with self.assertRaises(frappe.ValidationError):
			api.save_schedule({"title": "W", "timezone": "UTC", "hours": [{"day": "Thursday", "start": "9am", "end": "17:00"}]})
		self.assertIn("Thursday", frappe.local.message_log[-1]["message"])
		with self.assertRaises(frappe.ValidationError):
			api.save_schedule({"title": "W", "timezone": "UTC", "hours": [{"day": "Sunday", "start": "09:00", "end": "09:00"}]})
		with self.assertRaises(frappe.ValidationError):
			api.save_schedule({"title": "W", "timezone": "Nowhere/Land", "hours": []})

	def test_schedule_other_host_is_403(self):
		as_user(A)
		mine = api.save_schedule({"title": "Mine", "timezone": "UTC", "hours": WEEK})
		as_user(B)
		with self.assertRaises(frappe.PermissionError):
			api.save_schedule({"name": mine["name"], "title": "Hijack", "timezone": "UTC", "hours": []})
		with self.assertRaises(frappe.PermissionError):
			api.delete_schedule(mine["name"])
		with self.assertRaises(frappe.PermissionError):
			api.save_schedule({"title": "For A", "timezone": "UTC", "host": self.ha.name, "hours": []})
		as_user(A)
		self.assertEqual(api.delete_schedule(mine["name"]), {"ok": True})

	def test_schedule_in_use_is_not_deleted(self):
		as_user(A)
		sch = api.save_schedule({"title": "Used", "timezone": "UTC", "hours": WEEK})
		api.save_event_type({"title": "Uses it", "slug": "t16-uses", "schedule": sch["name"]})
		with self.assertRaises(frappe.ValidationError):
			api.delete_schedule(sch["name"])

	# -- event types -------------------------------------------------------------------------------------
	def _make(self, **kw):
		return api.save_event_type({"title": "Intro", "slug": "t16-intro", "kind": "One-on-one", "duration_minutes": 30, **kw})

	def test_event_type_create_edit_list(self):
		as_user(A)
		et = self._make(questions=[{"key": "company", "label": "Company", "type": "short text", "required": 1}],
			reminders=[{"minutes_before": 60, "recipient": "Both"}])
		self.assertEqual(et["route_key"], "h/t16-host-a/t16-intro")
		self.assertEqual(et["questions"][0]["key"], "company")
		self.assertEqual(et["owner_label"], "T16-Host-A")
		again = api.save_event_type({"name": et["name"], "title": "Intro 2", "questions": []})
		self.assertEqual((again["title"], again["questions"]), ("Intro 2", []))
		rows = api.list_event_types("mine")
		self.assertEqual([r["name"] for r in rows], [et["name"]])
		self.assertEqual(rows[0]["url"], "/book/h/t16-host-a/t16-intro")
		as_user(B)
		self.assertEqual([r for r in api.list_event_types("mine")], [])
		self.assertNotIn(et["name"], [r["name"] for r in api.list_event_types("all")])

	def test_event_type_limits_slug_keys_location(self):
		as_user(A)
		bad = [
			{"duration_minutes": 4}, {"duration_minutes": 721}, {"buffer_before_min": 7}, {"buffer_after_min": 125},
			{"min_notice_minutes": -1}, {"window_days": 0}, {"window_days": 731}, {"max_per_day": 1001},
			{"color": "red"}, {"slug": "team-x!"}, {"slug": "Not Valid"},
			{"questions": [{"key": "a", "label": "A", "type": "short text"}, {"key": "a", "label": "B", "type": "short text"}]},
			{"questions": [{"key": "Bad Key", "label": "A", "type": "short text"}]},
			{"questions": [{"key": "q%d" % i, "label": "Q", "type": "short text"} for i in range(21)]},
			{"reminders": [{"minutes_before": 60, "recipient": "Both"}] * 2},
			{"location_type": "Custom link", "location_value": "http://insecure.example.com"},
			{"location_type": "Google Meet"},
			{"location_type": "Zoho Meeting"},
		]
		for extra in bad:
			with self.assertRaises(frappe.ValidationError, msg=str(extra)[:60]):
				self._make(**extra)
		self.assertEqual(self._make(slug="t16-once")["slug"], "t16-once")
		with self.assertRaises(frappe.ValidationError):
			self._make(slug="t16-once")  # unique per owner
		# the same slug for another host is fine
		as_user(B)
		self.assertEqual(self._make(slug="t16-once")["route_key"], "h/t16-host-b/t16-once")

	def test_same_rules_through_resource_path(self):
		"""/api/resource inserts the same doc: the controller, not only the API, enforces the limits."""
		as_user(A)
		doc = frappe.get_doc({"doctype": "Scheduler Event Type", "owner_kind": "Host", "host": self.ha.name,
			"title": "X", "slug": "t16-res", "kind": "One-on-one", "duration_minutes": 9999, "location_type": "Google Meet"})
		with self.assertRaises(frappe.ValidationError):
			doc.insert()

	def test_event_type_other_host_403(self):
		as_user(A)
		et = self._make()
		as_user(B)
		for call in (
			lambda: api.save_event_type({"name": et["name"], "title": "Hijack"}),
			lambda: api.get_event_type(et["name"]),
			lambda: api.delete_event_type(et["name"]),
			lambda: api.duplicate_event_type(et["name"]),
			lambda: api.set_event_type_active(et["name"], False),
			lambda: api.save_event_type({"title": "For A", "slug": "t16-fora", "host": self.ha.name}),
		):
			with self.assertRaises(frappe.PermissionError):
				call()
		self.assertEqual(frappe.db.get_value("Scheduler Event Type", et["name"], "title"), "Intro")

	def test_team_event_manager_yes_member_no(self):
		team_rows = [{"host": self.ha.name, "role": "Rotating"}, {"host": self.hb.name, "role": "Rotating"}]
		as_user(A)  # manager
		et = api.save_event_type({"owner_kind": "Team", "team": self.team.name, "title": "Team call", "slug": "t16-team-call",
			"kind": "Round robin", "hosts": team_rows})
		self.assertEqual(et["route_key"], "t/t16-team/t16-team-call")
		self.assertEqual(et["owner_label"], "T16 Team")
		self.assertEqual({h["role"] for h in et["hosts"]}, {"Rotating"})
		self.assertEqual(api.save_event_type({"name": et["name"], "title": "Renamed"})["title"], "Renamed")
		as_user(B)  # plain member: may read, may not write
		self.assertEqual(api.get_event_type(et["name"])["title"], "Renamed")
		# DR1-08: each host row carries its photo ('' when none) for the Team tab's list
		frappe.db.set_value("Scheduler Host", self.ha.name, "photo", "/files/t16-a.png")
		self.assertEqual([h["photo"] for h in api.get_event_type(et["name"])["hosts"]], ["/files/t16-a.png", ""])
		frappe.db.set_value("Scheduler Host", self.ha.name, "photo", None)
		self.assertIn(et["name"], [r["name"] for r in api.list_event_types("team")])
		with self.assertRaises(frappe.PermissionError):
			api.save_event_type({"name": et["name"], "title": "No"})
		with self.assertRaises(frappe.PermissionError):
			api.delete_event_type(et["name"])
		with self.assertRaises(frappe.PermissionError):
			api.save_event_type({"owner_kind": "Team", "team": self.team.name, "title": "New", "slug": "t16-new", "kind": "Collective",
				"hosts": team_rows})
		as_user(C)  # outside the team
		with self.assertRaises(frappe.PermissionError):
			api.get_event_type(et["name"])
		self.assertEqual(api.list_event_types("team"), [])
		as_user(A)
		with self.assertRaises(frappe.ValidationError):  # hosts must be team members
			api.save_event_type({"name": et["name"], "hosts": [{"host": self.hc.name, "role": "Rotating"}]})

	def test_saving_hosts_keeps_stored_priority_and_weight(self):
		"""R2-03, plan §3 (no data loss): a save keeps each existing host's stored priority and weight; a new host takes
		the defaults; priority/weight sent in the payload are still ignored (D-2)."""
		as_user(A)  # team manager
		et = api.save_event_type({"owner_kind": "Team", "team": self.team.name, "title": "Keep rows", "slug": "t16-keep-rows",
			"kind": "Round robin", "hosts": [{"host": self.ha.name, "role": "Rotating"}]})
		row = frappe.get_doc("Scheduler Event Type", et["name"]).hosts[0]
		frappe.db.set_value("Scheduler Event Host", row.name, {"priority": "High", "weight": 300})

		def stored():
			return {r.host: (r.role, r.priority, r.weight) for r in frappe.get_doc("Scheduler Event Type", et["name"]).hosts}

		api.save_event_type({"name": et["name"], "hosts": [
			{"host": self.hb.name, "role": "Rotating", "priority": "Low", "weight": 5},
			{"host": self.ha.name, "role": "Fixed", "priority": "Low", "weight": 5},
		]})
		self.assertEqual(stored(), {self.ha.name: ("Fixed", "High", 300), self.hb.name: ("Rotating", "Medium", 100)})
		self.assertEqual([r["host"] for r in api.get_event_type(et["name"])["hosts"]], [self.hb.name, self.ha.name])
		# a save that does not send hosts leaves the rows alone; dropping and re-adding a host starts it from the defaults
		api.save_event_type({"name": et["name"], "title": "Keep rows 2"})
		self.assertEqual(stored()[self.ha.name], ("Fixed", "High", 300))
		api.save_event_type({"name": et["name"], "hosts": [{"host": self.hb.name, "role": "Rotating"}]})
		api.save_event_type({"name": et["name"], "hosts": [{"host": self.hb.name, "role": "Rotating"}, {"host": self.ha.name, "role": "Rotating"}]})
		self.assertEqual(stored()[self.ha.name], ("Rotating", "Medium", 100))

	def test_duplicate_and_active(self):
		as_user(A)
		et = self._make(questions=[{"key": "q1", "label": "Q", "type": "short text"}])
		copy = api.duplicate_event_type(et["name"])
		self.assertNotEqual(copy["name"], et["name"])
		self.assertEqual((copy["is_active"], copy["slug"], copy["title"]), (0, "t16-intro-copy", "Intro (copy)"))
		self.assertEqual(copy["questions"][0]["key"], "q1")
		self.assertEqual(api.duplicate_event_type(et["name"])["slug"], "t16-intro-copy-2")
		self.assertEqual(api.set_event_type_active(copy["name"], True)["is_active"], 1)
		self.assertEqual(api.set_event_type_active(copy["name"], False)["is_active"], 0)

	def test_delete_refused_with_future_bookings(self):
		as_user(A)
		et = self._make(slug="t16-del")
		frappe.set_user("Administrator")
		make_booking(et["name"], self.ha.name, start=FUTURE, end=FUTURE_END, uid="bk_" + "d" * 24)
		as_user(A)
		with self.assertRaises(frappe.ValidationError):
			api.delete_event_type(et["name"])
		self.assertTrue(frappe.db.exists("Scheduler Event Type", et["name"]))
		frappe.set_user("Administrator")
		frappe.db.set_value("Scheduler Booking", "bk_" + "d" * 24, "status", "Cancelled")
		as_user(A)
		with self.assertRaises(frappe.ValidationError):  # past/cancelled bookings still link the record
			api.delete_event_type(et["name"])
		et2 = self._make(slug="t16-del2")
		self.assertEqual(api.delete_event_type(et2["name"]), {"ok": True})
		self.assertFalse(frappe.db.exists("Scheduler Event Type", et2["name"]))

	def test_hosts_picker_has_no_email(self):
		as_user(A)
		rows = api.list_hosts_for_picker()
		self.assertTrue({"t16-host-b"} <= {r["name"] and frappe.db.get_value("Scheduler Host", r["name"], "slug") for r in rows})
		for r in rows:
			self.assertEqual(set(r), {"name", "display_name", "photo"})

	# -- teams -------------------------------------------------------------------------------------------
	def test_team_visibility_and_edit(self):
		as_user(B)
		self.assertEqual([t["name"] for t in api.list_teams()], [self.team.name])
		t = api.get_team(self.team.name)
		self.assertEqual({m["host"] for m in t["members"]}, {self.ha.name, self.hb.name})
		self.assertFalse(t["can_manage"])
		with self.assertRaises(frappe.PermissionError):
			api.save_team({"name": self.team.name, "title": "Mine now"})
		as_user(C)
		self.assertEqual(api.list_teams(), [])
		with self.assertRaises(frappe.PermissionError):
			api.get_team(self.team.name)
		as_user(A)
		with self.assertRaises(frappe.PermissionError):  # only an admin creates teams
			api.save_team({"title": "New team", "slug": "t16-new-team", "members": []})
		as_user(ADM)
		made = api.save_team({"title": "Admin team", "slug": "t16-admin-team", "members": [{"host": self.hc.name, "is_manager": 1}]})
		self.assertEqual(made["members"][0]["is_manager"], 1)
		for slug in ("team", "api"):
			with self.assertRaises(frappe.ValidationError):
				api.save_team({"name": made["name"], "slug": slug})

	def test_manager_edits_the_team_but_not_its_members(self):
		"""SEC-03: a manager may rename the team; only an admin adds or removes members or changes managers."""
		as_user(A)
		same = [{"host": self.ha.name, "is_manager": 1}, {"host": self.hb.name, "is_manager": 0}]
		out = api.save_team({"name": self.team.name, "title": "T16 Team renamed", "members": same})
		self.assertEqual(out["title"], "T16 Team renamed")
		for members in (
			same + [{"host": self.hc.name, "is_manager": 0}],  # add a host from outside the team
			[{"host": self.ha.name, "is_manager": 1}],  # remove a member
			[{"host": self.ha.name, "is_manager": 1}, {"host": self.hb.name, "is_manager": 1}],  # promote a member
		):
			with self.assertRaises(frappe.PermissionError):
				api.save_team({"name": self.team.name, "members": members})
			frappe.db.rollback()
		# the same rule holds outside the app API
		doc = frappe.get_doc("Scheduler Team", self.team.name)
		doc.append("members", {"host": self.hc.name, "is_manager": 0})
		with self.assertRaises(frappe.PermissionError):
			doc.save()
		frappe.db.rollback()
		frappe.set_user("Administrator")
		self.assertEqual(
			sorted(frappe.get_all("Scheduler Team Member", filters={"parent": self.team.name}, pluck="host")),
			sorted([self.ha.name, self.hb.name]),
		)
		as_user(ADM)  # an admin changes the members
		out = api.save_team({"name": self.team.name, "title": "T16 Team", "members": same + [{"host": self.hc.name, "is_manager": 0}]})
		self.assertEqual(len(out["members"]), 3)
		out = api.save_team({"name": self.team.name, "members": same})
		self.assertEqual(len(out["members"]), 2)
		frappe.set_user("Administrator")

	def test_guest_and_wrong_role(self):
		frappe.set_user("Guest")
		for call in (api.get_profile, api.list_schedules, api.list_teams, lambda: api.list_event_types("all")):
			with self.assertRaises(frappe.PermissionError):
				call()

	def test_lists_use_get_list_with_fields(self):
		import inspect
		import re

		src = inspect.getsource(api)
		self.assertNotIn("get_all(", src)
		for call in re.findall(r"frappe\.get_list\((.*?)\n\t\)", src, re.S):
			self.assertIn("fields=", call)
