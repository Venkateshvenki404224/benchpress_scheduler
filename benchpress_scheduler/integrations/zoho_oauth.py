"""Zoho OAuth: client settings, the web flow, token refresh, and the one authorised API call (plan 3.5, R-ZHO-01/02).

* The client (data centre, id, secret) lives in ``Scheduler Integration Settings``; the secret is a Password
  field and is read with ``get_password`` only here.
* ``new_state`` keeps 32 random bytes in the cache for 10 minutes, bound to the user, provider and scope, and
  ``consume_state`` deletes it on first read (``GETDEL``), so a state works once.
* The data centre of a connection comes from the ``location`` Zoho sends back with the code (``in``, ``eu``,
  ``us``...). The code is exchanged at that data centre's accounts server and every later call goes to the
  ``api_domain`` of the token response, never to a hard-coded host.
* ``call`` refreshes the access token when it is about to expire, retries once after a 401, and turns
  ``invalid_grant`` into ``Needs reauth``. "Connected" needs ``verified_at_utc`` (set by a successful call).

Variables that hold a secret, code, state or token have ``token`` or ``secret`` in their name (rule 8.1-13).
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
from datetime import timedelta
from urllib.parse import urlencode

import frappe
from frappe.utils import get_url
from frappe.utils.password import get_decrypted_password

from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.integrations import zoho_dc
from benchpress_scheduler.integrations.base import ProviderError, error_for_response, log_error_redacted, redact_text

SETTINGS = "Scheduler Integration Settings"
CONNECTION = "Scheduler Connection"
STATE_TTL_SECONDS = 600
CALLBACK_METHOD = "benchpress_scheduler.api.oauth.zoho_callback"
DCS = ("com", "in", "eu")  # offered in the settings (plan 2.2)

# Workspace connection = CRM. Host connection = Calendar and Meeting (T-24 confirms these live).
# SEC-10: each module gets only the operations the code uses, where Zoho documents that narrower scope; no CRM scope
# allows DELETE. Sources and the scopes kept wide are listed in docs/INTEGRATIONS.md ("Why these scopes").
CRM_SCOPES = (
	"ZohoCRM.modules.leads.CREATE",  # upsert by Email (the upsert page lists ALL, WRITE or CREATE)
	"ZohoCRM.modules.leads.UPDATE",  # upsert may update the Lead it finds
	"ZohoCRM.modules.contacts.READ",  # search by email
	"ZohoCRM.modules.contacts.CREATE",  # upsert by Email
	"ZohoCRM.modules.contacts.UPDATE",  # link an existing Contact to its Account
	"ZohoCRM.modules.accounts.READ",  # search by name
	"ZohoCRM.modules.accounts.CREATE",  # insert
	"ZohoSearch.securesearch.READ",
	"ZohoCRM.modules.events.CREATE",  # insert the booking's Event
	"ZohoCRM.modules.events.UPDATE",  # reschedule or mark it cancelled
	"ZohoCRM.settings.fields.READ",
	"ZohoCRM.settings.modules.READ",
	"ZohoCRM.users.READ",
)
HOST_SCOPES = (
	"ZohoCalendar.calendar.READ",  # list the host's calendars
	"ZohoCalendar.event.ALL",  # create, read, update and delete the booking's event: every operation is used
	"ZohoCalendar.freebusy.READ",  # busy time
	"ZohoMeeting.meeting.ALL",  # kept wide: Zoho does not document which scope its delete-session and user.json calls need
)
_STATE_RE = re.compile(r"^[A-Za-z0-9_\-]{43}$")  # token_urlsafe(32)
REFRESH_MARGIN = timedelta(seconds=90)
VERIFIED_WRITE_EVERY = timedelta(seconds=60)


# --------------------------------------------------------------------------- client settings


def redirect_uri() -> str:
	return get_url(f"/api/method/{CALLBACK_METHOD}")


def get_client() -> dict:
	"""``{dc, client_id, client_secret}``. The secret is decrypted here and goes nowhere but the token call."""
	doc = frappe.get_doc(SETTINGS)
	client_secret = doc.get_password("zoho_client_secret", raise_exception=False) or ""
	dc = (doc.zoho_dc or zoho_dc.DEFAULT_DC).strip().lower()
	return {"dc": dc, "client_id": (doc.zoho_client_id or "").strip(), "client_secret": client_secret}


def save_client(dc: str, client_id: str, client_secret: str) -> None:
	"""Store the client. A change of client or data centre marks the workspace connection ``Needs reauth``."""
	doc = frappe.get_doc(SETTINGS)
	changed = (doc.zoho_dc != dc) or (doc.zoho_client_id != client_id)
	if client_secret != (doc.get_password("zoho_client_secret", raise_exception=False) or ""):
		changed = True
	doc.zoho_dc = dc
	doc.zoho_client_id = client_id
	doc.zoho_client_secret = client_secret
	doc.flags.ignore_permissions = True  # plan 8.2: no role has DocType rights on this single; the caller checked Scheduler Admin
	doc.save()
	if changed:
		for name in frappe.get_all(CONNECTION, filters={"provider": "Zoho"}, pluck="name"):
			frappe.db.set_value(
				CONNECTION, name, {"status": "Needs reauth", "status_reason": "The Zoho client settings changed. Connect again."}
			)
		from benchpress_scheduler.notify import connection

		frappe.db.after_commit.add(connection.queue_check)  # R-06: every host is told once


# --------------------------------------------------------------------------- state


def _state_key(state_token: str) -> str:
	return frappe.cache.make_key("sched_zoho_oauth_state:" + hashlib.sha256(state_token.encode()).hexdigest())


def new_state(user: str, scope: str) -> str:
	"""32 random bytes, kept 10 minutes with the user and scope. Returned once, never stored in clear."""
	state_token = secrets.token_urlsafe(32)
	frappe.cache.set(  # nosemgrep: frappe-cache-breaks-multitenancy (key is made with make_key)
		_state_key(state_token),
		json.dumps({"user": user, "provider": "zoho", "scope": scope}),
		ex=STATE_TTL_SECONDS,
	)
	return state_token


def consume_state(state_token: str, user: str) -> dict | None:
	"""The stored ``{user, provider, scope}`` if the state is known, unused, unexpired and bound to ``user``.
	The state is deleted by the read, so a replay finds nothing."""
	if not isinstance(state_token, str) or not _STATE_RE.match(state_token):
		return None
	raw = frappe.cache.getdel(_state_key(state_token))
	if not raw:
		return None
	try:
		data = json.loads(raw)
	except ValueError:
		return None
	if not isinstance(data, dict) or data.get("provider") != "zoho" or data.get("user") != user:
		return None
	if data.get("scope") not in ("host", "workspace"):
		return None
	return data


def authorize_url(scope: str, state_token: str) -> str:
	client = get_client()
	scopes = CRM_SCOPES if scope == "workspace" else HOST_SCOPES
	query = urlencode(
		{
			"scope": ",".join(scopes),
			"client_id": client["client_id"],
			"response_type": "code",
			"access_type": "offline",
			"prompt": "consent",
			"redirect_uri": redirect_uri(),
			"state": state_token,
		}
	)
	return f"{zoho_dc.auth_url(client['dc'])}?{query}"


# --------------------------------------------------------------------------- token endpoint


def _http(method, url, **kw):
	from benchpress_scheduler.jobs import runner

	return runner.http(method, url, **kw)


def _token_request(dc: str, form: dict) -> dict:
	"""POST to the data centre's token endpoint. Zoho answers some failures with HTTP 200 and ``{"error": ...}``."""
	response = _http("POST", zoho_dc.token_url(dc), data=form, raise_for_status=False)
	try:
		body = response.json()
	except ValueError:
		body = {}
	if not isinstance(body, dict):
		body = {}
	error = str(body.get("error") or "")
	if error:
		if error in ("invalid_grant", "invalid_code", "invalid_client_secret"):
			raise ProviderError("invalid_grant", False, f"Zoho refused the grant: {error}")
		if error in ("access_denied", "Access Denied"):
			raise ProviderError("rate_limited", True, "Zoho refused the request for now. It will be retried.")
		raise ProviderError("auth_error", False, f"Zoho token error: {error}")
	if response.status_code >= 400:
		raise error_for_response(response, "POST", zoho_dc.token_url(dc))
	return body


