"""api/system.py, Settings > System (owner, 12 Dec 2026: what was Desk-only moves to the app, System Manager only):
the bot check keys, the Jitsi server, the request expiry, and who is a Scheduler Admin. Rolled back."""

import json
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.api import system

ADMIN = "system.admin@example.com"
OTHER = "system.other@example.com"


def _user(email, roles):
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0].title(), "send_welcome_email": 0,
						"roles": [{"role": r} for r in roles]}).insert(ignore_permissions=True)


class TestApiSystem(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.response.pop("sched_error", None)
		frappe.db.rollback()

	def _fields(self, fn, **kw) -> dict:
		frappe.local.response.pop("sched_error", None)
		with self.assertRaises(frappe.ValidationError), mock.patch.object(frappe, "msgprint"):
			fn(**kw)
		return frappe.local.response["sched_error"]["data"]["fields"]

	# -- settings ---------------------------------------------------------------------------------------------
	def test_save_and_read_back_without_the_secret(self):
		out = system.save_system_settings({"jitsi_base_url": "https://meet.example.com/", "pending_expiry_hours": 24,
											"turnstile_site_key": "0x4AAAAFAKE_site", "turnstile_secret_key": "fake-secret-value"})
		self.assertEqual((out["jitsi_base_url"], out["pending_expiry_hours"]), ("https://meet.example.com", 24))
		self.assertEqual((out["turnstile_site_key"], out["has_turnstile_secret"], out["bot_check_on"]), ("0x4AAAAFAKE_site", True, True))
		self.assertNotIn("fake-secret-value", json.dumps(out))
		self.assertNotIn("fake-secret-value", json.dumps(system.get_system_settings()))
		# an empty secret keeps the stored one
		out = system.save_system_settings({"turnstile_site_key": "0x4AAAAFAKE_two", "turnstile_secret_key": ""})
		self.assertTrue(out["bot_check_on"])
		self.assertEqual(frappe.get_doc("Scheduler Settings").get_password("turnstile_secret_key"), "fake-secret-value")
		# turning the bot check off removes both keys
		out = system.save_system_settings({"clear_bot_check": True})
		self.assertEqual((out["turnstile_site_key"], out["has_turnstile_secret"], out["bot_check_on"]), ("", False, False))

	def test_each_bad_value_is_named(self):
		system.save_system_settings({"clear_bot_check": True})
		cases = (
			({"jitsi_base_url": "http://insecure.example.com"}, "jitsi_base_url"),
			({"pending_expiry_hours": 0}, "pending_expiry_hours"),
			({"pending_expiry_hours": "many"}, "pending_expiry_hours"),
			({"turnstile_site_key": "0x4AAAAFAKE_site"}, "turnstile_secret_key"),
			({"turnstile_secret_key": "only-the-secret"}, "turnstile_site_key"),
			({"turnstile_site_key": "bad key!", "turnstile_secret_key": "x"}, "turnstile_site_key"),
		)
		for payload, field in cases:
			self.assertIn(field, self._fields(system.save_system_settings, settings=payload), payload)

	# -- admins -----------------------------------------------------------------------------------------------
	def test_add_an_existing_user_and_remove_again(self):
		_user(OTHER, ["Scheduler Host"])
		out = system.add_admin(OTHER)
		self.assertIn(OTHER, [a["user"] for a in out["admins"]])
		self.assertIn("Scheduler Admin", frappe.get_roles(OTHER))
		self.assertIsNone(out["welcome_mail_queued"])
		self.assertIn("email", self._fields(system.add_admin, email=OTHER))  # already one
		out = system.remove_admin(OTHER)
		self.assertNotIn(OTHER, [a["user"] for a in out["admins"]])
		self.assertNotIn("Scheduler Admin", frappe.get_roles(OTHER))
		self.assertIn("Scheduler Host", frappe.get_roles(OTHER))  # only the admin role goes

	def test_add_a_new_address_makes_an_account_without_desk(self):
		new = "system.new.admin@example.com"
		self.assertIn("full_name", self._fields(system.add_admin, email=new))
		with mock.patch("frappe.core.doctype.user.user.User.send_welcome_mail_to_user"):
			out = system.add_admin(new, "Nina Park")
		row = next(a for a in out["admins"] if a["user"] == new)
		self.assertEqual((row["full_name"], row["signed_in"], row["is_host"]), ("Nina Park", False, False))
		self.assertEqual(frappe.db.get_value("User", new, "user_type"), "Website User")
		self.assertIn("email", self._fields(system.add_admin, email="not-an-address"))

	def test_administrator_cannot_be_removed_and_is_not_listed(self):
		self.assertNotIn("Administrator", [a["user"] for a in system.list_admins()])
		with self.assertRaises(frappe.DoesNotExistError), mock.patch.object(frappe, "msgprint"):
			system.remove_admin("Administrator")

	def test_a_scheduler_admin_is_refused_everything(self):
		_user(ADMIN, ["Scheduler Admin"])
		frappe.set_user(ADMIN)
		calls = ((system.get_system_settings, {}), (system.save_system_settings, {"settings": {}}), (system.list_admins, {}),
				 (system.add_admin, {"email": OTHER}), (system.remove_admin, {"user": ADMIN}))
		for fn, kw in calls:
			with self.assertRaises(frappe.PermissionError, msg=fn.__name__), mock.patch.object(frappe, "msgprint"):
				fn(**kw)

	# -- login-agent: the two Website Settings switches -------------------------------------------------------------
	def test_the_sign_up_and_product_page_switches(self):
		before = frappe.db.get_value("Website Settings", "Website Settings", ["disable_signup", "home_page"], as_dict=True)
		try:
			out = system.save_system_settings({"allow_signup": True, "show_product_page": True})
			self.assertEqual((out["allow_signup"], out["show_product_page"]), (True, True))
			self.assertEqual(frappe.db.get_single_value("Website Settings", "disable_signup"), 0)
			self.assertEqual(frappe.db.get_single_value("Website Settings", "home_page"), "product")
			out = system.save_system_settings({"allow_signup": "0", "show_product_page": False})
			self.assertEqual((out["allow_signup"], out["show_product_page"]), (False, False))
			self.assertEqual(frappe.db.get_single_value("Website Settings", "disable_signup"), 1)
			read = system.get_system_settings()
			self.assertEqual((read["allow_signup"], read["show_product_page"]), (False, False))
			# a key that is not sent is not changed; a value that is not on or off is named
			out = system.save_system_settings({"allow_signup": 1})
			self.assertEqual((out["allow_signup"], out["show_product_page"]), (True, False))
			self.assertIn("show_product_page", self._fields(system.save_system_settings, settings={"show_product_page": "maybe"}))
		finally:
			frappe.db.set_single_value("Website Settings", {"disable_signup": before.disable_signup, "home_page": before.home_page or ""})
