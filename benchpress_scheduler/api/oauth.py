"""OAuth callbacks (plan §3.5). STUB written by T-06 (fdev); sdev fills the bodies from T-20/T-21.

GET and NOT allow_guest: a signed-out browser gets Frappe's 403 and nothing is stored. The callbacks never
raise: any failure redirects to `/scheduler/integrations?oauth=failed` (plan §3.5). The `code` argument is
copied into a variable named `oauth_code_token` first so Frappe's traceback sanitizer would hide it (§8.1-13)."""

import frappe

from benchpress_scheduler.api._common import require_role
from benchpress_scheduler.integrations import google, zoho_oauth

FAILED_PATH = "/scheduler/integrations?oauth=failed"
OK_PATH = "/scheduler/integrations?oauth=ok"


def _redirect(path: str):
	frappe.local.response["type"] = "redirect"
	frappe.local.response["location"] = path


@frappe.whitelist(methods=["GET"])
def google_callback(code: str = "", state: str = "", error: str = ""):
	"""Google sends the browser back here with ``code`` and ``state``.

	Not allow_guest: a signed-out browser gets Frappe's 403 before this runs and nothing is stored. Signed in, the
	state must be known, unused, unexpired and bound to this user. Never raises; always redirects."""
	require_role()
	user = frappe.session.user
	oauth_code_token = code if isinstance(code, str) else ""
	oauth_state_token = state if isinstance(state, str) else ""
	try:
		if error or not oauth_code_token or not oauth_state_token:
			if oauth_state_token:
				google.consume_state(oauth_state_token, user)  # a refused consent still uses the state up
			return _redirect(FAILED_PATH)
		ok = google.complete_callback(oauth_code_token, oauth_state_token, user)
	except Exception:
		ok = False
	_redirect(OK_PATH if ok else FAILED_PATH)


@frappe.whitelist(methods=["GET"])
def zoho_callback(code: str = "", state: str = "", location: str = "", error: str = ""):
	"""Zoho sends the browser back here with ``code``, ``state`` and ``location`` (the data centre).

	Not allow_guest: a signed-out browser gets Frappe's 403 before this runs and nothing is stored. Signed in,
	the state must be known, unused, unexpired and bound to this user. The redirect target is always
	/scheduler/integrations; the page re-reads the connection state from the server (no claim in the URL)."""
	require_role()
	user = frappe.session.user
	oauth_code_token = code if isinstance(code, str) else ""
	oauth_state_token = state if isinstance(state, str) else ""
	zoho_location = location if isinstance(location, str) else ""
	try:
		if error or not oauth_code_token or not oauth_state_token:
			if oauth_state_token:
				zoho_oauth.consume_state(oauth_state_token, user)  # a refused consent still uses the state up
			return _redirect(FAILED_PATH)
		ok = zoho_oauth.complete_callback(oauth_code_token, oauth_state_token, zoho_location[:20], user)
	except Exception:
		ok = False
	_redirect(OK_PATH if ok else FAILED_PATH)
