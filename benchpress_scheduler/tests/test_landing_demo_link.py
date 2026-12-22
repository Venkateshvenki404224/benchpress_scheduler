"""The product page's "Book a demo" link (landing/demo_link.py), what the page shows of the site (landing/__init__.py)
and the script that rebuilds the page (landing/sync.py). hooks.py `before_tests` marks the default link as made, so the
hosts other tests make get none; each test here starts from a site that has none."""

import re
from datetime import timedelta
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate

from benchpress_scheduler import landing
from benchpress_scheduler.api import admin, public
from benchpress_scheduler.benchpress_scheduler.doctype.scheduler_settings.scheduler_settings import SettingsError
from benchpress_scheduler.engine.slots import utcnow
from benchpress_scheduler.landing import demo_link, sync
from benchpress_scheduler.setup import install
from benchpress_scheduler.tests import factory
from benchpress_scheduler.tests.test_int_headers import run as header_run

SETTINGS, EVENT, HOST, SCHEDULE = demo_link.SETTINGS, demo_link.EVENT, demo_link.HOST, "Scheduler Schedule"
FRESH = {
	"demo_event_type": "",
	"demo_link_created": 0,
	"demo_link_pending": 0,
	"landing_headline": "",
	"landing_intro": "",
	"landing_button_label": "",
	"landing_show_software": 1,
	"show_powered_by": 1,
}
MARKS_LEFT = re.compile(r"__[A-Z]+(?:_[A-Z]+)*__|<!--/?(?:demo|powered|software)-->")


class DemoLinkCase(IntegrationTestCase):
	def setUp(self):
		frappe.db.savepoint("landing_test")
		frappe.set_user("Administrator")
		# every other host and System Manager of the test site steps aside
		frappe.db.set_value(HOST, {"is_active": 1}, "is_active", 0)
		managers = frappe.get_all("Has Role", {"parenttype": "User", "role": "System Manager"}, pluck="parent")
		frappe.db.set_value("User", {"name": ("in", managers), "enabled": 1}, "enabled", 0)
		frappe.db.set_single_value(SETTINGS, FRESH)
		frappe.db.set_single_value("Website Settings", "home_page", "")
		frappe.flags.pop("sched_product_page_on", None)
		frappe.local.message_log = []

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.flags.pop("sched_product_page_on", None)
		frappe.db.rollback(save_point="landing_test")
		for doctype in (SETTINGS, "Website Settings", "Scheduler Branding"):
			frappe.clear_document_cache(doctype, doctype)
		frappe.local.message_log = []

	# -- helpers
	def person(self, key: str, *roles: str) -> str:
		return factory.make_user(f"landing.{key}@example.com", list(roles))

	def host(self, key: str, hours: bool = False, zone: str = "Europe/Berlin", **values):
		user = self.person(key, "Scheduler Host")
		host = frappe.get_doc(
			{"doctype": HOST, "user": user, "slug": f"landing-{key}", "display_name": f"Demo {key}", "timezone": zone, **values}
		).insert(ignore_permissions=True)
		if hours:
			factory.make_schedule(host.name, zone)
			host.reload()
		return host

	def switch(self, on: bool, user: str = "Administrator"):
		frappe.local.message_log = []  # Frappe 16.0 also tells about the usernames of the people made above
		frappe.set_user(user)
		doc = frappe.get_doc("Website Settings")
		doc.home_page = "product" if on else ""
		doc.save()  # with the user's own permissions: only a Website Manager may turn the page on
		frappe.set_user("Administrator")
		frappe.flags.pop("sched_product_page_on", None)

	def setting(self, field: str):
		return frappe.db.get_single_value(SETTINGS, field)

	def quiet_host(self, key: str, **values):
		"""A host from before this app version: no default link was made for them."""
		with mock.patch.object(demo_link, "ensure_default_link"):
			return self.host(key, **values)

	def switch_page_without_trigger(self):
		frappe.db.set_single_value("Website Settings", "home_page", "product")

	def clear_hours(self, host, **override):
		"""The host keeps their schedule, without weekly hours, with one date override if asked."""
		schedule = frappe.get_doc(SCHEDULE, {"host": host.name})
		schedule.update({"hours": [], "overrides": [override] if override else []})
		schedule.save(ignore_permissions=True)
		return schedule

	def set_active(self, host, value: int):
		host = frappe.get_doc(HOST, host.name)
		host.is_active = value
		host.save()

	def assert_waiting(self, host, before: dict, added=(0, 0, 1)):
		self.assertEqual(self.added(before), added)
		self.assertEqual((self.event().host, self.event().is_active, self.setting("demo_link_pending")), (host.name, 0, 1))
		self.assertNotIn("/book/", self.html())

	def counts(self) -> dict:
		return {doctype: frappe.db.count(doctype) for doctype in (HOST, SCHEDULE, EVENT)}

	def added(self, before: dict) -> tuple:
		return tuple(count - before[doctype] for doctype, count in self.counts().items())

	def migrate(self):
		demo_link.ensure_default_link()  # what setup/install.py `_run` calls

	def event(self):
		return frappe.get_doc(EVENT, self.setting("demo_event_type"))

	def html(self) -> str:
		return landing.render_page("test-nonce")

	def save_settings(self, **values):
		doc = frappe.get_doc(SETTINGS)
		doc.update(values)
		doc.save()
		return doc


