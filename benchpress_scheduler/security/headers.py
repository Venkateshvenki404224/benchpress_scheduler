"""after_request hook: framing, caching and indexing headers (plan §3.9).

Frappe sets no frame header itself, so this is new code. It runs only on sites where the app is
installed, never raises (an exception here would be swallowed by Frappe and leave the response
unprotected), and fails closed: if a lookup breaks, the page stays un-frameable.

Rules, first match wins, matched on whole path segments (so ``/schedulerx`` and ``/apps`` are not
``/scheduler`` and ``/app``):

* ``/scheduler*``, ``/login``, ``/desk*``, ``/app*`` and the host, admin and integrations API:
  ``X-Frame-Options: DENY`` + ``frame-ancestors 'none'``.
* ``/book/r*`` (the manage page that carries a token fragment): the same, plus no-store,
  no-referrer and noindex.
* ``/book/e/*``: the only frameable route. ``frame-ancestors`` lists the allowed origins (any when
  none are configured); noindex.
* every other ``/book/*``: deny; noindex too when the path is the event page of a secret event type.
"""

from __future__ import annotations

import re

import frappe

DENY_XFO = "DENY"
DENY_CSP = "frame-ancestors 'none'"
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


def _set_deny(response):
	response.headers["X-Frame-Options"] = DENY_XFO
	response.headers["Content-Security-Policy"] = DENY_CSP


def embed_ancestors() -> str:
	"""``frame-ancestors`` value for the embed: the configured origins, ``*`` when none are set,
	``'none'`` when origins are set but none is usable."""
	try:
		raw = frappe.get_cached_doc("Scheduler Settings").get("embed_allowed_origins") or ""
	except Exception:
		return "'none'"
	configured = [line.strip().rstrip("/") for line in raw.splitlines() if line.strip()]
	if not configured:
		return "*"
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
			_set_deny(response)
			response.headers["Cache-Control"] = "no-store"
			response.headers["Referrer-Policy"] = "no-referrer"
			response.headers["X-Robots-Tag"] = "noindex"
		elif kind == "embed":
			response.headers.pop("X-Frame-Options", None)
			response.headers["Content-Security-Policy"] = f"frame-ancestors {embed_ancestors()}"
			response.headers["X-Robots-Tag"] = "noindex"
		elif kind == "book":
			_set_deny(response)
			if is_secret_event_page(path):
				response.headers["X-Robots-Tag"] = "noindex"
	except Exception:
		try:
			_set_deny(response)
		except Exception:
			pass
	return response
