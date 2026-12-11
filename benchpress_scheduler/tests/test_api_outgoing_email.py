"""Settings > Email (owner, 12 Dec 2026: no Desk): integrations.get_outgoing_email, save_outgoing_email and
send_test_email. No mail server is reached: Frappe skips its own SMTP check in tests, and the explicit checks are
patched. Every test is rolled back."""

import smtplib
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.api import integrations as api
from benchpress_scheduler.integrations import outgoing_email as oe

GOOD = {
	"email_id": "Bookings@Example.com",
	"sender_name": "Example Bookings",
	"smtp_server": "smtp.example.com",
	"smtp_port": 587,
	"security": "starttls",
	"login_id": "",
	"password": "fake-app-password",
	"no_auth": False,
}
ADMIN = "outgoing.admin@example.com"


class TestOutgoingEmail(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		limit = mock.patch("benchpress_scheduler.engine.ratelimit.hit")  # the 10-a-minute limit is not under test here
		limit.start()
		self.addCleanup(limit.stop)
		# start from a site with no default outgoing account (the demo's Mailpit account is put back by the rollback)
		frappe.db.set_value("Email Account", {"default_outgoing": 1}, "default_outgoing", 0)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.response.pop("sched_error", None)
		frappe.db.rollback()

	def _fields(self, fn, *args) -> list[str]:
		frappe.local.response.pop("sched_error", None)
		with self.assertRaises(frappe.ValidationError), mock.patch.object(frappe, "msgprint"):
			fn(*args)
		return frappe.local.response["sched_error"]["data"]["fields"]

	def _admin(self):
		if not frappe.db.exists("User", ADMIN):
			frappe.get_doc({"doctype": "User", "email": ADMIN, "first_name": "Outgoing", "send_welcome_email": 0,
							"roles": [{"role": "Scheduler Admin"}]}).insert(ignore_permissions=True)
		frappe.set_user(ADMIN)

	def test_not_set_up(self):
		out = api.get_outgoing_email()
		self.assertEqual((out["state"], out["account"], out["can_edit"]), ("not_set_up", None, True))

	def test_save_creates_the_default_account_and_never_returns_the_password(self):
		out = api.save_outgoing_email(dict(GOOD))
		self.assertEqual(out["state"], "ready")
		acc = out["account"]
		self.assertEqual((acc["email_id"], acc["sender_name"], acc["smtp_server"], acc["smtp_port"], acc["security"]),
						 ("bookings@example.com", "Example Bookings", "smtp.example.com", 587, "starttls"))
		self.assertTrue(acc["has_password"])
		self.assertNotIn("fake-app-password", frappe.as_json(out))
		doc = frappe.get_doc("Email Account", "Example Bookings")
		self.assertEqual((doc.enable_outgoing, doc.default_outgoing, doc.enable_incoming, doc.use_tls, doc.use_ssl_for_outgoing),
						 (1, 1, 0, 1, 0))
		self.assertEqual(doc.get_password("password"), "fake-app-password")

	def test_update_keeps_the_password_and_renames_the_sender(self):
		api.save_outgoing_email(dict(GOOD))
		out = api.save_outgoing_email({**GOOD, "password": "", "sender_name": "Acme Scheduling", "security": "ssl", "smtp_port": 465})
		self.assertEqual((out["account"]["sender_name"], out["account"]["security"], out["account"]["smtp_port"]), ("Acme Scheduling", "ssl", 465))
		self.assertFalse(frappe.db.exists("Email Account", "Example Bookings"))
		self.assertEqual(frappe.get_doc("Email Account", "Acme Scheduling").get_password("password"), "fake-app-password")

	def test_a_new_account_needs_a_password_unless_the_server_needs_no_sign_in(self):
		self.assertEqual(self._fields(api.save_outgoing_email, {**GOOD, "password": ""}), ["password"])
		with mock.patch("frappe.email.doctype.email_account.email_account.EmailAccount.validate_smtp_conn") as check:
			out = api.save_outgoing_email({**GOOD, "password": "", "no_auth": True, "security": "none", "smtp_port": 1025})
		check.assert_called_once()
		self.assertEqual((out["account"]["no_auth"], out["account"]["has_password"]), (True, False))

	def test_each_bad_field_is_named(self):
		cases = (
			({"email_id": "nope"}, ["email_id"]),
			({"sender_name": ""}, ["sender_name"]),
			({"sender_name": "Bad <name>"}, ["sender_name"]),
			({"smtp_server": "https://smtp.example.com/"}, ["smtp_server"]),
			({"smtp_port": 70000}, ["smtp_port"]),
			({"security": "tls9"}, ["security"]),
		)
		for change, fields in cases:
			self.assertEqual(self._fields(api.save_outgoing_email, {**GOOD, **change}), fields, change)

	def test_a_refused_sign_in_saves_nothing(self):
		def refuse(self_):
			frappe.throw("Please check your email login credentials. 535 bad credentials")

		with mock.patch("frappe.email.doctype.email_account.email_account.EmailAccount.validate_smtp_conn", refuse):
			fields = self._fields(api.save_outgoing_email, {**GOOD, "password": "", "no_auth": True})
		self.assertEqual(fields, ["password"])

	def test_an_oauth_default_is_left_alone(self):
		frappe.get_doc({"doctype": "Email Account", "email_account_name": "Host Gmail", "email_id": "host.gmail@example.com",
						"enable_outgoing": 1, "default_outgoing": 1, "auth_method": "OAuth", "smtp_server": "smtp.gmail.com",
						"smtp_port": "587", "use_tls": 1}).insert(ignore_permissions=True)
		self.assertEqual(api.get_outgoing_email()["state"], "oauth")
		api.save_outgoing_email(dict(GOOD))
		self.assertEqual(frappe.db.get_value("Email Account", "Host Gmail", "auth_method"), "OAuth")
		self.assertEqual(frappe.db.get_value("Email Account", {"default_outgoing": 1}, "name"), "Example Bookings")

	def test_scheduler_admin_reads_but_cannot_save_or_test(self):
		api.save_outgoing_email(dict(GOOD))
		self._admin()
		out = api.get_outgoing_email()
		self.assertEqual(out["can_edit"], False)
		self.assertEqual(set(out["account"]), {"sender_name", "email_id"})
		for fn, args in ((api.save_outgoing_email, (dict(GOOD),)), (api.send_test_email, ("a@example.com",))):
			with self.assertRaises(frappe.PermissionError), mock.patch.object(frappe, "msgprint"):
				fn(*args)

	def test_send_test_uses_the_default_account_now(self):
		api.save_outgoing_email(dict(GOOD))
		server = mock.MagicMock()
		with mock.patch("frappe.email.doctype.email_account.email_account.EmailAccount.get_smtp_server", return_value=server):
			out = api.send_test_email("check@example.com")
		self.assertEqual(out, {"ok": True, "to": "check@example.com"})
		msg = server.session.send_message.call_args.args[0]
		self.assertEqual(msg["To"], "check@example.com")
		self.assertIn("bookings@example.com", msg["From"])
		server.quit.assert_called_once()

	def test_send_test_reports_a_refused_server(self):
		api.save_outgoing_email(dict(GOOD))
		server = mock.MagicMock()
		server.session.send_message.side_effect = smtplib.SMTPConnectError(421, "timed out")
		with mock.patch("frappe.email.doctype.email_account.email_account.EmailAccount.get_smtp_server", return_value=server):
			fields = self._fields(api.send_test_email, "check@example.com")
		self.assertEqual(fields, ["smtp_server"])
		self.assertEqual(self._fields(api.send_test_email, "not-an-address"), ["to"])