class TestDefaultLink(DemoLinkCase):
	def test_install_with_no_host_makes_nothing(self):
		self.person("manager", "System Manager")
		before, roles = self.counts(), frappe.db.count("Has Role")
		with mock.patch.object(frappe.db, "commit"):
			install._run()
		self.assertEqual(self.added(before), (0, 0, 0))
		self.assertEqual(frappe.db.count("Has Role"), roles)
		self.assertFalse(self.setting("demo_link_created"))
		self.switch_page_without_trigger()
		self.migrate()  # the page is on: still nobody is made a host
		self.assertEqual(self.added(before), (0, 0, 0))

	def test_migrate_with_a_host_makes_one_waiting_event_type(self):
		with mock.patch.object(demo_link, "ensure_default_link"):
			host = self.host("alex")
		before = self.counts()
		self.migrate()
		self.assertEqual(self.added(before), (0, 0, 1))
		event = self.event()
		self.assertEqual(
			(event.host, event.title, event.slug, event.kind, event.duration_minutes, event.location_type, event.is_secret, event.is_active),
			(host.name, "Book a demo", "book-a-demo", "One-on-one", 30, "Jitsi", 1, 0),
		)
		self.assertTrue(self.setting("demo_link_created") and self.setting("demo_link_pending"))
		self.migrate()
		self.assertEqual(self.added(before), (0, 0, 1))

	def test_migrate_with_the_page_on_turns_it_on_for_a_host_people_can_already_book(self):
		host = self.quiet_host("alex", hours=True)
		factory.make_event(host=host.name)
		self.switch_page_without_trigger()
		before = self.counts()
		self.migrate()
		self.assertEqual(self.added(before), (0, 0, 1))
		self.assertEqual((self.event().is_active, self.setting("demo_link_pending")), (1, 0))
		self.assertEqual(demo_link.resolve().state, "working")

	def test_migrate_with_the_page_on_publishes_nobody_new(self):
		self.switch_page_without_trigger()
		for key, hours, other in (("alex", False, {"is_active": 1}), ("blair", True, None), ("casey", True, {"is_active": 0})):
			with self.subTest(key):
				host = self.quiet_host(key, hours=hours)
				if other:
					factory.make_event(host=host.name, **other)
				before = self.counts()
				self.migrate()
				self.assert_waiting(host, before)
				self.migrate()
				self.assert_waiting(host, before)
				self.switch(False)
				self.switch(True)  # someone turns the page on themselves: now it is live
				self.assertEqual(demo_link.resolve().state, "working")
				frappe.db.set_value(HOST, host.name, "is_active", 0)
				frappe.db.set_single_value(SETTINGS, FRESH)

	def test_doing_what_the_panel_says_after_migrate_gives_a_working_button(self):
		self.switch_page_without_trigger()
		host = self.quiet_host("alex")
		self.migrate()
		status = admin.get_landing_link_status()
		self.assertEqual((status["page_on"], status["state"], status["owner"]), (True, "pending", "Demo alex"))
		self.assertFalse(status["next_owner"]["has_hours"])
		factory.make_schedule(host.name)
		self.assertTrue(admin.get_landing_link_status()["next_owner"]["has_hours"])
		event = self.event()
		event.is_active = 1
		event.save()
		self.assertEqual(admin.get_landing_link_status()["state"], "working")
		self.assertIn("/book/", self.html())

	def test_a_new_host_does_not_publish_the_host_who_waits(self):
		self.switch_page_without_trigger()
		waiting = self.quiet_host("alex")
		self.migrate()
		before = self.counts()
		self.host("blair")
		self.assert_waiting(waiting, before, (1, 0, 0))

	def test_a_host_who_comes_or_returns_never_turns_on_the_link_of_another(self):
		self.switch_page_without_trigger()
		waiting = self.quiet_host("alex", hours=True)
		self.migrate()
		factory.make_event(host=waiting.name)  # people can book the waiting host by now
		before = self.counts()
		other = self.host("blair", hours=True)
		self.assert_waiting(waiting, before, (1, 1, 0))
		self.set_active(other, 0)
		self.set_active(other, 1)
		self.assert_waiting(waiting, before, (1, 1, 0))
		frappe.db.set_value("User", waiting.user, "enabled", 0)  # nor takes it over when its host has left
		self.set_active(other, 0)
		self.set_active(other, 1)
		self.assert_waiting(waiting, before, (1, 1, 0))

	def test_a_returning_host_without_hours_does_not_pass_the_link_on(self):
		self.switch_page_without_trigger()
		waiting = self.quiet_host("alex", hours=True)
		self.migrate()
		self.clear_hours(waiting)
		other = self.quiet_host("blair", hours=True)
		factory.make_event(host=other.name)
		before = self.counts()
		self.set_active(waiting, 0)
		self.set_active(waiting, 1)
		self.assert_waiting(waiting, before, (0, 0, 0))

	def test_hours_of_the_default_schedule(self):
		self.switch_page_without_trigger()
		schedule = frappe.get_doc(SCHEDULE, self.host("alex", zone="Asia/Tokyo").default_schedule)
		self.assertEqual(schedule.timezone, "Asia/Tokyo")
		self.assertEqual([row.weekday for row in schedule.hours], list(demo_link.WORKDAYS))
		self.assertEqual({(str(row.start_time), str(row.end_time)) for row in schedule.hours}, {("9:00:00", "17:00:00")})

	def test_a_host_who_is_switched_on_again(self):
		host = self.quiet_host("alex")
		frappe.db.set_value(HOST, host.name, "is_active", 0)
		self.switch(True)
		self.assertFalse(self.setting("demo_link_created"))
		self.set_active(host, 1)
		self.assertEqual((self.event().host, demo_link.resolve().state), (host.name, "working"))
		# the same with a link that waits
		self.set_active(host, 0)
		self.switch(False)
		event = self.event().name
		frappe.db.set_value(EVENT, event, "is_active", 0)
		frappe.db.set_single_value(SETTINGS, "demo_link_pending", 1)
		self.switch(True)
		self.assertTrue(self.setting("demo_link_pending"))
		self.set_active(host, 1)
		self.assertEqual((self.event().name, demo_link.resolve().state), (event, "working"))

	def test_saving_an_active_host_does_nothing(self):
		host = self.quiet_host("alex")
		self.set_active(host, 1)
		self.assertFalse(self.setting("demo_link_created"))

	def test_the_app_works_before_migrate_has_added_the_settings(self):
		fields = ("demo_event_type", "demo_link_created", "demo_link_pending")
		self.addCleanup(frappe.clear_cache, doctype=SETTINGS)
		frappe.db.delete("DocField", {"parent": SETTINGS, "fieldname": ("in", fields)})
		frappe.db.delete("Singles", {"doctype": SETTINGS, "field": ("in", fields)})
		frappe.clear_cache(doctype=SETTINGS)
		frappe.db.value_cache.clear()
		host = self.host("alex", hours=True)
		event = factory.make_event(host=host.name)
		event.is_active = 0
		event.save()
		frappe.delete_doc(EVENT, event.name)
		self.set_active(host, 0)
		self.set_active(host, 1)
		self.switch(True)
		self.assertNotIn("/book/", self.html())

	def test_the_first_host_gets_the_link_and_keeps_the_hours(self):
		self.switch_page_without_trigger()
		host = self.host("alex")
		self.assertTrue(host.default_schedule)
		host.bio = "Hello"
		host.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value(HOST, host.name, "default_schedule"), host.default_schedule)
		self.assertEqual(self.event().host, host.name)
		self.assertEqual(demo_link.resolve().state, "working")
		before = self.counts()
		self.host("blair")
		self.assertEqual(self.added(before), (1, 0, 0))

	def test_a_demo_host_never_takes_it(self):
		self.host("demo", hours=True, is_demo=1)
		self.assertFalse(self.setting("demo_link_created"))
		self.migrate()
		self.assertFalse(self.setting("demo_link_created"))

	def test_owner_order(self):
		with mock.patch.object(demo_link, "ensure_default_link"):
			first, with_hours = self.host("alex"), self.host("blair", hours=True)
			gone = self.host("casey", hours=True)
		frappe.db.set_value(HOST, first.name, "creation", "2020-01-02 00:00:00")
		frappe.db.set_value(HOST, gone.name, "creation", "2020-01-01 00:00:00")
		frappe.db.set_value("User", gone.user, "enabled", 0)
		self.assertEqual(demo_link.pick_owner().host, with_hours.name)
		empty = self.clear_hours(with_hours)
		self.assertEqual(demo_link.pick_owner().host, first.name)  # hours can be added for them, never to a schedule
		self.assertFalse(demo_link.pick_owner().has_hours)
		empty.append("hours", {"weekday": "Monday", "start_time": "09:00", "end_time": "10:00"})
		empty.save(ignore_permissions=True)
		self.assertEqual(demo_link.pick_owner().host, with_hours.name)
		frappe.db.set_value(HOST, with_hours.name, "is_active", 0)
		self.assertEqual(demo_link.pick_owner().host, first.name)
		frappe.db.set_value(HOST, first.name, "is_active", 0)
		self.assertIsNone(demo_link.pick_owner())
		old, new = self.person("old", "System Manager"), self.person("new", "System Manager")
		frappe.get_doc("User", first.user).add_roles("System Manager")
		frappe.db.set_value("User", old, "creation", "2020-01-01 00:00:00")
		self.assertIsNone(demo_link.pick_owner())
		self.assertEqual(demo_link.pick_owner(new).user, new)
		self.assertEqual(demo_link.pick_owner("Administrator").user, old)
		self.assertIsNone(demo_link.pick_owner(first.user))  # switched off: not switched on again, and nobody in their place
		scheduler_admin, website_manager = self.person("admin", "Scheduler Admin"), self.person("web", "Website Manager")
		self.assertEqual(demo_link.pick_owner(scheduler_admin).user, scheduler_admin)
		self.assertIsNone(demo_link.pick_owner(website_manager))