def _expires_at(body: dict):
	try:
		seconds = int(body.get("expires_in") or 3600)
	except (TypeError, ValueError):
		seconds = 3600
	return utcnow() + timedelta(seconds=max(60, min(seconds, 86400)))


def exchange_code(oauth_code_token: str, location: str = "") -> dict:
	"""Swap the authorisation code for tokens at the accounts server of the user's data centre."""
	client = get_client()
	if not client["client_id"] or not client["client_secret"]:
		raise ProviderError("not_configured", False, "The Zoho client is not set up.")
	dc = zoho_dc.from_location(location) or client["dc"]
	body = _token_request(
		dc,
		{
			"grant_type": "authorization_code",
			"client_id": client["client_id"],
			"client_secret": client["client_secret"],
			"redirect_uri": redirect_uri(),
			"code": oauth_code_token,
		},
	)
	dc = zoho_dc.from_location(body.get("location")) or dc
	refresh_token = body.get("refresh_token") or ""
	access_token = body.get("access_token") or ""
	if not refresh_token or not access_token:
		raise ProviderError("no_refresh", False, "Zoho did not return a refresh token. Connect again and approve every permission.")
	api_domain = zoho_dc.validate_api_domain(body.get("api_domain")) or zoho_dc.crm_base(dc)
	return {
		"dc": dc,
		"api_domain": api_domain,
		"access_token": access_token,
		"refresh_token": refresh_token,
		"expires_at_utc": _expires_at(body),
	}


