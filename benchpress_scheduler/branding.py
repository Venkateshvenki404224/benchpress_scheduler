"""Branding record helpers (plan §2.2, R-BRD-01, R-BRD-02).

Pattern of CARE:benchpress_care/branding.py: the single is cached for 5 minutes, text, colours and
URLs are sanitised again on the way out, and guests get a public subset only. The cache is cleared
whenever the record is saved and on `clear_cache`.
"""

import re

import frappe
from frappe.utils import escape_html

from benchpress_scheduler.notify.brand import DEFAULT_ACCENT, DEFAULT_PRIMARY

CACHE_KEY = "benchpress_scheduler:branding"
CACHE_SECONDS = 300
DEFAULTS = {
	"organisation_name": "Benchpress Scheduler",
	"short_name": "Scheduler",
	"logo": "",
	"logo_dark": "",
	"favicon": "",
	# the one default colour and its tint, from design/brand-defaults.json (plan 40 D-18)
	"primary_color": DEFAULT_PRIMARY,
	"accent_color": DEFAULT_ACCENT,
	"email_footer_text": "",
}
# Built-in neutral mark (ux, T-08), used until a logo is uploaded.
DEFAULT_MARK = "/assets/benchpress_scheduler/images/benchpress-scheduler.svg"
DEFAULT_FAVICON = "/assets/benchpress_scheduler/images/favicon.svg"
PUBLIC_KEYS = ("organisation_name", "short_name", "logo", "logo_dark", "favicon", "primary_color", "accent_color")
_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_TAGS = re.compile(r"<[^>]*>")


def _text(value, limit: int) -> str:
	text = _TAGS.sub("", str(value or "")).replace("<", "").replace(">", "")
	return " ".join(text.split())[:limit]


def _url(value) -> str:
	value = str(value or "").strip()
	if value.startswith(("/files/", "/private/files/", "/assets/")) or value.startswith("https://"):
		return "" if re.search(r"[\s<>\"'\\]", value) else value
	return ""


def _clean(row: dict) -> dict:
	out = {
		"organisation_name": _text(row.get("organisation_name"), 80) or DEFAULTS["organisation_name"],
		"short_name": _text(row.get("short_name"), 24),
		"email_footer_text": _text(row.get("email_footer_text"), 500),
	}
	out["short_name"] = out["short_name"] or out["organisation_name"][:24]
	for key in ("logo", "logo_dark", "favicon"):
		out[key] = _url(row.get(key))
	for key in ("primary_color", "accent_color"):
		value = str(row.get(key) or "").strip()
		out[key] = value.upper() if _COLOR.match(value) else DEFAULTS[key]
	return out


def get_branding() -> dict:
	"""The full record (host app, mail). Cached 5 minutes."""
	cached = frappe.cache.get_value(CACHE_KEY)
	if cached:
		return cached
	try:
		row = frappe.db.get_singles_dict("Scheduler Branding") or {}
	except Exception:
		frappe.clear_last_message()
		row = {}
	out = _clean(row)
	frappe.cache.set_value(CACHE_KEY, out, expires_in_sec=CACHE_SECONDS)
	return out


def get_public_branding() -> dict:
	"""What a guest may see: no footer text, no internal fields."""
	branding = get_branding()
	return {key: branding[key] for key in PUBLIC_KEYS}


def clear_cache():
	"""clear_cache hook and on_update of the record."""
	frappe.cache.delete_value(CACHE_KEY)


def update_website_context(context):
	"""update_website_context hook: the sign-in page and other website pages carry the customer's
	name and logo, and no framework text (R-BRD-02)."""
	branding = get_branding()
	name = branding["organisation_name"]
	context["app_name"] = name
	context["logo"] = branding["logo"] or DEFAULT_MARK
	context["favicon"] = branding["favicon"] or DEFAULT_FAVICON
	context["brand_html"] = escape_html(name)
	try:
		show = frappe.db.get_single_value("Scheduler Settings", "show_powered_by")
	except Exception:
		frappe.clear_last_message()
		show = 1
	powered = "Powered by Benchpress Scheduler"
	if show in (0, "0"):
		line = name
	elif name == DEFAULTS["organisation_name"]:
		line = powered
	else:
		line = f"{name}. {powered}"
	context["footer_powered"] = escape_html(line)
	if (context.get("path") or "").strip("/") == "login":
		# the sign-in page names the customer in the tab title and in its footer line
		context["title"] = f"Sign in to {name}"
		context["show_footer_on_login"] = 1
	return None