class TestSwitchOn(DemoLinkCase):
	def assert_bookable_by(self, user: str, before: dict):
		self.assertEqual(self.added(before), (1, 1, 1))
		event = self.event()
		self.assertEqual(frappe.db.get_value(HOST, event.host, "user"), user)
		self.assertIn("Scheduler Host", frappe.get_roles(user))
		self.assertEqual(demo_link.resolve().state, "working")
		self.assert_has_slots(event)

	def assert_has_slots(self, event):
		month = (frappe.utils.now_datetime() + timedelta(days=7)).strftime("%Y-%m")
		self.assertTrue(public.get_slots(event.route_key, month)["slots"])

	def test_by_a_system_manager(self):
		self.person("older", "System Manager")
		me, before = self.person("me", "System Manager", "Website Manager"), self.counts()
		self.switch(True, me)
		self.assert_bookable_by(me, before)
		messages = [message.message for message in frappe.local.message_log]
		self.assertEqual(messages, ["T37 now takes demo bookings. Their name, photo and free times are public."])

	def test_a_website_manager_enrols_nobody(self):
		self.person("older", "System Manager")
		me = self.person("me", "Website Manager")
		for inactive_host in (False, True):
			if inactive_host:
				with mock.patch.object(demo_link, "ensure_default_link"):
					factory.make_host(me, "landing-me")
				frappe.db.set_value(HOST, {"user": me}, "is_active", 0)
			before, roles = self.counts(), frappe.db.count("Has Role")
			self.switch(True, me)
			self.assertTrue(landing.is_on())
			self.assertEqual(self.added(before), (0, 0, 0))
			self.assertEqual(frappe.db.count("Has Role"), roles)
			self.assertEqual(admin.get_landing_link_status()["state"], "missing")
			self.assertNotIn("/book/", self.html())
			self.switch(False)

	def test_a_website_manager_publishes_only_a_host_people_can_already_book(self):
		me = self.person("me", "Website Manager")
		for made_before in (True, False):
			for key, hours, other in (("alex", False, True), ("blair", True, False), ("casey", True, True)):
				with self.subTest(key, made_before=made_before):
					host = self.quiet_host(f"{key}-{made_before}".lower(), hours=hours)
					if other:
						factory.make_event(host=host.name)
					if made_before:
						self.migrate()
					before = self.counts()
					self.switch(True, me)
					if hours and other:
						self.assertEqual((self.event().host, demo_link.resolve().state), (host.name, "working"))
					else:
						self.assert_waiting(host, before, (0, 0, 0 if made_before else 1))
						status = admin.get_landing_link_status()
						self.assertEqual((status["state"], status["next_owner"]["has_hours"]), ("pending", hours))
					self.switch(False)
					frappe.db.set_value(HOST, host.name, "is_active", 0)
					frappe.db.set_single_value(SETTINGS, FRESH)

	def test_a_website_manager_does_not_turn_on_a_waiting_team_event_type(self):
		host = self.host("alex")
		team = factory.make_team("Demo team", "landing-team", [(host.name, True)])
		event = self.event()
		event.update({"owner_kind": "Team", "team": team.name, "host": None, "kind": "Collective"})
		event.append("hosts", {"host": host.name, "role": "Fixed"})
		event.save()
		self.switch(True, self.person("me", "Website Manager"))
		self.assertEqual((self.event().is_active, self.setting("demo_link_pending")), (0, 1))

	def test_an_admin_whose_host_profile_is_off_enrols_nobody_else(self):
		self.person("older", "System Manager")
		me = self.quiet_host("me").user
		frappe.get_doc("User", me).add_roles("System Manager", "Website Manager")
		frappe.db.set_value(HOST, {"user": me}, "is_active", 0)
		before = self.counts()
		frappe.set_user(me)
		status = admin.get_landing_link_status()
		self.assertEqual((status["state"], status["next_owner"]), ("missing", None))
		self.switch(True, me)
		self.assertEqual(self.added(before), (0, 0, 0))
		self.assertNotIn("/book/", self.html())

	def test_only_a_website_manager_can_turn_it_on(self):
		self.host("alex", hours=True)
		for role in ("System Manager", "Scheduler Admin", "Scheduler Host"):
			with self.assertRaises(frappe.PermissionError):
				self.switch(True, self.person("me", role))
			frappe.set_user("Administrator")
		self.assertFalse(self.event().is_active)

	def test_by_administrator_takes_the_oldest_system_manager(self):
		older = self.person("older", "System Manager")
		frappe.db.set_value("User", older, "creation", "2020-01-01 00:00:00")
		self.person("newer", "System Manager")
		before = self.counts()
		self.switch(True)
		self.assert_bookable_by(older, before)

	def test_with_only_administrator_there_is_no_link_until_a_host_exists(self):
		before = self.counts()
		self.switch(True)
		self.assertEqual(self.added(before), (0, 0, 0))
		self.assertEqual(demo_link.status()["state"], "missing")
		self.assertNotIn("/book/", self.html())
		self.host("alex")
		self.assertEqual(demo_link.resolve().state, "working")

	def test_saving_other_website_settings_does_nothing(self):
		me = self.person("me", "System Manager", "Website Manager")
		self.switch(True)
		before = self.counts()
		frappe.db.set_single_value(SETTINGS, "demo_link_created", 0)
		frappe.set_user(me)
		doc = frappe.get_doc("Website Settings")
		doc.title_prefix = "x"
		doc.save()
		self.assertEqual(self.added(before), (0, 0, 0))

	def test_the_waiting_event_type_is_turned_on_with_hours(self):
		host = self.host("alex")
		self.assertFalse(host.default_schedule)
		self.switch(True)
		event = self.event()
		self.assertEqual((event.is_active, event.host, self.setting("demo_link_pending")), (1, host.name, 0))
		self.assert_has_slots(event)
		self.assertEqual(frappe.local.message_log, [])  # nobody was made a host

	def test_existing_hours_are_kept(self):
		host = self.host("alex", hours=True)
		before = self.counts()
		self.switch(True)
		self.assertEqual(self.added(before), (0, 0, 0))
		self.assertEqual(self.event().host, host.name)

	def test_an_empty_schedule_is_never_filled(self):
		host = self.host("alex", hours=True)
		self.clear_hours(host)
		shown = admin.get_landing_link_status()["next_owner"]
		self.assertEqual(shown, {"display_name": "Demo alex", "has_hours": False, "gets_hours": False})
		before = self.counts()
		self.switch(True)
		self.assertEqual(self.added(before), (0, 0, 0))
		self.assertFalse(frappe.db.count("Scheduler Schedule Hours", {"parent": host.default_schedule}))
		self.assertEqual((self.event().host, demo_link.resolve().state), (host.name, "no_hours"))

	def test_it_moves_to_a_host_with_hours_when_its_host_has_none(self):
		empty = self.host("alex", hours=True)
		self.clear_hours(empty)
		other = self.host("blair", hours=True)
		self.assertEqual(admin.get_landing_link_status()["next_owner"]["display_name"], "Demo blair")
		self.switch(True)
		self.assertEqual((self.event().host, demo_link.resolve().state), (other.name, "working"))

	def test_date_overrides_count_until_they_have_passed(self):
		host = self.host("alex", hours=True)
		today = getdate(utcnow())
		opening = {"start_time": "09:00", "end_time": "12:00"}
		for days, closed, usable in ((10, 0, True), (-10, 0, False), (10, 1, False)):
			self.clear_hours(host, date_from=add_days(today, days), is_unavailable=closed, **({} if closed else opening))
			self.assertEqual(demo_link.pick_owner().has_hours, usable, (days, closed))
			self.assertEqual(admin.get_landing_link_status()["next_owner"]["has_hours"], usable)
		schedule = self.clear_hours(host, date_from=add_days(today, 10), **opening)
		self.switch(True)
		self.assertEqual(demo_link.resolve().state, "working")
		event = self.event()
		self.assertTrue(public.get_slots(event.route_key, add_days(today, 10).strftime("%Y-%m"))["slots"])
		schedule.append("overrides", {"date_from": add_days(today, 10), "is_unavailable": 1})
		schedule.save(ignore_permissions=True)
		self.assertEqual(demo_link.resolve().state, "no_hours")  # a closed row removes the whole date

	def test_a_waiting_team_event_type_is_described_as_it_is(self):
		host = self.host("alex", hours=True)
		self.host("blair", hours=True)
		team = factory.make_team("Demo team", "landing-team", [(host.name, True)])
		event = self.event()
		event.update({"owner_kind": "Team", "team": team.name, "host": None, "title": "Meet the team"})
		event.append("hosts", {"host": host.name, "role": "Fixed"})
		event.kind = "Collective"
		event.save()
		self.assertTrue(self.setting("demo_link_pending"))
		shown = admin.get_landing_link_status()
		self.assertEqual((shown["state"], shown["title"], shown["owner"], shown["next_owner"]), ("working", "Meet the team", "Demo team", None))
		self.switch(True)
		self.assertEqual((self.event().name, demo_link.resolve().state), (event.name, "working"))
		self.assertIn(f"/book/{event.route_key}", self.html())

	def test_it_moves_when_its_host_has_left(self):
		left = self.host("alex")
		event = self.event().name
		frappe.db.set_value("User", left.user, "enabled", 0)
		self.switch(True)
		self.assertEqual((self.setting("demo_link_pending"), demo_link.resolve().state), (1, "off"))  # nobody to move to
		self.switch(False)
		me = self.person("me", "System Manager", "Website Manager")
		self.assertTrue(admin.get_landing_link_status()["next_owner"]["gets_hours"])
		self.switch(True, me)
		self.assertEqual(self.event().name, event)
		self.assertEqual(frappe.db.get_value(HOST, self.event().host, "user"), me)
		self.assertEqual(self.event().route_key, f"h/{frappe.db.get_value(HOST, {'user': me}, 'slug')}/book-a-demo")
		self.assertEqual(demo_link.resolve().state, "working")

	def test_the_next_owner_shown_is_the_person_who_gets_it(self):
		self.person("older", "System Manager")
		me = self.person("me", "System Manager", "Website Manager")
		frappe.db.set_value("User", me, "full_name", "Sam Rivera")
		frappe.set_user(me)
		shown = admin.get_landing_link_status()
		self.assertEqual((shown["page_on"], shown["state"]), (False, "missing"))
		self.assertEqual(shown["next_owner"], {"display_name": "Sam Rivera", "has_hours": False, "gets_hours": True})
		self.switch(True, me)
		self.assertEqual(frappe.db.get_value(HOST, self.event().host, "display_name"), "Sam Rivera")