# --------------------------------------------------------------------------- connection rows


def save_connection(scope: str, user: str | None, tokens: dict) -> str:
	"""Create or update the one Zoho connection row of this scope and user. Returns its name."""
	scope_value = "Workspace" if scope == "workspace" else "Host"
	filters = {"provider": "Zoho", "scope": scope_value}
	if scope_value == "Host":
		filters["user"] = user
	name = frappe.db.get_value(CONNECTION, filters, "name")
	doc = frappe.get_doc(CONNECTION, name) if name else frappe.new_doc(CONNECTION)
	doc.provider = "Zoho"
	doc.scope = scope_value
	doc.user = user if scope_value == "Host" else None
	doc.dc = tokens["dc"]
	doc.api_domain = tokens["api_domain"]
	doc.access_token = tokens["access_token"]
	doc.refresh_token = tokens["refresh_token"]
	doc.expires_at_utc = tokens["expires_at_utc"]
	doc.scopes = ",".join(CRM_SCOPES if scope_value == "Workspace" else HOST_SCOPES)
	doc.status = "Active"
	doc.status_reason = ""
	doc.last_error = ""
	doc.verified_at_utc = None  # "connected" waits for a successful call
	doc.flags.ignore_permissions = True  # plan 8.2: no role has DocType rights on Scheduler Connection
	doc.save() if name else doc.insert()
	if doc.scope == "Host":
		_after_reconnect(doc.name)
	return doc.name


def _after_reconnect(conn_name: str) -> None:
	"""R-06: calendar jobs that failed while the connection was broken run again once this save is committed."""
	try:
		frappe.enqueue("benchpress_scheduler.notify.connection.restored", queue="short", enqueue_after_commit=True, name=conn_name)
	except Exception:
		log_error_redacted("Scheduler: could not queue the re-send after a reconnect")


