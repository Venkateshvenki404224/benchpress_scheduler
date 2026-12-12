"""after_request hook: framing, caching, indexing and hardening headers (plan §3.9, SEC-07, SEC-08).

Frappe sets no frame header itself, so this is new code. It runs only on sites where the app is
installed, never raises (an exception here would be swallowed by Frappe and leave the response
unprotected), and fails closed: if a lookup breaks, the page stays un-frameable.

Every response: ``X-Content-Type-Options: nosniff``, a ``Referrer-Policy`` (``strict-origin-when-cross-origin``
unless the route sets a stricter one) and, when the request came over https, ``Strict-Transport-Security``.

Rules, first match wins, matched on whole path segments (so ``/schedulerx`` and ``/apps`` are not
``/scheduler`` and ``/app``):

* ``/scheduler*``, ``/login``, ``/desk*``, ``/app*`` and the host, admin and integrations API:
  ``X-Frame-Options: DENY`` + ``frame-ancestors 'none'``.
* ``/book/r*`` (the manage page that carries a token fragment): the same, plus no-store,
  no-referrer and noindex.
* ``/book/e/*``: the only page other sites may frame. ``frame-ancestors`` lists the allowed origins;
  with none set it is ``'self'`` (SEC-08: an admin must add a site before it can embed); noindex.
* every other ``/book/*``: deny; noindex too when the path is the event page of a secret event type.
* everything else (Frappe's own pages such as ``/update-password``, files, other APIs): same origin only,
  ``X-Frame-Options: SAMEORIGIN`` + ``frame-ancestors 'self'`` (Desk frames its own print previews).

The app's own pages (``/scheduler`` and ``/book``) also get a script policy: ``script-src 'self'`` plus a
per-request nonce that ``www/scheduler.py`` and ``www/book.py`` put on their inline scripts, ``object-src 'none'``
and ``base-uri 'self'``. The booking pages add ``https://challenges.cloudflare.com`` when the optional Turnstile
check is on. There is no ``default-src``: styles, images, fonts and connections stay as Frappe serves them.
"""

from __future__ import annotations

import re
import secrets

import frappe

DENY_XFO = "DENY"
DENY_CSP = "frame-ancestors 'none'"
SAME_ORIGIN_XFO = "SAMEORIGIN"
SAME_ORIGIN_ANCESTORS = "'self'"
NOSNIFF = "nosniff"
REFERRER_POLICY = "strict-origin-when-cross-origin"
HSTS = "max-age=31536000"
TURNSTILE_ORIGIN = "https://challenges.cloudflare.com"
API_PREFIX = "/api/method/benchpress_scheduler.api."
DENY_APIS = ("host.", "admin.", "integrations.")
DENY_FIRST_SEGMENTS = ("scheduler", "login", "desk", "app")
_ORIGIN_RE = re.compile(r"^(https://[A-Za-z0-9.*-]+(:\d{1,5})?|http://(localhost|[A-Za-z0-9-]+\.localhost)(:\d{1,5})?)$")


def _segments(path: str) -> list[str]:
	"""Lower-cased path segments with empty and ``.`` segments dropped and ``..`` resolved."""
	out: list[str] = []
	for part in (path or "").lower().split("/"):
		if part in ("", "."):
			continue
		if part == "..":
			if out:
				out.pop()
			continue
		out.append(part)
	return out


def classify(path: str) -> str:
	"""One of: deny, manage, embed, book, other."""
	raw = (path or "").lower()
	if raw.startswith(API_PREFIX) and raw[len(API_PREFIX):].startswith(DENY_APIS):
		return "deny"
	segs = _segments(path)
	if not segs:
		return "other"
	if segs[0] in DENY_FIRST_SEGMENTS:
		return "deny"
	if segs[0] == "book":
		if len(segs) > 1 and segs[1] == "r":
			return "manage"
		if len(segs) > 1 and segs[1] == "e":
			return "embed"
		return "book"
	return "other"


def page_nonce() -> str:
	"""A fresh nonce for the inline scripts of an app page; ``apply`` puts it in the script policy."""
	nonce = secrets.token_urlsafe(18)
	frappe.local.sched_csp_nonce = nonce
	return nonce


def script_policy(kind: str) -> str:
	"""The script part of the CSP for an app page rendered in this request, or "" for any other response."""
	nonce = getattr(frappe.local, "sched_csp_nonce", None)
	if not nonce:
		return ""
	sources = ["'self'", f"'nonce-{nonce}'"]
	if kind in ("embed", "book"):
		try:
			from benchpress_scheduler.engine.antispam import captcha_site_key

			if captcha_site_key():
				sources.append(TURNSTILE_ORIGIN)
		except Exception:
			pass
	return f"script-src {' '.join(sources)}; object-src 'none'; base-uri 'self'"


def _csp(response, ancestors: str, kind: str):
	parts = [p for p in (script_policy(kind), f"frame-ancestors {ancestors}") if p]
	response.headers["Content-Security-Policy"] = "; ".join(parts)