class TestChoiceIsKept(DemoLinkCase):
	def other_event(self, **values):
		return factory.make_event(host=self.event().host, **values)

	def test_edits_survive_migrate(self):
		self.host("alex", hours=True)
		self.switch(True)
		event = self.event()
		event.update({"title": "Meet us", "duration_minutes": 45, "slug": "meet-us"})
		event.save()
		before = self.counts()
		self.migrate()
		self.assertEqual(self.added(before), (0, 0, 0))
		self.assertEqual((self.event().title, self.event().duration_minutes, self.event().slug), ("Meet us", 45, "meet-us"))
		self.assertIn("/meet-us", self.html())  # a renamed link is followed

	def test_a_choice_made_while_it_waits_is_final(self):
		self.host("alex", hours=True)
		waiting = self.event()
		for choice in (self.other_event().name, ""):
			frappe.db.set_single_value(SETTINGS, {"demo_event_type": waiting.name, "demo_link_pending": 1})
			self.save_settings(demo_event_type=choice)
			self.assertFalse(self.setting("demo_link_pending"))
			self.switch(True)
			self.migrate()
			self.assertEqual(self.setting("demo_event_type") or "", choice)
			self.assertFalse(frappe.db.get_value(EVENT, waiting.name, "is_active"))
			self.switch(False)

	def test_a_choice_made_before_the_default_is_never_replaced(self):
		with mock.patch.object(demo_link, "ensure_default_link"):
			host = self.host("alex", hours=True)
		chosen = factory.make_event(host=host.name)
		self.save_settings(demo_event_type=chosen.name)
		before = self.counts()
		self.migrate()
		self.assertEqual((self.added(before), self.setting("demo_event_type")), ((0, 0, 0), chosen.name))
		self.save_settings(demo_event_type="")
		self.migrate()
		self.assertEqual((self.added(before), self.setting("demo_event_type") or ""), ((0, 0, 0), ""))

	def test_none_chosen_before_the_default_exists_is_kept(self):
		self.save_settings(demo_event_type="", demo_link_created=1)  # what Workspace sends for None
		self.switch(True)
		before = self.counts()
		self.host("alex", hours=True)
		self.assertEqual(self.added(before), (1, 1, 0))
		self.assertEqual(admin.get_landing_link_status()["state"], "none")

	def test_deleting_it_is_final(self):
		self.host("alex", hours=True)
		frappe.delete_doc(EVENT, self.event().name)
		self.assertEqual((self.setting("demo_event_type") or "", self.setting("demo_link_pending")), ("", 0))
		before = self.counts()
		self.migrate()
		self.switch(True)
		self.host("blair", hours=True)
		self.assertEqual(self.added(before), (1, 1, 0))
		self.assertEqual(demo_link.status()["state"], "none")

	def test_switching_the_event_type_by_hand_is_final(self):
		self.host("alex", hours=True)
		for value in (1, 0):
			event = self.event()
			event.is_active = value
			event.save()
			self.assertFalse(self.setting("demo_link_pending"))
		self.switch(True)
		self.assertFalse(self.event().is_active)

	def test_saving_other_settings_keeps_it_waiting(self):
		self.host("alex", hours=True)
		self.save_settings(week_start="Sunday")  # the chosen event type is Off: never checked again
		self.assertTrue(self.setting("demo_link_pending"))