def set_status(conn_name: str, status: str, reason: str = "") -> None:
	"""Needs reauth / Error / Active, with a redacted reason. Commits: a failing job rolls back afterwards."""
	values = {"status": status, "status_reason": redact_text(reason)[:500]}
	if status != "Active":
		values["last_error"] = values["status_reason"]
	frappe.db.set_value(CONNECTION, conn_name, values)
	frappe.db.commit()  # nosemgrep
	if status != "Active":
		from benchpress_scheduler.notify import connection

		connection.queue_check()  # R-06: tell the host once


def mark_verified(conn_name: str, account_label: str | None = None) -> None:
	"""A call succeeded: the connection is verified now (state.py: ``connected`` needs this within 24 h)."""
	row = frappe.db.get_value(CONNECTION, conn_name, ["verified_at_utc", "status"], as_dict=True)
	if not row:
		return
	now = utcnow()
	if account_label is None and row.status == "Active" and row.verified_at_utc and now - row.verified_at_utc < VERIFIED_WRITE_EVERY:
		return
	values = {"verified_at_utc": now, "status": "Active", "status_reason": "", "last_error": ""}
	if account_label:
		values["account_label"] = account_label[:140]
	frappe.db.set_value(CONNECTION, conn_name, values)
	frappe.db.commit()  # nosemgrep


def get_access_token(conn_name: str, force: bool = False) -> str:
	"""A valid access token for the connection, refreshed when it is about to expire (or ``force``)."""
	row = frappe.db.get_value(CONNECTION, conn_name, ["expires_at_utc", "dc", "status"], as_dict=True)
	if not row:
		raise ProviderError("not_connected", False, "Zoho is not connected.")
	if row.status == "Needs reauth":
		raise ProviderError("needs_reauth", False, "Zoho needs to be connected again.")
	if not force and row.expires_at_utc and row.expires_at_utc - utcnow() > REFRESH_MARGIN:
		access_token = get_decrypted_password(CONNECTION, conn_name, "access_token", raise_exception=False)
		if access_token:
			return access_token
	# One refresh at a time: lock the row, then look again (another worker may have refreshed).
	frappe.db.get_value(CONNECTION, conn_name, "name", for_update=True)
	row = frappe.db.get_value(CONNECTION, conn_name, ["expires_at_utc", "dc"], as_dict=True)
	if not force and row.expires_at_utc and row.expires_at_utc - utcnow() > REFRESH_MARGIN:
		access_token = get_decrypted_password(CONNECTION, conn_name, "access_token", raise_exception=False)
		if access_token:
			frappe.db.commit()  # nosemgrep  (releases the lock)
			return access_token
	refresh_token = get_decrypted_password(CONNECTION, conn_name, "refresh_token", raise_exception=False)
	client = get_client()
	if not refresh_token or not client["client_id"]:
		frappe.db.commit()  # nosemgrep
		raise ProviderError("not_connected", False, "Zoho is not connected.")
	try:
		body = _token_request(
			row.dc or client["dc"],
			{
				"grant_type": "refresh_token",
				"client_id": client["client_id"],
				"client_secret": client["client_secret"],
				"refresh_token": refresh_token,
			},
		)
	except ProviderError as e:
		frappe.db.rollback()
		if e.code == "invalid_grant":
			set_status(conn_name, "Needs reauth", "Zoho no longer accepts the saved connection. Connect again.")
			raise ProviderError("needs_reauth", False, "Zoho needs to be connected again.") from None
		frappe.db.commit()  # nosemgrep
		raise
	access_token = body.get("access_token") or ""
	if not access_token:
		frappe.db.commit()  # nosemgrep
		raise ProviderError("auth_error", False, "Zoho returned no access token.")
	doc = frappe.get_doc(CONNECTION, conn_name)
	doc.access_token = access_token
	doc.expires_at_utc = _expires_at(body)
	api_domain = zoho_dc.validate_api_domain(body.get("api_domain"))
	if api_domain:
		doc.api_domain = api_domain
	doc.flags.ignore_permissions = True
	doc.save()
	frappe.db.commit()  # nosemgrep
	return access_token


