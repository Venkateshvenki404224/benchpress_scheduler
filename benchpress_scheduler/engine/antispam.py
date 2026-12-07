"""Booking-form spam checks (SEC-04). No third party by default; Cloudflare Turnstile only when its keys are set.

* Form stamp. ``get_public_page`` hands out ``"<unix time>.<signature>"`` signed with this site's encryption key and
  bound to the event link. ``create_booking`` refuses a stamp younger than ``MIN_FILL_SECONDS`` (a person needs longer
  to pick a time and fill the form; the booking page waits that long before it sends). A request without a valid
  stamp (an API client, a bot that skips the page) is counted on a tighter per-IP limit, ``NO_STAMP_PER_IP``.
* Per invitee and owner. At most ``PER_EMAIL_OWNER_PER_DAY`` bookings in 24 hours from one email address with one
  host or team, counted in the database.
* Turnstile. When Scheduler Settings has both ``turnstile_site_key`` and ``turnstile_secret_key``, the booking page
  shows the widget and ``create_booking`` checks the answer with Cloudflare's siteverify before anything is counted
  or stored. A failed or unreachable check refuses the booking (fail closed).

Nothing here stores a raw email: counters are database counts or the hashed keys of ``engine.ratelimit``."""

from __future__ import annotations

import hashlib
import hmac
import re
import time
from datetime import timedelta

import frappe

from benchpress_scheduler.engine.validation import utcnow

MIN_FILL_SECONDS = 2
STAMP_MAX_AGE_SECONDS = 24 * 3600
NO_STAMP_PER_IP = 10
PER_EMAIL_OWNER_PER_DAY = 5
TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
TURNSTILE_SCRIPT_ORIGIN = "https://challenges.cloudflare.com"
MAX_CAPTCHA_LENGTH = 2048  # Cloudflare: a response token is up to 2048 characters
_STAMP_RE = re.compile(r"^(\d{10})\.([0-9a-f]{32})$")
_SITE_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{1,100}$")


# ---------------------------------------------------------------------------------------------- form stamp
def _stamp_key() -> bytes:
	from frappe.utils.password import get_encryption_key

	return hashlib.sha256(("benchpress-scheduler-form-stamp:" + get_encryption_key()).encode()).digest()


def _sign(ts: int, event_ref: str) -> str:
	return hmac.new(_stamp_key(), f"{ts}|{event_ref}".encode(), hashlib.sha256).hexdigest()[:32]


def make_stamp(event_ref: str, now: float | None = None) -> str:
	ts = int(now if now is not None else time.time())
	return f"{ts}.{_sign(ts, event_ref)}"


def stamp_age(stamp, event_ref: str, now: float | None = None) -> float | None:
	"""Seconds since the stamp was issued for this event link, or None when it is missing, forged, for another link,
	from the future or older than a day."""
	m = _STAMP_RE.match(stamp) if isinstance(stamp, str) else None
	if not m:
		return None
	ts = int(m.group(1))
	if not hmac.compare_digest(m.group(2), _sign(ts, event_ref)):
		return None
	age = (now if now is not None else time.time()) - ts
	if age < -5 or age > STAMP_MAX_AGE_SECONDS:
		return None
	return max(age, 0.0)


# -------------------------------------------------------------------------------------------- per owner
def bookings_with_owner_today(ev, email: str) -> int:
	"""Bookings an invitee made in the last 24 hours with the owner (host or team) of event type `ev`."""
	owner_filter = {"owner_kind": "Team", "team": ev.team} if ev.owner_kind == "Team" else {"owner_kind": "Host", "host": ev.host}
	events = frappe.get_all("Scheduler Event Type", filters=owner_filter, pluck="name", ignore_permissions=True)
	if not events:
		return 0
	return frappe.db.count(
		"Scheduler Booking",
		{
			"event_type": ("in", events),
			"invitee_email": (email or "").strip().lower(),
			"created_by": "Invitee",
			"created_at_utc": (">", utcnow() - timedelta(days=1)),
		},
	)


# ------------------------------------------------------------------------------------------- turnstile
def turnstile_keys() -> tuple[str, str]:
	"""(site key, secret key) from Scheduler Settings; ("", "") when either is missing."""
	try:
		settings = frappe.get_cached_doc("Scheduler Settings")
		site_key = (settings.get("turnstile_site_key") or "").strip()
		secret = (settings.get_password("turnstile_secret_key", raise_exception=False) or "").strip() if site_key else ""
	except Exception:
		frappe.clear_last_message()
		return "", ""
	if not site_key or not secret or not _SITE_KEY_RE.match(site_key):
		return "", ""
	return site_key, secret


def captcha_site_key() -> str:
	"""The public site key the booking page needs, or "" when the check is off."""
	return turnstile_keys()[0]


def verify_captcha(captcha_response, remote_ip: str | None) -> bool:
	"""Cloudflare siteverify. False for a missing, oversized or refused answer and when Cloudflare cannot be reached."""
	from benchpress_scheduler.integrations.base import ProviderError, http_request

	_site_key, secret_token = turnstile_keys()
	if not secret_token:
		return True
	if not isinstance(captcha_response, str) or not captcha_response or len(captcha_response) > MAX_CAPTCHA_LENGTH:
		return False
	form = {"secret": secret_token, "response": captcha_response}
	if remote_ip:
		form["remoteip"] = remote_ip
	try:
		answer = http_request("POST", TURNSTILE_VERIFY_URL, data=form, timeout=(3, 5), max_retries=0, raise_for_status=False)
		body = answer.json() if answer.status_code == 200 else {}
	except (ProviderError, ValueError):
		return False
	return bool(isinstance(body, dict) and body.get("success") is True)