class TestErrors(DemoLinkCase):
	def test_a_failure_never_stops_the_save_around_it(self):
		def fail(*args):
			frappe.db.set_single_value(SETTINGS, "demo_link_created", 1)
			frappe.throw("Something broke")

		with mock.patch.object(demo_link, "create", side_effect=fail):
			host = self.host("alex")
		self.assertTrue(frappe.db.exists(HOST, host.name))
		self.assertFalse(self.setting("demo_link_created"))
		self.assertEqual(frappe.local.message_log, [])
		self.assertFalse(frappe.flags.sched_demo_link_running)

	def test_a_deadlock_is_raised(self):
		with mock.patch.object(demo_link, "create", side_effect=frappe.QueryDeadlockError):
			with self.assertRaises(frappe.QueryDeadlockError):
				self.host("alex")
		self.assertFalse(frappe.flags.sched_demo_link_running)


class TestStates(DemoLinkCase):
	def setUp(self):
		super().setUp()
		self.owner = self.host("alex", hours=True)
		self.switch(True)

	def assert_state(self, state: str):
		link = demo_link.resolve()
		self.assertEqual(link.state, state)
		self.assertEqual("/book/" in self.html(), state == "working")
		self.assertEqual("embed.js" in self.html(), state == "working")
		return link

	def test_working_and_each_reason_it_is_hidden(self):
		link = self.assert_state("working")
		self.assertEqual((link.path, link.embed_path), ("/book/h/landing-alex/book-a-demo", "/book/e/h/landing-alex/book-a-demo"))
		for doctype, name, field, state in (
			(EVENT, self.event().name, "is_active", "off"),
			(HOST, self.owner.name, "is_active", "owner_off"),
			("User", self.owner.user, "enabled", "owner_off"),
		):
			frappe.db.set_value(doctype, name, field, 0)
			self.assert_state(state)
			frappe.db.set_value(doctype, name, field, 1)
		frappe.db.set_value(HOST, self.owner.name, "default_schedule", None)
		self.assert_state("no_hours")
		schedule = frappe.db.get_value(SCHEDULE, {"host": self.owner.name})
		frappe.db.set_value(EVENT, self.event().name, "schedule", schedule)  # its own schedule comes first
		self.assert_state("working")
		frappe.db.delete("Scheduler Schedule Hours", {"parent": schedule})
		self.assert_state("no_hours")
		self.save_settings(demo_event_type="")
		self.assert_state("none")

	def test_a_renamed_host_is_followed(self):
		self.owner.slug = "landing-renamed"
		self.owner.save(ignore_permissions=True)
		self.assertEqual(self.assert_state("working").path, "/book/h/landing-renamed/book-a-demo")

	def test_a_lookup_error_hides_the_button_and_the_page_opens(self):
		with mock.patch.object(demo_link, "resolve", side_effect=RuntimeError):
			self.assertNotIn("/book/", self.html())

	def test_team_event_types(self):
		second = self.host("blair")
		team = factory.make_team("Demo team", "landing-team", [(self.owner.name, True), (second.name, False)])
		hosts = [{"host": self.owner.name, "role": "Rotating"}, {"host": second.name, "role": "Rotating"}]
		robin = factory.make_event(team=team.name, kind="Round robin", hosts=hosts)
		self.save_settings(demo_event_type=robin.name)
		link = self.assert_state("working")  # one rotating host with hours is enough
		self.assertEqual((admin.get_landing_link_status()["owner"], link.path), ("Demo team", f"/book/{robin.route_key}"))
		together = factory.make_event(team=team.name, kind="Collective", hosts=[{**host, "role": "Fixed"} for host in hosts])
		self.save_settings(demo_event_type=together.name)
		self.assert_state("no_hours")
		factory.make_schedule(second.name)
		self.assert_state("working")
		frappe.db.set_value("Scheduler Team", team.name, "is_active", 0)
		self.assert_state("owner_off")

	def test_the_page_reads_the_host_once_and_never_their_name(self):
		with mock.patch.object(demo_link, "get_owner_name", side_effect=AssertionError), mock.patch.object(
			frappe.db, "sql", wraps=frappe.db.sql
		) as sql:
			self.assertIn("/book/", self.html())
		reads = [str(call.args[0]) for call in sql.call_args_list if call.args and "tabScheduler Host`" in str(call.args[0])]
		self.assertEqual(len(reads), 1, reads)

	def test_status_names_no_account(self):
		status = admin.get_landing_link_status()
		self.assertEqual(
			status,
			{
				"page_on": True,
				"state": "working",
				"title": "Book a demo",
				"owner": "Demo alex",
				"path": "/book/h/landing-alex/book-a-demo",
				"next_owner": None,
			},
		)

	def test_status_and_settings_are_for_admins(self):
		scheduler_admin = self.person("admin", "Scheduler Admin")
		frappe.set_user(scheduler_admin)
		self.assertEqual(admin.get_landing_link_status()["state"], "working")
		self.save_settings(landing_headline="Ours")
		for user in (self.owner.user, "Guest"):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError):
				admin.get_landing_link_status()
			with self.assertRaises(frappe.PermissionError):
				self.save_settings(landing_headline="Theirs")

	def test_the_setting_is_checked_when_it_changes(self):
		off = factory.make_event(host=self.owner.name, is_active=0)
		with self.assertRaises(SettingsError) as raised:
			self.save_settings(demo_event_type=off.name)
		self.assertEqual(raised.exception.fields, {"demo_event_type": "This event type is off. Turn it on or choose another."})
		secret = factory.make_event(host=self.owner.name, is_secret=1)
		self.save_settings(demo_event_type=secret.name)
		with self.assertRaises(SettingsError) as raised:
			self.save_settings(landing_headline="x" * 101, landing_button_label="x" * 41, landing_intro="x" * 301)
		self.assertEqual(set(raised.exception.fields), {"landing_headline", "landing_button_label", "landing_intro"})