# --------------------------------------------------------------------------- the authorised call


def base_url(conn: dict, base: str = "crm") -> str:
	dc = conn.get("dc") or zoho_dc.DEFAULT_DC
	if base == "calendar":
		return zoho_dc.calendar_base(dc)
	if base == "meeting":
		return zoho_dc.meeting_base(dc)
	return (conn.get("api_domain") or zoho_dc.crm_base(dc)).rstrip("/") + "/crm/v7"


def _record_message(response) -> str:
	"""The first record's code and message from a Zoho answer, or ''."""
	try:
		body = response.json()
	except ValueError:
		return ""
	if not isinstance(body, dict):
		return ""
	rows = body.get("data")
	row = rows[0] if isinstance(rows, list) and rows and isinstance(rows[0], dict) else body
	parts = [str(row.get("code") or ""), str(row.get("message") or "")]
	details = row.get("details")
	if isinstance(details, dict) and details.get("api_name"):
		parts.append(f"field {details['api_name']}")
	return redact_text(": ".join(p for p in parts if p))[:300]


def call(
	conn_name: str, method: str, path: str, *, base: str = "crm", params: dict | None = None, json_body=None, headers: dict | None = None
):
	"""One authorised Zoho call. Returns the response for 200/201/202/204/207 and for a 4xx that carries a
	record message (the caller reads per-record results). Raises ``ProviderError`` for everything else:
	429 and 5xx are retryable; 401 after a refresh marks the connection ``Needs reauth``."""
	conn = frappe.db.get_value(CONNECTION, conn_name, ["dc", "api_domain", "status"], as_dict=True)
	if not conn:
		raise ProviderError("not_connected", False, "Zoho is not connected.")
	url = base_url(conn, base) + path
	response = None
	for attempt in (0, 1):
		access_token = get_access_token(conn_name, force=bool(attempt))
		send = {"Authorization": f"Zoho-oauthtoken {access_token}", "Content-Type": "application/json;charset=UTF-8", **(headers or {})}
		response = _http(method, url, headers=send, params=params, json=json_body, raise_for_status=False)
		if response.status_code != 401:
			break
	if response.status_code == 401:
		set_status(conn_name, "Needs reauth", "Zoho rejected the saved connection. Connect again.")
		raise ProviderError("needs_reauth", False, "Zoho needs to be connected again.")
	status = response.status_code
	if status in (200, 201, 202, 204, 207):
		mark_verified(conn_name)
		return response
	if status == 429 or status >= 500 or status == 408:
		raise error_for_response(response, method.upper(), url)
	message = _record_message(response)
	if message:
		raise ProviderError("record_failed", False, message)
	raise error_for_response(response, method.upper(), url)


# --------------------------------------------------------------------------- test and disconnect


def _account_label(conn_name: str) -> str | None:
	"""Best effort: the email of the connected Zoho user. A missing scope just leaves the label generic."""
	try:
		body = call(conn_name, "GET", "/users", params={"type": "CurrentUser"}).json()
		user = (body.get("users") or [{}])[0]
		return str(user.get("email") or user.get("full_name") or "")[:140] or None
	except (ProviderError, ValueError, AttributeError, IndexError):
		return None


