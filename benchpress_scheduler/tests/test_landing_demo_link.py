"""The product page's "Book a demo" link (landing/demo_link.py), what the page shows of the site (landing/__init__.py)
and the script that rebuilds the page (landing/sync.py). hooks.py `before_tests` marks the default link as made, so the
hosts other tests make get none; each test here starts from a site that has none."""

import re
from datetime import timedelta
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler import landing
from benchpress_scheduler.api import admin, public
from benchpress_scheduler.benchpress_scheduler.doctype.scheduler_settings.scheduler_settings import SettingsError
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
		doc.save(ignore_permissions=True)
		frappe.set_user("Administrator")
		frappe.flags.pop("sched_product_page_on", None)

	def setting(self, field: str):
		return frappe.db.get_single_value(SETTINGS, field)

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

	def switch_page_without_trigger(self):
		frappe.db.set_single_value("Website Settings", "home_page", "product")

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

	def test_migrate_with_the_page_on_makes_it_bookable(self):
		with mock.patch.object(demo_link, "ensure_default_link"):
			host = self.host("alex", zone="Asia/Tokyo")
		self.switch_page_without_trigger()
		self.migrate()
		self.assertEqual((self.event().is_active, self.setting("demo_link_pending")), (1, 0))
		schedule = frappe.get_doc(SCHEDULE, frappe.db.get_value(HOST, host.name, "default_schedule"))
		self.assertEqual(schedule.timezone, "Asia/Tokyo")
		self.assertEqual([row.weekday for row in schedule.hours], list(demo_link.WORKDAYS))
		self.assertEqual({(str(row.start_time), str(row.end_time)) for row in schedule.hours}, {("9:00:00", "17:00:00")})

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
		frappe.db.set_value(HOST, with_hours.name, "is_active", 0)
		self.assertEqual(demo_link.pick_owner().host, first.name)
		frappe.db.set_value(HOST, first.name, "is_active", 0)
		self.assertIsNone(demo_link.pick_owner())
		old, new = self.person("old", "System Manager"), self.person("new", "System Manager")
		frappe.db.set_value("User", old, "creation", "2020-01-01 00:00:00")
		self.assertIsNone(demo_link.pick_owner())
		self.assertEqual(demo_link.pick_owner(new).user, new)
		self.assertEqual(demo_link.pick_owner("Administrator").user, old)
		self.assertEqual(demo_link.pick_owner(first.user).user, old)  # a host who was switched off is not switched on again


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

	def test_by_a_website_manager_who_enrols_only_themselves(self):
		self.person("older", "System Manager")
		me, before = self.person("me", "Website Manager"), self.counts()
		self.switch(True, me)
		self.assert_bookable_by(me, before)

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
		doc.save(ignore_permissions=True)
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

	def test_it_moves_when_its_host_has_left(self):
		left = self.host("alex")
		event = self.event().name
		frappe.db.set_value("User", left.user, "enabled", 0)
		self.switch(True)
		self.assertEqual((self.setting("demo_link_pending"), demo_link.resolve().state), (1, "off"))  # nobody to move to
		self.switch(False)
		me = self.person("me", "System Manager")
		self.assertTrue(admin.get_landing_link_status()["next_owner"]["will_enrol"])
		self.switch(True, me)
		self.assertEqual(self.event().name, event)
		self.assertEqual(frappe.db.get_value(HOST, self.event().host, "user"), me)
		self.assertEqual(self.event().route_key, f"h/{frappe.db.get_value(HOST, {'user': me}, 'slug')}/book-a-demo")
		self.assertEqual(demo_link.resolve().state, "working")

	def test_the_next_owner_shown_is_the_person_who_gets_it(self):
		self.person("older", "System Manager")
		me = self.person("me", "System Manager")
		frappe.db.set_value("User", me, "full_name", "Sam Rivera")
		frappe.set_user(me)
		shown = admin.get_landing_link_status()
		self.assertEqual((shown["page_on"], shown["state"]), (False, "missing"))
		self.assertEqual(shown["next_owner"], {"display_name": "Sam Rivera", "has_hours": False, "will_enrol": True})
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
		self.assertEqual((link.title, link.owner, link.path), ("Book a demo", "Demo alex", "/book/h/landing-alex/book-a-demo"))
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
		self.assertEqual((link.owner, link.path), ("Demo team", f"/book/{robin.route_key}"))
		together = factory.make_event(team=team.name, kind="Collective", hosts=[{**host, "role": "Fixed"} for host in hosts])
		self.save_settings(demo_event_type=together.name)
		self.assert_state("no_hours")
		factory.make_schedule(second.name)
		self.assert_state("working")
		frappe.db.set_value("Scheduler Team", team.name, "is_active", 0)
		self.assert_state("owner_off")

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


class TestSync(IntegrationTestCase):
	def design(self) -> str:
		"""The parts of the design page that sync.py changes, each as often as it expects them."""
		github = f'<a class="btn btn-secondary" href="{sync.GITHUB}">Source on GitHub</a>'
		demo = f'<a class="btn btn-primary" href="{sync.DEMO_FROM}">Book a demo</a>'
		parts = [old * times for old, _new, times in sync.REPLACEMENTS if old not in (demo, sync.SIGN_IN)]
		styles = "\n.plan-calc { }" * 3 + "\n.cmp { }" * 7
		calculator = '\n<div class="plan-calc js-only"><p class="src">x</p>\n</div>\n'
		script = "\n  /* ---------- pricing calculator ---------- */\n  (function pricing() {\n  })();\n"
		return (
			"<script></script><script></script>" + demo * 2 + demo + "\n" + github + "".join(parts) + sync.SIGN_IN
			+ '<a class="powered" href="#">x</a>' * 2 + styles + "\n.plan-main, .plan-calc { }" + calculator + script
		)

	def test_the_marks_and_blocks_are_put_in_and_the_served_page_has_them(self):
		served = landing.page_html()
		for html in (sync.transform(self.design()), served):
			marks = set(landing.MARK.findall(html))
			self.assertEqual(
				marks,
				{
					"__CSP_NONCE__", "__DEMO_URL__", "__DEMO_EMBED_URL__", "__DEMO_LABEL__", "__BRAND_NAME__", "__BRAND_LOGO__",
					"__FAVICON__", "__HEADLINE__", "__TITLE_HEADLINE__", "__INTRO__", "__META_DESCRIPTION__",
				},
			)
			for block in landing.BLOCKS:
				self.assertTrue(html.count(f"<!--{block}-->"))
				self.assertEqual(html.count(f"<!--{block}-->"), html.count(f"<!--/{block}-->"), block)
			for gone in ("plan-calc", ".cmp", "pricing()", "/book/h/"):
				self.assertNotIn(gone, html)
		for _old, new, _times in sync.REPLACEMENTS:
			self.assertIn(new, served)

	def test_a_part_that_moved_stops_the_script(self):
		with self.assertRaises(SystemExit):
			sync.transform(self.design().replace("</head>", ""))