class TestPage(DemoLinkCase):
	def setUp(self):
		super().setUp()
		self.host("alex", hours=True)
		self.switch(True)

	def set_brand(self, **values):
		frappe.db.set_single_value("Scheduler Branding", values)

	def assert_whole(self, html: str):
		self.assertIsNone(MARKS_LEFT.search(html))
		inline = re.findall(r"<script\b(?![^>]*\bsrc=)[^>]*>", html)
		self.assertEqual(inline, ['<script nonce="test-nonce">'] * 2)

	def test_the_page_of_a_site_that_changed_nothing(self):
		self.set_brand(organisation_name="Benchpress Scheduler", logo="", favicon="")
		html = self.html()
		self.assert_whole(html)
		self.assertIn("<title>Benchpress Scheduler: scheduling on your own server</title>", html)
		self.assertIn('<h1 id="hero-title">Scheduling on your own server.</h1>', html)
		self.assertIn(f'<link rel="icon" href="{landing.LOGO}">', html)
		link = '<a class="btn btn-primary" href="/book/h/landing-alex/book-a-demo" data-benchpress-popup data-url="/book/e/h/landing-alex/book-a-demo" data-title="Book a demo">Book a demo</a>'
		self.assertEqual(html.count(link), 3)
		self.assertEqual(html.count("data-benchpress-floating"), 1)
		self.assertEqual(re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html), ['<script async src="/assets/benchpress_scheduler/embed.js">'])
		self.assertNotRegex(html, r"https?://[^\"' ]*/book/")
		for gone in ("scheduler.benchpress.cloud", "demo-host1", "alendly", "plan-calc", "r-seats-n"):
			self.assertNotIn(gone, html)

	def test_the_sites_own_name_logo_and_texts(self):
		self.set_brand(organisation_name="Northwind", logo="/files/northwind.png", favicon="/files/northwind.ico")
		self.save_settings(landing_headline="Meet Northwind", landing_intro="Pick a time\nthat suits you.", landing_button_label="Talk to us")
		html = self.html()
		self.assert_whole(html)
		self.assertIn("<title>Northwind: Meet Northwind</title>", html)
		self.assertIn('<h1 id="hero-title">Meet Northwind</h1>', html)
		self.assertIn('content="Pick a time that suits you."', html)
		self.assertIn("<p>Pick a time that suits you.</p>", html)
		self.assertEqual(html.count('src="/files/northwind.png"'), 2)
		self.assertIn('<link rel="icon" href="/files/northwind.ico">', html)
		self.assertIn('aria-label="Northwind, top of page"', html)
		self.assertEqual(html.count('data-title="Talk to us"'), 4)
		self.assertIn('data-label="Talk to us"', html)
		self.assertNotIn("Book a demo", html)

	def test_a_private_logo_falls_back(self):
		self.set_brand(logo="/private/files/northwind.png", favicon="/private/files/northwind.ico")
		html = self.html()
		self.assertNotIn("/private/files/", html)
		self.assertEqual(html.count(f'src="{landing.LOGO}"'), 2)

	def test_typed_markup_and_marks_stay_text(self):
		evil = '"><script>alert(1)</script>__CSP_NONCE__<!--demo-->'
		fields = ("landing_headline", "landing_intro", "landing_button_label")
		frappe.db.set_single_value(SETTINGS, dict.fromkeys(fields, evil))  # stored before the settings cleaned it
		html = self.html()
		self.assertNotIn("<script>alert(1)", html)
		self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;__CSP_NONCE__&lt;!--demo--&gt;", html)
		self.assertEqual(html.count("test-nonce"), 2)

	def test_each_block_can_be_hidden(self):
		repo = "https://github.com/Venkateshvenki404224/benchpress_scheduler"
		self.save_settings(show_powered_by=0)
		html = self.html()
		self.assert_whole(html)
		self.assertNotIn("Powered by", html)
		self.assertIn("Free software under the GNU AGPL v3.", html)
		self.save_settings(show_powered_by=1, landing_show_software=0)
		html = self.html()
		self.assert_whole(html)
		self.assertEqual(html.count('<a class="powered"'), 2)
		for gone in ('href="#pricing"', 'id="pricing"', 'id="install"', 'href="#install"', "Install it free"):
			self.assertNotIn(gone, html)
		self.assertIn(f'<a href="{repo}">Source on GitHub</a>', html)  # the AGPL source offer stays
		self.assertIn(">Licence</a>", html)
		self.assertEqual(html.count("data-benchpress-popup"), 3)
		self.save_settings(demo_event_type="")
		html = self.html()
		self.assert_whole(html)
		for gone in ("/book/", "Book a demo", "embed.js", "short call", "scroll-padding-bottom"):
			self.assertNotIn(gone, html)
		self.assertIn("See how it works", html)

	def test_the_popup_can_open_when_other_websites_are_allowed(self):
		self.save_settings(embed_allowed_origins="https://www.example.com")
		policy = header_run("/book/e/h/landing-alex/book-a-demo").get("Content-Security-Policy")
		self.assertEqual(policy.split("; ")[-1], "frame-ancestors 'self' https://www.example.com")


