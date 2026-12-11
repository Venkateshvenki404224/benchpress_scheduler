"""api/account.py (owner, 12 Dec 2026): Settings > Profile shows every signed-in person their own account, also an
admin with no host profile. Reads and writes only the session user's name, photo and time zone; rolled back."""

from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.api import account


class TestApiAccount(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.response.pop("sched_error", None)
		frappe.db.rollback()

	def _fields_of(self, payload) -> list[str]:
		frappe.local.response.pop("sched_error", None)
		with self.assertRaises(frappe.ValidationError), mock.patch.object(frappe, "msgprint"):
			account.save_account(payload)
		return frappe.local.response["sched_error"]["data"]["fields"]

	def test_get_returns_the_session_users_own_account(self):
		out = account.get_account()
		self.assertEqual(set(out), {"email", "first_name", "last_name", "full_name", "user_image", "time_zone"})
		self.assertEqual(out["first_name"], frappe.db.get_value("User", "Administrator", "first_name") or "")
		self.assertTrue(out["time_zone"])

	def test_save_updates_only_name_photo_and_zone(self):
		email = frappe.db.get_value("User", "Administrator", "email")
		out = account.save_account({"first_name": " Site ", "last_name": "Admin", "time_zone": "Europe/London", "user_image": "", "email": "evil@example.com"})
		self.assertEqual((out["first_name"], out["last_name"], out["time_zone"]), ("Site", "Admin", "Europe/London"))
		u = frappe.get_doc("User", "Administrator")
		self.assertEqual((u.first_name, u.last_name, u.time_zone, u.email), ("Site", "Admin", "Europe/London", email))

	def test_each_bad_field_is_named(self):
		cases = (
			({"first_name": ""}, ["first_name"]),
			({"first_name": "A" * 141}, ["first_name"]),
			({"first_name": "A", "last_name": "B" * 141}, ["last_name"]),
			({"first_name": "A", "time_zone": "Mars/Base"}, ["time_zone"]),
			({"first_name": "A", "user_image": "https://evil.example.com/x.png"}, ["user_image"]),
			({"first_name": "A", "user_image": "/files/not-on-this-site.png"}, ["user_image"]),
		)
		for payload, fields in cases:
			self.assertEqual(self._fields_of(payload), fields, payload)

	def test_guest_is_refused(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			account.get_account()
		with self.assertRaises(frappe.PermissionError):
			account.save_account({"first_name": "X"})