def test_connection(conn_name: str) -> None:
	"""A live call to the account. Success sets ``verified_at_utc``; failure sets ``Needs reauth`` or ``Error``.
	Raises ``ProviderError`` so the caller can show the reason.

	A workspace connection reads the Leads module metadata (CRM). A host connection lists the Calendar
	calendars and reads the Zoho Meeting user: each success records the data centre in
	``zoho_calendar_verified_dcs`` / ``zoho_meeting_verified_dcs`` (T-24). Zoho Meeting is optional: a host
	without it stays connected for Calendar, and the data centre is simply not recorded for Meeting."""
	conn = frappe.db.get_value(CONNECTION, conn_name, ["scope", "dc"], as_dict=True)
	if conn.scope == "Host":
		return _test_host_connection(conn_name, conn.dc)
	try:
		call(conn_name, "GET", "/settings/modules/Leads")
	except ProviderError as e:
		if e.code != "needs_reauth":
			set_status(conn_name, "Error", e.message or e.code)
		raise
	label = _account_label(conn_name) or f"Zoho account (.{conn.dc})"
	mark_verified(conn_name, label)


def _test_host_connection(conn_name: str, dc: str) -> None:
	from benchpress_scheduler.integrations import zoho_calendar, zoho_meeting

	try:
		zoho_calendar.live_check(conn_name)
	except ProviderError as e:
		if e.code != "needs_reauth":
			set_status(conn_name, "Error", e.message or e.code)
		raise
	label = None
	try:
		label = zoho_meeting.live_check(conn_name)
	except ProviderError as e:
		if e.code == "needs_reauth":
			raise
	mark_verified(conn_name, label or f"Zoho account (.{dc})")


def record_verified_dc(fieldname: str, dc: str) -> None:
	"""Add a data centre to ``zoho_calendar_verified_dcs`` or ``zoho_meeting_verified_dcs`` after a live test.
	For T-24; these fields are written only from a successful call."""
	if fieldname not in ("zoho_calendar_verified_dcs", "zoho_meeting_verified_dcs"):
		raise ValueError(fieldname)
	current = frappe.db.get_single_value(SETTINGS, fieldname) or ""
	seen = [p.strip().lower() for p in current.replace(",", "\n").splitlines() if p.strip()]
	if dc not in seen:
		seen.append(dc)
		frappe.db.set_single_value(SETTINGS, fieldname, "\n".join(seen))


def disconnect(conn_name: str) -> None:
	"""Revoke the refresh token at Zoho (best effort), then delete the connection and its stored tokens."""
	refresh_token = get_decrypted_password(CONNECTION, conn_name, "refresh_token", raise_exception=False)
	dc = frappe.db.get_value(CONNECTION, conn_name, "dc") or zoho_dc.DEFAULT_DC
	if refresh_token:
		try:
			_http("POST", zoho_dc.revoke_url(dc), params={"token": refresh_token}, raise_for_status=False, max_retries=0)
		except ProviderError:
			pass
	frappe.delete_doc(CONNECTION, conn_name, ignore_permissions=True, force=True)


# --------------------------------------------------------------------------- the callback body


def complete_callback(oauth_code_token: str, state_token: str, location: str, user: str) -> bool:
	"""Everything the callback does after the role check. Returns True when the connection is stored and
	verified. Never raises: any failure is logged without the code and returns False."""
	from benchpress_scheduler.api._common import is_admin, is_host
	from benchpress_scheduler.integrations.base import log_error_redacted

	try:
		data = consume_state(state_token, user)
		if not data:
			return False
		scope = data["scope"]
		if scope == "workspace" and not is_admin(user):
			return False
		if scope == "host" and not is_host(user):
			return False
		tokens = exchange_code(oauth_code_token, location)
		conn_name = save_connection(scope, user, tokens)
		frappe.db.commit()  # nosemgrep
		try:
			test_connection(conn_name)
		except ProviderError:
			return False  # stored, but not verified: the card says why (Error or Needs reauth)
		return True
	except ProviderError as e:
		frappe.db.rollback()
		log_error_redacted(f"Zoho OAuth callback failed: {e.code}")
		return False
	except Exception:
		frappe.db.rollback()
		log_error_redacted("Zoho OAuth callback failed")
		return False
