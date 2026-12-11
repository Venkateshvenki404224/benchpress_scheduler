"""Google: client (Google Settings + Gmail Connected App), host Calendar OAuth, free/busy, events, Meet (plan 3.5, T-21).

* The client id and secret live in Frappe's ``Google Settings`` (written by ``save_client``, enable = 1). The same
  client feeds the Connected App "Benchpress Scheduler Gmail" that T-23 uses for sending mail.
* A host connects their own calendar with our own web flow. Scopes are the two least-privilege ones below; the
  strings are copied from https://developers.google.com/workspace/calendar/api/auth (fetched 2026-12-04).
* ``call`` is the one authorised request: it refreshes the access token, retries once after a 401 and turns
  ``invalid_grant`` or a second 401 into ``Needs reauth``.
* ``GoogleCalendar`` is the CalendarAdapter (freeBusy, events insert/patch/delete). Events are inserted with
  ``sendUpdates=none`` (our .ics is the only invitation) and ``conferenceDataVersion=1``; a Google Meet booking adds
  a ``createRequest``. The event id is chosen by us (hash of booking and host), so a retry after a crash finds the
  event instead of making a second one.
* ``run_calendar_job`` and ``run_meeting_job`` are the job handlers. The Meet link may be ``pending``: the meeting
  job polls a few seconds, then retries until 60 s have passed. The confirmation mail waits for it (notify.mail).
  After the timeout the mail goes without the link and a late job adds it with sequence + 1 and an updated REQUEST.

Variables that hold a secret, code, state or token carry ``token`` or ``secret`` in the name (rule 8.1-13).
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode

import frappe
from frappe.utils import get_url
from frappe.utils.password import get_decrypted_password

from benchpress_scheduler.engine import booking as engine
from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.integrations import busy, locks, state
from benchpress_scheduler.integrations.base import ProviderError, error_for_response, log_error_redacted, redact_text

CONNECTION = "Scheduler Connection"
BOOKING = "Scheduler Booking"
SETTINGS = "Google Settings"
CONNECTED_APP = "Connected App"
CONNECTED_APP_PROVIDER_NAME = "Benchpress Scheduler Gmail"
CONNECTED_APP_NAME = "benchpress-scheduler-gmail"  # fixed, so its callback URL is known before anyone connects
CALLBACK_METHOD = "benchpress_scheduler.api.oauth.google_callback"

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API = "https://www.googleapis.com/calendar/v3"
# Exact scope strings from https://developers.google.com/workspace/calendar/api/auth
SCOPE_EVENTS = "https://www.googleapis.com/auth/calendar.events"
SCOPE_FREEBUSY = "https://www.googleapis.com/auth/calendar.freebusy"
SCOPES = (SCOPE_EVENTS, SCOPE_FREEBUSY)
# SEC-10: kept. Mail goes out through Frappe's Email Account over SMTP (smtp.gmail.com) with XOAUTH2, and Google
# documents "The scope for IMAP, POP, and SMTP access is https://mail.google.com/"
# (https://developers.google.com/workspace/gmail/imap/xoauth2-protocol). gmail.send only covers the Gmail API.
GMAIL_SCOPE = "https://mail.google.com/"

STATE_TTL_SECONDS = 600
REFRESH_MARGIN = timedelta(seconds=90)
VERIFIED_WRITE_EVERY = timedelta(seconds=60)
MEET_TIMEOUT = timedelta(seconds=60)
MEET_POLLS = 3
MEET_POLL_SLEEP = 1.0
LATE_DELAY = timedelta(minutes=2)
LATE_MAX_ATTEMPTS = 3
STALE_SECONDS = 3600
_STATE_RE = re.compile(r"^[A-Za-z0-9_\-]{43}$")
_RATE_REASONS = ("rateLimitExceeded", "userRateLimitExceeded", "quotaExceeded", "backendError")


def _sleep(seconds: float) -> None:  # replaced in tests
	time.sleep(seconds)


# --------------------------------------------------------------------------- client


def redirect_uri() -> str:
	return get_url(f"/api/method/{CALLBACK_METHOD}")


def connected_app_callback_uri() -> str:
	name = frappe.db.get_value(CONNECTED_APP, {"provider_name": CONNECTED_APP_PROVIDER_NAME}, "name") or CONNECTED_APP_NAME
	return get_url(f"/api/method/frappe.integrations.doctype.connected_app.connected_app.callback/{name}")


def redirect_uris() -> list[str]:
	return [redirect_uri(), connected_app_callback_uri()]


def get_client() -> dict:
	"""``{client_id, client_secret}`` from Google Settings. The secret goes nowhere but the token call."""
	doc = frappe.get_doc(SETTINGS)
	return {
		"client_id": (doc.client_id or "").strip(),
		"client_secret": doc.get_password("client_secret", raise_exception=False) or "",
	}


def save_client(client_id: str, client_secret: str) -> None:
	"""Write Google Settings (enable = 1) and upsert the Gmail Connected App from the same client.
	The caller has checked the role. A changed client marks every Google connection ``Needs reauth``."""
	doc = frappe.get_doc(SETTINGS)
	changed = (doc.client_id or "") != client_id or (doc.get_password("client_secret", raise_exception=False) or "") != client_secret
	doc.enable = 1
	doc.client_id = client_id
	doc.client_secret = client_secret
	doc.flags.ignore_permissions = True  # plan 8.2: Google Settings is System Manager only; Scheduler Admin was checked by the caller
	doc.save()
	_upsert_connected_app(client_id, client_secret)
	if changed:
		for name in frappe.get_all(CONNECTION, filters={"provider": "Google"}, pluck="name"):
			frappe.db.set_value(
				CONNECTION, name, {"status": "Needs reauth", "status_reason": "The Google client settings changed. Connect again."}
			)
		from benchpress_scheduler.notify import connection

		frappe.db.after_commit.add(connection.queue_check)  # R-06: every host is told once


def _upsert_connected_app(client_id: str, client_secret: str) -> None:
	name = frappe.db.get_value(CONNECTED_APP, {"provider_name": CONNECTED_APP_PROVIDER_NAME}, "name")
	if name:
		app = frappe.get_doc(CONNECTED_APP, name)
	else:
		app = frappe.new_doc(CONNECTED_APP)
		app.name = CONNECTED_APP_NAME
	app.provider_name = CONNECTED_APP_PROVIDER_NAME
	app.client_id = client_id
	app.client_secret = client_secret
	app.authorization_uri = AUTH_URL
	app.token_uri = TOKEN_URL
	app.revocation_uri = REVOKE_URL
	app.userinfo_uri = "https://openidconnect.googleapis.com/v1/userinfo"
	app.set("scopes", [{"scope": GMAIL_SCOPE}])
	app.set("query_parameters", [{"key": "access_type", "value": "offline"}, {"key": "prompt", "value": "consent"}])
	app.flags.ignore_permissions = True  # plan 8.2: Connected App is System Manager only; role checked by the caller
	if name:
		app.save()
		return
	# Connected App has hash naming; the import flag keeps the fixed name so the callback URL is predictable.
	previous = frappe.flags.in_import
	frappe.flags.in_import = True
	try:
		app.insert()
	finally:
		frappe.flags.in_import = previous


# --------------------------------------------------------------------------- state


def _state_key(state_token: str) -> str:
	return frappe.cache.make_key("sched_google_oauth_state:" + hashlib.sha256(state_token.encode()).hexdigest())


def new_state(user: str) -> str:
	state_token = secrets.token_urlsafe(32)
	frappe.cache.set(  # nosemgrep: frappe-cache-breaks-multitenancy (key is made with make_key)
		_state_key(state_token), json.dumps({"user": user, "provider": "google", "scope": "host"}), ex=STATE_TTL_SECONDS
	)
	return state_token


def consume_state(state_token: str, user: str) -> dict | None:
	"""The stored data when the state is known, unused, unexpired and bound to ``user``; the read deletes it."""
	if not isinstance(state_token, str) or not _STATE_RE.match(state_token):
		return None
	key = _state_key(state_token)
	raw = frappe.cache.get(key)
	if not raw:
		return None
	try:
		data = json.loads(raw)
	except ValueError:
		return None
	if not isinstance(data, dict) or data.get("provider") != "google" or data.get("user") != user:
		return None  # someone else's state is left alone
	if not frappe.cache.getdel(key):  # the delete decides: only one caller can win
		return None
	return data


def authorize_url(state_token: str) -> str:
	client = get_client()
	query = urlencode(
		{
			"client_id": client["client_id"],
			"redirect_uri": redirect_uri(),
			"response_type": "code",
			"scope": " ".join(SCOPES),
			"access_type": "offline",
			"prompt": "consent",
			"state": state_token,
		}
	)
	return f"{AUTH_URL}?{query}"


# --------------------------------------------------------------------------- http


def _http(method, url, **kw):
	from benchpress_scheduler.jobs import runner

	return runner.http(method, url, **kw)


def _timeout() -> tuple[float, float] | None:
	"""Inside a free/busy budget the HTTP timeouts shrink to what is left of it."""
	left = busy.remaining_seconds()
	if left is None:
		return None
	if left <= 0.05:
		raise ProviderError("timeout", True, "The free/busy time budget is spent.")
	return (min(5.0, left), min(10.0, left))


def _kw() -> dict:
	timeout = _timeout()
	if timeout is None:
		return {}
	return {"timeout": timeout, "max_retries": 0}


def _token_request(form: dict) -> dict:
	response = _http("POST", TOKEN_URL, data=form, raise_for_status=False, **_kw())
	try:
		body = response.json()
	except ValueError:
		body = {}
	if not isinstance(body, dict):
		body = {}
	error = str(body.get("error") or "")
	if error:
		if error == "invalid_grant":
			raise ProviderError("invalid_grant", False, f"Google refused the grant: {error}")
		if error in ("invalid_client", "unauthorized_client"):
			# A wrong client id or secret is the workspace's setup, not this host's grant: an Error with Google's words.
			detail = redact_text(str(body.get("error_description") or ""))[:200]
			raise ProviderError("invalid_client", False, f"Google refused the client: {detail or error}")
		raise ProviderError("auth_error", response.status_code >= 500, f"Google token error: {error}")
	if response.status_code >= 400:
		raise error_for_response(response, "POST", TOKEN_URL)
	return body


def _expires_at(body: dict):
	try:
		seconds = int(body.get("expires_in") or 3600)
	except (TypeError, ValueError):
		seconds = 3600
	return utcnow() + timedelta(seconds=max(60, min(seconds, 86400)))


def exchange_code(oauth_code_token: str) -> dict:
	client = get_client()
	if not client["client_id"] or not client["client_secret"]:
		raise ProviderError("not_configured", False, "The Google client is not set up.")
	body = _token_request(
		{
			"grant_type": "authorization_code",
			"client_id": client["client_id"],
			"client_secret": client["client_secret"],
			"redirect_uri": redirect_uri(),
			"code": oauth_code_token,
		}
	)
	refresh_token = body.get("refresh_token") or ""
	access_token = body.get("access_token") or ""
	if not refresh_token or not access_token:
		raise ProviderError("no_refresh", False, "Google did not return a refresh token. Connect again and allow access.")
	granted = set(str(body.get("scope") or "").split())
	if granted and not set(SCOPES) <= granted:
		raise ProviderError("scope_missing", False, "Google did not grant both calendar permissions. Connect again and allow both.")
	return {"access_token": access_token, "refresh_token": refresh_token, "expires_at_utc": _expires_at(body)}


# --------------------------------------------------------------------------- connection rows


def save_connection(user: str, tokens: dict) -> str:
	name = frappe.db.get_value(CONNECTION, {"provider": "Google", "scope": "Host", "user": user}, "name")
	doc = frappe.get_doc(CONNECTION, name) if name else frappe.new_doc(CONNECTION)
	doc.provider = "Google"
	doc.scope = "Host"
	doc.user = user
	doc.access_token = tokens["access_token"]
	doc.refresh_token = tokens["refresh_token"]
	doc.expires_at_utc = tokens["expires_at_utc"]
	doc.scopes = " ".join(SCOPES)
	doc.status = "Active"
	doc.status_reason = ""
	doc.last_error = ""
	doc.verified_at_utc = None  # "connected" waits for a successful call
	if not doc.get("calendars"):
		doc.append(
			"calendars",
			{"calendar_id": "primary", "calendar_name": "Primary calendar", "check_conflicts": 1, "is_destination": 1},
		)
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
	values = {"status": status, "status_reason": redact_text(reason)[:500]}
	if status != "Active":
		values["last_error"] = values["status_reason"]
	frappe.db.set_value(CONNECTION, conn_name, values)
	frappe.db.commit()  # nosemgrep
	if status != "Active":
		from benchpress_scheduler.notify import connection

		connection.queue_check()  # R-06: tell the host once


def mark_verified(conn_name: str, account_label: str | None = None) -> None:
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
	row = frappe.db.get_value(CONNECTION, conn_name, ["expires_at_utc", "status"], as_dict=True)
	if not row:
		raise ProviderError("not_connected", False, "Google is not connected.")
	if row.status == "Needs reauth":
		raise ProviderError("needs_reauth", False, "Google needs to be connected again.")
	if not force and row.expires_at_utc and row.expires_at_utc - utcnow() > REFRESH_MARGIN:
		access_token = get_decrypted_password(CONNECTION, conn_name, "access_token", raise_exception=False)
		if access_token:
			return access_token
	frappe.db.get_value(CONNECTION, conn_name, "name", for_update=True)  # one refresh at a time
	row = frappe.db.get_value(CONNECTION, conn_name, ["expires_at_utc"], as_dict=True)
	if not force and row.expires_at_utc and row.expires_at_utc - utcnow() > REFRESH_MARGIN:
		access_token = get_decrypted_password(CONNECTION, conn_name, "access_token", raise_exception=False)
		if access_token:
			frappe.db.commit()  # nosemgrep  (releases the lock)
			return access_token
	refresh_token = get_decrypted_password(CONNECTION, conn_name, "refresh_token", raise_exception=False)
	client = get_client()
	if not refresh_token or not client["client_id"]:
		frappe.db.commit()  # nosemgrep
		raise ProviderError("not_connected", False, "Google is not connected.")
	try:
		body = _token_request(
			{
				"grant_type": "refresh_token",
				"client_id": client["client_id"],
				"client_secret": client["client_secret"],
				"refresh_token": refresh_token,
			}
		)
	except ProviderError as e:
		frappe.db.rollback()
		if e.code == "invalid_grant":
			set_status(conn_name, "Needs reauth", "Google no longer accepts the saved connection. Connect again.")
			raise ProviderError("needs_reauth", False, "Google needs to be connected again.") from None
		frappe.db.commit()  # nosemgrep
		raise
	access_token = body.get("access_token") or ""
	if not access_token:
		frappe.db.commit()  # nosemgrep
		raise ProviderError("auth_error", False, "Google returned no access token.")
	doc = frappe.get_doc(CONNECTION, conn_name)
	doc.access_token = access_token
	doc.expires_at_utc = _expires_at(body)
	doc.flags.ignore_permissions = True
	doc.save()
	frappe.db.commit()  # nosemgrep
	return access_token


# --------------------------------------------------------------------------- the authorised call


def _rate_limited(response) -> bool:
	try:
		errors = (response.json().get("error") or {}).get("errors") or []
	except (ValueError, AttributeError):
		return False
	return any(isinstance(e, dict) and e.get("reason") in _RATE_REASONS for e in errors)


def call(conn_name: str, method: str, path: str, *, params: dict | None = None, json_body=None, ok_statuses=(200, 201, 204)):
	"""One authorised Calendar API call. Returns the response for ``ok_statuses``; raises ProviderError otherwise
	(429, 5xx and Google's rate-limit 403 are retryable; a 401 after a refresh sets ``Needs reauth``)."""
	url = API + path
	response = None
	for attempt in (0, 1):
		access_token = get_access_token(conn_name, force=bool(attempt))
		headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json; charset=UTF-8"}
		response = _http(method, url, headers=headers, params=params, json=json_body, raise_for_status=False, **_kw())
		if response.status_code != 401:
			break
	if response.status_code == 401:
		set_status(conn_name, "Needs reauth", "Google rejected the saved connection. Connect again.")
		raise ProviderError("needs_reauth", False, "Google needs to be connected again.")
	status = response.status_code
	if status in ok_statuses:
		mark_verified(conn_name)
		return response
	if status == 403 and _rate_limited(response):
		err = error_for_response(response, method.upper(), url)
		raise ProviderError("rate_limited", True, err.message, retry_after=err.retry_after)
	raise error_for_response(response, method.upper(), url)


def _json(response) -> dict:
	try:
		body = response.json()
	except ValueError:
		return {}
	return body if isinstance(body, dict) else {}


# --------------------------------------------------------------------------- time helpers


def to_rfc(value: datetime) -> str:
	return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def from_rfc(text: str) -> datetime:
	parsed = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
	if parsed.tzinfo is not None:
		parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
	return parsed


# --------------------------------------------------------------------------- test and disconnect


def test_connection(conn_name: str) -> None:
	"""A live call. Success sets ``verified_at_utc`` and the account label (the primary calendar's title is the
	address); failure sets ``Needs reauth`` or ``Error``. Raises ProviderError so the caller can show the reason."""
	try:
		response = call(
			conn_name, "GET", "/calendars/primary/events",
			params={"maxResults": 1, "timeMin": to_rfc(utcnow()), "fields": "summary,timeZone"},
		)
	except ProviderError as e:
		if e.code != "needs_reauth":
			set_status(conn_name, "Error", e.message or e.code)
		raise
	label = str(_json(response).get("summary") or "")[:140] or "Google Calendar"
	mark_verified(conn_name, label)


def disconnect(conn_name: str) -> None:
	"""Revoke the refresh token at Google (best effort), then delete the connection and its stored tokens."""
	refresh_token = get_decrypted_password(CONNECTION, conn_name, "refresh_token", raise_exception=False)
	if refresh_token:
		try:
			_http("POST", REVOKE_URL, data={"token": refresh_token}, raise_for_status=False, max_retries=0)
		except ProviderError:
			pass
	frappe.delete_doc(CONNECTION, conn_name, ignore_permissions=True, force=True)


def complete_callback(oauth_code_token: str, state_token: str, user: str) -> bool:
	"""Everything the callback does after the role check. True when stored and verified. Never raises."""
	from benchpress_scheduler.api._common import is_admin, is_host
	from benchpress_scheduler.integrations.base import log_error_redacted

	try:
		if not consume_state(state_token, user) or not (is_host(user) or is_admin(user)):
			return False
		tokens = exchange_code(oauth_code_token)
		conn_name = save_connection(user, tokens)
		frappe.db.commit()  # nosemgrep
		try:
			test_connection(conn_name)
		except ProviderError:
			return False  # stored, not verified: the card says why
		return True
	except ProviderError as e:
		frappe.db.rollback()
		log_error_redacted(f"Google OAuth callback failed: {e.code}")
		return False
	except Exception:
		frappe.db.rollback()
		log_error_redacted("Google OAuth callback failed")
		return False


# --------------------------------------------------------------------------- calendar adapter


def event_id_for(booking_uid: str, host: str) -> str:
	"""A client-chosen Google event id: lower-case hex is inside Google's allowed alphabet (a-v, 0-9)."""
	return "bp" + hashlib.sha256(f"{booking_uid}|{host}".encode()).hexdigest()[:40]


def _calendar_id(conn) -> str:
	for row in conn.get("calendars") or []:
		if row.is_destination and row.calendar_id:
			return row.calendar_id
	return "primary"


def _q(calendar_id: str) -> str:
	return quote(calendar_id, safe="")


def _stale_key(conn_name: str, start: datetime, end: datetime) -> str:
	return f"{busy.CACHE_PREFIX}stale:{hashlib.sha256(f'{conn_name}|{start}|{end}'.encode()).hexdigest()[:32]}"


class GoogleCalendar:
	"""CalendarAdapter over Google's REST API. ``conn`` is a Scheduler Connection document."""

	def freebusy(self, conn, start: datetime, end: datetime) -> list:
		# No rows at all: the primary calendar. Rows but none ticked: nothing blocks (an unselected calendar never does).
		ids = [r.calendar_id for r in conn.calendars if r.check_conflicts and r.calendar_id] if conn.calendars else ["primary"]
		if not ids:
			return []
		body = {"timeMin": to_rfc(start), "timeMax": to_rfc(end), "timeZone": "UTC", "items": [{"id": i} for i in ids]}
		response = call(conn.name, "POST", "/freeBusy", json_body=body)
		data = _json(response)
		blocks = []
		for cal_id in ids:
			entry = (data.get("calendars") or {}).get(cal_id) or {}
			for err in entry.get("errors") or []:
				if isinstance(err, dict) and err.get("reason") in ("notFound", "internalError"):
					raise ProviderError("freebusy_error", err.get("reason") == "internalError", f"Google could not read {cal_id}: {err.get('reason')}")
			for b in entry.get("busy") or []:
				try:
					blocks.append((from_rfc(b["start"]), from_rfc(b["end"])))
				except (KeyError, ValueError, TypeError):
					continue
		return sorted(blocks)

	def create_event(self, conn, booking, host: str, *, meet: bool = False) -> dict:
		"""Insert the event (or find the one a crashed attempt made). Returns ``{event_id, meet_url, meet_state, label}``."""
		cal = _q(_calendar_id(conn))
		body = event_body(booking, host, meet=meet)
		body["id"] = event_id_for(booking.booking_uid, host)
		params = {"sendUpdates": "none", "conferenceDataVersion": 1}
		response = call(conn.name, "POST", f"/calendars/{cal}/events", params=params, json_body=body, ok_statuses=(200, 201, 409))
		if response.status_code == 409:  # the id exists: our own earlier attempt, or a deleted event coming back
			eid = body["id"]
			existing = _json(call(conn.name, "GET", f"/calendars/{cal}/events/{eid}", params={"conferenceDataVersion": 1}))
			if existing.get("status") == "cancelled":
				patch = {k: v for k, v in body.items() if k != "id"}
				existing = _json(call(conn.name, "PATCH", f"/calendars/{cal}/events/{eid}", params=params, json_body={**patch, "status": "confirmed"}))
			return _summarise(existing)
		return _summarise(_json(response))

	def get_event(self, conn, event_id: str) -> dict:
		cal = _q(_calendar_id(conn))
		return _summarise(_json(call(conn.name, "GET", f"/calendars/{cal}/events/{quote(event_id, safe='')}", params={"conferenceDataVersion": 1})))

	def update_event(self, conn, external_id: str, booking, host: str = "") -> None:
		cal = _q(_calendar_id(conn))
		body = event_body(booking, host, meet=False)
		body.pop("conferenceData", None)
		call(conn.name, "PATCH", f"/calendars/{cal}/events/{quote(external_id, safe='')}", params={"sendUpdates": "none"}, json_body=body)

	def cancel_event(self, conn, external_id: str) -> None:
		cal = _q(_calendar_id(conn))
		response = call(
			conn.name, "DELETE", f"/calendars/{cal}/events/{quote(external_id, safe='')}",
			params={"sendUpdates": "none"}, ok_statuses=(200, 204, 404, 410),
		)
		if response.status_code in (404, 410):
			return  # already gone


def _summarise(event: dict) -> dict:
	"""``{event_id, meet_url, meet_state, label}``: meet_state is none, pending, success or failure."""
	conf = event.get("conferenceData") or {}
	status = str(((conf.get("createRequest") or {}).get("status") or {}).get("statusCode") or "")
	url = ""
	for ep in conf.get("entryPoints") or []:
		if isinstance(ep, dict) and ep.get("entryPointType") == "video" and ep.get("uri"):
			url = str(ep["uri"])
			break
	url = url or str(event.get("hangoutLink") or "")
	if url:
		meet_state = "success"
	elif status in ("pending", "failure"):
		meet_state = status
	else:
		meet_state = "pending" if conf else "none"
	label = str((event.get("organizer") or {}).get("email") or (event.get("creator") or {}).get("email") or "")
	return {"event_id": str(event.get("id") or ""), "meet_url": url, "meet_state": meet_state, "label": label}


def _clean(value, limit: int) -> str:
	return " ".join(str(value or "").split())[:limit]


def event_body(booking, host: str, *, meet: bool) -> dict:
	title = frappe.db.get_value("Scheduler Event Type", booking.event_type, "title") or "Meeting"
	body = {
		"summary": _clean(f"{title} with {booking.invitee_name}", 250),
		"start": {"dateTime": to_rfc(booking.start_utc), "timeZone": "UTC"},
		"end": {"dateTime": to_rfc(booking.end_utc), "timeZone": "UTC"},
		"attendees": [{"email": booking.invitee_email, "displayName": _clean(booking.invitee_name, 100)}],
		"description": _description(booking),
		"guestsCanModify": False,
		"extendedProperties": {"private": {"benchpress_booking": booking.booking_uid}},
	}
	if meet:
		body["conferenceData"] = {
			"createRequest": {"requestId": booking.booking_uid, "conferenceSolutionKey": {"type": "hangoutsMeet"}}
		}
	elif booking.location_type in ("Phone", "In person") and booking.location_text:
		body["location"] = _clean(booking.location_text, 500)
	elif booking.join_url and booking.location_type != "Google Meet":
		body["location"] = booking.join_url
	return body


def _description(booking) -> str:
	lines = [f"Booked through Benchpress Scheduler by {_clean(booking.invitee_name, 100)} ({booking.invitee_email})."]
	if booking.join_url and booking.location_type != "Google Meet":
		lines.append(f"Join: {booking.join_url}")
	try:
		answers = json.loads(booking.get("answers") or "{}")
	except (TypeError, ValueError):
		answers = {}
	if isinstance(answers, dict):
		for key, value in list(answers.items())[:20]:
			lines.append(f"{_clean(key, 60)}: {_clean(value, 300)}")
	return "\n".join(lines)[:4000]


# --------------------------------------------------------------------------- jobs


def _organizer(booking) -> str | None:
	rows = booking.get("hosts") or []
	for r in rows:
		if r.role in ("Organizer", "Assigned"):
			return r.host
	return rows[0].host if rows else None


def _host_row(booking, host: str):
	return next((r for r in booking.get("hosts") or [] if r.host == host), None)


def _connection_doc(host: str):
	user = state.host_user(host)
	conn = state.get_connection("Google", "Host", user) if user else None
	if not conn or not conn["has_refresh_token"]:
		return None
	return frappe.get_doc(CONNECTION, conn["name"])


def _load(job):
	if not job.booking or not frappe.db.exists(BOOKING, job.booking):
		return None, None
	return frappe.get_doc(BOOKING, job.booking), _connection_doc(job.host)


def _wake_mails(booking_name: str) -> None:
	"""The meeting job is done: let the waiting confirmation mails run now (after this transaction commits)."""
	from benchpress_scheduler.jobs import outbox

	names = frappe.get_all(
		"Scheduler Job",
		filters={"booking": booking_name, "kind": "mail", "status": ["in", ["Retrying", "Queued"]]},
		pluck="name",
	)
	if names:
		now = utcnow()
		for n in names:
			frappe.db.set_value("Scheduler Job", n, "next_try_at_utc", now)
		outbox._after_commit(names)


def ensure_event(conn, booking, host: str, *, meet: bool) -> dict:
	"""The host's Google event for this booking, created once. The caller holds ``locks.booking_lock`` for the booking
	and host (``calendar_scope``), so the calendar job and the meeting job never run here together, and the stored id
	read below comes from a snapshot taken after the lock (R-13)."""
	existing = frappe.db.get_value(
		"Scheduler Booking Host", {"parent": booking.name, "parenttype": BOOKING, "host": host},
		["calendar_event_id", "calendar_provider"], as_dict=True,
	)
	adapter = GoogleCalendar()
	if existing and existing.calendar_event_id and existing.calendar_provider == "Google":
		info = {**adapter.get_event(conn, existing.calendar_event_id), "created": False}
	else:
		info = {**adapter.create_event(conn, booking, host, meet=meet), "created": True}
		frappe.db.commit()  # nosemgrep  (a fresh snapshot for the write; the provider call took time)
		engine.set_calendar_event(booking, host, "Google", info["event_id"])
	frappe.db.commit()  # nosemgrep  (keeps the id even if a later step fails)
	if info.get("label"):
		mark_verified(conn.name, info["label"])
	return info


MEET_EVENT_KEY = "google_meet_event"


def _session_mates(booking) -> list:
	"""Every other booking of the same group session (any status) with its external JSON."""
	if booking.get("kind") != "Group" or not booking.get("session_key"):
		return []
	return frappe.get_all(
		BOOKING, filters={"session_key": booking.session_key, "name": ["!=", booking.name]},
		fields=["name", "status", "external", "join_url", "conference_state"],
	)


def _session_has_meeting(booking) -> bool:
	"""A seat of this group session already has (or is waiting for) the shared Meet: do not request another."""
	return any(m.join_url or m.conference_state in ("Pending", "Ready") for m in _session_mates(booking) if m.status in engine.ACTIVE)


def _ext(raw) -> dict:
	try:
		data = json.loads(raw or "{}")
	except (TypeError, ValueError):
		return {}
	return data if isinstance(data, dict) else {}


def _holds_session_meet(booking, event_id: str) -> bool:
	"""This event made the group session's Meet and other seats are still active: keep it."""
	if _ext(booking.get("external")).get(MEET_EVENT_KEY) != event_id:
		return False
	return any(m.status in engine.ACTIVE for m in _session_mates(booking))


def _held_session_events(booking) -> list:
	"""Meet events kept alive by cancelled seats of this session, once no seat is active. Clears the markers."""
	if any(m.status in engine.ACTIVE for m in _session_mates(booking)):
		return []
	out = []
	for m in _session_mates(booking):
		eid = _ext(m.external).get(MEET_EVENT_KEY)
		if eid:
			out.append(eid)
			engine.set_external(m.name, MEET_EVENT_KEY, "")
	return out


def calendar_scope(host: str) -> str:
	return f"calendar:{host}"


def run_calendar_job(job) -> dict:
	"""Handler for ``calendar`` jobs of a host with a Google connection. Runs under the booking and host lock (R-04)."""
	if not job.booking or not frappe.db.exists(BOOKING, job.booking):
		return {"status": "Skipped", "reason": "The booking no longer exists."}
	with locks.booking_lock(job.booking, calendar_scope(job.host)):
		return _run_calendar_locked(job)


def _run_calendar_locked(job) -> dict:
	booking, conn = _load(job)
	if booking is None:
		return {"status": "Skipped", "reason": "The booking no longer exists."}
	if conn is None:
		return {"status": "Skipped", "reason": "The host has no Google account connected."}
	if conn.status != "Active":
		raise ProviderError("needs_reauth", False, "Google needs to be connected again.")
	row = _host_row(booking, job.host)
	if row is None:
		gone = engine.dropped_event_id(booking, job.host, "Google") if job.action == "cancelled" else ""
		if not gone:
			return {"status": "Skipped", "reason": "The host is not on this booking."}
		GoogleCalendar().cancel_event(conn, gone)  # the booking moved to another host
		return {"status": "Sent", "response_code": 204, "response_excerpt": "Event deleted"}
	event_id = row.calendar_event_id if row.calendar_provider == "Google" else ""
	adapter = GoogleCalendar()
	action = job.action
	if action == "cancelled":
		if not event_id:
			return {"status": "Skipped", "reason": "Nothing was sent to Google for this booking."}
		if _holds_session_meet(booking, event_id):
			return {"status": "Skipped", "reason": "This event carries the Meet link of a group session that still has seats."}
		adapter.cancel_event(conn, event_id)
		for held in _held_session_events(booking):  # last seat: end the session's Meet event too
			if held != event_id:
				adapter.cancel_event(conn, held)
		return {"status": "Sent", "response_code": 204, "response_excerpt": "Event deleted"}
	if booking.status != "Confirmed":
		return {"status": "Skipped", "reason": "The booking is not confirmed."}
	if action == "rescheduled" and event_id:
		adapter.update_event(conn, event_id, booking, job.host)
		return {"status": "Sent", "response_code": 200, "response_excerpt": "Event updated"}
	if action in ("created", "rescheduled"):
		if event_id:
			return {"status": "Skipped", "reason": "Already in Google Calendar.", "response_code": 200}
		meet = (
			booking.location_type == "Google Meet" and job.host == _organizer(booking) and not booking.join_url
			and not _session_has_meeting(booking)
		)
		info = ensure_event(conn, booking, job.host, meet=meet)
		if meet and info.get("created") and info.get("meet_state") != "none":
			engine.set_external(booking, MEET_EVENT_KEY, info["event_id"])
		return {"status": "Sent", "response_code": 201, "response_excerpt": "Event created" if info["created"] else "Event already existed"}
	return {"status": "Skipped", "reason": f"Nothing to send to Google for '{action}'."}


def _poll(conn, event_id: str) -> dict:
	"""events.get up to MEET_POLLS times, a second apart, while the Meet request is pending."""
	from benchpress_scheduler.jobs import runner

	adapter = GoogleCalendar()
	info = adapter.get_event(conn, event_id)
	for _ in range(MEET_POLLS):
		if info["meet_state"] != "pending":
			break
		if runner._slept() + MEET_POLL_SLEEP > runner.SLEEP_BUDGET_SECONDS:
			break
		_sleep(MEET_POLL_SLEEP)
		frappe.local.flags.sched_job_slept = runner._slept() + MEET_POLL_SLEEP
		info = adapter.get_event(conn, event_id)
	return info


def run_meeting_job(job) -> dict:
	"""Handler for ``meeting`` jobs with provider Google: make the event with a Meet request, read the link. It shares
	the calendar job's lock, so the two never create the organiser's event twice (R-13)."""
	if not job.booking or not frappe.db.exists(BOOKING, job.booking):
		return {"status": "Skipped", "reason": "The booking no longer exists."}
	with locks.booking_lock(job.booking, calendar_scope(job.host)):
		return _run_meeting_locked(job)


def _run_meeting_locked(job) -> dict:
	booking, conn = _load(job)
	if booking is None:
		return {"status": "Skipped", "reason": "The booking no longer exists."}
	if job.action == "cancelled":
		return {"status": "Skipped", "reason": "A Google Meet link ends with its calendar event."}
	if conn is None:
		return {"status": "Skipped", "reason": "The host has no Google account connected."}
	try:
		payload = json.loads(job.payload or "{}")
	except ValueError:
		payload = {}
	if booking.status != "Confirmed":
		return {"status": "Skipped", "reason": "The booking is not confirmed."}
	if payload.get("phase") == "late":
		return _late(job, booking, conn)
	try:
		info = _meeting_info(conn, booking, job.host)
		if info["meet_state"] == "pending":
			if frappe.utils.now_datetime() - frappe.utils.get_datetime(job.creation) >= MEET_TIMEOUT:
				return _timed_out(job, booking)
			raise ProviderError("meet_pending", True, "Google is still creating the Meet link.", retry_after=15)
		if info["meet_state"] != "success":
			raise ProviderError("meet_failed", False, "Google did not create a Meet link.")
	except ProviderError as e:
		if not e.retryable:
			engine.set_join_url(booking, "", "Failed")
			_wake_mails(booking.name)
			frappe.db.commit()  # nosemgrep  (the runner rolls back on an error; the Failed state must stay)
		raise
	engine.set_join_url(booking, info["meet_url"], "Ready")
	_wake_mails(booking.name)
	return {"status": "Sent", "response_code": 200, "response_excerpt": "Meet link ready"}


def _meeting_info(conn, booking, host: str) -> dict:
	info = ensure_event(conn, booking, host, meet=True)
	if info["meet_state"] == "pending":
		info = _poll(conn, info["event_id"])
	return info


def _timed_out(job, booking) -> dict:
	"""60 s without a link: the mail may go without it; a late job adds it later with sequence + 1."""
	key = f"{booking.booking_uid}:{booking.sequence}:created:meeting:late"
	if not frappe.db.exists("Scheduler Job", {"idempotency_key": key}):
		doc = frappe.get_doc(
			{
				"doctype": "Scheduler Job", "kind": "meeting", "provider": "Google", "action": "created", "status": "Queued",
				"booking": booking.name, "booking_uid": booking.booking_uid, "host": job.host, "idempotency_key": key,
				"attempts": 0, "next_try_at_utc": utcnow() + LATE_DELAY, "payload": json.dumps({"phase": "late"}),
			}
		)
		doc.insert(ignore_permissions=True)
	_wake_mails(booking.name)
	return {"status": "Sent", "reason": "The Meet link was not ready after 60 s. It will be added later.", "response_code": 200}


def _late(job, booking, conn) -> dict:
	"""Look again for the Meet link. Found: sequence + 1, the join link, and one updated invitation to the invitee."""
	from benchpress_scheduler.jobs import outbox

	row = _host_row(booking, job.host)
	event_id = row.calendar_event_id if row else ""
	if not event_id:
		return {"status": "Skipped", "reason": "There is no Google event to read."}
	info = GoogleCalendar().get_event(conn, event_id)
	if info["meet_state"] == "success":
		sequence = int(booking.sequence or 0) + 1
		frappe.db.set_value(BOOKING, booking.name, "sequence", sequence, update_modified=False)
		engine.set_join_url(booking, info["meet_url"], "Ready")
		fresh = frappe.get_doc(BOOKING, booking.name)
		key = f"{fresh.booking_uid}:{sequence}:created:mail:invitee:link"
		names = [n for n in [outbox._insert(key, "mail", "Email", "created", fresh, payload={"recipient": "invitee", "link_update": True})] if n]
		outbox._after_commit(names)
		return {"status": "Sent", "response_code": 200, "response_excerpt": "Meet link added; updated invitation queued"}
	if info["meet_state"] == "failure" or (job.attempts or 0) >= LATE_MAX_ATTEMPTS:
		engine.set_join_url(booking, "", "Failed")
		return {"status": "Skipped", "reason": "Google never made a Meet link."}
	raise ProviderError("meet_pending", True, "Google is still creating the Meet link.", retry_after=300)
