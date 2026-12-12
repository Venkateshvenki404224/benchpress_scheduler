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

	def _errors_of(self, payload) -> dict[str, str]:
		frappe.local.response.pop("sched_error", None)
		with self.assertRaises(frappe.ValidationError), mock.patch.object(frappe, "msgprint"):
			account.save_account(payload)
		return frappe.local.response["sched_error"]["data"]["fields"]

	def _fields_of(self, payload) -> list[str]:
		return list(self._errors_of(payload))

	def _host_user(self) -> str:
		"""A Scheduler Host made for this test (rolled back), not an admin."""
		email = "t-account-host@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{"doctype": "User", "email": email, "first_name": "Test", "send_welcome_email": 0, "roles": [{"role": "Scheduler Host"}]}
			).insert(ignore_permissions=True)
		return email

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

	def test_each_field_gets_its_own_message_that_says_what_to_do(self):
		# fix round 1, D3: no shared "Please check the highlighted fields.", no "please"
		cases = (
			({"first_name": "   "}, "first_name", "Enter a first name."),
			({"first_name": "A" * 141}, "first_name", "Shorten the first name to 140 characters or fewer."),
			({"first_name": "A", "last_name": "B" * 141}, "last_name", "Shorten the last name to 140 characters or fewer."),
			({"first_name": "A", "time_zone": "Mars/Base"}, "time_zone", "Pick a time zone from the list."),
			({"first_name": "A", "user_image": "https://evil.example.com/x.png"}, "user_image", "Upload the photo from your device. A link to another site is not used."),
			({"first_name": "A", "user_image": "/files/not-on-this-site.png"}, "user_image", "That photo is not on this site any more. Upload it again."),
		)
		for payload, field, message in cases:
			errors = self._errors_of(payload)
			self.assertEqual(errors, {field: message}, payload)
			self.assertNotIn("please", message.lower())
		errors = self._errors_of({"first_name": "", "time_zone": "Mars/Base"})
		self.assertEqual(list(errors), ["first_name", "time_zone"])
		self.assertNotEqual(errors["first_name"], errors["time_zone"])

	def test_a_host_saves_their_own_account_through_frappes_permission_check(self):
		# fix round 1, D2: no ignore_permissions; the user's own write share lets the save through
		user = self._host_user()
		frappe.set_user(user)
		out = account.save_account({"first_name": "Renamed", "last_name": "Host", "time_zone": "Europe/London"})
		self.assertEqual((out["email"], out["first_name"], out["time_zone"]), (user, "Renamed", "Europe/London"))
		self.assertEqual(frappe.db.get_value("User", user, "first_name"), "Renamed")

	def test_the_save_is_refused_when_frappe_says_no(self):
		# proves the permission check runs: with the self share gone, the host's own save is refused
		user = self._host_user()
		frappe.db.delete("DocShare", {"share_doctype": "User", "share_name": user, "user": user})
		frappe.set_user(user)
		with self.assertRaises(frappe.PermissionError):
			account.save_account({"first_name": "Nope"})
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("User", user, "first_name"), "Test")

	def test_the_photo_the_account_already_has_is_kept_on_save(self):
		# fix round 1 (found re-checking D3 as demo.host1): a demo avatar under /assets/ is not a new outside address
		user = self._host_user()
		frappe.db.set_value("User", user, "user_image", "/assets/benchpress_scheduler/demo/demo-avatar-2.png")
		frappe.set_user(user)
		out = account.save_account({"first_name": "Kept", "user_image": "/assets/benchpress_scheduler/demo/demo-avatar-2.png"})
		self.assertEqual((out["first_name"], out["user_image"]), ("Kept", "/assets/benchpress_scheduler/demo/demo-avatar-2.png"))
		# changing it to another outside address is still refused
		self.assertEqual(self._fields_of({"first_name": "Kept", "user_image": "/assets/other.png"}), ["user_image"])