def _set_deny(response, kind: str = "deny"):
	response.headers["X-Frame-Options"] = DENY_XFO
	_csp(response, "'none'", kind)


def _set_same_origin(response):
	"""Frappe's own pages: framed by this site only. A CSP the page already has keeps its rules."""
	response.headers["X-Frame-Options"] = SAME_ORIGIN_XFO
	existing = response.headers.get("Content-Security-Policy") or ""
	# An app page rendered outside /scheduler and /book (the sign-in pages at /update-password, /welcome and "/", the
	# product page) set a nonce for its inline scripts: give it the same script policy.
	scripts = script_policy("other")
	if scripts and "script-src" not in existing:
		existing = f"{scripts}; {existing.strip()}" if existing.strip() else scripts
		response.headers["Content-Security-Policy"] = existing
	if "frame-ancestors" not in existing:
		value = f"{existing.rstrip('; ')}; frame-ancestors 'self'" if existing.strip() else "frame-ancestors 'self'"
		response.headers["Content-Security-Policy"] = value


def _is_https(request) -> bool:
	if getattr(request, "scheme", "") == "https":
		return True
	try:
		proto = (request.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
	except Exception:
		proto = ""
	return proto == "https"


def _harden(response, request):
	response.headers["X-Content-Type-Options"] = NOSNIFF
	if not response.headers.get("Referrer-Policy"):
		response.headers["Referrer-Policy"] = REFERRER_POLICY
	if _is_https(request):
		response.headers["Strict-Transport-Security"] = HSTS


def embed_ancestors() -> str:
	"""``frame-ancestors`` value for the embed: the configured origins, ``'self'`` when none are set (SEC-08),
	``'none'`` when origins are set but none is usable."""
	try:
		raw = frappe.get_cached_doc("Scheduler Settings").get("embed_allowed_origins") or ""
	except Exception:
		return "'none'"
	configured = [line.strip().rstrip("/") for line in raw.splitlines() if line.strip()]
	if not configured:
		return SAME_ORIGIN_ANCESTORS
	good = [o for o in configured if _ORIGIN_RE.match(o)]
	return " ".join(good) if good else "'none'"


def route_key_for(path: str) -> str | None:
	"""The event type route_key a booking page path stands for, or None when it is not an event page.

	``/book/<host>/<slug>`` is ``h/<host>/<slug>``; ``/book/team/<team>/<slug>`` is ``t/<team>/<slug>``;
	the embed adds ``/e`` after ``/book``."""
	segs = _segments(path)[1:]
	if segs and segs[0] == "e":
		segs = segs[1:]
	if len(segs) == 3 and segs[0] == "team":
		return "t/" + "/".join(segs[1:])
	if len(segs) == 3 and segs[0] in ("h", "t"):  # the links hosts share: /book/<route_key>
		return "/".join(segs)
	if len(segs) == 2 and segs[0] not in ("team", "r", "e", "embed", "api", "assets"):
		return "h/" + "/".join(segs)
	return None


def is_secret_event_page(path: str) -> bool:
	"""True for the event page of a secret event type (one indexed lookup on ``route_key``)."""
	route_key = route_key_for(path)
	if not route_key:
		return False
	try:
		return bool(frappe.db.get_value("Scheduler Event Type", {"route_key": route_key}, "is_secret"))
	except Exception:
		return True  # cannot tell: keep it out of search results


def apply(response=None, request=None, **kwargs):
	"""Frappe calls ``apply(response=..., request=...)`` for every request."""
	if response is None:
		return response
	try:
		path = getattr(request, "path", None) or ""
		kind = classify(path)
		if kind == "deny":
			_set_deny(response)
		elif kind == "manage":
			_set_deny(response, kind)
			response.headers["Cache-Control"] = "no-store"
			response.headers["Referrer-Policy"] = "no-referrer"
			response.headers["X-Robots-Tag"] = "noindex"
		elif kind == "embed":
			ancestors = embed_ancestors()
			if ancestors == SAME_ORIGIN_ANCESTORS:
				response.headers["X-Frame-Options"] = SAME_ORIGIN_XFO
			elif ancestors == "'none'":
				response.headers["X-Frame-Options"] = DENY_XFO
			else:
				response.headers.pop("X-Frame-Options", None)  # it cannot list origins; the CSP does
			_csp(response, ancestors, kind)
			response.headers["X-Robots-Tag"] = "noindex"
		elif kind == "book":
			_set_deny(response, kind)
			if is_secret_event_page(path):
				response.headers["X-Robots-Tag"] = "noindex"
		else:
			_set_same_origin(response)
		_harden(response, request)
	except Exception:
		try:
			response.headers["X-Frame-Options"] = DENY_XFO
			response.headers["Content-Security-Policy"] = DENY_CSP
			response.headers["X-Content-Type-Options"] = NOSNIFF
		except Exception:
			pass
	return response
