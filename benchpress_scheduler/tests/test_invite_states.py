"""T-19 (UI redesign): invite states and Resend, computed for real (plan 40 §3.2, §3.3, D-24, D-25).

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_invite_states

  admin.list_invite_states GET   Scheduler Admin   one row per Scheduler Host: name, signed_in, invited_at, can_resend
  admin.resend_invite      POST  Scheduler Admin   Frappe's welcome mail again; the invite_host answer shape

Users t19i.* are made in setUpClass and removed in tearDownClass. Invited hosts are made inside each test through
`admin.invite_host` and rolled back. Mail is muted inside the tests (frappe.flags.mute_emails), so nothing leaves
the bench and no queue send commits. The resend counters live in Redis, outside the transaction: they are cleared
before and after every test, and the site multiplier (`scheduler_rl_multiplier`) is pinned to 1."""

import importlib
import re
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.api import _setup
from benchpress_scheduler.engine import ratelimit

ADMIN = "t19i.admin@example.com"
ADMIN2 = "t19i.admin2@example.com"
HOST = "t19i.host@example.com"
HOST2 = "t19i.host2@example.com"
NOROLE = "t19i.norole@example.com"
USERS = {ADMIN: ["Scheduler Admin"], ADMIN2: ["Scheduler Admin"], HOST: ["Scheduler Host"], HOST2: ["Scheduler Host"], NOROLE: []}
INVITES = [f"t19i.inv{n}@example.com" for n in range(1, 6)]
ROW_KEYS = {"name", "signed_in", "invited_at", "can_resend"}
HOST_DICT_KEYS = {"name", "user", "display_name", "slug", "timezone", "is_active", "user_enabled", "upcoming", "teams"}
LIST_HOSTS_KEYS = HOST_DICT_KEYS  # pinned by tests/test_api_admin.py:192, unchanged (D-24)
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


def _fn(module, name):
	return getattr(importlib.import_module(f"benchpress_scheduler.api.{module}"), name)


def _remove_users():
	frappe.set_user("Administrator")
	for email in list(USERS) + INVITES:
		for h in frappe.get_all("Scheduler Host", filters={"user": email}, pluck="name"):
			frappe.delete_doc("Scheduler Host", h, force=True, ignore_permissions=True)
		if frappe.db.exists("User", email):
			frappe.delete_doc("User", email, force=True, ignore_permissions=True, delete_permanently=True)


def _make_user(email, roles):
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": "T19I",
			"send_welcome_email": 0,
			"enabled": 1,
			"user_type": "Website User",
			"roles": [{"role": r} for r in roles],
		}
	)
	user.flags.ignore_permissions = True
	user.insert()


def _host_row(email, slug):
	return frappe.get_doc(
		{"doctype": "Scheduler Host", "user": email, "slug": slug, "display_name": f"Demo {slug}", "timezone": "UTC", "is_active": 1}
	).insert(ignore_permissions=True)


def _clear_counters():
	scopes = (
		(_setup.RESEND_SCOPE_ADMIN, [ADMIN, ADMIN2, "Administrator"], _setup.RESEND_PER_ADMIN[1]),
		(_setup.RESEND_SCOPE_ADDRESS, INVITES + list(USERS), _setup.RESEND_PER_ADDRESS[1]),
	)
	for scope, subjects, seconds in scopes:
		for subject in subjects:
			frappe.cache.delete(frappe.cache.make_key(f"sched_rl:{scope}:{ratelimit.hash_prefix(subject)}:{seconds}"))