GITHUB = "https://github.com/Venkateshvenki404224/benchpress_scheduler"
DEMO = '<a class="btn btn-primary" href="https://scheduler.benchpress.example.com/book/h/benchpress/demo">Book a demo</a>'
# The parts of the design page that sync.py changes, written out so that a wrong rule in sync.py cannot hide here
DESIGN = f"""<title>Benchpress Scheduler: scheduling on your own server</title>
<meta name="description" content="Self-hosted booking links and team scheduling. Try how it works in your browser: book a time, change the rules, race fifty people for one slot.">
<link rel="icon" href="assets/logo.svg" type="image/svg+xml">
<style>
  .plan-main, .plan-calc {{ padding: 1px; }}
  .plan-calc {{ a: b; }}
  .plan-calc h3 {{ a: b; }}
  .plan-calc .src {{ a: b; }}
  .cmp {{ a: b; }}
  .cmp a {{ a: b; }}
  .cmp b {{ a: b; }}
  .cmp c {{ a: b; }}
  .cmp d {{ a: b; }}
  .cmp e {{ a: b; }}
  .cmp f {{ a: b; }}
</style>
</head>
<a class="brand" href="#top" aria-label="Benchpress Scheduler, top of page"><img src="assets/logo.svg" alt="" width="28" height="28">Benchpress Scheduler</a>
        <li><a href="#pricing">Pricing</a></li>
{DEMO}
<h1 id="hero-title">Scheduling on your own server.</h1>
<p>Booking links and team scheduling. Every booking stays in your database.</p>
{DEMO}
<a class="powered" href="https://benchpress.cloud"><span>Powered by</span></a>
<a class="feat-try" href="#install">Try it on this page</a>
  <!-- pricing: one plan -->
  <div class="plan-calc js-only">
    <p class="src">Another product, list price</p>
  </div>
  <section class="closing" aria-labelledby="closing-title">
<p>See it with your own team’s hours in a short call.</p>
{DEMO}
<a class="btn btn-secondary" href="{GITHUB}">Source on GitHub</a>
<a class="brand" href="#top"><img src="assets/logo.svg" alt="" width="36" height="36">Benchpress Scheduler</a>
<a class="powered" href="https://benchpress.cloud"><span>Powered by</span></a>
<p>Powered by Benchpress. Free software under the GNU AGPL v3.</p>
<script>
  /* ---------- pricing calculator ---------- */
  (function pricing() {{
    var seats = 1;
  }})();
</script>
<script></script>
</body>
"""
SERVED = (
	'<title>__BRAND_NAME__: __TITLE_HEADLINE__</title>',
	'<meta name="description" content="__META_DESCRIPTION__">',
	'<link rel="icon" href="__FAVICON__">',
	'<a class="brand" href="#top" aria-label="__BRAND_NAME__, top of page"><img src="__BRAND_LOGO__" alt="" width="28" height="28">__BRAND_NAME__</a>',
	'<!--software--><li><a href="#pricing">Pricing</a></li><!--/software-->\n        <li><a href="/login">Sign in</a></li>',
	'<h1 id="hero-title">__HEADLINE__</h1>',
	"<p>__INTRO__</p>",
	"<!--demo--><p>See it with your own team’s hours in a short call.</p><!--/demo-->",
	f'<!--software--><a class="btn btn-secondary" href="{GITHUB}">Source on GitHub</a><!--/software-->',
	'<img src="__BRAND_LOGO__" alt="" width="36" height="36">__BRAND_NAME__</a>',
	"<p><!--powered-->Powered by Benchpress. <!--/powered-->Free software under the GNU AGPL v3.</p>",
	"  <!--software--><!-- pricing: one plan -->",
	'  <!--/software--><section class="closing"',
)


