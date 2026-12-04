"""T-11: response headers of plan §3.9, one test per row, plus the edge cases that matter.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_int_headers
"""

import frappe
from frappe.tests import IntegrationTestCase
from werkzeug.wrappers import Response

from benchpress_scheduler.security import headers
from benchpress_scheduler.tests.test_doctypes import make_event, make_host, make_user

USER = "t11.headers@example.com"


class FakeRequest:
	def __init__(self, path):
		self.path = path


def run(path):
	response = headers.apply(response=Response("x"), request=FakeRequest(path))
	return response.headers


class TestHeaders(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		make_user(USER, ["Scheduler Host"])
		cls.host = make_host(USER, "t11-hdr")
		cls.open_event = make_event(host=cls.host.name, slug="open-call").insert(ignore_permissions=True)
		cls.secret_event = make_event(host=cls.host.name, slug="secret-call", is_secret=1).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		for name in (cls.open_event.name, cls.secret_event.name):
			frappe.delete_doc("Scheduler Event Type", name, force=True, ignore_permissions=True)
		frappe.db.set_value("Scheduler Host", cls.host.name, "default_schedule", None)
		frappe.delete_doc("Scheduler Host", cls.host.name, force=True, ignore_permissions=True)
		frappe.delete_doc("User", USER, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		super().tearDownClass()

	def tearDown(self):
		frappe.db.rollback()
		frappe.clear_document_cache("Scheduler Settings")  # the cache is not transactional

	def assert_denied(self, h):
		self.assertEqual(h.get("X-Frame-Options"), "DENY")
		self.assertEqual(h.get("Content-Security-Policy"), "frame-ancestors 'none'")

	# ---- row 1: the host app, login, desk, the host and admin API
	def test_row1_app_pages_are_denied(self):
		for path in ("/scheduler", "/scheduler/", "/scheduler/bookings/bk_x", "/login", "/desk", "/desk/user", "/app", "/app/anything"):
			self.assert_denied(run(path))

	def test_row1_host_admin_and_integration_api_are_denied(self):
		for name in ("host.get_dashboard", "admin.get_settings", "integrations.get_cards"):
			self.assert_denied(run(f"/api/method/benchpress_scheduler.api.{name}"))

	def test_row1_matches_whole_segments_and_ignores_case_and_dots(self):
		self.assertNotIn("X-Frame-Options", run("/schedulerx"))
		self.assertNotIn("X-Frame-Options", run("/apps"))
		self.assertNotIn("X-Frame-Options", run("/desktop"))
		self.assertNotIn("X-Frame-Options", run("/loginx"))
		for path in ("/Desk", "//desk", "/./desk", "/x/../desk", "/SCHEDULER/x"):
			self.assert_denied(run(path))

	def test_public_api_and_assets_are_untouched(self):
		for path in ("/api/method/benchpress_scheduler.api.public.get_slots", "/assets/benchpress_scheduler/x.js", "/"):
			h = run(path)
			self.assertNotIn("X-Frame-Options", h)
			self.assertNotIn("Content-Security-Policy", h)

	# ---- row 2: the manage page
	def test_row2_manage_page_is_denied_uncached_and_unindexed(self):
		for path in ("/book/r", "/book/r/", "/book/r/anything"):
			h = run(path)
			self.assert_denied(h)
			self.assertEqual(h.get("Cache-Control"), "no-store")
			self.assertEqual(h.get("Referrer-Policy"), "no-referrer")
			self.assertEqual(h.get("X-Robots-Tag"), "noindex")

	def test_row2_does_not_catch_a_host_called_r_something(self):
		h = run("/book/rooms/intro")
		self.assertNotIn("Cache-Control", h)

	# ---- row 3: the embed
	def settings_origins(self, value):
		doc = frappe.get_doc("Scheduler Settings")
		doc.embed_allowed_origins = value
		doc.save(ignore_permissions=True)
		frappe.clear_document_cache("Scheduler Settings")

	def test_row3_embed_is_the_only_frameable_route(self):
		self.settings_origins("")
		for path in ("/book/e/demo-host", "/book/e/t11-hdr/open-call", "/book/e/team/demo-team/call", "/book/e/r"):
			h = run(path)
			self.assertNotIn("X-Frame-Options", h)
			self.assertEqual(h.get("Content-Security-Policy"), "frame-ancestors *")
			self.assertEqual(h.get("X-Robots-Tag"), "noindex")

	def test_row3_embed_lists_the_allowed_origins(self):
		self.settings_origins("https://site-a.example.com\nhttps://site-b.example.com")
		h = run("/book/e/t11-hdr/open-call")
		self.assertEqual(h.get("Content-Security-Policy"), "frame-ancestors https://site-a.example.com https://site-b.example.com")
		self.assertNotIn("X-Frame-Options", h)

	def test_row3_embed_drops_anything_that_is_not_an_origin(self):
		self.assertEqual(headers._ORIGIN_RE.match("https://ok.example.com") is not None, True)
		for bad in ("*", "https://a.example.com; script-src *", "javascript:alert(1)", "https://a b", "ftp://x.example.com"):
			self.assertIsNone(headers._ORIGIN_RE.match(bad), bad)

	def test_embed_fails_closed_when_settings_cannot_be_read(self):
		original = frappe.get_cached_doc
		try:
			def broken(*a, **k):
				raise RuntimeError("boom")

			frappe.get_cached_doc = broken
			self.assertEqual(headers.embed_ancestors(), "'none'")
		finally:
			frappe.get_cached_doc = original

	# ---- row 4: every other booking page
	def test_row4_other_booking_pages_are_denied(self):
		for path in ("/book", "/book/t11-hdr", "/book/t11-hdr/open-call", "/book/team/demo-team/call"):
			h = run(path)
			self.assert_denied(h)
			self.assertNotIn("Cache-Control", h)
		self.assertNotIn("X-Robots-Tag", run("/book/t11-hdr/open-call"))

	def test_row4_secret_event_page_is_noindex(self):
		self.assertEqual(run("/book/t11-hdr/secret-call").get("X-Robots-Tag"), "noindex")
		self.assert_denied(run("/book/t11-hdr/secret-call"))
		self.assertEqual(run("/book/e/t11-hdr/secret-call").get("X-Robots-Tag"), "noindex")

	def test_secret_event_page_is_noindex_on_the_route_key_links_hosts_share(self):
		key = self.secret_event.route_key
		self.assertTrue(key.startswith("h/"), key)
		self.assertEqual(run(f"/book/{key}").get("X-Robots-Tag"), "noindex")
		self.assertEqual(run(f"/book/e/{key}").get("X-Robots-Tag"), "noindex")
		self.assertNotIn("X-Robots-Tag", run(f"/book/{self.open_event.route_key}"))

	def test_unknown_event_page_is_not_noindex(self):
		self.assertNotIn("X-Robots-Tag", run("/book/t11-hdr/no-such-event"))

	def test_apply_never_raises_and_fails_closed(self):
		self.assertIsNone(headers.apply(response=None, request=FakeRequest("/x")))
		original = headers.classify
		try:
			headers.classify = lambda path: (_ for _ in ()).throw(RuntimeError("boom"))
			h = run("/book/x")
			self.assert_denied(h)
		finally:
			headers.classify = original