class TestInviteStates(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_remove_users()
		for email, roles in USERS.items():
			_make_user(email, roles)
		cls.host_name = _host_row(HOST, "t19i-host").name
		cls.host2_name = _host_row(HOST2, "t19i-host-two").name
		frappe.db.commit()  # nosemgrep - the users must exist across set_user calls; removed in tearDownClass

	@classmethod
	def tearDownClass(cls):
		frappe.db.rollback()
		_remove_users()
		_clear_counters()
		frappe.db.commit()  # nosemgrep
		super().tearDownClass()

	def setUp(self):
		_clear_counters()
		self._patches = [
			patch.dict(frappe.flags, {"mute_emails": True}),
			patch.object(ratelimit, "multiplier", return_value=1.0),
			patch.object(_setup, "email_ready", return_value=True),
			patch("benchpress_scheduler.api.admin.email_ready", return_value=True),
		]
		for p in self._patches:
			p.start()

	def tearDown(self):
		for p in reversed(self._patches):
			p.stop()
		frappe.db.rollback()
		frappe.set_user("Administrator")
		_clear_counters()

	# -- helpers -----------------------------------------------------------------------------------------
	def _call(self, user, module, method, **args):
		"""(status, sched_error code, result, message) as `user`."""
		frappe.set_user(user)
		frappe.local.response = frappe._dict(docs=[])
		frappe.local.message_log = []
		try:
			return 200, None, _fn(module, method)(**args), ""
		except Exception as exc:  # noqa: BLE001 - every refusal carries a status
			code = (frappe.local.response or {}).get("sched_error", {}).get("code")
			return int(getattr(exc, "http_status_code", 500) or 500), code, None, str(exc)
		finally:
			frappe.set_user("Administrator")

	def _invite(self, email):
		status, _code, res, msg = self._call(ADMIN, "admin", "invite_host", email=email, full_name="Demo Invitee", timezone="UTC")
		self.assertEqual(status, 200, msg)
		return res["name"]

	def _states(self, user=ADMIN):
		status, _code, rows, msg = self._call(user, "admin", "list_invite_states")
		self.assertEqual(status, 200, msg)
		return {r["name"]: r for r in rows}

	def _resend(self, name, user=ADMIN):
		return self._call(user, "admin", "resend_invite", name=name)

	def _queued_for(self, email):
		return frappe.db.count("Email Queue Recipient", {"recipient": email, "parenttype": "Email Queue"})

	# -- list_invite_states -------------------------------------------------------------------------------
	def test_invite_then_sign_in_then_resend_is_refused(self):
		"""The acceptance story: invited is 0/1, a stamped last_login is 1/0, and a resend then answers INVALID."""
		name = self._invite(INVITES[0])
		row = self._states()[name]
		self.assertEqual(set(row), ROW_KEYS)
		self.assertEqual((row["signed_in"], row["can_resend"]), (0, 1))
		self.assertRegex(row["invited_at"], STAMP)  # Frappe stamped the welcome link when invite_host sent it

		frappe.db.set_value("User", INVITES[0], "last_login", frappe.utils.now_datetime(), update_modified=False)
		row = self._states()[name]
		self.assertEqual((row["signed_in"], row["can_resend"]), (1, 0))
		self.assertIsNone(row["invited_at"])

		before = self._queued_for(INVITES[0])
		status, code, _res, _msg = self._resend(name)
		self.assertEqual((status, code), (417, "INVALID"))
		self.assertEqual(self._queued_for(INVITES[0]), before)

	def test_one_row_per_host_in_the_order_of_list_hosts(self):
		self._invite(INVITES[0])
		_s, _c, hosts, _m = self._call(ADMIN, "admin", "list_hosts")
		_s, _c, rows, _m = self._call(ADMIN, "admin", "list_invite_states")
		self.assertEqual([r["name"] for r in rows], [h["name"] for h in hosts])
		self.assertEqual(len(rows), frappe.db.count("Scheduler Host"))
		for row in rows:
			self.assertEqual(set(row), ROW_KEYS)
			self.assertIn(row["signed_in"], (0, 1))
			self.assertIn(row["can_resend"], (0, 1))
			if row["signed_in"]:
				self.assertIsNone(row["invited_at"])
				self.assertEqual(row["can_resend"], 0)
		for host in hosts:  # list_hosts rows are unchanged (D-24)
			self.assertEqual(set(host), LIST_HOSTS_KEYS)
		self.assertNotIn("@", frappe.as_json(rows))  # the state rows carry no address

	def test_can_resend_needs_email_an_enabled_user_and_not_the_caller(self):
		name = self._invite(INVITES[0])
		self.assertEqual(self._states()[name]["can_resend"], 1)
		with patch.object(_setup, "email_ready", return_value=False):
			self.assertEqual(self._states()[name]["can_resend"], 0)
		frappe.db.set_value("User", INVITES[0], "enabled", 0, update_modified=False)
		row = self._states()[name]
		self.assertEqual((row["signed_in"], row["can_resend"]), (0, 0))
		# the caller's own row is never resendable, even before last_login is stamped (Frappe writes it best-effort)
		own = _host_row(ADMIN, "t19i-admin-own").name
		frappe.db.set_value("User", ADMIN, "last_login", None, update_modified=False)
		self.assertEqual(self._states(ADMIN)[own]["can_resend"], 0)
		self.assertEqual(self._states(ADMIN2)[own]["can_resend"], 1)

	def test_a_never_invited_host_has_no_invited_at(self):
		frappe.db.set_value("User", HOST, {"last_login": None, "last_reset_password_key_generated_on": None}, update_modified=False)
		row = self._states()[self.host_name]
		self.assertEqual(row, {"name": self.host_name, "signed_in": 0, "invited_at": None, "can_resend": 1})

	# -- resend_invite: the happy path ----------------------------------------------------------------------
	def test_resend_sends_the_welcome_mail_again_and_answers_the_invite_host_shape(self):
		name = self._invite(INVITES[0])
		key_before = frappe.db.get_value("User", INVITES[0], "reset_password_key")
		queued_before = self._queued_for(INVITES[0])
		self.assertGreaterEqual(queued_before, 1)  # invite_host queued the first one

		status, code, res, msg = self._resend(name)
		self.assertEqual((status, code), (200, None), msg)
		self.assertEqual(set(res), HOST_DICT_KEYS | {"welcome_mail_queued"})
		self.assertIs(res["welcome_mail_queued"], True)
		self.assertEqual((res["name"], res["user"]), (name, INVITES[0]))
		self.assertEqual(self._queued_for(INVITES[0]), queued_before + 1)  # Frappe's welcome mail, queued again
		self.assertNotEqual(frappe.db.get_value("User", INVITES[0], "reset_password_key"), key_before)  # old link dead
		row = self._states()[name]
		self.assertEqual((row["signed_in"], row["can_resend"]), (0, 1))
		self.assertRegex(row["invited_at"], STAMP)

	def test_a_failed_send_is_not_reported_as_queued(self):
		name = self._invite(INVITES[0])
		with patch("frappe.core.doctype.user.user.User.send_welcome_mail_to_user", side_effect=RuntimeError("smtp down")):
			status, _code, res, msg = self._resend(name)
		self.assertEqual(status, 200, msg)
		self.assertIs(res["welcome_mail_queued"], False)  # no fake "sent" state

	# -- resend_invite: errors ------------------------------------------------------------------------------
	def test_unknown_host_is_not_found(self):
		for name in ("HOST-DEMO-0001", "", "x" * 400, INVITES[0]):
			status, code, _res, _msg = self._resend(name)
			self.assertEqual((status, code), (404, "NOT_FOUND"), repr(name))

	def test_disabled_user_is_invalid(self):
		name = self._invite(INVITES[0])
		frappe.db.set_value("User", INVITES[0], "enabled", 0, update_modified=False)
		before = self._queued_for(INVITES[0])
		status, code, _res, msg = self._resend(name)
		self.assertEqual((status, code), (417, "INVALID"))
		self.assertIn("turned off", msg)
		self.assertEqual(self._queued_for(INVITES[0]), before)

	def test_own_row_is_invalid(self):
		own = _host_row(ADMIN, "t19i-admin-own").name
		frappe.db.set_value("User", ADMIN, "last_login", None, update_modified=False)
		status, code, _res, msg = self._resend(own)
		self.assertEqual((status, code), (417, "INVALID"))
		self.assertIn("already signed in", msg)

	def test_no_email_is_not_configured(self):
		name = self._invite(INVITES[0])
		before = self._queued_for(INVITES[0])
		with patch.object(_setup, "email_ready", return_value=False):
			status, code, _res, _msg = self._resend(name)
		self.assertEqual((status, code), (409, "NOT_CONFIGURED"))
		self.assertEqual(self._queued_for(INVITES[0]), before)

	# -- rate limits (plan 40 D-25) ----------------------------------------------------------------------
	def test_three_per_address_in_24_hours(self):
		self.assertEqual(_setup.RESEND_PER_ADDRESS, (3, 86400))
		name = self._invite(INVITES[0])
		for n in range(3):
			status, _code, _res, msg = self._resend(name)
			self.assertEqual(status, 200, f"resend {n + 1}: {msg}")
		before = self._queued_for(INVITES[0])
		status, code, _res, msg = self._resend(name)
		self.assertEqual((status, code), (429, "RATE_LIMITED"))
		self.assertIn("24 hours", msg)
		# the limit is on the address: another admin is refused too, and nothing more is queued
		status, code, _res, _msg = self._resend(name, user=ADMIN2)
		self.assertEqual((status, code), (429, "RATE_LIMITED"))
		self.assertEqual(self._queued_for(INVITES[0]), before)
		# another address is not touched by it
		other = self._invite(INVITES[1])
		self.assertEqual(self._resend(other)[0], 200)

	def test_ten_per_admin_in_an_hour(self):
		self.assertEqual(_setup.RESEND_PER_ADMIN, (10, 3600))
		names = [self._invite(email) for email in INVITES]
		sent = 0
		with patch("frappe.core.doctype.user.user.User.send_welcome_mail_to_user") as send:
			for name in names[:4]:
				for _ in range(3 if name != names[3] else 1):
					status, _code, _res, msg = self._resend(name)
					self.assertEqual(status, 200, msg)
					sent += 1
			self.assertEqual(sent, 10)
			status, code, _res, msg = self._resend(names[3])  # the address has room (1 of 3); the admin has none
			self.assertEqual((status, code), (429, "RATE_LIMITED"))
			self.assertIn("last hour", msg)
			status, code, _res, _msg = self._resend(names[4])  # a fresh address: still this admin's limit
			self.assertEqual((status, code), (429, "RATE_LIMITED"))
			self.assertEqual(send.call_count, 10)
			# another admin has a limit of their own
			status, _code, _res, msg = self._resend(names[4], user=ADMIN2)
			self.assertEqual(status, 200, msg)
			self.assertEqual(send.call_count, 11)

	# -- roles: only an admin, whatever the name -------------------------------------------------------------
	def test_host_guest_and_no_role_get_403_from_both(self):
		name = self._invite(INVITES[0])
		key_before = frappe.db.get_value("User", INVITES[0], "reset_password_key")
		before = self._queued_for(INVITES[0])
		for user in (HOST, "Guest", NOROLE):
			self.assertEqual(self._call(user, "admin", "list_invite_states")[:2], (403, "FORBIDDEN"), user)
			# another row's real name, the caller's own row, an unknown name: all refused before any lookup
			for target in (name, self.host2_name, self.host_name, "HOST-DEMO-0001"):
				self.assertEqual(self._resend(target, user=user)[:2], (403, "FORBIDDEN"), f"{user} -> {target}")
		self.assertEqual(self._queued_for(INVITES[0]), before)
		self.assertEqual(frappe.db.get_value("User", INVITES[0], "reset_password_key"), key_before)

	def test_role_check_comes_before_the_rate_limit(self):
		"""A host's refused calls never count against anybody's limit."""
		name = self._invite(INVITES[0])
		with patch.object(ratelimit, "hit") as hit:
			for _ in range(5):
				self._resend(name, user=HOST)
			hit.assert_not_called()