class TestSync(IntegrationTestCase):
	def test_the_marks_and_blocks_are_put_in_and_the_served_page_has_them(self):
		link = '<!--demo--><a class="btn btn-primary" href="__DEMO_URL__" data-benchpress-popup data-url="__DEMO_EMBED_URL__" data-title="__DEMO_LABEL__">__DEMO_LABEL__</a><!--/demo-->'
		for html in (sync.transform(DESIGN), landing.page_html()):
			for part in SERVED:
				self.assertEqual(html.count(part), 1, part)
			self.assertEqual(html.count(link), 3)
			self.assertEqual(html.count('<!--powered--><a class="powered"'), 2)
			self.assertEqual(html.count("data-benchpress-floating"), 1)
			self.assertEqual(html.count('<script nonce="__CSP_NONCE__">'), 2)
			for block in landing.BLOCKS:
				self.assertEqual(html.count(f"<!--{block}-->"), html.count(f"<!--/{block}-->"), block)
			for gone in ("plan-calc", ".cmp", "pricing()", "/book/h/", "list price"):
				self.assertNotIn(gone, html)

	def test_a_part_that_moved_stops_the_script(self):
		for part in ("</head>", "Every booking stays in your database.", '<div class="plan-calc js-only">'):
			with self.assertRaises(SystemExit):
				sync.transform(DESIGN.replace(part, ""))
