"""The workspace's outgoing email account, set up in Settings > Email (owner, 12 Dec 2026: "I don't want anybody to visit
the desk. All the configuration should happen from the UI itself.").

Before, Benchpress staff opened Desk's Email Account form. This module keeps one Frappe Email Account as the default
outgoing account and edits only that one: address, sender name (the account's name, which Frappe uses as the sender
name of system mail), SMTP server, port, security and sign-in. Saving makes Frappe sign in to the server (its own
Email Account validation); a refused sign-in comes back as a field error and nothing is saved.

Accounts this module does not edit: one that signs in with OAuth (a host's Gmail connection, notify.mail sender rule)
and the account a site defines in its configuration (mail_server in site_config.json). For those the answer is
read-only and says where the account is defined.

Never in any answer: the password. `has_password` says whether one is stored.
"""

from __future__ import annotations

import re
import smtplib
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

import frappe
from frappe.utils.password import get_decrypted_password

DOCTYPE = "Email Account"
SECURITY = ("starttls", "ssl", "none")
MAX_NAME = 100
MAX_LOGIN = 254
# A host name or an IPv4/IPv6 literal: letters, digits, dots, hyphens and colons; no scheme, path or spaces.
_HOST = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9.:-]*[A-Za-z0-9])?$")


class EmailSetupError(frappe.ValidationError):
	"""A refusal with the form fields it is about."""

	def __init__(self, message: str, fields: list[str]):
		super().__init__(message)
		self.message = message
		self.fields = fields


def _default_row() -> dict | None:
	rows = frappe.get_all(
		DOCTYPE,
		filters={"enable_outgoing": 1, "default_outgoing": 1},
		fields=["name", "email_id", "auth_method", "connected_app", "smtp_server", "smtp_port", "use_tls",
				"use_ssl_for_outgoing", "login_id", "login_id_is_different", "no_smtp_authentication"],
		limit=1,
	)
	return rows[0] if rows else None


def _security(row) -> str:
	if row.get("use_ssl_for_outgoing"):
		return "ssl"
	if row.get("use_tls"):
		return "starttls"
	return "none"


def _from_site_config() -> bool:
	return bool(frappe.conf.get("mail_server"))


def state(staff: bool) -> dict:
	"""What Settings > Email shows. `staff` (System Manager) also gets the server details."""
	row = _default_row()
	out = {"state": "not_set_up", "editable": False, "account": None}
	if row:
		oauth = row.auth_method == "OAuth" or bool(row.connected_app)
		account = {"sender_name": row.name, "email_id": row.email_id or ""}
		if staff:
			account.update(
				{
					"smtp_server": row.smtp_server or "",
					"smtp_port": int(row.smtp_port) if str(row.smtp_port or "").isdigit() else None,
					"security": _security(row),
					"login_id": (row.login_id or "") if row.login_id_is_different else "",
					"no_auth": bool(row.no_smtp_authentication),
					"has_password": bool(not oauth and get_decrypted_password(DOCTYPE, row.name, "password", raise_exception=False)),
				}
			)
		out.update({"state": "oauth" if oauth else "ready", "editable": not oauth, "account": account})
	elif _from_site_config():
		out.update({"state": "site_config", "account": {"sender_name": "", "email_id": frappe.conf.get("auto_email_id") or ""}})
	return out


# -- saving ------------------------------------------------------------------------------------------------


def _text(value, limit: int) -> str:
	return value.strip() if isinstance(value, str) and len(value.strip()) <= limit else ""


def clean(account: dict) -> dict:
	"""The form's values, checked. Raises EmailSetupError with every bad field."""
	from frappe.utils import validate_email_address

	errors: dict[str, str] = {}
	email_id = _text(account.get("email_id"), 254).lower()
	if not email_id or not validate_email_address(email_id):
		errors["email_id"] = frappe._("Enter the email address mail is sent from.")
	sender_name = _text(account.get("sender_name"), MAX_NAME)
	if not sender_name or any(c in sender_name for c in '<>"@,;\\/\r\n'):
		errors["sender_name"] = frappe._("Enter a sender name of up to {0} characters, without < > \" @ , ; or slashes.").format(MAX_NAME)
	server = _text(account.get("smtp_server"), 253).lower()
	if not server or not _HOST.match(server):
		errors["smtp_server"] = frappe._("Enter the mail server's host name, for example smtp.gmail.com.")
	port = account.get("smtp_port")
	try:
		port = int(port)
	except (TypeError, ValueError):
		port = 0
	if not 1 <= port <= 65535:
		errors["smtp_port"] = frappe._("Enter a port from 1 to 65535, usually 587.")
	security = account.get("security")
	if security not in SECURITY:
		errors["security"] = frappe._("Choose how the connection is secured.")
	no_auth = bool(account.get("no_auth"))
	login_id = "" if no_auth else _text(account.get("login_id"), MAX_LOGIN)
	if not no_auth and isinstance(account.get("login_id"), str) and len(account["login_id"].strip()) > MAX_LOGIN:
		errors["login_id"] = frappe._("The user name is too long.")
	password = account.get("password") if isinstance(account.get("password"), str) else ""
	if len(password) > 500:
		errors["password"] = frappe._("The password is too long.")
	if errors:
		first = next(iter(errors.values()))
		raise EmailSetupError(first, list(errors))
	return {
		"email_id": email_id,
		"sender_name": sender_name,
		"smtp_server": server,
		"smtp_port": port,
		"security": security,
		"no_auth": no_auth,
		"login_id": login_id if login_id.lower() != email_id else "",
		"password": "" if no_auth else password,
	}


