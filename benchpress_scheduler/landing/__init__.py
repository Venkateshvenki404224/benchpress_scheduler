"""The product page at the site address, for signed-out visitors, when a Website Manager turns it
on (Settings > System, "Show the product page at the site address"). Off by default: "/" behaves as Frappe has it.

The switch is Website Settings `home_page`: on sets it to `product`, off clears it when it is ours (an address
someone else set stays). Frappe's own home page resolution then does the rest (frappe/website/utils.py
get_home_page): a signed-out visitor at "/" gets the `product` page, a signed-in host keeps /scheduler
(desk_gate.home_page wins over the global home page) and a fresh account keeps /welcome.

The page itself is the static file next to this module (index.html, the design in landing/ of the project, with its
assets under public/landing). `ProductPage` is a page_renderer hook that serves it for the `product` route while the
switch is on (404 otherwise). It never goes through Jinja, so the page's own CSS and JavaScript stay byte for byte as
designed. sync.py rebuilds index.html from the design folder and puts in it what changes per site:

- marks (`__BRAND_NAME__`, ...): the site's name, logo and texts, the booking link and the per-request CSP nonce;
- blocks (`<!--demo-->...<!--/demo-->`): parts that are left out, "demo" when nobody can be booked (demo_link.py),
  "powered" by `show_powered_by` and "software" by `landing_show_software`.
"""

from __future__ import annotations

import os
import re

import frappe
from frappe.utils import escape_html

ROUTE = "product"
NONCE_MARK = "__CSP_NONCE__"
PAGE = os.path.join(os.path.dirname(__file__), "index.html")
LOGO = "/assets/benchpress_scheduler/images/benchpress-scheduler.svg"
BLOCKS = ("demo", "powered", "software")
MARK = re.compile(r"__[A-Z]+(?:_[A-Z]+)*__")
# What the page says until an admin writes their own (Workspace > Product page)
HEADLINE = "Scheduling on your own server."
TITLE_HEADLINE = "scheduling on your own server"
INTRO = "Booking links and team scheduling. Every booking stays in your database."
META_DESCRIPTION = (
	"Self-hosted booking links and team scheduling. Try how it works in your browser: book a time, change the rules, "
	"race fifty people for one slot."
)
DEMO_LABEL = "Book a demo"


def is_on() -> bool:
	if frappe.flags.get("sched_product_page_on"):
		return True
	try:
		value = frappe.db.get_single_value("Website Settings", "home_page") or ""
	except Exception:
		frappe.clear_last_message()
		return False
	return is_product_route(value)


def is_product_route(home_page: str | None) -> bool:
	return (home_page or "").strip("/ ") == ROUTE


def allow_home_page(doc, method=None) -> None:
	"""Frappe's validate_home_page asks ProductPage, which answers only once this save has stored the switch."""
	if is_product_route(doc.get("home_page")):
		frappe.flags.sched_product_page_on = True


def page_html() -> str:
	with open(PAGE, encoding="utf-8") as f:
		return f.read()


def fill_page(html: str, marks: dict[str, str], shown: dict[str, bool]) -> str:
	"""The page with the blocks that are not `shown` left out and every mark replaced, in one pass and escaped, so a
	mark or markup someone typed into a setting stays text."""
	for block in BLOCKS:
		html = re.sub(rf"<!--{block}-->(.*?)<!--/{block}-->", r"\1" if shown[block] else "", html, flags=re.DOTALL)
	return MARK.sub(lambda mark: escape_html(marks[mark[0]]) if mark[0] in marks else mark[0], html)


def get_demo_link():
	"""The booking link when visitors can book it, else None: the page must open whatever is wrong with the link."""
	from benchpress_scheduler.integrations.base import log_error_redacted
	from benchpress_scheduler.landing import demo_link

	try:
		link = demo_link.resolve()
	except Exception:
		log_error_redacted("Product page: the demo link could not be read")
		return None
	return link if link.state == "working" else None


def render_page(nonce: str) -> str:
	from benchpress_scheduler.branding import get_branding

	branding = get_branding()
	settings = frappe.get_cached_doc("Scheduler Settings")
	link = get_demo_link()
	marks = {
		NONCE_MARK: nonce,
		"__BRAND_NAME__": branding["organisation_name"],
		"__BRAND_LOGO__": get_guest_file(branding["logo"]),
		"__FAVICON__": get_guest_file(branding["favicon"]),
		"__HEADLINE__": settings.get("landing_headline") or HEADLINE,
		"__TITLE_HEADLINE__": settings.get("landing_headline") or TITLE_HEADLINE,
		"__INTRO__": settings.get("landing_intro") or INTRO,
		"__META_DESCRIPTION__": settings.get("landing_intro") or META_DESCRIPTION,
		"__DEMO_LABEL__": settings.get("landing_button_label") or DEMO_LABEL,
		"__DEMO_URL__": link.path if link else "",
		"__DEMO_EMBED_URL__": link.embed_path if link else "",
	}
	shown = {
		"demo": bool(link),
		"powered": is_shown(settings.get("show_powered_by")),
		"software": is_shown(settings.get("landing_show_software")),
	}
	return fill_page(page_html(), marks, shown)


def get_guest_file(url: str) -> str:
	return url if url and not url.startswith("/private/") else LOGO  # a guest cannot load a private file


def is_shown(value) -> bool:
	return value not in (0, "0")  # a switch that was never saved is on, as in branding.py


class ProductPage:
	"""page_renderer hook: the product page for the `product` route (and so for "/" when it is the home page)."""

	def __init__(self, path, http_status_code=None):
		self.path = (path or "").strip("/ ")
		self.http_status_code = http_status_code

	def can_render(self) -> bool:
		return self.path == ROUTE and os.path.isfile(PAGE) and is_on()

	def render(self):
		from frappe.website.utils import build_response

		from benchpress_scheduler.security.headers import page_nonce

		return build_response(self.path, render_page(page_nonce()), 200, {"Cache-Control": "no-cache"})
