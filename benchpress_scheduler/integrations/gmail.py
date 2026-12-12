"""Gmail sending: Connected App + Email Account connect flow and mailbox state (plan 3.5, T-23, R-GGL-06).

* The Connected App "Benchpress Scheduler Gmail" is made by ``google.save_client`` (T-21); ``connected_app()``
  creates it from Google Settings when it is missing. Scope is ``google.GMAIL_SCOPE``.
* ``begin`` returns Frappe's own consent URL; the Token Cache keeps ``success_uri`` /scheduler/integrations?gmail=1.
* ``finish`` reads the address from Gmail ``users/me/profile`` with the new access token. The caller never sends
  an address. It creates (or replaces) the host's Email Account for that address: OAuth, smtp.gmail.com:587.
  A mail sent for a host picks that account through ``Email Account.email_id == host user email`` (notify.mail).
* ``disconnect`` deletes the caller's Email Account and the Token Cache.
* The live OAuth SMTP send is UNVERIFIED (L3): see docs/INTEGRATIONS.md.

Variables holding a secret or token carry ``token`` in the name (rule 8.1-13).
"""

from __future__ import annotations

import frappe
import requests
from frappe.utils import validate_email_address

from benchpress_scheduler.integrations import google, state
from benchpress_scheduler.integrations.base import log_error_redacted

CONNECTED_APP = google.CONNECTED_APP
SUCCESS_URI = "/scheduler/integrations?gmail=1"
PROFILE_URL = "https://gmail.googleapis.com/gmail/v1/users/me/profile"
LINE_DEFAULT = "Booking emails go out from the workspace address. Replies come to you."
LINE_NONE = "No outgoing email account is set up."


class GmailError(Exception):
	"""``code`` is NOT_CONFIGURED or INVALID; ``message`` is safe to show."""

	def __init__(self, code: str, message: str):
		super().__init__(message)
		self.code = code
		self.message = message


def connected_app():
	"""The Connected App, created from Google Settings when missing. NOT_CONFIGURED without a Google client."""
	if not state.google_client_configured():
		raise GmailError("NOT_CONFIGURED", "Google is not configured yet.")
	name = frappe.db.get_value(CONNECTED_APP, {"provider_name": google.CONNECTED_APP_PROVIDER_NAME}, "name")
	if not name:
		client = google.get_client()
		google._upsert_connected_app(client["client_id"], client["client_secret"])
		name = frappe.db.get_value(CONNECTED_APP, {"provider_name": google.CONNECTED_APP_PROVIDER_NAME}, "name")
	return frappe.get_doc(CONNECTED_APP, name)


def _user_email(user: str) -> str:
	return (frappe.db.get_value("User", user, "email") or "").strip().lower()


def _own_account(user: str):
	"""The Email Account this flow made for ``user`` (matched on Connected App and user), or None."""
	name = frappe.db.get_value(CONNECTED_APP, {"provider_name": google.CONNECTED_APP_PROVIDER_NAME}, "name")
	if not name:
		return None
	return frappe.db.get_value(
		"Email Account", {"connected_app": name, "connected_user": user}, ["name", "email_id", "enable_outgoing"], as_dict=True
	)


def mail_state(user: str) -> dict:
	"""``{state, address, line}``. host_mailbox only when an outgoing Email Account has the host's own address."""
	host_email = _user_email(user)
	if host_email:
		match = frappe.db.get_value("Email Account", {"email_id": host_email, "enable_outgoing": 1}, "email_id")
		if match:
			return {"state": "host_mailbox", "address": match, "line": f"Sends from {match}"}
	own = _own_account(user)
	if own and own.enable_outgoing:
		line = f"{own.email_id} is connected, but it differs from your login address. {LINE_DEFAULT}"
		return {"state": "default_account", "address": own.email_id, "line": line}
	from benchpress_scheduler.api._common import email_ready  # same answer as the dashboard warning (a muted site invents a dummy account)

	if email_ready():
		return {"state": "default_account", "address": "", "line": LINE_DEFAULT}
	return {"state": "no_account", "address": "", "line": LINE_NONE}


def begin(user: str) -> str:
	"""The consent URL. Frappe's Connected App flow stores the state in the Token Cache."""
	app = connected_app()
	url = app.initiate_web_application_flow(user)
	cache = app.get_token_cache(user)  # initiate ignores success_uri outside a web request, so set it ourselves
	if cache:
		cache.success_uri = SUCCESS_URI
		cache.save(ignore_permissions=True)  # plan 8.2: the caller's own Token Cache row (user is the session user)
	return url


def _profile_address(access_token: str) -> str:
	try:
		response = requests.get(PROFILE_URL, headers={"Authorization": f"Bearer {access_token}"}, timeout=(3, 10))
	except requests.RequestException:
		raise GmailError("INVALID", "Could not reach Gmail. Try again.") from None
	if response.status_code != 200:
		raise GmailError("INVALID", "Gmail did not accept the connection. Connect again.")
	try:
		address = str(response.json().get("emailAddress") or "").strip().lower()
	except ValueError:
		address = ""
	if not address or len(address) > 140 or not validate_email_address(address):
		raise GmailError("INVALID", "Gmail did not return a valid address.")
	return address


def finish(user: str) -> dict:
	"""Create the Email Account for the address Gmail reports. Nothing the caller sent is used."""
	app = connected_app()
	cache = app.get_active_token(user)
	access_token = cache.get_password("access_token", raise_exception=False) if cache else None
	if not access_token:
		raise GmailError("INVALID", "Google has not finished connecting yet.")
	address = _profile_address(access_token)

	existing = _own_account(user)
	if existing and existing.email_id != address:
		frappe.delete_doc("Email Account", existing.name, force=True, ignore_permissions=True)  # replaced by the new address
		existing = None
	if not existing:
		taken = frappe.db.get_value("Email Account", {"email_id": address}, "name")
		if taken:
			raise GmailError("INVALID", "That address is already used by another email account on this site.")
		doc = frappe.new_doc("Email Account")
		doc.email_account_name = f"Benchpress Gmail {address}"
		doc.email_id = address
		doc.auth_method = "OAuth"
		doc.connected_app = app.name
		doc.connected_user = user
		doc.enable_outgoing = 1
		doc.default_outgoing = 0
		doc.enable_incoming = 0
		doc.smtp_server = "smtp.gmail.com"
		doc.smtp_port = "587"
		doc.use_tls = 1
		doc.awaiting_password = 0
		doc.flags.ignore_permissions = True  # plan 8.2: Email Account is System Manager only; the caller is a host connecting their own mailbox
		try:
			doc.insert()
		except Exception as e:  # SMTP login check against Gmail (UNVERIFIED L3)
			log_error_redacted("Gmail account creation failed", e)
			raise GmailError("INVALID", "Gmail refused the connection for sending. Connect again.") from e
	frappe.local.outgoing_email_account = {}
	return mail_state(user)


def disconnect(user: str) -> dict:
	"""Remove the caller's Email Account and Token Cache. Other users' rows are never touched."""
	own = _own_account(user)
	if own:
		frappe.delete_doc("Email Account", own.name, force=True, ignore_permissions=True)  # plan 8.2: own mailbox, matched above
	name = frappe.db.get_value(CONNECTED_APP, {"provider_name": google.CONNECTED_APP_PROVIDER_NAME}, "name")
	if name and frappe.db.exists("Token Cache", f"{name}-{user}"):
		frappe.delete_doc("Token Cache", f"{name}-{user}", force=True, ignore_permissions=True)
	frappe.local.outgoing_email_account = {}
	return mail_state(user)