def _connection_error(exc: Exception) -> EmailSetupError:
	"""Frappe's SMTP refusal as one plain sentence and the fields to look at."""
	text = frappe.utils.strip_html(str(getattr(exc, "message", "") or exc or "")).strip()
	frappe.clear_last_message()
	lowered = text.lower()
	if "credential" in lowered or "password" in lowered or "authentication" in lowered or "login" in lowered:
		return EmailSetupError(frappe._("The mail server refused the user name or password. Check them and try again."), ["password"])
	if "server" in lowered or "port" in lowered or "connect" in lowered or "timed out" in lowered:
		return EmailSetupError(frappe._("Could not reach the mail server. Check the server, port and security."), ["smtp_server"])
	return EmailSetupError(frappe._("The mail server refused the settings: {0}").format(text[:200] or frappe._("no reason given")), ["smtp_server"])


def save(account: dict) -> dict:
	"""Create or update the default outgoing account. The mail server is asked to accept the sign-in first."""
	values = clean(account)
	row = _default_row()
	if row and (row.auth_method == "OAuth" or row.connected_app):
		row = None  # an OAuth account (a host's Gmail) is never edited here: a new password account becomes the default
	if row is None and not values["no_auth"] and not values["password"]:
		raise EmailSetupError(frappe._("Enter the password (an app password for Gmail and Microsoft 365)."), ["password"])

	name = row.name if row else None
	taken = frappe.db.get_value(DOCTYPE, values["sender_name"], "name")
	if taken and taken != name:
		raise EmailSetupError(frappe._("Another email account already uses this sender name. Choose another."), ["sender_name"])
	if not row:
		other = frappe.db.get_value(DOCTYPE, {"email_id": values["email_id"]}, "name")
		if other:
			raise EmailSetupError(frappe._("This address already has an email account. Use another address."), ["email_id"])

	doc = frappe.get_doc(DOCTYPE, name) if name else frappe.new_doc(DOCTYPE)
	if not name:
		doc.email_account_name = values["sender_name"]
		doc.enable_incoming = 0
		doc.auth_method = "Basic"
	doc.email_id = values["email_id"]
	doc.enable_outgoing = 1
	doc.default_outgoing = 1
	doc.service = ""
	doc.smtp_server = values["smtp_server"]
	doc.smtp_port = str(values["smtp_port"])
	doc.use_tls = 1 if values["security"] == "starttls" else 0
	doc.use_ssl_for_outgoing = 1 if values["security"] == "ssl" else 0
	doc.no_smtp_authentication = 1 if values["no_auth"] else 0
	doc.login_id_is_different = 1 if values["login_id"] else 0
	doc.login_id = values["login_id"] or None
	doc.awaiting_password = 0
	doc.always_use_account_email_id_as_sender = 1
	if values["password"]:
		doc.password = values["password"]
	elif values["no_auth"]:
		doc.password = None
	doc.flags.ignore_permissions = True  # the API checked the role (System Manager) before calling this
	try:
		doc.save() if name else doc.insert()
		if values["no_auth"]:
			doc.validate_smtp_conn()  # Frappe skips the check without a password: still make sure the server answers
	except EmailSetupError:
		raise
	except frappe.ValidationError as exc:
		raise _connection_error(exc) from None
	except (OSError, smtplib.SMTPException) as exc:
		raise _connection_error(exc) from None

	if name and values["sender_name"] != name:
		from frappe.model.rename_doc import rename_doc

		rename_doc(DOCTYPE, name, values["sender_name"], force=True, ignore_permissions=True, show_alert=False)
		frappe.db.set_value(DOCTYPE, values["sender_name"], "email_account_name", values["sender_name"], update_modified=False)
	return state(staff=True)


# -- test email --------------------------------------------------------------------------------------------


def send_test(to: str) -> None:
	"""Send one plain test message through the default account now, not through the queue, so the answer says
	whether the server took it."""
	from frappe.email.doctype.email_account.email_account import EmailAccount

	from benchpress_scheduler.branding import get_branding

	account = EmailAccount.find_default_outgoing()
	if not account or not account.email_id or not frappe.db.exists(DOCTYPE, account.name):
		raise EmailSetupError(frappe._("Set up the email account first."), [])
	brand = (get_branding().get("organisation_name") or "Benchpress Scheduler").strip()
	msg = EmailMessage()
	msg["Subject"] = frappe._("Test email from {0}").format(brand)
	msg["From"] = formataddr((account.name, account.email_id))
	msg["To"] = to
	msg["Message-ID"] = make_msgid(domain=account.email_id.split("@", 1)[-1])
	msg.set_content(
		"\n".join(
			[
				frappe._("Your workspace can send email."),
				"",
				frappe._("Booking confirmations, reminders and host invitations are sent from {0}.").format(account.email_id),
				frappe._("You can delete this message."),
			]
		)
	)
	server = None
	try:
		server = account.get_smtp_server()
		server.session.send_message(msg)
	except frappe.ValidationError as exc:
		raise _connection_error(exc) from None
	except (OSError, smtplib.SMTPException) as exc:
		raise _connection_error(exc) from None
	finally:
		if server is not None:
			try:
				server.quit()
			except Exception:
				pass
